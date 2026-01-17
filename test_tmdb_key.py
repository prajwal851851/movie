import requests
import os
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("TMDB_API_KEY")
print(f"Testing API Key: {api_key}")

imdb_id = "tt1183445"
url = f"https://api.themoviedb.org/3/find/{imdb_id}"
params = {
    "api_key": api_key,
    "external_source": "imdb_id"
}

try:
    response = requests.get(url, params=params)
    print(f"Status Code: {response.status_code}")
    if response.status_code == 200:
        print("Success! TMDB API key is valid.")
        print(response.json())
    else:
        print(f"Failure. Response: {response.text}")
except Exception as e:
    print(f"Error: {e}")
