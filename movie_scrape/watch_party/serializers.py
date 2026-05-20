from rest_framework import serializers
from .models import Room, ChatMessage
from streaming.models import Movie
from streaming.serializers import MovieSerializer

from streaming.serializers import StreamingLinkSerializer

class ChatMessageSerializer(serializers.ModelSerializer):
    user_email = serializers.EmailField(source='user.email', read_only=True)
    
    class Meta:
        model = ChatMessage
        fields = ['id', 'user_email', 'message', 'timestamp']

class MinimalMovieSerializer(serializers.ModelSerializer):
    links = StreamingLinkSerializer(many=True, read_only=True)
    
    class Meta:
        model = Movie
        fields = ['imdb_id', 'title', 'year', 'poster_url', 'content_type', 'links']

class RoomSerializer(serializers.ModelSerializer):
    movie_details = MinimalMovieSerializer(source='movie', read_only=True)
    host_email = serializers.EmailField(source='host.email', read_only=True)
    messages = ChatMessageSerializer(many=True, read_only=True)

    class Meta:
        model = Room
        fields = ['code', 'movie', 'movie_details', 'host', 'host_email', 'is_playing', 'current_time', 'current_season', 'current_episode', 'messages', 'created_at']
        read_only_fields = ['code', 'host', 'is_playing', 'current_time', 'current_season', 'current_episode']

