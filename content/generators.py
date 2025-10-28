# -*- coding: utf-8 -*-
import os, html as _html
from slugify import slugify
from bs4 import BeautifulSoup as BS
from jinja2 import Environment, FileSystemLoader, select_autoescape
from utils.products import guess_product_cards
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
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TPL_DIR  = os.path.join(BASE_DIR, "content", "templates")
def _env():
    return Environment(loader=FileSystemLoader(TPL_DIR), autoescape=select_autoescape(["html","xml"]))

def _h(s): return _html.escape(s or "", quote=True)

MOCK_ON_EMPTY = os.environ.get("MOCK_ON_EMPTY", "true").lower() == "true"

class Block:
    def __init__(self, heading: str, html: str):
        self.heading = heading
        self.html = html

def _text_len(html):
    try:
        return len(BS(html or "", "html.parser").get_text(" ", strip=True))
    except Exception:
        return len(html or "")

def build_post(category: str, cfg: dict) -> dict:
    """
    한-영 병기 자동 포스트 생성:
    - 크롤링 → 요약 → 내 생각
    - 썸네일/갤러리
    - 추천 제품 카드
    - 출처
    """
    from crawler.generic_news import crawl_sources

    category = (category or "auto").strip().lower()
    seeds = seed_sources_for(category)
    try:
        crawled = crawl_sources(seeds, limit=8, env_prefix=category)
    except Exception:
        crawled = []

    # 요약/출처
    summary_en_html, citations = summarize_crawled(crawled, max_len=1100)
    thoughts_en_html = personal_take(category, crawled, summary_en_html)

    # 번역
    summary_kr_html = to_korean(summary_en_html)
    thoughts_kr_html = to_korean(thoughts_en_html)

    # ★ 번역이 비거나 실패하면 최소 보장(영문으로 대체) — 비어 보이는 것 방지
    from bs4 import BeautifulSoup as BS
    def _plain(s): 
        try: return BS(s or "", "html.parser").get_text(" ", strip=True)
        except Exception: return s or ""

    if not _plain(summary_kr_html):
        summary_kr_html = summary_en_html
    if not _plain(thoughts_kr_html):
        thoughts_kr_html = thoughts_en_html
        
    # 섹션
    blocks_en = [
        Block("Fast Summary", summary_en_html),
        Block("My Take", thoughts_en_html),
    ]
    # 갤러리 유지
    # --- 이미지
    hero = hero_from_crawled(crawled) or "https://placehold.co/1200x630/png?text=Guide"
    gallery = gallery_from_crawled(crawled, limit=3)

    if gallery:
        g_en = "".join([f'<a href="{img}" target="_blank" rel="nofollow noopener"><img src="{img}" alt="" loading="lazy" decoding="async"></a>' for img in gallery])
        blocks_en.append(Block("Images", g_en))
    blocks_kr = [ Block("요약", summary_kr_html),
                  Block("내 생각", thoughts_kr_html) ]
    if gallery:
        g_kr = "".join([f'<a href="{img}" target="_blank" rel="nofollow noopener"><img src="{img}" alt="" loading="lazy" decoding="async"></a>' for img in gallery])
        blocks_kr.append(Block("이미지", g_kr))
    # --- 추천 제품 (음악/영화는 광고만)
    no_product = category in {"music","movie"}
    product_cards = [] if no_product else guess_product_cards(category, crawled, limit=6)

    # 출처
    if not citations:
        citations = [{"title": it.get("title") or it.get("url"), "url": it.get("url")} for it in (crawled[:6] if crawled else [])]

    # 제목/부제 + 메타 설명
    title = random_title_en(category)
    subtitle = "출처 요약 · 체크리스트 · 한·영 병기 · 내 생각 포함"
    meta_desc = meta_excerpt(title, "".join(b.html for b in blocks_en), "".join(b.html for b in blocks_kr))

    # JSON-LD (퍼블리시 직전 URL 모를 수 있으므로 자리표시자)
    json_ld = build_article_ld(title, url="https://example.com", hero=hero, description=meta_desc, category=category)

    # 렌더
    tpl = _env().get_template("base.html")
    html_out = tpl.render(
        title=title, subtitle=subtitle, hero_image_url=hero,
        meta_desc=meta_desc,
        headings=[b.heading for b in (blocks_en + blocks_kr)],
        content_blocks_en=blocks_en, content_blocks_kr=blocks_kr,
        citations=citations, product_cards=product_cards,
        adsense_client=os.environ.get("ADSENSE_CLIENT"), adsense_slot=os.environ.get("ADSENSE_SLOT"),
        json_ld=json_ld,
    )
    
    # --- 비었으면 MOCK 주입
    if _text_len(html_out) < 300 and MOCK_ON_EMPTY:
        blocks_en = [Block("Fast Summary","<p>자료 수집 중입니다. 핵심만 빠르게 업데이트됩니다.</p>"),
                     Block("My Take","<p>가설/리스크/기회를 중심으로 짧은 소견을 남깁니다.</p>")]
        blocks_kr = [Block("요약","<p>자료 수집 중입니다. 곧 업데이트됩니다.</p>"),
                     Block("내 생각","<p>현실적인 선택지를 기준으로 판단합니다.</p>")]
        html_out = tpl.render(
            title=title, subtitle=subtitle, hero_image_url=hero,
            headings=[b.heading for b in (blocks_en + blocks_kr)],
            content_blocks_en=blocks_en,
            content_blocks_kr=blocks_kr,
            citations=citations,
            product_cards=product_cards,
            adsense_client=os.environ.get("ADSENSE_CLIENT"),
            adsense_slot=os.environ.get("ADSENSE_SLOT"),
            json_ld=None,
        )

    slug = slugify(title)[:90]
    labels = [category.capitalize()]
    return {"title": title, "slug": slug, "html": html_out, "hero": hero,"labels": labels, "category": category, "meta_desc": meta_desc}