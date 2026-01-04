import os
from django.core.asgi import get_asgi_application
from channels.routing import ProtocolTypeRouter, URLRouter
from watch_party.middleware import TokenAuthMiddlewareStack
import watch_party.routing

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'movie_scrape.settings')

application = ProtocolTypeRouter({
    "http": get_asgi_application(),
    "websocket": TokenAuthMiddlewareStack(
        URLRouter(
            watch_party.routing.websocket_urlpatterns
        )
    ),
})
