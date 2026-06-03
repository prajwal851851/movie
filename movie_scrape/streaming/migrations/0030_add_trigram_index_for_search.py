# Generated manually for production search optimization

from django.db import migrations


def create_trigram_index(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        return
    schema_editor.execute('CREATE EXTENSION IF NOT EXISTS pg_trgm;')
    schema_editor.execute(
        'CREATE INDEX IF NOT EXISTS movie_title_trgm_idx '
        'ON streaming_movie USING gin (title gin_trgm_ops);'
    )


def drop_trigram_index(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        return
    schema_editor.execute('DROP INDEX IF EXISTS movie_title_trgm_idx;')


class Migration(migrations.Migration):

    dependencies = [
        ('streaming', '0029_remove_movie_streaming_m_has_act_d3ebbd_idx_and_more'),
    ]

    operations = [
        migrations.RunPython(create_trigram_index, drop_trigram_index),
    ]
