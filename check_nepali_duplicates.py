import os
import django
from django.db.models import Count

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'movie_scrape.settings')
django.setup()

from streaming.models import Movie

def check_duplicates():
    # 1. Check for duplicates by slug (synthetic ID)
    slug_duplicates = Movie.objects.filter(imdb_id__startswith='nep-').values('imdb_id').annotate(count=Count('imdb_id')).filter(count__gt=1)
    
    print("--- Duplicate check by Slug (ID) ---")
    if not slug_duplicates:
        print("No duplicates found by slug/ID.")
    else:
        for dup in slug_duplicates:
            print(f"Slug: {dup['imdb_id']} - Count: {dup['count']}")
    
    # 2. Check for duplicates by Title
    title_duplicates = Movie.objects.filter(imdb_id__startswith='nep-').values('title').annotate(count=Count('imdb_id')).filter(count__gt=1)
    
    print("\n--- Duplicate check by Title ---")
    if not title_duplicates:
        print("No duplicates found by title.")
    else:
        for dup in title_duplicates:
            print(f"Title: '{dup['title']}' - Count: {dup['count']}")
            # List the IDs for these titles
            ids = Movie.objects.filter(title=dup['title'], imdb_id__startswith='nep-').values_list('imdb_id', flat=True)
            print(f"  IDs: {list(ids)}")

if __name__ == "__main__":
    check_duplicates()
