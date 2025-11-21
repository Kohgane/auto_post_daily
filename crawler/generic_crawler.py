# -*- coding: utf-8 -*-
from bs4 import BeautifulSoup as BS
import json, re

SHOP_DOMAINS = (
    "amazon.", "coupang", "smartstore", "store.naver", "bestbuy", "newegg",
    "bhphotovideo", "stockx.com", "ebay.com", "rakuten.co.jp", "mercari.com",
    "billys-tokyo", "billys-tokyo.com", "billys-tokyo.net", "size.co.uk", "goat.com"
)

_PRICE_RE = re.compile(r"(\$[\d,]+(\.\d{1,2})?|\d{3,}[,\.\d]*\s*원|¥\s?[\d,]+)", re.I)

def extract_product_snippet(html, base_url=None):
    """
    Return dict: {title, buy_link, price, image} if found, else {}.
    """
    if not html:
        return {}
    try:
        soup = BS(html, "html.parser")
        # JSON-LD Product
        for script in soup.find_all("script", type="application/ld+json"):
            try:
                raw = script.string or ""
                data = json.loads(raw)
                items = data if isinstance(data, list) else [data]
                for item in items:
                    if not isinstance(item, dict): continue
                    typ = item.get("@type") or item.get("type")
                    if isinstance(typ, list): typ = typ[0]
                    if typ and "Product" in str(typ):
                        name = item.get("name") or item.get("headline")
                        offers = item.get("offers") or {}
                        link, price = None, None
                        if isinstance(offers, dict):
                            link = offers.get("url") or offers.get("availability") or None
                            price = offers.get("price")
                        elif isinstance(offers, list) and offers:
                            link = offers[0].get("url"); price = offers[0].get("price")
                        image = item.get("image")
                        return {"title": name, "buy_link": link, "price": price, "image": image}
            except Exception:
                pass
        # OG/Twitter fallback
        title = None
        og_title = soup.find("meta", property="og:title")
        if og_title: title = og_title.get("content")
        image = None
        for sel in [
            ("meta", {"property": "og:image"}),
            ("meta", {"name": "image"}),
            ("meta", {"name": "twitter:image"}),
            ("meta", {"name": "twitter:image:src"}),
            ("link", {"rel": "image_src"})
        ]:
            tag = soup.find(*sel)
            if tag:
                image = tag.get("content") or tag.get("href")
                if image: break
        # price heuristics
        price = None
        m = _PRICE_RE.search(soup.get_text(" ", strip=True))
        if m: price = m.group(1)
        # anchor scan
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if any(k in href.lower() for k in SHOP_DOMAINS):
                text = a.get_text(strip=True) or title
                return {"title": text, "buy_link": href, "price": price, "image": image}
        return {}
    except Exception as e:
        print(f"[extract_product_snippet error] {e}")
        return {}

def extract_additional_text(html, max_paragraphs=8):
    out = []
    try:
        soup = BS(html or "", "html.parser")
        for p in soup.find_all(["p","li"]):
            t = p.get_text(" ", strip=True)
            if t and len(t) > 40:
                out.append(t)
            if len(out) >= max_paragraphs: break
    except Exception:
        pass
    return "\n".join(out)

"""
Integration:
After fetching a page, call:
  snippet = extract_product_snippet(page_html, page_url)
  if snippet:
      item['buy_link'] = snippet.get('buy_link')
      item['product'] = snippet.get('title')
      item['price'] = snippet.get('price')
      if snippet.get('image') and not item.get('image'):
          item['image'] = snippet['image']
  item['extra_text'] = extract_additional_text(page_html)
"""

def crawl_sources(category: str, limit: int = 8) -> list:
    """
    Main entry point for crawling sources based on category.
    Uses generic_news crawler with category-specific feed URLs.
    
    Args:
        category: Category name (e.g., 'tech', 'crypto', 'fashion')
        limit: Maximum number of items to return
        
    Returns:
        List of crawled items with title, url, html, text, og_image
    """
    try:
        from content.category_config import BASE_SOURCES
        from crawler.generic_news import crawl_sources as news_crawl
        
        # Get feed URLs for this category
        seeds = BASE_SOURCES.get(category.lower(), [])
        
        if not seeds:
            # If no specific sources, return empty
            print(f"[crawl_sources] No sources configured for category: {category}")
            return []
        
        # Use generic_news crawler
        results = news_crawl(seeds, limit=limit)
        
        # Enrich with product snippets if available
        for item in results:
            if item.get("html"):
                snippet = extract_product_snippet(item["html"])
                if snippet:
                    if snippet.get("buy_link"):
                        item["buy_link"] = snippet["buy_link"]
                    if snippet.get("title") and not item.get("title"):
                        item["title"] = snippet["title"]
                    if snippet.get("price"):
                        item["price"] = snippet["price"]
                    if snippet.get("image") and not item.get("og_image"):
                        item["og_image"] = snippet["image"]
                
                # Add extra text if not already present
                if not item.get("text"):
                    item["extra_text"] = extract_additional_text(item["html"])
        
        return results
        
    except Exception as e:
        print(f"[crawl_sources] Error: {e}")
        return []
