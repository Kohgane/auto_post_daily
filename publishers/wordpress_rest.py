# -*- coding: utf-8 -*-
"""
publishers/wordpress_rest.py — enhanced WP REST publisher with robust media upload and fallback.
Overwrite or merge upload_media_and_get_id and publish into your existing file.
"""
import os
import requests
import base64
import json
import time

def upload_media_and_get_id(wp_site, wp_user, wp_app_password, image_url, filename=None):
    """
    Attempts to upload a remote image to WordPress media library and returns media ID.
    If WP upload fails and Cloudinary credentials are present, uploads to Cloudinary and returns URL (no ID).
    If all fail, returns None and caller should still publish using external image URL.
    Detailed logging included.
    """
    try:
        if not image_url:
            print("[WP_MEDIA] No image_url provided")
            return None
        print(f"[WP_MEDIA] Downloading image: {image_url}")
        r = requests.get(image_url, timeout=15, headers={'User-Agent':'Mozilla/5.0'})
        if r.status_code != 200:
            print(f"[WP_MEDIA] Failed to download image {image_url} status={r.status_code}")
            # fallback: try cloudinary if creds exist
            return cloudinary_upload_if_configured(image_url, r_content=None)
        content = r.content
        if not filename:
            filename = f"img_{int(time.time())}.jpg"
        media_endpoint = wp_site.rstrip("/") + "/wp-json/wp/v2/media"
        auth = base64.b64encode((wp_user + ':' + wp_app_password).encode()).decode()
        headers = {
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Authorization": f"Basic {auth}",
            "Content-Type": "image/jpeg"
        }
        print(f"[WP_MEDIA] Uploading to {media_endpoint} filename={filename} size={len(content)}")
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

def cloudinary_upload_if_configured(image_url, r_content=None):
    """
    Optional fallback: upload binary to Cloudinary (if credentials present).
    Returns a URL string (not media ID) when successful, else None.
    """
    cloud_name = os.getenv("CLOUDINARY_CLOUD_NAME")
    api_key = os.getenv("CLOUDINARY_API_KEY")
    api_secret = os.getenv("CLOUDINARY_API_SECRET")
    if not (cloud_name and api_key and api_secret):
        print("[CLOUDINARY] credentials missing, skipping cloudinary fallback")
        return None
    try:
        upload_url = f"https://api.cloudinary.com/v1_1/{cloud_name}/image/upload"
        timestamp = int(time.time())
        # if we have binary content, use it; else give Cloudinary the remote URL
        data = {}
        files = None
        if r_content:
            files = {"file": ("upload.jpg", r_content)}
            payload = {"timestamp": str(timestamp)}
            # unsigned/simple approach may be okay for quick fallback; else build signature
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

def publish(wp_site, wp_user, wp_app_password, title, html, hero_image_url=None, slug=None, categories=None):
    """
    Publish wrapper. If hero_image_url uploads to WP media and returns id, attach as featured_media.
    If cloudinary fallback returned URL string, we set featured_media not set (but HTML contains image URL).
    """
    result = {"link":"-"}
    try:
        featured_id = None
        featured_url = None
        if hero_image_url:
            upload_res = upload_media_and_get_id(wp_site, wp_user, wp_app_password, hero_image_url)
            # upload_res may be int (media ID) or str (cloudinary URL) or None
            if isinstance(upload_res, int):
                featured_id = upload_res
            elif isinstance(upload_res, str):
                featured_url = upload_res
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
        resp = requests.post(endpoint, auth=(wp_user, wp_app_password), json=data, timeout=30)
        print(f"[WP_PUBLISH] status={resp.status_code}")
        try:
            j = resp.json()
        except Exception as e:
            print(f"[WP_PUBLISH] json parse failed: {e} text_snippet={resp.text[:300]}")
            return result
        if resp.status_code in (200,201):
            result["link"] = j.get("link","-")
            result["id"] = j.get("id")
            result["response"] = j
            print(f"[WP_PUBLISH] Published: {result['link']}")
            # If we used featured_url (cloudinary), optionally update post meta to set thumbnail HTML or featured_media via media endpoint
            if featured_url and result.get("id"):
                try:
                    post_id = result["id"]
                    # set _thumbnail_id is only possible with media id; otherwise embed image in content already
                    print(f"[WP_PUBLISH] Note: used external featured_url (no media id) - featured image not attached as media id")
                except Exception as e:
                    print("[WP_PUBLISH] post-update error", e)
        else:
            print(f"[WP_PUBLISH] Publish failed status={resp.status_code} body={resp.text[:400]}")
            result["error"] = resp.text
    except Exception as e:
        print(f"[WP_PUBLISH] Exception publishing: {e}")
    return result
