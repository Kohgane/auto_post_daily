# -*- coding: utf-8 -*-
"""
WordPress REST helper: upload media and publish/update post with featured_media.
Requires WP_APP_PASSWORD (application password) for the user.
"""
import base64
import mimetypes
from urllib.parse import urljoin
import requests

def _basic_auth_header(user: str, app_password: str) -> dict:
    token = base64.b64encode(f"{user}:{app_password}".encode()).decode()
    return {"Authorization": f"Basic {token}"}

def upload_media_and_get_id(wp_site: str, wp_user: str, wp_app: str, image_url: str, timeout: int = 30) -> int | None:
    try:
        if not (wp_site and wp_user and wp_app and image_url):
            return None
        r = requests.get(image_url, timeout=15)
        r.raise_for_status()
        content = r.content
        filename = image_url.split("/")[-1].split("?")[0][:60] or "image.jpg"
        mime_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        headers = _basic_auth_header(wp_user, wp_app)
        headers.update({
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Type": mime_type
        })
        media_url = urljoin(wp_site.rstrip("/"), "/wp-json/wp/v2/media")
        res = requests.post(media_url, headers=headers, data=content, timeout=timeout)
        res.raise_for_status()
        j = res.json()
        return j.get("id")
    except Exception as e:
        print(f"[WP media upload error] {e}")
        return None

def publish(wp_site: str, wp_user: str, wp_app: str, title: str, html: str, status: str = "publish", hero_image_url: str | None = None) -> dict:
    try:
        headers = _basic_auth_header(wp_user, wp_app)
        post_payload = {"title": title, "content": html, "status": status}
        if hero_image_url:
            media_id = upload_media_and_get_id(wp_site, wp_user, wp_app, hero_image_url)
            if media_id:
                post_payload["featured_media"] = media_id
        post_url = urljoin(wp_site.rstrip("/"), "/wp-json/wp/v2/posts")
        resp = requests.post(post_url, headers=headers, json=post_payload, timeout=30)
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        print(f"[WP publish error] {e}")
        return {}

def update_post(wp_site: str, wp_user: str, wp_app: str, post_id: int, title: str | None, html: str | None) -> dict:
    try:
        headers = _basic_auth_header(wp_user, wp_app)
        payload = {}
        if title: payload["title"] = title
        if html: payload["content"] = html
        url = urljoin(wp_site.rstrip("/"), f"/wp-json/wp/v2/posts/{post_id}")
        resp = requests.post(url, headers=headers, json=payload, timeout=30)
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        print(f"[WP update error] {e}")
        return {}
