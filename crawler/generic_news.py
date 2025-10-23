import os, tldextract
from .base import fetch, discover_links, extract_readable
from .filters import passes_quality
def _domain(url):
    ext = tldextract.extract(url)
    return f"{ext.domain}.{ext.suffix}" if ext.suffix else ext.domain
def _whitelisted(url, whitelist:set|None):
    if not whitelist:
        return True
    d = _domain(url)
    return (d in whitelist)
def crawl_sources(seed_urls, limit=5):
    min_chars = int(os.environ.get("CRAWL_MIN_CHARS", "800"))
    require_image = os.environ.get("CRAWL_REQUIRE_IMAGE", "false").lower() == "true"
    wl = os.environ.get("CRAWL_WHITELIST", "")
    whitelist = set([x.strip() for x in wl.split(",") if x.strip()]) if wl else None
    results = []
    for url in seed_urls:
        try:
            html = fetch(url)
            for link in discover_links(html, url)[:limit*3]:
                if not _whitelisted(link, whitelist):
                    continue
                try:
                    h2 = fetch(link)
                    readable = extract_readable(h2, link)
                    if passes_quality(readable, require_image=require_image, min_chars=min_chars):
                        results.append({"url": link, "html": readable})
                        if len(results) >= limit:
                            return results
                except Exception:
                    continue
        except Exception:
            continue
    return results[:limit]
