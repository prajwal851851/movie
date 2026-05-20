"""
Test TMDB API Response
Check what data is actually being returned
"""
import os
import sys
import django

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'movie_scrape.settings')
django.setup()

from streaming.services import TMDBService
from streaming.models import Movie
import json

# Get a pre-2000 movie with empty metadata
movie = Movie.objects.filter(year__lt=2000, synopsis='').first()

if movie:
    print(f"Testing with: {movie.title} ({movie.year})")
    print(f"IMDb ID: {movie.imdb_id}")
    print(f"Content Type: {movie.content_type}")
    
    # Fetch from TMDB
    tmdb_data = TMDBService.get_movie_details(movie.imdb_id, movie.content_type)
    
    if tmdb_data:
        print("\n" + "=" * 80)
        print("TMDB API RESPONSE:")
        print("=" * 80)
        print(json.dumps(tmdb_data, indent=2))
    else:
        print("\nFailed to fetch from TMDB")
else:
    print("No pre-2000 movie with empty synopsis found")
