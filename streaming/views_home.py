from rest_framework.decorators import api_view, permission_classes, authentication_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from django.core.cache import cache
from .models import Movie
from .serializers import MovieListSerializer
from django.utils import timezone

from movie_scrape.authentication import SafeJWTAuthentication

# Curated all-time TV pool (not ranked by IMDb). Rotated in 30-title windows every 24 hours.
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

# Home carousels each show a fixed window drawn from a deeper ranked pool. The window
# advances once per 24h, so the same section surfaces different titles day to day, while the
# pool itself is rebuilt often enough that freshly scraped titles join within minutes.
ROTATION_SECONDS = 24 * 3600
POOL_REFRESH_SECONDS = 15 * 60
CARDS_PER_SECTION = 60
POOL_DEPTH = 240
TV_BEST_CARDS = 30


def _rotation_slot():
    return int(timezone.now().timestamp() // ROTATION_SECONDS)


def _rotating_window(pool, slot, size):
    pool = list(pool)
    n = len(pool)
    if n <= size:
        return pool
    start = (slot * size) % n
    end = start + size
    if end <= n:
        return pool[start:end]
    return pool[start:] + pool[:end - n]


def _get_all_time_best_tv_cached(base_qs, rot_slot: int):
    tv_cache_key = f'home_all_time_best_tv_v3_{rot_slot}'
    cached_tv = cache.get(tv_cache_key)
    if cached_tv is not None:
        return cached_tv
    iconic_qs = base_qs.filter(
        content_type='series',
        imdb_id__in=ALL_TIME_ICONIC_TV_IMDB_IDS,
    )
    by_id = {m.imdb_id: m for m in iconic_qs}
    # Curated priority order, only titles available in DB
    pool = [by_id[i] for i in ALL_TIME_ICONIC_TV_IMDB_IDS if i in by_id]
    data = MovieListSerializer(_rotating_window(pool, rot_slot, TV_BEST_CARDS), many=True).data
    cache.set(tv_cache_key, data, POOL_REFRESH_SECONDS)
    return data


@api_view(['GET', 'HEAD'])
@permission_classes([AllowAny])
@authentication_classes([SafeJWTAuthentication])
def home_data(request):
    """
    Combined endpoint for all home page data.
    Returns hero movies, new releases, popular series, animation, and carousels.
    Each carousel is a 24h window over a deeper ranked pool, so the sections advance to
    different titles daily while staying stable within the day.
    """
    rot_slot = _rotation_slot()
    cache_key = f'home_page_data_v13_{rot_slot}'

    cached_data = cache.get(cache_key)
    if cached_data:
        return Response(cached_data)

    try:
        current_year = timezone.now().year

        # BASE QUERYSET: Items with active links and posters, strictly capped at current year
        # PERFORMANCE: Use denormalized has_active_links to avoid expensive JOIN+DISTINCT
        base_qs = Movie.objects.filter(
            poster_url__isnull=False,
            has_active_links=True,
            year__lte=current_year
        ).exclude(poster_url='')

        RANK_POPULAR = ('-popularity', '-imdb_rating', '-cached_likes_count', '-imdb_id')
        RANK_QUALITY = ('-imdb_rating', '-popularity', '-imdb_id')
        # Pool rows only need what MovieListSerializer reads; skipping synopsis/metadata JSON
        # keeps a 400-row pool fetch cheap.
        LIST_FIELDS = (
            'imdb_id', 'title', 'year', 'poster_url', 'content_type', 'genre_list',
            'popularity', 'imdb_rating', 'cached_likes_count', 'cached_dislikes_count',
            'cached_average_rating',
        )

        def rotating(queryset, size=CARDS_PER_SECTION, depth=POOL_DEPTH):
            pool = list(queryset.only(*LIST_FIELDS)[:depth])
            return MovieListSerializer(_rotating_window(pool, rot_slot, size), many=True).data

        # 1. Hero Movies - Best Movies (top by IMDb; keep hero slider smaller)
        hero_pool = list(base_qs.filter(content_type='movie', metadata__revenue__gt=100000000, imdb_rating__isnull=False).order_by(*RANK_QUALITY)[:100])

        hero_data = []
        for m in hero_pool[:20]:
            m_data = MovieListSerializer(m).data
            m_data['synopsis'] = m.synopsis
            m_data['poster_url'] = m.poster_url  # Add back full poster url for Hero
            hero_data.append(m_data)

        # 2. New Releases - Hollywood movies released this year only.
        # Freshly scraped titles carry popularity 0, so the IMDb rating is what separates real
        # releases from unrated noise; Postgres would otherwise sort the NULLs to the top.
        new_releases_data = rotating(base_qs.filter(
            content_type='movie',
            year=current_year,
            metadata__original_language='en',
            imdb_rating__isnull=False,
        ).order_by(*RANK_POPULAR))

        # 3. Popular TV Series — popularity / IMDb only (any year)
        popular_series_data = rotating(base_qs.filter(content_type='series').order_by(*RANK_POPULAR))

        # 4. Animation Content - popularity + IMDb first
        animation_data = rotating(base_qs.filter(genre_list__icontains='Animation').order_by(*RANK_POPULAR))

        # 5. Trending Content - likes, then popularity / IMDb
        trending_data = rotating(base_qs.order_by('-cached_likes_count', '-popularity', '-imdb_rating', '-imdb_id'))

        # 6. Hollywood Hits - all time best English movies
        hollywood_data = rotating(base_qs.filter(
            content_type='movie',
            metadata__original_language='en',
            metadata__revenue__gt=50000000,
            imdb_rating__isnull=False,
        ).order_by(*RANK_QUALITY))

        # 7. Bollywood Movies - Hindi movies
        bollywood_data = rotating(base_qs.filter(
            content_type='movie',
            metadata__original_language='hi',
            imdb_rating__gte=6.0,
            imdb_rating__lte=9.0,
        ).order_by(*RANK_QUALITY))

        # 8. All Time Best Movies - Top rated blockbusters
        all_time_popular_data = rotating(base_qs.filter(
            content_type='movie',
            metadata__revenue__gt=100000000,
            imdb_rating__isnull=False,
        ).order_by(*RANK_QUALITY))

        # 9. Popular Picks - all-time popular movies across every industry
        popular_picks_data = rotating(base_qs.filter(content_type='movie').order_by(*RANK_POPULAR))

        # 10. All Time Best TV — curated pool (30 per window)
        all_time_best_tv_data = _get_all_time_best_tv_cached(base_qs, rot_slot)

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
            'popular_picks': popular_picks_data,
            'all_time_best_tv': all_time_best_tv_data,
        }

        # Short TTL: the day slot drives which window is shown, the TTL drives how soon a
        # newly scraped title can enter that window.
        cache.set(cache_key, response_data, POOL_REFRESH_SECONDS)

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
            'popular_picks': [],
            'all_time_best_tv': [],
        }, status=500)
