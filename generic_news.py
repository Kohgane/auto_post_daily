import os, tldextract
from .base import fetch, discover_links, extract_readable
from .filters import passes_quality

def _domain(url):
    ext = tldextract.extract(url)
    return f"{ext.domain}.{ext.suffix}" if ext.suffix else ext.domain

def _whitelisted(url, whitelist:set|None):
    if not whitelist: return True
    return _domain(url) in whitelist

def crawl_sources(seed_urls, limit=6, env_prefix:str|None=None):
    # Global env
    min_chars = int(os.environ.get("CRAWL_MIN_CHARS", "800"))
    require_image = os.environ.get("CRAWL_REQUIRE_IMAGE", "false").lower() == "true"
    wl = os.environ.get("CRAWL_WHITELIST", "")
    whitelist = set([x.strip() for x in wl.split(",") if x.strip()]) if wl else None

    # Per-category env overrides: e.g., TRAVEL_MIN_CHARS=1200, TRAVEL_REQUIRE_IMAGE=true, TRAVEL_WHITELIST=...
    if env_prefix:
        p = env_prefix.upper()
        min_chars = int(os.environ.get(f"{p}_MIN_CHARS", str(min_chars)))
        require_image = os.environ.get(f"{p}_REQUIRE_IMAGE", str(require_image)).lower() == "true"
        wl2 = os.environ.get(f"{p}_WHITELIST", "")
        if wl2:
            whitelist = set([x.strip() for x in wl2.split(",") if x.strip()])

    results = []
    for url in seed_urls:
        try:
            html = fetch(url)
            for link in discover_links(html, url)[:limit*4]:
                if not _whitelisted(link, whitelist): continue
                try:
                    h2 = fetch(link)
                    read = extract_readable(h2, link)
                    if passes_quality(read, require_image=require_image, min_chars=min_chars):
                        results.append({"url": link, "html": read})
                        if len(results) >= limit: return results
                except Exception:
                    continue
        except Exception:
            continue
    return results[:limit]
