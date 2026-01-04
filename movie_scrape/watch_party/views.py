from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from .models import Room, ChatMessage
from .serializers import RoomSerializer, ChatMessageSerializer
from streaming.models import Movie

class RoomViewSet(viewsets.ModelViewSet):
    serializer_class = RoomSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = 'code'

    def get_queryset(self):
        return Room.objects.all()

    def perform_create(self, serializer):
        movie_id = self.request.data.get('movie')
        movie = Movie.objects.get(imdb_id=movie_id)
        serializer.save(host=self.request.user, movie=movie)

    @action(detail=True, methods=['get'])
    def join(self, request, code=None):
        room = self.get_object()
        serializer = self.get_serializer(room)
        return Response(serializer.data)
