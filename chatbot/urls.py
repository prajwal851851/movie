from django.urls import path
from .views import ChatBotView

urlpatterns = [
    path('query/', ChatBotView.as_view(), name='chatbot-query'),
]
