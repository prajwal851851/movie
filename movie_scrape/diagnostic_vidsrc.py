import requests
import json

urls = [
    "https://vidsrc.me/embed/movie?imdb=tt0025263",
    "https://vidsrc.to/embed/movie/tt0025263"
]

headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
}

for url in urls:
    print(f"\n--- Testing {url} ---")
    try:
        # Simulate Referer
        headers['Referer'] = url
        response = requests.get(url, headers=headers, timeout=10)
        print(f"Status: {response.status_code}")
        print(f"Content length: {len(response.text)}")
        print(f"Snippet: {response.text[:200]}...")
        if "unavailable" in response.text.lower():
            print("Detected: UNAVAILABLE")
        if "bot" in response.text.lower() or "challenge" in response.text.lower():
            print("Detected: BOT/CHALLENGE")
    except Exception as e:
        print(f"Failed: {e}")
