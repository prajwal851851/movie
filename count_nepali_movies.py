import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'movie_scrape.settings')
django.setup()

from streaming.models import Movie
from django.db.models import Q

# Check for movies specifically from our Nepali scraper (prefix 'nep-')
scraped_nepali = Movie.objects.filter(imdb_id__startswith='nep-')
total_scraped = scraped_nepali.count()
print(f"Total movies with 'nep-' prefix: {total_scraped}")

# Check those with links
scraped_with_links = scraped_nepali.filter(links__is_active=True).distinct().count()
print(f"Scraped Nepali movies with active links: {scraped_with_links}")
