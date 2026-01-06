import requests
import time
import sys

base_url = "http://localhost:8001/api/movies/"
search_query = "batman"

def benchmark_search():
    print(f"Benchmarking search for: '{search_query}'")
    
    # 1. Test as suggestion (limit=6)
    start_time = time.time()
    try:
        response = requests.get(f"{base_url}?search={search_query}&limit=6", timeout=60)
        end_time = time.time()
        if response.status_code == 200:
            count = len(response.json().get('results', []))
            print(f"SUCCESS Suggestion (limit=6): {end_time - start_time:.2f}s (Results: {count})")
        else:
            print(f"FAILED Suggestion: {response.status_code}")
    except Exception as e:
        print(f"ERROR Suggestion: {e}")

    # 2. Test as full list (no limit or limit=20)
    start_time = time.time()
    try:
        response = requests.get(f"{base_url}?search={search_query}&limit=20", timeout=60)
        end_time = time.time()
        if response.status_code == 200:
            count = len(response.json().get('results', []))
            print(f"SUCCESS Full List (limit=20): {end_time - start_time:.2f}s (Results: {count})")
        else:
            print(f"FAILED Full List: {response.status_code}")
    except Exception as e:
        print(f"ERROR Full List: {e}")

if __name__ == "__main__":
    benchmark_search()
