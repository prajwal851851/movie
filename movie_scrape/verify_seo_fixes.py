import requests
import sys

BASE_URL = "http://localhost:8000" if len(sys.argv) < 2 else sys.argv[1]

def test_homepage():
    print(f"Testing homepage: {BASE_URL}")
    try:
        response = requests.get(BASE_URL)
        print(f"Status: {response.status_code}")
        print(f"Content-Type: {response.headers.get('Content-Type')}")
        if "json" in response.headers.get('Content-Type', '').lower():
            print("❌ FAIL: Homepage still returns JSON!")
        else:
            print("✅ PASS: Homepage returns non-JSON (likely HTML)")
    except Exception as e:
        print(f"Error testing homepage: {e}")

def test_watch_page_as_user():
    url = f"{BASE_URL}/watch/tt4633694"
    print(f"\nTesting watch page as regular user: {url}")
    try:
        response = requests.get(url)
        print(f"Status: {response.status_code}")
        # Regular user should get SPA (index.html)
        if "StreamMux" in response.text and ("id=\"root\"" in response.text or "id='root'" in response.text):
            print("✅ PASS: Regular user receives SPA HTML")
        else:
            print("⚠️ NOTE: Could not verify SPA root (maybe index.html structure differs?)")
    except Exception as e:
        print(f"Error testing user watch page: {e}")

def test_watch_page_as_bot():
    url = f"{BASE_URL}/watch/tt4633694"
    print(f"\nTesting watch page as Googlebot: {url}")
    headers = {
        'User-Agent': 'Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)'
    }
    try:
        response = requests.get(url, headers=headers)
        print(f"Status: {response.status_code}")
        
        if "VideoObject" in response.text:
            print("✅ PASS: Googlebot receives SSR HTML with VideoObject schema")
        else:
            print("❌ FAIL: Googlebot did NOT receive SSR metadata")
    except Exception as e:
        print(f"Error testing bot watch page: {e}")

if __name__ == "__main__":
    test_homepage()
    test_watch_page_as_user()
    test_watch_page_as_bot()
