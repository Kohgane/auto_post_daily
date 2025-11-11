# -*- coding: utf-8 -*-
"""
Enhanced generators.py
- Translation: GCP -> Papago -> fallback
- Summarization: dedupe, head+mid strategy, length guard
- Product cards: stronger relevance check, image validation, placeholders
- Template: content/templates used, post_url support (for absolute anchors)
"""
from __future__ import annotations
import os
import re
import json
import base64
import logging
import requests
from datetime import datetime
from typing import List, Dict, Optional
from bs4 import BeautifulSoup as BS
from jinja2 import Environment, FileSystemLoader

logger = logging.getLogger("generators")
logger.setLevel(os.getenv("LOG_LEVEL", "INFO"))

# Template dir -> content/templates
TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), "templates")
env = Environment(loader=FileSystemLoader(TEMPLATE_DIR))

# optional imports (safe fallbacks)
try:
    from services.recommender import recommend_products as _recommend_products
except Exception:
    def _recommend_products(category, crawled, topic=None, region="KR", limit=8):
        return []

try:
    from services.cloudi import upload_remote as _upload_remote
except Exception:
    def _upload_remote(url: str) -> Optional[str]:
        return None

# optional GCP translate
try:
    from google.cloud import translate_v2 as translate
    _HAS_GCP = True
except Exception:
    _HAS_GCP = False

HEADERS = {"User-Agent": "Mozilla/5.0 (auto_post_daily)"}

# --- util functions ---
def _gcp_creds_from_env() -> Optional[dict]:
    c = os.getenv("GCP_CREDENTIALS_JSON_B64")
    if not c:
        return None
    try:
        return json.loads(base64.b64decode(c))
    except Exception:
        return None

_translate_client = None
def _translate_gcp(text: str) -> str:
    global _translate_client
    if not text or not _HAS_GCP:
        return ""
    try:
        if _translate_client is None:
            from google.oauth2.service_account import Credentials as SACreds
            creds_info = _gcp_creds_from_env()
            if not creds_info:
                return ""
            creds = SACreds.from_service_account_info(creds_info)
            _translate_client = translate.Client(credentials=creds)
        res = _translate_client.translate(text, target_language="ko")
        return (res or {}).get("translatedText") or ""
    except Exception as e:
        logger.debug("GCP translate failed: %s", e)
        return ""

def _translate_papago(text: str) -> str:
    pid = os.getenv("PAPAGO_CLIENT_ID")
    psec = os.getenv("PAPAGO_CLIENT_SECRET")
    if not text or not pid or not psec:
        return ""
    try:
        r = requests.post(
            "https://openapi.naver.com/v1/papago/n2mt",
            headers={"X-Naver-Client-Id": pid, "X-Naver-Client-Secret": psec},
            data={"source": "en", "target": "ko", "text": text},
            timeout=10
        )
        j = r.json()
        return (j.get("message") or {}).get("result", {}).get("translatedText", "") or ""
    except Exception as e:
        logger.debug("Papago translate failed: %s", e)
        return ""

def _to_korean(text: str) -> str:
    if not text:
        return ""
    # 1) GCP
    out = _translate_gcp(text)
    if out:
        return out
    # 2) Papago
    out = _translate_papago(text)
    if out:
        return out
    # 3) fallback: naive sentence-level partial translation (keep english but mark)
    # Best-effort: return empty to let caller fallback to english summary with marker
    return ""

def _slugify(s: str) -> str:
    s = (s or "").strip().lower()
    s = re.sub(r"[^a-z0-9\- ]+", "", s)
    s = re.sub(r"\s+", "-", s)
    s = re.sub(r"-+", "-", s).strip("-")
    return s or "post"

def _slug_id(s: str) -> str:
    s = (s or "").strip().lower()
    s = re.sub(r"[^a-z0-9\- ]+", "", s)
    s = re.sub(r"\s+", "-", s)
    s = re.sub(r"-+", "-", s).strip("-")
    return s or "sec"

def _auto_anchorize_headings(html: str) -> str:
    try:
        soup = BS(html or "", "html.parser")
        for tag in soup.find_all(["h2", "h3"]):
            txt = tag.get_text(" ", strip=True)
            if not txt:
                continue
            hid = tag.get("id") or _slug_id(txt)
            tag["id"] = hid
            a = soup.new_tag("a", href=f"#{hid}")
            a["style"] = "cursor:pointer;text-decoration:none;color:inherit;"
            a.string = txt
            tag.clear()
            tag.append(a)
        return str(soup)
    except Exception as e:
        logger.debug("anchorize failed: %s", e)
        return html

def _textify(html: str) -> str:
    try:
        return BS(html or "", "html.parser").get_text(" ", strip=True)
    except Exception:
        return ""

def _brief(txt: str, n: int = 900) -> str:
    if not txt:
        return ""
    t = re.sub(r"\s+"," ", txt or "").strip()
    return (t[:n]+"…") if len(t)>n else t

def _clean_site_suffix(s: str) -> str:
    return re.sub(r"\s*[\|\-–—]\s*[A-Z][A-Za-z0-9 .]{2,}$", "", (s or "").strip())

def _auto_title(category: str, crawled_titles: List[str]) -> str:
    cand = sorted([_clean_site_suffix(t or "") for t in crawled_titles if t], key=len, reverse=True)
    topic = (cand[0] if cand else "").strip()
    cat = (category or "auto").strip().capitalize()
    out_title = f"{topic} — {cat}" if topic else f"{cat} — What Matters Now"
    # remove trailing auto-like suffixes
    out_title = re.sub(r"\s*—\s*auto\b", "", out_title, flags=re.IGNORECASE).strip()
    # strip any accidental trailing hyphens/spaces
    return out_title

def _fallback_crawl_run(_crawl_run_func, wl_list, *, max_pages=60, min_chars=200, require_img=False):
    if _crawl_run_func is None:
        return []
    try:
        return _crawl_run_func(whitelist=wl_list, max_pages=max_pages, min_chars=min_chars, require_img=require_img)
    except TypeError:
        pass
    try:
        return _crawl_run_func(allowed_domains=wl_list, max_pages=max_pages, min_chars=min_chars, require_image=require_img)
    except TypeError:
        pass
    try:
        return _crawl_run_func(wl_list or [], max_pages, min_chars, require_img)
    except Exception:
        return []

def _first_img_src(html_text: str) -> Optional[str]:
    if not html_text:
        return None
    try:
        img = BS(html_text, "html.parser").find("img")
        return img.get("src") if img and img.get("src") else None
    except Exception:
        return None

def _og_image_from_sources(sources: List[Dict]) -> Optional[str]:
    for s in (sources or []):
        og = (s.get("og") or {})
        if og.get("image"):
            return og["image"]
    return None

def _cloudinary_upload_url(url: str) -> Optional[str]:
    try:
        cdn = _upload_remote(url)
        if cdn:
            return cdn
    except Exception:
        pass
    return None

def _is_image_valid(url: str, timeout: int = 5) -> bool:
    if not url:
        return False
    try:
        r = requests.head(url, timeout=timeout, allow_redirects=True, headers=HEADERS)
        if r.status_code >= 400:
            return False
        ctype = r.headers.get("Content-Type", "")
        return ctype.startswith("image")
    except Exception:
        return False

def _ensure_product_images(cards: List[Dict], crawled_sources: List[Dict]) -> List[Dict]:
    if not cards:
        return []
    og_img = _og_image_from_sources(crawled_sources) or ""
    fixed = []
    for it in cards:
        it = dict(it)  # copy
        img = (it.get("image") or "").strip()
        # try cloudinary -> validate -> fallback to og
        if img:
            if not _is_image_valid(img) and og_img:
                img = og_img
        else:
            img = og_img or ""
        if img:
            cdn = _cloudinary_upload_url(img)
            it["image"] = cdn or img
        else:
            it["image"] = it.get("image") or "https://via.placeholder.com/220x160?text=No+Image"
        # ensure title
        if not it.get("title"):
            it["title"] = "추천 제품"
        # ensure btn text
        if not it.get("btn_text"):
            it["btn_text"] = "상세보기" if it.get("url") else "자세히 보기"
        fixed.append(it)
    return fixed

def _summarize_sentences(text: str, k: int = 6) -> str:
    if not text:
        return ""
    sents = re.split(r'(?<=[.!?])\s+', text.strip())
    sents = [s.strip() for s in sents if len(s.strip()) > 20]
    # dedupe keeping order
    seen = set()
    uniq = []
    for s in sents:
        key = re.sub(r'\s+',' ', s).strip()
        if key not in seen:
            seen.add(key)
            uniq.append(key)
    sents = uniq
    if not sents:
        return ""
    head_count = max(2, k // 2)
    head = sents[:head_count]
    mid_start = len(sents) // 2
    mid = sents[mid_start: mid_start + (k - len(head))]
    pick = (head + mid)[:k]
    return " ".join(pick)

# --- main build_post ---
def build_post(category: str, cfg: Optional[Dict] = None) -> Dict:
    cat = (category or "auto").strip().lower()

    # crawler attempt
    try:
        from crawler.generic_crawler import crawl_sources as _crawl
        from crawler.generic_crawler import run as _crawl_run
    except Exception:
        def _crawl(_x): return []
        def _crawl_run(*args, **kw): return []

    crawled = []
    try:
        crawled = _crawl(cat) or []
    except Exception as e:
        logger.debug("crawl_sources failed: %s", e)
    if len(crawled) < 8:
        crawled += (_fallback_crawl_run(_crawl_run, None, max_pages=80, min_chars=800, require_img=True) or [])

    # aggregate text
    all_text = "\n".join([(it.get("text") or _textify(it.get("html"))) for it in crawled])
    summary_en = _brief(_summarize_sentences(all_text, k=12), 1200) if all_text else ""
    summary_kr = _to_korean(summary_en) or ""
    if not summary_kr:
        # fallback: prepend marker and use truncated english summary
        if summary_en:
            summary_kr = "원문 요약(영문): " + (summary_en[:800] + "…") if len(summary_en) > 800 else "원문 요약(영문): " + summary_en
        else:
            summary_kr = ""

    # key points
    key_points = []
    for s in re.split(r'(?<=[.!?])\s+', all_text):
        s = s.strip()
        if 30 <= len(s) <= 180 and s not in key_points:
            key_points.append(s)
        if len(key_points) >= 12:
            break

    # deep links
    def _snippet(txt):
        t = re.sub(r"\s+"," ", txt or "").strip()
        return (t[:140]+"…") if len(t)>140 else t
    deep_links = []
    for it in crawled[:12]:
        t = (it.get("title") or "").strip()
        u = (it.get("url") or "").strip()
        sn = _snippet(it.get("text") or _textify(it.get("html")))
        if u and t:
            deep_links.append({"title": t, "url": u, "snippet": sn})

    hero_image_url, gallery = pick_hero_and_gallery(crawled:=crawled, max_gallery=6)
    final_title = _auto_title(cat, [it.get("title") for it in crawled])
    region = os.getenv("REGION") or "KR"

    # products via services.recommender (external) or fallback
    try:
        raw_products = _recommend_products(cat, crawled, topic={"title": final_title}, region=region, limit=8)
    except Exception as e:
        logger.debug("external recommend failed: %s", e)
        raw_products = []

    # fallback heuristic if empty
    if not raw_products:
        # simple heuristic: use crawled items that have images or product-like URL
        cand = []
        for it in crawled:
            title = it.get("title") or ""
            url = it.get("url")
            img = it.get("image") or (it.get("og") or {}).get("image") or _first_img_src(it.get("html") or "")
            score = 0
            if img: score += 2
            if url and ("/product" in url or "buy" in url or "product" in title.lower()): score += 2
            if title and final_title and final_title.lower() in title.lower(): score += 3
            if score > 0:
                cand.append({
                    "title": title or "추천 제품",
                    "image": img or "",
                    "url": url,
                    "src": (it.get("domain") or (url or "").split("/")[2] if url else "shop"),
                    "review": (it.get("text") or _textify(it.get("html") or ""))[:120] if (it.get("text") or it.get("html")) else ""
                })
            if len(cand) >= 8:
                break
        raw_products = cand

    product_cards = _ensure_product_images(raw_products or [], crawled)

    # prepare post_url from cfg if provided (deploy_all will pass blogger/wp url to re-render)
    post_url = (cfg or {}).get("post_url")

    # render template
    html_out = env.get_template("base.html").render(
        title=final_title,
        category=cat,
        date_str=datetime.now().strftime("%Y-%m-%d"),
        meta_desc=summary_en,
        hero_image_url=hero_image_url,
        gallery=gallery,
        summary_en=summary_en,
        summary_kr=summary_kr,
        key_points=key_points,
        deep_links=deep_links,
        product_cards=product_cards,
        sources=[{"title": it.get("title"), "url": it.get("url")} for it in crawled],
        adsense={"client": os.getenv("ADSENSE_CLIENT"), "slot": os.getenv("ADSENSE_SLOT")},
        post_url=post_url
    )

    # anchorize headings and cleanup
    html_out = _auto_anchorize_headings(html_out)
    html_out = re.sub(r'<a[^>]*>\s*(<img[^>]+>)\s*</a>', r'\1', html_out, flags=re.IGNORECASE|re.DOTALL)

    return {
        "title": final_title,
        "html": html_out,
        "hero_image_url": hero_image_url,
        "product_cards": product_cards,
        "post_url": post_url,
        "summary_en": summary_en,
        "summary_kr": summary_kr
    }

# helper reuse
def pick_hero_and_gallery(crawled: List[Dict], max_gallery: int = 6):
    imgs = [(it.get("image") or "").strip() for it in (crawled or []) if (it.get("image") or "").strip()]
    if not imgs:
        og = _og_image_from_sources(crawled)
        if og:
            imgs.append(og)
    out = []
    for u in imgs[: max_gallery + 1]:
        cdn = _cloudinary_upload_url(u)
        out.append(cdn or u)
    hero = out[0] if out else ""
    gallery = out[1: max_gallery + 1] if len(out) > 1 else []
    return hero, gallery

# small helper text len
def _text_len(html: str) -> int:
    try:
        return len(BS(html or "", "html.parser").get_text(" ", strip=True))
    except Exception:
        return 0

if __name__ == "__main__":
    p = build_post(os.getenv("CATEGORY") or "auto", {})
    LMIN = int(os.getenv("MIN_HTML_TEXT_LEN", "900"))
    if _text_len(p["html"]) < LMIN:
        raise SystemExit(f"LEN_GUARD: text_len={_text_len(p['html'])} < {LMIN}")
    print("[OK] build_post:", p["title"], "| hero:", p.get("hero_image_url"))
