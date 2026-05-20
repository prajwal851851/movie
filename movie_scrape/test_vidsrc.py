import requests

def test_vidsrc(imdb_id, media_type='tv'):
    urls = [
        f'https://vidsrc.to/embed/{media_type}/{imdb_id}',
        f'https://vidsrc.me/embed/{media_type}?imdb={imdb_id}'
    ]
    
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }
    
    for url in urls:
        print(f"\n--- Testing: {url} ---")
        try:
            response = requests.get(url, headers=headers, timeout=10)
            print(f"Status: {response.status_code}")
            print(f"Content Length: {len(response.text)}")
            print("Preview (first 500 chars):")
            print(response.text[:500])
            
            unavailable_markers = ["unavailable", "not available", "not found", "at the moment"]
            found = [m for m in unavailable_markers if m in response.text.lower()]
            print(f"Markers found: {found}")
            
        except Exception as e:
            print(f"Error: {e}")

if __name__ == "__main__":
    print("--- TESTING UNAVAILABLE (DARK MOON) ---")
    test_vidsrc("tt1231593", "tv")
    print("\n\n--- TESTING AVAILABLE (INTERSTELLAR) ---")
    test_vidsrc("tt0816692", "movie")
