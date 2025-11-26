# -*- coding: utf-8 -*-
"""
publishers/wordpress_rest.py — V7.0: WP media upload & publish helper with Cloudinary fallback.
- upload_media_and_get_id: downloads image, detects content-type, uploads to WP media endpoint.
- cloudinary_upload_if_configured: optional fallback that returns secure_url.
- ensure_featured_media: try to get WP media id; if cloudinary was used, re-download and upload to WP to get id.
- publish: post the WP post, attach featured_media if media id available; retry once on transient errors and log response bodies.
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
        print("[CLOUDINARY] credentials missing, skipping cloudinary fallback")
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
            j = resp.json()
            url = j.get("secure_url") or j.get("url")
            print(f"[CLOUDINARY] uploaded fallback url={url}")
            return url
        else:
            print(f"[CLOUDINARY] upload failed status={resp.status_code} text={resp.text[:200]}")
            return None
    except Exception as e:
        print(f"[CLOUDINARY] exception: {e}")
        return None

def upload_media_and_get_id(wp_site, wp_user, wp_app_password, image_url, filename=None):
    """
    Returns:
      - int media_id on success,
      - str cloudinary_url when cloudinary fallback used,
      - None on final failure.
    """
    try:
        if not image_url:
            print("[WP_MEDIA] No image_url provided")
            return None
        print(f"[WP_MEDIA] Downloading image: {image_url}")
        r = requests.get(image_url, timeout=15, headers={'User-Agent':'Mozilla/5.0'})
        if r.status_code != 200 or not r.content:
            print(f"[WP_MEDIA] Failed to download image {image_url} status={r.status_code}")
            return cloudinary_upload_if_configured(image_url, r_content=None)
        content = r.content
        ctype = r.headers.get('content-type') or mimetypes.guess_type(image_url)[0] or "image/jpeg"
        ext = mimetypes.guess_extension(ctype) or ".jpg"
        if not filename:
            filename = f"img_{int(time.time())}{ext}"
        media_endpoint = wp_site.rstrip("/") + "/wp-json/wp/v2/media"
        auth_header = base64.b64encode((wp_user + ':' + wp_app_password).encode()).decode()
        headers = {
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Authorization": f"Basic {auth_header}",
            "Content-Type": ctype
        }
        print(f"[WP_MEDIA] Uploading to {media_endpoint} filename={filename} size={len(content)} ctype={ctype}")
        resp = requests.post(media_endpoint, headers=headers, data=content, timeout=30)
        print(f"[WP_MEDIA] upload response status={resp.status_code}")
        try:
            j = resp.json()
            print(f"[WP_MEDIA] response keys={list(j.keys())}")
        except Exception as e:
            print(f"[WP_MEDIA] failed to parse json: {e} text_snippet={resp.text[:400]}")
            return cloudinary_upload_if_configured(image_url, r_content=content)
        if resp.status_code in (200,201):
            media_id = j.get("id")
            print(f"[WP_MEDIA] Uploaded media id={media_id} src={j.get('source_url')}")
            return media_id
        else:
            print(f"[WP_MEDIA] Upload failed: status={resp.status_code} body={resp.text[:400]}")
            return cloudinary_upload_if_configured(image_url, r_content=content)
    except Exception as e:
        print(f"[WP_MEDIA] Exception uploading media: {e}")
        return cloudinary_upload_if_configured(image_url, r_content=None)

def ensure_featured_media(wp_site, wp_user, wp_app_password, image_url):
    res = upload_media_and_get_id(wp_site, wp_user, wp_app_password, image_url)
    if isinstance(res, int):
        return res
    if isinstance(res, str) and res.startswith("http"):
        # Try to download cloudinary url and upload to WP to get a media id
        try:
            print("[WP_MEDIA] Re-downloading cloudinary URL to get media id:", res)
            r = requests.get(res, timeout=15, headers={'User-Agent':'Mozilla/5.0'})
            if r.status_code == 200 and r.content:
                content = r.content
                ctype = r.headers.get('content-type') or "image/jpeg"
                ext = mimetypes.guess_extension(ctype) or ".jpg"
                filename = f"img_{int(time.time())}{ext}"
                media_endpoint = wp_site.rstrip("/") + "/wp-json/wp/v2/media"
                auth_header = base64.b64encode((wp_user + ':' + wp_app_password).encode()).decode()
                headers = {
                    "Content-Disposition": f'attachment; filename="{filename}"',
                    "Authorization": f"Basic {auth_header}",
                    "Content-Type": ctype
                }
                resp = requests.post(media_endpoint, headers=headers, data=content, timeout=30)
                try:
                    j = resp.json()
                except Exception:
                    j = {}
                if resp.status_code in (200,201):
                    media_id = j.get("id")
                    print("[WP_MEDIA] Uploaded cloudinary image to WP id=", media_id)
                    return media_id
                else:
                    print("[WP_MEDIA] WP upload of cloudinary image failed", resp.status_code, resp.text[:300])
        except Exception as e:
            print("[WP_MEDIA] Exception re-downloading cloudinary:", e)
    return None

def publish(wp_site, wp_user, wp_app_password, title, html, hero_image_url=None, slug=None, categories=None):
    """
    Publish wrapper with retry and detailed logging.
    """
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
        if slug:
            data["slug"] = slug
        if categories:
            data["categories"] = categories
        if featured_id:
            data["featured_media"] = featured_id
        endpoint = wp_site.rstrip("/") + "/wp-json/wp/v2/posts"
        print(f"[WP_PUBLISH] Posting to {endpoint} title={title[:80]}")
        headers = {"Accept": "application/json"}
        resp = requests.post(endpoint, auth=(wp_user, wp_app_password), json=data, headers=headers, timeout=30)
        print(f"[WP_PUBLISH] status={resp.status_code}")
        if resp.status_code not in (200,201):
            text_snip = resp.text[:2000]
            print(f"[WP_PUBLISH] RESPONSE BODY (snippet 2000): {text_snip}")
            if resp.status_code in (429, 500, 502, 503, 504):
                print("[WP_PUBLISH] Transient error detected, retrying once after short delay")
                time.sleep(2)
                resp = requests.post(endpoint, auth=(wp_user, wp_app_password), json=data, headers=headers, timeout=30)
                print(f"[WP_PUBLISH] retry status={resp.status_code}")
        try:
            j = resp.json()
        except Exception as e:
            j = {}
            print(f"[WP_PUBLISH] json parse failed: {e} text_snip={resp.text[:800]}")
        if resp.status_code in (200,201):
            result["link"] = j.get("link","-")
            result["id"] = j.get("id")
            result["response"] = j
            print(f"[WP_PUBLISH] Published: {result['link']}")
            if featured_id is None:
                print("[WP_PUBLISH] Note: no featured_media id assigned (used external image URL or fallback)")
        else:
            print(f"[WP_PUBLISH] Publish final failed status={resp.status_code} body={resp.text[:2000]}")
            result["error"] = resp.text
    except Exception as e:
        print(f"[WP_PUBLISH] Exception publishing: {e}")
    return result
