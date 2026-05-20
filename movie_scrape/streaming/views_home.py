from rest_framework.decorators import api_view, permission_classes, authentication_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from django.core.cache import cache
from .models import Movie
from .serializers import MovieListSerializer
import random
from django.utils import timezone

from movie_scrape.authentication import SafeJWTAuthentication

# Curated all-time TV pool (not ranked by IMDb). Rotated in 20-title windows every 12 hours.
ALL_TIME_ICONIC_TV_IMDB_IDS = (
    'tt0903747',  # Breaking Bad
    'tt0944947',  # Game of Thrones
    'tt5753856',  # Dark
    'tt0306414',  # The Wire
    'tt0141842',  # The Sopranos
    'tt3032476',  # Better Call Saul
    'tt7366338',  # Chernobyl
    'tt0185906',  # Band of Brothers
    'tt4574334',  # Stranger Things
    'tt7660850',  # Succession
    'tt2442560',  # Peaky Blinders
    'tt4786824',  # The Crown
    'tt2356777',  # True Detective
    'tt1475582',  # Sherlock
    'tt2802850',  # Fargo
    'tt0804503',  # Mad Men
    'tt0412142',  # House
    'tt0386676',  # The Office (US)
    'tt0108778',  # Friends
    'tt0098904',  # Seinfeld
    'tt4158110',  # Mr. Robot
    'tt2140479',  # The Americans
    'tt0407362',  # Battlestar Galactica (2004)
    'tt0773262',  # Dexter
    'tt2243973',  # Hannibal
    'tt2699128',  # The Leftovers
    'tt8111088',  # The Mandalorian
    'tt5180504',  # The Witcher
    'tt3581920',  # The Last of Us
    'tt10919420',  # Squid Game
    'tt6468322',  # Money Heist
    'tt1190634',  # The Boys
    'tt5071412',  # Ozark
    'tt2085059',  # Black Mirror
    'tt2861424',  # Rick and Morty
    'tt5491994',  # Planet Earth II
    'tt2306299',  # Vikings
    'tt2707408',  # Narcos
    'tt0475784',  # Westworld
    'tt0411008',  # Lost
    'tt0388629',  # One Piece
    'tt1839578',  # Person of Interest
    'tt1442437',  # Modern Family
    'tt0460641',  # How I Met Your Mother
    'tt1632701',  # Brooklyn Nine-Nine
    'tt2560140',  # Attack on Titan
    'tt6744772',  # The Haunting of Hill House
    'tt9288030',  # Reacher
    'tt8740790',  # The Bear
    'tt7203552',  # The Morning Show
    'tt9140554',  # Loki
    'tt9253284',  # Andor
    'tt1832668',  # Archer
    'tt3398228',  # BoJack Horseman
    'tt1355642',  # Twin Peaks (2017)
    'tt0098844',  # Twin Peaks (1990)
    'tt1520211',  # The Walking Dead
    'tt3749900',  # Gotham
    'tt4052886',  # Lucifer
    'tt2401256',  # The Night Of
    'tt4288182',  # Atlanta
    'tt4236770',  # Yellowstone
    'tt7205622',  # The Umbrella Academy
    'tt9286908',  # Wednesday
)

TV_BEST_ROTATION_SECONDS = 12 * 3600
TV_BEST_PER_WINDOW = 20


def _build_rotating_all_time_best_tv(base_qs, tv_rot_slot: int):
    """Pick the next window of iconic series from the curated pool (12h rotation)."""
    iconic_qs = base_qs.filter(
        content_type='series',
        imdb_id__in=ALL_TIME_ICONIC_TV_IMDB_IDS,
    )
    by_id = {m.imdb_id: m for m in iconic_qs}
    # Stable priority order, only titles available in DB
    pool = [by_id[i] for i in ALL_TIME_ICONIC_TV_IMDB_IDS if i in by_id]
    if not pool:
        return []

    n = len(pool)
    take = min(TV_BEST_PER_WINDOW, n)
    if n <= take:
        selected = pool
    else:
        # Advance window by 20 each 12h slot; wrap around the full iconic pool
        start = (tv_rot_slot * take) % n
        selected = [pool[(start + i) % n] for i in range(take)]

    return MovieListSerializer(selected, many=True).data


def _get_all_time_best_tv_cached(base_qs, tv_rot_slot: int):
    tv_cache_key = f'home_all_time_best_tv_v1_{tv_rot_slot}'
    cached_tv = cache.get(tv_cache_key)
    if cached_tv is not None:
        return cached_tv
    data = _build_rotating_all_time_best_tv(base_qs, tv_rot_slot)
    cache.set(tv_cache_key, data, TV_BEST_ROTATION_SECONDS)
    return data


@api_view(['GET', 'HEAD'])
@permission_classes([AllowAny])
@authentication_classes([SafeJWTAuthentication])
def home_data(request):
    """
    Combined endpoint for all home page data.
    Returns hero movies, new releases, popular series, animation, and carousels.
    Cached with a 112-hour rotation window so shuffled picks (hero, blockbusters, etc.)
    stay stable until the next window, then refresh together.
    """
    # Cache + shuffle rotation: one bucket every 112 hours (epoch-based)
    HOME_ROTATION_SECONDS = 112 * 3600
    rot_slot = int(timezone.now().timestamp() // HOME_ROTATION_SECONDS)
    cache_key = f'home_page_data_v9_{rot_slot}'
    
    tv_rot_slot = int(timezone.now().timestamp() // TV_BEST_ROTATION_SECONDS)

    cached_data = cache.get(cache_key)

    if cached_data:
        # TV carousel rotates every 12h even when the rest of home is still on the 112h cache
        base_qs_quick = Movie.objects.filter(
            poster_url__isnull=False,
            has_active_links=True,
            year__lte=timezone.now().year,
        ).exclude(poster_url='')
        cached_data = dict(cached_data)
        cached_data['all_time_best_tv'] = _get_all_time_best_tv_cached(base_qs_quick, tv_rot_slot)
        return Response(cached_data)
    
    # Fetch all data in parallel using optimized filters
    try:
        # Use current year dynamically
        current_year = timezone.now().year
        
        # BASE QUERYSET: Items with active links and posters, strictly capped at current year
        # PERFORMANCE: Use denormalized has_active_links to avoid expensive JOIN+DISTINCT
        base_qs = Movie.objects.filter(
            poster_url__isnull=False,
            has_active_links=True,
            year__lte=current_year
        ).exclude(poster_url='')
        
        # Set random seed based on cache key for consistent randomization per rotation window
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

        # 8. All Time Most Popular (movies) - Top rated blockbusters (revenue > $100M, randomized from top 100)
        all_time_popular_pool = list(base_qs.filter(content_type='movie', metadata__revenue__gt=100000000, imdb_rating__isnull=False).order_by('-imdb_rating')[:100])
        random.shuffle(all_time_popular_pool)
        all_time_popular_data = MovieListSerializer(all_time_popular_pool[:20], many=True).data

        # 9. All Time Best TV — curated pool, 20 titles per 12h window (separate cache)
        all_time_best_tv_data = _get_all_time_best_tv_cached(base_qs, tv_rot_slot)

        # Combine all data
        response_data = {
            'hero': hero_data,
            'new_releases': new_releases_data,
            'popular_series': popular_series_data,
            'animation': animation_data,
            'trending': trending_data,
            'hollywood': hollywood_data,
            'bollywood': bollywood_data,
            'all_time_popular': all_time_popular_data,
            'all_time_best_tv': all_time_best_tv_data,
        }

        # Align TTL with rotation window so entries expire with the slot
        cache.set(cache_key, response_data, HOME_ROTATION_SECONDS)
        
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
            'all_time_popular': [],
            'all_time_best_tv': [],
        }, status=500)
