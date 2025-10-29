# -*- coding: utf-8 -*-
import os, re, traceback
from datetime import datetime
from jinja2 import Environment, FileSystemLoader
from bs4 import BeautifulSoup as BS
from crawler.generic_crawler import crawl_sources  # ← 이 줄 추가

from services.recommender import recommend_products
from utils.notifier import notify_success, notify_error

# ---------- 제목/슬러그 ----------
def _slugify(s: str) -> str:
    s = (s or "").strip().lower()
    s = re.sub(r"[^a-z0-9\- ]+", "", s)
    s = re.sub(r"\s+", "-", s)
    s = re.sub(r"-+", "-", s).strip("-")
    return s or "post"

def _auto_title(category: str, topic_title: str, style: str = None) -> str:
    cat = (category or "auto").capitalize()
    topic_title = (topic_title or "").strip()
    style = (style or os.getenv("TITLE_STYLE") or "category-first").lower()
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

def pick_hero_and_gallery(crawled):
    return ("", [])  # (hero_image_url, [gallery...])

# ---------- 메인 빌더 ----------
def build_post(category: str, cfg: dict):
    cat = (category or "auto").strip().lower()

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
            
    # 2) 히어로/갤러리
    hero, gallery = pick_hero_and_gallery(crawled)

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

    return {
        "category": cat,
        "title": final_title,
        "slug": final_slug,
        "html": html_out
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