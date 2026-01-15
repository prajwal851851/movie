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

        # 1. Hero Movies - Mixed recent hits (2025-2026)
        hero_pool = get_mixed_year_pool(base_qs.filter(content_type='movie'), limit=10, years=[current_year, current_year-1])
        hero_data = MovieListSerializer(hero_pool, many=True).data
        
        # 2. New Releases - STRICTLY 2026
        # The user requested only 2026 movies/shows for this section
        new_releases_qs = base_qs.filter(year=current_year).order_by('-popularity', '-imdb_id')[:18]
        new_releases_data = MovieListSerializer(new_releases_qs, many=True).data
        
        # 3. Popular TV Series - Mixed modern series
        series_pool = get_mixed_year_pool(base_qs.filter(content_type='series'), limit=20)
        popular_series_data = MovieListSerializer(series_pool, many=True).data
        
        # 4. Animation Content - Mixed modern animation
        animation_years = [current_year, current_year-1, current_year-2, current_year-3]
        animation_pool = get_mixed_year_pool(base_qs.filter(genre_list__icontains='Animation'), limit=20, years=animation_years)
        animation_data = MovieListSerializer(animation_pool, many=True).data
        
    # 5. Trending Content - Fetch from TMDB (Global Trends)
        # Fetch real trending movies AND shows from TMDB
        trending_data = []
        try:
            tmdb_api_key = os.getenv('TMDB_API_KEY', '9c179ef2342597bccad54c238061343e')
            tmdb_url = "https://api.themoviedb.org/3/trending/all/week"
            
            trending_res = requests.get(tmdb_url, params={'api_key': tmdb_api_key}, timeout=2)
            
            if trending_res.status_code == 200:
                trending_results = trending_res.json().get('results', [])
                
                # Collect titles/names to match against our DB
                trending_titles = []
                for item in trending_results:
                    # TMDB returns 'title' for movies, 'name' for TV
                    title = item.get('title') or item.get('name')
                    if title:
                        trending_titles.append(title)
                
                if trending_titles:
                    # Find these items in our DB
                    # We match by title. Since we want both movies and shows, this works well.
                    # We preserve the TMDB order by manually sorting or just taking the hits.
                    matched_items = list(base_qs.filter(
                        title__in=trending_titles
                    )[:25])
                    
                    if matched_items:
                        # Sort matched items to match the order of trending_titles (popularity)
                        # Create a map for O(1) lookup
                        title_order = {t.lower(): i for i, t in enumerate(trending_titles)}
                        matched_items.sort(key=lambda x: title_order.get(x.title.lower(), 999))
                        
                        trending_data = MovieListSerializer(matched_items, many=True).data

        except Exception as e:
            print(f"TMDB Trending fetch failed: {e}")
            # Fallback to local logic below

        # Fallback if TMDB failed or returned no matches
        if not trending_data:
            # Fallback to general popularity (mixed years)
            trending_qs = base_qs.order_by('-popularity', '-imdb_id')[:25]
            trending_data = MovieListSerializer(trending_qs, many=True).data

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
        import traceback
        traceback.print_exc()
        return Response({
            'error': str(e),
            'hero': [],
            'new_releases': [],
            'popular_series': [],
            'animation': [],
            'trending': []
        }, status=500)
