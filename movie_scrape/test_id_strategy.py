
import os
import django
import time
import random
from django.core.cache import cache

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'movie_scrape.settings')
django.setup()

from streaming.models import Movie

def test_id_fetching():
    print("--- Testing ID Sampling Strategy ---")
    
    # 1. Fetch ALL Active IDs
    print("\n1. Fetching ALL Active IDs...")
    start = time.time()
    active_ids = list(Movie.objects.filter(has_active_links=True).values_list('imdb_id', flat=True))
    t_fetch = time.time()
    print(f"Time to fetch {len(active_ids)} IDs: {t_fetch - start:.4f}s")
    
    # 2. Sample 30 IDs
    t_sample_start = time.time()
    sampled_ids = random.sample(active_ids, 30)
    t_sample_end = time.time()
    print(f"Time to sample 30 IDs: {t_sample_end - t_sample_start:.4f}s")
    
    # 3. Fetch Objects
    t_obj_start = time.time()
    objects = list(Movie.objects.filter(imdb_id__in=sampled_ids))
    t_obj_end = time.time()
    print(f"Time to fetch 30 objects: {t_obj_end - t_obj_start:.4f}s")
    
    print(f"Total Time (Uncached): {t_obj_end - start:.4f}s")
    
    # 4. Genre Filtered IDs
    print("\n2. Fetching 'Action' IDs...")
    start = time.time()
    action_ids = list(Movie.objects.filter(has_active_links=True, genre_list__icontains='Action').values_list('imdb_id', flat=True))
    t_fetch = time.time()
    print(f"Time to fetch {len(action_ids)} Action IDs: {t_fetch - start:.4f}s")
    
    if action_ids:
        sampled = random.sample(action_ids, min(30, len(action_ids)))
        objects = list(Movie.objects.filter(imdb_id__in=sampled))
        print(f"Total Time (Genre Uncached): {time.time() - start:.4f}s")

if __name__ == '__main__':
    test_id_fetching()
