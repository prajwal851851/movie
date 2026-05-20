"""
TMDB Service for fetching movie/series metadata dynamically
Used when database fields are empty to fetch from TMDB API
"""
import requests
from django.core.cache import cache
from django.conf import settings
import logging

logger = logging.getLogger(__name__)


class TMDBService:
    """Service for fetching movie/series metadata from TMDB API"""
    
    BASE_URL = "https://api.themoviedb.org/3"
    
    @staticmethod
    def get_movie_details(imdb_id, content_type='movie'):
        """
        Fetch movie/series details from TMDB API
        
        Args:
            imdb_id: IMDb ID (e.g., tt0468569)
            content_type: 'movie' or 'series'
        
        Returns:
            dict with synopsis and metadata, or None if not found
        """
        # Check cache first (24 hour TTL)
        cache_key = f'tmdb_{content_type}_{imdb_id}'
        cached = cache.get(cache_key)
        if cached:
            logger.debug(f"Cache hit for {imdb_id}")
            return cached
        
        try:
            # Get TMDB API key from settings
            api_key = settings.TMDB_API_KEY
            if not api_key:
                logger.error("TMDB_API_KEY not configured")
                return None
            
            # Determine TMDB endpoint
            endpoint = 'tv' if content_type == 'series' else 'movie'
            
            # Fetch from TMDB API using external_id
            # TMDB allows searching by IMDb ID
            response = requests.get(
                f'{TMDBService.BASE_URL}/find/{imdb_id}',
                params={
                    'api_key': api_key,
                    'external_source': 'imdb_id'
                },
                timeout=5
            )
            
            if response.status_code != 200:
                logger.warning(f"TMDB API returned {response.status_code} for {imdb_id}")
                return None
            
            data = response.json()
            
            # Extract movie/tv results
            results = data.get('movie_results', []) if content_type == 'movie' else data.get('tv_results', [])
            
            if not results:
                logger.warning(f"No TMDB results found for {imdb_id}")
                return None
            
            # Get first result
            item = results[0]
            tmdb_id = item.get('id')
            
            # Fetch detailed info with credits and keywords
            detail_response = requests.get(
                f'{TMDBService.BASE_URL}/{endpoint}/{tmdb_id}',
                params={
                    'api_key': api_key,
                    'append_to_response': 'credits,keywords'
                },
                timeout=10
            )
            
            if detail_response.status_code == 200:
                detail_data = detail_response.json()
            else:
                detail_data = item
            
            # Extract directors and writers from credits
            directors = []
            writers = []
            if 'credits' in detail_data and 'crew' in detail_data['credits']:
                for person in detail_data['credits']['crew']:
                    if person.get('job') == 'Director':
                        directors.append(person.get('name'))
                    elif person.get('department') == 'Writing':
                        writers.append(person.get('name'))
            
            # Extract keywords
            keywords = []
            if 'keywords' in detail_data:
                keyword_list = detail_data['keywords'].get('keywords', []) if content_type == 'movie' else detail_data['keywords'].get('results', [])
                keywords = [k.get('name') for k in keyword_list]
            
            # Extract relevant data
            result = {
                'synopsis': detail_data.get('overview') or item.get('overview', ''),
                'metadata': {
                    'genres': [g.get('name') for g in detail_data.get('genres', [])] if 'genres' in detail_data else [],
                    'popularity': detail_data.get('popularity', 0),
                    'runtime': detail_data.get('runtime') if content_type == 'movie' else None,
                    'status': detail_data.get('status', 'Released'),
                    'budget': detail_data.get('budget') if content_type == 'movie' else None,
                    'revenue': detail_data.get('revenue') if content_type == 'movie' else None,
                    'directors': directors,
                    'writers': writers,
                    'keywords': keywords,
                    'original_language': detail_data.get('original_language', 'en'),
                }
            }
            
            # For TV shows, add season info
            if content_type == 'series':
                seasons = detail_data.get('seasons', [])
                result['metadata']['seasons'] = [
                    {
                        'season_number': s.get('season_number'),
                        'episode_count': s.get('episode_count'),
                        'name': s.get('name')
                    }
                    for s in seasons
                ] if seasons else []
            
            # Cache for 24 hours (86400 seconds)
            cache.set(cache_key, result, 86400)
            logger.info(f"Fetched and cached TMDB data for {imdb_id}")
            
            return result
            
        except requests.exceptions.Timeout:
            logger.error(f"TMDB API timeout for {imdb_id}")
            return None
        except requests.exceptions.RequestException as e:
            logger.error(f"TMDB API error for {imdb_id}: {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error fetching TMDB data for {imdb_id}: {e}")
            return None
    
    @staticmethod
    def clear_cache(imdb_id, content_type='movie'):
        """Clear cached TMDB data for a specific movie/series"""
        cache_key = f'tmdb_{content_type}_{imdb_id}'
        cache.delete(cache_key)
        logger.info(f"Cleared TMDB cache for {imdb_id}")
