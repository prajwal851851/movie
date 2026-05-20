import requests
import time
from collections import Counter

def verify_api_quality():
    base_url = "http://127.0.0.1:8001/api"
    current_year = 2025 # Strictly capping at 2025
    
    endpoints = [
        "/home/",
        "/recs/suggested/",
        "/recs/discover/?mode=trending",
        "/recs/discover/?mode=kids"
    ]
    
    for ep in endpoints:
        print(f"\n--- Checking {ep} ---")
        start_time = time.time()
        try:
            r = requests.get(base_url + ep)
            duration = time.time() - start_time
            print(f"Time taken: {duration:.3f}s")
            
            if r.status_code == 200:
                data = r.json()
                items = []
                if isinstance(data, dict):
                    for k, v in data.items():
                        if isinstance(v, list):
                            years = [i.get('year') for i in v if i.get('year')]
                            counts = Counter(years)
                            print(f"  Section '{k}': {dict(counts)}")
                            items.extend(v)
                else:
                    items = data
                    years = [i.get('year') for i in items if i.get('year')]
                    counts = Counter(years)
                    print(f"  Distribution: {dict(counts)}")
                
                print(f"Total Items: {len(items)}")
                
                # Check for year violations
                future_items = [i for i in items if i.get('year') and i.get('year') > current_year]
                missing_posters = [i for i in items if not i.get('poster_url')]
                
                if future_items:
                    print(f"❌ ERROR: {len(future_items)} items found with year > {current_year}")
                    for i in future_items[:3]: print(f"  - {i.get('title')} ({i.get('year')})")
                else:
                    print(f"✅ Relevancy: All items are <= {current_year}")
                
                if missing_posters:
                    print(f"❌ ERROR: {len(missing_posters)} items missing posters")
                else:
                    print(f"✅ Quality: All items have posters.")
                    
            else:
                print(f"❌ ERROR: Status {r.status_code}")
        except Exception as e:
            print(f"❌ ERROR: {e}")

if __name__ == "__main__":
    verify_api_quality()
