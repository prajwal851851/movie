from django.core.management.base import BaseCommand
from streaming.models import StreamingLink, Movie
from django.db import transaction
from django.utils import timezone
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import time


class Command(BaseCommand):
    help = 'Validate all active streaming links and mark broken ones as inactive'

    def add_arguments(self, parser):
        parser.add_argument(
            '--batch-size',
            type=int,
            default=100,
            help='Number of links to validate per batch'
        )
        parser.add_argument(
            '--limit',
            type=int,
            default=None,
            help='Maximum number of links to check (for testing)'
        )
        parser.add_argument(
            '--server',
            type=str,
            default=None,
            help='Only validate specific server (e.g., "VidSrc ME")'
        )

    def handle(self, *args, **options):
        batch_size = options['batch_size']
        limit = options['limit']
        server_filter = options['server']
        
        self.stdout.write(self.style.SUCCESS('🔍 Starting Link Validation...'))
        
        # Get all active links, prioritizing newest content first
        query = StreamingLink.objects.filter(is_active=True).select_related('movie').order_by('-movie__year', 'id')
        if server_filter:
            query = query.filter(server_name=server_filter)
        
        total_links = query.count()
        
        if limit:
            query = query[:limit]
            total_links = min(total_links, limit)
        
        self.stdout.write(f'Total active links to validate: {total_links}')
        
        # Statistics
        stats = {
            'checked': 0,
            'deactivated': 0,
            'still_active': 0,
            'errors': 0
        }
        
        # Track active links for final report
        active_links_list = []
        
        # Setup session with retries
        session = requests.Session()
        retry_strategy = Retry(
            total=2,
            backoff_factor=0.3,
            status_forcelist=[429, 500, 502, 503, 504]
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        
        # Process in batches
        for i in range(0, total_links, batch_size):
            batch = list(query[i:i + batch_size])
            
            for link in batch:
                stats['checked'] += 1
                
                try:
                    is_valid = self._validate_link(link, session)
                    
                    if not is_valid:
                        # Mark as inactive
                        link.is_active = False
                        link.error_message = "Media unavailable (validation failed)"
                        link.check_count += 1
                        link.save(update_fields=['is_active', 'error_message', 'check_count', 'last_checked'])
                        stats['deactivated'] += 1
                        
                        self.stdout.write(
                            self.style.WARNING(
                                f'❌ [{stats["checked"]}/{total_links}] Deactivated: {link.movie.title} - {link.server_name}'
                            )
                        )
                    else:
                        # Update check count but keep active
                        link.check_count += 1
                        link.save(update_fields=['check_count', 'last_checked'])
                        stats['still_active'] += 1
                        
                        # Track for final report
                        active_links_list.append({
                            'title': link.movie.title,
                            'server': link.server_name,
                            'url': link.stream_url
                        })
                        
                        # Show active links too!
                        self.stdout.write(
                            self.style.SUCCESS(
                                f'✅ [{stats["checked"]}/{total_links}] Still Active: {link.movie.title} - {link.server_name}'
                            )
                        )
                    
                    # Rate limiting
                    time.sleep(0.1)
                    
                except Exception as e:
                    stats['errors'] += 1
                    self.stdout.write(
                        self.style.ERROR(f'⚠️  Error checking {link.stream_url}: {str(e)[:100]}')
                    )
                    continue
            
            # Progress update
            self.stdout.write(f'Batch {i//batch_size + 1} complete. Progress: {stats["checked"]}/{total_links}')
        
        # Final report
        self.stdout.write(self.style.SUCCESS('\\n' + '='*70))
        self.stdout.write(self.style.SUCCESS('✅ LINK VALIDATION COMPLETE'))
        self.stdout.write(self.style.SUCCESS('='*70))
        self.stdout.write(f'Total Checked:    {stats["checked"]}')
        self.stdout.write(self.style.SUCCESS(f'✅ Still Active:  {stats["still_active"]}'))
        self.stdout.write(self.style.WARNING(f'❌ Deactivated:   {stats["deactivated"]}'))
        if stats['errors'] > 0:
            self.stdout.write(self.style.ERROR(f'⚠️  Errors:        {stats["errors"]}'))
        self.stdout.write(self.style.SUCCESS('='*70))
        
        # List all active links for manual review
        if active_links_list:
            self.stdout.write('\\n' + self.style.SUCCESS('📋 ACTIVE LINKS FOR REVIEW:'))
            self.stdout.write(self.style.SUCCESS('-'*70))
            for item in active_links_list:
                self.stdout.write(f"✅ {item['title']} - {item['server']}")
            self.stdout.write(self.style.SUCCESS('-'*70))
            self.stdout.write(f"Total active links: {len(active_links_list)}\\n")
    
    def _validate_link(self, link, session):
        
        
        
        url = link.stream_url
        
        # Unavailable markers (same as spider)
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
        
        try:
            # Make request with timeout
            response = session.get(
                url,
                timeout=10,
                headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'},
                allow_redirects=True
            )
            
            html_content = response.text.lower()
            content_len = len(response.text)
            
            # STRICT VALIDATION (same as spider):
            # 1. Status must be 200
            # 2. Content must be reasonably large (success is ~13kb, error is ~1kb)
            # 3. No "unavailable" markers in HTML
            is_unavailable = any(marker in html_content for marker in unavailable_markers)
            
            if response.status_code != 200 or content_len < 6000 or is_unavailable:
                return False
            
            return True
            
        except requests.exceptions.Timeout:
            return False
        except requests.exceptions.RequestException:
            return False
        except Exception:
            return False
