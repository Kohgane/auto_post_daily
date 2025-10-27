# -*- coding: utf-8 -*-
import os, html as _html
from slugify import slugify
from bs4 import BeautifulSoup as BS
from jinja2 import Environment, FileSystemLoader, select_autoescape
from utils.products import guess_product_cards

# ===== 템플릿 로더 (절대경로) =====
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TPL_DIR  = os.path.join(BASE_DIR, "content", "templates")
def _env():
    return Environment(loader=FileSystemLoader(TPL_DIR), autoescape=select_autoescape(["html","xml"]))

def _h(s): return _html.escape(s or "", quote=True)

# ===== 유틸 모듈 =====
from utils.writer import summarize_crawled, personal_take, random_title_en
from utils.images import hero_from_crawled, gallery_from_crawled
from utils.translator import to_korean
from utils.templates import seed_sources_for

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

    # --- 요약/사견 생성 (영문 베이스)
    summary_en, citations = summarize_crawled(crawled, max_len=900)
    thoughts_en = personal_take(category, crawled, summary_en)

    # --- 이미지
    hero = hero_from_crawled(crawled) or "https://placehold.co/1200x630/png?text=Guide"
    gallery = gallery_from_crawled(crawled, limit=3)

    # --- 한글 변환
    summary_kr = to_korean(summary_en)
    thoughts_kr = to_korean(thoughts_en)

    # --- 섹션 구성(EN/KR)
    blocks_en = [
        Block("Fast Summary", f"<p>{_h(summary_en)}</p>"),
        Block("My Take", f"<p>{_h(thoughts_en)}</p>"),
    ]
    if gallery:
        ghtml = "".join([f'<a href="{_h(img)}" target="_blank" rel="nofollow noopener"><img src="{_h(img)}" alt=""></a>' for img in gallery])
        blocks_en.append(Block("Images", ghtml))

    blocks_kr = [
        Block("요약", f"<p>{_h(summary_kr)}</p>"),
        Block("내 생각", f"<p>{_h(thoughts_kr)}</p>"),
    ]
    if gallery:
        ghtml_kr = "".join([f'<a href="{_h(img)}" target="_blank" rel="nofollow noopener"><img src="{_h(img)}" alt=""></a>' for img in gallery])
        blocks_kr.append(Block("이미지", ghtml_kr))

    # --- 추천 제품 (음악/영화는 광고만)
    no_product = category in {"music","movie"}
    product_cards = [] if no_product else guess_product_cards(category, crawled, limit=6)

    # --- 출처
    if not citations:
        citations = [{"title": it["url"], "url": it["url"]} for it in (crawled[:6] if crawled else [])]

    # --- 제목/부제
    title = random_title_en(category)
    subtitle = "핵심 요약 · 출처 기반 · 한·영 병기 · 내 생각 포함"

    # --- 템플릿 렌더
    tpl = _env().get_template("base.html")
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
    return {"title": title, "slug": slug, "html": html_out, "hero": hero}
