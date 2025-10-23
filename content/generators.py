import os, random
from dataclasses import dataclass
from slugify import slugify
from jinja2 import Environment, FileSystemLoader, select_autoescape
from crawler.generic_news import crawl_sources
from crawler.product_crawler import summarize_html, simple_product_card, build_amazon_url, build_coupang_deeplink
from services.maps import embed_map_iframe
from services.schema import article_ldjson, review_ldjson
from services.youtube import pick_from_playlist as yt_pick
from utils.cloudinary_rewrite import rewrite_images_to_cloudinary
NO_PRODUCT_CARDS = {"music", "movie"}
DEFAULT_SEEDS = {
  "music": ["https://pitchfork.com/latest/","https://www.rollingstone.com/music/music-news/","https://www.nme.com/reviews"],
  "movie": ["https://www.rottentomatoes.com/browse/movies_at_home/","https://www.indiewire.com/film/"],
  "travel": ["https://www.lonelyplanet.com/articles","https://www.timeout.com/"],
  "kcafe": ["https://magazine.hankyung.com/business"],
  "tech": ["https://www.theverge.com/tech","https://arstechnica.com/"],
  "crypto": ["https://cointelegraph.com/","https://www.theblock.co/"],
  "books": ["https://www.nytimes.com/section/books/review"]
}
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
def _tone(category):
    opens=[f"{category}—쓸모 있는 핵심만 남겼다.", f"{category}는 결국 습관 싸움. 오늘 당장 쓰자."]
    closes=["반박은 환영, 실험은 더 환영.","내려놓을 건 내려놓고, 오늘 하나만 실행."]
    return random.choice(opens), random.choice(closes)
def _hero_from_sources(category, crawled, yt_item=None):
    if yt_item and yt_item.get("thumbnail"): return yt_item["thumbnail"]
    if crawled:
        import bs4
        for it in crawled:
            s = bs4.BeautifulSoup(it["html"], "html.parser")
            img = s.find("img")
            if img and img.get("src"): return img["src"]
    return "https://placehold.co/1200x630/png?text=AutoPoster"
def _default_seeds_for(category, cat_cfg):
    return (cat_cfg or {}).get("crawl_sources") or DEFAULT_SEEDS.get(category) or []
def _compose_music_movie(category, crawled, yt_item):
    blocks=[]; heads=[]
    h1="핵심 한눈에"; heads.append(h1)
    hero_note = f"<p>오늘의 픽: <b>{yt_item['title']}</b></p>" if yt_item else "<p>큐레이션 업데이트 중</p>"
    refs = "".join([f'<li><a href="{it["url"]}" target="_blank" rel="nofollow noopener">{it["url"]}</a></li>' for it in crawled[:3]])
    blocks.append(Block(h1, hero_note + ("<ul>"+refs+"</ul>" if refs else "")))
    h2="좋았던 점"; heads.append(h2)
    blocks.append(Block(h2, "<ul><li>사운드/연출의 결이 선명하다.</li><li>하이라이트 순간을 명확히 남긴다.</li></ul>"))
    h3="아쉬운 점"; heads.append(h3)
    blocks.append(Block(h3, "<ul><li>구조적으로 반복되는 지점이 길게 느껴질 수 있다.</li></ul>"))
    if yt_item and yt_item.get("description"):
        h4="트랙/장면 하이라이트"; heads.append(h4)
        desc = yt_item["description"][:1200].replace("\n","<br/>")
        blocks.append(Block(h4, f"<p>{desc}</p>"))
    h5="한줄 평"; heads.append(h5)
    blocks.append(Block(h5, "<p>집중할 포인트만 남기면 충분하다.</p>"))
    return blocks, heads
def _compose_generic(category, crawled, needs_map, map_query):
    blocks=[]; heads=[]
    h1="핵심 링크"; heads.append(h1)
    refs = "".join([f'<li><a href="{it["url"]}" target="_blank" rel="nofollow noopener">{it["url"]}</a></li>' for it in crawled[:5]])
    blocks.append(Block(h1, "<ul>"+(refs or "<li>자료 수집 중</li>")+"</ul>"))
    h2="요약/근거"; heads.append(h2)
    summ=[]
    for it in crawled[:3]:
        s = summarize_html(it["html"], max_len=900); summ.append(f"<p>{s}</p>")
    blocks.append(Block(h2, ("\n".join(summ) if summ else "<p>요약 업데이트 중</p>")))
    if needs_map:
        embed = embed_map_iframe(map_query or category)
        if embed:
            h3="바로 쓰는 지도"; heads.append(h3)
            blocks.append(Block(h3, "<p>핵심 포인트를 지도에 바로 찍었다.</p>", embed_map=embed))
    h4="장단점/리스크"; heads.append(h4)
    blocks.append(Block(h4, "<ul><li>장점: …</li><li>단점/리스크: …</li></ul>"))
    return blocks, heads
def build_post(category:str, cfg:dict)->dict:
    cat_cfg=(cfg or {}).get("categories", {}).get(category, {})
    needs_map=bool(cat_cfg.get("needs_map"))
    seeds = _default_seeds_for(category, cat_cfg)
    yt_item=None
    if category in {"music","movie"}:
        try: yt_item = yt_pick(os.environ.get("YOUTUBE_PLAYLIST_ID"))
        except Exception: yt_item=None
    crawled = crawl_sources(seeds, limit=6, env_prefix=category) if seeds else []
    blocks, heads = (_compose_music_movie(category, crawled, yt_item)
                     if category in {"music","movie"}
                     else _compose_generic(category, crawled, needs_map, cfg.get("map_query")))
    citations = [{"title": it["url"], "url": it["url"]} for it in crawled[:6]]
    hero = _hero_from_sources(category, crawled, yt_item)
    products = cfg.get("products") or []; product_cards=[]
    if products and category not in NO_PRODUCT_CARDS:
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
    url_hint=cfg.get("url_hint") or ""
    json_ld = (review_ldjson(title, subtitle, url_hint, hero, item_name=title)
               if category in {"music","movie"} else
               article_ldjson(title, subtitle, url_hint, hero, section=category))
    env=_env(); tpl=env.get_template("base.html")
    html = tpl.render(title=title, subtitle=subtitle, hero_image_url=hero,
        headings=heads, content_blocks=blocks, citations=citations, product_cards=product_cards,
        adsense_client=os.environ.get("ADSENSE_CLIENT"), adsense_slot=os.environ.get("ADSENSE_SLOT"), json_ld=json_ld)
    if os.environ.get("REPLACE_IMAGES_WITH_CLOUDINARY","false").lower()=="true":
        html = rewrite_images_to_cloudinary(html, folder=category)
    slug = slugify(title)[:80]
    return {"title": title, "slug": slug, "html": html}
