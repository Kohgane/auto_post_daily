# -*- coding: utf-8 -*-
import json, base64, traceback, time, logging
from datetime import datetime
import requests
import re, os, random
from bs4 import BeautifulSoup as BS
from jinja2 import Environment, FileSystemLoader

# 템플릿은 content/templates을 사용
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), "templates")
env = Environment(loader=FileSystemLoader(TEMPLATE_DIR))

# 추천/업로드 함수 폴백 및 import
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

# GCP Translate 사용 시
try:
    from google.cloud import translate_v2 as translate
    _HAS_GCP = True
except Exception:
    _HAS_GCP = False

HEADERS = {"User-Agent": "Mozilla/5.0 (auto_post_daily)"}
logger = logging.getLogger("generators")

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
    """GCP 우선, 없으면 빈문자열. (상위에서 fallback 시도)"""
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
    out_title = f"{topic} — {cat}" if topic else f"{cat} — What Matters Now"
    # "— Auto" 같은 꼬리 제거
    return re.sub(r"\s*—\s*auto\b", "", out_title, flags=re.IGNORECASE).strip()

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

def _summarize_sentences(text, k=6):
    sents = re.split(r'(?<=[.!?])\s+', (text or "").strip())
    sents = [s.strip() for s in sents if len(s.strip())>20]
    # 중복 제거
    sents = list(dict.fromkeys(sents))
    head = sents[:max(2, k//2)]
    mid = sents[len(sents)//2 : len(sents)//2 + (k - len(head))]
    pick = (head + mid)[:k]
    return " ".join(pick)

def _to_korean(text):
    # 최종 fallback 번역 (GCP 먼저, 없으면 Papago(if credentials present), 없으면 empty)
    if not text:
        return ""
    # 1) GCP
    res = translate_to_ko(text)
    if res:
        return res
    # 2) Papago fallback (환경변수 PAPAGO_CLIENT_ID / PAPAGO_CLIENT_SECRET 필요)
    try:
        pid = os.getenv("PAPAGO_CLIENT_ID")
        psec = os.getenv("PAPAGO_CLIENT_SECRET")
        if pid and psec:
            r = requests.post("https://openapi.naver.com/v1/papago/n2mt",
                              headers={"X-Naver-Client-Id": pid, "X-Naver-Client-Secret": psec},
                              data={"source":"en","target":"ko","text":text}, timeout=10)
            j = r.json()
            return (j.get("message") or {}).get("result",{}).get("translatedText") or ""
    except Exception:
        pass
    return ""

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

def _ensure_product_images(cards: list, crawled_sources: list) -> list:
    if not cards:
        return []
    og_img = None
    for s in crawled_sources or []:
        og = (s.get("og") or {})
        if og.get("image"):
            og_img = og["image"]
            break

    fixed = []
    for it in cards:
        img = (it.get("image") or "").strip()
        if not img and og_img:
            cdn = _cloudinary_upload_url(og_img) or og_img
            it["image"] = cdn
        elif img:
            try:
                r = requests.head(img, timeout=5, allow_redirects=True)
                if r.status_code >= 400 and og_img:
                    cdn = _cloudinary_upload_url(og_img) or og_img
                    it["image"] = cdn
            except Exception:
                # network 실패 시 fallback
                if og_img:
                    it["image"] = _cloudinary_upload_url(og_img) or og_img
        # ensure minimal fields
        if not it.get("title"):
            it["title"] = "추천 제품"
        fixed.append(it)
    return fixed

def build_post(category: str, cfg: dict):
    cat = (category or "auto").strip().lower()

    # 크롤링
    try:
        from crawler.generic_crawler import crawl_sources as _crawl
        from crawler.generic_crawler import run as _crawl_run
    except Exception:
        def _crawl(x): return []
        def _crawl_run(*args, **kw): return []

    crawled = _crawl(cat) or []
    if len(crawled) < 8:
        crawled += (_fallback_crawl_run(_crawl_run, None, max_pages=80, min_chars=800, require_img=True) or [])

    all_text = "\n".join([(it.get("text") or _textify(it.get("html"))) for it in crawled])
    summary_en = _brief(_summarize_sentences(all_text, k=12), 1200) if all_text else ""
    # 번역 시도 및 fallback 처리
    summary_kr = _to_korean(summary_en) or ""
    if not summary_kr:
        # fallback: 간단한 문장 조합
        summary_kr = "요약: " + (summary_en[:800] + "…" if summary_en else "")

    # 핵심 포인트 추출 (중복 제거)
    key_points = []
    for s in re.split(r'(?<=[.!?])\s+', all_text):
        s = s.strip()
        if 30 <= len(s) <= 180 and s not in key_points:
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

    # 추천제품: 외부 recommend function 사용
    raw_products = _recommend_products(cat, crawled, topic={"title": final_title}, region=region, limit=8)
    product_cards = _ensure_product_images(raw_products or [], crawled)

    # post_url 전달: cfg가 publish 후의 값을 넘기면 템플릿에 반영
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
        "post_url": post_url
    }

# 간단한 텍스트 길이 체크 유틸 (외부에서 재사용 가능)
def _text_len(html: str) -> int:
    try:
        return len(BS(html or "", "html.parser").get_text(" ", strip=True))
    except Exception:
        return 0

if __name__ == "__main__":
    post = build_post(os.getenv("CATEGORY") or "auto", {})
    LMIN = int(os.getenv("MIN_HTML_TEXT_LEN", "900"))
    if _text_len(post["html"]) < LMIN:
        raise SystemExit(f"LEN_GUARD: text_len={_text_len(post['html'])} < {LMIN}")
    print("[OK] build_post:", post["title"], "| hero:", post.get("hero_image_url"))
