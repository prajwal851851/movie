"""
Check database state for The Truman Show
"""
import os
import sys
import django

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'movie_scrape.settings')
django.setup()

from streaming.models import Movie
import json

# The Truman Show
movie = Movie.objects.get(title="The Truman Show", year=1998)

print(f"Movie: {movie.title} ({movie.year})")
print(f"IMDb ID: {movie.imdb_id}")
print(f"Synopsis in DB: '{movie.synopsis}'")
print(f"Metadata in DB: {json.dumps(movie.metadata, indent=2)}")
print(f"Metadata type: {type(movie.metadata)}")

# Check if metadata is truly "empty"
is_empty = not movie.metadata or movie.metadata == {}
print(f"Is metadata empty? {is_empty}")
