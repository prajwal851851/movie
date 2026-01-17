"""
Analyze Movie Table Field Sizes
Shows which fields in the Movie table are consuming the most space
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
import json

def analyze_field_sizes():
    """Analyze average size of each field in Movie table"""
    print("=" * 80)
    print("MOVIE TABLE FIELD SIZE ANALYSIS")
    print("=" * 80)
    
    # Get current stats
    total_movies = Movie.objects.count()
    
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT pg_size_pretty(pg_total_relation_size('streaming_movie')) as size,
                   pg_total_relation_size('streaming_movie') as bytes;
        """)
        table_size, table_bytes = cursor.fetchone()
    
    print(f"\nTotal Movies: {total_movies:,}")
    print(f"Table Size: {table_size} ({table_bytes:,} bytes)")
    print(f"Average per movie: {table_bytes / total_movies:.1f} bytes")
    
    # Sample 1000 movies to analyze field sizes
    print("\n" + "=" * 80)
    print("ANALYZING SAMPLE OF 1,000 MOVIES")
    print("=" * 80)
    
    movies = Movie.objects.all()[:1000]
    
    field_sizes = {
        'imdb_id': [],
        'title': [],
        'year': [],
        'synopsis': [],
        'poster_url': [],
        'source_url': [],
        'source_site': [],
        'content_type': [],
        'status': [],
        'metadata': [],
        'genre_list': [],
        'popularity': [],
        'imdb_rating': [],
    }
    
    for movie in movies:
        field_sizes['imdb_id'].append(len(movie.imdb_id) if movie.imdb_id else 0)
        field_sizes['title'].append(len(movie.title) if movie.title else 0)
        field_sizes['year'].append(8)  # Integer size
        field_sizes['synopsis'].append(len(movie.synopsis) if movie.synopsis else 0)
        field_sizes['poster_url'].append(len(movie.poster_url) if movie.poster_url else 0)
        field_sizes['source_url'].append(len(movie.source_url) if movie.source_url else 0)
        field_sizes['source_site'].append(len(movie.source_site) if movie.source_site else 0)
        field_sizes['content_type'].append(len(movie.content_type) if movie.content_type else 0)
        field_sizes['status'].append(len(movie.status) if movie.status else 0)
        field_sizes['metadata'].append(len(json.dumps(movie.metadata)) if movie.metadata else 0)
        field_sizes['genre_list'].append(len(movie.genre_list) if movie.genre_list else 0)
        field_sizes['popularity'].append(8)  # Float size
        field_sizes['imdb_rating'].append(8)  # Float size
    
    # Calculate averages
    print(f"\n{'Field':<20} {'Avg Size (bytes)':>18} {'% of Total':>12} {'Est. Total MB':>15}")
    print("-" * 70)
    
    total_avg = sum(sum(sizes) / len(sizes) for sizes in field_sizes.values())
    
    results = []
    for field, sizes in field_sizes.items():
        avg_size = sum(sizes) / len(sizes)
        percentage = (avg_size / total_avg * 100) if total_avg > 0 else 0
        est_total_mb = (avg_size * total_movies) / (1024 * 1024)
        results.append((field, avg_size, percentage, est_total_mb))
    
    # Sort by estimated total size
    results.sort(key=lambda x: x[3], reverse=True)
    
    for field, avg_size, percentage, est_total_mb in results:
        print(f"{field:<20} {avg_size:>17.1f} {percentage:>11.1f}% {est_total_mb:>14.1f} MB")
    
    # Check for extremes
    print("\n" + "=" * 80)
    print("EXTREME VALUES ANALYSIS")
    print("=" * 80)
    
    # Longest synopsis
    longest_synopsis = max(movies, key=lambda m: len(m.synopsis) if m.synopsis else 0)
    print(f"\nLongest synopsis: {longest_synopsis.title} ({longest_synopsis.year})")
    print(f"  Length: {len(longest_synopsis.synopsis) if longest_synopsis.synopsis else 0:,} characters")
    if longest_synopsis.synopsis:
        print(f"  Preview: {longest_synopsis.synopsis[:200]}...")
    
    # Largest metadata
    largest_metadata = max(movies, key=lambda m: len(json.dumps(m.metadata)) if m.metadata else 0)
    metadata_size = len(json.dumps(largest_metadata.metadata)) if largest_metadata.metadata else 0
    print(f"\nLargest metadata: {largest_metadata.title} ({largest_metadata.year})")
    print(f"  Size: {metadata_size:,} bytes")
    if largest_metadata.metadata:
        print(f"  Preview: {json.dumps(largest_metadata.metadata, indent=2)[:500]}...")
    
    # Longest genre list
    longest_genres = max(movies, key=lambda m: len(m.genre_list) if m.genre_list else 0)
    print(f"\nLongest genre_list: {longest_genres.title} ({longest_genres.year})")
    print(f"  Length: {len(longest_genres.genre_list) if longest_genres.genre_list else 0:,} characters")
    print(f"  Genres: {longest_genres.genre_list}")
    
    # Check if data comes from TMDB or is scraped
    print("\n" + "=" * 80)
    print("DATA SOURCE ANALYSIS")
    print("=" * 80)
    
    movies_with_synopsis = Movie.objects.exclude(synopsis='').count()
    movies_with_metadata = Movie.objects.exclude(metadata={}).count()
    movies_with_poster = Movie.objects.exclude(poster_url='').count()
    
    print(f"\nMovies with synopsis: {movies_with_synopsis:,} ({movies_with_synopsis/total_movies*100:.1f}%)")
    print(f"Movies with metadata: {movies_with_metadata:,} ({movies_with_metadata/total_movies*100:.1f}%)")
    print(f"Movies with poster URL: {movies_with_poster:,} ({movies_with_poster/total_movies*100:.1f}%)")
    
    print("\n⚠️  IMPORTANT:")
    print("If synopsis, metadata, and poster_url are fetched from TMDB API,")
    print("they should NOT be stored in the database. Instead, fetch them")
    print("dynamically when users view the movie page.")
    
    # Optimization suggestions
    print("\n" + "=" * 80)
    print("OPTIMIZATION SUGGESTIONS")
    print("=" * 80)
    
    # Calculate savings
    synopsis_avg = sum(field_sizes['synopsis']) / len(field_sizes['synopsis'])
    metadata_avg = sum(field_sizes['metadata']) / len(field_sizes['metadata'])
    poster_avg = sum(field_sizes['poster_url']) / len(field_sizes['poster_url'])
    
    synopsis_savings = (synopsis_avg * total_movies) / (1024 * 1024)
    metadata_savings = (metadata_avg * total_movies) / (1024 * 1024)
    poster_savings = (poster_avg * total_movies) / (1024 * 1024)
    
    print(f"\n1. Remove 'synopsis' field (fetch from TMDB API instead)")
    print(f"   Estimated savings: ~{synopsis_savings:.1f} MB")
    
    print(f"\n2. Remove 'metadata' field (fetch from TMDB API instead)")
    print(f"   Estimated savings: ~{metadata_savings:.1f} MB")
    
    print(f"\n3. Shorten 'poster_url' or use TMDB poster paths")
    print(f"   Estimated savings: ~{poster_savings * 0.5:.1f} MB (50% reduction)")
    
    total_potential_savings = synopsis_savings + metadata_savings + (poster_savings * 0.5)
    print(f"\n📊 TOTAL POTENTIAL SAVINGS: ~{total_potential_savings:.1f} MB")
    
    if total_potential_savings >= 100:
        print("\n✅ This could get you under the 500 MB limit!")
    else:
        print("\n⚠️  You may still need to delete old movies or upgrade plan")

def main():
    """Main function"""
    print("\n" + "=" * 80)
    print("MOVIE TABLE OPTIMIZATION ANALYZER")
    print("=" * 80)
    
    analyze_field_sizes()
    
    print("\n" + "=" * 80)
    print("DONE")
    print("=" * 80)

if __name__ == '__main__':
    main()
