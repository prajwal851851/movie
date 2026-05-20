"""
Delete Movies Without Active Links
Uses the existing has_active_links field to identify and delete broken movies
"""
import os
import sys
import django

# Setup Django environment
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'movie_scrape.settings')
django.setup()

from django.db import connection
from streaming.models import Movie, StreamingLink

def get_db_size():
    """Get current database size"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT pg_size_pretty(pg_database_size(current_database())) as size,
                   pg_database_size(current_database()) as bytes;
        """)
        return cursor.fetchone()

def analyze_broken_movies():
    """Analyze movies without active links"""
    print("=" * 80)
    print("ANALYZING MOVIES WITHOUT ACTIVE LINKS")
    print("=" * 80)
    
    # Get current database size
    db_size, db_bytes = get_db_size()
    total_movies = Movie.objects.count()
    
    print(f"\nCurrent Database Size: {db_size} ({db_bytes:,} bytes)")
    print(f"Free Plan Limit: 500 MB (524,288,000 bytes)")
    print(f"Overage: {(db_bytes - 524288000) / 1048576:.2f} MB")
    print(f"Total Movies: {total_movies:,}")
    
    # Get movies without active links
    broken_movies = Movie.objects.filter(has_active_links=False)
    broken_count = broken_movies.count()
    
    # Get movies with active links
    working_count = Movie.objects.filter(has_active_links=True).count()
    
    # Calculate percentages
    broken_pct = (broken_count / total_movies * 100) if total_movies > 0 else 0
    working_pct = (working_count / total_movies * 100) if total_movies > 0 else 0
    
    # Estimate space savings
    movies_table_bytes = db_bytes * 0.848  # Movies table is 84.8% of DB
    avg_bytes_per_movie = movies_table_bytes / total_movies if total_movies > 0 else 0
    est_space_mb = (broken_count * avg_bytes_per_movie) / (1024 * 1024)
    
    print("\n" + "=" * 80)
    print("ANALYSIS RESULTS")
    print("=" * 80)
    print(f"\nMovies with active links:    {working_count:>10,} ({working_pct:>5.1f}%)")
    print(f"Movies WITHOUT active links: {broken_count:>10,} ({broken_pct:>5.1f}%)")
    print(f"\nEstimated space if deleted:  {est_space_mb:>10.1f} MB")
    
    # Show examples of broken movies
    if broken_count > 0:
        print("\n" + "=" * 80)
        print("EXAMPLES OF MOVIES WITHOUT ACTIVE LINKS")
        print("=" * 80)
        
        for movie in broken_movies[:30]:
            print(f"  - {movie.title} ({movie.year}) [{movie.content_type}]")
        
        if broken_count > 30:
            print(f"  ... and {broken_count - 30:,} more")
    
    return broken_movies, est_space_mb, db_bytes, total_movies

def delete_broken_movies(broken_movies, est_space_mb):
    """Delete movies without active links"""
    count = broken_movies.count()
    
    if count == 0:
        print("\n[OK] No movies without active links found!")
        return 0
    
    print(f"\n" + "=" * 80)
    print("DELETE CONFIRMATION")
    print("=" * 80)
    print(f"\nYou are about to delete {count:,} movies without active streaming links")
    print(f"Estimated space savings: {est_space_mb:.1f} MB")
    print(f"\nThese are movies where ALL servers say 'This media is unavailable at the moment'")
    
    confirm = input(f"\nType 'DELETE' to confirm deletion: ").strip()
    
    if confirm == 'DELETE':
        # Get size before
        db_size_before, db_bytes_before = get_db_size()
        
        # Delete movies
        print(f"\nDeleting {count:,} movies... This may take a few minutes...")
        broken_movies.delete()
        
        # Get size after
        db_size_after, db_bytes_after = get_db_size()
        
        # Calculate actual space freed
        space_freed = (db_bytes_before - db_bytes_after) / (1024 * 1024)
        
        print(f"\n[OK] Successfully deleted {count:,} movies")
        print(f"[OK] Database size: {db_size_before} -> {db_size_after}")
        print(f"[OK] Actual space freed: {space_freed:.2f} MB")
        
        # Check if under limit
        if db_bytes_after < 524288000:
            print(f"\n[SUCCESS] You are now UNDER the 500 MB limit!")
        else:
            overage = (db_bytes_after - 524288000) / (1024 * 1024)
            print(f"\n[WARN] Still {overage:.2f} MB over the limit.")
            print(f"[SUGGESTION] Consider also deleting old movies (before 2000) to free up more space.")
        
        return count
    else:
        print("\n[CANCELED] No movies deleted")
        return 0

def main():
    """Main function"""
    print("\n" + "=" * 80)
    print("DELETE MOVIES WITHOUT ACTIVE LINKS")
    print("=" * 80)
    print("\nThis script will delete movies where has_active_links=False")
    print("These are movies where your spider found NO working streaming servers")
    
    # Analyze
    broken_movies, est_space_mb, db_bytes, total_movies = analyze_broken_movies()
    
    if broken_movies.count() == 0:
        print("\n[OK] All movies have active links! Nothing to delete.")
        return
    
    # Ask for confirmation
    print("\n" + "=" * 80)
    print("OPTIONS")
    print("=" * 80)
    print("\n1. Delete all movies without active links")
    print("2. Exit without deleting")
    
    choice = input("\nEnter your choice (1-2): ").strip()
    
    if choice == '1':
        delete_broken_movies(broken_movies, est_space_mb)
    elif choice == '2':
        print("\n[OK] Exiting without changes")
    else:
        print("\n[ERROR] Invalid choice")

if __name__ == '__main__':
    main()
