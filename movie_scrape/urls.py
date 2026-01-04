from django.contrib import admin
from django.urls import path, include
from django.http import JsonResponse

def health_check(request):
    return JsonResponse({"status": "healthy", "message": "StreamFlix Backend is Live", "database": "Supabase PostgreSQL"})

urlpatterns = [
    path('admin/', admin.site.urls),
    
    # Root API info / Health Check
    path('', health_check, name='health_check'),
    
    # Include all streaming URLs (API + player proxy)
    path('', include('streaming.urls')),
    
    # Auth API
    path('api/auth/', include('users.urls')),

    # Recommendations API
    path('api/', include('recommendations.urls')),
    
    # ChatBot API
    path('api/chatbot/', include('chatbot.urls')),
]