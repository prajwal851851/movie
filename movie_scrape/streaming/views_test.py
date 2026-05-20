from django.http import HttpResponse
from django.views import View

class TestView(View):
    """Simple test view to verify routing works"""
    
    def get(self, request):
        return HttpResponse("TEST OK - Routing works!", content_type="text/plain")
