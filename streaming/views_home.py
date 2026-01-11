from rest_framework.decorators import api_view, permission_classes, authentication_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from django.core.cache import cache
from .models import Movie
from .serializers import MovieListSerializer
import random
from django.utils import timezone

from movie_scrape.authentication import SafeJWTAuthentication

@api_view(['GET', 'HEAD'])
@permission_classes([AllowAny])
@authentication_classes([SafeJWTAuthentication])
def home_data(request):
    """
    Combined endpoint for all home page data.
    Returns hero movies, new releases, popular series, and animation content.
    Cached for 5 minutes to improve performance.
    """
    # Try to get cached data
    cache_key = 'home_page_data'
    cached_data = cache.get(cache_key)
    
    if cached_data:
        return Response(cached_data)
    
    # Fetch all data in parallel using annotations for optimization
    try:
        from django.db.models import Count, Q
        
        # BASE QUERYSET: Prioritize items with active links and posters
        # Filter out future dates and missing posters
        current_year = timezone.now().year
        base_qs = Movie.objects.annotate(
            active_link_count=Count('links', filter=Q(links__is_active=True))
        ).filter(
            poster_url__isnull=False,
            year__lte=current_year + 1
        ).exclude(poster_url='')

        # Helper to get a prioritized list for a specific filter
        def get_prioritized_list(queryset, limit=20):
            # Prioritize: Active Links > Popularity > Year > ID (Stability)
            return queryset.order_by('-active_link_count', '-popularity', '-year', '-imdb_id')[:limit]

        # 1. Hero Movies - Popular recent movies
        hero_movies = get_prioritized_list(base_qs.filter(
            content_type='movie',
            year__gte=2020
        ), limit=20)
        
        hero_list = list(hero_movies)
        random.shuffle(hero_list)
        hero_data = MovieListSerializer(hero_list[:10], many=True).data
        
        # 2. New Releases - 2025/2024 Movies and TV Shows mixed
        new_movies_2025 = list(get_prioritized_list(base_qs.filter(content_type='movie', year=2025), limit=15))
        new_series_2025 = list(get_prioritized_list(base_qs.filter(content_type='series', year=2025), limit=15))
        
        # Fallback to 2024 if 2025 is thin in production
        if len(new_movies_2025) < 5:
            new_movies_2025 += list(get_prioritized_list(base_qs.filter(content_type='movie', year=2024), limit=10))
        if len(new_series_2025) < 5:
            new_series_2025 += list(get_prioritized_list(base_qs.filter(content_type='series', year=2024), limit=10))
            
        new_releases_list = new_movies_2025[:10] + new_series_2025[:10]
        random.shuffle(new_releases_list)
        new_releases_data = MovieListSerializer(new_releases_list[:15], many=True).data
        
        # 3. Popular TV Series
        popular_series = get_prioritized_list(base_qs.filter(content_type='series'), limit=20)
        popular_series_data = MovieListSerializer(popular_series, many=True).data
        
        # 4. Animation Content - Mix Movies & Series (broadens the pool significantly)
        animation_pool = get_prioritized_list(base_qs.filter(
            genre_list__icontains='Animation'
        ), limit=30)
        
        animation_list = list(animation_pool)
        random.shuffle(animation_list)
        animation_data = MovieListSerializer(animation_list[:15], many=True).data
        
        # 5. Trending Content - High-active-link items since 2020
        trending_pool = get_prioritized_list(base_qs.filter(
            year__gte=2020
        ), limit=40)
        
        trending_list = list(trending_pool)
        random.shuffle(trending_list)
        trending_data = MovieListSerializer(trending_list[:20], many=True).data
        
        # Combine all data
        response_data = {
            'hero': hero_data,
            'new_releases': new_releases_data,
            'popular_series': popular_series_data,
            'animation': animation_data,
            'trending': trending_data
        }
        
        # Cache for 2 minutes (120 seconds) - shorter cache for dynamic variety
        cache.set(cache_key, response_data, 120)
        
        return Response(response_data)
        
    except Exception as e:
        return Response({
            'error': str(e),
            'hero': [],
            'new_releases': [],
            'popular_series': [],
            'animation': [],
            'trending': []
        }, status=500)
