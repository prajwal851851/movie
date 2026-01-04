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
            'luluvdo.com', 'dood', 'mixdrop', 'upstream', 
            'myvidplay.com', 'vidplay', 'vidsrc', 'vidcloud'
        ]
        url = obj.stream_url.lower()
        return any(domain in url for domain in PROXY_DOMAINS)

    def get_proxy_url(self, obj):
        if self.get_needs_proxy(obj):
            return f"/player/{obj.movie.imdb_id}/{obj.id}/"
        return None

class ReviewSerializer(serializers.ModelSerializer):
    user_email = serializers.EmailField(source='user.email', read_only=True)
    user_name = serializers.CharField(source='user.get_full_name', read_only=True)

    class Meta:
        model = Review
        fields = ['id', 'movie', 'user', 'user_email', 'user_name', 'rating', 'comment', 'created_at', 'updated_at']
        read_only_fields = ['user']

class MovieInteractionSerializer(serializers.ModelSerializer):
    class Meta:
        model = MovieInteraction
        fields = ['id', 'movie', 'user', 'interaction_type', 'created_at']
        read_only_fields = ['user']

class MovieSerializer(serializers.ModelSerializer):
    # Show all related streaming links
    links = StreamingLinkSerializer(many=True, read_only=True)
    reviews = ReviewSerializer(many=True, read_only=True)
    average_rating = serializers.SerializerMethodField()
    likes_count = serializers.SerializerMethodField()
    dislikes_count = serializers.SerializerMethodField()

    class Meta:
        model = Movie
        fields = [
            'imdb_id', 'title', 'year', 'synopsis', 'poster_url', 
            'source_url', 'source_site', 'content_type', 'metadata', 
            'links', 'reviews', 'average_rating', 'likes_count', 'dislikes_count',
            'is_kids'
        ]

    def get_average_rating(self, obj):
        reviews = obj.reviews.all()
        if not reviews:
            return 0
        return sum(r.rating for r in reviews) / len(reviews)

    def get_likes_count(self, obj):
        return obj.interactions.filter(interaction_type='like').count()

    def get_dislikes_count(self, obj):
        return obj.interactions.filter(interaction_type='dislike').count()

class UserWatchlistSerializer(serializers.ModelSerializer):
    movie_details = MovieSerializer(source='movie', read_only=True)
    
    class Meta:
        model = UserWatchlist
        fields = ['id', 'movie', 'movie_details', 'added_at']

class UserFavoriteSerializer(serializers.ModelSerializer):
    movie_details = MovieSerializer(source='movie', read_only=True)

    class Meta:
        model = UserFavorite
        fields = ['id', 'movie', 'movie_details', 'added_at']

class WatchHistorySerializer(serializers.ModelSerializer):
    movie_details = MovieSerializer(source='movie', read_only=True)

    class Meta:
        model = WatchHistory
        fields = ['id', 'movie', 'movie_details', 'progress', 'current_time', 'season', 'episode', 'last_watched']
