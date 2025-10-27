# -*- coding: utf-8 -*-
def hero_from_crawled(items):
    # OG 이미지 추출 시도
    from crawler.generic_news import extract_open_graph
    for it in (items or []):
        try:
            og = extract_open_graph(it.get("html",""), it.get("url",""))
            if og.get("image"):
                return og["image"]
        except Exception:
            continue
    return None

def gallery_from_crawled(items, limit=3):
    urls = []
    from bs4 import BeautifulSoup as BS
    for it in (items or []):
        try:
            soup = BS(it.get("html",""), "html.parser")
            for img in soup.select("img"):
                src = img.get("src") or img.get("data-src")
                if src and src.startswith("http"):
                    urls.append(src)
                    if len(urls) >= limit:
                        return urls
        except Exception:
            continue
    return urls[:limit]
