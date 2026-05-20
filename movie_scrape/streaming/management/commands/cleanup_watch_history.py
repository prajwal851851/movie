"""
Django management command to automatically limit watch history per user
Usage: python manage.py cleanup_watch_history --keep 8
"""
from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from streaming.models import WatchHistory
from users.models import CustomUser


class Command(BaseCommand):
    help = 'Cleanup watch history to keep only the most recent N items per user'

    def add_arguments(self, parser):
        parser.add_argument(
            '--keep',
            type=int,
            default=8,
            help='Number of watch history items to keep per user (default: 8)'
        )
        parser.add_argument(
            '--days',
            type=int,
            default=None,
            help='Also delete watch history older than N days'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be deleted without actually deleting'
        )

    def handle(self, *args, **options):
        keep_count = options['keep']
        days = options['days']
        dry_run = options['dry_run']

        if dry_run:
            self.stdout.write(self.style.WARNING('🔍 DRY RUN MODE - No data will be deleted'))

        # Cleanup by keeping only N items per user
        self.stdout.write(f'\n📊 Analyzing watch history...')
        
        users = CustomUser.objects.all()
        total_to_delete = 0
        total_kept = 0

        for user in users:
            history_items = WatchHistory.objects.filter(user=user).order_by('-last_watched')
            total_count = history_items.count()
            
            if total_count > keep_count:
                items_to_delete = history_items[keep_count:]
                delete_count = items_to_delete.count()
                total_to_delete += delete_count
                total_kept += keep_count
                
                if not dry_run:
                    items_to_delete.delete()
                    self.stdout.write(
                        f'  ✅ {user.email}: Kept {keep_count}, deleted {delete_count} items'
                    )
                else:
                    self.stdout.write(
                        f'  🔍 {user.email}: Would keep {keep_count}, delete {delete_count} items'
                    )
            else:
                total_kept += total_count

        # Cleanup by age if specified
        if days:
            self.stdout.write(f'\n🗓️  Cleaning up watch history older than {days} days...')
            cutoff_date = timezone.now() - timedelta(days=days)
            old_items = WatchHistory.objects.filter(last_watched__lt=cutoff_date)
            old_count = old_items.count()
            
            if old_count > 0:
                if not dry_run:
                    old_items.delete()
                    self.stdout.write(
                        self.style.SUCCESS(f'  ✅ Deleted {old_count} items older than {days} days')
                    )
                else:
                    self.stdout.write(
                        self.style.WARNING(f'  🔍 Would delete {old_count} items older than {days} days')
                    )
                total_to_delete += old_count

        # Summary
        self.stdout.write('\n' + '=' * 60)
        self.stdout.write('SUMMARY')
        self.stdout.write('=' * 60)
        self.stdout.write(f'  Items kept:     {total_kept:>10,}')
        self.stdout.write(f'  Items deleted:  {total_to_delete:>10,}')
        
        if dry_run:
            self.stdout.write(self.style.WARNING('\n⚠️  This was a dry run. Run without --dry-run to actually delete.'))
        else:
            self.stdout.write(self.style.SUCCESS('\n✅ Cleanup completed successfully!'))
