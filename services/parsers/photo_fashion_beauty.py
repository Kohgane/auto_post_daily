# -*- coding: utf-8 -*-
"""
Photo / Fashion / K-Beauty 전용 파서
: 기사, 리뷰, 제품, 브랜드명, 이미지, 핵심문단 자동 추출
"""

import re, requests, feedparser
from bs4 import BeautifulSoup as BS
from urllib.parse import urlparse
from services.product_extractor import extract_product_cards

IMG_ATTRS = ("src","data-src","data-original","data-lazy","data-ks-lazyload")

def _textify(html):
    return re.sub(r"\s+"," ",BS(html or "", "html.parser").get_text(" ", strip=True)).strip()

def _fetch(url, timeout=10):
    try:
        r = requests.get(url, timeout=timeout, headers={"User-Agent":"Mozilla/5.0"})
        if r.ok: return r.text
    except Exception: pass
    return ""

def parse_feed(url, limit=8):
    try:
        feed = feedparser.parse(url)
        out = []
        for e in feed.entries[:limit]:
            item = {
                "title": e.title,
                "url": e.link,
                "summary": getattr(e,"summary",""),
                "html": _fetch(e.link)
            }
            out.append(item)
        return out
    except Exception:
        return []

def parse_category(category:str, sources:list):
    """카테고리별 특화 파싱"""
    items = []
    for src in sources:
        items += parse_feed(src, limit=5)
    results = []
    for it in items:
        html = it["html"]
        if not html: continue
        soup = BS(html, "html.parser")
        ps = soup.find_all("p")
        text = " ".join(_textify(p) for p in ps[:8])
        imgs = []
        for im in soup.find_all("img"):
            for k in IMG_ATTRS:
                v = im.get(k)
                if v and v not in imgs:
                    imgs.append(v)
        domain = urlparse(it["url"]).netloc
        results.append({
            "title": it["title"],
            "url": it["url"],
            "domain": domain,
            "text": text,
            "images": imgs[:5],
            "html": html,
        })
    # 제품 추출
    products = extract_product_cards(results, limit=8)
    return results, products