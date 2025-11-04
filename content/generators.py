# -*- coding: utf-8 -*-
import json, base64, traceback, time
from datetime import datetime

import requests
import re, os, random
from services.recommender import recommend_products
from services.cloudi import upload_remote
from bs4 import BeautifulSoup as BS

from jinja2 import Environment, FileSystemLoader
# Jinja2 환경 전역 정의
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATE_DIR = os.path.join(BASE_DIR, "..", "templates")

env = Environment(loader=FileSystemLoader(TEMPLATE_DIR))

# --- 외부 의존(있으면 사용, 없으면 안전 폴백) ---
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

# 업로더(있으면 사용)
try:
    from services.cloudi import upload_remote as _upload_remote
except Exception:
    def _upload_remote(url: str) -> str | None:
        return None  # 폴백: 업로드 생략

# 제품 추천(없으면 빈 리스트)
try:
    from services.recommender import recommend_products as _recommend_products
except Exception:
    def _recommend_products(category, crawled, topic=None, region="KR", limit=8):
        return []


HEADERS = {"User-Agent": "Mozilla/5.0 (auto_post_daily)"}
# --------------------------------------------------------------------
# 번역 (GCP credentials가 있으면 EN→KO, 없으면 EN 유지)
# --------------------------------------------------------------------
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
# --------------------------------------------------------------------
# 유틸
# --------------------------------------------------------------------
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
    try: return BS(html or "", "html.parser").get_text(" ", strip=True)
    except: return ""

def _brief(txt, n=900):
    t = re.sub(r"\s+"," ", txt or "").strip()
    return (t[:n]+"…") if len(t)>n else t

def _clean_site_suffix(s):
    # " ... — The Verge" / " ... | The Verge" 꼬리 제거
    return re.sub(r"\s*[\|\-–—]\s*[A-Z][A-Za-z0-9 .]{2,}$", "", (s or "").strip())

def _auto_title(category, crawled_titles):
    # 가장 ‘주제성’ 높은 타이틀 선택
    cand = sorted([_clean_site_suffix(t or "") for t in crawled_titles if t], key=len, reverse=True)
    topic = (cand[0] if cand else "").strip()
    cat = (category or "auto").strip().capitalize()
    return f"{topic} — {cat}" if topic else f"{cat} — What Matters Now"

    
def _fallback_crawl_run(_crawl_run_func, wl_list, *, max_pages=60, min_chars=200, require_img=False):
    """
    generic_crawler.run()의 시그니처가 레포마다 달라서
    - whitelist / allowed_domains / 위치 인자
    3가지 방식을 순차 시도한다.
    """
    if _crawl_run_func is None:
        return []

    # 1) 가장 최신 스타일 (키워드: whitelist/require_img)
    try:
        return _crawl_run_func(
            whitelist=wl_list,
            max_pages=max_pages,
            min_chars=min_chars,
            require_img=require_img,
        )
    except TypeError:
        pass

    # 2) 다른 스타일 (키워드: allowed_domains/require_image)
    try:
        return _crawl_run_func(
            allowed_domains=wl_list,
            max_pages=max_pages,
            min_chars=min_chars,
            require_image=require_img,
        )
    except TypeError:
        pass

    # 3) 위치 인자 스타일 (domains, max_pages, min_chars, require_img)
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
    """
    Cloudinary 미설정이면 None, 설정되어 있고 업로드 성공하면 secure_url 반환.
    unsigned preset이 없다면 services.cloudi.upload_remote()를 신뢰하는 쪽이 안전.
    """
    try:
        # 우선 services.cloudi가 있으면 그걸 우선 사용
        cdn = _upload_remote(url)
        if cdn:
            return cdn
    except Exception:
        pass
    # 여기까지 못 올리면 조용히 패스
    return None

def _summarize_sentences(text, k=6):
    # 간단 추출식: 문장 분리 후 앞쪽과 중심문장 섞기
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
        if not creds_b64: return ""
        creds = json.loads(base64.b64decode(creds_b64))
        client = translate.Client.from_service_account_info(creds)
        res = client.translate(text, target_language="ko")
        return (res or {}).get("translatedText") or ""
    except Exception:
        return ""


def pick_hero_and_gallery(crawled: list[dict], max_gallery=5):
    # 1순위: 크롤 결과의 image 필드 모으기
    imgs = [(it.get("image") or "").strip() for it in (crawled or []) if (it.get("image") or "").strip()]
    # 2순위: og:image
    if not imgs:
        og = _og_image_from_sources(crawled)
        if og:
            imgs.append(og)
    # 업로드 폴백(성공 시 CDN 사용, 실패 시 원본 유지)
    out = []
    for u in imgs[: max_gallery + 1]:
        cdn = _cloudinary_upload_url(u)
        out.append(cdn or u)
    hero = out[0] if out else ""
    gallery = out[1: max_gallery + 1] if len(out) > 1 else []
    return hero, gallery

def _ensure_product_images(cards: list, crawled_sources: list) -> list:
    """product_cards[i].image 비었거나 깨지면 og:image→Cloudinary로 보강"""
    if not cards:
        return []
    # 1) 소스별 og 이미지 인덱스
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
            # 가벼운 가용성 체크(실패 무시)
            try:
                r = requests.head(img, timeout=5, allow_redirects=True)
                if r.status_code >= 400 and og_img:
                    cdn = _cloudinary_upload_url(og_img) or og_img
                    it["image"] = cdn
            except Exception:
                pass
        fixed.append(it)
    return fixed
    
# --------------------------------------------------------------------
# 메인 빌더
# --------------------------------------------------------------------
def build_post(category: str, cfg: dict):
    cat = (category or "auto").strip().lower()

    # 1) 크롤
    from crawler.generic_crawler import crawl_sources as _crawl
    from crawler.generic_crawler import run as _crawl_run

    cat = (category or "auto").strip().lower()
    crawled = _crawl(cat) or []
    if len(crawled) < 6:
        # 완화 파라미터로 보강 (이미지 필수 해제, min_chars↓, 페이지 확장)
        crawled += (_crawl_run(None, max_pages=60, min_chars=200, require_img=False) or [])

    # 2) 요약용 원문 생성 (크롤링 텍스트만)
    all_text = "\n".join([ (it.get("text") or _textify(it.get("html"))) for it in crawled ])
    summary_en = _brief(_summarize_sentences(all_text, k=8), 900) if all_text else ""
    summary_kr = _to_korean(summary_en) or ""

    # 3) 키포인트 (짧은 문장 6개)
    key_points = []
    for s in re.split(r'(?<=[.!?])\s+', all_text):
        s = s.strip()
        if 30 <= len(s) <= 180:
            key_points.append(s)
        if len(key_points) >= 6:
            break

    # 4) 딥링크(제목+스니펫)
    def _snippet(txt):
        t = re.sub(r"\s+"," ", txt or "").strip()
        return (t[:120]+"…") if len(t)>120 else t
    deep_links = []
    for it in crawled[:8]:
        t = (it.get("title") or "").strip()
        u = (it.get("url") or "").strip()
        sn = _snippet(it.get("text") or _textify(it.get("html")))
        if u and t: deep_links.append({"title": t, "url": u, "snippet": sn})

    # 5) hero/gallery
    hero_image_url, gallery = pick_hero_and_gallery(crawled, max_gallery=5)

    # 6) 주제맞춤 제목
    final_title = _auto_title(cat, [it.get("title") for it in crawled])

    # 7) 제품 카드 (모든 주제)
    region = os.getenv("REGION") or "KR"
    product_cards = recommend_products(cat, crawled, topic={"title": final_title}, region=region, limit=8)

    # 8) 렌더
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
    )

    # 9) 본문 내 <a><img></a> 제거(이미지 클릭 점프 OFF)
    html_out = re.sub(r'<a[^>]*>\s*(<img[^>]+>)\s*</a>', r'\1', html_out, flags=re.IGNORECASE|re.DOTALL)

    return {
            "title": final_title,
            "html": html_out,
            "hero_image_url": hero_image_url
    }


# --------------------------------------------------------------------
# (선택) 단독 실행 점검
# --------------------------------------------------------------------
if __name__ == "__main__":
    # 로컬 점검용(배포 파이프라인에서는 deploy_all.py가 호출)
    post = build_post(os.getenv("CATEGORY") or "auto", {})
    LMIN = int(os.getenv("MIN_HTML_TEXT_LEN", "900"))
    if _text_len(post["html"]) < LMIN:
        raise SystemExit(f"LEN_GUARD: text_len={_text_len(post['html'])} < {LMIN}")
    print("[OK] build_post:", post["title"], "| hero:", post.get("hero_image_url"))
