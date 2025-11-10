import os, requests
from datetime import datetime, timedelta

api_key = os.getenv("SAM_API_KEY")
print("Loaded key?", bool(api_key))

url = "https://api.sam.gov/opportunities/v2/search"
params = {
    "api_key": api_key,
    "limit": 1,
    "offset": 0,
    "postedFrom": (datetime.utcnow() - timedelta(days=14)).strftime("%m/%d/%Y"),
    "postedTo": datetime.utcnow().strftime("%m/%d/%Y"),
}
resp = requests.get(url, params=params, timeout=15)
print(resp.status_code)
print(resp.text[:200])