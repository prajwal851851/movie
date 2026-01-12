from django.core.management.base import BaseCommand
from streaming.models import StreamingLink
from django.utils import timezone
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import time


class Command(BaseCommand):
    help = 'Re-validate inactive streaming links to check if they work now'

    def add_arguments(self, parser):
        parser.add_argument(
            '--limit',
            type=int,
            default=1000,
            help='Maximum number of inactive links to re-check'
        )
        parser.add_argument(
            '--server',
            type=str,
            default=None,
            help='Only re-validate specific server (e.g., "VidSrc ME")'
        )

    def handle(self, *args, **options):
        limit = options['limit']
        server_filter = options['server']
        
        self.stdout.write(self.style.SUCCESS('🔄 Re-validating Inactive Links...'))
        
        # Get inactive links, prioritizing newest content first
        query = StreamingLink.objects.filter(is_active=False).select_related('movie').order_by('-movie__year', 'id')
        if server_filter:
            query = query.filter(server_name=server_filter)
        
        total_links = query.count()
        query = query[:limit]
        
        self.stdout.write(f'Total inactive links to re-check: {min(total_links, limit)}')
        
        # Statistics
        stats = {
            'checked': 0,
            'reactivated': 0,
            'still_broken': 0,
            'errors': 0
        }
        
        # Track reactivated links
        reactivated_list = []
        
        # Setup session
        session = requests.Session()
        retry_strategy = Retry(
            total=2,
            backoff_factor=0.3,
            status_forcelist=[429, 500, 502, 503, 504]
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        
        # Process links
        for link in query:
            stats['checked'] += 1
            
            try:
                is_valid = self._validate_link(link.stream_url, session)
                
                if is_valid:
                    # Link works now! Reactivate it
                    link.is_active = True
                    link.error_message = ""
                    link.check_count += 1
                    link.save(update_fields=['is_active', 'error_message', 'check_count', 'last_checked'])
                    stats['reactivated'] += 1
                    
                    reactivated_list.append({
                        'title': link.movie.title,
                        'server': link.server_name,
                        'url': link.stream_url
                    })
                    
                    self.stdout.write(
                        self.style.SUCCESS(
                            f'✅ [{stats["checked"]}/{min(total_links, limit)}] REACTIVATED: {link.movie.title} - {link.server_name}'
                        )
                    )
                else:
                    # Still broken
                    link.check_count += 1
                    link.save(update_fields=['check_count', 'last_checked'])
                    stats['still_broken'] += 1
                    
                    if stats['checked'] % 50 == 0:
                        self.stdout.write(
                            f'⏭️  [{stats["checked"]}/{min(total_links, limit)}] Progress: {stats["reactivated"]} reactivated, {stats["still_broken"]} still broken'
                        )
                
                # Rate limiting
                time.sleep(0.1)
                
            except Exception as e:
                stats['errors'] += 1
                self.stdout.write(
                    self.style.ERROR(f'⚠️  Error checking {link.stream_url}: {str(e)[:100]}')
                )
                continue
        
        # Final report
        self.stdout.write(self.style.SUCCESS('\\n' + '='*70))
        self.stdout.write(self.style.SUCCESS('✅ RE-VALIDATION COMPLETE'))
        self.stdout.write(self.style.SUCCESS('='*70))
        self.stdout.write(f'Total Checked:       {stats["checked"]}')
        self.stdout.write(self.style.SUCCESS(f'✅ Reactivated:      {stats["reactivated"]}'))
        self.stdout.write(f'❌ Still Broken:     {stats["still_broken"]}')
        if stats['errors'] > 0:
            self.stdout.write(self.style.ERROR(f'⚠️  Errors:           {stats["errors"]}'))
        self.stdout.write(self.style.SUCCESS('='*70))
        
        # List reactivated links
        if reactivated_list:
            self.stdout.write('\\n' + self.style.SUCCESS('🎉 REACTIVATED LINKS:'))
            self.stdout.write(self.style.SUCCESS('-'*70))
            for item in reactivated_list:
                self.stdout.write(f"✅ {item['title']} - {item['server']}")
            self.stdout.write(self.style.SUCCESS('-'*70))
            self.stdout.write(f"Total reactivated: {len(reactivated_list)}\\n")
        else:
            self.stdout.write('\\n' + self.style.WARNING('No links were reactivated.'))
    
    def _validate_link(self, url, session):
        """
        Same validation logic as validate_links command.
        Returns True if link is valid, False if broken.
        """
        # Unavailable markers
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
            response = session.get(
                url,
                timeout=10,
                headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'},
                allow_redirects=True
            )
            
            html_content = response.text.lower()
            content_len = len(response.text)
            
            # STRICT VALIDATION (same as spider):
            is_unavailable = any(marker in html_content for marker in unavailable_markers)
            
            if response.status_code != 200 or content_len < 6000 or is_unavailable:
                return False
            
            return True
            
        except:
            return False
