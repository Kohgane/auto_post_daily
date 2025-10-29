# -*- coding: utf-8 -*-
"""
도메인 화이트리스트에서 기사 링크를 모아 본문을 굵게 추출.
- ENV:
  CRAWL_WHITELIST: "theverge.com,arstechnica.com,techcrunch.com,..." (콤마구분)
  CRAWL_MAX_PAGES: 40  (링크 최대 수집 수)
  CRAWL_MIN_CHARS: 800 (기사 한 편 최소 본문 길이)
  CRAWL_REQUIRE_IMAGE: true/false (이미지 없는 글 제외할지)
"""
import os, re, time
import requests
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup as BS

UA = {"User-Agent":"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36"}

def _html(url, timeout=12):
    try:
        r = requests.get(url, timeout=timeout, headers=UA, allow_redirects=True)
        if r.ok and "text/html" in r.headers.get("Content-Type",""):
            return r.text
    except Exception:
        return ""
    return ""

def _clean_text(html):
    s = BS(html or "", "html.parser")
    # 광고/노이즈 제거
    for bad in s.select("script,style,noscript,aside,nav,footer,form,iframe"):
        bad.decompose()
    # 본문 후보: article, main, [role=main], .content, .post, .article
    node = (s.find("article") or s.find("main") or s.find(attrs={"role":"main"})
            or s.select_one(".content,.post,.article") or s.body)
    texts=[]
    for p in node.find_all(["p","li"]):
        t = p.get_text(" ", strip=True)
        t = re.sub(r"\s+"," ", t)
        if len(t) >= 60:
            texts.append(t)
    text = "\n".join(texts)
    title = (s.title.get_text(strip=True) if s.title else "")[:160]
    og = s.find("meta", attrs={"property":"og:image"}) or s.find("meta", attrs={"name":"twitter:image"})
    img = (og.get("content") if og else "") or ""
    return title, text, img

def _links_from_root(root):
    html = _html(root)
    if not html: return []
    s = BS(html, "html.parser")
    links=set()
    for a in s.find_all("a", href=True):
        href = a["href"]
        if href.startswith("#"): continue
        href = urljoin(root, href)
        u = urlparse(href)
        if u.netloc and u.netloc.endswith(urlparse(root).netloc):
            # 기사스러운 URL만 힌트로 취사
            if re.search(r"/20\d{2}/|/news/|/story/|/article/", u.path):
                links.add(href.split("#")[0])
    return list(links)

def crawl_sources(category: str):
    wl = (os.getenv("CRAWL_WHITELIST") or "").strip()
    domains = [d.strip() for d in wl.split(",") if d.strip()]
    max_pages = int(os.getenv("CRAWL_MAX_PAGES","40"))
    min_chars = int(os.getenv("CRAWL_MIN_CHARS","800"))
    require_img = (os.getenv("CRAWL_REQUIRE_IMAGE","true").lower() == "true")

    out=[]
    seen=set()

    for dom in domains:
        root = "https://" + dom if not dom.startswith("http") else dom
        try:
            links = _links_from_root(root)[:max_pages]
        except Exception:
            links=[]
        for href in links:
            if href in seen: 
                continue
            seen.add(href)
            title, text, img = _clean_text(_html(href))
            if len(text) < min_chars: 
                continue
            if require_img and not img:
                continue
            out.append({"title": title, "text": text, "url": href, "image": img})
            # 충분히 모이면 조기 종료
            if len(out) >= 12 and sum(len(i["text"]) for i in out) > 6000:
                break
        if len(out) >= 12 and sum(len(i["text"]) for i in out) > 6000:
            break

    return out