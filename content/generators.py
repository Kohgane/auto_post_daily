# -*- coding: utf-8 -*-
"""
Improved generators.py
- stronger summarization (dedupe + keyword-aware picks)
- guaranteed Korean summary (GCP -> Papago fallback -> safe fallback text)
- better product relevance & image fallback/validation
- product button text localized and product image/url ensured
- exposes product_cards and post_url in return for downstream publishers
"""
import json, base64, traceback, time, logging
from datetime import datetime
import requests
import re, os, random
from collections import Counter
from bs4 import BeautifulSoup as BS
from jinja2 import Environment, FileSystemLoader

# 템플릿은 content/templates을 사용
TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), "templates")
env = Environment(loader=FileSystemLoader(TEMPLATE_DIR))

logger = logging.getLogger("generators")
logger.setLevel(os.getenv("LOG_LEVEL", "INFO"))

# optional integrations
try:
    from google.cloud import translate_v2 as translate
    _HAS_GCP = True
except Exception:
    _HAS_GCP = False

try:
    from services.cloudi import upload_remote as _upload_remote
except Exception:
    def _upload_remote(url: str) -> str | None:
        return None

# recommender is best-effort; fallback implemented below
try:
    from services.recommender import recommend_products as _recommend_products
except Exception:
    def _recommend_products(category, crawled, topic=None, region="KR", limit=8):
        return []

HEADERS = {"User-Agent": "Mozilla/5.0 (auto_post_daily)"}

# ---- Utilities ----
def _gcp_creds_from_env():
    c = os.getenv("GCP_CREDENTIALS_JSON_B64")
    if not c:
        return None
    try:
        return json.loads(base64.b64decode(c))
    except Exception:
        return None

_translate_client = None
def translate_to_ko(text: str) -> str:
    """Try GCP translate first; return empty string on failure so caller can fallback."""
    if not text:
        return ""
    try:
        if not _HAS_GCP:
            return ""
        global _translate_client
        if _translate_client is None:
            from google.oauth2.service_account import Credentials as SACreds
            creds_info = _gcp_creds_from_env()
            if not creds_info:
                return ""
            creds = SACreds.from_service_account_info(creds_info)
            _translate_client = translate.Client(credentials=creds)
        res = _translate_client.translate(text, target_language="ko")
        return (res or {}).get("translatedText") or ""
    except Exception:
        logger.exception("GCP translate failed")
        return ""

def papago_translate(text: str) -> str:
    """Papago fallback: requires PAPAGO_CLIENT_ID & PAPAGO_CLIENT_SECRET env vars."""
    try:
        pid = os.getenv("PAPAGO_CLIENT_ID")
        psec = os.getenv("PAPAGO_CLIENT_SECRET")
        if not pid or not psec:
            return ""
        r = requests.post("https://openapi.naver.com/v1/papago/n2mt",
                          headers={"X-Naver-Client-Id": pid, "X-Naver-Client-Secret": psec},
                          data={"source":"en","target":"ko","text":text}, timeout=10)
        j = r.json()
        return (j.get("message") or {}).get("result",{}).get("translatedText") or ""
    except Exception:
        logger.exception("Papago translate failed")
        return ""

def _to_korean(text: str) -> str:
    """
    호환성 래퍼: 기존 코드에서 사용하던 _to_korean 이름을 복원합니다.
    우선순위:
      1) translate_to_ko (GCP)
      2) papago_translate (Naver Papago)
      3) 빈 문자열 반환 (caller가 fallback 처리함)
    """
    if not text:
        return ""
    # 1) GCP
    try:
        res = translate_to_ko(text)
        if res:
            return res
    except Exception:
        pass
    # 2) Papago
    try:
        res = papago_translate(text)
        if res:
            return res
    except Exception:
        pass
    return ""

def _textify(html):
    try:
        return BS(html or "", "html.parser").get_text(" ", strip=True)
    except Exception:
        return ""

def _brief(txt, n=900):
    t = re.sub(r"\s+"," ", txt or "").strip()
    return (t[:n]+"…") if len(t)>n else t

def _clean_site_suffix(s):
    return re.sub(r"\s*[\|\-–—]\s*[A-Z][A-Za-z0-9 .]{2,}$", "", (s or "").strip())

def _slug_id(s: str) -> str:
    s = (s or "").strip().lower()
    s = re.sub(r"[^a-z0-9\- ]+", "", s)
    s = re.sub(r"\s+", "-", s)
    s = re.sub(r"-+", "-", s).strip("-")
    return s or "sec"

def _auto_anchorize_headings(html: str) -> str:
    """
    본문(h2, h3)의 텍스트로 id를 만들고, 해당 헤딩을 앵커(<a href="#id">)로 감싸서
    클릭 시 스크롤/링크 기능과 손가락 커서를 보장합니다.
    """
    try:
        soup = BS(html or "", "html.parser")
        for tag in soup.find_all(["h2", "h3"]):
            txt = tag.get_text(" ", strip=True)
            if not txt:
                continue
            # _slug_id가 파일 내에 있어야 합니다 (있음)
            hid = tag.get("id") or _slug_id(txt)
            tag["id"] = hid
            a = soup.new_tag("a", href=f"#{hid}")
            a["style"] = "cursor:pointer;text-decoration:none;color:inherit;"
            a.string = txt
            tag.clear()
            tag.append(a)
        return str(soup)
    except Exception:
        # 실패해도 원문 반환하여 프로세스 중단 방지
        return html

def _auto_title(category, crawled_titles):
    cand = sorted([_clean_site_suffix(t or "") for t in crawled_titles if t], key=len, reverse=True)
    topic = (cand[0] if cand else "").strip()
    cat = (category or "auto").strip().capitalize()
    out_title = f"{topic} — {cat}" if topic else f"{cat} — What Matters Now"
    return re.sub(r"\s*—\s*auto\b", "", out_title, flags=re.IGNORECASE).strip()

def _first_img_src(html_text: str) -> str | None:
    if not html_text:
        return None
    try:
        img = BS(html_text, "html.parser").find("img")
        return img.get("src") if img and img.get("src") else None
    except Exception:
        return None

def _og_image_from_sources(sources: list[dict]) -> str | None:
    for s in (sources or []):
        og = (s.get("og") or {})
        if og.get("image"):
            return og["image"]
    return None

def _cloudinary_upload_url(url: str) -> str | None:
    try:
        cdn = _upload_remote(url)
        if cdn:
            return cdn
    except Exception:
        pass
    return None

# ---- summarization & keywords ----
STOPWORDS = set([
    "the","a","an","and","or","to","of","in","on","for","with","by","is","are","as","that","this",
    "it","be","at","from","have","has","which","will","was","were","their","its","they","them"
])

def _extract_keywords(text: str, n=10):
    text = re.sub(r"[^\w\s]", " ", (text or "").lower())
    tokens = [t for t in text.split() if t and t not in STOPWORDS and len(t) > 2]
    if not tokens:
        return []
    freq = Counter(tokens)
    return [w for w,_ in freq.most_common(n)]

def _summarize_sentences(text, k=6):
    """Pick diverse sentences: head + keyword-matched sentences"""
    sents = re.split(r'(?<=[.!?])\s+', (text or "").strip())
    sents = [s.strip() for s in sents if len(s.strip())>30]
    if not sents:
        return ""
    # dedupe preserving order
    seen = set(); uniq = []
    for s in sents:
        if s not in seen:
            uniq.append(s); seen.add(s)
    sents = uniq
    # prefer sentences that contain top keywords
    keywords = _extract_keywords(text, n=8)
    scored = []
    for i,s in enumerate(sents):
        score = 0
        ls = s.lower()
        for kw in keywords:
            if kw in ls:
                score += 2
        # prefer earlier sentences
        score += max(0, 3 - i//5)
        scored.append((score, i, s))
    scored.sort(reverse=True)
    picks = [tup[2] for tup in scored[:k]]
    # keep original order of picks
    picks_sorted = [s for s in sents if s in picks]
    return " ".join(picks_sorted[:k])

# ---- product helpers ----
def _validate_image(url: str) -> bool:
    if not url:
        return False
    try:
        r = requests.head(url, timeout=5, allow_redirects=True)
        return r.status_code < 400
    except Exception:
        return False

def _make_product_card(it: dict, og_img: str=None):
    title = it.get("title") or it.get("name") or "추천 제품"
    img = (it.get("image") or (it.get("og") or {}).get("image") or "").strip()
    if not img and og_img:
        img = og_img
    if img and not _validate_image(img):
        # try uploading to CDN or fallback
        cdn = _cloudinary_upload_url(img) or None
        if cdn:
            img = cdn
        else:
            img = ""
    if not img:
        img = "https://via.placeholder.com/220x160?text=No+Image"
    url = it.get("url")
    domain = it.get("domain") or (url or "").split("/")[2] if url else "shop"
    text = it.get("text") or it.get("snippet") or ""
    review = (text.strip()[:120] + "...") if text and len(text.strip())>120 else text.strip()
    btn_text = "구매하기" if domain and "shop" in domain else "상세보기"
    return {"title": title, "image": img, "url": url, "src": domain, "review": review, "btn_text": btn_text}

def _ensure_product_images(cards: list, crawled_sources: list) -> list:
    if not cards:
        return []
    og_img = _og_image_from_sources(crawled_sources)
    fixed = []
    for it in cards:
        card = _make_product_card(it, og_img=og_img)
        fixed.append(card)
    # ensure length
    while len(fixed) < 8:
        fixed.append({
            "title": "추천 제품",
            "image": "https://via.placeholder.com/220x160?text=No+Image",
            "url": None,
            "src": "no-data",
            "review": "",
            "btn_text": "자세히 보기"
        })
    return fixed

# ---- main build_post ----
def build_post(category: str, cfg: dict):
    cat = (category or "auto").strip().lower()

    # try to import crawler functions; fallback to empty
    try:
        from crawler.generic_crawler import crawl_sources as _crawl
        from crawler.generic_crawler import run as _crawl_run
    except Exception:
        def _crawl(x): return []
        def _crawl_run(*args, **kw): return []

    crawled = _crawl(cat) or []
    if len(crawled) < 8:
        crawled += (_fallback_crawl_run(_crawl_run, None, max_pages=80, min_chars=800, require_img=True) or [])

    # aggregate text
    all_text = "\n".join([(it.get("text") or _textify(it.get("html"))) for it in crawled]).strip()
    summary_en = _brief(_summarize_sentences(all_text, k=12), 1200) if all_text else ""
    # Korean translation: GCP -> Papago -> safe fallback
    summary_kr = _to_korean(summary_en) if summary_en else ""
    if not summary_kr:
        summary_kr = translate_to_ko(summary_en) if summary_en else ""
    if not summary_kr:
        summary_kr = papago_translate(summary_en) if summary_en else ""
    if not summary_kr:
        # guaranteed fallback: short manual trimming
        summary_kr = "요약: " + (summary_en[:800] + "…") if summary_en else ""

    # key points
    key_points = []
    for s in re.split(r'(?<=[.!?])\s+', all_text):
        s = s.strip()
        if 25 <= len(s) <= 200 and s not in key_points:
            key_points.append(s)
        if len(key_points) >= 12:
            break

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

    hero_image_url, gallery = pick_hero_and_gallery(crawled := crawled, max_gallery=6)

    final_title = _auto_title(cat, [it.get("title") for it in crawled])

    # recommended products: ask service, then fallback to keyword-matching on crawled data
    region = os.getenv("REGION") or "KR"
    raw_products = []
    try:
        raw_products = _recommend_products(cat, crawled, topic={"title": final_title}, region=region, limit=8) or []
    except Exception:
        logger.exception("recommender failed")

    # fallback: build product-like cards from crawled items using keyword matching
    if not raw_products:
        keywords = _extract_keywords(final_title + " " + summary_en, n=8)
        for it in crawled:
            title = (it.get("title") or "").lower()
            text = (it.get("text") or _textify(it.get("html") or "")).lower()
            match = any(kw in title or kw in text for kw in keywords)
            # prefer items with images or explicit product-like signals
            if not match and not it.get("image") and ("/product" not in (it.get("url") or "")):
                continue
            raw_products.append({
                "title": it.get("title"),
                "image": it.get("image"),
                "url": it.get("url"),
                "domain": it.get("domain") or (it.get("url") or "").split("/")[2] if it.get("url") else "site",
                "text": it.get("text") or _textify(it.get("html") or "")
            })
            if len(raw_products) >= 8:
                break

    product_cards = _ensure_product_images(raw_products, crawled)

    # ensure button text and more relevant display: localize btn_text if missing
    for p in product_cards:
        if not p.get("btn_text"):
            p["btn_text"] = "상세보기" if p.get("src") != "shop" else "구매하기"

    # post_url: allow caller (deploy_all) to pass final permalink for anchor absolutization
    post_url = (cfg or {}).get("post_url")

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

# expose text length util for deploy_all checks
def _text_len(html: str) -> int:
    try:
        return len(BS(html or "", "html.parser").get_text(" ", strip=True))
    except Exception:
        return 0

# small helper used earlier
def pick_hero_and_gallery(crawled: list[dict], max_gallery=6):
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

# fallback crawl runner adapter (kept for compatibility)
def _fallback_crawl_run(_crawl_run_func, wl_list, *, max_pages=60, min_chars=200, require_img=False):
    if _crawl_run_func is None:
        return []
    try:
        return _crawl_run_func(
            whitelist=wl_list,
            max_pages=max_pages,
            min_chars=min_chars,
            require_img=require_img,
        )
    except TypeError:
        pass
    try:
        return _crawl_run_func(
            allowed_domains=wl_list,
            max_pages=max_pages,
            min_chars=min_chars,
            require_image=require_img,
        )
    except TypeError:
        pass
    try:
        return _crawl_run_func(wl_list or [], max_pages, min_chars, require_img)
    except Exception:
        return []
