import os
import random

import requests

TMDB_API = "https://api.themoviedb.org/3"


def pick_from_list():
    api_key = os.environ.get("TMDB_API_KEY")
    list_id = os.environ.get("TMDB_LIST_ID")
    if not api_key or not list_id:
        return None
    url = f"{TMDB_API}/list/{list_id}"
    r = requests.get(url, params={"api_key": api_key, "language": "en-US"})
    r.raise_for_status()
    results = r.json().get("items", [])
    if not results:
        return None
    return random.choice(results)
