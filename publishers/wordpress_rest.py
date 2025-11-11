# -*- coding: utf-8 -*-
import base64
import json
import requests
from urllib.parse import urlparse
from io import BytesIO

def publish(site_url, username, app_password, title, html, status="publish", hero_image_url=None):
    """
    워드프레스 REST API로 새로운 포스트 게시(생성)
    """
    url = f"{site_url}/wp-json/wp/v2/posts"
    auth = (username, app_password)
    payload = {
        "title": title,
        "content": html,
        "status": status,
    }
    if hero_image_url:
        payload["hero_image_url"] = hero_image_url
    r = requests.post(url, auth=auth, json=payload)
    if not r.ok:
        raise RuntimeError(f"WP REST publish failed: {r.text}")
    return r.json()

def update_post(site_url, username, app_password, post_id, title, html):
    """
    워드프레스 REST API로 포스트 본문/타이틀 갱신 (권한 필요)
    """
    url = f"{site_url}/wp-json/wp/v2/posts/{post_id}"
    auth = (username, app_password)
    payload = {
        "title": title,
        "content": html
    }
    r = requests.post(url, auth=auth, json=payload)
    if not r.ok:
        raise RuntimeError(f"WP REST update_post failed: {r.text}")
    return r.json()

def update_post(site_url, username, app_password, post_id, title, html):
    """
    워드프레스 REST API로 포스트 본문/타이틀 갱신 (권한 필요)
    """
    url = f"{site_url}/wp-json/wp/v2/posts/{post_id}"
    auth = (username, app_password)
    payload = {
        "title": title,
        "content": html
    }
    r = requests.post(url, auth=auth, json=payload)
    if not r.ok:
        raise RuntimeError(f"WP REST update_post failed: {r.text}")
    return r.json()

def _auth_headers(username, app_password):
    token = base64.b64encode(f"{username}:{app_password}".encode()).decode("ascii")
    return {"Authorization": f"Basic {token}", "Accept": "application/json", "User-Agent": "auto_post_daily/wordpress_rest"}

def _upload_media_from_url(site_url, username, app_password, image_url):
    if not image_url: return None
    try:
        r = requests.get(image_url, timeout=20); r.raise_for_status()
        name = (urlparse(image_url).path.split("/")[-1] or "image.jpg")
        media_api = site_url.rstrip("/") + "/wp-json/wp/v2/media"
        h = _auth_headers(username, app_password)
        h.update({"Content-Disposition": f'attachment; filename="{name}"', "Content-Type": "image/jpeg"})
        r2 = requests.post(media_api, headers=h, data=r.content, timeout=30); r2.raise_for_status()
        return (r2.json() or {}).get("id")
    except Exception:
        return None
