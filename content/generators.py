# -*- coding: utf-8 -*-
import os, re, json, base64, traceback, time
from datetime import datetime

import requests
from bs4 import BeautifulSoup as BS
from jinja2 import Environment, FileSystemLoader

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
    """본문의 h2/h3에 id & 자기 자신을 앵커링크로 바꿔 '문단 클릭 → 이동'과 손모양 보장"""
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

def _text_len(html: str) -> int:
    try:
        return len(BS(html or "", "html.parser").get_text(" ", strip=True))
    except Exception:
        return 0

def _clean_site_suffix(s: str) -> str:
    # 예: " ... | The Verge" / " ... - The Verge" 꼬리 제거
    return re.sub(r"\s*[\|\-–—]\s*[A-Z][A-Za-z0-9 ]{2,}$", "", (s or "").strip())

def _auto_title(category: str, topic_title: str, style: str = None) -> str:
    cat = (category or "auto").strip().capitalize()
    topic_title = _clean_site_suffix(topic_title or "")
    style = (style or os.getenv("TITLE_STYLE") or "topic-first").lower()
    if topic_title:
        return f"{topic_title} — {cat}" if style == "topic-first" else f"{cat} — {topic_title}"
    return f"{cat} — What Matters Now"
    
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

def _brief(txt: str, n=650) -> str:
    t = re.sub(r"\s+", " ", txt or "")
    return (t[:n] + "…") if len(t) > n else t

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

    # 1) 1차 크롤
    crawled = _crawl(cat) if _HAS_GENERIC_CRAWLER else []
    all_text = "\n".join([it.get("text", "") for it in crawled])
    summary_en = _brief(all_text, 650)
    summary_kr = translate_to_ko(summary_en) if summary_en else ""

    # 2) 길이 부족 → 완화 재시도 (시그니처 호환 래퍼 사용)
    if _text_len(summary_en) < 900 and _HAS_GENERIC_CRAWLER:
        wl = [d.strip() for d in (os.getenv("CRAWL_WHITELIST") or "").split(",") if d.strip()] or None
        crawled_fb = _fallback_crawl_run(_crawl_run, wl, max_pages=60, min_chars=200, require_img=False)
        if crawled_fb:
            crawled = (crawled or []) + crawled_fb
            all_text = "\n".join([it.get("text", "") for it in crawled])
            summary_en = _brief(all_text, 650)
            summary_kr = translate_to_ko(summary_en) if summary_en else ""

    # 3) 히어로/갤러리
    hero_image_url, gallery = pick_hero_and_gallery(crawled)

    # 4) 토픽 타이틀(가장 긴 제목 우선)
    titles = sorted([(it.get("title") or "") for it in crawled], key=lambda s: len(s), reverse=True)
    topic_title = (titles[0] if titles else "").strip()

    # 5) 최종 제목/슬러그
    final_title = _auto_title(cat, topic_title)
    final_slug = _slugify(final_title)

    # 6) 제품카드 (모든 주제, 음악/영화는 굿즈/소품을 리코멘더가 판단)
    region = os.getenv("REGION") or "KR"
    product_cards = _recommend_products(cat, crawled, topic={"title": topic_title}, region=region, limit=8) or []
    product_cards = _ensure_product_images(product_cards, crawled)  # ★ 추가
    
    # 7) 템플릿 렌더
    tpl_dir = os.path.join(os.path.dirname(__file__), "templates")
    env = Environment(loader=FileSystemLoader(tpl_dir))
    html_out = env.get_template("base.html").render(
        title=final_title,
        category=cat,
        date_str=datetime.now().strftime("%Y-%m-%d"),
        meta_desc=summary_en,
        hero_image_url=hero_image_url,
        gallery=gallery,
        summary_en=summary_en,
        summary_kr=summary_kr or summary_en,
        thoughts_en="",  # 너 생각/코멘트 섹션은 다음 패치에서 붙이자
        thoughts_kr="",
        product_cards=product_cards,
        sources=[{"title": it.get("title"), "url": it.get("url")} for it in (crawled or [])],
        kbeauty_ings=[],
        fashion_care=[],
    )
    
    html_out = _auto_anchorize_headings(html_out)  # ★ 추가

    # 8) 보정: 템플릿에서 이미지가 추가/정리되었을 경우, 히어로 재추출(없을 때만)
    if not hero_image_url:
        hero_image_url = _first_img_src(html_out)

    return {
        "category": cat,
        "title": final_title,
        "slug": final_slug,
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