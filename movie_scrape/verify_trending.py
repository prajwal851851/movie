import os
import django
import json

# Setup Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'movie_scrape.settings')
django.setup()

from streaming.views_home import home_data
from rest_framework.test import APIRequestFactory

def test_home_data_trending():
    factory = APIRequestFactory()
    request = factory.get('/api/home/')
    
    # Use the view directly
    response = home_data(request)
    
    if response.status_code == 200:
        data = response.data
        trending = data.get('trending', [])
        
        print(f"✅ Success! Found {len(trending)} trending items.")
        
        # Check for mix
        movies = [i for i in trending if i.get('content_type') == 'movie']
        series = [i for i in trending if i.get('content_type') == 'series']
        
        print(f"🎬 Movies: {len(movies)}")
        print(f"📺 Series: {len(series)}")
        
        if len(movies) > 0 and len(series) > 0:
            print("✨ Confirmed: Trending section is a mixed mash!")
        else:
            print("⚠️ Warning: Trending section is not mixed. (This might be due to lack of data in the DB)")
            
    else:
        print(f"❌ Error: {response.status_code}")
        print(response.data)

if __name__ == "__main__":
    test_home_data_trending()
