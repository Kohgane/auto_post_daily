import os, random, re
from slugify import slugify
from jinja2 import Environment, FileSystemLoader, select_autoescape
from dataclasses import dataclass

from ..crawler.generic_news import crawl_sources
from ..crawler.product_crawler import extract_open_graph, simple_product_card, summarize_html, build_amazon_url, build_coupang_deeplink
from ..services.maps import embed_map_iframe
from ..services.tmdb import pick_from_list as tmdb_pick
from ..services.youtube import pick_from_playlist as yt_pick
from ..services.google_books import pick_random_by_keyword

# 맨 위 near imports 아래에 예외 카테고리 지정
NO_PRODUCT_CARDS = {"music", "movie"}

def build_post(category:str, cfg:dict)->dict:
    ...
    products = cfg.get("products") or []
    # 음악/영화에는 제품카드 숨김
    product_cards = _compose_product_cards(products) if (products and category not in NO_PRODUCT_CARDS) else []
    ...
    html = tpl.render(
        ...
        # review_mode는 이제 광고 로드와 무관. 필요하면 다른 용도로 사용.
        review_mode=review_mode,
        adsense_client=os.environ.get("ADSENSE_CLIENT"),
        adsense_slot=os.environ.get("ADSENSE_SLOT"),
    )


@dataclass
class Block:
    heading: str
    html: str
    embed_map: str|None = None

def _env():
    tpl_dir = os.path.join(os.path.dirname(__file__), "templates")
    env = Environment(
        loader=FileSystemLoader(tpl_dir),
        autoescape=select_autoescape(["html"])
    )
    env.globals["enumerate"] = enumerate
    return env

def _pick_hero(crawled_items:list, fallback_url:str=None):
    # Choose first with image tag in html or fallback
    if crawled_items:
        for it in crawled_items:
            if 'img' in it.get("html",""):
                # naive scrape first image src
                import bs4
                s = bs4.BeautifulSoup(it["html"], "html.parser")
                img = s.find("img")
                if img and img.get("src"):
                    return img["src"]
    return fallback_url or "https://placehold.co/1200x630/png?text=AutoPoster"

def _tone_passages(category:str):
    # "후쯔파" & human-like texture
    openers = [
        f"솔직히 {category}는 공부보다 습관 싸움이다. 그래서 오늘은 '되는 것'만 남겼다.",
        f"{category} 얘기만 나오면 피드가 시끄럽다. 불필요한 수식은 덜어내고 손에 잡히는 팁만.",
        f"현장에서 부딪힌 사람만 아는 디테일을 모아봤다. 포장 대신 실전."
    ]
    closers = [
        "과장 없이 썼다. 반박은 환영, 실험은 더 환영.",
        "내 돈/내 시간 기준으로 정리했다. 당신의 기준으로 가볍게 수정해서 써보자.",
        "내려놓을 건 내려놓자. 대신 오늘 하나는 해보자."
    ]
    return random.choice(openers), random.choice(closers)

def _compose_product_cards(products:list):
    cards = []
    tag = os.environ.get("AMAZON_ASSOC_TAG")
    partner = os.environ.get("COUPANG_ACCESS_KEY")
    secret = os.environ.get("COUPANG_SECRET_KEY")
    for p in products:
        title = p.get("title") or "추천 제품"
        img = p.get("image") or "https://placehold.co/600x400"
        buy = p.get("buy_url") or ""
        price = p.get("price_text")
        src = p.get("source","store")
        # If ASIN given, make an Amazon link
        if p.get("asin") and tag:
            buy = build_amazon_url(p["asin"], tag)
        # If Coupang URL provided, convert to deeplink
        if "coupang.com" in (buy or "") and partner and secret:
            buy = build_coupang_deeplink(partner, secret, buy)
        excerpt = p.get("excerpt") or ""
        cards.append(simple_product_card(title, img, price, buy, src, excerpt))
    return cards

def build_post(category:str, cfg:dict)->dict:
    # Decide sources
    cat_cfg = (cfg or {}).get("categories", {}).get(category, {})
    review_mode = bool(cat_cfg.get("review_mode"))
    needs_map = bool(cat_cfg.get("needs_map"))
    seed_urls = cat_cfg.get("crawl_sources") or []

    crawled = crawl_sources(seed_urls, limit=5) if seed_urls else []
    hero = _pick_hero(crawled)

    opener, closer = _tone_passages(category)

    # Construct content blocks (mix of crawled summaries + opinion)
    blocks = []
    headings = []

    # 1) What matters
    h1 = "핵심만 먼저 쌓자"
    headings.append(h1)
    html1 = "<p>" + opener + "</p>"
    if crawled:
        html1 += "<ul>"
        for it in crawled[:3]:
            html1 += f'<li><a href="{it["url"]}" target="_blank" rel="nofollow noopener">{it["url"]}</a></li>'
        html1 += "</ul>"
    blocks.append(Block(h1, html1))

    # 2) Field notes (summary)
    h2 = "현장 노트"
    headings.append(h2)
    summaries = []
    citations = []
    for it in crawled[:3]:
        s = summarize_html(it["html"], max_len=600)
        summaries.append(f"<p>{s}</p>")
        citations.append({"title": it["url"], "url": it["url"]})
    html2 = "\n".join(summaries) if summaries else "<p>관련 아티클을 더 수집 중.</p>"
    blocks.append(Block(h2, html2))

    # 3) Map block for travel/kcafe
    embed = None
    if needs_map:
        q = cfg.get("map_query") or category
        embed = embed_map_iframe(q)
    h3 = "바로 써먹는 지도"
    if embed:
        headings.append(h3)
        blocks.append(Block(h3, "<p>핀이 박힌 지도를 참고해 바로 동선 짜자.</p>", embed_map=embed))

    # 4) My take
    h4 = "딱 잘라 말하자면"
    headings.append(h4)
    opinion = "<p>여기서부터는 내 결론. 데이터와 체감의 중간 지점을 잡았다.</p><blockquote>" + closer + "</blockquote>"
    blocks.append(Block(h4, opinion))

    # Product cards (if any provided upstream in cfg)
    products = cfg.get("products") or []
    product_cards = _compose_product_cards(products) if products else []

    # Title/subtitle
    title = cfg.get("title") or f"{category.capitalize()} — 오늘 바로 써먹는 가이드"
    subtitle = cfg.get("subtitle") or "풍성한 본문 · 출처표시 · 사람 냄새 · 객관/주관 밸런스"

    # Assemble HTML
    env = _env()
    tpl = env.get_template("base.html")
    html = tpl.render(
        title=title,
        subtitle=subtitle,
        hero_image_url=hero,
        headings=headings,
        content_blocks=blocks,
        citations=citations,
        product_cards=product_cards,
        review_mode=review_mode,
        adsense_client=os.environ.get("ADSENSE_CLIENT"),
        adsense_slot=os.environ.get("ADSENSE_SLOT"),
    )
    slug = slugify(title)[:80]
    return {"title": title, "slug": slug, "html": html}
