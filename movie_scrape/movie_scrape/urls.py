import os
from django.conf import settings
from django.contrib import admin
from django.urls import path, include, re_path
from django.views.generic import TemplateView
from django.contrib.sitemaps.views import sitemap, index as sitemap_index
from streaming.sitemaps import MovieSitemap, StaticSitemap
from streaming.views_sitemap import CustomSitemapView
from streaming.views_seo import MovieSEOView, SmartWatchView
from streaming.views_test import TestView
from django.views.static import serve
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

def force_sitemap_domain(view_func):
    def wrapped(request, *args, **kwargs):
        # Force host and protocol so sitemap links use the main domain
        request.META['HTTP_HOST'] = 'streammux.digital'
        request.META['HTTP_X_FORWARDED_PROTO'] = 'https'
        return view_func(request, *args, **kwargs)
    return wrapped

sitemaps = {
    'static': StaticSitemap,
    'movies': MovieSitemap,
}

urlpatterns = [
    path('admin/', admin.site.urls),
    
    # Root path: Serve SPA index.html (Allows Google to index the homepage)
    path('', TemplateView.as_view(template_name='index.html'), name='homepage'),
    
    # API info / Health Check (moved from root)
    path('api/health-diagnostic/', health_check, name='health_diagnostic'),
    path('api/health-diagnostic', health_check, name='health_diagnostic_no_slash'),
    
    # Include all streaming URLs (API + player proxy)
    path('', include('streaming.urls')),
    
    # Auth API
    path('api/auth/', include('users.urls')),

    # Recommendations API
    path('api/', include('recommendations.urls')),
    
    # ChatBot API
    path('api/chatbot/', include('chatbot.urls')),
    
    # Test endpoint to verify routing
    path('test-routing/', TestView.as_view(), name='test-routing'),
    
    # Custom Sitemap (simple XML generation - bypasses Django sitemap framework)
    path('sitemap.xml', CustomSitemapView.as_view(), name='custom-sitemap'),
    
    # SEO Bot endpoint - serves HTML to search engines
    path('bot/watch/<str:imdb_id>/', MovieSEOView.as_view(), name='movie-seo'),
    
    # Intelligent Watch route (SSR for bots, SPA for users)
    path('watch/<str:imdb_id>', SmartWatchView.as_view(), name='smart-watch'),
    path('watch/<str:imdb_id>/', SmartWatchView.as_view(), name='smart-watch-slash'),


    # Root Assets (Directly from frontend/dist)
    path('logo.png', serve, {'document_root': os.path.join(settings.BASE_DIR, 'frontend', 'dist'), 'path': 'logo.png'}),
    path('vite.svg', serve, {'document_root': os.path.join(settings.BASE_DIR, 'frontend', 'dist'), 'path': 'vite.svg'}),
    re_path(r'^assets/(?P<path>.*)$', serve, {'document_root': os.path.join(settings.BASE_DIR, 'frontend', 'dist', 'assets')}),

    # Static Crawl Files (Served from frontend dist)
    path('robots.txt', TemplateView.as_view(template_name="robots.txt", content_type="text/plain")),
    path('ads.txt', TemplateView.as_view(template_name="ads.txt", content_type="text/plain")),
    
    # SPA Fallback: Serve index.html for any other non-API route
    # Exclude sitemap, api, admin, and other static assets explicitly
    re_path(r'^((?!(api|admin|static|media|player|sitemap|robots\.txt|ads\.txt|favicon\.ico|assets/|logo\.png|vite\.svg)).)*$', TemplateView.as_view(template_name='index.html'), name='spa-fallback'),
]