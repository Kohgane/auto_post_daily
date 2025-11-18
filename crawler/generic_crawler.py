# -*- coding: utf-8 -*-
"""
Generic crawler helper (simplified). This file supplies a product-snippet extractor
and example crawl_sources wrapper that should be integrated into your crawler flow.
"""
from bs4 import BeautifulSoup as BS
import re, json, requests

def extract_product_snippet(html: str, base_url: str = None) -> dict:
    """
    Extract product-related snippet (title, buy_link, price, image) from given HTML.
    Returns dict or empty dict.
    """
    if not html:
        return {}
    try:
        soup = BS(html, "html.parser")
        # 1) JSON-LD structured data
        for script in soup.find_all("script", type="application/ld+json"):
            try:
                raw = script.string or ""
                data = json.loads(raw)
                candidates = data if isinstance(data, list) else [data]
                for item in candidates:
                    if not isinstance(item, dict):
                        continue
                    typ = item.get("@type") or item.get("type")
                    if isinstance(typ, list):
                        typ = typ[0]
                    if typ and "Product" in str(typ):
                        name = item.get("name") or item.get("headline")
                        offers = item.get("offers") or {}
                        link = None
                        price = None
                        if isinstance(offers, dict):
                            link = offers.get("url") or offers.get("availability") or None
                            price = offers.get("price")
                        elif isinstance(offers, list) and offers:
                            link = offers[0].get("url")
                            price = offers[0].get("price")
                        image = item.get("image")
                        return {"title": name, "buy_link": link, "price": price, "image": image}
            except Exception:
                continue

        # 2) OpenGraph meta fallback
        og_title = soup.find('meta', property='og:title')
        og_image = soup.find('meta', property='og:image')
        title = og_title.get('content') if og_title else None
        image = og_image.get('content') if og_image else None

        # 3) scan anchor tags for known shopping domains
        for a in soup.find_all('a', href=True):
            href = a['href']
            if any(k in href.lower() for k in ('amazon.', 'coupang', 'smartstore', 'store.naver', 'bestbuy', 'newegg')):
                text = a.get_text(strip=True) or title
                return {"title": text, "buy_link": href, "image": image}

        return {}
    except Exception as e:
        print(f"[extract_product_snippet error] {e}")
        return {}

# Example: integrate this into your crawl_sources implementation.
# In your existing crawler, when you fetch each article page, call extract_product_snippet(html, url)
# and if present, set item['buy_link'] and item['product'] accordingly.
