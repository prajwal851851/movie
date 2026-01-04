from rest_framework import serializers
from .models import Room, ChatMessage
from streaming.serializers import MovieSerializer

class ChatMessageSerializer(serializers.ModelSerializer):
    user_email = serializers.EmailField(source='user.email', read_only=True)
    
    class Meta:
        model = ChatMessage
        fields = ['id', 'user_email', 'message', 'timestamp']

class RoomSerializer(serializers.ModelSerializer):
    movie_details = MovieSerializer(source='movie', read_only=True)
    host_email = serializers.EmailField(source='host.email', read_only=True)
    messages = ChatMessageSerializer(many=True, read_only=True)

    class Meta:
        model = Room
        fields = ['code', 'movie', 'movie_details', 'host', 'host_email', 'is_playing', 'current_time', 'current_season', 'current_episode', 'messages', 'created_at']
        read_only_fields = ['code', 'host', 'is_playing', 'current_time', 'current_season', 'current_episode']
