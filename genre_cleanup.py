"""
Genre Analysis and Cleanup Script
Analyzes genres and allows deletion of unpopular genres like News, Talk, Soap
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
from collections import Counter

def analyze_genres():
    """Analyze all genres and their counts"""
    print("=" * 80)
    print("GENRE ANALYSIS")
    print("=" * 80)
    
    # Get all movies with their genres
    movies = Movie.objects.all()
    
    # Count genres
    genre_counter = Counter()
    
    for movie in movies:
        if movie.genre_list:
            genres = [g.strip() for g in movie.genre_list.split(',')]
            for genre in genres:
                if genre:  # Skip empty strings
                    genre_counter[genre] += 1
    
    # Sort by count
    sorted_genres = sorted(genre_counter.items(), key=lambda x: x[1], reverse=True)
    
    print(f"\nTotal unique genres: {len(sorted_genres)}")
    print(f"\nGenre breakdown (sorted by count):\n")
    print(f"{'Genre':<30} {'Count':>10} {'% of Total':>12}")
    print("-" * 55)
    
    total_movies = Movie.objects.count()
    
    for genre, count in sorted_genres:
        percentage = (count / total_movies * 100) if total_movies > 0 else 0
        print(f"{genre:<30} {count:>10,} {percentage:>11.2f}%")
    
    return sorted_genres

def delete_by_genre(genres_to_delete):
    """Delete all movies that contain ANY of the specified genres"""
    print(f"\n[CLEANUP] Deleting movies with genres: {', '.join(genres_to_delete)}")
    
    # Find movies that contain any of these genres
    query = Q()
    for genre in genres_to_delete:
        query |= Q(genre_list__icontains=genre)
    
    movies_to_delete = Movie.objects.filter(query)
    count = movies_to_delete.count()
    
    if count > 0:
        print(f"  Found {count:,} movies to delete")
        
        # Show some examples
        print(f"\n  Examples of movies to be deleted:")
        for movie in movies_to_delete[:10]:
            print(f"    - {movie.title} ({movie.year}) - Genres: {movie.genre_list}")
        
        if count > 10:
            print(f"    ... and {count - 10:,} more")
        
        confirm = input(f"\n  Are you sure you want to delete {count:,} movies? (yes/no): ").strip().lower()
        
        if confirm == 'yes':
            # Get size before deletion
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT pg_size_pretty(pg_database_size(current_database())) as size,
                           pg_database_size(current_database()) as bytes;
                """)
                db_size_before, db_bytes_before = cursor.fetchone()
            
            movies_to_delete.delete()
            print(f"[OK] Deleted {count:,} movies")
            
            # Get size after deletion
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT pg_size_pretty(pg_database_size(current_database())) as size,
                           pg_database_size(current_database()) as bytes;
                """)
                db_size_after, db_bytes_after = cursor.fetchone()
            
            space_freed = (db_bytes_before - db_bytes_after) / (1024 * 1024)  # Convert to MB
            print(f"[OK] Space freed: {space_freed:.2f} MB")
            print(f"[OK] Database size: {db_size_before} -> {db_size_after}")
        else:
            print("[CANCELED] No movies deleted")
    else:
        print(f"[OK] No movies found with these genres")
    
    return count

def delete_low_popularity(min_popularity=5.0):
    """Delete movies with popularity below threshold"""
    print(f"\n[CLEANUP] Deleting movies with popularity < {min_popularity}")
    
    movies_to_delete = Movie.objects.filter(popularity__lt=min_popularity)
    count = movies_to_delete.count()
    
    if count > 0:
        print(f"  Found {count:,} movies with low popularity")
        
        confirm = input(f"\n  Delete {count:,} unpopular movies? (yes/no): ").strip().lower()
        
        if confirm == 'yes':
            movies_to_delete.delete()
            print(f"[OK] Deleted {count:,} unpopular movies")
        else:
            print("[CANCELED] No movies deleted")
    else:
        print(f"[OK] No movies with popularity < {min_popularity}")
    
    return count

def delete_old_movies(max_year=2000):
    """Delete movies older than specified year"""
    print(f"\n[CLEANUP] Deleting movies from before {max_year}")
    
    movies_to_delete = Movie.objects.filter(year__lt=max_year)
    count = movies_to_delete.count()
    
    if count > 0:
        print(f"  Found {count:,} movies from before {max_year}")
        
        confirm = input(f"\n  Delete {count:,} old movies? (yes/no): ").strip().lower()
        
        if confirm == 'yes':
            movies_to_delete.delete()
            print(f"[OK] Deleted {count:,} old movies")
        else:
            print("[CANCELED] No movies deleted")
    else:
        print(f"[OK] No movies from before {max_year}")
    
    return count

def main():
    """Main function"""
    print("\n" + "=" * 80)
    print("GENRE ANALYSIS AND CLEANUP")
    print("=" * 80)
    
    # Analyze genres
    genres = analyze_genres()
    
    # Cleanup options
    print("\n" + "=" * 80)
    print("CLEANUP OPTIONS")
    print("=" * 80)
    print("1. Delete specific genres (e.g., News, Talk, Soap)")
    print("2. Delete movies with popularity < 5.0")
    print("3. Delete movies from before 2000")
    print("4. Delete movies from before 2010")
    print("5. Custom genre deletion")
    print("6. Exit")
    
    choice = input("\nEnter your choice (1-6): ").strip()
    
    if choice == '1':
        # Common unpopular genres
        unpopular_genres = ['News', 'Talk', 'Soap', 'Reality']
        print(f"\nSuggested genres to delete: {', '.join(unpopular_genres)}")
        
        # Check if these genres exist
        existing = []
        for genre in unpopular_genres:
            count = Movie.objects.filter(genre_list__icontains=genre).count()
            if count > 0:
                existing.append(f"{genre} ({count:,})")
        
        if existing:
            print(f"Found: {', '.join(existing)}")
            delete_by_genre(unpopular_genres)
        else:
            print("None of these genres found in database")
    
    elif choice == '2':
        delete_low_popularity(min_popularity=5.0)
    
    elif choice == '3':
        delete_old_movies(max_year=2000)
    
    elif choice == '4':
        delete_old_movies(max_year=2010)
    
    elif choice == '5':
        genres_input = input("\nEnter genres to delete (comma-separated): ").strip()
        genres_to_delete = [g.strip() for g in genres_input.split(',')]
        delete_by_genre(genres_to_delete)
    
    elif choice == '6':
        print("\n[OK] Exiting")
    
    else:
        print("\n[ERROR] Invalid choice")

if __name__ == '__main__':
    main()
