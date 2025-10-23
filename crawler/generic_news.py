from .base import fetch, discover_links, extract_readable

def crawl_sources(seed_urls, limit=5):
    results = []
    for url in seed_urls:
        try:
            html = fetch(url)
            for link in discover_links(html, url)[:limit]:
                try:
                    h2 = fetch(link)
                    results.append({"url": link, "html": extract_readable(h2, link)})
                except Exception:
                    continue
        except Exception:
            continue
    return results[:limit]
