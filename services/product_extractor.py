# -*- coding: utf-8 -*-
import re, urllib.parse as U
from bs4 import BeautifulSoup as BS
from services.affiliates import ensure_affiliate

PRICE_RE = re.compile(r"(\$?\d{1,3}(?:,\d{3})*(?:\.\d{2})?|\d{3,6}\s?원)")
IMG_ATTRS = ("src","data-src","data-lazy","data-original")

ECOM_DOMAINS = (
    "amazon.", "coupang", "smartstore", "musinsa", "11st.", "gmarket", "ssg",
    "wemakeprice", "danawa", "auctions.", "rakuten.", "yodobashi", "bhphotovideo",
    "adorama", "bestbuy", "newegg",
)
def _first_img(html):
    try:
        soup = BS(html or "", "html.parser")
        im = soup.find("img")
        if not im: return None
        for k in IMG_ATTRS:
            v = im.get(k)
            if v: return v
    except Exception:
        return None

def extract_product_cards(crawled_items, limit=8):
    cards = []
    for it in crawled_items or []:
        html = it.get("html") or ""
        url = it.get("url") or ""
        title = it.get("title") or ""
        soup = BS(html, "html.parser")
        for a in soup.find_all("a", href=True):
            href = a["href"]
            href = ensure_affiliate(href)
            if href.startswith("#"): continue
            if href.startswith("/"): 
                # 상대경로는 원문 사이트 내부일 가능성↑ → 스킵
                continue
            host = U.urlparse(href).netloc.lower()
            if any(k in host for k in ["amazon.","coupang","smartstore","musinsa","11st","gmarket","ssg","wemakeprice"]):
                txt = (a.get_text(" ", strip=True) or title)[:120]
                price_match = PRICE_RE.search(a.get_text(" ", strip=True) or "")
                price = price_match.group(0) if price_match else None
                img = _first_img(str(a)) or it.get("og_image") or it.get("images",[None])[0]
                cards.append({"href": href, "img": img, "title": txt, "price": price})
                if len(cards) >= limit: return cards
    # 모자라면 기사 첫 이미지로라도 채움(링크는 원문)
    for it in crawled_items or []:
        if len(cards) >= limit: break
        cards.append({
            "href": it.get("url"), 
            "img": it.get("og_image") or (it.get("images") or [None])[0],
            "title": (it.get("title") or "Pick")[:120],
            "price": None
        })
    return cards[:limit]