# auto_post_daily/utils/images.py
import os, random, hashlib
from urllib.parse import urlparse, quote
from bs4 import BeautifulSoup as BS

CLOUD_NAME = os.environ.get("CLOUDINARY_CLOUD_NAME")

def _cloud_fetch_jpg(u: str) -> str:
    if not (CLOUD_NAME and u and u.startswith("http")):
        return u
    return f"https://res.cloudinary.com/{CLOUD_NAME}/image/fetch/f_jpg,q_auto,fl_force_strip/{quote(u, safe='')}"

def hero_from_crawled(items):
    for it in (items or []):
        og = it.get("og_image") or it.get("image")
        if og and og.startswith("http"):
            return _cloud_fetch_jpg(og)
        html = it.get("html","")
        if html:
            try:
                soup = BS(html, "html.parser")
                img = soup.find("img")
                if img:
                    src = img.get("src") or img.get("data-src")
                    if src and src.startswith("http"):
                        return _cloud_fetch_jpg(src)
            except Exception:
                continue
    return None
    
def _stable_shuffle(seq, seed="img"):
    s = list(seq)
    rnd = random.Random(int(hashlib.md5(seed.encode()).hexdigest(), 16))
    rnd.shuffle(s)
    return s

def hero_from_crawled(items):
    # og:image 우선, 없으면 본문 첫 이미지
    for it in (items or []):
        og = it.get("og_image") or it.get("image")
        if og and og.startswith("http"):
            return og
        html = it.get("html","")
        if html:
            soup = BS(html, "html.parser")
            img = soup.find("img")
            if img:
                src = img.get("src") or img.get("data-src")
                if src and src.startswith("http"): return src
    return None

def gallery_from_crawled(items, limit=4):
    urls, domains = [], set()
    for it in (items or []):
        soup = None
        try:
            soup = BS(it.get("html",""), "html.parser")
        except Exception:
            continue
        for img in soup.select("img"):
            src = img.get("src") or img.get("data-src")
            if not (src and src.startswith("http")):
                continue
            dom = urlparse(src).netloc
            if dom in domains:  # 같은 도메인 과다 노출 방지
                continue
            domains.add(dom)
            urls.append(src)
            if len(urls) >= 12:  # 후보군 넉넉히
                break
        if len(urls) >= 12:
            break
    # 안정 랜덤으로 2~4장만 노출
    urls = _stable_shuffle(urls, seed="gallery")[: max(2, min(limit, 4))]
    return urls