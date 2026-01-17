"""
Database Cleanup and Analysis Script
Run this to analyze database usage and clean up unnecessary data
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
from streaming.models import Movie, StreamingLink, WatchHistory, UserWatchlist, UserFavorite, Review, MovieInteraction
from users.models import CustomUser
from django.utils import timezone
from datetime import timedelta

def get_table_size(table_name):
    """Get the size of a specific table in MB"""
    with connection.cursor() as cursor:
        cursor.execute(f"""
            SELECT 
                pg_size_pretty(pg_total_relation_size('{table_name}')) as size,
                pg_total_relation_size('{table_name}') as bytes
            FROM pg_class
            WHERE relname = '{table_name}';
        """)
        result = cursor.fetchone()
        return result if result else (None, 0)

def analyze_database():
    """Analyze database usage and print statistics"""
    print("=" * 80)
    print("DATABASE ANALYSIS REPORT")
    print("=" * 80)
    
    # Get total database size
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT pg_size_pretty(pg_database_size(current_database())) as size,
                   pg_database_size(current_database()) as bytes;
        """)
        db_size, db_bytes = cursor.fetchone()
        print(f"\n[DATABASE] TOTAL DATABASE SIZE: {db_size} ({db_bytes:,} bytes)")
        print(f"   Free Plan Limit: 500 MB (524,288,000 bytes)")
        print(f"   Overage: {(db_bytes - 524288000) / 1048576:.2f} MB")
    
    # Table sizes
    print("\n" + "=" * 80)
    print("TABLE SIZES")
    print("=" * 80)
    
    tables = [
        'streaming_movie',
        'streaming_streaminglink',
        'streaming_watchhistory',
        'streaming_userwatchlist',
        'streaming_userfavorite',
        'streaming_review',
        'streaming_movieinteraction',
        'users_customuser',
    ]
    
    table_data = []
    for table in tables:
        size, bytes_size = get_table_size(table)
        if size:
            table_data.append((table, size, bytes_size))
    
    # Sort by size
    table_data.sort(key=lambda x: x[2], reverse=True)
    
    for table, size, bytes_size in table_data:
        percentage = (bytes_size / db_bytes * 100) if db_bytes > 0 else 0
        print(f"  {table:40} {size:>15} ({percentage:>5.1f}%)")
    
    # Record counts
    print("\n" + "=" * 80)
    print("RECORD COUNTS")
    print("=" * 80)
    
    movie_count = Movie.objects.count()
    link_count = StreamingLink.objects.count()
    watch_history_count = WatchHistory.objects.count()
    watchlist_count = UserWatchlist.objects.count()
    favorite_count = UserFavorite.objects.count()
    review_count = Review.objects.count()
    interaction_count = MovieInteraction.objects.count()
    user_count = CustomUser.objects.count()
    
    print(f"  Movies/Series:        {movie_count:>10,}")
    print(f"  Streaming Links:      {link_count:>10,}")
    print(f"  Watch History:        {watch_history_count:>10,}")
    print(f"  Watchlist Items:      {watchlist_count:>10,}")
    print(f"  Favorites:            {favorite_count:>10,}")
    print(f"  Reviews:              {review_count:>10,}")
    print(f"  Interactions:         {interaction_count:>10,}")
    print(f"  Users:                {user_count:>10,}")
    
    # Watch History Analysis
    print("\n" + "=" * 80)
    print("WATCH HISTORY ANALYSIS")
    print("=" * 80)
    
    users_with_history = WatchHistory.objects.values('user').distinct().count()
    print(f"  Users with watch history: {users_with_history}")
    
    if watch_history_count > 0:
        # Get per-user watch history counts
        user_history_counts = WatchHistory.objects.values('user').annotate(
            count=Count('id')
        ).order_by('-count')[:10]
        
        print(f"\n  Top 10 users by watch history count:")
        for item in user_history_counts:
            user_email = CustomUser.objects.get(id=item['user']).email
            print(f"    {user_email:40} {item['count']:>5} items")
        
        # Old watch history
        thirty_days_ago = timezone.now() - timedelta(days=30)
        sixty_days_ago = timezone.now() - timedelta(days=60)
        ninety_days_ago = timezone.now() - timedelta(days=90)
        
        old_30 = WatchHistory.objects.filter(last_watched__lt=thirty_days_ago).count()
        old_60 = WatchHistory.objects.filter(last_watched__lt=sixty_days_ago).count()
        old_90 = WatchHistory.objects.filter(last_watched__lt=ninety_days_ago).count()
        
        print(f"\n  Watch history older than:")
        print(f"    30 days: {old_30:>10,} items")
        print(f"    60 days: {old_60:>10,} items")
        print(f"    90 days: {old_90:>10,} items")
    
    # Movie Analysis
    print("\n" + "=" * 80)
    print("MOVIE/SERIES ANALYSIS")
    print("=" * 80)
    
    movies_with_links = Movie.objects.filter(has_active_links=True).count()
    movies_without_links = Movie.objects.filter(has_active_links=False).count()
    inactive_links = StreamingLink.objects.filter(is_active=False).count()
    
    print(f"  Movies with active links:     {movies_with_links:>10,}")
    print(f"  Movies without active links:  {movies_without_links:>10,}")
    print(f"  Inactive streaming links:     {inactive_links:>10,}")
    
    # Check for duplicates
    duplicates = Movie.objects.values('title', 'year').annotate(
        count=Count('imdb_id')
    ).filter(count__gt=1)
    
    print(f"  Potential duplicates:         {duplicates.count():>10,}")
    
    # Movies never watched
    watched_movie_ids = WatchHistory.objects.values_list('movie_id', flat=True).distinct()
    never_watched = Movie.objects.exclude(imdb_id__in=watched_movie_ids).count()
    print(f"  Movies never watched:         {never_watched:>10,} (INFO ONLY - will NOT delete)")
    
    # Check for large text fields
    print("\n" + "=" * 80)
    print("POTENTIAL OPTIMIZATIONS")
    print("=" * 80)
    
    # Check if posters are stored as base64 or URLs
    movies_with_long_posters = Movie.objects.filter(
        poster_url__startswith='data:'
    ).count()
    
    if movies_with_long_posters > 0:
        print(f"  [WARNING] {movies_with_long_posters} movies have base64-encoded posters (should use URLs)")
    else:
        print(f"  [OK] All movies use poster URLs (good!)")
    
    # Check synopsis length
    long_synopsis = Movie.objects.filter(synopsis__isnull=False).extra(
        where=["LENGTH(synopsis) > 1000"]
    ).count()
    
    if long_synopsis > 0:
        print(f"  [INFO] {long_synopsis} movies have synopsis longer than 1000 chars")
    
    print("\n" + "=" * 80)

def cleanup_watch_history(keep_per_user=8):
    """
    Keep only the most recent N watch history items per user
    """
    print(f"\n[CLEANUP] CLEANING UP WATCH HISTORY (keeping {keep_per_user} per user)...")
    
    users = CustomUser.objects.all()
    total_deleted = 0
    
    for user in users:
        # Get all watch history for this user, ordered by last_watched
        history_items = WatchHistory.objects.filter(user=user).order_by('-last_watched')
        
        # Get IDs to delete (everything after the first N)
        if history_items.count() > keep_per_user:
            ids_to_keep = list(history_items.values_list('id', flat=True)[:keep_per_user])
            items_to_delete = WatchHistory.objects.filter(user=user).exclude(id__in=ids_to_keep)
            
            count = items_to_delete.count()
            if count > 0:
                items_to_delete.delete()
                total_deleted += count
                print(f"  Deleted {count} old items for {user.email}")
    
    print(f"[OK] Deleted {total_deleted} old watch history items")
    return total_deleted


def cleanup_old_watch_history(days=60):
    """
    Delete watch history older than N days
    """
    print(f"\n[CLEANUP] CLEANING UP WATCH HISTORY OLDER THAN {days} DAYS...")
    
    cutoff_date = timezone.now() - timedelta(days=days)
    old_items = WatchHistory.objects.filter(last_watched__lt=cutoff_date)
    count = old_items.count()
    
    if count > 0:
        old_items.delete()
        print(f"[OK] Deleted {count} watch history items older than {days} days")
    else:
        print(f"[OK] No watch history items older than {days} days")
    
    return count

def cleanup_movies_without_links():
    """
    Delete movies that have no active streaming links
    """
    print(f"\n[CLEANUP] CLEANING UP MOVIES WITHOUT ACTIVE LINKS...")
    
    movies_to_delete = Movie.objects.filter(has_active_links=False)
    count = movies_to_delete.count()
    
    if count > 0:
        print(f"  Found {count} movies without active links")
        movies_to_delete.delete()
        print(f"[OK] Deleted {count} movies without active links")
    else:
        print(f"[OK] No movies without active links")
    
    return count

def cleanup_inactive_links():
    """
    Delete inactive streaming links
    """
    print(f"\n[CLEANUP] CLEANING UP INACTIVE STREAMING LINKS...")
    
    inactive = StreamingLink.objects.filter(is_active=False)
    count = inactive.count()
    
    if count > 0:
        inactive.delete()
        print(f"[OK] Deleted {count} inactive streaming links")
    else:
        print(f"[OK] No inactive streaming links")
    
    return count

def cleanup_duplicates():
    """
    Remove duplicate movies (same title and year)
    """
    print(f"\n[CLEANUP] CHECKING FOR DUPLICATE MOVIES...")
    
    duplicates = Movie.objects.values('title', 'year').annotate(
        count=Count('imdb_id')
    ).filter(count__gt=1)
    
    total_deleted = 0
    
    for dup in duplicates:
        # Get all movies with this title and year
        movies = Movie.objects.filter(
            title=dup['title'],
            year=dup['year']
        ).order_by('-has_active_links', '-popularity')
        
        # Keep the first one (best one), delete the rest
        if movies.count() > 1:
            best_movie_id = movies.first().imdb_id
            movies_to_delete = Movie.objects.filter(
                title=dup['title'],
                year=dup['year']
            ).exclude(imdb_id=best_movie_id)
            
            count = movies_to_delete.count()
            
            if count > 0:
                print(f"  Deleting {count} duplicates of '{dup['title']}' ({dup['year']})")
                movies_to_delete.delete()
                total_deleted += count
    
    if total_deleted > 0:
        print(f"[OK] Deleted {total_deleted} duplicate movies")
    else:
        print(f"[OK] No duplicate movies found")
    
    return total_deleted

def main():
    """Main cleanup function"""
    print("\n" + "=" * 80)
    print("STARTING DATABASE CLEANUP")
    print("=" * 80)
    
    # First, analyze the database
    analyze_database()
    
    # Ask for confirmation
    print("\n" + "=" * 80)
    print("CLEANUP OPTIONS")
    print("=" * 80)
    print("1. Limit watch history to 8 items per user")
    print("2. Delete watch history older than 60 days")
    print("3. Delete movies without active links")
    print("4. Delete inactive streaming links")
    print("5. Remove duplicate movies")
    print("6. Run ALL cleanup operations")
    print("7. Skip cleanup (analysis only)")
    
    choice = input("\nEnter your choice (1-7): ").strip()
    
    if choice == '1':
        cleanup_watch_history(keep_per_user=8)
    elif choice == '2':
        cleanup_old_watch_history(days=60)
    elif choice == '3':
        cleanup_movies_without_links()
    elif choice == '4':
        cleanup_inactive_links()
    elif choice == '5':
        cleanup_duplicates()
    elif choice == '6':
        cleanup_watch_history(keep_per_user=8)
        cleanup_old_watch_history(days=60)
        cleanup_movies_without_links()
        cleanup_inactive_links()
        cleanup_duplicates()
    elif choice == '7':
        print("\n[OK] Skipping cleanup")
    else:
        print("\n[ERROR] Invalid choice")
        return
    
    # Run analysis again to see the difference
    if choice != '7':
        print("\n" + "=" * 80)
        print("POST-CLEANUP ANALYSIS")
        print("=" * 80)
        analyze_database()
    
    print("\n[OK] Done!")

if __name__ == '__main__':
    main()
