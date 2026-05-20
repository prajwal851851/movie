import os
import django
import sys

# Set up Django environment
sys.path.append(os.getcwd())
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'movie_scrape.settings')
django.setup()

from streaming.models import Movie, StreamingLink

imdb_id = "tt0025263" # Hollywood Party
try:
    movie = Movie.objects.get(imdb_id=imdb_id)
    links = StreamingLink.objects.filter(movie=movie)
    print(f"Movie: {movie.title}")
    print(f"Link count in DB: {links.count()}")
    for link in links:
        print(f"  - {link.server_name}: {link.stream_url[:50]}... (Active: {link.is_active})")
except Movie.DoesNotExist:
    print(f"Movie {imdb_id} not found in DB.")
except Exception as e:
    print(f"Error: {e}")
