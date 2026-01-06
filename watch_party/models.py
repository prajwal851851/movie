from django.db import models
from django.conf import settings
from streaming.models import Movie
import uuid

class Room(models.Model):
    code = models.CharField(max_length=10, unique=True, default=None)
    movie = models.ForeignKey(Movie, on_delete=models.CASCADE, related_name='watch_party_rooms')
    host = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='hosted_rooms')
    
    # State
    is_playing = models.BooleanField(default=False)
    current_time = models.FloatField(default=0.0)
    current_season = models.IntegerField(default=1)
    current_episode = models.IntegerField(default=1)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if not self.code:
            # Generate a 6-character code and ensure it's unique
            while True:
                new_code = uuid.uuid4().hex[:6].upper()
                if not Room.objects.filter(code=new_code).exists():
                    self.code = new_code
                    break
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Room {self.code} - {self.movie.title}"

class ChatMessage(models.Model):
    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name='messages')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    message = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.email} in {self.room.code}: {self.message[:20]}"
