# movie_scrape/urls.py
from django.contrib import admin
from django.urls import path, include
from django.views.generic import TemplateView

urlpatterns = [
    path('admin/', admin.site.urls),
    
    # Main app - React StreamFlix UI
    path('', TemplateView.as_view(template_name='index.html'), name='home'),
    
    # Include all streaming URLs (API + player proxy)
    path('', include('streaming.urls')),
    
    # Auth API
    path('api/auth/', include('users.urls')),

    # Recommendations API
    path('api/', include('recommendations.urls')),
    
    # ChatBot API
    path('api/chatbot/', include('chatbot.urls')),
]