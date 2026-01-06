from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
import datetime

@csrf_exempt
@require_http_methods(["GET", "HEAD"])
def health_check(request):
    """
    Lightweight health check endpoint for uptime monitoring.
    Returns 200 OK to prevent Render from spinning down the server.
    """
    return JsonResponse({
        'status': 'ok',
        'timestamp': datetime.datetime.now().isoformat()
    }, status=200)
