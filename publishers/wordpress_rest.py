# -*- coding: utf-8 -*-
import base64
import json
import requests
from urllib.parse import urlparse
from io import BytesIO

def _auth_headers(username: str, app_password: str) -> dict:
    auth = base64.b64encode(f"{username}:{app_password}".encode("utf-8")).decode("ascii")
    return {
        "Authorization": f"Basic {auth}",
        "Accept": "application/json",
        "User-Agent": "auto_post_daily/wordpress_rest",
    }

def _upload_media_from_url(site_url: str, username: str, app_password: str, image_url: str) -> int | None:
    if not image_url:
        return None
    try:
        r = requests.get(image_url, timeout=20)
        r.raise_for_status()
        data = r.content
        name = urlparse(image_url).path.split("/")[-1] or "image.jpg"

        media_api = site_url.rstrip("/") + "/wp-json/wp/v2/media"
        headers = _auth_headers(username, app_password)
        headers.update({
            "Content-Disposition": f'attachment; filename="{name}"',
            "Content-Type": "image/jpeg",  # best-effort
        })
        r2 = requests.post(media_api, headers=headers, data=data, timeout=30)
        r2.raise_for_status()
        return (r2.json() or {}).get("id")
    except Exception:
        return None

def publish(site_url: str,
            username: str,
            app_password: str,
            title: str,
            content_html: str,
            status: str = "publish",
            hero_image_url: str | None = None):
    """
    WordPress REST v2 /posts
    - hero_image_url가 있으면 미디어 업로드 후 featured_media 지정
    """
    if not site_url:
        raise ValueError("site_url is empty")
    if not username or not app_password:
        raise ValueError("wordpress credentials missing")

    headers = _auth_headers(username, app_password)
    api = site_url.rstrip("/") + "/wp-json/wp/v2/posts"

    featured_media_id = None
    if hero_image_url:
        featured_media_id = _upload_media_from_url(site_url, username, app_password, hero_image_url)

    payload = {
        "title": title or "",
        "content": content_html or "",
        "status": status or "draft",
    }
    if featured_media_id:
        payload["featured_media"] = featured_media_id

    r = requests.post(api, headers={**headers, "Content-Type": "application/json"}, data=json.dumps(payload), timeout=30)
    r.raise_for_status()
    return r.json()