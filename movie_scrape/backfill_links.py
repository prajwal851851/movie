
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'movie_scrape.settings')
django.setup()

from streaming.models import Movie, StreamingLink
from django.db.models import Count, Q

def backfill_active_links():
    print("Starting backfill for has_active_links...")
    
    # Batch update using subquery for efficiency
    # 1. Reset all to False
    print("Resetting all to False...")
    Movie.objects.all().update(has_active_links=False)
    
    # 2. Find IDs that HAVE active links
    print("Identifying movies with active links...")
    active_ids = StreamingLink.objects.filter(is_active=True).values_list('movie_id', flat=True).distinct()
    
    # 3. Update those to True
    print(f"Updating {len(active_ids)} movies to True...")
    
    # Doing it in chunks to avoid memory issues if potentially massive
    chunk_size = 5000
    active_ids_list = list(active_ids)
    
    from django.db import connection
    
    total_updated = 0
    for i in range(0, len(active_ids_list), chunk_size):
        chunk = active_ids_list[i:i+chunk_size]
        updated = Movie.objects.filter(imdb_id__in=chunk).update(has_active_links=True)
        total_updated += updated
        print(f"Auto-filled {total_updated}/{len(active_ids_list)}")
        
    print("Backfill complete!")

if __name__ == '__main__':
    backfill_active_links()
