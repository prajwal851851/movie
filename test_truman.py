import requests
import json
import time

def test_watch_endpoint(imdb_id):
    url = f"http://127.0.0.1:8001/api/watch/{imdb_id}/"
    print(f"Testing endpoint: {url}")
    try:
        start_time = time.time()
        response = requests.get(url)
        end_time = time.time()
        print(f"Status Code: {response.status_code}")
        print(f"Response Time: {end_time - start_time:.4f}s")
        
        if response.status_code == 200:
            data = response.json()
            print(f"Movie Title: {data.get('title')}")
            links = data.get('links', [])
            print(f"Total Links: {len(links)}")
            
            # Check for metadata
            metadata = data.get('metadata')
            synopsis = data.get('synopsis')
            print(f"Has Synopsis: {bool(synopsis)}")
            if synopsis:
                print(f"Synopsis Length: {len(synopsis)}")
        else:
            print(f"Error: {response.text}")
    except Exception as e:
        print(f"Exception: {e}")

if __name__ == "__main__":
    # The Truman Show (1998)
    test_watch_endpoint("tt0120382")
    # A New Movie (e.g. tt15239678 - Dune Part Two)
    # test_watch_endpoint("tt15239678")
