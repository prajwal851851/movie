from django.contrib.sitemaps import Sitemap
from .models import Movie

class CustomSite:
    domain = 'streammux.digital'
    name = 'StreamMux'

class MovieSitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.8
    limit = 5000 # Professional limit per sub-sitemap

    def items(self):
        # Only index TOP 5000 movies that actually exist in our DB
        # This focuses Google on our highest quality pages first
        return Movie.objects.all().only('imdb_id').order_by('-popularity')[:5000]

    def location(self, item):
        return f"/watch/{item.imdb_id}"
    
    def get_urls(self, page=1, site=None, protocol=None):
        return super().get_urls(page=page, site=CustomSite(), protocol='https')

class StaticSitemap(Sitemap):
    priority = 1.0
    changefreq = 'daily'

    def items(self):
        return ['/', '/movies', '/series', '/trending', '/kids', '/upcoming']

    def location(self, item):
        return item

    def get_urls(self, page=1, site=None, protocol=None):
        return super().get_urls(page=page, site=CustomSite(), protocol='https')
