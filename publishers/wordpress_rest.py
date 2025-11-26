# -*- coding: utf-8 -*-
"""
publishers/wordpress_rest.py — V7.2
- cloudinary_upload_if_configured(image_url, r_content=None)
- upload_media_and_get_id: tries WP upload, returns media id or cloud URL fallback
- ensure_featured_media: ensures WP media id; if cloud URL returned, re-download & upload to WP to get media id
- publish: post creation with retry and detailed logging
"""
import os, requests, base64, json, time, mimetypes

def cloudinary_upload_if_configured(image_url, r_content=None):
    cloud_name = os.getenv("CLOUDINARY_CLOUD_NAME")
    api_key = os.getenv("CLOUDINARY_API_KEY")
    api_secret = os.getenv("CLOUDINARY_API_SECRET")
    if not (cloud_name and api_key and api_secret):
        print("[CLOUDINARY] missing creds")
        return None
    try:
        upload_url = f"https://api.cloudinary.com/v1_1/{cloud_name}/image/upload"
        if r_content:
            files = {"file": ("upload.jpg", r_content)}
            payload = {}
            resp = requests.post(upload_url, data=payload, files=files, auth=(api_key, api_secret), timeout=30)
        else:
            payload = {"file": image_url}
            resp = requests.post(upload_url, data=payload, auth=(api_key, api_secret), timeout=30)
        if resp.status_code in (200,201):
            j = resp.json()
            url = j.get("secure_url") or j.get("url")
            print("[CLOUDINARY] uploaded:", url)
            return url
        else:
            print("[CLOUDINARY] failed:", resp.status_code, resp.text[:300])
            return None
    except Exception as e:
        print("[CLOUDINARY] exception:", e)
        return None

def upload_media_and_get_id(wp_site, wp_user, wp_app_password, image_url, filename=None):
    try:
        if not image_url:
            print("[WP_MEDIA] No image_url")
            return None
        print("[WP_MEDIA] Downloading:", image_url)
        r = requests.get(image_url, timeout=15, headers={'User-Agent':'Mozilla/5.0'})
        if r.status_code != 200 or not r.content:
            print("[WP_MEDIA] download failed, trying Cloudinary")
            return cloudinary_upload_if_configured(image_url, r_content=None)
        content = r.content
        ctype = r.headers.get('content-type') or mimetypes.guess_type(image_url)[0] or "image/jpeg"
        ext = mimetypes.guess_extension(ctype) or ".jpg"
        if not filename:
            filename = f"img_{int(time.time())}{ext}"
        media_endpoint = wp_site.rstrip("/") + "/wp-json/wp/v2/media"
        auth_header = base64.b64encode((wp_user + ':' + wp_app_password).encode()).decode()
        headers = {"Content-Disposition": f'attachment; filename="{filename}"', "Authorization": f"Basic {auth_header}", "Content-Type": ctype}
        print("[WP_MEDIA] Uploading to WP media endpoint", media_endpoint)
        resp = requests.post(media_endpoint, headers=headers, data=content, timeout=30)
        print("[WP_MEDIA] status=", resp.status_code)
        try:
            j = resp.json(); print("[WP_MEDIA] keys=", list(j.keys()))
        except Exception as e:
            print("[WP_MEDIA] parse json failed", e, resp.text[:300])
            return cloudinary_upload_if_configured(image_url, r_content=content)
        if resp.status_code in (200,201):
            media_id = j.get("id"); print("[WP_MEDIA] Uploaded media id=", media_id); return media_id
        else:
            print("[WP_MEDIA] upload failed status=", resp.status_code, resp.text[:400])
            return cloudinary_upload_if_configured(image_url, r_content=content)
    except Exception as e:
        print("[WP_MEDIA] exception uploading media:", e)
        return cloudinary_upload_if_configured(image_url, r_content=None)

def ensure_featured_media(wp_site, wp_user, wp_app_password, image_url):
    res = upload_media_and_get_id(wp_site, wp_user, wp_app_password, image_url)
    if isinstance(res, int):
        return res
    if isinstance(res, str) and res.startswith("http"):
        try:
            print("[WP_MEDIA] trying re-download of cloud URL to get media id:", res)
            r = requests.get(res, timeout=15, headers={'User-Agent':'Mozilla/5.0'})
            if r.status_code == 200 and r.content:
                content = r.content
                ctype = r.headers.get('content-type') or "image/jpeg"
                ext = mimetypes.guess_extension(ctype) or ".jpg"
                filename = f"img_{int(time.time())}{ext}"
                media_endpoint = wp_site.rstrip("/") + "/wp-json/wp/v2/media"
                auth_header = base64.b64encode((wp_user + ':' + wp_app_password).encode()).decode()
                headers = {"Content-Disposition": f'attachment; filename="{filename}"', "Authorization": f"Basic {auth_header}", "Content-Type": ctype}
                resp = requests.post(media_endpoint, headers=headers, data=content, timeout=30)
                try:
                    j = resp.json()
                except Exception:
                    j = {}
                if resp.status_code in (200,201):
                    media_id = j.get("id"); print("[WP_MEDIA] Uploaded cloud image to WP id=", media_id); return media_id
                else:
                    print("[WP_MEDIA] WP upload of cloud image failed", resp.status_code, resp.text[:300])
        except Exception as e:
            print("[WP_MEDIA] re-download exception", e)
    return None

def publish(wp_site, wp_user, wp_app_password, title, html, hero_image_url=None, slug=None, categories=None):
    result = {"link":"-"}
    try:
        featured_id = None
        if hero_image_url:
            featured_id = ensure_featured_media(wp_site, wp_user, wp_app_password, hero_image_url)
        data = {"title": title, "content": html, "status": "publish" if os.getenv("APPLY","false") == "true" else "draft"}
        if slug: data["slug"] = slug
        if categories: data["categories"] = categories
        if featured_id:
            data["featured_media"] = featured_id
        endpoint = wp_site.rstrip("/") + "/wp-json/wp/v2/posts"
        print("[WP_PUBLISH] posting to", endpoint)
        headers = {"Accept": "application/json"}
        resp = requests.post(endpoint, auth=(wp_user, wp_app_password), json=data, headers=headers, timeout=30)
        print("[WP_PUBLISH] status=", resp.status_code)
        if resp.status_code not in (200,201):
            print("[WP_PUBLISH] response snippet:", resp.text[:2000])
            if resp.status_code in (429,500,502,503,504):
                time.sleep(2)
                resp = requests.post(endpoint, auth=(wp_user, wp_app_password), json=data, headers=headers, timeout=30)
                print("[WP_PUBLISH] retry status=", resp.status_code)
        try:
            j = resp.json()
        except Exception as e:
            j = {}; print("[WP_PUBLISH] json parse failed", e, resp.text[:800])
        if resp.status_code in (200,201):
            result["link"] = j.get("link","-"); result["id"] = j.get("id"); result["response"] = j
            print("[WP_PUBLISH] Published:", result["link"])
            if featured_id is None:
                print("[WP_PUBLISH] Note: no featured_media id assigned")
        else:
            print("[WP_PUBLISH] publish final failed", resp.status_code, resp.text[:2000]); result["error"] = resp.text
    except Exception as e:
        print("[WP_PUBLISH] exception publishing", e)
    return result
