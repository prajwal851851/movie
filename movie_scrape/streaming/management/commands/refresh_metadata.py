from django.core.management.base import BaseCommand
from streaming.models import Movie
import requests
import os
import time
import json
from django.db.models import Q, F

def fetch_popular_and_trending_ids(api_key):
    """
    Fetch TMDB IDs of popular and trending series to prioritize them.
    """
    popular_ids = set()
    try:
        # Fetch 5 pages of trending TV shows of the week
        for page in range(1, 6):
            url = f"https://api.themoviedb.org/3/trending/tv/week?api_key={api_key}&page={page}"
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                data = response.json()
                for item in data.get('results', []):
                    if item.get('id'):
                        popular_ids.add(str(item.get('id')))
            else:
                break
                
        # Fetch 5 pages of popular TV shows
        for page in range(1, 6):
            url = f"https://api.themoviedb.org/3/tv/popular?api_key={api_key}&page={page}"
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                data = response.json()
                for item in data.get('results', []):
                    if item.get('id'):
                        popular_ids.add(str(item.get('id')))
            else:
                break
    except Exception:
        pass
    return popular_ids


class Command(BaseCommand):
    help = 'Refresh TMDB metadata for existing series (episode counts, season data) without affecting links'

    def add_arguments(self, parser):
        parser.add_argument(
            '--limit',
            type=int,
            default=None,
            help='Maximum number of series to update'
        )
        parser.add_argument(
            '--title',
            type=str,
            default=None,
            help='Update specific series by title (partial match)'
        )
        parser.add_argument(
            '--api-key',
            type=str,
            default=os.getenv('TMDB_API_KEY'),
            help='TMDB API key (defaults to TMDB_API_KEY env var)'
        )

    def handle(self, *args, **options):
        api_key = options['api_key']
        if not api_key:
            self.stdout.write(self.style.ERROR('❌ TMDB API key required. Set TMDB_API_KEY env var or use --api-key'))
            return

        limit = options['limit']
        title_filter = options['title']
        
        self.stdout.write(self.style.SUCCESS('🔄 Refreshing Series Metadata from TMDB...'))
        
        # Get series with active links
        queryset = Movie.objects.filter(
            content_type='series',
            links__is_active=True
        ).distinct()
        
        if title_filter:
            queryset = queryset.filter(title__icontains=title_filter)
        
        self.stdout.write(self.style.SUCCESS('🔥 Fetching popular and trending series list from TMDB to prioritize...'))
        popular_ids = fetch_popular_and_trending_ids(api_key)
        self.stdout.write(f'Fetched {len(popular_ids)} popular/trending TV IDs from TMDB')
        
        # Partition the queryset based on popular TMDB IDs
        priority_queryset = Movie.objects.none()
        other_queryset = queryset
        
        if popular_ids:
            q_objects = Q()
            for tid in popular_ids:
                q_objects |= Q(source_url__contains=f'/tv/{tid}')
            
            # Filter the main queryset to get those that match popular TMDB IDs
            priority_queryset = queryset.filter(q_objects)
            # The others are those that do not match the popular IDs
            other_queryset = queryset.exclude(q_objects)
            
        # Order both querysets by popularity, year, and imdb_rating (nulls last)
        priority_queryset = priority_queryset.order_by(
            F('popularity').desc(nulls_last=True),
            F('year').desc(nulls_last=True),
            F('imdb_rating').desc(nulls_last=True)
        )
        
        other_queryset = other_queryset.order_by(
            F('popularity').desc(nulls_last=True),
            F('year').desc(nulls_last=True),
            F('imdb_rating').desc(nulls_last=True)
        )
        
        # Evaluate/Slice with limit
        series_list = []
        if limit:
            priority_list = list(priority_queryset[:limit])
            self.stdout.write(f'Matched {len(priority_list)} popular series in our database')
            if len(priority_list) < limit:
                remaining = limit - len(priority_list)
                other_list = list(other_queryset[:remaining])
                series_list = priority_list + other_list
            else:
                series_list = priority_list
        else:
            priority_list = list(priority_queryset)
            self.stdout.write(f'Matched {len(priority_list)} popular series in our database')
            series_list = priority_list + list(other_queryset)
            
        total = len(series_list)
        self.stdout.write(f'Total series to update: {total}\n')
        
        stats = {
            'updated': 0,
            'unchanged': 0,
            'errors': 0
        }
        
        for idx, series in enumerate(series_list, 1):
            try:
                # Extract TMDB ID from source_url
                if not series.source_url or 'themoviedb.org/tv/' not in series.source_url:
                    self.stdout.write(f'⏭️  [{idx}/{total}] Skipping {series.title} - No TMDB URL')
                    stats['unchanged'] += 1
                    continue
                
                import re
                match = re.search(r'/tv/(\d+)', series.source_url)
                if not match:
                    stats['unchanged'] += 1
                    continue
                
                tmdb_id = match.group(1)
                
                # Fetch fresh data from TMDB
                url = f'https://api.themoviedb.org/3/tv/{tmdb_id}?api_key={api_key}'
                response = requests.get(url, timeout=10)
                
                if response.status_code != 200:
                    self.stdout.write(self.style.WARNING(f'⚠️  [{idx}/{total}] Could not fetch {series.title} (Status: {response.status_code})'))
                    stats['errors'] += 1
                    continue
                
                data = response.json()
                
                # Extract fresh season data
                seasons = []
                for season in data.get('seasons', []):
                    if season.get('season_number', 0) > 0:  # Skip specials
                        seasons.append({
                            'season_number': season.get('season_number'),
                            'episode_count': season.get('episode_count'),
                            'name': season.get('name'),
                            'air_date': season.get('air_date'),
                            'poster_path': season.get('poster_path')
                        })
                
                # Get old episode count for comparison
                old_metadata = series.metadata if isinstance(series.metadata, dict) else (json.loads(series.metadata) if series.metadata else {})
                old_episode_count = old_metadata.get('number_of_episodes', 0)
                new_episode_count = data.get('number_of_episodes', 0)
                
                # Update metadata (preserve existing fields, update TMDB data)
                updated_metadata = old_metadata.copy()
                updated_metadata.update({
                    'seasons': seasons,
                    'number_of_episodes': new_episode_count,
                    'number_of_seasons': data.get('number_of_seasons'),
                    'user_score': data.get('vote_average'),
                })
                
                series.metadata = updated_metadata
                
                # Also save popularity and IMDb rating in database fields to keep it updated!
                if data.get('popularity'):
                    series.popularity = data.get('popularity')
                
                # Populate missing IMDb ratings with the TMDB vote average as backup
                if not series.imdb_rating and data.get('vote_average'):
                    series.imdb_rating = data.get('vote_average')
                    
                series.save(update_fields=['metadata', 'popularity', 'imdb_rating'])
                
                if old_episode_count != new_episode_count:
                    self.stdout.write(
                        self.style.SUCCESS(
                            f'✅ [{idx}/{total}] Updated {series.title}: {old_episode_count} → {new_episode_count} episodes'
                        )
                    )
                    stats['updated'] += 1
                else:
                    if idx % 50 == 0:
                        self.stdout.write(f'⏭️  [{idx}/{total}] No change for {series.title}')
                    stats['unchanged'] += 1
                
                # Rate limiting
                time.sleep(0.25)
                
            except Exception as e:
                self.stdout.write(self.style.ERROR(f'❌ [{idx}/{total}] Error updating {series.title}: {str(e)}'))
                stats['errors'] += 1
                continue
        
        # Final report
        self.stdout.write(self.style.SUCCESS('\n' + '='*70))
        self.stdout.write(self.style.SUCCESS('✅ METADATA REFRESH COMPLETE'))
        self.stdout.write(self.style.SUCCESS('='*70))
        self.stdout.write(f'Total Processed:  {total}')
        self.stdout.write(self.style.SUCCESS(f'✅ Updated:       {stats["updated"]}'))
        self.stdout.write(f'⏭️  Unchanged:     {stats["unchanged"]}')
        if stats['errors'] > 0:
            self.stdout.write(self.style.ERROR(f'❌ Errors:        {stats["errors"]}'))
        self.stdout.write(self.style.SUCCESS('='*70 + '\n'))
