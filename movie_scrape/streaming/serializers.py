# streaming/serializers.py
from rest_framework import serializers
from .models import Movie, StreamingLink, UserWatchlist, UserFavorite, WatchHistory, Review, MovieInteraction

class StreamingLinkSerializer(serializers.ModelSerializer):
    needs_proxy = serializers.SerializerMethodField()
    proxy_url = serializers.SerializerMethodField()

    class Meta:
        model = StreamingLink
        fields = ['id', 'stream_url', 'server_name', 'quality', 'language', 'is_active', 'last_checked', 'needs_proxy', 'proxy_url']

    def get_needs_proxy(self, obj):
        PROXY_DOMAINS = [
            'vidsrc.to', 'vidsrc.pro', 'vidsrc.su', 'vidsrc.xyz', 'vidsrc.pm', 'vidsrc.cc',
            'vsembed.su', 'vsembed.ru',
            'vidplay.to', 'smashystream.com', 'superembed.stream', '2embed.cc', 'autoembed.cc', 'multiembed.mov'
        ]
        url = obj.stream_url.lower()
        return any(domain in url for domain in PROXY_DOMAINS)

    def get_proxy_url(self, obj):
        if self.get_needs_proxy(obj):
            return f"/player/{obj.movie.imdb_id}/{obj.id}/"
        return None

class ReviewSerializer(serializers.ModelSerializer):
    user_email = serializers.EmailField(source='user.email', read_only=True)
    user_name = serializers.SerializerMethodField()

    class Meta:
        model = Review
        fields = ['id', 'movie', 'user', 'user_email', 'user_name', 'rating', 'comment', 'created_at', 'updated_at']
        read_only_fields = ['user']

    def get_user_name(self, obj):
        try:
            name = obj.user.get_full_name()
            if name:
                return name
            return obj.user.email.split('@')[0]
        except:
            return "Anonymous"

class MovieInteractionSerializer(serializers.ModelSerializer):
    class Meta:
        model = MovieInteraction
        fields = ['id', 'movie', 'user', 'interaction_type', 'created_at']
        read_only_fields = ['user']

class MovieListSerializer(serializers.ModelSerializer):
    # Lightweight serializer for list views (Home, Trending, Discover)
    # Uses cached fields from database for instant performance
    # CRITICAL: Synopsis removed to reduce egress (500KB → 5KB per movie!)
    # Synopsis only loaded on movie detail page where it's actually needed
    # PHASE 2: Send only poster filename instead of full URL (saves 130 bytes per movie)
    poster = serializers.SerializerMethodField()  # Optimized poster field
    likes_count = serializers.IntegerField(source='cached_likes_count', read_only=True)
    dislikes_count = serializers.IntegerField(source='cached_dislikes_count', read_only=True)
    average_rating = serializers.FloatField(source='cached_average_rating', read_only=True)
    
    def get_poster(self, obj):
        """
        Extract only image filename from poster_url to reduce payload size.
        Frontend constructs full URL: https://image.tmdb.org/t/p/w500/{filename}
        Saves ~130 bytes per movie!
        
        IMPORTANT: Only optimize TMDB URLs. Keep YouTube/custom URLs intact (Nepali movies).
        """
        if obj.poster_url:
            # Check if it's a TMDB URL (those we can optimize)
            if 'image.tmdb.org' in obj.poster_url:
                return obj.poster_url.split('/')[-1] if '/' in obj.poster_url else obj.poster_url
            # For non-TMDB URLs (YouTube, custom), keep full URL
            return obj.poster_url
        return None
    
    class Meta:
        model = Movie
        fields = [
            'imdb_id', 'title', 'year', 
            # 'synopsis',  # ❌ REMOVED in Phase 1! Was causing 500KB per movie
            # 'poster_url',  # ❌ REMOVED in Phase 2! Sending 'poster' (filename only) instead
            'poster',  # ✅ Phase 2: Just filename, frontend constructs full URL 
            'content_type', 'is_kids', 'likes_count', 'dislikes_count', 'average_rating', 'imdb_rating'
        ]

class MovieSerializer(serializers.ModelSerializer):
    # Full serializer for detail views (Watch Page)
    # Reviews removed for lazy loading - fetch via /reviews/?movie={imdb_id}
    links = StreamingLinkSerializer(many=True, read_only=True)
    
    # Phase 2 optimization: Also send poster filename for detail views
    poster = serializers.SerializerMethodField()
    
    # These are read from cached database fields for instant performance
    average_rating = serializers.FloatField(source='cached_average_rating', read_only=True)
    likes_count = serializers.IntegerField(source='cached_likes_count', read_only=True)
    dislikes_count = serializers.IntegerField(source='cached_dislikes_count', read_only=True)
    tmdb_id = serializers.SerializerMethodField()

    
    def get_poster(self, obj):
        """
        Extract only image filename from poster_url.
        Same as MovieListSerializer for consistency.
        
        IMPORTANT: Only optimize TMDB URLs. Keep YouTube/custom URLs intact.
        """
        if obj.poster_url:
            # Check if it's a TMDB URL (those we can optimize)
            if 'image.tmdb.org' in obj.poster_url:
                return obj.poster_url.split('/')[-1] if '/' in obj.poster_url else obj.poster_url
            # For non-TMDB URLs (YouTube, custom), keep full URL  
            return obj.poster_url
        return None
    
    def get_tmdb_id(self, obj):
        if obj.source_url:
            import re
            match = re.search(r'/(movie|tv)/(\d+)', obj.source_url)
            if match:
                return match.group(2)
        return None

    class Meta:
        model = Movie
        fields = [
            'imdb_id', 'tmdb_id', 'title', 'year', 'synopsis', 
            'poster_url',  # Keep for backwards compatibility with watch page
            'poster',  # Optimized: filename only for consistency 
            'source_url', 'source_site', 'content_type', 'metadata', 
            'links', 'average_rating', 'likes_count', 'dislikes_count',
            'is_kids', 'imdb_rating'
        ]

class UserWatchlistSerializer(serializers.ModelSerializer):
    movie_details = MovieListSerializer(source='movie', read_only=True)
    
    class Meta:
        model = UserWatchlist
        fields = ['id', 'movie', 'movie_details', 'added_at']

class UserFavoriteSerializer(serializers.ModelSerializer):
    movie_details = MovieListSerializer(source='movie', read_only=True)

    class Meta:
        model = UserFavorite
        fields = ['id', 'movie', 'movie_details', 'added_at']

class WatchHistorySerializer(serializers.ModelSerializer):
    movie_details = MovieListSerializer(source='movie', read_only=True)

    class Meta:
        model = WatchHistory
        fields = ['id', 'movie', 'movie_details', 'progress', 'current_time', 'season', 'episode', 'last_watched']
