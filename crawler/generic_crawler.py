# -*- coding: utf-8 -*-
"""
Generic crawler helper.
Provide extract_product_snippet(html, base_url=None) to extract product/buy links.
Integrate this into your crawl_sources() implementation after fetching each article page.
"""
from bs4 import BeautifulSoup as BS
import json

def extract_product_snippet(html: str, base_url: str = None) -> dict:
    """
    Extract product snippet (title, buy_link, price, image) from HTML.
    Order:
      1) JSON-LD schema.org Product (offers.url, image, price)
      2) OpenGraph fallback (og:title, og:image)
      3) Anchor to known shopping domains (amazon, coupang, smartstore, bestbuy, newegg)
    """
    if not html:
        return {}
    try:
        soup = BS(html, "html.parser")
        # 1) JSON-LD
        for script in soup.find_all("script", type="application/ld+json"):
            try:
                raw = script.string or ""
                data = json.loads(raw)
                items = data if isinstance(data, list) else [data]
                for item in items:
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
        # 2) OG fallback
        og_title = soup.find('meta', property='og:title')
        og_image = soup.find('meta', property='og:image')
        title = og_title.get('content') if og_title else None
        image = og_image.get('content') if og_image else None
        # 3) Anchors to shops (expanded list)
        for a in soup.find_all('a', href=True):
            href = a['href']
            shop_domains = (
                'amazon.', 'coupang', 'smartstore', 'store.naver', 'bestbuy', 'newegg', 
                'bhphotovideo', 'billys-tokyo.com', 'size.co.uk', 'stockx.com', 
                'ebay.com', 'rakuten.co.jp', 'mercari.com'
            )
            if any(k in href.lower() for k in shop_domains):
                text = a.get_text(strip=True) or title
                return {"title": text, "buy_link": href, "image": image}
        return {}
    except Exception as e:
        print(f"[extract_product_snippet error] {e}")
        return {}

"""
Integration note (example):
def crawl_sources(category: str) -> list[dict]:
    items = []
    ... # seed list, fetch list pages, collect article URLs
    for url in article_urls:
        html = fetch(url)
        item = parse_article_to_item(html, url)  # your existing logic
        snippet = extract_product_snippet(html, url)
        if snippet:
            if snippet.get('buy_link'): item['buy_link'] = snippet['buy_link']
            if snippet.get('title'): item['product'] = snippet['title']
            if snippet.get('price'): item['price'] = snippet['price']
            if snippet.get('image') and not item.get('image'): item['image'] = snippet['image']
        items.append(item)
    return items
"""
