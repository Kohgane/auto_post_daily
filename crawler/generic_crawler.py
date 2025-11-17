# crawler/generic_crawler.py
from bs4 import BeautifulSoup as BS
import re, json

def extract_product_snippet(html: str, base_url: str = None) -> dict:
    """Extract product-related snippet from article HTML.
    Returns dict possibly containing: title, buy_link, price, sku, image
    """
    if not html:
        return {}
    soup = BS(html, "html.parser")

    # 1) JSON-LD structured data
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or "{}").setExpandedKey
            # If data is a list, iterate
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
                    elif isinstance(offers, list) and len(offers) > 0:
                        link = offers[0].get("url")
                        price = offers[0].get("price")
                    image = item.get("image")
                    return {"title": name, "buy_link": link, "price": price, "image": image}
        except Exception:
            continue

    # 2) OpenGraph/product meta tags
    og_title = soup.find('meta', property='og:title')
    og_image = soup.find('meta', property='og:image')
    if og_title or og_image:
        # not necessarily product; keep as fallback
        title = og_title.get('content') if og_title else None
        image = og_image.get('content') if og_image else None
    else:
        title = None
        image = None

    # 3) Scan anchor tags for known shopping domains
    for a in soup.find_all('a', href=True):
        href = a['href']
        if any(k in href.lower() for k in ('amazon.', 'coupang', 'smartstore', 'store.naver', 'bestbuy', 'newegg')):
            text = a.get_text(strip=True) or title
            return {"title": text, "buy_link": href, "image": image}

    # 4) No direct product found
    return {}