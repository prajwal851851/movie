# streaming/views_seo.py
"""
SEO-focused views for serving bot-optimized content.
Detects search engine bots and serves pre-rendered HTML with full metadata.
"""

from django.shortcuts import render, get_object_or_404, redirect
from django.http import HttpResponse
from django.views import View
from .models import Movie


def is_bot(user_agent):
    """
    Detect if the request is from a search engine bot.
    Returns True if bot, False if regular user.
    """
    if not user_agent:
        return False
        
    user_agent_lower = user_agent.lower()
    
    # List of known bot user agents
    bots = [
        'googlebot',
        'bingbot',
        'yandex',
        'baiduspider',
        'facebookexternalhit',
        'twitterbot',
        'linkedinbot',
        'slurp',  # Yahoo
        'duckduckbot',
        'applebot',
        'whatsapp',
        'telegrambot',
        'slackbot',
        'discordbot',
        'pinterest',
        # Google's other crawlers
        'google-structured-data-testing-tool',
        'google page speed',
        'lighthouse',
        # Generic indicators
        'crawler',
        'spider',
        'bot',
        'scraper'
    ]
    
    return any(bot in user_agent_lower for bot in bots)


class MovieSEOView(View):
    """
    Serve SEO-optimized HTML for bots, redirect normal users to React app.
    
    Usage:
    - Bot visits /bot/watch/tt0111161 → Gets full HTML with metadata
    - User visits /bot/watch/tt0111161 → Redirects to /watch/tt0111161 (React)
    """
    
    def get(self, request, imdb_id):
        user_agent = request.META.get('HTTP_USER_AGENT', '')
        
        # Check if it's a bot
        if is_bot(user_agent):
            # Serve SEO template
            try:
                movie = get_object_or_404(Movie, imdb_id=imdb_id)
                return render(request, 'movie_seo.html', {
                    'movie': movie
                })
            except Movie.DoesNotExist:
                return HttpResponse(status=404)
        else:
            # Redirect normal users to frontend (React will handle routing)
            return redirect(f'https://streammux.digital/watch/{imdb_id}', permanent=False)
