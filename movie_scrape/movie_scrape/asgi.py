import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'movie_scrape.settings')

# Initialize Django BEFORE importing anything that uses models
django.setup()

from django.core.asgi import get_asgi_application
from channels.routing import ProtocolTypeRouter, URLRouter
from watch_party.middleware import TokenAuthMiddlewareStack
import watch_party.routing

# Get the Django ASGI application early to ensure AppRegistry is populated
django_asgi_app = get_asgi_application()

application = ProtocolTypeRouter({
    "http": django_asgi_app,
    "websocket": TokenAuthMiddlewareStack(
        URLRouter(
            watch_party.routing.websocket_urlpatterns
        )
    ),
})
