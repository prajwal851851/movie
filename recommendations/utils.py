import requests
from django.conf import settings
from django.core.cache import cache
import hashlib
import json

TMDB_API_KEY = getattr(settings, 'TMDB_API_KEY', '9c179ef2342597bccad54c238061343e')
TMDB_BASE_URL = "https://api.themoviedb.org/3"
CACHE_TIMEOUT = 86400  # 24 hours

def get_cache_key(prefix, *args, **kwargs):
    # Generates a unique cache key for a set of arguments
    key_bundle = f"{prefix}:{args}:{json.dumps(kwargs, sort_keys=True)}"
    return f"tmdb:{hashlib.md5(key_bundle.encode()).hexdigest()}"

def get_tmdb_recommendations(imdb_id):
    """
    Fetch recommendations from TMDB based on an IMDb ID.
    Returns a list of suggested titles/IDs.
    """
    cache_key = get_cache_key("recs", imdb_id)
    cached_data = cache.get(cache_key)
    if cached_data:
        return cached_data

    try:
        #  Find TMDB ID from IMDb ID
        find_url = f"{TMDB_BASE_URL}/find/{imdb_id}"
        params = {
            "api_key": TMDB_API_KEY,
            "external_source": "imdb_id"
        }
        
        response = requests.get(find_url, params=params, timeout=5)
        response.raise_for_status()
        data = response.json()
        
        # Determine if its a movie or tv show/series
        tmdb_id = None
        media_type = None
        
        if data.get('movie_results'):
            tmdb_id = data['movie_results'][0]['id']
            media_type = 'movie'
        elif data.get('tv_results'):
            tmdb_id = data['tv_results'][0]['id']
            media_type = 'tv'
            
        if not tmdb_id:
            return []
            
        #  Get Recomenditions
        rec_url = f"{TMDB_BASE_URL}/{media_type}/{tmdb_id}/recommendations"
        rec_params = {
            "api_key": TMDB_API_KEY,
            "language": "en-US",
            "page": 1
        }
        
        rec_response = requests.get(rec_url, params=rec_params, timeout=5)
        rec_response.raise_for_status()
        rec_data = rec_response.json()
        
        recommendations = []
        for result in rec_data.get('results', []):
            recommendations.append({
                'tmdb_id': result.get('id'),
                'title': result.get('title') or result.get('name'),
                'media_type': media_type
            })
            
        cache.set(cache_key, recommendations, CACHE_TIMEOUT)
        return recommendations
        
    except Exception as e:
        print(f"Error fetching TMDB recommendations: {e}")
        return []

def get_tmdb_similar(imdb_id):
    """
    Fetch 'similar' content from TMDB based on an IMDb ID.
    'Similar' focuses more on structural/thematic matches than user-based recommendations.
    """
    cache_key = get_cache_key("similar", imdb_id)
    cached_data = cache.get(cache_key)
    if cached_data:
        return cached_data

    try:
        # Find TMDB ID from IMDb ID
        find_url = f"{TMDB_BASE_URL}/find/{imdb_id}"
        params = {
            "api_key": TMDB_API_KEY,
            "external_source": "imdb_id"
        }
        
        response = requests.get(find_url, params=params, timeout=5)
        response.raise_for_status()
        data = response.json()
        
        tmdb_id = None
        media_type = None
        
        if data.get('movie_results'):
            tmdb_id = data['movie_results'][0]['id']
            media_type = 'movie'
        elif data.get('tv_results'):
            tmdb_id = data['tv_results'][0]['id']
            media_type = 'tv'
            
        if not tmdb_id:
            return []
            
        # Get Similar Content
        similar_url = f"{TMDB_BASE_URL}/{media_type}/{tmdb_id}/similar"
        similar_params = {
            "api_key": TMDB_API_KEY,
            "language": "en-US",
            "page": 1
        }
        
        sim_response = requests.get(similar_url, params=similar_params, timeout=5)
        sim_response.raise_for_status()
        sim_data = sim_response.json()
        
        similar = []
        for result in sim_data.get('results', []):
            similar.append({
                'tmdb_id': result.get('id'),
                'title': result.get('title') or result.get('name'),
                'media_type': media_type
            })
            
        cache.set(cache_key, similar, CACHE_TIMEOUT)
        return similar
        
    except Exception as e:
        print(f"Error fetching TMDB similar: {e}")
        return []

def get_tmdb_movie_genres(imdb_id):
    """
    Fetch genres from TMDB based on an IMDb ID.
    Used to supplement missing local genre data.
    """
    cache_key = get_cache_key("genres", imdb_id)
    cached_genres = cache.get(cache_key)
    if cached_genres:
        return cached_genres

    try:
        find_url = f"{TMDB_BASE_URL}/find/{imdb_id}"
        params = {
            "api_key": TMDB_API_KEY,
            "external_source": "imdb_id"
        }
        
        response = requests.get(find_url, params=params, timeout=5)
        response.raise_for_status()
        data = response.json()
        
        results = data.get('movie_results') or data.get('tv_results')
        if not results:
            return []
            
        tmdb_id = results[0]['id']
        media_type = 'movie' if data.get('movie_results') else 'tv'
        
        # Get Full Details (includes genres)
        detail_url = f"{TMDB_BASE_URL}/{media_type}/{tmdb_id}"
        detail_params = {"api_key": TMDB_API_KEY}
        
        det_response = requests.get(detail_url, params=detail_params, timeout=5)
        det_response.raise_for_status()
        det_data = det_response.json()
        
        genres = [g.get('name') for g in det_data.get('genres', [])]
        cache.set(cache_key, genres, CACHE_TIMEOUT)
        return genres
        
    except Exception as e:
        print(f"Error fetching TMDB genres: {e}")
        return []

def get_tastedive_recommendations(query, media_type='movie'):
    """
    Fetch qualitative recommendations from TasteDive API.
    query: The movie or show title
    media_type: 'movie' or 'show' (mapped to TasteDive's 'movie' or 'show')
    """
    from django.conf import settings
    api_key = getattr(settings, 'TASTEDIVE_API_KEY', None)
    
    # Map media_type to TasteDive internal types
    td_type = 'movie' if media_type == 'movie' else 'show'
    
    # Use specific operator in query for better accuracy (e.g. 'show:The Good Doctor')
    td_query = f"{td_type}:{query}"
    
    cache_key = get_cache_key("tastedive", td_query, td_type)
    cached_data = cache.get(cache_key)
    if cached_data:
        return cached_data

    if not api_key:
        print("TasteDive API Key not configured")
        return []

    try:
        url = "https://tastedive.com/api/similar"
        params = {
            "q": td_query,
            "type": td_type,
            "k": api_key,
            "limit": 20
        }
        
        response = requests.get(url, params=params, timeout=10)
        if response.status_code != 200:
            print(f"TasteDive API Error: {response.status_code} - {response.text}")
            return []
            
        data = response.json()
        
        # Determine the correct key casing (TasteDive sometimes varies)
        sim_key = 'Similar' if 'Similar' in data else 'similar'
        res_key = 'Results' if 'Results' in data.get(sim_key, {}) else 'results'
        
        results = []
        for item in data.get(sim_key, {}).get(res_key, []):
            results.append({
                'title': item.get('Name') or item.get('name'),
                'media_type': media_type
            })
            
        cache.set(cache_key, results, CACHE_TIMEOUT)
        return results
    except Exception as e:
        print(f"TasteDive API Exception: {e}")
        return []

def get_tmdb_keywords(imdb_id):
    """
    Fetch keywords from TMDB based on an IMDb ID.
    Used for deep thematic relevance matching.
    """
    cache_key = get_cache_key("keywords", imdb_id)
    cached_keywords = cache.get(cache_key)
    if cached_keywords:
        return cached_keywords

    try:
        find_url = f"{TMDB_BASE_URL}/find/{imdb_id}"
        params = {
            "api_key": TMDB_API_KEY,
            "external_source": "imdb_id"
        }
        
        response = requests.get(find_url, params=params, timeout=5)
        response.raise_for_status()
        data = response.json()
        
        results = data.get('movie_results') or data.get('tv_results')
        if not results:
            return []
            
        tmdb_id = results[0]['id']
        media_type = 'movie' if data.get('movie_results') else 'tv'
        
        # Keywords endpoint differs for movie vs tv
        kw_endpoint = "keywords" if media_type == 'movie' else "results"
        url = f"{TMDB_BASE_URL}/{media_type}/{tmdb_id}/keywords"
        params = {"api_key": TMDB_API_KEY}
        
        response = requests.get(url, params=params, timeout=5)
        response.raise_for_status()
        kw_data = response.json()
        
        keywords = [kw.get('name') for kw in kw_data.get(kw_endpoint, [])]
        cache.set(cache_key, keywords, CACHE_TIMEOUT)
        return keywords
        
    except Exception as e:
        print(f"Error fetching TMDB keywords: {e}")
        return []

def get_imdb_id_for_tmdb(tmdb_id, media_type='movie'):
    # Convert TMDB ID to IMDb ID.
    cache_key = get_cache_key("imdb_id", tmdb_id, media_type)
    cached_id = cache.get(cache_key)
    if cached_id:
        return cached_id

    try:
        url = f"{TMDB_BASE_URL}/{media_type}/{tmdb_id}/external_ids"
        params = {"api_key": TMDB_API_KEY}
        response = requests.get(url, params=params, timeout=5)
        response.raise_for_status()
        imdb_id = response.json().get('imdb_id')
        if imdb_id:
            cache.set(cache_key, imdb_id, CACHE_TIMEOUT * 7) # Cache mapping for 1 week
        return imdb_id
    except:
        return None

def get_tmdb_list(category, media_type='movie', genre_id=None, page=1, year=None, year_from=None, year_to=None):
    """
    Fetch a list of movies/shows from TMDB based on category.
    Categories: trending, popular, now_playing, upcoming, discover
    """
    cache_key = get_cache_key("list", category, media_type, genre_id, page, year, year_from, year_to)
    cached_list = cache.get(cache_key)
    if cached_list:
        return cached_list

    try:
        url = ""
        params = {
            "api_key": TMDB_API_KEY,
            "language": "en-US",
            "page": page
        }
        
        tmdb_media = 'tv' if media_type == 'series' else media_type
        
        if category == 'trending':
            url = f"{TMDB_BASE_URL}/trending/{tmdb_media}/week"
        elif category == 'popular':
            url = f"{TMDB_BASE_URL}/{tmdb_media}/popular"
        elif category == 'top_rated':
            url = f"{TMDB_BASE_URL}/{tmdb_media}/top_rated"
        elif category == 'now_playing' or category == 'new':
            url = f"{TMDB_BASE_URL}/movie/now_playing" if media_type == 'movie' else f"{TMDB_BASE_URL}/tv/on_the_air"
        elif category == 'discover':
            url = f"{TMDB_BASE_URL}/discover/{tmdb_media}"
            if genre_id:
                params["with_genres"] = genre_id
            
            if year:
                # Specific single year
                if tmdb_media == 'movie':
                    params["primary_release_year"] = year
                else:
                    params["first_air_date_year"] = year
            elif year_from or year_to:
                # Year range
                if tmdb_media == 'movie':
                    if year_from: params["primary_release_date.gte"] = f"{year_from}-01-01"
                    if year_to: params["primary_release_date.lte"] = f"{year_to}-12-31"
                else:
                    if year_from: params["first_air_date.gte"] = f"{year_from}-01-01"
                    if year_to: params["first_air_date.lte"] = f"{year_to}-12-31"
                    
            params["sort_by"] = "popularity.desc"
                
        if not url:
            return []
            
        print(f"🌍 TMDB Remote Fetch: {category} {media_type} p{page}")
        response = requests.get(url, params=params, timeout=5)
        response.raise_for_status()
        data = response.json()
        
        results = []
        for item in data.get('results', []):
            results.append({
                'tmdb_id': item.get('id'),
                'title': item.get('title') or item.get('name'),
                'media_type': item.get('media_type') or media_type
            })
            
        cache.set(cache_key, results, CACHE_TIMEOUT)
        return results
    except Exception as e:
        print(f"Error fetching TMDB list {category}: {e}")
        return []
