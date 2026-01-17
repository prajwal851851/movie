"""
Smart Movie Cleanup Script
Analyzes and deletes movies based on various criteria to reduce database size
"""
import os
import sys
import django

# Setup Django environment
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'movie_scrape.settings')
django.setup()

from django.db import connection
from django.db.models import Count, Q
from streaming.models import Movie, StreamingLink

def get_db_size():
    """Get current database size"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT pg_size_pretty(pg_database_size(current_database())) as size,
                   pg_database_size(current_database()) as bytes;
        """)
        return cursor.fetchone()

def estimate_space_savings(movie_count, total_movies, total_db_bytes):
    """Estimate space savings based on movie count"""
    # Assume movies table is 84.8% of database
    movies_table_bytes = total_db_bytes * 0.848
    
    # Calculate average bytes per movie
    avg_bytes_per_movie = movies_table_bytes / total_movies if total_movies > 0 else 0
    
    # Estimate space saved
    estimated_bytes_saved = movie_count * avg_bytes_per_movie
    estimated_mb_saved = estimated_bytes_saved / (1024 * 1024)
    
    return estimated_mb_saved

def analyze_cleanup_options():
    """Analyze all cleanup options and show estimates"""
    print("=" * 80)
    print("SMART CLEANUP ANALYSIS")
    print("=" * 80)
    
    # Get current database size
    db_size, db_bytes = get_db_size()
    total_movies = Movie.objects.count()
    
    print(f"\nCurrent Database Size: {db_size} ({db_bytes:,} bytes)")
    print(f"Free Plan Limit: 500 MB (524,288,000 bytes)")
    print(f"Overage: {(db_bytes - 524288000) / 1048576:.2f} MB")
    print(f"Total Movies: {total_movies:,}")
    
    print("\n" + "=" * 80)
    print("CLEANUP OPTIONS & ESTIMATES")
    print("=" * 80)
    
    options = []
    
    # Option 1: Delete old movies (before 2010)
    old_2010 = Movie.objects.filter(year__lt=2010).count()
    savings_2010 = estimate_space_savings(old_2010, total_movies, db_bytes)
    options.append({
        'num': 1,
        'name': 'Delete movies before 2010',
        'count': old_2010,
        'savings': savings_2010,
        'query': Q(year__lt=2010)
    })
    
    # Option 2: Delete old movies (before 2005)
    old_2005 = Movie.objects.filter(year__lt=2005).count()
    savings_2005 = estimate_space_savings(old_2005, total_movies, db_bytes)
    options.append({
        'num': 2,
        'name': 'Delete movies before 2005',
        'count': old_2005,
        'savings': savings_2005,
        'query': Q(year__lt=2005)
    })
    
    # Option 3: Delete unpopular movies (popularity < 3.0)
    unpopular_3 = Movie.objects.filter(popularity__lt=3.0).count()
    savings_unpop3 = estimate_space_savings(unpopular_3, total_movies, db_bytes)
    options.append({
        'num': 3,
        'name': 'Delete movies with popularity < 3.0',
        'count': unpopular_3,
        'savings': savings_unpop3,
        'query': Q(popularity__lt=3.0)
    })
    
    # Option 4: Delete unpopular movies (popularity < 5.0)
    unpopular_5 = Movie.objects.filter(popularity__lt=5.0).count()
    savings_unpop5 = estimate_space_savings(unpopular_5, total_movies, db_bytes)
    options.append({
        'num': 4,
        'name': 'Delete movies with popularity < 5.0',
        'count': unpopular_5,
        'savings': savings_unpop5,
        'query': Q(popularity__lt=5.0)
    })
    
    # Option 5: Delete documentaries
    documentaries = Movie.objects.filter(genre_list__icontains='Documentary').count()
    savings_docs = estimate_space_savings(documentaries, total_movies, db_bytes)
    options.append({
        'num': 5,
        'name': 'Delete all Documentaries',
        'count': documentaries,
        'savings': savings_docs,
        'query': Q(genre_list__icontains='Documentary')
    })
    
    # Option 6: Delete TV Movies
    tv_movies = Movie.objects.filter(genre_list__icontains='TV Movie').count()
    savings_tv = estimate_space_savings(tv_movies, total_movies, db_bytes)
    options.append({
        'num': 6,
        'name': 'Delete all TV Movies',
        'count': tv_movies,
        'savings': savings_tv,
        'query': Q(genre_list__icontains='TV Movie')
    })
    
    # Option 7: Combination - Old + Unpopular
    combo1 = Movie.objects.filter(Q(year__lt=2010) | Q(popularity__lt=3.0)).count()
    savings_combo1 = estimate_space_savings(combo1, total_movies, db_bytes)
    options.append({
        'num': 7,
        'name': 'Delete movies before 2010 OR popularity < 3.0',
        'count': combo1,
        'savings': savings_combo1,
        'query': Q(year__lt=2010) | Q(popularity__lt=3.0)
    })
    
    # Option 8: Aggressive combination
    combo2 = Movie.objects.filter(
        Q(year__lt=2005) | 
        Q(popularity__lt=2.0) |
        (Q(genre_list__icontains='Documentary') & Q(popularity__lt=5.0))
    ).count()
    savings_combo2 = estimate_space_savings(combo2, total_movies, db_bytes)
    options.append({
        'num': 8,
        'name': 'Aggressive: Before 2005 OR popularity < 2.0 OR (Documentary AND popularity < 5.0)',
        'count': combo2,
        'savings': savings_combo2,
        'query': Q(year__lt=2005) | Q(popularity__lt=2.0) | (Q(genre_list__icontains='Documentary') & Q(popularity__lt=5.0))
    })
    
    # Option 9: Super aggressive
    combo3 = Movie.objects.filter(
        Q(year__lt=2010) | Q(popularity__lt=5.0)
    ).count()
    savings_combo3 = estimate_space_savings(combo3, total_movies, db_bytes)
    options.append({
        'num': 9,
        'name': 'Super Aggressive: Before 2010 OR popularity < 5.0',
        'count': combo3,
        'savings': savings_combo3,
        'query': Q(year__lt=2010) | Q(popularity__lt=5.0)
    })
    
    # Display options
    print(f"\n{'#':<3} {'Option':<70} {'Movies':<12} {'Est. Savings':<15} {'Will Fix?':<10}")
    print("-" * 115)
    
    for opt in options:
        will_fix = "YES" if opt['savings'] >= 117 else "MAYBE" if opt['savings'] >= 80 else "NO"
        color = "[OK]" if will_fix == "YES" else "[WARN]" if will_fix == "MAYBE" else "[INFO]"
        print(f"{opt['num']:<3} {opt['name']:<70} {opt['count']:>10,} {opt['savings']:>13.1f} MB {color:>10}")
    
    print("\n" + "=" * 80)
    
    return options, db_bytes, total_movies

def delete_movies(query, option_name):
    """Delete movies matching the query"""
    print(f"\n[CLEANUP] {option_name}")
    
    # Get movies to delete
    movies_to_delete = Movie.objects.filter(query)
    count = movies_to_delete.count()
    
    if count == 0:
        print("[INFO] No movies match this criteria")
        return 0
    
    print(f"  Found {count:,} movies to delete")
    
    # Show examples
    print(f"\n  Examples of movies to be deleted:")
    for movie in movies_to_delete[:10]:
        print(f"    - {movie.title} ({movie.year}) - Popularity: {movie.popularity:.1f} - Genres: {movie.genre_list[:50]}")
    
    if count > 10:
        print(f"    ... and {count - 10:,} more")
    
    # Confirm deletion
    confirm = input(f"\n  Are you SURE you want to delete {count:,} movies? Type 'DELETE' to confirm: ").strip()
    
    if confirm == 'DELETE':
        # Get size before
        db_size_before, db_bytes_before = get_db_size()
        
        # Delete movies
        print(f"\n  Deleting {count:,} movies... This may take a few minutes...")
        movies_to_delete.delete()
        
        # Get size after
        db_size_after, db_bytes_after = get_db_size()
        
        # Calculate actual space freed
        space_freed = (db_bytes_before - db_bytes_after) / (1024 * 1024)
        
        print(f"\n[OK] Successfully deleted {count:,} movies")
        print(f"[OK] Database size: {db_size_before} -> {db_size_after}")
        print(f"[OK] Space freed: {space_freed:.2f} MB")
        
        # Check if under limit
        if db_bytes_after < 524288000:
            print(f"\n[SUCCESS] You are now UNDER the 500 MB limit!")
        else:
            overage = (db_bytes_after - 524288000) / (1024 * 1024)
            print(f"\n[WARN] Still {overage:.2f} MB over the limit. Consider running another cleanup.")
        
        return count
    else:
        print("[CANCELED] No movies deleted")
        return 0

def main():
    """Main function"""
    print("\n" + "=" * 80)
    print("SMART MOVIE CLEANUP TOOL")
    print("=" * 80)
    
    # Analyze options
    options, db_bytes, total_movies = analyze_cleanup_options()
    
    # Get user choice
    print("\nChoose an option (1-9) or 0 to exit:")
    choice = input("Enter your choice: ").strip()
    
    if choice == '0':
        print("\n[OK] Exiting without changes")
        return
    
    try:
        choice_num = int(choice)
        if 1 <= choice_num <= len(options):
            selected = options[choice_num - 1]
            delete_movies(selected['query'], selected['name'])
        else:
            print("\n[ERROR] Invalid choice")
    except ValueError:
        print("\n[ERROR] Please enter a number")

if __name__ == '__main__':
    main()
