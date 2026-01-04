from django.contrib import admin
from .models import Room, ChatMessage

@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    list_display = ('code', 'movie', 'host', 'is_playing', 'current_time', 'created_at')
    list_filter = ('is_playing', 'created_at')
    search_fields = ('code', 'movie__title', 'host__email')
    ordering = ('-created_at',)

@admin.register(ChatMessage)
class ChatMessageAdmin(admin.ModelAdmin):
    list_display = ('user', 'room', 'message', 'timestamp')
    list_filter = ('timestamp',)
    search_fields = ('user__email', 'message')