import os
from django.contrib import admin
from django.urls import path, include, re_path
from django.views.generic import TemplateView
from django.contrib.sitemaps.views import sitemap, index as sitemap_index
from streaming.sitemaps import MovieSitemap, StaticSitemap
from django.http import JsonResponse
from django.db import connection
from django.core.management import call_command
import io

def health_check(request):
    db_ok = False
    migration_status = "unknown"
    try:
        connection.ensure_connection()
        db_ok = True
        # Check migrations
        out = io.StringIO()
        call_command('showmigrations', format='json', stdout=out)
        migration_status = "checked"
    except Exception as e:
        print(f"DIAGNOSTIC ERROR: {e}")
        migration_status = str(e)

    return JsonResponse({
        "status": "online",
        "database": "connected" if db_ok else "failed",
        "migrations": migration_status,
        "environment": "production" if os.getenv('DEBUG') == 'False' else "development"
    })

sitemaps = {
    'static': StaticSitemap,
    'movies': MovieSitemap,
}

urlpatterns = [
    path('admin/', admin.site.urls),
    
    # Sitemaps
    path('sitemap.xml', sitemap_index, {'sitemaps': sitemaps}, name='django.contrib.sitemaps.views.index'),
    path('sitemap-<section>.xml', sitemap, {'sitemaps': sitemaps}, name='django.contrib.sitemaps.views.sitemap'),
    
    # Root API info / Health Check
    path('', health_check, name='health_check'),
    
    # Include all streaming URLs (API + player proxy)
    path('', include('streaming.urls')),
    
    # Auth API
    path('api/auth/', include('users.urls')),

    # Recommendations API
    path('api/', include('recommendations.urls')),
    
    # ChatBot API
    path('api/chatbot/', include('chatbot.urls')),
    
    # SPA Fallback: Serve index.html for any other non-API route to allow frontend routing
    re_path(r'^((?!(api|admin|static|media|player)).)*$', TemplateView.as_view(template_name='index.html'), name='spa-fallback'),
]