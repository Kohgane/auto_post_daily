# -*- coding: utf-8 -*-
"""
publishers/wordpress_rest.py — V9.7 Fixed
- publish 함수가 **kwargs를 받아 date_gmt, status 등을 처리할 수 있도록 수정.
"""
import os
import requests
import base64
import json
import time
import mimetypes

def cloudinary_upload_if_configured(image_url, r_content=None):
    cloud_name = os.getenv("CLOUDINARY_CLOUD_NAME")
    api_key = os.getenv("CLOUDINARY_API_KEY")
    api_secret = os.getenv("CLOUDINARY_API_SECRET")
    if not (cloud_name and api_key and api_secret):
        print("[CLOUDINARY] credentials missing")
        return None
    try:
        upload_url = f"https://api.cloudinary.com/v1_1/{cloud_name}/image/upload"
        timestamp = int(time.time())
        if r_content:
            files = {"file": ("upload.jpg", r_content)}
            payload = {"timestamp": str(timestamp)}
            resp = requests.post(upload_url, data=payload, files=files, auth=(api_key, api_secret), timeout=30)
        else:
            payload = {"file": image_url, "timestamp": str(timestamp)}
            resp = requests.post(upload_url, data=payload, auth=(api_key, api_secret), timeout=30)
        if resp.status_code in (200,201):
            return resp.json().get("secure_url") or resp.json().get("url")
    except Exception as e:
        print(f"[CLOUDINARY] exception: {e}")
    return None

def upload_media_and_get_id(wp_site, wp_user, wp_app_password, image_url):
    try:
        if not image_url: return None
        # Download
        r = requests.get(image_url, timeout=15, headers={'User-Agent':'Mozilla/5.0'})
        if r.status_code != 200: return cloudinary_upload_if_configured(image_url)
        
        content = r.content
        ctype = r.headers.get('content-type') or "image/jpeg"
        ext = mimetypes.guess_extension(ctype) or ".jpg"
        filename = f"img_{int(time.time())}{ext}"
        
        # WP Upload
        media_endpoint = wp_site.rstrip("/") + "/wp-json/wp/v2/media"
        auth_header = base64.b64encode((wp_user + ':' + wp_app_password).encode()).decode()
        headers = {
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Authorization": f"Basic {auth_header}",
            "Content-Type": ctype
        }
        resp = requests.post(media_endpoint, headers=headers, data=content, timeout=30)
        
        if resp.status_code in (200,201):
            return resp.json().get("id")
        return cloudinary_upload_if_configured(image_url, r_content=content)
    except:
        return cloudinary_upload_if_configured(image_url)

def ensure_featured_media(wp_site, wp_user, wp_app_password, image_url):
    res = upload_media_and_get_id(wp_site, wp_user, wp_app_password, image_url)
    if isinstance(res, int): return res
    # If URL returned, try re-uploading (skip for now to save time, just return None)
    return None

def publish(wp_site, wp_user, wp_app_password, title, html, hero_image_url=None, slug=None, categories=None, **kwargs):
    result = {"link":"-"}
    try:
        featured_id = None
        if hero_image_url:
            featured_id = ensure_featured_media(wp_site, wp_user, wp_app_password, hero_image_url)
            
        data = {
            "title": title,
            "content": html,
            "status": "publish" if os.getenv("APPLY","false") == "true" else "draft"
        }
        if slug: data["slug"] = slug
        if categories: data["categories"] = categories
        if featured_id: data["featured_media"] = featured_id
        
        # Merge extra args (date_gmt, explicit status)
        data.update(kwargs)
        
        endpoint = wp_site.rstrip("/") + "/wp-json/wp/v2/posts"
        headers = {"Accept": "application/json"}
        
        resp = requests.post(endpoint, auth=(wp_user, wp_app_password), json=data, headers=headers, timeout=30)
        
        if resp.status_code in (200,201):
            j = resp.json()
            result["link"] = j.get("link","-")
            result["id"] = j.get("id")
        else:
            result["error"] = f"Status {resp.status_code}: {resp.text[:500]}"
            
    except Exception as e:
        result["error"] = str(e)
    return result
