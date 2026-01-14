import os
import requests
import re
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from streaming.models import Movie

# TMDB API Key (fallback for ratings)
TMDB_API_KEY = '9c179ef2342597bccad54c238061343e'

def get_tmdb_rating(movie):
    """
    Fetch rating from TMDB API as fallback when OMDb doesn't have it.
    Extracts TMDB ID from source_url and fetches the vote_average.
    """
    try:
        # Extract TMDB ID from source_url (e.g., https://www.themoviedb.org/movie/12345-movie-name)
        if not movie.source_url:
            return None
            
        tmdb_match = re.search(r'/(movie|tv)/(\d+)', movie.source_url)
        if not tmdb_match:
            return None
            
        media_type = tmdb_match.group(1)
        tmdb_id = tmdb_match.group(2)
        
        # Fetch from TMDB API
        url = f"https://api.themoviedb.org/3/{media_type}/{tmdb_id}"
        params = {'api_key': TMDB_API_KEY}
        
        response = requests.get(url, params=params, timeout=5)
        
        if response.status_code == 200:
            data = response.json()
            vote_average = data.get('vote_average')
            
            if vote_average and vote_average > 0:
                # TMDB uses 0-10 scale, which matches IMDb
                print(f"TMDB rating for {movie.imdb_id}: {vote_average}")
                return float(vote_average)
        
        return None
    except Exception as e:
        print(f"Error fetching TMDB rating: {e}")
        return None

@api_view(['GET'])
def fetch_imdb_rating(request, imdb_id):
    """
    Fetch real IMDb rating from OMDb API on-demand
    Falls back to TMDB rating if OMDb doesn't have it
    Caches result in database for future requests
    """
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
        
        # Try OMDb API first
        api_key = os.getenv('OMDB_API_KEY')
        if not api_key:
            return Response(
                {'error': 'OMDb API key not configured'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        
        url = f"http://www.omdbapi.com/"
        params = {
            'apikey': api_key,
            'i': imdb_id
        }
        
        response = requests.get(url, params=params, timeout=5)
        
        if response.status_code == 200:
            data = response.json()
            
            # Log the response for debugging
            print(f"OMDb Response for {imdb_id}: {data}")
            
            if data.get('Response') == 'True':
                rating_str = data.get('imdbRating', 'N/A')
                
                print(f"IMDb Rating String: {rating_str}")
                
                if rating_str != 'N/A':
                    try:
                        rating = float(rating_str)
                        # Save to database
                        movie.imdb_rating = rating
                        movie.save(update_fields=['imdb_rating'])
                        
                        print(f"Saved OMDb rating {rating} for {imdb_id}")
                        
                        return Response({
                            'imdb_id': imdb_id,
                            'imdb_rating': rating,
                            'cached': False,
                            'source': 'omdb'
                        })
                    except ValueError:
                        print(f"Failed to convert rating to float: {rating_str}")
                        pass
            
            # OMDb doesn't have rating - try TMDB as fallback
            print(f"OMDb rating not available for {imdb_id}, trying TMDB fallback...")
            tmdb_rating = get_tmdb_rating(movie)
            
            if tmdb_rating:
                # Save TMDB rating to database
                movie.imdb_rating = tmdb_rating
                movie.save(update_fields=['imdb_rating'])
                
                print(f"Saved TMDB fallback rating {tmdb_rating} for {imdb_id}")
                
                return Response({
                    'imdb_id': imdb_id,
                    'imdb_rating': tmdb_rating,
                    'cached': False,
                    'source': 'tmdb'
                })
            
            # Neither OMDb nor TMDB have rating
            print(f"No rating available from OMDb or TMDB for {imdb_id}")
            return Response({
                'imdb_id': imdb_id,
                'imdb_rating': None,
                'cached': False,
                'message': 'Rating not available'
            })
        
        return Response(
            {'error': 'Failed to fetch from OMDb'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )
        
    except Movie.DoesNotExist:
        return Response(
            {'error': 'Movie not found'},
            status=status.HTTP_404_NOT_FOUND
        )
    except Exception as e:
        print(f"Error in fetch_imdb_rating: {e}")
        return Response(
            {'error': str(e)},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

@api_view(['GET'])
def fetch_tmdb_reviews(request, imdb_id):
    """
    Fetch TMDB community reviews for a movie/show
    Returns reviews formatted to match local review structure
    """
    try:
        movie = Movie.objects.get(imdb_id=imdb_id)
        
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
        params = {'api_key': TMDB_API_KEY}
        
        response = requests.get(url, params=params, timeout=5)
        
        if response.status_code == 200:
            data = response.json()
            reviews = []
            total_pages = min(data.get('total_pages', 1), 5)  # Fetch up to 5 pages (100 reviews max)
            
            print(f"TMDB Reviews for {imdb_id}: Total pages available: {data.get('total_pages')}, fetching: {total_pages}")
            
            # Fetch first page
            for review in data.get('results', []):
                # Convert TMDB rating (0-10) to our 1-5 scale
                rating = None
                if review.get('author_details', {}).get('rating'):
                    tmdb_rating = review['author_details']['rating']
                    rating = round((tmdb_rating / 10) * 5)  # Convert 0-10 to 1-5
                
                reviews.append({
                    'user_name': review.get('author', 'Anonymous'),
                    'user_email': '',  # TMDB doesn't provide email
                    'rating': rating or 5,  # Default to 5 if no rating
                    'comment': review.get('content', '')[:500],  # Limit length
                    'created_at': review.get('created_at', ''),
                    'source': 'tmdb'  # Mark as TMDB review (for internal use)
                })
            
            print(f"Fetched {len(reviews)} reviews from page 1")
            
            # Fetch additional pages if available
            for page in range(2, total_pages + 1):
                try:
                    page_params = {**params, 'page': page}
                    page_response = requests.get(url, params=page_params, timeout=5)
                    if page_response.status_code == 200:
                        page_data = page_response.json()
                        page_reviews = []
                        for review in page_data.get('results', []):
                            rating = None
                            if review.get('author_details', {}).get('rating'):
                                tmdb_rating = review['author_details']['rating']
                                rating = round((tmdb_rating / 10) * 5)
                            
                            page_reviews.append({
                                'user_name': review.get('author', 'Anonymous'),
                                'user_email': '',
                                'rating': rating or 5,
                                'comment': review.get('content', '')[:500],
                                'created_at': review.get('created_at', ''),
                                'source': 'tmdb'
                            })
                        reviews.extend(page_reviews)
                        print(f"Fetched {len(page_reviews)} reviews from page {page}, total now: {len(reviews)}")
                except Exception as e:
                    print(f"Error fetching TMDB reviews page {page}: {e}")
                    break
            
            print(f"Total TMDB reviews fetched for {imdb_id}: {len(reviews)}")
            return Response({'reviews': reviews})
        
        return Response({'reviews': []})
        
    except Movie.DoesNotExist:
        return Response({'reviews': []})
    except Exception as e:
        print(f"Error fetching TMDB reviews: {e}")
        return Response({'reviews': []})
