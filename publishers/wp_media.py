# auto_post_daily/publishers/wp_media.py
import requests, io, imghdr
from urllib.parse import urlparse, quote
import os

CLOUD_NAME = os.environ.get("CLOUDINARY_CLOUD_NAME")

def _cloud_fetch_jpg(u: str) -> str:
    """
    어떤 이미지든 Cloudinary fetch를 통해 JPG로 강제 변환 (가장 호환성 높음).
    Cloudinary가 없으면 원본 그대로 사용.
    """
    if not (CLOUD_NAME and u and u.startswith("http")):
        return u
    # f_jpg + q_auto + strip metadata
    enc = quote(u, safe="")
    return f"https://res.cloudinary.com/{CLOUD_NAME}/image/fetch/f_jpg,q_auto,fl_force_strip/{enc}"

def _detect_mime(data: bytes, fallback="image/jpeg"):
    kind = imghdr.what(None, h=data)
    if kind == "png": return "image/png"
    if kind == "gif": return "image/gif"
    if kind == "bmp": return "image/bmp"
    if kind == "tiff": return "image/tiff"
    # webp는 imghdr에서 못 잡을 수 있음 → jpg로 변환해서 가져오므로 보통 image/jpeg
    return fallback

def upload_media_from_url(wp_url: str, auth, image_url: str, timeout=25) -> int | None:
    """
    WordPress /wp-json/wp/v2/media 로 multipart 업로드.
    - 외부 이미지 → (가능하면) Cloudinary fetch로 JPG 변환
    - 실패 시 None 반환
    """
    if not (wp_url and image_url):
        return None
    try:
        safe_url = _cloud_fetch_jpg(image_url)
        r = requests.get(safe_url, timeout=timeout)
        r.raise_for_status()
        data = r.content
        mime = _detect_mime(data)
        name = urlparse(safe_url).path.split("/")[-1] or "hero.jpg"
        if "." not in name:  # 확장자 없으면 jpg로
            name += ".jpg"

        media_api = f"{wp_url.rstrip('/')}/wp-json/wp/v2/media"
        files = {"file": (name, data, mime)}
        headers = {"User-Agent": "AutoPoster/1.0 (+WP REST)"}
        rm = requests.post(media_api, headers=headers, files=files, auth=auth, timeout=timeout)
        # 디버그 로그 개선
        try:
            rm.raise_for_status()
        except Exception:
            # 실패 원인을 알 수 있게 본문을 errors에 올리도록 caller가 잡아쓰기 쉽게 리턴 None
            print("[WP] MEDIA UPLOAD ERROR", rm.status_code, rm.text[:500])
            return None
        j = rm.json()
        mid = j.get("id")
        if not mid:
            print("[WP] MEDIA UPLOAD WARN no id", j)
        return mid
    except Exception as e:
        print("[WP] MEDIA EXCEPTION", e)
        return None