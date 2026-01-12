from django.core.management.base import BaseCommand
from streaming.models import Movie
import requests
import os
import time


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
        
        if limit:
            queryset = queryset[:limit]
        
        total = queryset.count()
        self.stdout.write(f'Found {total} series to update\n')
        
        stats = {
            'updated': 0,
            'unchanged': 0,
            'errors': 0
        }
        
        for idx, series in enumerate(queryset, 1):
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
                series.save(update_fields=['metadata'])
                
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
