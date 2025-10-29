# -*- coding: utf-8 -*-
import os, re, traceback
from datetime import datetime
from jinja2 import Environment, FileSystemLoader
from bs4 import BeautifulSoup as BS

from services.recommender import recommend_products
from utils.notifier import notify_success, notify_error

# ---- 제목/슬러그 헬퍼 ----
def _slugify(s: str) -> str:
    s = (s or "").strip().lower()
    s = re.sub(r"[^a-z0-9\- ]+", "", s)
    s = re.sub(r"\s+", "-", s)
    s = re.sub(r"-+", "-", s).strip("-")
    return s or "post"

def _auto_title(category: str, topic_title: str, style: str = None) -> str:
    cat = (category or "auto").capitalize()
    topic_title = (topic_title or "").strip()
    style = (style or os.environ.get("TITLE_STYLE") or "category-first").lower()
    if topic_title:
        return f"{topic_title} — {cat}" if style == "topic-first" else f"{cat} — {topic_title}"
    return f"{cat} — What Matters Now"

# ---- 더미 요약/갤러리/크롤(당신 레포의 실제 함수로 대체 가능) ----
def summarize_en(crawled): return "Key takeaways from today’s sources."
def summarize_kr(crawled): return "오늘의 핵심만 간단히 정리했습니다."
def crawl_sources(category): return []  # 실제 크롤러로 대체
def pick_hero_and_gallery(crawled): return ("", [])

# ---- 길이 계산 ----
def _text_len(html):
    return len(BS(html or "", "html.parser").get_text(" ", strip=True))

def build_post(category: str, cfg: dict):
    cat = (category or "auto").strip().lower()

    # 1) 크롤 및 요약
    crawled = crawl_sources(cat) or []
    summary_en = summarize_en(crawled)
    summary_kr = summarize_kr(crawled)

    # 2) 히어로/갤러리
    hero, gallery = pick_hero_and_gallery(crawled)

    # 3) 토픽 추출(간단판: 가장 긴 제목) — 카테고리별 전용 로직은 여기에 주입
    titles = sorted([(it.get("title") or "") for it in crawled], key=lambda s: len(s), reverse=True)
    topic_title = (titles[0] if titles else "").strip()

    # 4) 최종 제목/슬러그
    final_title = _auto_title(cat, topic_title)
    final_slug  = _slugify(final_title)

    # 5) 제품카드(모든 주제 공통) — music/movie도 굿즈/소품으로 자동 매칭됨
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

# ---- 메인(예시) ----
def main():
    try:
        category = (os.getenv("CATEGORY") or "auto").strip().lower()
        post = build_post(category, {})
        html_out = post["html"]

        # 길이 가드
        LMIN = int(os.getenv("MIN_HTML_TEXT_LEN", "900"))
        wp_len = _text_len(html_out)
        if wp_len < LMIN:
            raise RuntimeError(f"LEN_GUARD: text_len={wp_len} < {LMIN}")

        # 게시 로직은 기존 deploy_all.py에서 처리한다고 가정
        # 성공 알림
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