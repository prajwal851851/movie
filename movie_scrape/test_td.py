import requests
import json
import os
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("TASTEDIVE_API_KEY")
query = "show:The Good Doctor"
url = "https://tastedive.com/api/similar"

params = {
    "q": query,
    "type": "show",
    "k": api_key,
    "limit": 20,
    "info": 1,
    "verbose": 1
}

print(f"Testing URL: {url}")
print(f"Params: {params}")

try:
    response = requests.get(url, params=params, timeout=10)
    print(f"Status: {response.status_code}")
    data = response.json()
    print(f"Response: {json.dumps(data, indent=2)}")
except Exception as e:
    print(f"Error: {e}")
