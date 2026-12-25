# streaming/views.py
from rest_framework import viewsets, status
from django.utils import timezone
from django.core.cache import cache

from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from .pagination import StandardCursorPagination
from django.core.management import call_command
from django.shortcuts import get_object_or_404, render
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.views.decorators.clickjacking import xframe_options_exempt
from django.db import models
from django.db.models import Q, Count, Avg
from rest_framework.permissions import IsAuthenticated, AllowAny
from .models import Movie, StreamingLink, UserWatchlist, UserFavorite, WatchHistory, Review, MovieInteraction
from .serializers import (
    MovieSerializer, MovieListSerializer, UserWatchlistSerializer, 
    UserFavoriteSerializer, WatchHistorySerializer,
    ReviewSerializer, MovieInteractionSerializer
)
from movie_scrape.authentication import SafeJWTAuthentication
from .views_home import ALL_TIME_ICONIC_TV_IMDB_IDS

# Browse pages currently order on TMDB popularity, which is 0 across most of the catalog and
# inflated for talk shows and soap operas, so the head of every page was filler rather than the
# titles people actually look for. These pin the proven all-time greats above the fold.
ALL_TIME_PIN_COUNT = 24
INITIAL_PAGE_SIZE = 60


def _best_movies_of_all_time(base_qs, limit=ALL_TIME_PIN_COUNT):
    """Box-office proven, IMDb rated movies, best first."""
    return list(base_qs.filter(
        content_type='movie',
        metadata__revenue__gt=100000000,
        imdb_rating__isnull=False,
    ).order_by('-imdb_rating', '-popularity')[:limit])


def _animation_classics(base_qs, limit=ALL_TIME_PIN_COUNT):
    """Wide-release animated features, ranked by rating."""
    return list(base_qs.filter(
        content_type='movie',
        metadata__revenue__gt=50000000,
        imdb_rating__gte=7.0,
    ).order_by('-imdb_rating', '-popularity')[:limit])


def _iconic_series(base_qs, limit=ALL_TIME_PIN_COUNT):
    """Curated all-time series list, in curated priority order."""
    by_id = {m.imdb_id: m for m in base_qs.filter(
        content_type='series',
        imdb_id__in=ALL_TIME_ICONIC_TV_IMDB_IDS,
    )}
    return [by_id[i] for i in ALL_TIME_ICONIC_TV_IMDB_IDS if i in by_id][:limit]


def _pinned_page(pinned, rest_qs, total=INITIAL_PAGE_SIZE):
    filler = list(rest_qs.exclude(imdb_id__in=[m.imdb_id for m in pinned])[:total - len(pinned)])
    return MovieListSerializer(pinned + filler, many=True).data


# vidsrc.me DNS is dead - primary servers are now vsembed.su and vsembed.ru
# vsembed.ru / vsembed.su are the new official replacement domains
VSEMbed_EMBED_BASE = 'https://vsembed.su/embed/'
VSEMbed_EMBED_BASE_RU = 'https://vsembed.ru/embed/'
VSEMbed_LEGACY_HOSTS = ('vidsrc.vip', 'vidsrc.cc', 'vsembed.ru', 'vsembed.su', 'vidsrc.me')

# VidFast takes IMDb or TMDB ids and sets no frame-ancestors: /movie/{id}, /tv/{id}/{s}/{e}
VIDFAST_EMBED_BASE = 'https://vidfast.pro/'

# Soap2day's default player. 111movies.net is a redirector; this is the host behind it.
# TMDB-keyed only: /embed/movie/{tmdb}, /embed/tv/{tmdb}/{s}/{e}
VIDMARIO_EMBED_BASE = 'https://player.vidmario.net/embed/'


def is_vidsrc_vip_or_cc(server_name: str, stream_url: str) -> bool:
    name = (server_name or '').lower()
    url = (stream_url or '').lower()
    if 'vidsrc vip' in name or 'vidsrc cc' in name:
        return True
    return any(host in url for host in VSEMbed_LEGACY_HOSTS)


def build_vsembed_url(imdb_id: str, content_type: str, season=None, episode=None) -> str:
    if content_type == 'series':
        s = int(season) if season is not None else 1
        e = int(episode) if episode is not None else 1
        return f'{VSEMbed_EMBED_BASE}tv/{imdb_id}/{s}-{e}'
    return f'{VSEMbed_EMBED_BASE}movie/{imdb_id}'


@csrf_exempt
@require_http_methods(["GET"])
def fix_sequences(request):
    """
    Temporary endpoint to fix PostgreSQL sequences without shell access.
    """
    try:
        from django.core.management import call_command
        import io
        
        output = io.StringIO()
        call_command('fix_all_sequences', stdout=output)
        result = output.getvalue()
        
        return JsonResponse({
            "status": "success",
            "message": "Sequence fix command executed",
            "details": result
        })
    except Exception as e:
        return JsonResponse({
            "status": "error",
            "message": str(e)
        }, status=500)

class HomePageView(APIView):
    """
    Consolidated endpoint for home page - returns all sections in one request.
    Cached for 12 hours with randomized content selection each cycle.
    """
    authentication_classes = [SafeJWTAuthentication]
    permission_classes = [AllowAny]
    
    def get(self, request):
        import logging
        import random
        from datetime import datetime
        logger = logging.getLogger(__name__)
        
        # Time-based cache key - changes every 12 hours to rotate content
        # This ensures users see fresh/different movies each cache cycle
        time_slot = datetime.now().hour // 12  # 0 for AM, 1 for PM
        date_str = datetime.now().strftime('%Y-%m-%d')
        cache_key = f'home_page_data_v2_{date_str}_{time_slot}'
        
        try:
            cached_data = cache.get(cache_key)
            
            if cached_data:
                logger.info(f"✅ CACHE HIT: Returning cached home page data (key: {cache_key})")
                return Response(cached_data)
            
            logger.info(f"❌ CACHE MISS: Fetching fresh data from database (key: {cache_key})")
        except Exception as e:
            logger.error(f"🚨 CACHE GET ERROR: {str(e)}")
        
        # Set random seed based on date and time_slot for consistent randomization per period
        random.seed(f"{date_str}_{time_slot}")
        
        # Base queryset with active links only
        base_qs = Movie.objects.filter(has_active_links=True)
        
        # Helper function: Get randomized selection by fetching pool and shuffling in Python
        def get_random_selection(queryset, select_size=20, pool_size=100):
            """Fetch pool_size items, shuffle them, then return select_size"""
            # Fetch a larger pool to ensure variety
            pool = list(queryset[:pool_size])
            # Shuffle in Python for guaranteed randomization
            random.shuffle(pool)
            # Return the requested number
            return pool[:select_size]
        
        # Get current year for filtering new releases
        current_year = datetime.now().year
        
        # Randomized queries - fetch from larger pool, randomly select 20
        data = {
            'new_releases': MovieListSerializer(
                get_random_selection(
                    # Only show movies from last 2 years (e.g., 2025-2026)
                    base_qs.filter(
                        status='Released',
                        year__gte=current_year - 1  # Current year and previous year only
                    ),
                    select_size=20
                ),
                many=True
            ).data,
            'trending': MovieListSerializer(
                get_random_selection(
                    base_qs,
                    select_size=20
                ),
                many=True
            ).data,
            'popular_movies': MovieListSerializer(
                get_random_selection(
                    base_qs.filter(content_type='movie'),
                    select_size=20
                ),
                many=True
            ).data,
            'popular_series': MovieListSerializer(
                get_random_selection(
                    base_qs.filter(content_type='series'),
                    select_size=20
                ),
                many=True
            ).data,
            'kids': MovieListSerializer(
                get_random_selection(
                    base_qs.filter(genre_list__icontains='Animation'),
                    select_size=20
                ),
                many=True
            ).data,
            'animation': MovieListSerializer(
                get_random_selection(
                    base_qs.filter(genre_list__icontains='Animation'),
                    select_size=20
                ),
                many=True
            ).data,
        }
        
        # Cache for 12 hours
        try:
            cache.set(cache_key, data, 43200)
            logger.info(f"💾 CACHE SAVED: Home page data cached for 12 hours (key: {cache_key})")
        except Exception as e:
            logger.error(f"🚨 CACHE SET ERROR: {str(e)}")
        
        return Response(data)


class MoviesPageView(APIView):
    """
    Consolidated endpoint for Movies page - returns years, genres, and initial movies in one request.
    Aggressively cached for 5 minutes to ensure instant load times.
    """
    authentication_classes = [SafeJWTAuthentication]
    permission_classes = [AllowAny]
    
    def get(self, request):
        from datetime import datetime
        
        # Time-based cache key - rotates content every 12 hours
        time_slot = datetime.now().hour // 12
        date_str = datetime.now().strftime('%Y-%m-%d')
        cache_key = f'movies_page_data_v5_{date_str}_{time_slot}'
        cached_data = cache.get(cache_key)
        
        if cached_data:
            return Response(cached_data)
        
        # Years - same logic as MovieViewSet.years
        years = Movie.objects.exclude(year__isnull=True).values_list('year', flat=True).distinct().order_by('-year')
        
        # Genres - same logic as MovieViewSet.genres (with cache bypass for this aggregation)
        all_genre_strings = Movie.objects.exclude(genre_list='').values_list('genre_list', flat=True)
        unique_genres = set()
        for gs in all_genre_strings:
            if gs:
                for genre in gs.split(','):
                    genre = genre.strip()
                    if genre:
                        unique_genres.add(genre)
        genres = sorted(list(unique_genres))
        
        # Initial movies — all-time best first, then TMDB popularity + trending
        base_qs = Movie.objects.filter(
            has_active_links=True, 
            content_type='movie'
        ).exclude(
            genre_list__icontains='Nepali'  # Exclude Nepali movies for diverse initial content
        )
        initial_movies = _pinned_page(
            _best_movies_of_all_time(base_qs),
            base_qs.order_by('-popularity', '-cached_likes_count', '-imdb_rating'),
        )
        
        data = {
            'years': list(years),
            'genres': genres,
            'movies': initial_movies
        }
        
        # Cache for 12 hours
        cache.set(cache_key, data, 43200)
        
        return Response(data)


class SeriesPageView(APIView):
    """
    Consolidated endpoint for Series page - returns years, genres, and initial series in one request.
    Aggressively cached for 5 minutes to ensure instant load times.
    """
    authentication_classes = [SafeJWTAuthentication]
    permission_classes = [AllowAny]
    
    def get(self, request):
        from datetime import datetime
        
        # Time-based cache key - rotates content every 12 hours
        time_slot = datetime.now().hour // 12
        date_str = datetime.now().strftime('%Y-%m-%d')
        cache_key = f'series_page_data_v5_{date_str}_{time_slot}'
        cached_data = cache.get(cache_key)
        
        if cached_data:
            return Response(cached_data)
        
        # Years
        years = Movie.objects.exclude(year__isnull=True).values_list('year', flat=True).distinct().order_by('-year')
        
        # Genres
        all_genre_strings = Movie.objects.exclude(genre_list='').values_list('genre_list', flat=True)
        unique_genres = set()
        for gs in all_genre_strings:
            if gs:
                for genre in gs.split(','):
                    genre = genre.strip()
                    if genre:
                        unique_genres.add(genre)
        genres = sorted(list(unique_genres))
        
        # Initial series — all-time best first, then popularity (lazy-load the rest on scroll)
        base_qs = Movie.objects.filter(has_active_links=True, content_type='series')
        initial_series = _pinned_page(
            _iconic_series(base_qs),
            base_qs.order_by('-popularity', '-cached_likes_count', '-imdb_rating'),
        )
        
        data = {
            'years': list(years),
            'genres': genres,
            'series': initial_series
        }
        
        # Cache for 5 minutes (300 seconds)
        cache.set(cache_key, data, 43200)  # 12 hours
        
        return Response(data)


class KidsPageView(APIView):
    """
    Consolidated endpoint for Kids page - returns years, genres, and initial kids content in one request.
    Aggressively cached for 5 minutes to ensure instant load times.
    """
    authentication_classes = [SafeJWTAuthentication]
    permission_classes = [AllowAny]
    
    def get(self, request):
        from datetime import datetime
        
        # Time-based cache key - rotates content every 12 hours
        time_slot = datetime.now().hour // 12
        date_str = datetime.now().strftime('%Y-%m-%d')
        cache_key = f'animation_page_data_v5_{date_str}_{time_slot}'
        cached_data = cache.get(cache_key)
        
        if cached_data:
            return Response(cached_data)
        
        # Years
        years = Movie.objects.exclude(year__isnull=True).values_list('year', flat=True).distinct().order_by('-year')
        
        # Genres
        all_genre_strings = Movie.objects.exclude(genre_list='').values_list('genre_list', flat=True)
        unique_genres = set()
        for gs in all_genre_strings:
            if gs:
                for genre in gs.split(','):
                    genre = genre.strip()
                    if genre:
                        unique_genres.add(genre)
        genres = sorted(list(unique_genres))
        
        # Initial kids content (Animation genre) — classics first, then popularity
        base_qs = Movie.objects.filter(has_active_links=True, genre_list__icontains='Animation')
        initial_kids = _pinned_page(
            _animation_classics(base_qs, 18) + _iconic_series(base_qs, 6),
            base_qs.order_by('-popularity', '-imdb_rating'),
        )
        
        data = {
            'years': list(years),
            'genres': genres,
            'animation': initial_kids
        }
        
        # Cache for 5 minutes (300 seconds)
        cache.set(cache_key, data, 43200)  # 12 hours
        
        return Response(data)


class TrendingPageView(APIView):
    """
    Consolidated endpoint for Trending page - returns years, genres, and initial trending content in one request.
    Aggressively cached for 5 minutes to ensure instant load times.
    """
    authentication_classes = [SafeJWTAuthentication]
    permission_classes = [AllowAny]
    
    def get(self, request):
        from datetime import datetime
        
        # Time-based cache key - rotates content every 12 hours
        time_slot = datetime.now().hour // 12
        date_str = datetime.now().strftime('%Y-%m-%d')
        cache_key = f'trending_page_data_v4_{date_str}_{time_slot}'
        cached_data = cache.get(cache_key)
        
        if cached_data:
            return Response(cached_data)
        
        # Years
        years = Movie.objects.exclude(year__isnull=True).values_list('year', flat=True).distinct().order_by('-year')
        
        # Genres
        all_genre_strings = Movie.objects.exclude(genre_list='').values_list('genre_list', flat=True)
        unique_genres = set()
        for gs in all_genre_strings:
            if gs:
                for genre in gs.split(','):
                    genre = genre.strip()
                    if genre:
                        unique_genres.add(genre)
        genres = sorted(list(unique_genres))
        
        # Initial trending — all-time best first, then likes / popularity order
        base_qs = Movie.objects.filter(has_active_links=True)
        initial_trending = _pinned_page(
            _best_movies_of_all_time(base_qs, 16) + _iconic_series(base_qs, 8),
            base_qs.order_by('-cached_likes_count', '-popularity', '-imdb_rating'),
        )
        
        data = {
            'years': list(years),
            'genres': genres,
            'trending': initial_trending
        }
        
        # Cache for 5 minutes (300 seconds)
        cache.set(cache_key, data, 43200)  # 12 hours
        
        return Response(data)

class UserWatchlistViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = UserWatchlistSerializer

    def get_queryset(self):
        return UserWatchlist.objects.filter(user=self.request.user).select_related('movie')

    def create(self, request, *args, **kwargs):
        # Idempotent creation - if it exists, return success(200) instead of error(400)
        movie_id = request.data.get('movie')
        if not movie_id:
            return Response({"error": "Movie ID is required"}, status=status.HTTP_400_BAD_REQUEST)
        
        # Check if already exists
        existing = UserWatchlist.objects.filter(user=request.user, movie_id=movie_id).first()
        if existing:
            serializer = self.get_serializer(existing)
            return Response(serializer.data, status=status.HTTP_200_OK)

        # Limit to 12 items per user to optimize Supabase free tier usage
        MAX_WATCHLIST_ITEMS = 12
        current_count = UserWatchlist.objects.filter(user=request.user).count()
        if current_count >= MAX_WATCHLIST_ITEMS:
            return Response({
                "error": "You can only add 12 movies to your watchlist. Remove any movies to add more."
            }, status=status.HTTP_400_BAD_REQUEST)

        return super().create(request, *args, **kwargs)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

class UserFavoriteViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = UserFavoriteSerializer

    def get_queryset(self):
        return UserFavorite.objects.filter(user=self.request.user).select_related('movie')

    def create(self, request, *args, **kwargs):
        # Idempotent creation - if it exists, return success(200) instead of error(400)
        movie_id = request.data.get('movie')
        if not movie_id:
            return Response({"error": "Movie ID is required"}, status=status.HTTP_400_BAD_REQUEST)
        
        # Check if already exists
        existing = UserFavorite.objects.filter(user=request.user, movie_id=movie_id).first()
        if existing:
            serializer = self.get_serializer(existing)
            return Response(serializer.data, status=status.HTTP_200_OK)

        # Limit to 12 items per user to optimize Supabase free tier usage
        MAX_FAVORITE_ITEMS = 12
        current_count = UserFavorite.objects.filter(user=request.user).count()
        if current_count >= MAX_FAVORITE_ITEMS:
            return Response({
                "error": "You can only add 12 movies to your favorites. Remove any movies to add more."
            }, status=status.HTTP_400_BAD_REQUEST)

        return super().create(request, *args, **kwargs)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

class WatchHistoryViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = WatchHistorySerializer

    def get_queryset(self):
        return WatchHistory.objects.filter(user=self.request.user).select_related('movie').order_by('-last_watched')[:8]

    @action(detail=False, methods=['delete'])
    def clear_all(self, request):
        WatchHistory.objects.filter(user=request.user).delete()
        return Response({'status': 'success'}, status=status.HTTP_204_NO_CONTENT)

    def create(self, request, *args, **kwargs):
        # Custom create to handle update-or-create logic for history
        movie_id = request.data.get('movie')
        progress = request.data.get('progress', 0)
        current_time = request.data.get('current_time', 0)
        season = request.data.get('season')
        episode = request.data.get('episode')

        if not movie_id:
            return Response({"error": "Movie ID required"}, status=status.HTTP_400_BAD_REQUEST)

        # Update existing or create new
        history, created = WatchHistory.objects.update_or_create(
            user=request.user,
            movie_id=movie_id,
            defaults={
                'progress': progress,
                'current_time': current_time,
                'season': season,
                'episode': episode,
                'last_watched': timezone.now()
            }
        )
        
        # Automatically limit watch history to 8 items per user
        # This prevents database bloat and keeps Supabase free tier usage low
        MAX_WATCH_HISTORY = 8
        user_history = WatchHistory.objects.filter(user=request.user).order_by('-last_watched')
        if user_history.count() > MAX_WATCH_HISTORY:
            # Delete old items beyond the limit
            # Can't delete sliced queryset directly, so get IDs first
            ids_to_delete = list(user_history[MAX_WATCH_HISTORY:].values_list('id', flat=True))
            WatchHistory.objects.filter(id__in=ids_to_delete).delete()
        
        serializer = self.get_serializer(history)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def perform_create(self, serializer):
        # This is now handled by our manual create override
        pass


import threading
import urllib.parse
import requests
import re
import logging # Added logging

logger = logging.getLogger(__name__)

class ReviewViewSet(viewsets.ModelViewSet):
    permission_classes = [AllowAny]
    serializer_class = ReviewSerializer

    def get_queryset(self):
        movie_id = self.request.query_params.get('movie')
        if movie_id:
            return Review.objects.filter(movie_id=movie_id)
        return Review.objects.all()

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsAuthenticated()]
        return [AllowAny()]

    def create(self, request, *args, **kwargs):
        print(f"\n📝 Review Creation Attempt")
        print(f"👤 User: {request.user} (ID: {request.user.id if request.user.is_authenticated else 'Anon'})")
        print(f"🔑 Auth: {request.auth}")
        print(f"📦 Data: {request.data}")
        
        try:
            serializer = self.get_serializer(data=request.data)
            if not serializer.is_valid():
                print(f"❌ Validation Errors: {serializer.errors}")
                return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
                
            self.perform_create(serializer)
            headers = self.get_success_headers(serializer.data)
            print(f"✅ Review Created Successfully: ID {serializer.data.get('id')}")
            return Response(serializer.data, status=status.HTTP_201_CREATED, headers=headers)
        except Exception as e:
            print(f"❌ Exception during review creation: {e}")
            import traceback
            traceback.print_exc()
            raise e

    def perform_create(self, serializer):
        # Allow multiple reviews per user
        serializer.save(user=self.request.user)

    def update(self, request, *args, **kwargs):
        print(f"\n📝 Review Edit Attempt")
        print(f"👤 User: {request.user}")
        print(f"📦 Data: {request.data}")
        
        instance = self.get_object()
        if instance.user != request.user:
            print(f"❌ Permission Denied: User {request.user.id} tried to edit Review {instance.id} by User {instance.user.id}")
            return Response({"error": "You can only edit your own reviews."}, status=status.HTTP_403_FORBIDDEN)
            
        try:
            # Partial=True allows updating just rating/comment without sending movie ID again
            kwargs['partial'] = True
            serializer = self.get_serializer(instance, data=request.data, partial=True)
            if not serializer.is_valid():
                print(f"❌ Edit Validation Errors: {serializer.errors}")
                return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
                
            self.perform_update(serializer)
            print(f"✅ Review Updated Successfully: ID {instance.id}")
            return Response(serializer.data)
        except Exception as e:
             print(f"❌ Exception during review update: {e}")
             import traceback
             traceback.print_exc()
             raise e

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.user != request.user:
            return Response({"error": "You can only delete your own reviews."}, status=status.HTTP_403_FORBIDDEN)
        return super().destroy(request, *args, **kwargs)

class MovieInteractionViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = MovieInteractionSerializer

    def get_queryset(self):
        return MovieInteraction.objects.filter(user=self.request.user)

    @action(detail=False, methods=['post'])
    def toggle(self, request):
        movie_id = request.data.get('movie')
        interaction_type = request.data.get('interaction_type')
        
        if not movie_id or interaction_type not in ['like', 'dislike']:
            return Response({"error": "Invalid data"}, status=status.HTTP_400_BAD_REQUEST)
            
        try:
            interaction = MovieInteraction.objects.get(user=request.user, movie_id=movie_id)
            if interaction.interaction_type == interaction_type:
                # Same type, so toggle off
                interaction.delete()
                return Response({"status": "removed", "type": interaction_type})
            else:
                # Different type, so switch
                interaction.interaction_type = interaction_type
                interaction.save()
                return Response({"status": "switched", "type": interaction_type})
        except MovieInteraction.DoesNotExist:
            # Create new interaction
            MovieInteraction.objects.create(
                user=request.user,
                movie_id=movie_id,
                interaction_type=interaction_type
            )
            return Response({"status": "added", "type": interaction_type})


class MovieViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Movie.objects.none() # Set in get_queryset
    lookup_field = 'imdb_id'
    pagination_class = StandardCursorPagination
    authentication_classes = [SafeJWTAuthentication]

    def get_serializer_class(self):
        if self.action == 'list':
            return MovieListSerializer
        return MovieSerializer

    def list(self, request, *args, **kwargs):
        # EGRESS OPTIMIZATION: Cache responses for 1 hour (3600 seconds)
        # This dramatically reduces Supabase egress by serving cached responses
        # Only caches non-search, non-paginated requests (cursor=None, search=None)
        # Expected reduction: 80% egress savings for browsing users
        from django.core.cache import cache
        from django.utils.encoding import force_str
        import hashlib
        
        # Generate cache key from query params
        cursor = request.query_params.get('cursor')
        search = request.query_params.get('search')
        
        # Only cache initial page loads without search (most common use case)
        if not cursor and not search:
            cache_key_raw = f"movie_list_{request.query_params.urlencode()}"
            cache_key = f"view_{hashlib.md5(force_str(cache_key_raw).encode()).hexdigest()}"
            
            cached_response = cache.get(cache_key)
            if cached_response:
                return Response(cached_response)
        
        ordering = request.query_params.get('ordering')
        
        # Only use the "random slice" optimization for initial/single-page loads 
        # (like carousels or home page hero) where no specific offset/cursor is requested.
        if ordering == 'random' and not cursor:
            # Detect if any specific filters are applied
            # Clean up query params
            def to_int(val):
                try:
                    return int(val) if val else None
                except:
                    return None

            year_from = to_int(request.query_params.get('year_from'))
            year_to = to_int(request.query_params.get('year_to'))
            year = to_int(request.query_params.get('year'))
            genre = request.query_params.get('genre')
            content_type = request.query_params.get('content_type')
            is_kids = request.query_params.get('is_kids', 'false').lower() == 'true'
            
            exclude_ids_raw = request.query_params.get('exclude_ids', '')
            exclude_ids = [id.strip() for id in exclude_ids_raw.split(',') if id.strip()]
            
            exclude_titles_raw = request.query_params.get('exclude_titles', '')
            exclude_titles = [t.strip().lower() for t in exclude_titles_raw.split(',') if t.strip()]
            
            has_filters = any([year_from, year_to, year, genre])
            
            from recommendations.utils import get_tmdb_list
            from recommendations.views import get_random_movies, GENRE_MAP
            import random
            from concurrent.futures import ThreadPoolExecutor
            
            results_pool = []
            pool_imdb_ids = set(exclude_ids)
            pool_titles = set(exclude_titles)
            
            # Helper to fetch TMDB pages in parallel
            def fetch_tmdb_pages(category, media_type, genre_id=None, year=None, year_from=None, year_to=None, num_pages=15):
                titles = []
                with ThreadPoolExecutor(max_workers=10) as executor:
                    futures = [
                        executor.submit(get_tmdb_list, category, media_type, page=p, genre_id=genre_id, year=year, year_from=year_from, year_to=year_to)
                        for p in range(1, num_pages + 1)
                    ]
                    for future in futures:
                        try:
                            items = future.result()
                            if items:
                                titles.extend([item['title'] for item in items])
                        except Exception as e:
                            print(f"Error fetching TMDB page: {e}")
                return list(set(titles)) # Deduplicate titles

            # SCENARIO A: No Filters - Personalization / Trending
            if not has_filters:
                # 1. Personalization for authenticated users
                if request.user.is_authenticated:
                    user = request.user
                    history_ids = WatchHistory.objects.filter(user=user).exclude(movie_id__in=exclude_ids).values_list('movie_id', flat=True)
                    favorite_ids = UserFavorite.objects.filter(user=user).exclude(movie_id__in=exclude_ids).values_list('movie_id', flat=True)
                    watchlist_ids = UserWatchlist.objects.filter(user=user).exclude(movie_id__in=exclude_ids).values_list('movie_id', flat=True)
                    
                    interacted_ids = list(set(list(history_ids) + list(favorite_ids) + list(watchlist_ids)))
                    
                    if interacted_ids:
                        p_query = Q(imdb_id__in=interacted_ids, has_active_links=True)
                        p_query &= ~Q(imdb_id__in=exclude_ids)
                        if content_type: p_query &= Q(content_type=content_type)
                        if is_kids: p_query &= Q(genre_list__icontains='Animation')
                        
                        personal_pool = list(Movie.objects.filter(p_query).distinct()[:50])
                        for m in personal_pool:
                            if m.title.lower() not in pool_titles:
                                results_pool.append(m)
                                pool_imdb_ids.add(m.imdb_id)
                                pool_titles.add(m.title.lower())

                # 2. Trending/Popular fallback (Fetch Deep: 20 pages ~ 400 items)
                if len(results_pool) < 20:
                    tmdb_titles = fetch_tmdb_pages('trending', content_type or 'movie', num_pages=20)
                    if not tmdb_titles:
                        tmdb_titles = fetch_tmdb_pages('popular', content_type or 'movie', num_pages=20)
                    
                    if tmdb_titles:
                        # Batch query for efficiency
                        t_query = Q(title__in=tmdb_titles, has_active_links=True)
                        if content_type: t_query &= Q(content_type=content_type)
                        if is_kids: t_query &= Q(genre_list__icontains='Animation')
                        
                        trending_pool = list(Movie.objects.filter(t_query).exclude(imdb_id__in=pool_imdb_ids).distinct()[:300])
                        
                        # Shuffle the candidate pool to ensure variety on refresh
                        random.shuffle(trending_pool)
                        
                        for m in trending_pool:
                            if m.title.lower() not in pool_titles:
                                results_pool.append(m)
                                pool_imdb_ids.add(m.imdb_id)
                                pool_titles.add(m.title.lower())

            # SCENARIO B: Filters Applied - Massive TMDB Filtered Discovery
            else:
                genre_id = GENRE_MAP.get(genre) if genre else None
                
                # Fetch Massive: 25 pages ~ 500 items (Using full range)
                tmdb_titles = fetch_tmdb_pages(
                    'discover', 
                    content_type or 'movie', 
                    genre_id=genre_id, 
                    year=year,
                    year_from=year_from,
                    year_to=year_to,
                    num_pages=25
                )
                
                if tmdb_titles:
                    f_query = Q(title__in=tmdb_titles, has_active_links=True)
                    if content_type: f_query &= Q(content_type=content_type)
                    if is_kids: f_query &= Q(genre_list__icontains='Animation')
                    if year: 
                        f_query &= Q(year=year)
                    else:
                        if year_from: f_query &= Q(year__gte=year_from)
                        if year_to: f_query &= Q(year__lte=year_to)
                    
                    filtered_tmdb_pool = list(Movie.objects.filter(f_query).exclude(imdb_id__in=pool_imdb_ids).distinct()[:400])
                    
                    # Shuffle to avoid same results on refresh
                    random.shuffle(filtered_tmdb_pool)
                    
                    for m in filtered_tmdb_pool:
                        if m.title.lower() not in pool_titles:
                            results_pool.append(m)
                            pool_imdb_ids.add(m.imdb_id)
                            pool_titles.add(m.title.lower())

            # 3. Last Resort: Random Sampling from local DB (Expanded padding)
            if len(results_pool) < 20:
                qs = Movie.objects.filter(has_active_links=True).exclude(imdb_id__in=pool_imdb_ids)
                if content_type: qs = qs.filter(content_type=content_type)
                
                if year:
                    qs = qs.filter(year=year)
                else:
                    if year_from: qs = qs.filter(year__gte=year_from)
                    if year_to: qs = qs.filter(year__lte=year_to)
                
                if genre: qs = qs.filter(genre_list__icontains=genre)
                if is_kids: qs = qs.filter(genre_list__icontains='Animation')
                
                local_ids = list(qs.values_list('imdb_id', flat=True))
                if local_ids:
                    sample_size = min(50, len(local_ids))
                    sampled_ids = random.sample(local_ids, sample_size)
                    padding = list(Movie.objects.filter(imdb_id__in=sampled_ids))
                    for m in padding:
                        if m.title.lower() not in pool_titles:
                            results_pool.append(m)
                            pool_imdb_ids.add(m.imdb_id)
                            pool_titles.add(m.title.lower())

            # Shuffle and Return
            random.shuffle(results_pool)
            limit_param = request.query_params.get('limit') or request.query_params.get('page_size')
            limit = int(limit_param) if limit_param else 20
            final_results = results_pool[:limit]
            
            serializer = self.get_serializer(final_results, many=True)
            return Response({
                'count': len(results_pool),
                'next': None,
                'previous': None,
                'results': serializer.data
            })

            
        # Offset/limit pagination for infinite scroll (movies/series/trending/animation)
        if not cursor:
            queryset = self.filter_queryset(self.get_queryset())
            
            # Optimization: for simple suggestions/lookups, return directly to preserve relevance order
            # and bypass pagination overhead/ordering overrides
            is_simple = request.query_params.get('simple', 'false').lower() == 'true'
            if is_simple:
                limit_param = request.query_params.get('limit') or request.query_params.get('page_size')
                limit = int(limit_param) if limit_param else 8
                results = queryset[:limit]
                serializer = self.get_serializer(results, many=True)
                return Response({
                    'count': queryset.count(),
                    'next': None,
                    'previous': None,
                    'results': serializer.data
                })

            offset_param = request.query_params.get('offset')
            limit_param = request.query_params.get('limit') or request.query_params.get('page_size')
            if offset_param is not None or limit_param is not None:
                offset = max(0, int(offset_param or 0))
                limit = min(max(1, int(limit_param or 54)), 100)
                max_total = 600  # soft cap for listing pages
                if offset >= max_total:
                    return Response({
                        'count': max_total,
                        'next': None,
                        'previous': None,
                        'results': []
                    })
                slice_end = min(offset + limit, max_total)
                page_qs = list(queryset[offset:slice_end])
                serializer = self.get_serializer(page_qs, many=True)
                has_next = len(page_qs) == limit and slice_end < max_total
                next_url = None
                if has_next:
                    params = request.query_params.copy()
                    params['offset'] = str(slice_end)
                    params['limit'] = str(limit)
                    next_url = f"{request.path}?{params.urlencode()}"
                return Response({
                    'count': None,
                    'next': next_url,
                    'previous': None,
                    'results': serializer.data
                })

            # Cursor path: do not hard-cap the queryset so scrolling can continue
            self.queryset = queryset
        
        # Call parent list method
        response = super().list(request, *args, **kwargs)
        
        # Cache the response if it's a cacheable request
        if not cursor and not search and response.status_code == 200:
            cache_key_raw = f"movie_list_{request.query_params.urlencode()}"
            cache_key = f"view_{hashlib.md5(force_str(cache_key_raw).encode()).hexdigest()}"
            cache.set(cache_key, response.data, 43200)  # Cache for 12 hours
            
        return response

    @action(detail=True, methods=['get'])
    def user_status(self, request, imdb_id=None):
        if not request.user.is_authenticated:
            return Response({
                "is_in_watchlist": False,
                "is_favorite": False,
                "watch_history": None
            })
        
        movie = self.get_object()
        is_in_watchlist = UserWatchlist.objects.filter(user=request.user, movie=movie).exists()
        is_favorite = UserFavorite.objects.filter(user=request.user, movie=movie).exists()
        history = WatchHistory.objects.filter(user=request.user, movie=movie).first()
        history_data = WatchHistorySerializer(history).data if history else None
        
        interaction = MovieInteraction.objects.filter(user=request.user, movie=movie).first()
        interaction_type = interaction.interaction_type if interaction else None

        return Response({
            "is_in_watchlist": is_in_watchlist,
            "is_favorite": is_favorite,
            "watch_history": history_data,
            "interaction_type": interaction_type
        })
    
    @action(detail=True, methods=['get'])
    def tmdb_metadata(self, request, imdb_id=None):
        """
        Fetch TMDB metadata (synopsis, directors, etc.) independently.
        Used for lazy-loading on the frontend to improve initial page load.
        """
        movie = self.get_object()
        from streaming.services import TMDBService
        
        tmdb_data = TMDBService.get_movie_details(
            movie.imdb_id,
            movie.content_type
        )
        
        if not tmdb_data:
            return Response({"error": "Metadata not found"}, status=status.HTTP_404_NOT_FOUND)
            
        return Response(tmdb_data)
    
    def get_queryset(self):
        # PERFORMANCE: Skip heavy annotations for suggestions/simple lookups
        is_simple = self.request.query_params.get('simple', 'false').lower() == 'true'
        
        if is_simple:
            # For simple/suggestion queries, only fetch minimal fields
            queryset = Movie.objects.filter(links__is_active=True).distinct().only(
                'imdb_id', 'title', 'year', 'poster_url', 'content_type'
            )
        else:
            # Use cached fields instead of expensive annotations
            # These are automatically updated by signals when interactions/reviews change
            queryset = Movie.objects.all()
        
        # Only prefetch links when viewing the detail (which uses MovieSerializer)
        if self.action == 'retrieve':
            from django.db.models import Prefetch
            queryset = queryset.prefetch_related(
                Prefetch('links', queryset=StreamingLink.objects.filter(is_active=True))
            )
        
        # GLOBAL FILTER: Only show items that have at least one active streaming link
        # This ensures every movie/TV show shown is actually playable
        # PERFORMANCE: Use the denormalized has_active_links field to avoid expensive joins/distinct
        queryset = queryset.filter(has_active_links=True)
        content_type = self.request.query_params.get('content_type')
        search = self.request.query_params.get('search')
        year = self.request.query_params.get('year')
        genre = self.request.query_params.get('genre')
        is_upcoming = self.request.query_params.get('is_upcoming')

        # DEFAULT: Exclude upcoming content from main lists unless is_upcoming=true is passed
        current_year = timezone.now().year
        if is_upcoming and is_upcoming.lower() == 'true':
            # Include status='Upcoming' OR year > current_year
            queryset = queryset.filter(Q(status='Upcoming') | Q(year__gt=current_year))
        else:
            # Exclude status='Upcoming' AND year > current_year
            queryset = queryset.exclude(status='Upcoming').exclude(year__gt=current_year)

        if content_type:
            queryset = queryset.filter(content_type=content_type)

        # Keep movies listing consistent with movies-page-data (Nepali browsed via genre filter)
        if content_type == 'movie' and (not genre or genre.lower() != 'nepali'):
            queryset = queryset.exclude(genre_list__icontains='Nepali')

        if search:
            from django.db.models import Case, When, Value, IntegerField
            
            # Normalize search query
            search_lower = search.lower().strip()
            search_words = [w for w in search_lower.split() if len(w) > 1]
            
            # Build the filter: title or plot contains the search term
            title_filter = Q(title__icontains=search_lower)
            # Optimization: Skip plot search for suggestions (simple=true) to increase accuracy
            plot_filter = Q()
            if not is_simple and hasattr(Movie, 'plot'):
                plot_filter = Q(plot__icontains=search_lower)
            
            # For multi-word searches, also check if all words are present
            if len(search_words) > 1:
                # Check if all words appear in title (in any order)
                word_filters = Q()
                for word in search_words:
                    word_filters &= Q(title__icontains=word)
                title_filter = title_filter | word_filters
            
            queryset = queryset.filter(title_filter | plot_filter)
            
            # Enhanced relevance scoring (Lower Value = Higher Priority)
            relevance_cases = [
                # 1. Exact title match (highest priority)
                When(title__iexact=search_lower, then=Value(1)),
                # 2. Title starts with search term
                When(title__istartswith=search_lower, then=Value(2)),
            ]
            
            # 3. Whole Word Match (Case Insensitive)
            # Higher priority than "contains" but lower than "starts with"
            # We can approximate this by checking for space before the word
            relevance_cases.append(When(title__icontains=f" {search_lower}", then=Value(3)))
            
            # 4. Exact word match for multi-word queries (all words present)
            if len(search_words) > 1:
                all_words_condition = Q()
                for word in search_words:
                    all_words_condition &= Q(title__icontains=word)
                relevance_cases.append(When(all_words_condition, then=Value(4)))
            
            # 5. Title contains search term anywhere
            relevance_cases.append(When(title__icontains=search_lower, then=Value(5)))
            
            # 6. Plot/description contains search term (lower priority, only for main search)
            if not is_simple and hasattr(Movie, 'plot'):
                relevance_cases.append(When(plot__icontains=search_lower, then=Value(10)))
            

            
            queryset = queryset.annotate(
                relevance=Case(
                    *relevance_cases,
                    default=Value(10),
                    output_field=IntegerField(),
                )
            )

        year_min = self.request.query_params.get('year_min')
        year_max = self.request.query_params.get('year_max')

        if year:
            queryset = queryset.filter(year=year)
        if year_min:
            queryset = queryset.filter(year__gte=year_min)
        if year_max:
            queryset = queryset.filter(year__lte=year_max)

        if genre:
            # Optimized: Use the indexed genre_list instead of scanning JSON metadata
            queryset = queryset.filter(genre_list__icontains=genre)

        is_kids = self.request.query_params.get('is_kids')
        if is_kids and is_kids.lower() == 'true':
            # Strictly Animation only as per user request (no general Family content)
            queryset = queryset.filter(genre_list__icontains='Animation')

        imdb_ids = self.request.query_params.get('imdb_ids')
        if imdb_ids:
            id_list = imdb_ids.split(',')
            queryset = queryset.filter(imdb_id__in=id_list)

        # Ordering
        ordering = self.request.query_params.get('ordering')
        if search:
            # Always prioritize relevance when searching
            order_fields = ['relevance']
            if ordering:
                requested = [f.replace('id', 'imdb_id') if f == 'id' or f == '-id' else f for f in ordering.split(',')]
                # Avoid redundant sorting
                requested = [f for f in requested if f != 'relevance']
                order_fields.extend(requested)
            
            # Always add tie-breakers to ensure stability and quality (Year, then ID)
            if '-year' not in order_fields and 'year' not in order_fields:
                order_fields.append('-year')
            if 'imdb_id' not in order_fields and '-imdb_id' not in order_fields:
                order_fields.append('-imdb_id')
                
            queryset = queryset.order_by(*order_fields)
        elif ordering:
            if ordering == 'random':
                # Variety is now handled in the list() method via random offset for speed.
                # For paginated requests (page > 1), we use a stable sort to avoid duplicates.
                queryset = queryset.order_by('-year', '-imdb_id')
            else:
                # Support multiple fields e.g., "-year,-imdb_id"
                fields = ordering.split(',')
                # Safety check: replace 'id' with 'imdb_id' if passed
                fields = [f.replace('id', 'imdb_id') if f == 'id' or f == '-id' else f for f in fields]
                queryset = queryset.order_by(*fields)
        else:
            # Default ordering — TMDB popularity + trending (no year bias)
            queryset = queryset.order_by('-popularity', '-cached_likes_count', '-imdb_rating', '-imdb_id')

        return queryset

    @action(detail=False, methods=['post'], url_path='refresh')
    def refresh_all(self, request):
        try:
            def run_scrapers():
                try:
                    call_command('scrape_all_sites', sites=['movietreasures', 'fmovies'])
                except Exception as e:
                    print(f"Error in background scraping: {e}")
            
            thread = threading.Thread(target=run_scrapers)
            thread.daemon = True
            thread.start()
            
            return Response({
                "status": "Scraping started for all sites.",
                "message": "This process runs in the background. Check back in a few minutes."
            }, status=status.HTTP_202_ACCEPTED)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=False, methods=['post'], url_path='refresh-site')
    def refresh_site(self, request):
        site = request.data.get('site')
        
        valid_sites = ['movietreasures', 'fmovies', 'makemovies', 'simple_movies']
        if site not in valid_sites:
            return Response({
                "error": f"Invalid site. Choose from: {', '.join(valid_sites)}"
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            def run_scraper():
                try:
                    call_command('scrape_target', site)
                except Exception as e:
                    print(f"Error in background scraping: {e}")
            
            thread = threading.Thread(target=run_scraper)
            thread.daemon = True
            thread.start()
            
            return Response({
                "status": f"Scraping started for {site}.",
                "message": "This process runs in the background. Check back in a few minutes."
            }, status=status.HTTP_202_ACCEPTED)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=False, methods=['get'], url_path='suggestions')
    def suggestions(self, request):
        """
        Ultra-fast search suggestions - single optimized query
        """
        from django.core.cache import cache
        from django.db.models import Case, When, Value, IntegerField, Max
        
        # Trim whitespace from query (fixes "the doctor " vs "the doctor")
        query = request.query_params.get('q', '').strip()
        
        # Require minimum 2 characters
        if len(query) < 2:
            return Response([])
        
        # Create cache key
        content_type = request.query_params.get('content_type', '')
        cache_key = f'search_v3:{query.lower()}:{content_type}'
        
        # Try cache first (10 minute TTL for instant responses)
        cached_result = cache.get(cache_key)
        if cached_result is not None:
            return Response(cached_result)
        
        # OPTIMIZED: Simplified query for maximum speed
        # Use indexed title field with basic relevance
        from django.db.models import Q
        from recommendations.views import MOVIE_LIST_FIELDS
        
        queryset = Movie.objects.filter(
            title__icontains=query,
            has_active_links=True
        ).annotate(
            relevance=Case(
                # Exact match gets priority 1
                When(title__iexact=query, then=Value(1)),
                # Starts with gets priority 2
                When(title__istartswith=query, then=Value(2)),
                # Contains anywhere gets priority 3
                default=Value(3),
                output_field=IntegerField()
            )
        ).only(*MOVIE_LIST_FIELDS).order_by('relevance', '-year')[:10]
        
        # Convert to list and optimize poster URL (send only filename)
        result = []
        for movie in queryset:
            poster = movie.poster_url
            if poster and 'image.tmdb.org' in poster:
                poster = poster.split('/')[-1]
                
            result.append({
                'imdb_id': movie.imdb_id,
                'title': movie.title,
                'year': movie.year,
                'poster': poster,
                'content_type': movie.content_type,
                'relevance': movie.relevance
            })
        
        # Cache for 1 hour (3600 seconds) for instant subsequent searches
        cache.set(cache_key, result, 3600)
        
        return Response(result)

    @action(detail=False, methods=['get'], url_path='years')
    def years(self, request):
        years = Movie.objects.exclude(year__isnull=True).values_list('year', flat=True).distinct().order_by('-year')
        return Response(list(years))

    @action(detail=False, methods=['get'], url_path='genres')
    def genres(self, request):
        """
        Returns a sorted list of unique genres found in all movies.
        Uses a cache to avoid expensive processing on every request.
        """
        from django.core.cache import cache
        
        cached_genres = cache.get('unique_movie_genres')
        if cached_genres:
            return Response(cached_genres)

        # Efficiently extract genres from the comma-separated genre_list field
        all_genre_strings = Movie.objects.exclude(genre_list='').values_list('genre_list', flat=True)
        unique_genres = set()
        for gs in all_genre_strings:
            if gs:
                # Split and clean
                for genre in gs.split(','):
                    genre = genre.strip()
                    if genre:
                        unique_genres.add(genre)
        
        result = sorted(list(unique_genres))
        # Cache for 12 hours
        cache.set('unique_movie_genres', result, 43200)
        return Response(result)


class MovieWatchView(APIView):
    """Enhanced watch view that marks problematic servers for proxy usage"""
    authentication_classes = [SafeJWTAuthentication]
    permission_classes = [AllowAny]
    
    def get(self, request, imdb_id):
        from django.core.cache import cache
        import logging
        logger = logging.getLogger(__name__)
        
        # EGRESS OPTIMIZATION: Cache entire watch response for 12 hours
        cache_key = f'movie_watch_v3_{imdb_id}'
        
        try:
            cached_data = cache.get(cache_key)
            if cached_data:
                logger.info(f"✅ CACHE HIT: MovieWatchView for {imdb_id}")
                return Response(cached_data)
        except Exception as e:
            logger.warning(f"Cache read error for {imdb_id}: {e}")
        
        # PERFORMANCE: Use cached fields from database instead of expensive annotations
        from django.db.models import Prefetch
        movie = get_object_or_404(
            Movie.objects.prefetch_related(
                Prefetch('links', queryset=StreamingLink.objects.filter(is_active=True))
            ), 
            imdb_id=imdb_id
        )
        
        serializer = MovieSerializer(movie)
        data = serializer.data
        
        # Domains that MUST use proxy due to X-Frame-Options or other restrictions
        PROXY_DOMAINS = [
            'vidsrc.to', 'vidsrc.pro', 'vidsrc.su', 'vidsrc.xyz', 'vidsrc.pm', 'vidsrc.cc',
            'vsembed.su', 'vsembed.ru',
            'vidplay.to', 'smashystream.com', 'superembed.stream', '2embed.cc', 'autoembed.cc', 'multiembed.mov'
        ]
        
        # Condition: Check if this is a Nepali movie
        is_nepali = 'Nepali' in (movie.genre_list or "") or (movie.metadata or {}).get('original_language') == 'ne'

        # Priority mapping for servers (higher = better)
        # vidsrc.me DNS is dead — vsembed.su/ru are the primary replacements
        SERVER_PRIORITY = {
            'vidfast': 1100,       # Primary - resolves m3u8 for movie + series by IMDb id
            '111movies': 1050,     # Soap2day's default player (player.vidmario.net), TMDB-keyed
            'vsembed su': 1000,    # vsembed.su (replaces vidsrc.me)
            'vsembed ru': 980,     # Secondary - vsembed.ru (mirror)
            'vidsrc vip': 960,     # Alias for vsembed.su
            'vidsrc cc': 940,      # Alias for vsembed.su
            'multiembed hd': 900,  # Verified working
            '2embed': 880,         # Verified working
            'vidsrc to': 800,
            'vidsrc su': 750,
            'vidsrc xyz': 700,
            'vidsrc pm': 650,
            'superembed hd': 620,
            'smashystream': 520,
            'autoembed': 510,
            'vidsrc pro': 500,
            'vidcloud': 80,
            'doodstream': 10,
        }
        
        # If Nepali, YouTube is the ONLY priority server
        if is_nepali:
            SERVER_PRIORITY['youtube'] = 2000

        # Extract TMDB ID for certain providers
        tmdb_id = ""
        if movie.source_url:
            import re
            tmdb_match = re.search(r'/(movie|tv)/(\d+)', movie.source_url)
            if tmdb_match:
                tmdb_id = tmdb_match.group(2)

        # INJECTION: Add standard backup servers to ensure redundancy
        # !!! SKIP VidSrc injection for Nepali movies as requested !!!
        backup_servers = []
        if not is_nepali:
            backup_servers = [
                # === PRIMARY: every movie/series opens here first ===
                {'name': 'VidFast', 'base': VIDFAST_EMBED_BASE, 'type': 'vidfast', 'priority': 1100},
                # === Soap2day's own default player, TMDB only ===
                {'name': '111Movies', 'base': VIDMARIO_EMBED_BASE, 'type': 'vidmario', 'priority': 1050},
                # === vsembed.su / vsembed.ru replace dead vidsrc.me ===
                {'name': 'VSEmbed SU', 'base': VSEMbed_EMBED_BASE, 'type': 'vsembed', 'priority': 1000},
                {'name': 'VSEmbed RU', 'base': VSEMbed_EMBED_BASE_RU, 'type': 'vsembed', 'priority': 980},
                # === VidSrc alias names (both point to vsembed.su) ===
                {'name': 'VidSrc VIP', 'base': VSEMbed_EMBED_BASE, 'type': 'vsembed', 'priority': 960},
                {'name': 'VidSrc CC', 'base': VSEMbed_EMBED_BASE, 'type': 'vsembed', 'priority': 940},
                # === Verified working alternatives ===
                {'name': 'MultiEmbed HD', 'base': 'https://multiembed.mov/?video_id=', 'type': 'multiembed', 'priority': 900},
                {'name': '2Embed', 'base': 'https://www.2embed.cc/embed/', 'type': '2embed', 'priority': 880},
                # === Other VidSrc clones (may or may not work) ===
                {'name': 'VidSrc TO', 'base': 'https://vidsrc.to/embed/', 'type': 'vidsrc_v2', 'priority': 800},
                {'name': 'VidSrc SU', 'base': 'https://vidsrc.su/embed/', 'type': 'vidsrc_v2', 'priority': 750},
                {'name': 'VidSrc XYZ', 'base': 'https://vidsrc.xyz/embed/', 'type': 'vidsrc_v2', 'priority': 700},
                {'name': 'VidSrc PM', 'base': 'https://vidsrc.pm/v2/embed/', 'type': 'vidsrc_v2', 'priority': 650},
                {'name': 'SuperEmbed HD', 'base': 'https://superembed.stream/embed.php?video_id=', 'type': 'superembed', 'priority': 620},
                {'name': 'SmashyStream', 'base': 'https://embed.smashystream.com/play/', 'type': 'smashystream', 'priority': 520},
                {'name': 'AutoEmbed', 'base': 'https://player.autoembed.cc/embed/', 'type': 'autoembed', 'priority': 510},
                {'name': 'VidSrc PRO', 'base': 'https://vidsrc.pro/v2/embed/', 'type': 'vidsrc_v2', 'priority': 500},
            ]
        
        injected_links = []
        for server in backup_servers:
            url = ""
            if movie.content_type == 'series':
                if server['type'] == 'vsembed':
                    url = f"{server['base']}tv/{imdb_id}/1-1"
                elif server['type'] == 'vidsrc_v2':
                    url = f"{server['base']}tv/{imdb_id}/1/1"
                elif server['type'] == 'autoembed' and tmdb_id:
                    url = f"{server['base']}tv/{tmdb_id}?s=1&e=1"
                elif server['type'] == 'multiembed':
                    url = f"{server['base']}{imdb_id}&s=1&e=1"
                elif server['type'] == 'vidfast':
                    url = f"{server['base']}tv/{imdb_id}/1/1"
                elif server['type'] == 'vidmario' and tmdb_id:
                    url = f"{server['base']}tv/{tmdb_id}/1/1"
                else: # 2embed
                    url = f"https://www.2embed.cc/embedtv/{imdb_id}&s=1&e=1"
            else:
                if server['type'] == 'vsembed':
                    url = f"{server['base']}movie/{imdb_id}"
                elif server['type'] == 'autoembed' and tmdb_id:
                    url = f"{server['base']}movie/{tmdb_id}"
                elif server['type'] == 'multiembed':
                    url = f"{server['base']}{imdb_id}"
                elif server['type'] == 'vidmario' and tmdb_id:
                    url = f"{server['base']}movie/{tmdb_id}"
                else:
                    url = f"{server['base']}movie/{imdb_id}"

            if not url:
                continue
                
            injected_links.append({
                'id': f"injected_{server['name'].lower().replace(' ', '_')}",
                'link_id': None,
                'server_name': server['name'],
                'stream_url': url,
                'quality': 'HD',
                'language': 'EN',
                'is_active': True,
                'priority': server['priority'],
                'needs_proxy': False,
                'is_injected': True
            })

        processed_links = []
        # Add original links from the serializer (already prefetched)
        for link in data.get('links', []):
            link['is_injected'] = False
            stream_url = (link.get('stream_url') or '').lower()
            server_name = (link.get('server_name') or '').lower()
            
            # --- USER RULE: Only show YouTube for Nepali movies, Hide YouTube for others ---
            if is_nepali:
                if 'youtube' not in stream_url:
                    continue # Hide internal embeds/VidSrc for Nepali movies
            else:
                if 'youtube' in stream_url:
                    continue # Hide YouTube links for non-Nepali movies to avoid confusion
            # ------------------------------------------------------------------------------

            # Use already present 'id' from serializer instead of DB lookup
            link['link_id'] = link.get('id')
            if is_vidsrc_vip_or_cc(server_name, link.get('stream_url', '')):
                link['stream_url'] = build_vsembed_url(imdb_id, movie.content_type)
            stream_url = (link.get('stream_url') or '').lower()
            link['needs_proxy'] = any(domain in stream_url for domain in PROXY_DOMAINS)
            
            # Add priority for sorting
            prio = 0
            for name, p in SERVER_PRIORITY.items():
                if name in server_name:
                    prio = p
                    break
            link['priority'] = prio
            processed_links.append(link)
        
        # Merge Injected + Original (avoid duplicates by domain; VIP/CC share vsembed.su)
        final_processed = processed_links.copy()
        existing_domains = [l['stream_url'].split('/')[2] for l in processed_links if '/' in l.get('stream_url', '')]
        existing_server_names = {(l.get('server_name') or '').lower() for l in processed_links}
        
        for inj in injected_links:
            try:
                inj_name = (inj.get('server_name') or '').lower()
                if inj_name in existing_server_names:
                    continue
                inj_domain = inj['stream_url'].split('/')[2]
                allow_shared_domain = inj_name in ('vidsrc vip', 'vidsrc cc')
                if inj_domain not in existing_domains or allow_shared_domain:
                    final_processed.append(inj)
                    existing_server_names.add(inj_name)
                    if inj_domain not in existing_domains:
                        existing_domains.append(inj_domain)
            except IndexError:
                continue

        # Sort links: Priority High to Low
        final_processed.sort(key=lambda x: x.get('priority', 0), reverse=True)
        data['links'] = final_processed
        
        # Cache the processed response for 12 hours (43200 seconds)
        try:
            cache.set(cache_key, data, 43200)
            logger.info(f"💾 CACHE SET: MovieWatchView for {imdb_id} (12 hours)")
        except Exception as e:
            logger.warning(f"Cache write error for {imdb_id}: {e}")
        
        return Response(data)



@xframe_options_exempt
@require_http_methods(["GET"])
def player_proxy(request, imdb_id, link_id):
    """
    Enhanced proxy that fetches embed page content and bypasses sandbox/CORS restrictions
    Removes sandbox detection scripts and adds anti-detection measures.
    Supports season/episode for series.
    """
    try:
        movie = Movie.objects.get(imdb_id=imdb_id)
        link = StreamingLink.objects.filter(id=link_id, is_active=True).first()
        
        if not link:
            return HttpResponse("Link not found or inactive", status=404)
        
        stream_url = link.stream_url
        
        # Handle TV Show parameters for VidSrc style links
        season = request.GET.get('s')
        episode = request.GET.get('e')
        start_time = request.GET.get('t') or request.GET.get('start')
        
        if is_vidsrc_vip_or_cc(link.server_name, stream_url):
            stream_url = build_vsembed_url(
                movie.imdb_id, movie.content_type, season, episode
            )
        elif movie.content_type == 'series' and (
            'vidsrc' in stream_url.lower() or 'vidplay' in stream_url.lower() or 'vsembed' in stream_url.lower()
        ):
            import re
            # vidsrc clones style: .../tv/{id}/{s}/{e}
            vidsrc_clones = [
                'vidsrc.to', 'vidsrc.xyz', 'vidsrc.pm', 'vidsrc.cc', 'vidsrc.pro', 'vidsrc.su',
                'vidsrc.vip', 'vsembed.su', 'vsembed.ru', 'vidplay.to',
            ]
            if any(clone in stream_url.lower() for clone in vidsrc_clones) and season and episode:
                if 'vsembed.su' in stream_url.lower() or 'vsembed.ru' in stream_url.lower():
                    stream_url = re.sub(
                        r'(/tv/[^/]+).*',
                        r'\1/' + f'{season}-{episode}',
                        stream_url,
                    )
                elif '/tv/' in stream_url:
                    stream_url = re.sub(r'(/tv/[^/]+).*', r'\1/' + f"{season}/{episode}", stream_url)
                elif '/embed/tv/' in stream_url:
                    stream_url = re.sub(r'(/embed/tv/[^/]+).*', r'\1/' + f"{season}/{episode}", stream_url)
                elif '/v2/embed/tv/' in stream_url:
                    stream_url = re.sub(r'(/v2/embed/tv/[^/]+).*', r'\1/' + f"{season}/{episode}", stream_url)
            
            # SmashyStream style
            elif 'smashystream.com' in stream_url.lower() and season and episode:
                tmdb_id = None
                if movie.source_url:
                    tmdb_match = re.search(r'/(movie|tv)/(\d+)', movie.source_url)
                    if tmdb_match: tmdb_id = tmdb_match.group(2)
                
                if tmdb_id:
                    stream_url = f"https://embed.smashystream.com/play/series?tmdb={tmdb_id}&season={season}&episode={episode}"
                else:
                    stream_url = f"https://embed.smashystream.com/play/series?imdb={movie.imdb_id}&season={season}&episode={episode}"

            # MultiEmbed style
            elif 'multiembed.mov' in stream_url.lower():
                separator = '&' if '?' in stream_url else '?'
                stream_url = f"{stream_url}{separator}video_id={movie.imdb_id}"
                if season and episode:
                    stream_url += f"&s={season}&e={episode}"

            # SuperEmbed style
            elif 'superembed.stream' in stream_url.lower():
                separator = '&' if '?' in stream_url else '?'
                stream_url = f"{stream_url}{separator}video_id={movie.imdb_id}"
                if season and episode:
                    stream_url += f"&season={season}&episode={episode}"

            # vidsrc.me style: .../embed/tv?imdb={id}&s={s}&e={e}
            elif 'vidsrc.me' in stream_url.lower() and season and episode:
                if 's=' not in stream_url.lower():
                    separator = '&' if '?' in stream_url else '?'
                    stream_url = f"{stream_url}{separator}s={season}&e={episode}"
                else:
                    # Update existing s/e params
                    stream_url = re.sub(r'[?&]s=\d+', f'&s={season}', stream_url).replace('&&', '&').replace('?&', '?')
                    stream_url = re.sub(r'[?&]e=\d+', f'&e={episode}', stream_url).replace('&&', '&').replace('?&', '?')
        
        # Simple parameter append for start time if provided
        if start_time:
            try:
                start_seconds = int(float(start_time))
                if start_seconds > 0:
                    separator = '&' if '?' in stream_url else '?'
                    stream_url = f"{stream_url}{separator}start={start_seconds}"
            except:
                pass
        
        print(f"DEBUG: Internal Stream URL with surgical sync: {stream_url}")

        # Fetch the embed page content
        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Referer': stream_url,
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.5',
            }
            
            # Debug log
            print(f"DEBUG Proxy: Fetching {stream_url}")
            
            response = requests.get(stream_url, headers=headers, timeout=15)
            embed_html = response.text
            
            # CRITICAL FIX for relative paths: Inject <base> tag so scripts/styles load correctly
            if '<head>' in embed_html.lower():
                base_tag = f'<base href="{stream_url}">'
                embed_html = embed_html.replace('<head>', f'<head>\n    {base_tag}', 1)
            elif '<html>' in embed_html.lower():
                base_tag = f'<base href="{stream_url}">'
                embed_html = embed_html.replace('<html>', f'<html>\n<head>\n    {base_tag}\n</head>', 1)
            
            # Detect "Media Unavailable" from provider (e.g. VidSrc)
            # They might return 200 with an error msg, or 404/403
            unavailable_markers = [
                "media is unavailable",
                "this video is not available",
                "video not found",
                "no link found",
                "not released",
                "at the moment", # Adding the specific suffix from "This media is unavailable at the moment"
                "unavailable" # Broad match
            ]
            
            is_error_page = any(marker in embed_html.lower() for marker in unavailable_markers)
            is_http_error = response.status_code != 200
            
            if is_error_page or is_http_error:
                friendly_message = "opps!!! the movie likely not released or we don't have the link for this movie please visit later for this movie"
                
                # Check if it's an upcoming movie - if so, definitely show the friendly message
                if movie.status == 'Upcoming' or movie.year >= 2026:
                    reason_sub = "This upcoming title hasn't been released to streaming yet."
                else:
                    reason_sub = "We're working on finding a high-quality link for this title."

                return HttpResponse(f"""
                <!DOCTYPE html>
                <html><head><meta charset="UTF-8"><style>
                    body {{ 
                        background: #000; color: #fff; 
                        display: flex; align-items: center; justify-content: center; 
                        height: 100vh; margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
                        text-align: center;
                    }}
                    .container {{ max-width: 500px; padding: 40px; background: rgba(255,255,255,0.03); border-radius: 24px; border: 1px solid rgba(255,255,255,0.1); }}
                    h2 {{ color: #e50914; font-size: 32px; font-weight: 900; margin-bottom: 16px; margin-top: 0; }}
                    p {{ color: #999; line-height: 1.6; font-size: 18px; margin-bottom: 24px; }}
                    .sub {{ color: #666; font-size: 14px; font-weight: 500; font-style: italic; }}
                </style></head>
                <body><div class="container">
                    <h2>opps!!!</h2>
                    <p>{friendly_message}</p>
                    <div class="sub">{reason_sub}</div>
                </div></body></html>
                """, status=200)
            
            # Extract the base URL for relative paths
            from urllib.parse import urlparse
            parsed_url = urlparse(stream_url)
            base_url = f"{parsed_url.scheme}://{parsed_url.netloc}"
            
            # SELECTIVE SCRIPT REMOVAL - Remove ONLY obvious ad scripts
            import re
            
            cleaned_html = embed_html
            
            # Step 1: Remove ONLY external scripts from known aggressive ad domains
            ad_domains = [
                'doubleclick', 'googlesyndication', 'adservice', 'adsense',
                'topworkredbay', 'popads', 'popcash', 'adnxs', 'advertising',
                'propellerads', 'exoclick', 'onclickads', 'adsterra',
                'mobiads', 'adform', 'adbrighthub', 'adtrue', 'admaven',
                'a-ads', 'adiquity', 'adrecover', 'adskeeper', 'popunder'
            ]
            
            # Find all script tags with src
            external_scripts = re.findall(r'<script[^>]*src=["\'][^"\']*["\'][^>]*>.*?</script>', cleaned_html, re.IGNORECASE | re.DOTALL)
            for script in external_scripts:
                # Check if it's from an ad domain
                script_lower = script.lower()
                if any(ad_domain in script_lower for ad_domain in ad_domains):
                    cleaned_html = cleaned_html.replace(script, '')
                    
            # Step 2: Remove ONLY inline scripts that explicitly call window.open or do redirects
            # Be very specific to avoid breaking video player scripts
            inline_scripts = re.findall(r'<script(?![^>]*src)[^>]*>.*?</script>', cleaned_html, re.IGNORECASE | re.DOTALL)
            for script in inline_scripts:
                script_content = script.lower()
                # Only remove if it has BOTH popup/redirect AND is very short (likely just an ad trigger)
                has_popup = 'window.open(' in script_content or 'window.open (' in script_content
                has_redirect = 'location.href=' in script_content or 'location.replace(' in script_content
                is_short = len(script) < 500  # Short scripts are likely just ad triggers
                
                if (has_popup or has_redirect) and is_short:
                    cleaned_html = cleaned_html.replace(script, '')
            
            # Step 3: Remove ad iframes (but keep video iframes)
            cleaned_html = re.sub(
                r'<iframe[^>]*src=["\'][^"\']*(?:doubleclick|googlesyndication|adservice|popads)[^"\']*["\'][^>]*>.*?</iframe>',
                '',
                cleaned_html,
                flags=re.IGNORECASE | re.DOTALL
            )
            
            # Step 4: Remove meta refresh tags (used for redirects)
            cleaned_html = re.sub(r'<meta[^>]*http-equiv=["\']refresh["\'][^>]*>', '', cleaned_html, flags=re.IGNORECASE)
            
            # Inject our custom HTML wrapper with anti-detection code
            html = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <meta name="referrer" content="no-referrer">
    <title>{movie.title} - {link.server_name}</title>
    <base href="{base_url}/">
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        body, html {{
            width: 100%;
            height: 100vh;
            overflow: hidden;
            background: #000;
        }}
        /* AGGRESSIVE AD BLOCKING - Hide ads, popups, banners */
        .ad, .ads, [class*="ad-"], [id*="ad-"],
        [class*="popup"], [id*="popup"],
        [class*="banner"], [id*="banner"],
        [class*="sponsor"], [id*="sponsor"],
        [class*="advertisement"], [id*="advertisement"] {{
            display: none !important;
            visibility: hidden !important;
            opacity: 0 !important;
            pointer-events: none !important;
        }}
        
        /* Ensure the container of the original content fills space */
        #embed-container {{
            position: absolute;
            top: 0;
            left: 0;
            width: 100vw;
            height: 100vh;
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            background: #000;
            overflow: hidden;
        }}
        
        #embed-container iframe, 
        #embed-container video,
        #embed-container object,
        #embed-container embed,
        .video-js, .vjs-tech {{
            width: 100% !important;
            height: 100% !important;
            max-width: 100vw !important;
            max-height: 100vh !important;
            border: none !important;
            object-fit: contain !important;
            margin: auto !important;
            display: block !important;
            transform: scale(1) !important;
            transform-origin: center !important;
        }}

        /* HIDE SPECIFIC UI ELEMENTS (Top-left controls for VidSrc Me) */
        /* These selectors target the common control classes on these servers */
        .controls, .top_left, .top-left, .vidsrc-controls, 
        #menu_btn, #prev_btn, #next_btn, .p-controls,
        [class*="controls-top"], [id*="controls-top"],
        .top-icons, .top-bar-controls {{
            display: none !important;
            visibility: hidden !important;
            opacity: 0 !important;
            pointer-events: none !important;
        }}

        /* Prevent click-through overlays but allow interaction with video */
        div[style*="position: absolute"][style*="z-index"]:not(:has(video)):not(:has(iframe)) {{
            pointer-events: none !important;
            display: none !important;
        }}
        div[style*="position: absolute"][style*="z-index"] {{
            pointer-events: none !important;
        }}
        
        /* Allow clicks on video and its children */
        video, .video-player, [class*="player"] {{
            pointer-events: auto !important;
        }}
    </style>
    
    <script>
        // IMMEDIATE POPUP BLOCKING - Run FIRST before ANY other scripts
        (function() {{
            'use strict';
            
            // Block window.open IMMEDIATELY
            const noop = function() {{ 
                console.log('🚫 IMMEDIATE: Blocked window.open'); 
                return null; 
            }};
            
            window.open = noop;
            window.showModalDialog = noop;
            
            // Prevent window.open from being redefined
            Object.defineProperty(window, 'open', {{
                value: noop,
                writable: false,
                configurable: false
            }});
            
            // Block ALL event listeners that might open popups
            const originalAddEventListener = EventTarget.prototype.addEventListener;
            EventTarget.prototype.addEventListener = function(type, listener, options) {{
                // If it's a click/mousedown event, wrap it to block popups
                if (type === 'click' || type === 'mousedown' || type === 'mouseup' || type === 'touchstart') {{
                    const wrappedListener = function(event) {{
                        // Temporarily override window.open during this event
                        const tempOpen = window.open;
                        window.open = noop;
                        
                        try {{
                            return listener.apply(this, arguments);
                        }} finally {{
                            window.open = noop; // Keep it blocked
                        }}
                    }};
                    return originalAddEventListener.call(this, type, wrappedListener, options);
                }}
                return originalAddEventListener.call(this, type, listener, options);
            }};
            
            console.log('🛡️ IMMEDIATE popup blocking active');
        }})();
    </script>
    
    <script>
        // NUCLEAR AD BLOCKING - Execute BEFORE any other scripts
        (function() {{
            'use strict';
            
            console.log('🚀 Initializing nuclear ad-blocking...');
            
            
            // ============================================
            // PART 1: ULTRA-AGGRESSIVE CLICK BLOCKING
            // ============================================
            
            // Block ALL clicks by default, only allow specific video controls
            function blockAllClicksExceptVideo(e) {{
                const target = e.target;
                const tagName = target.tagName;
                
                // ONLY allow clicks on these specific elements
                const allowedElements = [
                    'VIDEO',           // The actual video element
                    'BUTTON',          // Player control buttons
                    'INPUT'            // Volume sliders, etc.
                ];
                
                // Check if it's an allowed element
                if (allowedElements.includes(tagName)) {{
                    console.log('✅ Allowed click on:', tagName);
                    return true;
                }}
                
                // Check if it's a video control by class
                const className = target.className || '';
                const id = target.id || '';
                
                const isVideoControl = 
                    className.includes('vjs-') ||      // Video.js controls
                    className.includes('jw-') ||       // JW Player controls
                    className.includes('plyr__') ||    // Plyr controls
                    className.includes('dplayer-') ||  // DPlayer controls
                    id.includes('control') ||
                    id.includes('play') ||
                    id.includes('pause') ||
                    id.includes('volume');
                
                if (isVideoControl) {{
                    console.log('✅ Allowed click on video control');
                    return true;
                }}
                
                // BLOCK EVERYTHING ELSE
                e.stopPropagation();
                e.stopImmediatePropagation();
                e.preventDefault();
                console.log('🚫 BLOCKED click on:', tagName, className.substring(0, 30));
                return false;
            }}
            
            // Capture ALL click/mouse events at document level (useCapture = true runs FIRST)
            document.addEventListener('click', blockAllClicksExceptVideo, true);
            document.addEventListener('mousedown', blockAllClicksExceptVideo, true);
            document.addEventListener('mouseup', blockAllClicksExceptVideo, true);
            document.addEventListener('touchstart', blockAllClicksExceptVideo, true);
            document.addEventListener('touchend', blockAllClicksExceptVideo, true);
            
            // Also block auxclick (middle/right click)
            document.addEventListener('auxclick', function(e) {{
                e.stopPropagation();
                e.stopImmediatePropagation();
                e.preventDefault();
                console.log('🚫 BLOCKED auxclick');
                return false;
            }}, true);
            
            // ============================================
            // PART 2: SMART NAVIGATION LOCKDOWN
            // ============================================
            
            // Override location methods without freezing (to avoid TypeError)
            const originalReplace = window.location.replace;
            const originalAssign = window.location.assign;
            const originalReload = window.location.reload;
            
            // Block location.replace (used for redirects)
            try {{
                window.location.replace = function(url) {{
                    // Allow same-origin navigation
                    if (url && url.includes(window.location.hostname)) {{
                        return originalReplace.call(window.location, url);
                    }}
                    console.log('🚫 Blocked location.replace to:', url);
                    return false;
                }};
            }} catch(e) {{}}
            
            // Block location.assign
            try {{
                window.location.assign = function(url) {{
                    if (url && url.includes(window.location.hostname)) {{
                        return originalAssign.call(window.location, url);
                    }}
                    console.log('🚫 Blocked location.assign to:', url);
                    return false;
                }};
            }} catch(e) {{}}
            
            // Monitor location.href changes
            let currentHref = window.location.href;
            setInterval(function() {{
                if (window.location.href !== currentHref) {{
                    console.log('🚫 Detected location.href change, reverting');
                    window.location.href = currentHref;
                }}
            }}, 100);
            
            // Block history API
            window.history.pushState = function() {{
                console.log('🚫 Blocked history.pushState');
                return false;
            }};
            window.history.replaceState = function() {{
                console.log('🚫 Blocked history.replaceState');
                return false;
            }};
            
            // ============================================
            // PART 3: POPUP BLOCKING
            // ============================================
            
            window.open = function() {{ 
                console.log('🚫 Blocked window.open popup'); 
                return null; 
            }};
            
            window.showModalDialog = function() {{
                console.log('🚫 Blocked showModalDialog');
                return null;
            }};
            
            // ============================================
            // PART 4: ANTI-DETECTION
            // ============================================
            
            // Override document.domain to prevent sandbox detection
            try {{
                Object.defineProperty(document, 'domain', {{
                    get: function() {{ return '{parsed_url.netloc}'; }},
                    set: function() {{ return true; }}
                }});
            }} catch(e) {{}}
            
            // Disable iframe detection
            window.self = window.top;
            window.parent = window.top;
            
            // Disable adblock detection
            Object.defineProperty(window, 'adblock', {{
                get: function() {{ return false; }},
                set: function() {{ return false; }}
            }});
            
            console.log('✅ Nuclear ad-blocking initialized');
        }})();
    </script>
</head>
<body>
    
    <!-- Injected embed content -->
    <div id="embed-container">
        {cleaned_html}
    </div>
    
    <script>
        // NUCLEAR RUNTIME PROTECTION - Continuous monitoring and removal
        (function() {{
            'use strict';
            
            console.log('🛡️ Starting runtime protection...');
            
            // ============================================
            // AGGRESSIVE IFRAME REMOVAL
            // ============================================
            
            // Remove ALL iframes except video players (check every 200ms)
            setInterval(function() {{
                const iframes = document.querySelectorAll('iframe');
                iframes.forEach(iframe => {{
                    const src = (iframe.src || '').toLowerCase();
                    const id = (iframe.id || '').toLowerCase();
                    const className = (iframe.className || '').toLowerCase();
                    
                    // Keep if it's clearly a video player
                    const isVideoPlayer = 
                        src.includes('player') ||
                        src.includes('embed') ||
                        src.includes('video') ||
                        src.includes('/e/') ||  // Common video embed path
                        src.includes('/v/') ||  // Common video embed path
                        id.includes('player') ||
                        id.includes('video') ||
                        className.includes('player') ||
                        className.includes('video');
                    
                    // Remove ONLY if it's clearly an ad
                    const isAd = 
                        src.includes('ad') || 
                        src.includes('popup') || 
                        src.includes('banner') ||
                        src.includes('doubleclick') ||
                        src.includes('googlesyndication') ||
                        src.includes('adservice') ||
                        src.includes('popads');
                    
                    if (isAd && !isVideoPlayer) {{
                        iframe.remove();
                        console.log('🗑️ Removed ad iframe:', src.substring(0, 50));
                    }}
                }});
            }}, 200); // Check every 200ms
            
            // ============================================
            // AGGRESSIVE LAYOUT ENFORCEMENT
            // ============================================
            setInterval(function() {{
                const container = document.getElementById('embed-container');
                if (!container) return;
                
                const elements = container.children;
                for (let i = 0; i < elements.length; i++) {{
                    const el = elements[i];
                    const isVideo = ['VIDEO', 'IFRAME', 'OBJECT', 'EMBED'].includes(el.tagName) || el.className.includes('video-js');
                    const hasVideo = el.querySelector('video, iframe, object, embed, .video-js');
                    
                    if (isVideo || hasVideo) {{
                        el.style.display = 'block';
                        el.style.setProperty('width', '100%', 'important');
                        el.style.setProperty('height', '100%', 'important');
                        el.style.setProperty('object-fit', 'contain', 'important');
                        el.style.setProperty('visibility', 'visible', 'important');
                        el.style.setProperty('opacity', '1', 'important');
                    }} else {{
                        el.style.display = 'none';
                        el.style.setProperty('width', '0', 'important');
                        el.style.setProperty('height', '0', 'important');
                    }}
                }}
            }}, 500);

            // ============================================
            // AGGRESSIVE AD ELEMENT REMOVAL
            // ============================================
            
            setInterval(function() {{
                // Remove ALL anchor tags (ads use <a> tags for clickable overlays)
                const links = document.querySelectorAll('a');
                links.forEach(link => {{
                    // Keep ONLY if it's clearly not an ad
                    const href = (link.href || '').toLowerCase();
                    const isInternal = href.includes(window.location.hostname) || href === '';
                    
                    // Remove ALL external links (they're all ads)
                    if (!isInternal) {{
                        link.remove();
                        console.log('🗑️ Removed ad link');
                    }}
                }});
                
                // Remove ad elements by class/id
                const ads = document.querySelectorAll(
                    '.ad, .ads, [class*="ad-"], [id*="ad-"], ' +
                    '[class*="popup"], [id*="popup"], ' +
                    '[class*="banner"], [id*="banner"], ' +
                    '[class*="overlay"], [id*="overlay"]'
                );
                ads.forEach(ad => {{
                    // Only remove if it's not the video player
                    if (!ad.querySelector('video') && !ad.closest('video')) {{
                        ad.remove();
                    }}
                }});
                
                // Remove ALL divs with position:absolute that cover the whole screen (ad overlays)
                const allDivs = document.querySelectorAll('div');
                allDivs.forEach(div => {{
                    const style = window.getComputedStyle(div);
                    const position = style.position;
                    const zIndex = parseInt(style.zIndex) || 0;
                    const width = parseInt(style.width) || 0;
                    const height = parseInt(style.height) || 0;
                    
                    // Remove if it's a full-screen overlay with high z-index (likely an ad)
                    if (position === 'absolute' && zIndex > 100 && width > 300 && height > 300) {{
                        // Don't remove if it contains video
                        if (!div.querySelector('video')) {{
                            div.remove();
                            console.log('🗑️ Removed overlay div');
                        }}
                    }}
                }});
            }}, 100); // Check every 100ms for aggressive removal
            
            // ============================================
            // MUTATION OBSERVER - Block injected scripts
            // ============================================
            
            const observer = new MutationObserver(function(mutations) {{
                mutations.forEach(function(mutation) {{
                    mutation.addedNodes.forEach(function(node) {{
                        // Block injected scripts
                        if (node.tagName === 'SCRIPT') {{
                            const src = (node.src || '').toLowerCase();
                            const content = (node.textContent || '').toLowerCase();
                            
                            // Block if it's an ad script
                            if (src.includes('ad') || src.includes('popup') || 
                                src.includes('topworkredbay') || src.includes('popads') ||
                                content.includes('window.open') || content.includes('popup') ||
                                content.includes('location.href') || content.includes('redirect')) {{
                                node.remove();
                                console.log('🚫 Blocked injected script');
                            }}
                        }}
                        
                        // Block injected iframes
                        if (node.tagName === 'IFRAME') {{
                            const src = (node.src || '').toLowerCase();
                            if (!src.includes('player') && !src.includes('video')) {{
                                node.remove();
                                console.log('🚫 Blocked injected iframe');
                            }}
                        }}
                    }});
                }});
            }});
            
            observer.observe(document.documentElement, {{
                childList: true,
                subtree: true
            }});
            
            // ============================================
            // RE-ENFORCE PROTECTIONS
            // ============================================
            
            // Re-block window.open every second (in case it's overridden)
            setInterval(function() {{
                window.open = function() {{ 
                    console.log('🚫 Blocked popup attempt'); 
                    return null; 
                }};
                
                // Re-enforce iframe/sandbox detection blocks
                window.self = window.top;
                window.parent = window.top;
            }}, 1500);
            
            console.log('✅ Runtime protection active');
        }})();
    </script>
</body>
</html>
            """
            
            # Create response with balanced security headers
            django_response = HttpResponse(html)
            
            # Balanced Content Security Policy - Allow video resources but block ads
            django_response['Content-Security-Policy'] = (
                "default-src 'self' https:; "  # Allow HTTPS by default
                "script-src 'self' 'unsafe-inline' 'unsafe-eval' https:; "  # Allow scripts for player
                "style-src 'self' 'unsafe-inline' https:; "  # Allow external stylesheets
                "img-src 'self' data: https: http: blob:; "  # Allow images
                "media-src 'self' https: http: blob: data:; "  # Allow video from any source
                "connect-src 'self' https: http:; "  # Allow connections
                "font-src 'self' https: data:; "  # Allow fonts
                "frame-src 'self' https: http:; "  # Allow iframes for video (our JS will filter ads)
                "object-src 'none'; "  # Block plugins
                "base-uri *; "  # Allow base tag (needed for relative URLs)
            )
            
            # CORS bypass headers
            django_response['Access-Control-Allow-Origin'] = '*'
            django_response['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS'
            django_response['Access-Control-Allow-Headers'] = '*'
            
            return django_response
            
        except requests.RequestException as e:
            # If fetching fails, return error page
            error_html = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>Error Loading Player</title>
    <style>
        body {{
            background: #121212;
            color: white;
            font-family: Arial, sans-serif;
            display: flex;
            align-items: center;
            justify-content: center;
            height: 100vh;
            margin: 0;
        }}
        .error-box {{
            background: #1e1e1e;
            padding: 40px;
            border-radius: 10px;
            text-align: center;
            max-width: 500px;
        }}
        .error-box h2 {{
            color: #e50914;
            margin-bottom: 20px;
        }}
        .error-box p {{
            color: #ccc;
            margin: 10px 0;
        }}
        .btn {{
            margin-top: 20px;
            padding: 12px 30px;
            background: #e50914;
            color: white;
            border: none;
            border-radius: 6px;
            cursor: pointer;
            font-size: 16px;
            text-decoration: none;
            display: inline-block;
        }}
        .btn:hover {{
            background: #f40612;
        }}
    </style>
</head>
<body>
    <div class="error-box">
        <h2>⚠️ Unable to Load Video</h2>
        <p>Server: {link.server_name}</p>
        <p>The video server is not responding.</p>
        <p style="font-size: 0.9em; color: #888;">Error: {str(e)[:100]}</p>
        <a href="javascript:location.reload()" class="btn">🔄 Retry</a>
        <a href="javascript:window.close()" class="btn" style="background: #666;">✖ Close</a>
    </div>
</body>
</html>
            """
            return HttpResponse(error_html, status=500)
        
    except Movie.DoesNotExist:
        return HttpResponse("Movie not found", status=404)
    except Exception as e:
        return HttpResponse(f"Error: {str(e)}", status=500)


@require_http_methods(["GET"])
def extract_video_url(request):
    """Extract actual video URL from embed services"""
    embed_url = request.GET.get('url')
    
    if not embed_url:
        return JsonResponse({'error': 'No URL provided'}, status=400)
    
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
            'Referer': 'https://sflix.ps/',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
        }
        
        response = requests.get(embed_url, headers=headers, timeout=10)
        html = response.text
        
        # Method 1: M3U8 URLs
        m3u8_pattern = r'(https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*)'
        m3u8_matches = re.findall(m3u8_pattern, html)
        
        if m3u8_matches:
            return JsonResponse({
                'success': True,
                'video_url': m3u8_matches[0],
                'type': 'm3u8',
                'message': 'Found HLS stream'
            })
        
        # Method 2: MP4 URLs
        mp4_pattern = r'(https?://[^\s"\'<>]+\.mp4[^\s"\'<>]*)'
        mp4_matches = re.findall(mp4_pattern, html)
        
        if mp4_matches:
            return JsonResponse({
                'success': True,
                'video_url': mp4_matches[0],
                'type': 'mp4',
                'message': 'Found MP4 stream'
            })
        
        # Method 3: Video player configs
        video_patterns = [
            r'"file"\s*:\s*"([^"]+)"',
            r'"src"\s*:\s*"([^"]+)"',
            r'"url"\s*:\s*"([^"]+)"',
            r'source\s*:\s*"([^"]+)"',
        ]
        
        for pattern in video_patterns:
            matches = re.findall(pattern, html)
            for match in matches:
                if match and ('m3u8' in match or 'mp4' in match):
                    return JsonResponse({
                        'success': True,
                        'video_url': match,
                        'type': 'extracted',
                        'message': 'Found video URL in player config'
                    })
        
        # Fallback
        return JsonResponse({
            'success': True,
            'video_url': embed_url,
            'type': 'embed',
            'message': 'Using embed URL (direct extraction failed)',
            'requires_proxy': True
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e),
            'video_url': embed_url,
            'type': 'fallback'
        }, status=500)


@require_http_methods(["GET"])
def proxy_video(request):
    """Proxy video streams to avoid CORS"""
    video_url = request.GET.get('url')
    
    if not video_url:
        return HttpResponse('No URL provided', status=400)
    
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Referer': 'https://sflix.ps/',
            'Origin': 'https://sflix.ps',
        }
        
        response = requests.get(video_url, headers=headers, stream=True, timeout=10)
        
        django_response = HttpResponse(
            response.iter_content(chunk_size=8192),
            content_type=response.headers.get('content-type', 'video/mp4')
        )
        
        for header in ['Content-Length', 'Accept-Ranges', 'Content-Range']:
            if header in response.headers:
                django_response[header] = response.headers[header]
        
        return django_response
        
    except Exception as e:
        return HttpResponse(f'Error proxying video: {str(e)}', status=500)