from django.http import HttpResponse
from django.views import View
from .models import Movie

class CustomSitemapView(View):
    """Custom sitemap view that returns XML directly"""
    
    def get(self, request):
        # Get top 5000 movies by popularity
        movies = Movie.objects.all().only('imdb_id').order_by('-popularity')[:5000]
        
        # Build XML manually
        xml_lines = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
        ]
        
        # Add static pages
        static_urls = ['/', '/movies', '/series', '/trending', '/kids']
        for url in static_urls:
            xml_lines.append(f'''
  <url>
    <loc>https://streammux.digital{url}</loc>
    <changefreq>daily</changefreq>
    <priority>1.0</priority>
  </url>''')
        
        # Add movie pages
        for movie in movies:
            xml_lines.append(f'''
  <url>
    <loc>https://streammux.digital/watch/{movie.imdb_id}</loc>
    <changefreq>weekly</changefreq>
    <priority>0.8</priority>
  </url>''')
        
        xml_lines.append('</urlset>')
        
        xml_content = '\n'.join(xml_lines)
        
        return HttpResponse(xml_content, content_type='application/xml')
