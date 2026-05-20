# Generated manually for production search optimization

from django.contrib.postgres.operations import TrigramExtension
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('streaming', '0029_remove_movie_streaming_m_has_act_d3ebbd_idx_and_more'),
    ]

    operations = [
        # Enable pg_trgm extension for fast text search
        TrigramExtension(),
        
        # Add GIN index for fast case-insensitive LIKE queries
        migrations.RunSQL(
            sql='CREATE INDEX IF NOT EXISTS movie_title_trgm_idx ON streaming_movie USING gin (title gin_trgm_ops);',
            reverse_sql='DROP INDEX IF EXISTS movie_title_trgm_idx;'
        ),
    ]
