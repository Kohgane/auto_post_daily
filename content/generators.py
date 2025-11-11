# -*- coding: utf-8 -*-
"""
Generators (patched): 강력한 요약·번역·추천 제품 보강 + 디버그 로깅
- 반드시 content/templates/base.html 와 services/recommender.py 와 함께 배포하세요.
"""
import json, base64, traceback, time, logging, os, re
from datetime import datetime
import requests
from collections import Counter
from bs4 import BeautifulSoup as BS
from jinja2 import Environment, FileSystemLoader

TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), "templates")
env = Environment(loader=FileSystemLoader(TEMPLATE_DIR))
logger = logging.getLogger("generators")
logger.setLevel(os.getenv("LOG_LEVEL","INFO"))

# optional services
try:
    from services.recommender import recommend_products as _recommend_products
except Exception:
    def _recommend_products(category, crawled, topic=None, region="KR", limit=8):
        return []

try:
    from services.cloudi import upload_remote as _upload_remote
except Exception:
    def _upload_remote(url: str) -> str | None:
        return None

# translation helpers
try:
    from google.cloud import translate_v2 as translate
    _HAS_GCP = True
except Exception:
    _HAS_GCP = False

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
    if not text:
        return ""
    # try GCP
    r = translate_to_ko(text)
    if r:
        return r
    # try papago
    r = papago_translate(text)
    if r:
        return r
    return ""

# small utils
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
    except Exception:
        return html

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

def _auto_title(category, crawled_titles):
    cand = sorted([_clean_site_suffix(t or "") for t in crawled_titles if t], key=len, reverse=True)
    topic = (cand[0] if cand else "").strip()
    cat = (category or "auto").strip().capitalize()
    out_title = f"{{topic}} — {{cat}}" if topic else f"{{cat}} — What Matters Now"
    return re.sub(r"\s*—\s*auto\b", "", out_title, flags=re.IGNORECASE).strip()

# keyword / summarization helpers
STOPWORDS = set(["the","a","an","and","or","to","of","in","on","for","with","by","is","are","as","that","this","it","be","at","from","have","has","which","will","was","were","their","its","they","them"])
def _extract_keywords(text: str, n=10):
    text = re.sub(r"[^\w\s]", " ", (text or "").lower())
    tokens = [t for t in text.split() if t and t not in STOPWORDS and len(t) > 2]
    if not tokens:
        return []
    freq = Counter(tokens)
    return [w for w,_ in freq.most_common(n)]

def _summarize_sentences(text, k=6):
    sents = re.split(r'(?<=[.!?])\s+', (text or "").strip())
    sents = [s.strip() for s in sents if len(s.strip())>30]
    if not sents:
        return ""
    seen = set(); uniq = []
    for s in sents:
        if s not in seen:
            uniq.append(s); seen.add(s)
    sents = uniq
    keywords = _extract_keywords(text, n=8)
    scored = []
    for i,s in enumerate(sents):
        score = 0
        ls = s.lower()
        for kw in keywords:
            if kw in ls: score += 2
        score += max(0, 3 - i//6)
        scored.append((score, i, s))
    scored.sort(reverse=True)
    picks = [tup[2] for tup in scored[:k]]
    picks_sorted = [s for s in sents if s in picks]
    return " ".join(picks_sorted[:k])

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

def _validate_image(url: str) -> bool:
    if not url: return False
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
        cdn = _cloudinary_upload_url(img) or None
        if cdn: img = cdn
        else: img = ""
    if not img:
        img = "https://via.placeholder.com/220x160?text=No+Image"
    url = it.get("url")
    domain = it.get("domain") or (url or "").split("/")[2] if url else "site"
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

def pick_hero_and_gallery(crawled: list[dict], max_gallery=6):
    imgs = [(it.get("image") or "").strip() for it in (crawled or []) if (it.get("image") or "").strip()]
    if not imgs:
        og = _og_image_from_sources(crawled)
        if og: imgs.append(og)
    out = []
    for u in imgs[: max_gallery + 1]:
        cdn = _cloudinary_upload_url(u)
        out.append(cdn or u)
    hero = out[0] if out else ""
    gallery = out[1: max_gallery + 1] if len(out) > 1 else []
    return hero, gallery

def build_post(category: str, cfg: dict):
    cat = (category or "auto").strip().lower()
    try:
        from crawler.generic_crawler import crawl_sources as _crawl
        from crawler.generic_crawler import run as _crawl_run
    except Exception:
        def _crawl(x): return []
        def _crawl_run(*args, **kw): return []

    crawled = _crawl(cat) or []
    if len(crawled) < 8:
        crawled += (_fallback_crawl_run(_crawl_run, None, max_pages=80, min_chars=800, require_img=True) or [])

    all_text = "\n".join([(it.get("text") or _textify(it.get("html"))) for it in crawled]).strip()
    summary_en = _brief(_summarize_sentences(all_text, k=12), 1200) if all_text else ""
    summary_kr = _to_korean(summary_en) if summary_en else ""
    if not summary_kr:
        summary_kr = translate_to_ko(summary_en) if summary_en else ""
    if not summary_kr:
        summary_kr = papago_translate(summary_en) if summary_en else ""
    if not summary_kr:
        summary_kr = "요약(자동번역 불가): " + (summary_en[:800] + "…") if summary_en else ""

    logger.info("BUILD_POST start: category=%s title_candidates=%s", cat, [it.get("title") for it in crawled[:6]])
    logger.info("SUMMARY_EN len=%d, SUMMARY_KR present=%s", len(summary_en or ""), bool(summary_kr))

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

    hero_image_url, gallery = pick_hero_and_gallery(crawled, max_gallery=6)
    final_title = _auto_title(cat, [it.get("title") for it in crawled])
    region = os.getenv("REGION") or "KR"

    raw_products = []
    try:
        raw_products = _recommend_products(cat, crawled, topic={"title": final_title}, region=region, limit=8) or []
    except Exception:
        logger.exception("recommender failed")

    if not raw_products:
        keywords = _extract_keywords(final_title + " " + summary_en, n=8)
        for it in crawled:
            title = (it.get("title") or "").lower()
            text = (it.get("text") or _textify(it.get("html") or "")).lower()
            match = any(kw in title or kw in text for kw in keywords)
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
    for p in product_cards:
        if not p.get("btn_text"):
            p["btn_text"] = "상세보기" if p.get("src") != "shop" else "구매하기"

    # debug log product cards
    logger.info("PRODUCT_CARDS count=%d", len(product_cards))
    for i,p in enumerate(product_cards[:8]):
        logger.info("PCARD %d: title=%s img=%s url=%s", i, p.get("title"), p.get("image"), p.get("url"))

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

# helper for deploy_all
def _text_len(html: str) -> int:
    try:
        return len(BS(html or "", "html.parser").get_text(" ", strip=True))
    except Exception:
        return 0
