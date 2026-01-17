"""
Clear TMDB Cache
Clears all cached TMDB data so new structure is used
"""
import os
import sys
import django

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'movie_scrape.settings')
django.setup()

from django.core.cache import cache

# Clear all cache
cache.clear()
print("[OK] All cache cleared (including TMDB data)")
print("     Next API call will use the new metadata structure")
