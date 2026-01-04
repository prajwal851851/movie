import os
from django.contrib import admin
from django.urls import path, include
from django.http import JsonResponse
from django.db import connection

def health_check(request):
    db_ok = False
    try:
        connection.ensure_connection()
        db_ok = True
    except Exception as e:
        print(f"DATABASE ERROR: {e}")

    return JsonResponse({
        "status": "online",
        "database": "connected" if db_ok else "failed",
        "environment": "production" if not os.getenv('DEBUG') == 'True' else "development"
    })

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