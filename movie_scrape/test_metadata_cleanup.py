"""
Clear Metadata for Pre-2000 Movies (Test Script)
This script clears synopsis and metadata fields for movies before 2000
to test the TMDB API fallback functionality
"""
import os
import sys
import django

# Setup Django environment
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'movie_scrape.settings')
django.setup()

from django.db import connection
from streaming.models import Movie

def get_db_size():
    """Get current database size"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT pg_size_pretty(pg_total_relation_size('streaming_movie')) as size,
                   pg_total_relation_size('streaming_movie') as bytes;
        """)
        return cursor.fetchone()

def analyze_pre_2000_movies():
    """Analyze movies before 2000"""
    print("=" * 80)
    print("ANALYZING PRE-2000 MOVIES")
    print("=" * 80)
    
    pre_2000 = Movie.objects.filter(year__lt=2000)
    total_count = pre_2000.count()
    
    with_synopsis = pre_2000.exclude(synopsis='').count()
    with_metadata = pre_2000.exclude(metadata={}).count()
    
    print(f"\nTotal movies before 2000: {total_count:,}")
    print(f"  With synopsis: {with_synopsis:,} ({with_synopsis/total_count*100:.1f}%)")
    print(f"  With metadata: {with_metadata:,} ({with_metadata/total_count*100:.1f}%)")
    
    # Show examples
    print(f"\nExamples of pre-2000 movies:")
    for movie in pre_2000[:10]:
        synopsis_len = len(movie.synopsis) if movie.synopsis else 0
        metadata_len = len(str(movie.metadata)) if movie.metadata else 0
        print(f"  - {movie.title} ({movie.year}) - Synopsis: {synopsis_len}b, Metadata: {metadata_len}b")
    
    return total_count

def clear_pre_2000_metadata():
    """Clear synopsis and metadata for pre-2000 movies"""
    print("\n" + "=" * 80)
    print("CLEARING METADATA FOR PRE-2000 MOVIES")
    print("=" * 80)
    
    # Get size before
    size_before, bytes_before = get_db_size()
    
    pre_2000 = Movie.objects.filter(year__lt=2000)
    count = pre_2000.count()
    
    print(f"\nAbout to clear synopsis and metadata for {count:,} movies before 2000")
    print(f"Database size before: {size_before}")
    
    confirm = input(f"\nType 'CLEAR' to proceed: ").strip()
    
    if confirm == 'CLEAR':
        print(f"\nClearing fields for {count:,} movies...")
        
        # Clear fields
        pre_2000.update(
            synopsis='',
            metadata={}
        )
        
        print(f"[OK] Cleared synopsis and metadata for {count:,} movies")
        
        # Note about VACUUM
        print("\n[INFO] To reclaim disk space, you need to run VACUUM on the database.")
        print("      This cannot be done in a transaction, so run this SQL manually:")
        print("\n      VACUUM FULL streaming_movie;")
        print("\n      Or wait for PostgreSQL's auto-vacuum to run (takes time)")
        
        # Get size after (may not change until VACUUM is run)
        size_after, bytes_after = get_db_size()
        print(f"\nDatabase size after: {size_after}")
        print(f"Note: Space won't be reclaimed until VACUUM runs")
        
        # Estimate potential savings
        # Average: ~544 bytes metadata + ~238 bytes synopsis = ~782 bytes per movie
        estimated_savings = (count * 782) / (1024 * 1024)
        print(f"Estimated savings after VACUUM: ~{estimated_savings:.1f} MB")
        
        return count
    else:
        print("[CANCELED] No changes made")
        return 0

def test_tmdb_fallback():
    """Test TMDB API fallback"""
    print("\n" + "=" * 80)
    print("TESTING TMDB API FALLBACK")
    print("=" * 80)
    
    # Get a pre-2000 movie with cleared metadata
    test_movie = Movie.objects.filter(year__lt=2000, synopsis='', metadata={}).first()
    
    if not test_movie:
        print("\n[INFO] No pre-2000 movies with cleared metadata found")
        print("      Run the clear operation first")
        return
    
    print(f"\nTest movie: {test_movie.title} ({test_movie.year})")
    print(f"  IMDb ID: {test_movie.imdb_id}")
    print(f"  Synopsis in DB: '{test_movie.synopsis}'")
    print(f"  Metadata in DB: {test_movie.metadata}")
    
    print("\nFetching from TMDB API...")
    from streaming.services import TMDBService
    
    tmdb_data = TMDBService.get_movie_details(
        test_movie.imdb_id,
        test_movie.content_type
    )
    
    if tmdb_data:
        print("\n[OK] TMDB API call successful!")
        print(f"\nSynopsis from TMDB:")
        print(f"  {tmdb_data.get('synopsis', 'N/A')[:200]}...")
        print(f"\nMetadata from TMDB:")
        print(f"  Runtime: {tmdb_data.get('metadata', {}).get('runtime')} min")
        print(f"  Budget: ${tmdb_data.get('metadata', {}).get('budget', 0):,}")
        print(f"  Genres: {tmdb_data.get('metadata', {}).get('genres', [])}")
    else:
        print("\n[ERROR] Failed to fetch from TMDB API")
        print("        Check your TMDB_API_KEY in .env file")

def main():
    """Main function"""
    print("\n" + "=" * 80)
    print("METADATA CLEANUP TOOL (TEST WITH PRE-2000 MOVIES)")
    print("=" * 80)
    
    # Show current state
    size, bytes_size = get_db_size()
    total = Movie.objects.count()
    print(f"\nCurrent state:")
    print(f"  Total movies: {total:,}")
    print(f"  Database size: {size} ({bytes_size:,} bytes)")
    
    # Analyze pre-2000 movies
    count = analyze_pre_2000_movies()
    
    if count == 0:
        print("\n[INFO] No movies before 2000 found")
        return
    
    # Menu
    print("\n" + "=" * 80)
    print("OPTIONS")
    print("=" * 80)
    print("1. Clear synopsis and metadata for pre-2000 movies (TEST)")
    print("2. Test TMDB API fallback")
    print("3. Exit")
    
    choice = input("\nEnter your choice (1-3): ").strip()
    
    if choice == '1':
        clear_pre_2000_metadata()
    elif choice == '2':
        test_tmdb_fallback()
    elif choice == '3':
        print("\n[OK] Exiting")
    else:
        print("\n[ERROR] Invalid choice")

if __name__ == '__main__':
    main()
