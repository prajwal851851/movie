"""
Validate Streaming Links and Delete Broken Movies
Checks all movies/series for working vidsrc links and deletes those with no working links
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
import requests
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

def get_db_size():
    """Get current database size"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT pg_size_pretty(pg_database_size(current_database())) as size,
                   pg_database_size(current_database()) as bytes;
        """)
        return cursor.fetchone()

def validate_vidsrc_link(imdb_id, content_type):
    """
    Validate if vidsrc link works for a movie/series
    Uses EXACT same logic as your spider:
    1. Status must be 200
    2. Content length must be >= 6000 bytes (success is ~13kb, error is ~1kb)
    3. No "unavailable" markers in HTML content
    
    Returns True if link works, False if unavailable
    """
    try:
        # Build vidsrc URL (same logic as your spider)
        if content_type == 'movie':
            url = f"https://vidsrc.to/embed/movie/{imdb_id}"
        else:
            url = f"https://vidsrc.to/embed/tv/{imdb_id}"
        
        # Make request with timeout
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        
        response = requests.get(url, headers=headers, timeout=10, allow_redirects=True)
        
        # Get HTML content and length
        html_content = response.text.lower()
        content_len = len(response.text)
        
        # Markers that indicate the media is unavailable (EXACT same list as spider)
        unavailable_markers = [
            "media is unavailable",
            "this video is not available",
            "video not found",
            "no link found",
            "at the moment",
            "unavailable",
            "404 not found",
            "could not find",
            "content not available",
            "please try again later"
        ]
        
        # Check for unavailable markers in HTML
        is_unavailable = any(marker in html_content for marker in unavailable_markers)
        
        # STRICT VALIDATION (same as spider):
        # 1. Status must be 200
        # 2. Content must be >= 6000 bytes (success is ~13kb, error is ~1kb)
        # 3. No "unavailable" markers in HTML
        if response.status_code != 200 or content_len < 6000 or is_unavailable:
            return False
        
        return True
        
    except requests.exceptions.Timeout:
        return False  # Treat timeout as unavailable
    except requests.exceptions.RequestException:
        return False  # Treat other errors as unavailable
    except Exception:
        return False

def validate_movie_batch(movies, batch_num, total_batches):
    """Validate a batch of movies"""
    results = []
    
    for i, movie in enumerate(movies, 1):
        print(f"  Batch {batch_num}/{total_batches} - Checking {i}/{len(movies)}: {movie.title} ({movie.year})")
        
        is_valid = validate_vidsrc_link(movie.imdb_id, movie.content_type)
        results.append({
            'movie': movie,
            'is_valid': is_valid
        })
        
        # Small delay to avoid rate limiting
        time.sleep(0.5)
    
    return results

def validate_all_movies(sample_size=None, use_threading=False):
    """
    Validate all movies in database
    If sample_size is provided, only check a random sample
    """
    print("=" * 80)
    print("VALIDATING STREAMING LINKS")
    print("=" * 80)
    
    # Get all movies
    if sample_size:
        movies = list(Movie.objects.order_by('?')[:sample_size])
        print(f"\nValidating SAMPLE of {sample_size:,} random movies...")
    else:
        movies = list(Movie.objects.all())
        print(f"\nValidating ALL {len(movies):,} movies...")
    
    print("This will take a while. Please be patient...\n")
    
    broken_movies = []
    working_movies = []
    
    if use_threading:
        # Split into batches for threading
        batch_size = 100
        batches = [movies[i:i + batch_size] for i in range(0, len(movies), batch_size)]
        
        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = []
            for i, batch in enumerate(batches, 1):
                future = executor.submit(validate_movie_batch, batch, i, len(batches))
                futures.append(future)
            
            for future in as_completed(futures):
                batch_results = future.result()
                for result in batch_results:
                    if result['is_valid']:
                        working_movies.append(result['movie'])
                    else:
                        broken_movies.append(result['movie'])
    else:
        # Sequential validation (safer, slower)
        for i, movie in enumerate(movies, 1):
            print(f"  Checking {i}/{len(movies)}: {movie.title} ({movie.year}) [{movie.content_type}]")
            
            is_valid = validate_vidsrc_link(movie.imdb_id, movie.content_type)
            
            if is_valid:
                working_movies.append(movie)
                print(f"    ✓ Working")
            else:
                broken_movies.append(movie)
                print(f"    ✗ Broken (Media unavailable)")
            
            # Progress update every 100 movies
            if i % 100 == 0:
                broken_pct = (len(broken_movies) / i * 100) if i > 0 else 0
                print(f"\n  Progress: {i}/{len(movies)} ({i/len(movies)*100:.1f}%)")
                print(f"  Broken so far: {len(broken_movies)} ({broken_pct:.1f}%)\n")
    
    return broken_movies, working_movies

def delete_broken_movies(broken_movies, db_bytes, total_movies):
    """Delete movies with broken links"""
    count = len(broken_movies)
    
    if count == 0:
        print("\n[OK] No broken movies found!")
        return 0
    
    # Estimate space savings
    movies_table_bytes = db_bytes * 0.848
    avg_bytes_per_movie = movies_table_bytes / total_movies if total_movies > 0 else 0
    est_space_mb = (count * avg_bytes_per_movie) / (1024 * 1024)
    
    print(f"\n[CLEANUP] Found {count:,} movies with broken streaming links")
    print(f"  Estimated space savings: {est_space_mb:.1f} MB")
    
    # Show examples
    print(f"\n  Examples of broken movies:")
    for movie in broken_movies[:20]:
        print(f"    - {movie.title} ({movie.year}) - {movie.content_type}")
    
    if count > 20:
        print(f"    ... and {count - 20:,} more")
    
    # Confirm deletion
    print(f"\n  WARNING: This will permanently delete {count:,} movies with broken links!")
    confirm = input(f"  Type 'DELETE' to confirm: ").strip()
    
    if confirm == 'DELETE':
        # Get size before
        db_size_before, db_bytes_before = get_db_size()
        
        # Delete movies
        print(f"\n  Deleting {count:,} broken movies... This may take a few minutes...")
        
        movie_ids = [m.imdb_id for m in broken_movies]
        Movie.objects.filter(imdb_id__in=movie_ids).delete()
        
        # Get size after
        db_size_after, db_bytes_after = get_db_size()
        
        # Calculate actual space freed
        space_freed = (db_bytes_before - db_bytes_after) / (1024 * 1024)
        
        print(f"\n[OK] Successfully deleted {count:,} broken movies")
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
    print("STREAMING LINK VALIDATOR & CLEANUP")
    print("=" * 80)
    
    # Get current database size
    db_size, db_bytes = get_db_size()
    total_movies = Movie.objects.count()
    
    print(f"\nCurrent Database Size: {db_size} ({db_bytes:,} bytes)")
    print(f"Free Plan Limit: 500 MB (524,288,000 bytes)")
    print(f"Overage: {(db_bytes - 524288000) / 1048576:.2f} MB")
    print(f"Total Movies: {total_movies:,}")
    
    print("\n" + "=" * 80)
    print("VALIDATION OPTIONS")
    print("=" * 80)
    print("\n1. Validate SAMPLE (1,000 movies) - Quick test (~10 minutes)")
    print("2. Validate SAMPLE (5,000 movies) - Better estimate (~45 minutes)")
    print("3. Validate ALL movies - Complete scan (VERY SLOW - hours)")
    print("4. Exit")
    
    choice = input("\nEnter your choice (1-4): ").strip()
    
    if choice == '1':
        broken, working = validate_all_movies(sample_size=1000)
        
        # Extrapolate to full database
        total_checked = len(broken) + len(working)
        broken_pct = (len(broken) / total_checked * 100) if total_checked > 0 else 0
        estimated_broken_total = int(total_movies * (len(broken) / total_checked))
        
        print(f"\n" + "=" * 80)
        print("SAMPLE RESULTS")
        print("=" * 80)
        print(f"  Checked: {total_checked:,} movies")
        print(f"  Working: {len(working):,} ({100-broken_pct:.1f}%)")
        print(f"  Broken: {len(broken):,} ({broken_pct:.1f}%)")
        print(f"\n  ESTIMATED for full database:")
        print(f"  Total broken movies: ~{estimated_broken_total:,}")
        print(f"  Estimated space savings: ~{(estimated_broken_total * 0.848 * db_bytes / total_movies) / (1024 * 1024):.1f} MB")
        
        proceed = input(f"\nDo you want to validate ALL movies now? (yes/no): ").strip().lower()
        if proceed == 'yes':
            broken, working = validate_all_movies()
            delete_broken_movies(broken, db_bytes, total_movies)
    
    elif choice == '2':
        broken, working = validate_all_movies(sample_size=5000)
        
        # Extrapolate to full database
        total_checked = len(broken) + len(working)
        broken_pct = (len(broken) / total_checked * 100) if total_checked > 0 else 0
        estimated_broken_total = int(total_movies * (len(broken) / total_checked))
        
        print(f"\n" + "=" * 80)
        print("SAMPLE RESULTS")
        print("=" * 80)
        print(f"  Checked: {total_checked:,} movies")
        print(f"  Working: {len(working):,} ({100-broken_pct:.1f}%)")
        print(f"  Broken: {len(broken):,} ({broken_pct:.1f}%)")
        print(f"\n  ESTIMATED for full database:")
        print(f"  Total broken movies: ~{estimated_broken_total:,}")
        print(f"  Estimated space savings: ~{(estimated_broken_total * 0.848 * db_bytes / total_movies) / (1024 * 1024):.1f} MB")
        
        proceed = input(f"\nDo you want to validate ALL movies now? (yes/no): ").strip().lower()
        if proceed == 'yes':
            broken, working = validate_all_movies()
            delete_broken_movies(broken, db_bytes, total_movies)
    
    elif choice == '3':
        print("\n⚠️  WARNING: Validating 154K+ movies will take MANY HOURS!")
        print("   Consider running this overnight or using a sample first.")
        confirm = input("\nAre you sure? (yes/no): ").strip().lower()
        
        if confirm == 'yes':
            broken, working = validate_all_movies()
            delete_broken_movies(broken, db_bytes, total_movies)
    
    elif choice == '4':
        print("\n[OK] Exiting")
    
    else:
        print("\n[ERROR] Invalid choice")

if __name__ == '__main__':
    main()
