from django.core.management.base import BaseCommand
from django.db import connection
from django.apps import apps

class Command(BaseCommand):
    help = 'Fixes all PostgreSQL sequences for the streaming app models'

    def handle(self, *args, **options):
        self.stdout.write(self.style.WARNING("Attempting to fix all sequences for 'streaming' app models..."))
        
        if connection.vendor != 'postgresql':
            self.stdout.write(self.style.ERROR(f"This command is for PostgreSQL only. Detected: {connection.vendor}"))
            return

        streaming_app = apps.get_app_config('streaming')
        models = streaming_app.get_models()
        
        fixed_count = 0
        with connection.cursor() as cursor:
            for model in models:
                table_name = model._meta.db_table
                # Identify if the model has an auto-incrementing integer PK
                pk_field = model._meta.pk
                
                # Check if PK is an AutoField (integer and auto-increment)
                from django.db.models import AutoField, BigAutoField, SmallAutoField
                if isinstance(pk_field, (AutoField, BigAutoField, SmallAutoField)):
                    self.stdout.write(f"Checking sequence for {table_name}...")
                    
                    # Get max ID
                    cursor.execute(f'SELECT MAX("{pk_field.column}") FROM "{table_name}";')
                    max_id = cursor.fetchone()[0]
                    
                    if max_id is not None:
                        next_id = max_id + 1
                        sequence_name = f"{table_name}_{pk_field.column}_seq"
                        
                        try:
                            # Reset sequence
                            self.stdout.write(f"  - Max ID is {max_id}. Resetting sequence '{sequence_name}' to {next_id}...")
                            cursor.execute(f"ALTER SEQUENCE \"{sequence_name}\" RESTART WITH {next_id};")
                            fixed_count += 1
                        except Exception as e:
                            self.stdout.write(self.style.ERROR(f"  - Error fixing sequence '{sequence_name}': {e}"))
                    else:
                        self.stdout.write(f"  - No data in {table_name}, skipping.")

        if fixed_count > 0:
            self.stdout.write(self.style.SUCCESS(f"Successfully fixed {fixed_count} sequences!"))
        else:
            self.stdout.write(self.style.WARNING("No sequences needed fixing or were found."))
