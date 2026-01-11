import threading
import time
import logging
from django.core.management import call_command
import os

logger = logging.getLogger(__name__)

def run_sync():
    """The background task logic"""
    # Wait for the server to fully start
    time.sleep(10)
    
    while True:
        try:
            logger.info("⏰ Background Scheduler: Starting Content Sync...")
            # We use subprocess or call_command. call_command is cleaner but 
            # might block the thread. threading.Thread handles this.
            call_command('sync_content')
            logger.info("✅ Background Scheduler: Sync Finished.")
        except Exception as e:
            logger.error(f"❌ Background Scheduler Error: {e}")
        
        # Wait 12 hours before the next sync
        # 12 hours = 43200 seconds
        time.sleep(43200)

def start_scheduler():
    # Only start if we are in production OR if explicitly enabled
    # This prevents running it during local development unless wanted
    if os.environ.get('ENABLE_AUTO_SYNC') == 'true' or os.environ.get('RENDER') == 'true':
        thread = threading.Thread(target=run_sync, daemon=True)
        thread.start()
        logger.info("⚙️ Background Scheduler Started (Daemon Thread)")
