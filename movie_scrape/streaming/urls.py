# streaming/urls.py
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views
from .views_health import health_check
from .views_home import home_data
from .views_imdb import fetch_imdb_rating, fetch_tmdb_reviews, fetch_tmdb_discussions, fetch_tmdb_discussion_thread, fetch_tmdb_cast, fetch_person_details, fetch_person_credits, fetch_tmdb_external_ids
from .views_seo import MovieSEOView

router = DefaultRouter()
router.register(r'movies', views.MovieViewSet, basename='movie')
router.register(r'watchlist', views.UserWatchlistViewSet, basename='watchlist')
router.register(r'favorites', views.UserFavoriteViewSet, basename='favorite')
router.register(r'history', views.WatchHistoryViewSet, basename='history')
router.register(r'reviews', views.ReviewViewSet, basename='review')
router.register(r'interactions', views.MovieInteractionViewSet, basename='interaction')

urlpatterns = [
    # Health check endpoint for uptime monitoring (prevents server sleep)
    path('health/', health_check, name='health-check'),
    
    # SEO Bot endpoint - serves HTML to search engines
    path('bot/watch/<str:imdb_id>/', MovieSEOView.as_view(), name='movie-seo'),
    
    # Combined home page data endpoint (performance optimization)
    path('api/home/', home_data, name='home-data'),
    
    # Consolidated page data endpoints (performance optimization - single API calls)
    path('api/movies-page-data/', views.MoviesPageView.as_view(), name='movies-page-data'),
    path('api/series-page-data/', views.SeriesPageView.as_view(), name='series-page-data'),
    path('api/kids-page-data/', views.KidsPageView.as_view(), name='kids-page-data'),
    path('api/trending-page-data/', views.TrendingPageView.as_view(), name='trending-page-data'),
    
    # IMDb rating fetch endpoint (lazy loading)
    path('api/imdb-rating/<str:imdb_id>/', fetch_imdb_rating, name='fetch-imdb-rating'),
    
    # TMDB reviews fetch endpoint
    path('api/tmdb-reviews/<str:imdb_id>/', fetch_tmdb_reviews, name='fetch-tmdb-reviews'),
    
    # TMDB discussions fetch endpoint
    path('api/tmdb-discussions/<str:imdb_id>/', fetch_tmdb_discussions, name='fetch-tmdb-discussions'),
    
    # TMDB thread replies fetch endpoint
    path('api/tmdb-discussion-thread/', fetch_tmdb_discussion_thread, name='fetch-tmdb-discussion-thread'),
    
    # TMDB cast fetch endpoint
    path('api/tmdb-cast/<str:imdb_id>/', fetch_tmdb_cast, name='fetch-tmdb-cast'),

    # TMDB person details & credits
    path('api/person/<int:person_id>/', fetch_person_details, name='person-details'),
    path('api/person/<int:person_id>/credits/', fetch_person_credits, name='person-credits'),
    
    # TMDB to IMDb resolution
    path('api/tmdb-to-imdb/<str:media_type>/<int:tmdb_id>/', fetch_tmdb_external_ids, name='tmdb-to-imdb'),

    # Database repair endpoint (temporary)
    path('api/admin/fix-sequences/', views.fix_sequences, name='fix-sequences'),
    
    # API routes
    path('api/', include(router.urls)),
    
    # Watch endpoint
    path('api/watch/<str:imdb_id>/', views.MovieWatchView.as_view(), name='movie-watch'),
    
    # Proxy player route
    path('player/<str:imdb_id>/<int:link_id>/', views.player_proxy, name='player-proxy'),
    
    # Video extraction and proxying endpoints
    path('api/extract-video/', views.extract_video_url, name='extract_video'),
    path('api/proxy-video/', views.proxy_video, name='proxy_video'),
    
    # Watch Party - mapped to /api/watch-party/ to match apiService
    path('api/watch-party/', include('watch_party.urls')),
]
