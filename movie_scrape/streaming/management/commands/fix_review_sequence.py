from django.core.management.base import BaseCommand
from django.db import connection

class Command(BaseCommand):
    help = 'Fixes the PostgreSQL sequence for the Review table'

    def handle(self, *args, **options):
        self.stdout.write("Fixing review sequence...")
        
        with connection.cursor() as cursor:
            # Check if we are on Postgres
            if connection.vendor == 'postgresql':
                # Get the max id
                cursor.execute("SELECT MAX(id) FROM streaming_review;")
                max_id = cursor.fetchone()[0]
                
                if max_id is not None:
                    next_id = max_id + 1
                    self.stdout.write(f"Max ID is {max_id}. Resetting sequence to {next_id}...")
                    
                    # Reset the sequence
                    cursor.execute(f"ALTER SEQUENCE streaming_review_id_seq RESTART WITH {next_id};")
                    self.stdout.write(self.style.SUCCESS("Successfully fixed streaming_review sequence!"))
                else:
                    self.stdout.write(self.style.WARNING("No reviews found, sequence might be fine."))
            else:
                self.stdout.write(self.style.ERROR("This command is for PostgreSQL only."))
