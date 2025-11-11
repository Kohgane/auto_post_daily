# services/recommender.py
import os, re, random
from urllib.parse import urlencode, quote_plus
import requests
from bs4 import BeautifulSoup as BS
from services.cloudi import upload_remote

UA = {"User-Agent":"Mozilla/5.0"}

def _amazon_aff(url: str) -> str:
    tag = os.getenv("AMAZON_ASSOC_TAG")
    if not (url and tag):
        return url
    sep = "&" if "?" in url else "?"
    return f"{url}{sep}tag={quote_plus(tag)}"

def _coupang_aff(prod_id: str) -> str | None:
    # 단순 링크 대행. 정식 파트너 API는 서버사이드 서명 필요하므로 여기선 랜딩 링크 기본형
    if not prod_id: return None
    return f"https://link.coupang.com/re/AFFSRP?lptag=AF3752862&pageKey={quote_plus(prod_id)}&itemId={quote_plus(prod_id)}"

def _get_og_meta(u: str) -> dict:
    try:
        r = requests.get(u, headers=UA, timeout=10)
        if not r.ok: return {}
        s = BS(r.text, "html.parser")
        og = {}
        for p in ["title","image","description","url","site_name"]:
            el = s.find("meta", attrs={"property":f"og:{p}"}) or s.find("meta", attrs={"name":f"og:{p}"})
            if el and el.get("content"): og[p]=el["content"].strip()
        if not og.get("title"):
            t = s.find("title")
            if t and t.text.strip(): og["title"]=t.text.strip()
        return og
    except Exception:
        return {}

def _img_fallback(urls: list[str]) -> str | None:
    for u in urls:
        cdn = upload_remote(u)
        if cdn: return cdn
    for u in urls:
        if u: return u
    return None

def _guess_keywords(category: str, topic: dict) -> list[str]:
    t = (topic or {}).get("title","")
    base = {
        "music": ["vinyl storage","turntable mat","headphone stand","cd wallet","speaker stand"],
        "movie": ["blu-ray case","poster frame","projector screen","popcorn maker","soundbar"],
        "photo": ["camera strap","sd card","tripod travel","camera backpack","cleaning kit"],
        "kbeauty": ["facial toner","essence","sheet mask","sunscreen","lip tint"],
        "fashion": ["white sneaker","denim jacket","beanie","crossbody bag","belt"],
        "books": ["book light","book stand","bookmark metal","notebook dotted","pen set"],
        "tech": ["usb-c hub","nvme enclosure","bluetooth keyboard","monitor light","webcam cover"],
        "travel": ["packing cubes","neck pillow","luggage scale","travel adapter","toiletry bag"],
        "crypto": ["hardware wallet","seed phrase metal","usb-c cable","cold wallet case","faraday pouch"],
        "auto": ["phone mount","seat organizer","glass cleaner","tire inflator","usb charger"]
    }
    lst = base.get(category, ["gift idea","desk setup","minimal gadget"])
    random.shuffle(lst)
    return lst[:5]

def _amazon_search_url(q: str) -> str:
    return f"https://www.amazon.com/s?{urlencode({'k': q})}"

def _pick_amazon_results(qs: list[str], limit=4) -> list[dict]:
    out=[]
    for q in qs:
        url = _amazon_search_url(q)
        og = _get_og_meta(url)
        title = og.get("title") or q
        img = _img_fallback([og.get("image")])
        link = _amazon_aff(og.get("url") or url)
        out.append({"title": title, "image": img, "url": link, "src":"amazon"})
        if len(out)>=limit: break
    return out

def _pick_coupang_results(qs: list[str], limit=4) -> list[dict]:
    # 페이지 단위 OG 메타만 사용(간단형). 실제 상품 상세 pageKey/itemId는 검색 결과 파싱 필요 → 간단 대체.
    out=[]
    for q in qs:
        url = f"https://www.coupang.com/np/search?q={quote_plus(q)}"
        og = _get_og_meta(url)
        title = og.get("title") or f"Coupang · {q}"
        img = _img_fallback([og.get("image")])
        link = url  # 개별상품 링크 대신 검색랜딩(클릭 후 사용자가 선택)
        out.append({"title": title, "image": img, "url": link, "src":"coupang"})
        if len(out)>=limit: break
    return out

def _merge_shuffle(a: list[dict], b: list[dict], limit=8) -> list[dict]:
    pool = (a or []) + (b or [])
    pool = [p for p in pool if p.get("url")]
    random.shuffle(pool)
    return pool[:limit]

from typing import List, Dict
import re

def normalize_text(s: str) -> str:
    return (s or "").strip().lower()

def recommend_products(category: str, crawled: List[Dict], topic: Dict=None, region: str="KR", limit: int=8) -> List[Dict]:
    out = []
    topic_text = normalize_text((topic or {}).get("title") or category or "")
    for it in crawled or []:
        title = it.get("title") or ""
        text = it.get("text") or it.get("html") or ""
        domain = it.get("domain") or (it.get("url") or "").split("/")[2] if it.get("url") else "shop"
        img = it.get("image") or (it.get("og") or {}).get("image") or ""
        # relevance: topic token in title/text or domain/product-like heuristics
        score = 0
        if topic_text:
            if topic_text in normalize_text(title): score += 3
            if topic_text in normalize_text(text): score += 2
        # short heuristics to try to detect product-like pages
        if "/product" in (it.get("url") or "") or "buy" in normalize_text(title):
            score += 2
        if score <= 0:
            # skip unless we have image and some product-like signal
            if not img:
                continue
        # ensure fields
        review = (text or "").strip()
        review_snip = (review[:120] + "...") if len(review)>120 else review
        out.append({
            "title": title or "추천 제품",
            "image": img or "",
            "url": it.get("url"),
            "src": domain,
            "review": review_snip,
            "btn_text": "상세보기" if domain != "shop" else "구매하기"
        })
        if len(out) >= limit:
            break
    # fill with placeholders if not enough
    while len(out) < limit:
        out.append({
            "title": "추천 제품",
            "image": "https://via.placeholder.com/220x160?text=No+Image",
            "url": None,
            "src": "no-data",
            "review": "",
            "btn_text": "자세히 보기"
        })
    return out
