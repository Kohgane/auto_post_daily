# services/cloudi.py
import os, time, hashlib, requests

def _have_cloudinary():
    return all([
        os.getenv("CLOUDINARY_CLOUD_NAME"),
        os.getenv("CLOUDINARY_API_KEY"),
        os.getenv("CLOUDINARY_API_SECRET")
    ])

def upload_remote(url: str, timeout=18, retry=2) -> str | None:
    """임의 원격 이미지 URL을 Cloudinary에 업로드. 실패 시 None."""
    if not (url and _have_cloudinary()):
        return None
    cn = os.getenv("CLOUDINARY_CLOUD_NAME")
    ak = os.getenv("CLOUDINARY_API_KEY")
    ts = str(int(time.time()))
    # unsigned preset을 ml_default로 가정(서명 없이 업로드)
    data = {
        "file": url,
        "upload_preset": "ml_default",
        "timestamp": ts,
        "api_key": ak
    }
    api = f"https://api.cloudinary.com/v1_1/{cn}/image/upload"
    for _ in range(retry):
        try:
            r = requests.post(api, data=data, timeout=timeout)
            if r.ok:
                j = r.json() or {}
                return j.get("secure_url") or j.get("url")
        except Exception:
            pass
        time.sleep(0.7)
    return None
