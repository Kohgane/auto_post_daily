import os, random, requests

def pick_random_by_keyword(keyword="nonfiction"):
    api_key = os.environ.get("GOOGLE_BOOKS_API_KEY")
    params = {"q": keyword, "maxResults": 20}
    if api_key:
        params["key"] = api_key
    r = requests.get("https://www.googleapis.com/books/v1/volumes", params=params)
    r.raise_for_status()
    items = r.json().get("items", [])
    return random.choice(items) if items else None
