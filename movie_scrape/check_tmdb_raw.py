"""
Check raw TMDB data for a specific movie
"""
import os
import sys
import django
import requests

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'movie_scrape.settings')
django.setup()

from django.conf import settings
from streaming.models import Movie
import json

def check_raw(imdb_id, content_type='movie'):
    api_key = settings.TMDB_API_KEY
    
    # 1. Find TMDB ID
    find_url = f"https://api.themoviedb.org/3/find/{imdb_id}"
    res = requests.get(find_url, params={'api_key': api_key, 'external_source': 'imdb_id'})
    data = res.json()
    
    results = data.get('movie_results', []) if content_type == 'movie' else data.get('tv_results', [])
    if not results:
        print(f"No results found for {imdb_id}")
        return
    
    tmdb_id = results[0]['id']
    endpoint = 'tv' if content_type == 'series' else 'movie'
    
    # 2. Get details with credits/keywords
    detail_url = f"https://api.themoviedb.org/3/{endpoint}/{tmdb_id}"
    res = requests.get(detail_url, params={'api_key': api_key, 'append_to_response': 'credits,keywords'})
    detail_data = res.json()
    
    print(f"TMDB ID: {tmdb_id}")
    print(f"Title: {detail_data.get('title') or detail_data.get('name')}")
    
    print("\nCredits Keys:", detail_data.get('credits', {}).keys())
    if 'credits' in detail_data:
        crew = detail_data['credits'].get('crew', [])
        print(f"Crew Count: {len(crew)}")
        directors = [p['name'] for p in crew if p['job'] == 'Director']
        print(f"Directors: {directors}")
    
    print("\nKeywords Keys:", detail_data.get('keywords', {}).keys())
    if 'keywords' in detail_data:
        k = detail_data['keywords'].get('keywords', []) if content_type == 'movie' else detail_data['keywords'].get('results', [])
        print(f"Keywords Count: {len(k)}")
        print(f"First 5 Keywords: {[kw['name'] for kw in k[:5]]}")

if __name__ == "__main__":
    # The Truman Show
    check_raw("tt0120382")
