from rest_framework.decorators import api_view, permission_classes, authentication_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from django.core.cache import cache
from .models import Movie
from .serializers import MovieListSerializer
import random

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
    
    # Fetch all data in parallel using select_related and prefetch_related for optimization
    try:
        # Hero Movies - Popular recent movies with posters
        hero_movies = Movie.objects.filter(
            content_type='movie',
            poster_url__isnull=False,
            year__gte=2020
        ).order_by('-popularity')[:20]
        
        # Shuffle for variety
        hero_list = list(hero_movies)
        random.shuffle(hero_list)
        hero_data = MovieListSerializer(hero_list[:10], many=True).data
        
        # New Releases - 2025 Movies and TV Shows mixed (randomized for variety)
        new_movies = list(Movie.objects.filter(
            content_type='movie',
            year=2025,
            poster_url__isnull=False
        ).order_by('-popularity')[:30])  # Fetch 30, show random 10
        
        new_series = list(Movie.objects.filter(
            content_type='series',
            year=2025,
            poster_url__isnull=False
        ).order_by('-popularity')[:30])  # Fetch 30, show random 10
        
        # Randomly select 5 from each and mix
        random.shuffle(new_movies)
        random.shuffle(new_series)
        new_releases_list = new_movies[:5] + new_series[:5]
        random.shuffle(new_releases_list)
        new_releases_data = MovieListSerializer(new_releases_list, many=True).data
        
        # Popular TV Series
        popular_series = Movie.objects.filter(
            content_type='series',
            poster_url__isnull=False
        ).order_by('-popularity')[:20]
        popular_series_data = MovieListSerializer(popular_series, many=True).data
        
        # Animation Content - Anime and Animated TV Shows only (randomized)
        animation_pool = list(Movie.objects.filter(
            content_type='series',  # Only TV shows
            genre_list__icontains='Animation',
            poster_url__isnull=False
        ).order_by('-popularity')[:50])  # Fetch 50, show random 20
        
        random.shuffle(animation_pool)
        animation = animation_pool[:20]
        animation_data = MovieListSerializer(animation, many=True).data
        
        # Trending Content - Mix of Movies and TV Shows (2020+)
        trending_movies = list(Movie.objects.filter(
            content_type='movie',
            poster_url__isnull=False,
            year__gte=2020
        ).order_by('-popularity')[:15])
        
        trending_shows = list(Movie.objects.filter(
            content_type='series',
            poster_url__isnull=False,
            year__gte=2020
        ).order_by('-popularity')[:15])
        
        # Equally mix them
        trending_list = []
        for i in range(max(len(trending_movies), len(trending_shows))):
            if i < len(trending_movies):
                trending_list.append(trending_movies[i])
            if i < len(trending_shows):
                trending_list.append(trending_shows[i])
        
        # Take first 20 for the carousel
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
