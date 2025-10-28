# auto_post_daily/publishers/wp_media.py
import requests, io
from urllib.parse import urlparse

def upload_media_from_url(wp_url: str, auth, image_url: str, timeout=25) -> int | None:
    if not (wp_url and image_url): 
        return None
    try:
        r = requests.get(image_url, timeout=timeout)
        r.raise_for_status()
        data = r.content
        name = urlparse(image_url).path.split("/")[-1] or "hero.jpg"
        media_api = f"{wp_url.rstrip('/')}/wp-json/wp/v2/media"
        headers = {
            "Content-Disposition": f'attachment; filename="{name}"',
            "Content-Type": "image/jpeg",
        }
        rm = requests.post(media_api, headers=headers, data=data, auth=auth, timeout=timeout)
        rm.raise_for_status()
        j = rm.json()
        return j.get("id")
    except Exception:
        return None