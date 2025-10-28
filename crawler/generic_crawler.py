# -*- coding: utf-8 -*-
import re, time, random, html, hashlib
import requests, feedparser
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup as BS

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) AutoPoster/1.0 Chrome/120 Safari/537.36"
SESS = requests.Session()
SESS.headers.update({"User-Agent": UA, "Accept": "text/html,application/xhtml+xml,application/xml"})

def _clean_url(u):
    try:
        p = urlparse(u)
        return f"{p.scheme}://{p.netloc}{p.path}"
    except Exception:
        return u

def _fetch(u, timeout=15):
    r = SESS.get(u, timeout=timeout)
    r.raise_for_status()
    ct = (r.headers.get("content-type") or "").lower()
    txt = r.text
    if "charset=iso-8859-1" in ct and isinstance(r.content, (bytes, bytearray)):
        txt = r.content.decode("utf-8", "ignore")
    return txt

def _readability_html(html_text, base_url):
    # 매우 가벼운 본문 추출(신문기사/블로그 공통)
    soup = BS(html_text, "html.parser")

    # 제거
    for s in soup(["script","style","noscript","iframe"]): s.decompose()

    # 대표 이미지 후보
    og = soup.find("meta", {"property":"og:image"}) or soup.find("meta", {"name":"og:image"})
    og_image = og.get("content") if og else None
    if og_image and og_image.startswith("//"): og_image = "https:" + og_image

    # 본문 컨테이너 휴리스틱
    cand = None
    for sel in ["article", "main", "[role='main']", ".article", ".post", "#content", ".entry-content", ".content"]:
        cand = soup.select_one(sel)
        if cand: break
    root = cand or soup.body or soup

    # 글 텍스트/첫 이미지
    imgs = []
    for im in root.select("img"):
        src = im.get("src") or im.get("data-src") or im.get("data-lazy-src")
        if not src: continue
        if src.startswith("//"): src = "https:" + src
        if src.startswith("/"): src = urljoin(base_url, src)
        imgs.append(src)
    text = root.get_text(" ", strip=True)
    html_out = str(root)

    # 제목
    title = (soup.title.string if soup.title else "") or ""
    mt = soup.find("meta", {"property":"og:title"}) or soup.find("meta", {"name":"og:title"})
    if mt and mt.get("content"): title = mt["content"]

    return {
        "title": title.strip()[:200],
        "html": html_out,
        "text": text,
        "images": imgs,
        "og_image": og_image,
    }

def crawl_urls(urls, min_items=8, max_pages=24):
    out = []
    for u in urls[:max_pages]:
        try:
            if u.endswith(".xml") or "/feed" in u or "rss" in u:
                fp = feedparser.parse(u)
                for e in fp.entries[:6]:
                    link = e.get("link")
                    if not link: continue
                    try:
                        h = _fetch(link)
                        art = _readability_html(h, link)
                        art["url"] = _clean_url(link)
                        out.append(art)
                    except Exception:
                        continue
            else:
                h = _fetch(u)
                art = _readability_html(h, u)
                art["url"] = _clean_url(u)
                out.append(art)
        except Exception:
            continue
        if len(out) >= max_pages: break
    # 유일화
    seen, uniq = set(), []
    for it in out:
        k = _clean_url(it.get("url") or it.get("title"))
        if k in seen: continue
        seen.add(k); uniq.append(it)
    return uniq[:max_pages]

def crawl_with_queries(base_urls, queries, min_chars=1800, max_pages=24):
    """부족하면 쿼리를 확장하며 더 긁어오는 루프"""
    results = []
    def _agg_chars(items):
        return sum(len((it.get("text") or "")) for it in items)

    # 1차: 기본 URL들
    results.extend(crawl_urls(base_urls, max_pages=max_pages//2))

    # 2차: 검색/카테고리 URL 조합(휴리스틱)
    q_variants = list(dict.fromkeys(queries))  # uniq
    for q in q_variants:
        guess = []
        qk = q.replace(" ", "+")
        for b in base_urls:
            # 간단한 카테고리/검색 경로 추측
            if b.rstrip("/").endswith("/feed"): b = b.rsplit("/feed",1)[0]
            guess.append(f"{b.rstrip('/')}/search/{qk}")
            guess.append(f"{b.rstrip('/')}/tag/{qk}")
            guess.append(f"{b.rstrip('/')}/category/{qk}")
        results.extend(crawl_urls(guess, max_pages=6))
        if _agg_chars(results) >= min_chars: break

    # 3차: 한글/영문 키워드 섞어서 추가 시도
    if _agg_chars(results) < min_chars:
        extra = []
        for q in q_variants:
            extra += [q+" 리뷰", q+" 가이드", q+" 추천", q+" 후기", q+" 비교",
                      q+" review", q+" guide", q+" best", q+" vs", q+" tips"]
        for chunk in [extra[i:i+6] for i in range(0, len(extra), 6)]:
            results.extend(crawl_with_queries(base_urls, chunk, min_chars=0, max_pages=6))
            if _agg_chars(results) >= min_chars: break

    # 마무리 정리
    uniq = []
    seen = set()
    for it in results:
        u = _clean_url(it.get("url") or "")
        if not u or u in seen: continue
        seen.add(u); uniq.append(it)
    return uniq[:max_pages]