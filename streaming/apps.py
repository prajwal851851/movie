from django.apps import AppConfig


class StreamingConfig(AppConfig):
    name = 'streaming'

    def ready(self):
        # Only start the scheduler in the main process
        # (Django's autoreloader starts a second process)
        import os
        if os.environ.get('RUN_MAIN') == 'true' or os.environ.get('RENDER') == 'true':
            from .scheduler import start_scheduler
            start_scheduler()
