
import os
import django
import time
from django.db import connection, reset_queries

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'movie_scrape.settings')
django.setup()

from streaming.models import Movie
from streaming.views import MovieViewSet
from rest_framework.test import APIRequestFactory

def profile_shuffle():
    print("--- Profiling Shuffle Query ---")
    
    # 1. Check has_active_links distribution
    total = Movie.objects.count()
    active = Movie.objects.filter(has_active_links=True).count()
    print(f"Total Movies: {total}")
    print(f"Active Movies (Pre-calculated): {active}")
    
    if active == 0:
        print("WARNING: No active movies found! Backfill might be incomplete.")
        return

    # 2. Simulate the Query used in MovieViewSet
    print("\n--- Simulating Query ---")
    start_time = time.time()
    
    # Base filter from get_queryset
    queryset = Movie.objects.filter(has_active_links=True)
    
    # Simulate ordering='random' logic
    # Step A: Count
    t1 = time.time()
    count = queryset.order_by().count()
    t2 = time.time()
    print(f"Queryset Count ({count}): {t2 - t1:.4f}s")
    
    # Step B: Random Slice
    import random
    limit = 30
    pool_size = min(count, max(limit * 2, 100))
    max_offset = max(0, count - pool_size)
    rd_offset = random.randint(0, max_offset)
    
    t3 = time.time()
    # Fetch slice
    candidates = list(queryset.order_by()[rd_offset:rd_offset + pool_size])
    t4 = time.time()
    print(f"Fetch Slice [{rd_offset}:{rd_offset+pool_size}]: {t4 - t3:.4f}s")
    
    # Step C: Total Time
    print(f"Total Simulation Time: {t4 - start_time:.4f}s")
    
    # 3. Simulate with Genre Filter (e.g., 'Action')
    print("\n--- Simulating Query with Genre 'Action' ---")
    start_time = time.time()
    queryset = Movie.objects.filter(has_active_links=True, genre_list__icontains='Action')
    
    t1 = time.time()
    count = queryset.order_by().count()
    t2 = time.time()
    print(f"Genre Count ({count}): {t2 - t1:.4f}s")
    
    if count > 0:
        pool_size = min(count, max(limit * 2, 100))
        max_offset = max(0, count - pool_size)
        rd_offset = random.randint(0, max_offset)
        
        t3 = time.time()
        candidates = list(queryset.order_by()[rd_offset:rd_offset + pool_size])
        t4 = time.time()
        print(f"Genre Fetch Slice: {t4 - t3:.4f}s")

if __name__ == '__main__':
    profile_shuffle()
