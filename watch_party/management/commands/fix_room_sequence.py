from django.core.management.base import BaseCommand
from django.db import connection

class Command(BaseCommand):
    help = 'Fix the PostgreSQL sequence for watch_party_room table'

    def handle(self, *args, **options):
        with connection.cursor() as cursor:
            # Reset the sequence to the max ID + 1
            cursor.execute("""
                SELECT setval(
                    pg_get_serial_sequence('watch_party_room', 'id'),
                    COALESCE((SELECT MAX(id) FROM watch_party_room), 0) + 1,
                    false
                );
            """)
            
        self.stdout.write(self.style.SUCCESS('Successfully fixed watch_party_room sequence!'))
