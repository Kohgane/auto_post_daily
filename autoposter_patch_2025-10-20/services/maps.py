import os
from urllib.parse import urlencode

def embed_map_iframe(q:str, width=720, height=360, zoom=14):
    api_key = os.environ.get("GOOGLE_MAPS_API_KEY")
    if not api_key or not q:
        return ""
    params = urlencode({"key": api_key, "q": q, "zoom": zoom})
    return f'<iframe width="{width}" height="{height}" style="border:0" loading="lazy" allowfullscreen src="https://www.google.com/maps/embed/v1/search?{params}"></iframe>'
