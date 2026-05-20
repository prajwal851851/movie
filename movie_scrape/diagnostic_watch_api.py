import requests
import json

# Try a known movie ID from the logs: tt0025263 (Hollywood Party)
imdb_id = "tt0025263"
url = f"https://movie-backend-g3sn.onrender.com/api/watch/{imdb_id}/"

print(f"Testing URL: {url}")
try:
    response = requests.get(url, timeout=10)
    print(f"Status Code: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print("\nMovie Data Summary:")
        print(f"Title: {data.get('title')}")
        print(f"Links count: {len(data.get('links', []))}")
        
        for i, link in enumerate(data.get('links', [])):
            print(f"\nLink {i+1}:")
            print(f"  ID: {link.get('id')}")
            print(f"  Server: {link.get('server_name')}")
            print(f"  Active: {link.get('is_active')} (Type: {type(link.get('is_active'))})")
            print(f"  URL: {link.get('stream_url')[:50]}...")
            print(f"  Link ID (Manual): {link.get('link_id')}")
    else:
        print(f"Error: {response.text}")
except Exception as e:
    print(f"Request failed: {e}")
