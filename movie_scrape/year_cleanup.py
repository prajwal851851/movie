"""
Year-Based Movie Cleanup Script
Shows movie count by year and allows deletion of specific year ranges
"""
import os
import sys
import django

# Setup Django environment
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'movie_scrape.settings')
django.setup()

from django.db import connection
from django.db.models import Count
from streaming.models import Movie, StreamingLink

def get_db_size():
    """Get current database size"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT pg_size_pretty(pg_database_size(current_database())) as size,
                   pg_database_size(current_database()) as bytes;
        """)
        return cursor.fetchone()

def analyze_by_year():
    """Analyze movies by year"""
    print("=" * 80)
    print("MOVIES BY YEAR ANALYSIS")
    print("=" * 80)
    
    # Get current database size
    db_size, db_bytes = get_db_size()
    total_movies = Movie.objects.count()
    
    print(f"\nCurrent Database Size: {db_size} ({db_bytes:,} bytes)")
    print(f"Free Plan Limit: 500 MB (524,288,000 bytes)")
    print(f"Overage: {(db_bytes - 524288000) / 1048576:.2f} MB")
    print(f"Total Movies: {total_movies:,}")
    
    # Get movies by year
    movies_by_year = Movie.objects.values('year').annotate(
        count=Count('imdb_id')
    ).order_by('year')
    
    print("\n" + "=" * 80)
    print("MOVIE COUNT BY YEAR")
    print("=" * 80)
    print(f"\n{'Year':<10} {'Count':>10} {'Cumulative':>15} {'% of Total':>12}")
    print("-" * 50)
    
    cumulative = 0
    year_data = []
    
    for item in movies_by_year:
        year = item['year'] if item['year'] else 'Unknown'
        count = item['count']
        cumulative += count
        percentage = (count / total_movies * 100) if total_movies > 0 else 0
        
        year_data.append({
            'year': year,
            'count': count,
            'cumulative': cumulative
        })
        
        print(f"{str(year):<10} {count:>10,} {cumulative:>15,} {percentage:>11.2f}%")
    
    # Show decade summaries
    print("\n" + "=" * 80)
    print("SUMMARY BY DECADE")
    print("=" * 80)
    print(f"\n{'Decade':<15} {'Count':>10} {'% of Total':>12} {'Est. Space':>15}")
    print("-" * 55)
    
    decades = {}
    for item in movies_by_year:
        year = item['year']
        if year and isinstance(year, int):
            decade = (year // 10) * 10
            decades[decade] = decades.get(decade, 0) + item['count']
    
    # Calculate average bytes per movie
    movies_table_bytes = db_bytes * 0.848  # Movies table is 84.8% of DB
    avg_bytes_per_movie = movies_table_bytes / total_movies if total_movies > 0 else 0
    
    for decade in sorted(decades.keys()):
        count = decades[decade]
        percentage = (count / total_movies * 100) if total_movies > 0 else 0
        est_space_mb = (count * avg_bytes_per_movie) / (1024 * 1024)
        print(f"{decade}s{'':<10} {count:>10,} {percentage:>11.2f}% {est_space_mb:>13.1f} MB")
    
    return year_data, db_bytes, total_movies, avg_bytes_per_movie

def delete_by_year_range(start_year, end_year, avg_bytes_per_movie):
    """Delete movies within a year range"""
    print(f"\n[CLEANUP] Deleting movies from {start_year} to {end_year}")
    
    # Get movies to delete
    if end_year:
        movies_to_delete = Movie.objects.filter(year__gte=start_year, year__lte=end_year)
    else:
        movies_to_delete = Movie.objects.filter(year__gte=start_year)
    
    count = movies_to_delete.count()
    
    if count == 0:
        print("[INFO] No movies found in this year range")
        return 0
    
    # Estimate space savings
    est_space_mb = (count * avg_bytes_per_movie) / (1024 * 1024)
    
    print(f"  Found {count:,} movies to delete")
    print(f"  Estimated space savings: {est_space_mb:.1f} MB")
    
    # Show examples
    print(f"\n  Examples of movies to be deleted:")
    for movie in movies_to_delete[:15]:
        print(f"    - {movie.title} ({movie.year}) - Popularity: {movie.popularity:.1f}")
    
    if count > 15:
        print(f"    ... and {count - 15:,} more")
    
    # Confirm deletion
    print(f"\n  WARNING: This will permanently delete {count:,} movies and their streaming links!")
    confirm = input(f"  Type 'DELETE' to confirm: ").strip()
    
    if confirm == 'DELETE':
        # Get size before
        db_size_before, db_bytes_before = get_db_size()
        
        # Delete movies (streaming links will be deleted automatically via CASCADE)
        print(f"\n  Deleting {count:,} movies... This may take a few minutes...")
        movies_to_delete.delete()
        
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
        
        return count
    else:
        print("[CANCELED] No movies deleted")
        return 0

def main():
    """Main function"""
    print("\n" + "=" * 80)
    print("YEAR-BASED MOVIE CLEANUP TOOL")
    print("=" * 80)
    
    # Analyze by year
    year_data, db_bytes, total_movies, avg_bytes_per_movie = analyze_by_year()
    
    # Show quick options
    print("\n" + "=" * 80)
    print("QUICK DELETE OPTIONS")
    print("=" * 80)
    
    # Calculate estimates for common ranges
    before_2000 = Movie.objects.filter(year__lt=2000).count()
    before_2000_mb = (before_2000 * avg_bytes_per_movie) / (1024 * 1024)
    
    before_2005 = Movie.objects.filter(year__lt=2005).count()
    before_2005_mb = (before_2005 * avg_bytes_per_movie) / (1024 * 1024)
    
    before_2010 = Movie.objects.filter(year__lt=2010).count()
    before_2010_mb = (before_2010 * avg_bytes_per_movie) / (1024 * 1024)
    
    print(f"\n1. Delete all movies before 2000: {before_2000:,} movies (~{before_2000_mb:.1f} MB)")
    print(f"2. Delete all movies before 2005: {before_2005:,} movies (~{before_2005_mb:.1f} MB)")
    print(f"3. Delete all movies before 2010: {before_2010:,} movies (~{before_2010_mb:.1f} MB)")
    print(f"4. Custom year range")
    print(f"5. Exit")
    
    choice = input("\nEnter your choice (1-5): ").strip()
    
    if choice == '1':
        delete_by_year_range(0, 1999, avg_bytes_per_movie)
    elif choice == '2':
        delete_by_year_range(0, 2004, avg_bytes_per_movie)
    elif choice == '3':
        delete_by_year_range(0, 2009, avg_bytes_per_movie)
    elif choice == '4':
        print("\nCustom year range deletion:")
        try:
            start = int(input("  Enter start year (e.g., 1980): ").strip())
            end = int(input("  Enter end year (e.g., 1999): ").strip())
            
            if start > end:
                print("[ERROR] Start year must be before end year")
            else:
                delete_by_year_range(start, end, avg_bytes_per_movie)
        except ValueError:
            print("[ERROR] Please enter valid years")
    elif choice == '5':
        print("\n[OK] Exiting without changes")
    else:
        print("\n[ERROR] Invalid choice")

if __name__ == '__main__':
    main()
