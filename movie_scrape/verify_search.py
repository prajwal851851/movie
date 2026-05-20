import requests
import json

def test_search(query):
    print(f"\nTesting search for: '{query}'")
    url = f"http://localhost:8001/api/movies/?search={query}&ordering=relevance&simple=true"
    try:
        response = requests.get(url)
        data = response.json()
        results = data.get('results', [])
        print(f"Total results: {data.get('count', 0)}")
        print(f"Showing top {len(results)} results:")
        for i, movie in enumerate(results):
            print(f"{i+1}. {movie['title']} ({movie['year']}) - TV: {movie['content_type'] == 'series'}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test_search("spider")
    test_search("the batman")
