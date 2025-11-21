# -*- coding: utf-8 -*-
import time, random, urllib.request, urllib.parse
from bs4 import BeautifulSoup

UA = "Mozilla/5.0 (compatible; AutoPoster/1.2)"

def _fetch(url, timeout=12) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")

def _absolutize(base, href):
    try:
        return urllib.parse.urljoin(base, href)
    except Exception:
        return href

def find_article_links(list_html: str, base_url: str, limit: int = 6):
    soup = BeautifulSoup(list_html, "html.parser")
    links = []
    selectors = ["article a", ".post a", ".entry a", "h2 a", "h3 a", "a[href]"]
    seen = set()
    for sel in selectors:
        for a in soup.select(sel):
            href = a.get("href")
            if not href: continue
            href = _absolutize(base_url, href)
            u = href.lower()
            if any(x in u for x in ["/tag/", "/tags/", "/category/", "/topics/", "/page/"]):
                continue
            txt = (a.get_text() or "").strip()
            if len(txt) < 4:  # 너무 짧으면 제외
                continue
            if href in seen: 
                continue
            seen.add(href)
            links.append(href)
            if len(links) >= limit:
                return links
    return links[:limit]

def summarize_html(html: str, max_len: int = 900) -> str:
    soup = BeautifulSoup(html, "html.parser")
    node = None
    for sel in ["article", "main", ".post", ".entry", ".content", "#content"]:
        node = soup.select_one(sel)
        if node: break
    text = (node.get_text(" ", strip=True) if node else soup.get_text(" ", strip=True)) or ""
    return text[:max_len]

def extract_open_graph(html: str, url: str) -> dict:
    soup = BeautifulSoup(html, "html.parser")
    ogt = soup.find("meta", property="og:title")
    ogi = soup.find("meta", property="og:image")
    ogd = soup.find("meta", property="og:description")
    
    # Better title extraction with multiple fallbacks
    title = None
    if ogt:
        title = ogt.get("content")
    if not title:
        # Try <title> tag
        title_tag = soup.find("title")
        if title_tag:
            title = title_tag.get_text(strip=True)
    if not title:
        # Try first h1
        h1 = soup.find("h1")
        if h1:
            title = h1.get_text(strip=True)
    if not title:
        # Last resort: extract domain name instead of full URL
        from urllib.parse import urlparse
        parsed = urlparse(url)
        title = parsed.netloc or url
    
    return {
        "title": title,
        "image": (ogi.get("content") if ogi else None),
        "desc":  (ogd.get("content") if ogd else None) or ""
    }

def crawl_sources(seeds: list[str], limit: int = 8, env_prefix: str = "") -> list[dict]:
    """시드 -> 목록 HTML -> 기사 링크들 -> 각 기사 본문 HTML까지 수집"""
    out = []
    seeds = seeds or []
    for base in seeds[:limit]:
        try:
            listing = _fetch(base)
            hrefs = find_article_links(listing, base, limit=3)
            time.sleep(0.3 + random.random()*0.4)
            if not hrefs:
                # Extract title and metadata even for listing page
                og = extract_open_graph(listing, base)
                out.append({
                    "url": base, 
                    "html": listing,
                    "title": og["title"],
                    "og_image": og["image"],
                    "text": summarize_html(listing)
                })
                continue
            for h in hrefs:
                try:
                    art = _fetch(h)
                    # Extract title and metadata for each article
                    og = extract_open_graph(art, h)
                    out.append({
                        "url": h, 
                        "html": art,
                        "title": og["title"],
                        "og_image": og["image"],
                        "text": summarize_html(art)
                    })
                    if len(out) >= limit: break
                    time.sleep(0.3 + random.random()*0.4)
                except Exception:
                    continue
        except Exception:
            continue
        if len(out) >= limit: break
    return out