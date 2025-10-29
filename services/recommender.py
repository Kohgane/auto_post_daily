# -*- coding: utf-8 -*-
"""
모든 주제 공통 추천제품 생성기
- music/movie: 작품/아티스트 기반 굿즈/소품 키워드 자동
- 그 외: 크롤 텍스트에서 모델/브랜드 후보 추출
- 링크는 ensure_affiliate()로 아마존/쿠팡 처리
- 이미지 = 대상 링크의 og:image → Cloudinary 업로드 폴백
"""
import os, re, requests
from bs4 import BeautifulSoup as BS
from urllib.parse import quote_plus
from services.affiliates import ensure_affiliate
from services.cloudi import upload_remote

HEADERS = {"User-Agent":"Mozilla/5.0"}

def _og_image(url: str) -> str:
    try:
        r = requests.get(url, timeout=8, headers=HEADERS)
        if not r.ok: return ""
        s = BS(r.text, "html.parser")
        m = s.find("meta", property="og:image") or s.find("meta", attrs={"name":"twitter:image"})
        if m: return m.get("content") or ""
    except Exception:
        pass
    return ""

def _amazon_search(q: str) -> str:
    return f"https://www.amazon.com/s?k={quote_plus(q)}"

def _coupang_search(q: str) -> str:
    return f"https://www.coupang.com/np/search?q={quote_plus(q)}"

def _derive_keywords(category: str, topic: dict, items: list) -> list:
    if category in ("music","movie"):
        base=[]
        for k in ("title","artist","album","movie","director"):
            v = (topic or {}).get(k)
            if v: base.append(v)
        tail=["poster","LP","vinyl","CD","t-shirt","figure","OST","blu-ray","photocard"]
        keys=[f"{b} {t}" for b in base for t in tail] or base or ["official poster","soundtrack"]
        return keys[:8]
    # 일반 카테고리
    blob = " ".join([(it.get("title") or "") + " " + (it.get("text") or "") for it in (items or [])])[:6000]
    cand = re.findall(r"\b([A-Z][A-Za-z0-9\-]{2,})\b", blob)
    keys = list(dict.fromkeys(cand))[:8]
    return keys or ["best picks"]

def _best_img_for(url: str) -> str:
    og = _og_image(url)
    if og:
        up = upload_remote(og)
        return up or og
    return ""

def recommend_products(category: str, items: list, topic: dict = None, region: str = None, limit: int = 8):
    region = (region or os.getenv("REGION") or "KR").upper()
    keys = _derive_keywords(category, topic, items)
    out=[]
    for k in keys:
        base = _coupang_search(k) if region == "KR" else _amazon_search(k)
        href = ensure_affiliate(base)
        img = _best_img_for(href)
        out.append({"title": k, "href": href, "img": img, "price": ""})
        if len(out) >= limit: break
    return out