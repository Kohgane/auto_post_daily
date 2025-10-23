import os, random
from slugify import slugify
from jinja2 import Environment, FileSystemLoader, select_autoescape
from dataclasses import dataclass

from crawler.generic_news import crawl_sources
from crawler.product_crawler import (
    extract_open_graph,
    simple_product_card,
    summarize_html,
    build_amazon_url,
    build_coupang_deeplink,
)
from services.maps import embed_map_iframe
from services.tmdb import pick_from_list as tmdb_pick
from services.youtube import pick_from_playlist as yt_pick
from services.google_books import pick_random_by_keyword
from services.schema import article_ldjson, review_ldjson
from utils.cloudinary_rewrite import rewrite_images_to_cloudinary

NO_PRODUCT_CARDS = {"music", "movie"}

@dataclass
class Block:
    heading: str
    html: str
    embed_map: str|None = None

def _env():
    tpl_dir = os.path.join(os.path.dirname(__file__), "templates")
    env = Environment(loader=FileSystemLoader(tpl_dir), autoescape=select_autoescape(["html"]))
    env.globals["enumerate"] = enumerate
    return env

def _hero_from_crawled(items, fallback=None):
    if items:
        import bs4
        for it in items:
            s = bs4.BeautifulSoup(it["html"], "html.parser")
            img = s.find("img")
            if img and img.get("src"):
                return img["src"]
    return fallback or "https://placehold.co/1200x630/png?text=AutoPoster"

def _tone(category):
    opens = [
        f"{category} 결과만 남기는 실전 가이드.",
        f"{category}—쓸모 있는 것만 빠르게."
    ]
    closes = [
        "내려놓을 건 내려놓자. 오늘은 하나만 실행.",
        "반박은 환영, 실험은 더 환영."
    ]
    import random
    return random.choice(opens), random.choice(closes)

def _compose_blocks(category, crawled, needs_map, map_query):
    blocks=[]; heads=[]
    if category in {"movie", "music"}:
        # Review-first layout
        h1="한눈에 보는 핵심"; heads.append(h1)
        bullet=[]
        for it in crawled[:2]:
            bullet.append(f'<li><a href="{it["url"]}" target="_blank" rel="nofollow noopener">{it["url"]}</a></li>')
        html1 = "<ul>"+("".join(bullet) or "<li>리뷰 레퍼런스 수집 중</li>")+"</ul>"
        blocks.append(Block(h1, html1))

        h2="좋았던 점"; heads.append(h2)
        blocks.append(Block(h2, "<ul><li>사운드/연출의 포인트를 짚는다.</li><li>장면/트랙 예시를 든다.</li></ul>"))

        h3="아쉬운 점"; heads.append(h3)
        blocks.append(Block(h3, "<ul><li>피상적인 부분은 빼고 구조/구성 관점으로.</li></ul>"))

        h4="한줄 평"; heads.append(h4)
        blocks.append(Block(h4, "<p>선명하고 짧게. 주관/객관 균형.</p>"))

    elif category in {"travel","kcafe"}:
        h1="핵심 동선"; heads.append(h1)
        html1="<p>지도에서 시작한다. 정리된 루트에 체크리스트만 더하면 된다.</p>"
        embed = embed_map_iframe(map_query or category)
        blocks.append(Block(h1, html1, embed_map=embed))

        h2="현장 노트"; heads.append(h2)
        summ=[]
        cites=[]
        for it in crawled[:3]:
            s = summarize_html(it["html"], max_len=900); summ.append(f"<p>{s}</p>"); cites.append({"title":it["url"],"url":it["url"]})
        html2="\n".join(summ) if summ else "<p>관련 글 수집 중.</p>"
        blocks.append(Block(h2, html2))

        h3="코스트/팁"; heads.append(h3)
        blocks.append(Block(h3, "<ul><li>예산과 대안.</li><li>현지 운영시간/피크타임.</li></ul>"))

    else:  # tech/crypto/books 등 일반 가이드
        h1="핵심만 먼저"; heads.append(h1)
        bullets = []
        for it in crawled[:3]:
            bullets.append(f'<li><a href="{it["url"]}" target="_blank" rel="nofollow noopener">{it["url"]}</a></li>')
        blocks.append(Block(h1, "<ul>"+("".join(bullets) or "<li>레퍼런스 수집 중</li>")+"</ul>"))

        h2="요약/근거"; heads.append(h2)
        summ=[]; cites=[]
        for it in crawled[:3]:
            s=summarize_html(it["html"], max_len=900); summ.append(f"<p>{s}</p>"); cites.append({"title":it["url"],"url":it["url"]})
        blocks.append(Block(h2, ("\n".join(summ) if summ else "<p>자료 수집 중.</p>")))

        h3="장단점/리스크"; heads.append(h3)
        blocks.append(Block(h3, "<ul><li>장점: …</li><li>단점/리스크: …</li></ul>"))

    # 공통 결론
    h_last="딱 잘라 말하자면"; heads.append(h_last)
    _, closer = _tone(category)
    blocks.append(Block(h_last, f"<blockquote>{closer}</blockquote>"))
    return blocks, heads

def build_post(category:str, cfg:dict)->dict:
    cat_cfg=(cfg or {}).get("categories", {}).get(category, {})
    needs_map=bool(cat_cfg.get("needs_map"))
    seeds = cat_cfg.get("crawl_sources") or []
    crawled = crawl_sources(seeds, limit=6, env_prefix=category) if seeds else []
    hero = _hero_from_crawled(crawled)

    blocks, heads = _compose_blocks(category, crawled, needs_map, cfg.get("map_query"))

    # 제품카드: 외부 JSON 주입 방식 유지(음악/영화는 숨김)
    products = cfg.get("products") or []
    product_cards = []
    if products and category not in NO_PRODUCT_CARDS:
        from ..crawler.product_crawler import simple_product_card, build_amazon_url, build_coupang_deeplink
        tag=os.environ.get("AMAZON_ASSOC_TAG"); partner=os.environ.get("COUPANG_ACCESS_KEY"); secret=os.environ.get("COUPANG_SECRET_KEY")
        for p in products:
            title=p.get("title") or "추천 제품"; img=p.get("image") or "https://placehold.co/600x400"
            buy=p.get("buy_url") or ""; price=p.get("price_text"); src=p.get("source","store")
            if p.get("asin") and tag: buy=build_amazon_url(p["asin"], tag)
            if "coupang.com" in (buy or "") and partner and secret: buy=build_coupang_deeplink(partner, secret, buy)
            excerpt=p.get("excerpt") or ""
            product_cards.append(simple_product_card(title, img, price, buy, src, excerpt))

    title = cfg.get("title") or f"{category.capitalize()} — 오늘 바로 써먹는 가이드"
    subtitle = cfg.get("subtitle") or "풍성한 본문 · 출처표시 · 사람 냄새 · 객관/주관 밸런스"

    # JSON-LD
    url_hint=cfg.get("url_hint") or ""
    if category in {"music","movie"}:
        json_ld = review_ldjson(title, subtitle, url_hint, hero, item_name=title)
    else:
        json_ld = article_ldjson(title, subtitle, url_hint, hero, section=category)

    # 템플릿
    env=_env(); tpl=env.get_template("base.html")
    html = tpl.render(
        title=title, subtitle=subtitle, hero_image_url=hero,
        headings=heads, content_blocks=blocks, citations=[{"title": it["url"], "url": it["url"]} for it in crawled[:5]],
        product_cards=product_cards, review_mode=True,  # 광고는 템플릿에서 항상 로드
        adsense_client=os.environ.get("ADSENSE_CLIENT"), adsense_slot=os.environ.get("ADSENSE_SLOT"),
        json_ld=json_ld
    )

    # Cloudinary 이미지 치환 (옵션)
    if os.environ.get("REPLACE_IMAGES_WITH_CLOUDINARY","false").lower()=="true":
        html = rewrite_images_to_cloudinary(html, folder=category)

    from slugify import slugify
    slug = slugify(title)[:80]
    return {"title": title, "slug": slug, "html": html}
