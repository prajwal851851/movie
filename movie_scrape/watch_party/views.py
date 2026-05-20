from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from .models import Room, ChatMessage
from .serializers import RoomSerializer, ChatMessageSerializer
from streaming.models import Movie

from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
import logging

logger = logging.getLogger(__name__)

@method_decorator(csrf_exempt, name='dispatch')
class RoomViewSet(viewsets.ModelViewSet):
    serializer_class = RoomSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = 'code'

    def get_queryset(self):
        return Room.objects.all()

    def create(self, request, *args, **kwargs):
        """Override create to add detailed error logging"""
        try:
            logger.info(f"Creating watch party room. User: {request.user.email}, Data: {request.data}")
            return super().create(request, *args, **kwargs)
        except Exception as e:
            logger.error(f"WATCH PARTY CREATE ERROR: {str(e)}", exc_info=True)
            return Response(
                {"error": f"Failed to create room: {str(e)}"}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    def perform_create(self, serializer):
        try:
            # Movie is already validated and in serializer.validated_data since it's a field in the serializer
            # and imdb_id is the primary key of the Movie model.
            logger.info(f"Performing create with validated data: {serializer.validated_data}")
            serializer.save(host=self.request.user)
            logger.info(f"Room created successfully: {serializer.instance.code}")
        except Exception as e:
            logger.error(f"PERFORM_CREATE ERROR: {str(e)}", exc_info=True)
            raise

    @action(detail=True, methods=['get'])
    def join(self, request, code=None):
        room = self.get_object()
        serializer = self.get_serializer(room)
        return Response(serializer.data)
