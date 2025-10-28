# auto_post_daily/publishers/wp_media.py
import requests, imghdr
from urllib.parse import urlparse, quote
import os

CLOUD_NAME = os.environ.get("CLOUDINARY_CLOUD_NAME")

def _cloud_fetch_jpg(u: str) -> str:
    if not (CLOUD_NAME and u and u.startswith("http")):
        return u
    enc = quote(u, safe="")
    return f"https://res.cloudinary.com/{CLOUD_NAME}/image/fetch/f_jpg,q_auto,fl_force_strip/{enc}"

def _detect_mime(data: bytes, fallback="image/jpeg"):
    kind = imghdr.what(None, h=data)
    return {
        "png":"image/png","gif":"image/gif","bmp":"image/bmp",
        "tiff":"image/tiff","jpeg":"image/jpeg","jpg":"image/jpeg"
    }.get(kind or "", fallback)

def upload_media_from_url(wp_url: str, auth, image_url: str, timeout=25) -> int | None:
    if not (wp_url and image_url):
        return None
    try:
        safe_url = _cloud_fetch_jpg(image_url)
        r = requests.get(safe_url, timeout=timeout)
        r.raise_for_status()
        data = r.content
        mime = _detect_mime(data)
        name = (urlparse(safe_url).path.split("/")[-1] or "hero.jpg")
        if "." not in name:
            name += ".jpg"

        media_api = f"{wp_url.rstrip('/')}/wp-json/wp/v2/media"
        files = {"file": (name, data, mime)}
        headers = {"User-Agent": "AutoPoster/1.0 (+WP REST)"}
        rm = requests.post(media_api, headers=headers, files=files, auth=auth, timeout=timeout)
        try:
            rm.raise_for_status()
        except Exception:
            print("[WP] MEDIA UPLOAD ERROR", rm.status_code, rm.text[:500])
            return None
        j = rm.json()
        return j.get("id")
    except Exception as e:
        print("[WP] MEDIA EXCEPTION", e)
        return None