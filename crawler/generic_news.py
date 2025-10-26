# crawler/generic_news.py
import time, random, urllib.request, urllib.parse, re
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

def find_article_links(list_html: str, base_url: str, limit: int = 8):
    soup = BeautifulSoup(list_html, "html.parser")
    links = set()
    # 흔한 패턴들
    selectors = ["article a", ".post a", ".entry a", "h2 a", "h3 a", "a[href]"]
    for sel in selectors:
        for a in soup.select(sel):
            href = a.get("href")
            if not href: continue
            href = _absolutize(base_url, href)
            # 리스트/카테고리/태그/페이지네이션 등은 대략 제외
            if any(x in href.lower() for x in ["/tag/", "/tags/", "/category/", "/topics/", "/page/"]):
                continue
            # 링크 텍스트 길이가 너무 짧으면 패스
            if len((a.get_text() or "").strip()) < 4:
                continue
            links.add(href)
            if len(links) >= limit: break
        if len(links) >= limit: break
    return list(links)[:limit]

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
    ogd = soup.find("meta", property="og:description")
    ogi = soup.find("meta", property="og:image")
    return {
        "title": (ogt.get("content") if ogt else None) or url,
        "desc":  (ogd.get("content") if ogd else None) or "",
        "image": (ogi.get("content") if ogi else None)
    }

def crawl_sources(seeds: list[str], limit: int = 6, env_prefix: str = "") -> list[dict]:
    """시드 페이지 -> 기사 링크 추출 -> 기사 본문 fetch까지 수행"""
    out = []
    seeds = seeds or []
    for base in seeds[:limit]:
        try:
            listing = _fetch(base)
            article_links = find_article_links(listing, base, limit=3)
            time.sleep(0.3 + random.random()*0.4)
            if not article_links:
                # 리스트 자체라도 저장 (최소 1건)
                out.append({"url": base, "html": listing})
                continue
            for href in article_links:
                try:
                    article_html = _fetch(href)
                    out.append({"url": href, "html": article_html})
                    if len(out) >= limit: break
                    time.sleep(0.3 + random.random()*0.4)
                except Exception:
                    continue
        except Exception:
            continue
        if len(out) >= limit: break
    return out
