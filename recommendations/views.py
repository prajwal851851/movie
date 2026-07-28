from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from django.core.cache import cache
from streaming.models import Movie, WatchHistory, UserFavorite, UserWatchlist
from streaming.serializers import MovieSerializer, MovieListSerializer
from .utils import get_tmdb_recommendations, get_tmdb_similar, get_tmdb_movie_genres, get_tmdb_keywords, get_tastedive_recommendations, get_imdb_id_for_tmdb
from django.db.models import Q
import random
import concurrent.futures
from django.utils import timezone

GENRE_MAP = {
    "Action": "28",
    "Adventure": "12",
    "Animation": "16",
    "Comedy": "35",
    "Crime": "80",
    "Documentary": "99",
    "Drama": "18",
    "Family": "10751",
    "Fantasy": "14",
    "History": "36",
    "Horror": "27",
    "Music": "10402",
    "Mystery": "9648",
    "Romance": "10749",
    "Science Fiction": "878",
    "TV Movie": "10770",
    "Thriller": "53",
    "War": "10752",
    "Western": "37",
    "Action & Adventure": "10759",
    "Kids": "10762",
    "Sci-Fi & Fantasy": "10765",
    "Soap": "10766",
    "Talk": "10767",
    "War & Politics": "10768"
}

# LIGHTWEIGHT FIELD LIST FOR LIST VIEWS (Home, Discover, Similar)
# Fetching only these 11 fields instead of all 45+ reduces Supabase egress by ~90%
MOVIE_LIST_FIELDS = [
    'imdb_id', 'title', 'year', 'poster_url', 'content_type', 
    'genre_list', 'cached_likes_count', 'cached_dislikes_count', 
    'cached_average_rating', 'imdb_rating', 'popularity'
]

def get_random_movies(limit=15, content_type=None, is_kids=False, genre_name=None, year=None, exclude_ids=None, min_year=2015):
    # Efficiently get random movies with active links, prioritizing MODERN content.
    # Use current year dynamically
    current_year = timezone.now().year
    
    # BASE QUERY: Active Links + Valid Posters + Modern/Capped Years
    # PERFORMANCE: Use denormalized has_active_links
    query = Q(has_active_links=True, poster_url__isnull=False)
    query &= ~Q(poster_url='')
    
    # Apply Year Caps
    if year:
        query &= Q(year=year)
    else:
        # Strictly block future dates and prioritize items since min_year
        query &= Q(year__lte=current_year, year__gte=min_year)
    
    if content_type:
        query &= Q(content_type=content_type)
    if is_kids:
        query &= Q(genre_list__icontains='Animation')
    if genre_name:
        query &= Q(genre_list__icontains=genre_name)
    if exclude_ids:
        query &= ~Q(imdb_id__in=exclude_ids)
        
    # Get a pool of IDs
    id_pool = list(Movie.objects.filter(query).values_list('imdb_id', flat=True).distinct()[:500])
    
    # Sample from pool
    count = min(len(id_pool), limit)
    selected_ids = random.sample(id_pool, count) if id_pool else []
    results = list(Movie.objects.filter(imdb_id__in=selected_ids).only(*MOVIE_LIST_FIELDS))
    
    # If we need more, fall back sequentially
    if len(results) < limit:
        needed = limit - len(results)
        new_exclude = (exclude_ids or []) + [m.imdb_id for m in results]
        
        # Stage 1: Try without year restriction (but still capped at current)
        if year:
            results += get_random_movies(needed, content_type, is_kids, genre_name, exclude_ids=new_exclude, min_year=min_year)
        
        # Stage 2: Lower min_year if still needed
        if len(results) < limit and min_year > 2000:
            results += get_random_movies(needed, content_type, is_kids, exclude_ids=new_exclude, min_year=2000)
            
        # Stage 3: BROAD FALLBACK - Any modern item with a poster and a link
        if len(results) < limit:
            remaining = limit - len(results)
            new_exclude = (exclude_ids or []) + [m.imdb_id for m in results]
            fallback_qs = Movie.objects.filter(
                has_active_links=True, 
                poster_url__isnull=False, 
                year__lte=current_year,
                year__gte=2010
            ).exclude(imdb_id__in=new_exclude).exclude(poster_url='').only(*MOVIE_LIST_FIELDS)
            results += list(fallback_qs[:remaining])
        
    return results[:limit]

from movie_scrape.authentication import SafeJWTAuthentication

class RecommendationViewSet(viewsets.ViewSet):
    permission_classes = [AllowAny]
    authentication_classes = [SafeJWTAuthentication]

    @action(detail=False, methods=['get'])
    def suggested(self, request):
        user = request.user
        content_type = request.query_params.get('content_type') # 'movie' or 'series'
        is_kids = request.query_params.get('is_kids', 'false').lower() == 'true'
        movie_id = request.query_params.get('movie_id') # Contextual recommendation target
        
        # Cache Key logic
        cache_key = f"recs_v4_{user.id if user.is_authenticated else 'guest'}_{content_type}_{is_kids}_{movie_id}"
        cached_res = cache.get(cache_key)
        if cached_res:
            return Response(cached_res)

        # 0. Handle Contextual Case (Watch Page)
        if movie_id:
            try:
                # 1. Fetch TMDB Recommendations
                tmdb_recs = get_tmdb_recommendations(movie_id)
                if tmdb_recs:
                    # 2. Match against local DB using parallel fetching for speed
                    imdb_ids = []
                    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
                        future_to_tmdb = {
                            executor.submit(get_imdb_id_for_tmdb, rec['tmdb_id'], rec['media_type']): rec 
                            for rec in tmdb_recs[:20]
                        }
                        for future in concurrent.futures.as_completed(future_to_tmdb):
                            try:
                                resolved_id = future.result()
                                if resolved_id:
                                    imdb_ids.append(resolved_id)
                            except Exception:
                                pass
                    
                    current_year = timezone.now().year
                    local_matches = Movie.objects.filter(
                        imdb_id__in=imdb_ids,
                        has_active_links=True,
                        poster_url__isnull=False,
                        year__lte=current_year,
                        year__gte=2015
                    ).exclude(poster_url='').distinct()[:20]
                    
                    if local_matches.exists():
                        data = MovieListSerializer(local_matches, many=True).data
                        cache.set(cache_key, data, 3600) # Cache for 1 hour
                        return Response(data)
            except Exception as e:
                print(f"Error in contextual recommendations: {e}")

        # 1. Handle Guest / No History - "Similar to Trending"
        # Instead of mirroring trending, we show content similar to what's trending
        if not user.is_authenticated or not WatchHistory.objects.filter(user=user).exists():
            try:
                # Cache lookup first (already handled above, but for clarity)
                current_year = timezone.now().year
                
                # A. Get top trending seeds (3 movies, 3 series)
                movie_seeds = Movie.objects.filter(
                    content_type='movie', has_active_links=True, poster_url__isnull=False
                ).order_by('-popularity')[:3]
                
                series_seeds = Movie.objects.filter(
                    content_type='series', has_active_links=True, poster_url__isnull=False
                ).order_by('-popularity')[:3]
                
                seeds = list(movie_seeds) + list(series_seeds)
                
                # B. Fetch recommendations for these seeds in parallel
                all_recs_imdb_ids = []
                all_seed_recs = []
                for seed in seeds:
                    all_seed_recs.extend(get_tmdb_recommendations(seed.imdb_id)[:5])
                
                with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
                    future_to_rec = {
                        executor.submit(get_imdb_id_for_tmdb, rec['tmdb_id'], rec['media_type']): rec 
                        for rec in all_seed_recs[:30]
                    }
                    for future in concurrent.futures.as_completed(future_to_rec):
                        try:
                            resolved_id = future.result()
                            if resolved_id:
                                all_recs_imdb_ids.append(resolved_id)
                        except Exception:
                            pass
                
                # C. Fetch those similar items from our DB
                similar_qs = Movie.objects.filter(
                    imdb_id__in=all_recs_imdb_ids,
                    has_active_links=True,
                    poster_url__isnull=False,
                    year__lte=current_year,
                    year__gte=2015
                ).exclude(imdb_id__in=[s.imdb_id for s in seeds]).distinct()[:20]
                
                # D. Fallback if not enough similar items (legacy popular picks mix)
                results = list(similar_qs)
                if len(results) < 10:
                    trending_fallback = Movie.objects.filter(
                        has_active_links=True, poster_url__isnull=False, year__gte=current_year-2
                    ).order_by('-popularity')[:20]
                    for m in trending_fallback:
                        if m not in results:
                            results.append(m)
                
                random.shuffle(results)
                data = MovieListSerializer(results[:20], many=True).data
                cache.set(cache_key, data, 3600)
                return Response(data)
            except Exception as e:
                print(f"Error in 'Similar to Trending' guest recommendations: {e}")
                return Response([])
        
        # 2. Personalized Logic (Authenticated with History)
        # Fetching existing recent interests logic
        recent_watches = WatchHistory.objects.filter(user=user).order_by('-last_watched')[:3]
        favorites = UserFavorite.objects.filter(user=user).order_by('-added_at')[:2]
        
        base_movies = [wh.movie for wh in recent_watches]
        for fav in favorites:
            if fav.movie not in base_movies:
                base_movies.append(fav.movie)
        
        # Sample base movies to avoid too many TMDB calls
        sampled_base = random.sample(base_movies, min(len(base_movies), 2))
        
        # Parallel ID resolution for personalized recs
        all_recs_imdb_ids = []
        all_tmdb_recs = []
        for movie in sampled_base:
            all_tmdb_recs.extend(get_tmdb_recommendations(movie.imdb_id)[:10])
            
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
            future_to_rec = {
                executor.submit(get_imdb_id_for_tmdb, rec['tmdb_id'], rec['media_type']): rec 
                for rec in all_tmdb_recs[:20]
            }
            for future in concurrent.futures.as_completed(future_to_rec):
                try:
                    resolved_id = future.result()
                    if resolved_id:
                        all_recs_imdb_ids.append(resolved_id)
                except Exception:
                    pass

        # Match localized results
        current_year = timezone.now().year
        q_filter = Q(imdb_id__in=all_recs_imdb_ids) & Q(has_active_links=True, poster_url__isnull=False)
        q_filter &= Q(year__lte=current_year, year__gte=2015)
        
        if content_type:
            q_filter &= Q(content_type=content_type)
        if is_kids:
            q_filter &= Q(genre_list__icontains='Animation')
            
        local_matches = Movie.objects.filter(q_filter).distinct()[:20]
        
        # Fallback to trending if no specific matches
        if not local_matches.exists():
            local_matches = Movie.objects.filter(
                has_active_links=True, 
                poster_url__isnull=False,
                year__gte=2018
            ).order_by('-popularity')[:20]
        
        data = MovieListSerializer(local_matches, many=True).data
        cache.set(cache_key, data, 3600)
        return Response(data)

    @action(detail=False, methods=['get'])
    def similar_to(self, request):
        """
        Get movies/series similar to a search query.
        Example: /api/recs/similar_to/?query=avengers
        Returns the source movie and 20+ similar movies/series.
        """
        query = request.query_params.get('query', '').strip()
        if not query:
            return Response({'error': 'Query parameter is required'}, status=status.HTTP_400_BAD_REQUEST)
        
        # Cache key based on query
        cache_key = f"similar_to_v1_{query.lower().replace(' ', '_')}"
        cached_res = cache.get(cache_key)
        if cached_res:
            return Response(cached_res)
        
        # 1. Fetch Source Movie Details (Use only() to save egress)
        # We need it for title, type, and serialization
        source_movie = Movie.objects.filter(
            Q(imdb_id=query) | Q(title__iexact=query),
            has_active_links=True
        ).only(*MOVIE_LIST_FIELDS).first()

        if not source_movie:
            # Fallback to icontains if no exact match, but sort by title length to pick the most relevant one
            source_movie = Movie.objects.filter(
                title__icontains=query,
                has_active_links=True
            ).only(*MOVIE_LIST_FIELDS).extra(select={'length': 'Length(title)'}).order_by('length', '-popularity').first()
        
        if not source_movie:
            return Response({
                'error': 'No matching movie found in our library to base recommendations on',
                'query': query
            }, status=status.HTTP_404_NOT_FOUND)
        
        # 2. Multi-Pass Recommendation Sourcing (Chain calls for more depth)
        # Pass 1: Primary Source
        batch1 = get_tastedive_recommendations(source_movie.title, source_movie.content_type)
        
        # Passes 2 & 3: Use top suggestions as additional seeds to hit 40+ matches
        # We merge up to 60 total suggestions to ensure we find enough local matches
        all_td_recs = batch1[:]
        seeds_to_try = [r['title'] for r in batch1[:2]]
        
        for seed in seeds_to_try:
            print(f"DEBUG: Chaining search to additional seed: {seed}")
            batch_n = get_tastedive_recommendations(seed, source_movie.content_type)
            all_td_recs.extend(batch_n)
            
        # Deduplicate titles while maintaining order
        seen_titles = set()
        unique_td_titles = []
        for r in all_td_recs:
            t = r['title']
            if t.lower() not in seen_titles:
                seen_titles.add(t.lower())
                unique_td_titles.append(t)
        
        # Limit the lookup to avoid excessive queries (though 60 is fine)
        unique_td_titles = unique_td_titles[:80] # Safety cap
        
        # 3. Match against Local Database (Deduplicated and Typed)
        all_candidates = Movie.objects.filter(
            title__in=unique_td_titles,
            has_active_links=True,
            poster_url__isnull=False
        ).only(*MOVIE_LIST_FIELDS).exclude(imdb_id=source_movie.imdb_id)

        # 4. Resolve Best Match Per Suggested Title
        td_map = {t.lower(): t for t in unique_td_titles}
        matches_by_suggested_title = {}
        
        for movie in all_candidates:
            movie_title_lower = movie.title.lower()
            suggested_title = td_map.get(movie_title_lower)
            if not suggested_title: continue
                
            if suggested_title not in matches_by_suggested_title:
                matches_by_suggested_title[suggested_title] = movie
            else:
                existing = matches_by_suggested_title[suggested_title]
                if movie.content_type == source_movie.content_type and existing.content_type != source_movie.content_type:
                    matches_by_suggested_title[suggested_title] = movie
                elif movie.content_type == existing.content_type:
                    if (movie.popularity or 0) > (existing.popularity or 0):
                        matches_by_suggested_title[suggested_title] = movie

        # Reconstruct the list in priority order (Batch 1 then Batch 2)
        final_recs = []
        for title in unique_td_titles:
            if title in matches_by_suggested_title:
                final_recs.append(matches_by_suggested_title[title])
            
            if len(final_recs) >= 42:
                break
        
        data = {
            'source_movie': MovieListSerializer(source_movie).data,
            'similar': MovieListSerializer(final_recs, many=True).data,
            'count': len(final_recs)
        }
        cache.set(cache_key, data, 3600)
        return Response(data)

    @action(detail=False, methods=['get'])
    def discover(self, request):
        """
        Personalized discovery grid.
        1. Personal matches (History/Favorites/Watchlist) matching filters.
        2. TMDB Top Rated/Popular/New matching filters.
        """
        import random
        
        media_type = request.query_params.get('media_type', 'movie')
        genre_name = request.query_params.get('genre') # for local matching
        genre_id = request.query_params.get('genre_id')
        
        # Resolve genre_id from genre_name if missing (for frontend convenience)
        if not genre_id and genre_name and genre_name in GENRE_MAP:
            genre_id = GENRE_MAP[genre_name]

        year = request.query_params.get('year')
        mode = request.query_params.get('mode') # kids, trending
        limit = int(request.query_params.get('limit', 150))
        personal = request.query_params.get('personal', 'true').lower() == 'true'
        
        # View-level cache for discovery (exclude personal results from cache)
        # We only cache if 'personal' is false or if the user is a guest, 
        # but better yet, we cache the "base" discovery list and then inject personal results.
        # For simplicity, let's cache the whole thing if guest, and cache the "discovery pool" if user.
        
        category = request.query_params.get('category', 'discover')
        discover_cache_key = f"discover_pool:{category}:{media_type}:{genre_id}:{year}:{mode}"
        cached_discovery = None if personal and request.user.is_authenticated else cache.get(discover_cache_key)
        
        if cached_discovery:
            return Response(cached_discovery)

        from .utils import get_tmdb_list
        all_tmdb_items = []
        personal_matches = []

        # 1. PERSONALIZATION: Inject user's history/favorites if they match filters
        if personal and request.user.is_authenticated:
            user = request.user
            history_ids = WatchHistory.objects.filter(user=user).values_list('movie_id', flat=True)
            favorite_ids = UserFavorite.objects.filter(user=user).values_list('movie_id', flat=True)
            from streaming.models import UserWatchlist
            watchlist_ids = UserWatchlist.objects.filter(user=user).values_list('movie_id', flat=True)
            
            interacted_ids = list(set(list(history_ids) + list(favorite_ids) + list(watchlist_ids)))
            
            if interacted_ids:
                p_query = Q(imdb_id__in=interacted_ids, has_active_links=True)
                if media_type: p_query &= Q(content_type=media_type)
                if year: p_query &= Q(year=year)
                if genre_name: p_query &= Q(genre_list__icontains=genre_name)
                if mode in ['kids', 'animation']: p_query &= Q(genre_list__icontains='Animation')
                
                personal_matches = list(Movie.objects.filter(p_query).distinct().only(*MOVIE_LIST_FIELDS)[:30])
                random.shuffle(personal_matches)

        # 2. TMDB POOL: Fetch curated hits
        if mode in ['kids', 'animation']:
            # Aggregate strictly Animation (16) across categories for "Cartoons only" experience
            genres = ['16']
            categories = ['trending', 'popular', 'top_rated', 'new']
            m_types = ['movie', 'series'] if not media_type or media_type == 'all' else [media_type]
            
            for g in genres:
                for cat in categories:
                    for m_type in m_types:
                        # Fetch multiple pages for better coverage
                        pages = [1, 2] # Reduced from 3
                        for page in pages:
                            items = get_tmdb_list(cat, m_type, g, page=page)
                            all_tmdb_items.extend(items)
        elif mode == 'trending':
            # High-energy mix of worldwide hits
            categories = ['trending', 'popular', 'top_rated', 'new']
            for cat in categories:
                for m_type in ['movie', 'series']:
                    # Multiple pages for trending to ensure large pool
                    for page in [1, 2]: # Reduced from 3
                        items = get_tmdb_list(cat, m_type, page=page)
                        all_tmdb_items.extend(items)
        elif year or genre_id:
            # Smart Filtered Discovery - Fetch deeper to hit 150
            sortings = ['popularity.desc', 'vote_average.desc']
            for sort in sortings:
                for page in [1, 2]: # Reduced from 4
                    items = get_tmdb_list('discover', media_type, genre_id, page=page, year=year)
                    all_tmdb_items.extend(items)
        else:
            # Default Discovery (Trending/Popular mix)
            categories = ['trending', 'popular', 'top_rated', 'new']
            for cat in categories:
                for page in [1, 2]: # Reduced from 3
                    items = get_tmdb_list(cat, media_type, genre_id, page=page)
                    all_tmdb_items.extend(items)
            
        if not all_tmdb_items:
            movies = get_random_movies(limit, content_type=media_type, is_kids=(mode in ['kids', 'animation']), genre_name=genre_name, year=year)
            # Use MovieListSerializer for discovery list
            data = MovieListSerializer(movies, many=True).data
            if not personal or not request.user.is_authenticated:
                cache.set(discover_cache_key, data, 3600)
            return Response(data)
            
        # 3. COMBINE: Personal matches first, then discovery pool
        current_year = timezone.now().year
        seen_ids = set([m.imdb_id for m in personal_matches])
        titles = list(set([item['title'] for item in all_tmdb_items])) # Distinct titles pool
        
        # Filter discovery pool against local DB for quality & year relevancy
        db_query = Q(title__in=titles, has_active_links=True, poster_url__isnull=False)
        db_query &= ~Q(poster_url='')
        db_query &= Q(year__lte=current_year)
        
        if mode in ['kids', 'animation']:
            db_query &= Q(genre_list__icontains='Animation')
        elif mode == 'trending':
            # TMDB trending/popularity only — do not restrict by year
            pass
        elif genre_name:
            db_query &= Q(genre_list__icontains=genre_name)
        
        if year:
            db_query &= Q(year=year)
        
        if media_type and media_type != 'all':
            db_query &= Q(content_type=media_type)

        local_discovery = list(Movie.objects.filter(db_query).exclude(imdb_id__in=seen_ids).distinct().only(*MOVIE_LIST_FIELDS)[:limit])
        random.shuffle(local_discovery)
        
        final_list = personal_matches + local_discovery
        
        # 4. PADDING: Guaranteed 150 results
        if len(final_list) < limit:
            needed = limit - len(final_list)
            exclude_ids = [m.imdb_id for m in final_list]
            padding = list(get_random_movies(
                needed, 
                content_type=media_type if media_type != 'all' else None,
                is_kids=(mode in ['kids', 'animation']),
                genre_name=genre_name,
                year=year,
                exclude_ids=exclude_ids
            ))
            final_list += padding
            
        # Final safety shuffle and slice
        if len(final_list) > limit:
            # Keep personal matches at top if any, then shuffle rest
            p_count = len(personal_matches)
            rest = final_list[p_count:]
            random.shuffle(rest)
            final_list = personal_matches + rest
            final_list = final_list[:limit]
            
        # Final safety check removed - we already filter for links__is_active=True in queries above
        # This was causing massive N+1 query problem (checking exists() for each of 150+ movies!)
        
        # Use MovieListSerializer for combined discovery list results
        data = MovieListSerializer(final_list, many=True).data
        # Only cache if not personalized or if guest
        if not personal or not request.user.is_authenticated:
            cache.set(discover_cache_key, data, 3600) # Cache for 1 hour
            
        return Response(data)
