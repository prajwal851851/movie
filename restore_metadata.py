"""
Restore Metadata from TMDB to Database
Fetches and saves synopsis, metadata for movies with empty fields
"""
import os
import sys
import django

# Setup Django environment
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'movie_scrape.settings')
django.setup()

from streaming.models import Movie
from streaming.services import TMDBService
import time

def restore_metadata():
    """Restore metadata for movies with empty fields"""
    print("=" * 80)
    print("RESTORE METADATA FROM TMDB")
    print("=" * 80)
    
    # Find movies with empty synopsis or metadata
    movies_to_restore = Movie.objects.filter(
        synopsis='', metadata={}
    ) | Movie.objects.filter(synopsis='') | Movie.objects.filter(metadata={})
    
    total = movies_to_restore.count()
    
    print(f"\nFound {total:,} movies with missing metadata")
    
    if total == 0:
        print("[INFO] No movies need metadata restoration")
        return
    
    confirm = input(f"\nRestore metadata for {total:,} movies? (yes/no): ").strip().lower()
    
    if confirm != 'yes':
        print("[CANCELED]")
        return
    
    print(f"\nRestoring metadata... This will take ~{total * 0.5 / 60:.1f} minutes")
    print("Press Ctrl+C to cancel\n")
    
    restored = 0
    failed = 0
    
    for i, movie in enumerate(movies_to_restore, 1):
        try:
            # Fetch from TMDB
            tmdb_data = TMDBService.get_movie_details(
                movie.imdb_id,
                movie.content_type
            )
            
            if tmdb_data:
                # Update database
                if not movie.synopsis:
                    movie.synopsis = tmdb_data.get('synopsis', '')
                
                if not movie.metadata or movie.metadata == {}:
                    movie.metadata = tmdb_data.get('metadata', {})
                
                movie.save(update_fields=['synopsis', 'metadata'])
                restored += 1
                
                if i % 10 == 0:
                    print(f"  Progress: {i}/{total} ({i/total*100:.1f}%) - Restored: {restored}, Failed: {failed}")
            else:
                failed += 1
            
            # Rate limiting
            time.sleep(0.3)
            
        except KeyboardInterrupt:
            print(f"\n\n[CANCELED] Restored {restored} movies before interruption")
            return
        except Exception as e:
            print(f"  Error for {movie.title}: {e}")
            failed += 1
    
    print(f"\n[OK] Restoration complete!")
    print(f"  Restored: {restored:,}")
    print(f"  Failed: {failed:,}")

if __name__ == '__main__':
    restore_metadata()
