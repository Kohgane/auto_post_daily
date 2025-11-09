# -*- coding: utf-8 -*-
import json, base64, traceback, time
from datetime import datetime
import requests
import re, os, random
from bs4 import BeautifulSoup as BS
from jinja2 import Environment, FileSystemLoader

# Jinja2 환경 전역 정의
TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), "templates")
env = Environment(loader=FileSystemLoader(TEMPLATE_DIR))

try:
    from google.cloud import translate_v2 as translate
    _HAS_GCP = True
except Exception:
    _HAS_GCP = False

# 크롤러: 네 레포 기준으로 시도 -> 없으면 폴백 스텁
try:
    from crawler.generic_crawler import crawl_sources as _crawl
    from crawler.generic_crawler import run as _crawl_run
    _HAS_GENERIC_CRAWLER = True
except Exception:
    _HAS_GENERIC_CRAWLER = False
    def _crawl(category: str):
        return []  # [{title:'', text:'', url:'', image:'', og:{image:...}}]
    def _crawl_run(whitelist=None, max_pages=40, min_chars=400, require_img=True):
        return []

try:
    from services.cloudi import upload_remote as _upload_remote
except Exception:
    def _upload_remote(url: str) -> str | None:
        return None  # 폴백: 업로드 생략

try:
    from services.recommender import recommend_products as _recommend_products
except Exception:
    def _recommend_products(category, crawled, topic=None, region="KR", limit=8):
        return []

HEADERS = {"User-Agent": "Mozilla/5.0 (auto_post_daily)"}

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
            return text  # GCP 없음 → 원문 유지
        global _translate_client
        if _translate_client is None:
            from google.oauth2.service_account import Credentials as SACreds
            creds_info = _gcp_creds_from_env()
            if not creds_info:
                return text
            creds = SACreds.from_service_account_info(creds_info)
            _translate_client = translate.Client(credentials=creds)
        res = _translate_client.translate(text, target_language="ko")
        return (res or {}).get("translatedText") or text
    except Exception:
        return text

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
    """본문의 h2/h3에 id & 자기 자신을 앵커링크로 변환 → 문단 클릭해도 점프/손모양"""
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
    # 기존: return f"{topic} — {cat}" if topic else f"{cat} — What Matters Now"
    # 개선: "AUTO" 혹은 "— Auto" 강제 제거!
    out_title = f"{topic} — {cat}" if topic else f"{cat} — What Matters Now"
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
    head = sents[:max(2, k//2)]
    mid = sents[len(sents)//2 : len(sents)//2 + (k - len(head))]
    pick = (head + mid)[:k]
    return " ".join(pick)

def _to_korean(text):
    try:
        import json, base64
        from google.cloud import translate_v2 as translate
        creds_b64 = os.getenv("GCP_CREDENTIALS_JSON_B64")
        if not creds_b64:
            return ""
        creds = json.loads(base64.b64decode(creds_b64))
        client = translate.Client.from_service_account_info(creds)
        res = client.translate(text, target_language="ko")
        return (res or {}).get("translatedText") or ""
    except Exception:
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
            og_img = og["image"]; break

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
                pass
        fixed.append(it)
    return fixed

def build_post(category: str, cfg: dict):
    cat = (category or "auto").strip().lower()
    crawled = _crawl(cat) or []
    if len(crawled) < 8:
        crawled += (_crawl_run(None, max_pages=80, min_chars=800, require_img=True) or [])
    all_text = "\n".join([(it.get("text") or _textify(it.get("html"))) for it in crawled])
    summary_en = _brief(_summarize_sentences(all_text, k=12), 1200) if all_text else ""
    summary_kr = _to_korean(summary_en) if summary_en else ""
    if not summary_kr or len(summary_kr) < 50:
        summary_kr = "[번역 실패] 원문 요약: " + (summary_en or "")
    # generators.py build_post 내
    if not summary_kr or len(summary_kr) < 50:
        try:
            import requests
            papago_api_key = os.getenv("PAPAGO_API_KEY")
            if papago_api_key:
                res = requests.post("https://openapi.naver.com/v1/papago/n2mt",
                    headers={"X-Naver-Client-Id":papago_api_key, "X-Naver-Client-Secret":os.getenv("PAPAGO_API_SECRET")},
                    data={"source":"en", "target":"ko", "text":summary_en})
                summary_kr = res.json().get('message',{}).get('result',{}).get('translatedText', summary_kr)
        except Exception: pass
    key_points = []
    for s in re.split(r'(?<=[.!?])\s+', all_text):
        s = s.strip()
        if 30 <= len(s) <= 180:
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
    product_cards = _ensure_product_images(_recommend_products(
        cat, crawled, topic={"title": final_title}, region=region, limit=8
    ), crawled)
    post_url = cfg.get("post_url") if cfg else None
    html_out = env.get_template("base.html").render(
        title=final_title,
        category=cat,
        date_str=datetime.now().strftime("%Y-%m-%d"),
        meta_desc=summary_en,
        hero_image_url=hero_image_url,
        gallery=gallery,
        summary_en=summary_en,
        summary_kr=summary_kr,
        post_url=post_url,
        key_points=key_points,
        deep_links=deep_links,
        product_cards=product_cards,        
        sources=[{"title": it.get("title"), "url": it.get("url")} for it in crawled],
        adsense={"client": os.getenv("ADSENSE_CLIENT"), "slot": os.getenv("ADSENSE_SLOT")}
    )
    html_out = _auto_anchorize_headings(html_out)
    html_out = re.sub(r'<a[^>]*>\s*(<img[^>]+>)\s*</a>', r'\1', html_out, flags=re.IGNORECASE|re.DOTALL)
    return {
        "title": final_title,
        "post_url": post_url,
        "html": html_out,
        "hero_image_url": hero_image_url
    }

def _summarize_sentences(text, k=6):
    sents = re.split(r'(?<=[.!?])\s+', (text or "").strip())
    sents = [s.strip() for s in sents if len(s.strip())>20]
    # 중복 제거
    sents = list(dict.fromkeys(sents))
    head = sents[:max(2, k//2)]
    mid = sents[len(sents)//2 : len(sents)//2 + (k - len(head))]
    pick = (head + mid)[:k]
    return " ".join(pick)

def recommend_products(category, crawled, topic=None, region='KR', limit=8):
    products = []
    topic_text = (topic or {}).get("title", "").lower() if topic else ""
    for crawl in crawled:
        # 주제가 제목/텍스트/태그에 포함될 때만 추천
        title = crawl.get("title", "")
        tags = crawl.get("tags", "")
        text = crawl.get("text", "")
        if topic_text and topic_text not in title.lower() and topic_text not in tags.lower() and topic_text not in text.lower():
            continue
        img = crawl.get("image") or crawl.get("og", {}).get("image")
        if not img:
            img = "https://via.placeholder.com/220x160?text=No+Image"
        products.append({
            "title": title,
            "image": img,
            "url": crawl.get("url"),
            "src": crawl.get("domain","shop"),
            "review": text[:120] + "..." if text else "",
        })
        if len(products) >= limit:
            break
    # 부족할 때는 주제 og이미지/히어로 이미지로 채움
    while len(products) < limit:
        products.append({
            "title": topic_text or "추천제품",
            "image": "https://via.placeholder.com/220x160?text=No+Image",
            "url": None,
            "src": "no data",
            "review": "",
        })
    return products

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
