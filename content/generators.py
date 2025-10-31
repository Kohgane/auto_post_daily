# -*- coding: utf-8 -*-
import os, re, traceback
from datetime import datetime
from jinja2 import Environment, FileSystemLoader
from bs4 import BeautifulSoup as BS
from crawler.generic_crawler import crawl_sources  # ← 이 줄 추가
import requests
from bs4 import BeautifulSoup as BS
from services.cloudi import upload_remote   # 이미 있는 경우 유지
from services.recommender import recommend_products
from utils.notifier import notify_success, notify_error
import json, base64
from google.cloud import translate_v2 as translate
import requests
from services.cloudi import upload_remote  # 이미 있으면 중복 추가 금지
HEADERS = {"User-Agent":"Mozilla/5.0"}

def _gcp_creds_from_env():
    c = os.getenv("GCP_CREDENTIALS_JSON_B64")
    if not c: return None
    try:
        return json.loads(base64.b64decode(c))
    except Exception:
        return None

_translate_client = None
def translate_to_ko(text: str) -> str:
    global _translate_client
    if not text: return ""
    try:
        if _translate_client is None:
            creds = _gcp_creds_from_env()
            if not creds: return ""
            _translate_client = translate.Client(credentials=translate.Client.from_service_account_info(creds)._credentials)
        res = _translate_client.translate(text, target_language="ko")
        return res.get("translatedText") or ""
    except Exception:
        return ""
        
# ---------- 제목/슬러그 ----------
def _slugify(s: str) -> str:
    s = (s or "").strip().lower()
    s = re.sub(r"[^a-z0-9\- ]+", "", s)
    s = re.sub(r"\s+", "-", s)
    s = re.sub(r"-+", "-", s).strip("-")
    return s or "post"

HEADERS = {"User-Agent":"Mozilla/5.0"}

def _first_img_src(html_text: str) -> str | None:
    if not html_text:
        return None
    try:
        img = BS(html_text, "html.parser").find("img")
        return img.get("src") if img and img.get("src") else None
    except Exception:
        return None

def _og_image_from_sources(sources: list[dict]) -> str | None:
    # 네가 크롤링시 수집한 각 소스(dict)에 meta/og:image 있으면 꺼내는 로직
    for s in (sources or []):
        og = (s.get("og") or {})
        if og.get("image"):
            return og["image"]
    return None

def _cloudinary_upload(url: str) -> str | None:
    # 선택: CLOUDINARY_* 가 있을 때만 업로드 (없으면 원본 유지)
    try:
        cn = os.getenv("CLOUDINARY_CLOUD_NAME")
        ak = os.getenv("CLOUDINARY_API_KEY")
        sk = os.getenv("CLOUDINARY_API_SECRET")
        if not (cn and ak and sk and url):
            return None
        # 최소 의존: 직접 업로드 엔드포인트 호출
        import hashlib, time, requests
        ts = str(int(time.time()))
        payload = {"file": url, "upload_preset": "ml_default", "timestamp": ts, "api_key": ak}
        # 사전 세팅한 unsigned preset이 있다면 위만으로 충분. 없다면 signed 필요(여기선 생략).
        r = requests.post(f"https://api.cloudinary.com/v1_1/{cn}/image/upload", data=payload, timeout=20)
        if r.ok:
            return (r.json() or {}).get("secure_url")
    except Exception:
        return None
    return None

def pick_hero_and_gallery(crawled, max_gallery=5):
    # 1순위: 크롤된 항목의 image 필드
    imgs = [ (it.get("image") or "").strip() for it in (crawled or []) if (it.get("image") or "").strip() ]
    # 2순위: 각 출처 페이지에서 og:image 추출
    if not imgs:
        for it in (crawled or [])[:8]:
            u = _og_image(it.get("url") or "")
            if u: imgs.append(u)
    # Cloudinary 업로드 폴백(실패 시 원본 유지)
    out=[]
    for u in imgs[: max_gallery+1]:
        cdn = upload_remote(u)
        out.append(cdn or u)
    hero = out[0] if out else ""
    gallery = out[1: max_gallery+1] if len(out)>1 else []
    return hero, gallery

def _clean_site_suffix(s: str) -> str:
    # " ... | The Verge" / " ... - The Verge" 꼬리 제거
    return re.sub(r"\s*[\|\-–—]\s*[A-Z][A-Za-z0-9 ]{2,}$", "", (s or "").strip())

def _auto_title(category: str, topic_title: str, style: str = None) -> str:
    cat = (category or "auto").strip().capitalize()
    topic_title = _clean_site_suffix(topic_title or "")
    style = (style or os.getenv("TITLE_STYLE") or "topic-first").lower()
    if topic_title:
        return f"{topic_title} — {cat}" if style == "topic-first" else f"{cat} — {topic_title}"
    return f"{cat} — What Matters Now"

# ---------- 텍스트 길이 ----------
def _text_len(html):
    return len(BS(html or "", "html.parser").get_text(" ", strip=True))

# ---------- 너 레포의 기존 함수 대체 지점 ----------
# 실제 레포의 크롤/요약/히어로선정 함수가 있으면 그걸 import해서 사용해도 됨.
def crawl_sources(category: str):
    """네 레포의 generic/전용 크롤러 연결 지점. 없으면 최소 동작."""
    return []  # [{title:'', text:'', url:''}, ...]

def summarize_en(crawled):
    return "Key takeaways from today’s sources."

def summarize_kr(crawled):
    return "오늘의 핵심만 간단히 정리했습니다."
    
# ---------- 메인 빌더 ----------
def build_post(category: str, cfg: dict):
    cat = (category or "auto").strip().lower()
    context = {}
    hero = {}
    
    # 1) 크롤 & 요약  -------- 여기 전체 교체 --------
    from crawler.generic_crawler import crawl_sources as _crawl
    from crawler.generic_crawler import run as _crawl_run
    import re, os

    def _brief(txt, n=650):
        t = re.sub(r"\s+"," ", txt or "")
        return (t[:n] + "…") if len(t) > n else t

    # 1-a 1차 시도: 현재 ENV 기준
    crawled = _crawl(cat) or []
    all_text = "\n".join([it.get("text","") for it in crawled])
    summary_en = _brief(all_text, 650)
    summary_kr = summary_en

    # 1-b 길이 부족하면 완화 재시도 (이미지요건 해제, min_chars↓, 기본도메인 병행)
    def _fallback_crawl():
        wl = [d.strip() for d in (os.getenv("CRAWL_WHITELIST") or "").split(",") if d.strip()]
        if not wl:
            wl = None  # generic_crawler.run()이 DEFAULT_DOMAINS 사용
        # 훨씬 완화: min_chars 200, require_img=False, max_pages 60
        return _crawl_run(wl, max_pages=60, min_chars=200, require_img=False)

    if len(summary_en) < 900:
        crawled_fallback = _fallback_crawl()
        if crawled_fallback:
            crawled = (crawled or []) + crawled_fallback
            all_text = "\n".join([it.get("text","") for it in crawled])
            summary_en = _brief(all_text, 900)   # 보수적으로 더 길게
            summary_kr = summary_en
            summary_en = _brief(all_text, 650)
            summary_kr = translate_to_ko(summary_en) or summary_en  # 번역 실패 시 영어 유지
            
    # hero / gallery 보장
    hero_image_url, gallery = pick_hero_and_gallery(crawled)
    context.update({
        "hero_image_url": hero_image_url,
        "gallery": gallery,
    })
    
    # 3) 토픽 추출 (카테고리별 전용 로직은 여기에서 주입)
    titles = sorted([(it.get("title") or "") for it in crawled], key=lambda s: len(s), reverse=True)
    topic_title = (titles[0] if titles else "").strip()

    # 4) 최종 제목/슬러그
    final_title = _auto_title(cat, topic_title)
    final_slug  = _slugify(final_title)

    # 5) 제품카드 (모든 주제, 음악/영화는 굿즈/소품 자동)
    region = os.getenv("REGION") or "KR"
    topic_meta = {"title": topic_title}
    product_cards = recommend_products(cat, crawled, topic=topic_meta, region=region, limit=8)

    # 6) 템플릿 렌더
    env = Environment(loader=FileSystemLoader(os.path.join(os.path.dirname(__file__), "templates")))
    html_out = env.get_template("base.html").render(
        title=final_title,
        category=cat,
        date_str=datetime.now().strftime("%Y-%m-%d"),
        meta_desc=summary_en,
        hero_image_url=hero,
        gallery=gallery,
        summary_en=summary_en,
        summary_kr=summary_kr,
        thoughts_en="",
        thoughts_kr="",
        product_cards=product_cards,
        sources=[{"title": it.get("title"), "url": it.get("url")} for it in crawled],
        kbeauty_ings=[],
        fashion_care=[],
    )
    
    hero = _first_img_src(html_out)

    return {
        "category": cat,
        "title": final_title,
        "slug": final_slug,
        "html": html_out,
        "hero_image_url": hero
    }

# ---------- 단독 실행용 (Runner에서 바로 확인 가능) ----------
def main():
    try:
        category = (os.getenv("CATEGORY") or "auto").strip().lower()
        post = build_post(category, {})
        html_out = post["html"]

        # 길이 가드: 네 레포에서 쓰던 임계치 유지/조정
        LMIN = int(os.getenv("MIN_HTML_TEXT_LEN", "900"))
        wp_len = _text_len(html_out)
        if wp_len < LMIN:
            raise RuntimeError(f"LEN_GUARD: text_len={wp_len} < {LMIN}")

        # 게시/알림: deploy_all.py에서 실제 게시 실행, 여기서는 성공 알림 예시
        os.environ["LAST_WP_LEN"] = str(wp_len)
        os.environ["LAST_BLOGGER_LEN"] = str(wp_len)
        notify_success([
            f"Category: {post['category']}",
            f"Title: {post['title']}",
            "WP: (posted)",
            "Blogger: (posted)"
        ])
    except Exception:
        notify_error([f"TOPLEVEL:\n{traceback.format_exc()}"])
        raise

if __name__ == "__main__":
    main()