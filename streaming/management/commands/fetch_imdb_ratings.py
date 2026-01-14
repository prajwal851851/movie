import os
import time
import requests
from django.core.management.base import BaseCommand
from streaming.models import Movie

class Command(BaseCommand):
    help = 'Fetch and update IMDb ratings for all movies from TMDB API'

    def add_arguments(self, parser):
        parser.add_argument(
            '--limit',
            type=int,
            default=None,
            help='Limit number of movies to update (for testing)'
        )
        parser.add_argument(
            '--batch-size',
            type=int,
            default=50,
            help='Number of movies to process before saving (default: 50)'
        )

    def handle(self, *args, **options):
        api_key = os.getenv('TMDB_API_KEY')
        if not api_key:
            self.stdout.write(self.style.ERROR('❌ TMDB_API_KEY not found in environment'))
            return

        limit = options.get('limit')
        batch_size = options.get('batch_size', 50)

        # Get movies without IMDb rating
        movies_query = Movie.objects.filter(imdb_rating__isnull=True)
        
        if limit:
            movies_query = movies_query[:limit]
        
        total_movies = movies_query.count()
        self.stdout.write(self.style.SUCCESS(f'\n🎬 Found {total_movies} movies without IMDb ratings'))
        self.stdout.write(self.style.SUCCESS(f'📊 Processing in batches of {batch_size}...\n'))

        updated_count = 0
        failed_count = 0
        batch_updates = []

        for index, movie in enumerate(movies_query, 1):
            try:
                # Use TMDB's find endpoint to get data by IMDb ID
                url = f"https://api.themoviedb.org/3/find/{movie.imdb_id}"
                params = {
                    'api_key': api_key,
                    'external_source': 'imdb_id'
                }
                
                response = requests.get(url, params=params, timeout=10)
                
                if response.status_code == 200:
                    data = response.json()
                    
                    # Check if we got results
                    results = data.get('movie_results', []) or data.get('tv_results', [])
                    
                    if results and len(results) > 0:
                        result = results[0]
                        rating = result.get('vote_average')
                        
                        if rating is not None:
                            movie.imdb_rating = float(rating)
                            batch_updates.append(movie)
                            updated_count += 1
                            
                            self.stdout.write(
                                self.style.SUCCESS(
                                    f'  [{index}/{total_movies}] ✓ {movie.title} ({movie.year}) - IMDb: {rating}/10'
                                )
                            )
                        else:
                            failed_count += 1
                            self.stdout.write(
                                self.style.WARNING(
                                    f'  [{index}/{total_movies}] ⚠ {movie.title} - No rating found'
                                )
                            )
                    else:
                        failed_count += 1
                        self.stdout.write(
                            self.style.WARNING(
                                f'  [{index}/{total_movies}] ⚠ {movie.title} - Not found in TMDB'
                            )
                        )
                else:
                    failed_count += 1
                    self.stdout.write(
                        self.style.ERROR(
                            f'  [{index}/{total_movies}] ❌ {movie.title} - API Error {response.status_code}'
                        )
                    )
                
                # Batch save every N movies
                if len(batch_updates) >= batch_size:
                    Movie.objects.bulk_update(batch_updates, ['imdb_rating'])
                    self.stdout.write(
                        self.style.SUCCESS(f'\n💾 Saved batch of {len(batch_updates)} movies\n')
                    )
                    batch_updates = []
                
                # Rate limiting: TMDB allows 50 requests per second
                time.sleep(0.05)  # 50ms delay = 20 requests/sec (safe margin)
                
            except Exception as e:
                failed_count += 1
                self.stdout.write(
                    self.style.ERROR(
                        f'  [{index}/{total_movies}] ❌ {movie.title} - Error: {str(e)}'
                    )
                )

        # Save any remaining movies
        if batch_updates:
            Movie.objects.bulk_update(batch_updates, ['imdb_rating'])
            self.stdout.write(
                self.style.SUCCESS(f'\n💾 Saved final batch of {len(batch_updates)} movies\n')
            )

        # Final summary
        self.stdout.write(self.style.SUCCESS('\n' + '='*60))
        self.stdout.write(self.style.SUCCESS('📊 FINAL SUMMARY'))
        self.stdout.write(self.style.SUCCESS('='*60))
        self.stdout.write(self.style.SUCCESS(f'✅ Successfully updated: {updated_count} movies'))
        self.stdout.write(self.style.WARNING(f'⚠️  Failed/Not found: {failed_count} movies'))
        self.stdout.write(self.style.SUCCESS(f'📈 Total processed: {index} movies'))
        self.stdout.write(self.style.SUCCESS('='*60 + '\n'))
