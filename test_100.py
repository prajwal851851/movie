import requests
import json
import os
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("TASTEDIVE_API_KEY")
query = "show:The Good Doctor,show:The Resident"
url = "https://tastedive.com/api/similar"

params = {
    "q": query,
    "type": "show",
    "k": api_key,
    "limit": 40,
    "info": 1
}

print(f"Testing URL: {url}")
print(f"Params: {params}")

try:
    response = requests.get(url, params=params, timeout=15)
    print(f"Status: {response.status_code}")
    data = response.json()
    
    sim_key = 'Similar' if 'Similar' in data else 'similar'
    res_key = 'Results' if 'Results' in data.get(sim_key, {}) else 'results'
    results = data.get(sim_key, {}).get(res_key, [])
    
    print(f"Results Found: {len(results)}")
    if results:
        print(f"First result: {results[0].get('Name') or results[0].get('name')}")
except Exception as e:
    print(f"Error: {e}")
