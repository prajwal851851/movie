import os
import django
import sys

# Set up Django environment
sys.path.append(os.getcwd())
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'movie_scrape.settings')
django.setup()

from streaming.models import Movie, StreamingLink

try:
    movie_count = Movie.objects.count()
    link_count = StreamingLink.objects.count()
    active_link_count = StreamingLink.objects.filter(is_active=True).count()
    
    print(f"Total Movies: {movie_count}")
    print(f"Total Streaming Links: {link_count}")
    print(f"Active Streaming Links: {active_link_count}")
except Exception as e:
    print(f"Error: {e}")
