# -*- coding: utf-8 -*-
"""
Photo / Fashion / K-Beauty 전용 파서
: 기사, 리뷰, 제품, 브랜드명, 이미지, 핵심문단 자동 추출
"""

# -*- coding: utf-8 -*-
import re, requests, feedparser
from bs4 import BeautifulSoup as BS
from urllib.parse import urlparse
from services.product_extractor import extract_product_cards

IMG_ATTRS = ("src","data-src","data-original","data-lazy","data-ks-lazyload")

def _textify(node):
    """
    node가 BeautifulSoup Tag면 그대로 get_text(),
    문자열/기타 타입이면 문자열로 변환 후 파싱.
    """
    try:
        if hasattr(node, "get_text"):  # Tag 또는 Soup
            plain = node.get_text(" ", strip=True)
        else:
            plain = BS(str(node or ""), "html.parser").get_text(" ", strip=True)
    except Exception:
        plain = str(node or "")
    return re.sub(r"\s+", " ", plain).strip()

def _fetch(url, timeout=10):
    try:
        r = requests.get(url, timeout=timeout, headers={"User-Agent":"Mozilla/5.0"})
        if r.ok:
            return r.text
    except Exception:
        pass
    return ""

def parse_feed(url, limit=8):
    try:
        feed = feedparser.parse(url)
        out = []
        for e in feed.entries[:limit]:
            # 일부 피드엔 content:encoded가 있고 summary가 빈 경우가 있음
            content_html = ""
            for k in ("content", "summary_detail", "summary"):
                v = getattr(e, k, None)
                if isinstance(v, list) and v:
                    content_html = v[0].get("value") or ""
                    break
                if hasattr(v, "value"):
                    content_html = v.value or ""
                    break
                if isinstance(v, str):
                    content_html = v
                    break

            out.append({
                "title": getattr(e, "title", "") or "",
                "url": getattr(e, "link", "") or "",
                "summary": getattr(e, "summary", "") or "",
                "html": _fetch(getattr(e, "link", "")),
                "content_html": content_html,
            })
        return out
    except Exception:
        return []

def parse_category(category: str, sources: list):
    items = []
    for src in sources:
        items += parse_feed(src, limit=5)

    results = []
    for it in items:
        html = it.get("html") or it.get("content_html") or ""
        if not html:
            continue
        soup = BS(html, "html.parser")

        # 본문 문단 8개 정도만 요약용으로 취함
        ps = soup.find_all("p")
        text = " ".join(_textify(p) for p in ps[:8] if p)

        # 이미지 수집
        imgs = []
        for im in soup.find_all("img"):
            for k in IMG_ATTRS:
                v = im.get(k)
                if v and v not in imgs:
                    imgs.append(v)

        domain = urlparse(it.get("url") or "").netloc
        results.append({
            "title": it.get("title") or "",
            "url": it.get("url") or "",
            "domain": domain,
            "text": text,
            "images": imgs[:5],
            "html": html,
        })

    # 제품 추출
    products = extract_product_cards(results, limit=8)
    return results, products