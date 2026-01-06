from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from .models import Room, ChatMessage
from .serializers import RoomSerializer, ChatMessageSerializer
from streaming.models import Movie

from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt

@method_decorator(csrf_exempt, name='dispatch')
class RoomViewSet(viewsets.ModelViewSet):
    serializer_class = RoomSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = 'code'

    def get_queryset(self):
        return Room.objects.all()

    def perform_create(self, serializer):
        # Movie is already validated and in serializer.validated_data since it's a field in the serializer
        # and imdb_id is the primary key of the Movie model.
        serializer.save(host=self.request.user)

    @action(detail=True, methods=['get'])
    def join(self, request, code=None):
        room = self.get_object()
        serializer = self.get_serializer(room)
        return Response(serializer.data)
