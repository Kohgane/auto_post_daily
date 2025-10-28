# -*- coding: utf-8 -*-
import os, html as _html
from slugify import slugify
from bs4 import BeautifulSoup as BS
from jinja2 import Environment, FileSystemLoader, select_autoescape
from utils.products import guess_product_cards
import datetime  # ← 추가
# 상단 import에 추가
from utils.title import random_title as random_title_en
# 나머지 로직은 그대로, title = random_title_en(category)
# ===== 유틸 모듈 =====
from utils.writer import summarize_crawled, personal_take, random_title_en
from utils.images import hero_from_crawled, gallery_from_crawled
from utils.translator import to_korean
from utils.templates import seed_sources_for
from utils.seo import meta_excerpt, build_article_ld  # ★ 추가

# ===== 템플릿 로더 (절대경로) =====
TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), "templates")
env = Environment(
    loader=FileSystemLoader(TEMPLATE_DIR),
    autoescape=select_autoescape(["html", "xml"]),
)

MOCK_ON_EMPTY = os.environ.get("MOCK_ON_EMPTY", "true").lower() == "true"

class Block:
    def __init__(self, heading: str, html: str):
        self.heading = heading
        self.html = html
def _ensure_minimum(text_html: str, fallback_para: str) -> str:
    """빈 문자열 방지: 최소 문단 1개라도 채움"""
    try:
        plain = BS(text_html or "", "html.parser").get_text(" ", strip=True)
    except Exception:
        plain = text_html or ""
    if len(plain) < 40:
        return f"<p>{fallback_para}</p>"
    return text_html

def _section_html(title: str, inner: str) -> str:
    return f"<h2 id='{title}'>{title.title()}</h2><div class='section'>{inner}</div>"

def build_post(category: str, cfg: dict) -> dict:
    # 1) 데이터 기반(크롤 결과 등) 가져오기
    crawled = (cfg or {}).get("crawled_items") or []
    date_now = datetime.datetime.now()
    date_str = date_now.strftime("%Y-%m-%d")
    date_year = date_now.strftime("%Y")

    # 2) 타이틀/슬러그
    title_en = random_title_en(category or "auto")
    title = title_en if category != "kbeauty" else f"K-Beauty — {title_en.split('—')[-1].strip()}"
    slug = (title.lower()
                 .replace("—", "-")
                 .replace(" ", "-")
                 .replace("·", "-")
                 .replace("--", "-"))

    # 3) 요약/출처/내 생각
    summary_en_html, citations = summarize_crawled(crawled, max_len=700)
    thoughts_en_html = personal_take(category, crawled, summary_en_html)

    # 번역(있으면) → 최소 보장
    try:
        from utils.translate import to_korean
        summary_kr_html = to_korean(summary_en_html) or ""
        thoughts_kr_html = to_korean(thoughts_en_html) or ""
    except Exception:
        summary_kr_html = ""
        thoughts_kr_html = ""

    summary_kr_html = _ensure_minimum(summary_kr_html, "핵심만 빠르게 정리합니다. 오늘 바로 적용할 수 있는 실전 팁을 담았습니다.")
    thoughts_kr_html = _ensure_minimum(thoughts_kr_html, "결론: 장비보다 구조와 거리, 그리고 반복입니다. 실행 단서 하나로 오늘 바로 시작하세요.")
    summary_en_html = _ensure_minimum(summary_en_html, "Quick hits you can apply today. Structure, distance, and one small repeatable win.")
    thoughts_en_html = _ensure_minimum(thoughts_en_html, "Bottom line: gear follows constraints. Anchor one habit and repeat.")

    # 4) 이미지/추천제품
    hero = hero_from_crawled(crawled) or (cfg.get("default_hero") if cfg else None)
    gallery = []
    if hero: gallery.append(hero)
    # 크롤에서 몇 장 더 끌어오되, 최소 2~4장 확보 시도
    if len(gallery) < 4 and crawled:
        for it in crawled:
            if len(gallery) >= 4: break
            u = it.get("og_image") or it.get("image")
            if u and u not in gallery:
                gallery.append(u)
    # 최소 보장(플레이스홀더)
    while len(gallery) < 2:
        gallery.append("https://placehold.co/960x600?text=Image")

    product_cards = guess_product_cards(category, crawled, limit=6) or []
    if not product_cards:
        # 최소 보장
        product_cards = [{
            "href": "https://www.amazon.com/s?k=camera+strap",
            "img": "https://placehold.co/640x400?text=camera+strap",
            "title": "Camera Strap"
        }]

    # 5) 출처
    sources = [{"title": c.get("title") or c.get("url"), "url": c.get("url")} for c in citations if c.get("url")]

    # 6) 템플릿 렌더
    tpl = env.get_template("base.html")
    meta_desc = BS(summary_en_html, "html.parser").get_text(" ", strip=True)[:280]
    html_out = tpl.render(
        title=title,
        date_str=date_str,
        date_year=date_year,
        category=category,
        meta_desc=meta_desc,
        hero_image_url=hero,
        gallery=gallery,
        summary_en=summary_en_html,
        summary_kr=summary_kr_html,
        thoughts_en=thoughts_en_html,
        thoughts_kr=thoughts_kr_html,
        product_cards=product_cards,
        sources=sources,
    )

    return {
        "title": title,
        "slug": slug,
        "html": html_out,
        "hero": hero,
        "labels": [category] if category else [],
        "category": category,
        "meta_desc": meta_desc,
    }