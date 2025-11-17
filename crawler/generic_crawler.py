# -*- coding: utf-8 -*-
"""
강화 버전:
- 화이트리스트가 비어도 기본 도메인 세트 사용
- 홈이 빈약하면 /feed, /rss, /sitemap.xml 추적
- 본문 후보 폭넓게 선정 + 최소길이/이미지 조건 완화 옵션 지원
- 재사용을 위해 run() 파라미터화
ENV:
  CRAWL_WHITELIST: "theverge.com,arstechnica.com,techcrunch.com"
  CRAWL_MAX_PAGES: 40
  CRAWL_MIN_CHARS: 800
  CRAWL_REQUIRE_IMAGE: true|false
"""
import os, re, requests
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup as BS

UA = {"User-Agent":"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36"}

DEFAULT_DOMAINS = [
    "theverge.com","arstechnica.com","techcrunch.com","thenextweb.com",
    "wired.com","engadget.com","cnet.com","digitaltrends.com",
]

# snippet: extract buy_link and product info from page
from bs4 import BeautifulSoup as BS
import re, requests, json

def extract_product_snippet(html, base_url):
    soup = BS(html, "html.parser")
    # 1) JSON-LD structured data
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or "{}")
            if isinstance(data, dict):
                if data.get("@type") in ("Product",):
                    offers = data.get("offers") or {}
                    link = offers.get("url") or data.get("url")
                    if link:
                        return {"title": data.get("name"), "buy_link": link, "price": offers.get("price")}
        except Exception:
            pass
    # 2) scan for anchor links pointing to shopping sites
    for a in soup.find_all("a", href=True):
        href = a['href']
        if any(k in href for k in ("amazon.", "coupang", "smartstore", "bestbuy", "newegg")):
            return {"title": a.get_text(strip=True) or None, "buy_link": href}
    return {}

def _get(url, timeout=12):
    try:
        r = requests.get(url, headers=UA, timeout=timeout, allow_redirects=True)
        if r.ok and "text/html" in r.headers.get("Content-Type",""):
            return r.text
    except Exception:
        pass
    return ""

def _clean_text(html):
    s = BS(html or "", "html.parser")
    # 노이즈 제거
    for bad in s.select("script,style,noscript,aside,nav,footer,form,iframe"):
        bad.decompose()
    node = (s.find("article") or s.find("main") or s.find(attrs={"role":"main"})
            or s.select_one(".entry-content,.post-content,.content,.article,.post") or s.body)
    texts=[]
    for p in node.find_all(["p","li"]):
        t = re.sub(r"\s+"," ", p.get_text(" ", strip=True))
        if len(t) >= 60:
            texts.append(t)
    text = "\n".join(texts)
    title = (s.title.get_text(strip=True) if s.title else "")[:160]
    og = s.find("meta", attrs={"property":"og:image"}) or s.find("meta", attrs={"name":"twitter:image"})
    img = (og.get("content") if og else "") or ""
    return title, text, img

def _links_from_root(root):
    html = _get(root)
    links=set()
    if html:
        s = BS(html, "html.parser")
        for a in s.find_all("a", href=True):
            href = urljoin(root, a["href"])
            u = urlparse(href)
            if not u.scheme or not u.netloc: continue
            if not u.netloc.endswith(urlparse(root).netloc): continue
            if re.search(r"/20\d{2}/|/news/|/story/|/article/", u.path):
                links.add(href.split("#")[0])
    # 보조 진입점: /feed, /rss, /sitemap.xml
    for tail in ("/feed", "/rss", "/sitemap.xml"):
        h = _get(root.rstrip("/") + tail)
        if not h: continue
        s = BS(h, "html.parser")
        for a in s.find_all("a", href=True):
            href = urljoin(root, a["href"])
            u = urlparse(href)
            if u.scheme and u.netloc and u.netloc.endswith(urlparse(root).netloc):
                if re.search(r"/20\d{2}/|/news/|/story/|/article/", u.path):
                    links.add(href.split("#")[0])
    return list(links)

def run(domains=None, max_pages=40, min_chars=800, require_img=True):
    domains = domains or DEFAULT_DOMAINS
    out=[]; seen=set(); total_chars=0
    for dom in domains:
        root = "https://" + dom if not dom.startswith("http") else dom
        links = _links_from_root(root)[:max_pages]
        for href in links:
            if href in seen: continue
            seen.add(href)
            html = _get(href)
            if not html: continue
            title, text, img = _clean_text(html)
            if len(text) < min_chars: continue
            if require_img and not img: continue
            out.append({"title": title, "text": text, "url": href, "image": img})
            total_chars += len(text)
            if len(out) >= 12 and total_chars > 6000:
                return out
    return out

def crawl_sources(category: str):
    wl = [d.strip() for d in (os.getenv("CRAWL_WHITELIST") or "").split(",") if d.strip()]
    domains = wl or DEFAULT_DOMAINS
    max_pages = int(os.getenv("CRAWL_MAX_PAGES","40"))
    min_chars = int(os.getenv("CRAWL_MIN_CHARS","800"))
    require_img = (os.getenv("CRAWL_REQUIRE_IMAGE","true").lower() == "true")
    return run(domains, max_pages, min_chars, require_img)
