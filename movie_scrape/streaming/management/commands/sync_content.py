import os
import sys
import django
from django.core.management.base import BaseCommand
from django.core.management import call_command

class Command(BaseCommand):
    help = 'Automatically sync trending and new content from TMDB to StreamMux'

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('🚀 Starting Daily Automation Sync...'))
        
        # We run the improved scraper with the 'sync' mode which covers both Movies and TV
        try:
            call_command(
                'run_improved_scraper', 
                spider='sync', 
                limit=50000, 
                max_pages=1000,
                api_key='9c179ef2342597bccad54c238061343e' # Default key
            )
            self.stdout.write(self.style.SUCCESS('✓ Sync completed successfully!'))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'❌ Sync failed: {e}'))
