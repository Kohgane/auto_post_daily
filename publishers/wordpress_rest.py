# -*- coding: utf-8 -*-
import base64, mimetypes
from urllib.parse import urljoin
import requests

def _basic_auth_header(user, app_password):
    token = base64.b64encode(f"{user}:{app_password}".encode()).decode()
    return {"Authorization": f"Basic {token}"}

def upload_media_and_get_id(wp_site, wp_user, wp_app, image_url, timeout=30):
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
        media_id = j.get("id")
        # Optional: set alt/title (best-effort)
        try:
            if media_id:
                patch = requests.post(
                    urljoin(wp_site.rstrip("/"), f"/wp-json/wp/v2/media/{media_id}"),
                    headers=_basic_auth_header(wp_user, wp_app),
                    json={"alt_text": filename, "title": filename},
                    timeout=10
                )
                _ = patch.status_code
        except Exception:
            pass
        return media_id
    except Exception as e:
        print(f"[WP media upload error] {e}")
        return None

def publish(wp_site, wp_user, wp_app, title, html, status="publish", hero_image_url=None, slug=None):
    """
    [Updated] Accepts 'slug' parameter for clean URLs.
    """
    try:
        headers = _basic_auth_header(wp_user, wp_app)
        payload = {"title": title, "content": html, "status": status}
        
        # Add Slug if provided
        if slug:
            payload["slug"] = slug

        media_id = None
        if hero_image_url:
            media_id = upload_media_and_get_id(wp_site, wp_user, wp_app, hero_image_url)
            if media_id:
                payload["featured_media"] = media_id
            else:
                print("[WP] Warning: featured_media upload failed; posting without it.")
        
        post_url = urljoin(wp_site.rstrip("/"), "/wp-json/wp/v2/posts")
        resp = requests.post(post_url, headers=headers, json=payload, timeout=30)
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        print(f"[WP publish error] {e}")
        return {}

def update_post(wp_site, wp_user, wp_app, post_id, title=None, html=None):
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
