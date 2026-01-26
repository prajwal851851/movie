import os
import requests
import re
from bs4 import BeautifulSoup
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from streaming.models import Movie

# # TMDB API Key (fallback for ratings)
DEFAULT_TMDB_API_KEY = '9c179ef2342597bccad54c238061343e'

def get_tmdb_rating(movie):
    """
    Fetch rating from TMDB API as fallback when OMDb doesn't have it.
    Uses /find endpoint to map IMDb ID to TMDB ID first for maximum reliability.
    """
    try:
        api_key = os.getenv('TMDB_API_KEY', DEFAULT_TMDB_API_KEY)
        
        # 1. Map IMDb ID to TMDB ID using the /find endpoint
        find_url = f"https://api.themoviedb.org/3/find/{movie.imdb_id}"
        find_params = {
            'api_key': api_key,
            'external_source': 'imdb_id'
        }
        
        tmdb_id = None
        media_type = None
        
        find_res = requests.get(find_url, params=find_params, timeout=8)  # Increased from 3s to 8s
        if find_res.status_code == 200:
            find_data = find_res.json()
            movie_results = find_data.get('movie_results', [])
            tv_results = find_data.get('tv_results', [])
            
            if movie_results:
                tmdb_id = movie_results[0].get('id')
                media_type = 'movie'
            elif tv_results:
                tmdb_id = tv_results[0].get('id')
                media_type = 'tv'
        
        # 2. Fallback to source_url extraction if /find failed
        if not tmdb_id and movie.source_url:
            tmdb_match = re.search(r'/(movie|tv)/(\d+)', movie.source_url)
            if tmdb_match:
                media_type = tmdb_match.group(1)
                tmdb_id = tmdb_match.group(2)
        
        if not tmdb_id or not media_type:
            return None
            
        # 3. Fetch the actual vote_average
        url = f"https://api.themoviedb.org/3/{media_type}/{tmdb_id}"
        response = requests.get(url, params={'api_key': api_key}, timeout=8)  # Increased from 3s to 8s
        
        if response.status_code == 200:
            data = response.json()
            vote_average = data.get('vote_average')
            
            if vote_average and vote_average > 0:
                print(f"TMDB fallback rating for {movie.imdb_id}: {vote_average}")
                return float(vote_average)
        
        return None
    except requests.Timeout:
        # Suppress timeout errors - they're expected and handled with fallback
        return None
    except Exception as e:
        # Only log unexpected errors
        if 'timeout' not in str(e).lower():
            print(f"Error fetching TMDB rating for {movie.imdb_id}: {e}")
        return None

@api_view(['GET'])
def fetch_imdb_rating(request, imdb_id):
    """
    Fetch real IMDb rating from OMDb API on-demand
    Falls back to TMDB rating if OMDb doesn't have it
    Caches result in database for future requests
    """
    from django.core.cache import cache
    import traceback
    
    # 1. Server-side Inflight Protection (Thundering Herd prevention)
    lock_key = f"fetching_rating_{imdb_id}"
    if cache.get(lock_key):
        return Response({
            'imdb_id': imdb_id,
            'message': 'Rating fetch already in progress, please wait',
            'status': 'processing'
        }, status=status.HTTP_202_ACCEPTED)

    try:
        # Check if we already have the rating
        movie = Movie.objects.get(imdb_id=imdb_id)
        
        # If we have a cached rating, return it
        if movie.imdb_rating is not None:
            return Response({
                'imdb_id': imdb_id,
                'imdb_rating': movie.imdb_rating,
                'cached': True
            })
        
        # Set lock (TTL 15s - matching the total possible wait time)
        cache.set(lock_key, True, 15)
        
        # Try OMDb API first
        api_key = os.getenv('OMDB_API_KEY')
        has_omdb = False
        rating = None
        source = None

        if api_key:
            try:
                url = f"http://www.omdbapi.com/"
                params = {'apikey': api_key, 'i': imdb_id}
                response = requests.get(url, params=params, timeout=3)
                
                if response.status_code == 200:
                    data = response.json()
                    if data.get('Response') == 'True':
                        rating_str = data.get('imdbRating', 'N/A')
                        if rating_str != 'N/A':
                            try:
                                rating = float(rating_str)
                                has_omdb = True
                                source = 'omdb'
                            except ValueError:
                                pass
            except Exception as e:
                print(f"OMDb request failed for {imdb_id}: {e}")

        # If OMDb failed, fall back to TMDB
        if not has_omdb:
            tmdb_rating = get_tmdb_rating(movie)
            if tmdb_rating:
                rating = tmdb_rating
                source = 'tmdb'
            else:
                rating = -1.0
                source = 'none'

        # Save and return
        if rating is not None:
            movie.imdb_rating = rating
            movie.save(update_fields=['imdb_rating'])
            
            # CLEAR THE LOCK EARLY ON SUCCESS
            cache.delete(lock_key)
            
            return Response({
                'imdb_id': imdb_id,
                'imdb_rating': rating,
                'cached': False,
                'source': source
            })
            
        cache.delete(lock_key)
        return Response({'error': 'Failed to resolve rating'}, status=500)
        
    except Movie.DoesNotExist:
        return Response({'error': 'Movie not found'}, status=404)
    except Exception as e:
        cache.delete(lock_key) # Always ensure lock is cleared
        print(f"CRITICAL ERROR in fetch_imdb_rating for {imdb_id}: {str(e)}")
        traceback.print_exc()
        return Response({'error': str(e)}, status=500)

@api_view(['GET'])
def fetch_tmdb_reviews(request, imdb_id):
    """
    Fetch TMDB community reviews for a movie/show
    Returns reviews formatted to match local review structure
    Cached in Redis for 12 hours to reduce egress.
    """
    from django.core.cache import cache
    
    # EGRESS OPTIMIZATION: Check Redis cache first
    cache_key = f'tmdb_reviews_{imdb_id}'
    try:
        cached_data = cache.get(cache_key)
        if cached_data:
            return Response(cached_data)
    except Exception:
        pass  # Fail silently, continue to fetch
    
    try:
        movie = Movie.objects.get(imdb_id=imdb_id)
        
        # Check if we already have these reviews cached in metadata (DB-level)
        if movie.metadata and 'tmdb_reviews' in movie.metadata:
            result = {'reviews': movie.metadata['tmdb_reviews']}
            # Also cache in Redis for faster future access
            try:
                cache.set(cache_key, result, 43200)  # 12 hours
            except Exception:
                pass
            return Response(result)

        # Extract TMDB ID from source_url
        if not movie.source_url:
            return Response({'reviews': []})
            
        tmdb_match = re.search(r'/(movie|tv)/(\d+)', movie.source_url)
        if not tmdb_match:
            return Response({'reviews': []})
            
        media_type = tmdb_match.group(1)
        tmdb_id = tmdb_match.group(2)
        
        # Fetch from TMDB API
        url = f"https://api.themoviedb.org/3/{media_type}/{tmdb_id}/reviews"
        api_key = os.getenv('TMDB_API_KEY', DEFAULT_TMDB_API_KEY)
        params = {'api_key': api_key}
        
        response = requests.get(url, params=params, timeout=5)
        
        if response.status_code == 200:
            data = response.json()
            reviews = []
            total_pages = min(data.get('total_pages', 1), 3)  # Fetch up to 3 pages (balanced for storage)
            
            # Fetch first page
            for review in data.get('results', []):
                rating = None
                if review.get('author_details', {}).get('rating'):
                    tmdb_rating = review['author_details']['rating']
                    rating = round((tmdb_rating / 10) * 5)
                
                reviews.append({
                    'user_name': review.get('author', 'Anonymous'),
                    'user_email': '',
                    'rating': rating or 5,
                    'comment': review.get('content', '')[:1000],  # Increased slightly
                    'created_at': review.get('created_at', ''),
                    'source': 'tmdb'
                })
            
            # Fetch additional pages if available
            for page in range(2, total_pages + 1):
                try:
                    page_params = {'api_key': api_key, 'page': page}
                    page_response = requests.get(url, params=page_params, timeout=5)
                    if page_response.status_code == 200:
                        page_data = page_response.json()
                        for review in page_data.get('results', []):
                            rating = None
                            if review.get('author_details', {}).get('rating'):
                                tmdb_rating = review['author_details']['rating']
                                rating = round((tmdb_rating / 10) * 5)
                            
                            reviews.append({
                                'user_name': review.get('author', 'Anonymous'),
                                'user_email': '',
                                'rating': rating or 5,
                                'comment': review.get('content', '')[:1000],
                                'created_at': review.get('created_at', ''),
                                'source': 'tmdb'
                            })
                except Exception:
                    break
            
            # Cache the results in metadata (DB-level)
            if not movie.metadata:
                movie.metadata = {}
            movie.metadata['tmdb_reviews'] = reviews
            movie.save(update_fields=['metadata'])
            
            # Also cache in Redis for 12 hours
            result = {'reviews': reviews}
            try:
                cache.set(cache_key, result, 43200)
            except Exception:
                pass
            
            return Response(result)
            
        # Return empty list if TMDB status is not 200
        return Response({'reviews': []})
            
    except Movie.DoesNotExist:
        return Response({'reviews': []})
    except Exception as e:
        print(f"Error fetching TMDB reviews: {e}")
        return Response({'reviews': []})

@api_view(['GET'])
def fetch_tmdb_discussions(request, imdb_id):
    """
    Fetch TMDB community discussions (forum threads) for a movie/show
    Scrapes the TMDB discussion page as there is no official API for this.
    Cached in Redis for 12 hours to reduce scraping.
    """
    from django.core.cache import cache
    
    # EGRESS OPTIMIZATION: Check Redis cache first
    cache_key = f'tmdb_discussions_{imdb_id}'
    try:
        cached_data = cache.get(cache_key)
        if cached_data:
            return Response(cached_data)
    except Exception:
        pass
    
    try:
        movie = Movie.objects.get(imdb_id=imdb_id)
        
        # Extract TMDB ID from source_url
        if not movie.source_url:
            return Response({'discussions': []})
            
        tmdb_match = re.search(r'/(movie|tv)/(\d+)', movie.source_url)
        if not tmdb_match:
            return Response({'discussions': []})
            
        media_type = tmdb_match.group(1)
        tmdb_id = tmdb_match.group(2)
        
        # URL for discussions page
        url = f"https://www.themoviedb.org/{media_type}/{tmdb_id}/discuss"
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        
        response = requests.get(url, headers=headers, timeout=10)
        
        if response.status_code != 200:
            return Response({'discussions': []})
            
        soup = BeautifulSoup(response.text, 'html.parser')
        discussions = []
        
        # TMDB discussions are usually in a table with class 'subs' or similar
        # Each thread is a row (tr)
        rows = soup.find_all('tr')
        
        for row in rows:
            # Thread link
            link_tag = row.find('a', href=re.compile(r'/discuss/\w+'))
            if not link_tag:
                continue
                
            title = link_tag.get_text(strip=True)
            href = link_tag['href']
            if not href.startswith('http'):
                href = f"https://www.themoviedb.org{href}"
                
            # Reply count (usually the 3rd or 4th column)
            cols = row.find_all('td')
            replies = "0"
            if len(cols) > 2:
                replies = cols[2].get_text(strip=True)
            
            # Author and Date
            author = "Community User"
            date = "Recent"
            
            # Look for author in 'by' column or meta
            meta = row.find('span', class_='by') or row.find('div', class_='meta')
            if meta:
                author_tag = meta.find('a')
                if author_tag:
                    author = author_tag.get_text(strip=True)
                # Cleanup date from text
                date_text = meta.get_text(strip=True)
                if 'by' in date_text:
                    date = date_text.split('by')[0].strip()
            
            discussions.append({
                'title': title,
                'link': href,
                'replies': replies,
                'author': author,
                'date': date
            })
        
        result = {'discussions': discussions}
        # Cache for 12 hours
        try:
            cache.set(cache_key, result, 43200)
        except Exception:
            pass
        return Response(result)
        
    except Exception as e:
        print(f"Error scraping TMDB discussions: {e}")
        return Response({'discussions': []})

@api_view(['GET'])
def fetch_tmdb_discussion_thread(request):
    """
    Fetch replies for a specific TMDB discussion thread.
    Required query parameter: 'path' (e.g., /movie/603/discuss/5ed...)
    """
    path = request.query_params.get('path')
    if not path:
        return Response({'replies': []})
        
    url = f"https://www.themoviedb.org{path}" if not path.startswith('http') else path
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }
    
    try:
        print(f"Scraping TMDB thread replies from {url}")
        response = requests.get(url, headers=headers, timeout=10)
        if response.status_code != 200:
            return Response({'replies': []})
            
        soup = BeautifulSoup(response.text, 'html.parser')
        replies = []
        
        # In a TMDB thread:
        # The first post is usually in a div.content following the header info.
        # Replies are usually preceded by an h2.no_capitalize with the user info.
        
        # Let's find all content blocks first
        content_blocks = soup.find_all('div', class_='content')
        
        # Find headers for replies
        # We look for h2 with class no_capitalize or similar
        headers_found = soup.find_all(['h2', 'h3'], class_='no_capitalize')
        
        for h in headers_found:
            user_tag = h.find('a')
            if not user_tag:
                continue
                
            author = user_tag.get_text(strip=True)
            text = h.get_text(strip=True)
            date = "Recent"
            if 'on' in text:
                date = text.split('on')[-1].strip()
                
            # Content should be the next sibling div.content or inside a parent
            # Usually it's a sibling of a container
            content_div = h.find_next_sibling('div', class_='content')
            if not content_div:
                # Sometimes it's nested differently
                parent = h.parent
                if parent:
                    content_div = parent.find('div', class_='content')
            
            if content_div:
                content = content_div.get_text(strip=True)
                # Avoid duplicates if multiple selectors find same content
                if not any(r['content'] == content for r in replies):
                    replies.append({
                        'author': author,
                        'date': date,
                        'content': content
                    })
        
        # If no replies found with headers, try a fallback of just getting all content divs
        # excluding the first one (breadcrumb/title info if applicable)
        if not replies:
            for p in content_blocks:
                content = p.get_text(strip=True)
                if len(content) > 10: # Avoid tiny fragments
                    replies.append({
                        'author': "User",
                        'date': "Recent",
                        'content': content
                    })
                    
        return Response({'replies': replies})
        
    except Exception as e:
        print(f"Error scraping TMDB thread: {e}")
        return Response({'replies': []})

@api_view(['GET'])
def fetch_tmdb_cast(request, imdb_id):
    """
    Fetch cast from TMDB API using IMDb ID.
    Uses the /find endpoint to map IMDb ID to TMDB ID first.
    Cached in Redis for 12 hours to reduce egress.
    """
    from django.core.cache import cache
    
    # EGRESS OPTIMIZATION: Check Redis cache first
    cache_key = f'tmdb_cast_{imdb_id}'
    try:
        cached_data = cache.get(cache_key)
        if cached_data:
            return Response(cached_data)
    except Exception:
        pass  # Fail silently, continue to fetch
    
    try:
        movie_obj = Movie.objects.get(imdb_id=imdb_id)
        
        # Check if we already have this cast cached in metadata (DB-level cache)
        if movie_obj.metadata and 'tmdb_cast' in movie_obj.metadata:
            result = {'cast': movie_obj.metadata['tmdb_cast']}
            # Also cache in Redis for faster future access
            try:
                cache.set(cache_key, result, 43200)  # 12 hours
            except Exception:
                pass
            return Response(result)

        # Use TMDB find endpoint to map IMDb ID to TMDB ID
        find_url = f"https://api.themoviedb.org/3/find/{imdb_id}"
        api_key = os.getenv('TMDB_API_KEY', DEFAULT_TMDB_API_KEY)
        params = {
            'api_key': api_key,
            'external_source': 'imdb_id'
        }
        
        response = requests.get(find_url, params=params, timeout=5)
        if response.status_code != 200:
            return Response({'cast': []})
            
        data = response.json()
        
        # Look in movie results or tv results
        movie_results = data.get('movie_results', [])
        tv_results = data.get('tv_results', [])
        
        tmdb_id = None
        media_type = None
        
        if movie_results:
            tmdb_id = movie_results[0].get('id')
            media_type = 'movie'
        elif tv_results:
            tmdb_id = tv_results[0].get('id')
            media_type = 'tv'
            
        if not tmdb_id:
            # Fallback: check if we have a source_url in our DB that might contain it
            if movie_obj.source_url:
                tmdb_match = re.search(r'/(movie|tv)/(\d+)', movie_obj.source_url)
                if tmdb_match:
                    media_type = tmdb_match.group(1)
                    tmdb_id = tmdb_match.group(2)
                
        if not tmdb_id:
            return Response({'cast': []})
            
        # Fetch credits (cast)
        credits_url = f"https://api.themoviedb.org/3/{media_type}/{tmdb_id}/credits"
        response = requests.get(credits_url, params={'api_key': api_key}, timeout=5)
        
        if response.status_code == 200:
            cast_data = response.json().get('cast', [])
            # Return top 15 cast members to keep it efficient
            formatted_cast = []
            for member in cast_data[:15]:
                formatted_cast.append({
                    'id': member.get('id'),
                    'name': member.get('name'),
                    'character': member.get('character'),
                    'profile_path': member.get('profile_path')
                })
            
            # Cache the results in metadata (DB-level)
            if not movie_obj.metadata:
                movie_obj.metadata = {}
            movie_obj.metadata['tmdb_cast'] = formatted_cast
            movie_obj.save(update_fields=['metadata'])
            
            # Also cache in Redis for 12 hours
            result = {'cast': formatted_cast}
            try:
                cache.set(cache_key, result, 43200)
            except Exception:
                pass
            
            return Response(result)
            
        return Response({'cast': []})
    except Movie.DoesNotExist:
        return Response({'cast': []})
    except Exception as e:
        print(f"Error fetching TMDB cast for {imdb_id}: {e}")
        return Response({'cast': []})

@api_view(['GET'])
def fetch_person_details(request, person_id):
    """
    Fetch basic person info (name, bio, profile_path) from TMDB.
    Cached in Redis for 12 hours to reduce API calls.
    """
    from django.core.cache import cache
    
    # EGRESS OPTIMIZATION: Check Redis cache first
    cache_key = f'person_details_{person_id}'
    try:
        cached_data = cache.get(cache_key)
        if cached_data:
            return Response(cached_data)
    except Exception:
        pass
    
    try:
        url = f"https://api.themoviedb.org/3/person/{person_id}"
        api_key = os.getenv('TMDB_API_KEY', DEFAULT_TMDB_API_KEY)
        response = requests.get(url, params={'api_key': api_key}, timeout=5)
        
        if response.status_code == 200:
            data = response.json()
            # Cache for 12 hours
            try:
                cache.set(cache_key, data, 43200)
            except Exception:
                pass
            return Response(data)
        return Response({'error': 'Person not found'}, status=404)
    except Exception as e:
        print(f"Error fetching person details: {e}")
        return Response({'error': str(e)}, status=500)

@api_view(['GET'])
def fetch_person_credits(request, person_id):
    """
    Fetch all movie and TV credits for a person from TMDB.
    Cached in Redis for 12 hours to reduce API calls.
    """
    from django.core.cache import cache
    
    # EGRESS OPTIMIZATION: Check Redis cache first
    cache_key = f'person_credits_{person_id}'
    try:
        cached_data = cache.get(cache_key)
        if cached_data:
            return Response(cached_data)
    except Exception:
        pass
    
    try:
        url = f"https://api.themoviedb.org/3/person/{person_id}/combined_credits"
        api_key = os.getenv('TMDB_API_KEY', DEFAULT_TMDB_API_KEY)
        response = requests.get(url, params={'api_key': api_key}, timeout=5)
        
        if response.status_code == 200:
            data = response.json()
            cast_credits = data.get('cast', [])
            
            # Sort by release date (newest first) and popularity
            def get_date(item):
                date = item.get('release_date') or item.get('first_air_date')
                return date if date else '0000-00-00'
                
            sorted_credits = sorted(
                cast_credits, 
                key=lambda x: (get_date(x), x.get('popularity', 0)), 
                reverse=True
            )
            
            # Formatted list for frontend
            formatted = []
            for item in sorted_credits:
                media_type = item.get('media_type')
                formatted.append({
                    'id': item.get('id'),
                    'title': item.get('title') or item.get('name'),
                    'poster_path': item.get('poster_path'),
                    'media_type': media_type,
                    'release_date': item.get('release_date') or item.get('first_air_date'),
                    'character': item.get('character'),
                    'vote_average': item.get('vote_average'),
                    'popularity': item.get('popularity')
                })
            
            result = {'credits': formatted}
            # Cache for 12 hours
            try:
                cache.set(cache_key, result, 43200)
            except Exception:
                pass
            return Response(result)
            
        return Response({'credits': []})
    except Exception as e:
        print(f"Error fetching person credits: {e}")
        return Response({'credits': []})

@api_view(['GET'])
def fetch_tmdb_external_ids(request, media_type, tmdb_id):
    """
    Fetch external IDs (including IMDb ID) for a movie or TV show from TMDB.
    """
    try:
        url = f"https://api.themoviedb.org/3/{media_type}/{tmdb_id}/external_ids"
        api_key = os.getenv('TMDB_API_KEY', DEFAULT_TMDB_API_KEY)
        response = requests.get(url, params={'api_key': api_key}, timeout=5)
        
        if response.status_code == 200:
            return Response(response.json())
        return Response({'error': 'Not found'}, status=404)
    except Exception as e:
        print(f"Error fetching external IDs: {e}")
        return Response({'error': str(e)}, status=500)
