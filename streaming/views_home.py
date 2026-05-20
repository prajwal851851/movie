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
    # Time-based cache key - changes every 12 hours to rotate content
    from datetime import datetime
    time_slot = datetime.now().hour // 12  # 0 for AM, 1 for PM
    date_str = datetime.now().strftime('%Y-%m-%d')
    cache_key = f'home_page_data_v6_{date_str}_{time_slot}'
    
    cached_data = cache.get(cache_key)
    
    if cached_data:
        return Response(cached_data)
    
    # Fetch all data in parallel using optimized filters
    try:
        from django.db.models import Q
        # Use current year dynamically
        current_year = timezone.now().year
        
        # BASE QUERYSET: Items with active links and posters, strictly capped at current year
        # PERFORMANCE: Use denormalized has_active_links to avoid expensive JOIN+DISTINCT
        base_qs = Movie.objects.filter(
            poster_url__isnull=False,
            has_active_links=True,
            year__lte=current_year
        ).exclude(poster_url='')
        
        # Set random seed based on cache key for consistent randomization per 12-hour period
        random.seed(cache_key)

        # Helper to get a stable sorted list
        def get_sorted_list(queryset, limit=20, min_year=None):
            if min_year:
                queryset = queryset.filter(year__gte=min_year)
            return queryset.order_by('-popularity', '-year', '-imdb_id')[:limit]

        # Helper to get a mixed pool of years
        def get_mixed_year_pool(queryset, limit=20, years=None):
            if years is None:
                years = [current_year, current_year-1, current_year-2, current_year-3]
            mix = []
            per_year_limit = max(1, (limit // len(years)) + 1)
            for y in years:
                year_items = list(get_sorted_list(queryset.filter(year=y), limit=per_year_limit))
                mix.extend(year_items)
            
            # If still short, pull from any modern year (up to 2025)
            if len(mix) < limit:
                needed = limit - len(mix)
                exclude_ids = [m.imdb_id for m in mix]
                mix.extend(list(get_sorted_list(queryset.exclude(imdb_id__in=exclude_ids), limit=needed, min_year=2015)))
                
            random.shuffle(mix)
            return mix[:limit]

        # 1. Hero Movies - Best Movies (randomized from top 50 blockbusters)
        hero_pool = list(base_qs.filter(content_type='movie', metadata__revenue__gt=100000000, imdb_rating__isnull=False).order_by('-imdb_rating')[:50])
        random.shuffle(hero_pool)
        
        hero_data = []
        for m in hero_pool[:10]:
            m_data = MovieListSerializer(m).data
            m_data['synopsis'] = m.synopsis
            m_data['poster_url'] = m.poster_url  # Add back full poster url for Hero
            hero_data.append(m_data)
        
        # 2. New Releases - STRICTLY 2026 with randomization
        # Fetch more than needed, shuffle, then take 18
        new_releases_pool = list(base_qs.filter(year=current_year).order_by('-popularity', '-imdb_id')[:50])
        random.shuffle(new_releases_pool)
        new_releases_data = MovieListSerializer(new_releases_pool[:18], many=True).data
        
        # 3. Popular TV Series - Mixed modern series
        series_pool = get_mixed_year_pool(base_qs.filter(content_type='series'), limit=20)
        popular_series_data = MovieListSerializer(series_pool, many=True).data
        
        # 4. Animation Content - Mixed modern animation with larger pool
        animation_years = [current_year, current_year-1, current_year-2, current_year-3]
        # Fetch more items per year to ensure variety
        animation_base = base_qs.filter(genre_list__icontains='Animation')
        animation_pool_large = list(animation_base.order_by('-popularity')[:80])
        random.shuffle(animation_pool_large)
        animation_data = MovieListSerializer(animation_pool_large[:20], many=True).data
        
        # 5. Trending Content - Use local popularity metrics with randomization
        # Fetch more than needed, shuffle, then take 25
        trending_pool = list(base_qs.order_by('-cached_likes_count', '-popularity', '-imdb_id')[:80])
        random.shuffle(trending_pool)
        trending_data = MovieListSerializer(trending_pool[:25], many=True).data

        # 6. Hollywood Movies - English blockbusters (randomized from top 100)
        hollywood_pool = list(base_qs.filter(content_type='movie', metadata__original_language='en', metadata__revenue__gt=50000000, imdb_rating__isnull=False).order_by('-imdb_rating')[:100])
        random.shuffle(hollywood_pool)
        hollywood_data = MovieListSerializer(hollywood_pool[:20], many=True).data

        # 7. Bollywood Movies - Hindi movies (randomized from top 100)
        bollywood_pool = list(base_qs.filter(content_type='movie', metadata__original_language='hi', imdb_rating__gte=6.0, imdb_rating__lte=9.0).order_by('-imdb_rating')[:100])
        random.shuffle(bollywood_pool)
        bollywood_data = MovieListSerializer(bollywood_pool[:20], many=True).data

        # 8. All Time Most Popular - Top rated blockbusters (revenue > $100M, randomized from top 100)
        all_time_popular_pool = list(base_qs.filter(content_type='movie', metadata__revenue__gt=100000000, imdb_rating__isnull=False).order_by('-imdb_rating')[:100])
        random.shuffle(all_time_popular_pool)
        all_time_popular_data = MovieListSerializer(all_time_popular_pool[:20], many=True).data

        # Combine all data
        response_data = {
            'hero': hero_data,
            'new_releases': new_releases_data,
            'popular_series': popular_series_data,
            'animation': animation_data,
            'trending': trending_data,
            'hollywood': hollywood_data,
            'bollywood': bollywood_data,
            'all_time_popular': all_time_popular_data
        }
        
        # Cache for 12 hours (43200 seconds)
        cache.set(cache_key, response_data, 43200)
        
        return Response(response_data)
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return Response({
            'error': str(e),
            'hero': [],
            'new_releases': [],
            'popular_series': [],
            'animation': [],
            'trending': [],
            'hollywood': [],
            'bollywood': [],
            'all_time_popular': []
        }, status=500)
