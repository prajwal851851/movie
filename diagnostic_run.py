import os
import sys
import django
import asyncio
from twisted.internet import asyncioreactor
try:
    asyncioreactor.install(asyncio.get_event_loop())
    print('DIAGNOSTIC: Installed AsyncioSelectorReactor')
except Exception as e:
    print(f'DIAGNOSTIC: Reactor already installed: {e}')

from scrapy.crawler import CrawlerProcess
from scrapy.utils.project import get_project_settings

# Setup Django
BASE_DIR = os.getcwd()
sys.path.insert(0, os.path.join(BASE_DIR, 'movie_scraper'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'movie_scrape.settings')
django.setup()

from scraper.spiders.test_spider import TestSpider

print("DIAGNOSTIC: Initializing CrawlerProcess")
settings = get_project_settings()
# Ensure settings are correct
print(f"DIAGNOSTIC: TWISTED_REACTOR is {settings.get('TWISTED_REACTOR')}")

process = CrawlerProcess(settings)

print("DIAGNOSTIC: Crawling test_spider")
process.crawl(TestSpider)

print("DIAGNOSTIC: Reactor.start() follows...")
process.start()
