import os
import django
import sys
from collections import Counter

# Set up Django environment
sys.path.append(os.getcwd())
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'movie_scrape.settings')
django.setup()

from streaming.models import Movie

def check_stats():
    movies = Movie.objects.all()
    languages = Counter()
    genres = Counter()
    
    for movie in movies:
        # Extract original language from metadata
        if movie.metadata and isinstance(movie.metadata, dict):
            lang = movie.metadata.get('original_language')
            if lang:
                languages[lang] += 1
        
        # Extract genres from genre_list
        if movie.genre_list:
            g_list = [g.strip() for g in movie.genre_list.split(',')]
            for g in g_list:
                genres[g] += 1
                
    print("\n--- Original Language Distribution ---")
    for lang, count in languages.most_common(20):
        print(f"{lang}: {count}")
        
    print("\n--- Genre Distribution ---")
    for genre, count in genres.most_common(20):
        print(f"{genre}: {count}")

if __name__ == "__main__":
    check_stats()
