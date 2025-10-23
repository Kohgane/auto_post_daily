import os, random, html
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
  "music": [
    "https://pitchfork.com/latest/",
    "https://www.rollingstone.com/music/music-news/",
    "https://www.nme.com/reviews",
  ],
  "movie": [
    "https://www.rottentomatoes.com/browse/movies_at_home/",
    "https://www.indiewire.com/film/",
  ],
  "travel": [
    "https://www.lonelyplanet.com/articles",
    "https://www.timeout.com/",
  ],
  "kcafe": [
    "https://www.mangoplate.com/top_lists",
    "https://www.koreabizwire.com/category/lifestyle/food",
  ],
  "tech": [
    "https://www.theverge.com/tech",
    "https://arstechnica.com/",
    "https://techcrunch.com/",
  ],
  "crypto": [
    "https://cointelegraph.com/",
    "https://www.theblock.co/",
    "https://decrypt.co/",
  ],
  "books": [
    "https://www.nytimes.com/section/books/review",
    "https://www.goodreads.com/quotes",
  ]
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

def _h(s): return html.escape(s, quote=True)

def _hero_from(crawled, yt_item=None):
    if yt_item and yt_item.get("thumbnail"): return yt_item["thumbnail"]
    if crawled:
        import bs4
        for it in crawled:
            s = bs4.BeautifulSoup(it["html"], "html.parser")
            img = s.find("img")
            if img and img.get("src"): return img["src"]
    return "https://placehold.co/1200x630/png?text=AutoPoster"

def _default_seeds(category, cat_cfg):
    return (cat_cfg or {}).get("crawl_sources") or DEFAULT_SEEDS.get(category) or []

def _table(headers, rows):
    th = "".join([f"<th>{_h(h)}</th>" for h in headers])
    trs = []
    for r in rows:
        tds = "".join([f"<td>{c}</td>" for c in r])
        trs.append(f"<tr>{tds}</tr>")
    return f'<table class="table"><thead><tr>{th}</tr></thead><tbody>{"".join(trs)}</tbody></table>'

def _music_movie_blocks(category, crawled, yt_item):
    blocks=[]; heads=[]

    h1="핵심 한눈에"; heads.append(h1)
    hero_note = f"<p>오늘의 픽: <b>{_h(yt_item['title'])}</b></p>" if yt_item else "<p>큐레이션 업데이트 중</p>"
    refs = "".join([f'<li><a href="{it["url"]}" target="_blank" rel="nofollow noopener">{it["url"]}</a></li>' for it in crawled[:4]])
    blocks.append(Block(h1, hero_note + ("<ul>"+refs+"</ul>" if refs else "")))

    h2="좋았던 점"; heads.append(h2)
    blocks.append(Block(h2, "<ul class='check'><li>사운드/연출의 결을 선명하게 잡았다.</li><li>하이라이트 순간이 분명하다.</li></ul>"))

    h3="아쉬운 점"; heads.append(h3)
    blocks.append(Block(h3, "<ul><li>구조 반복 구간에서 늘어짐 가능.</li><li>개별 트랙/장면 간 응집력 이슈.</li></ul>"))

    if yt_item and yt_item.get("description"):
        h4="트랙/장면 하이라이트"; heads.append(h4)
        desc = _h(yt_item["description"][:1200]).replace("\n","<br/>")
        blocks.append(Block(h4, f"<p>{desc}</p>"))

    h5="한줄 평"; heads.append(h5)
    blocks.append(Block(h5, "<p class='badge'>집중할 포인트만 남기면 충분하다.</p>"))
    return blocks, heads

def _travel_kcafe_blocks(category, crawled, map_query):
    blocks=[]; heads=[]
    h1="핵심 동선"; heads.append(h1)
    embed = embed_map_iframe(map_query or category)
    blocks.append(Block(h1, "<p>지도에서 시작한다. 루트만 잡으면 절반은 끝났다.</p>", embed_map=embed))

    h2="현장 노트(요약)"; heads.append(h2)
    summ=[]
    for it in crawled[:4]:
        s = summarize_html(it["html"], max_len=900); summ.append(f"<p>{s}</p>")
    blocks.append(Block(h2, ("".join(summ) if summ else "<p>요약 업데이트 중</p>")))

    h3="예산 가이드"; heads.append(h3)
    rows=[
        ("교통", "₩", "지하철/버스 기준 1일권 고려"),
        ("식비", "₩", "현지 인기 카페/맛집 중심"),
        ("입장료", "₩", "주요 명소 패스 비교"),
        ("기타", "₩", "심부름/기념품/팁"),
    ]
    table = _table(["항목","예산","메모"], rows)
    blocks.append(Block(h3, table))

    h4="체크리스트"; heads.append(h4)
    checks="<ul class='check'><li>운영시간/휴무일 확인</li><li>피크타임 회피 루트</li><li>현금/교통카드/심카드</li></ul>"
    blocks.append(Block(h4, checks))
    return blocks, heads

def _tech_crypto_blocks(category, crawled):
    blocks=[]; heads=[]
    h1="핵심 링크"; heads.append(h1)
    refs = "".join([f'<li><a href="{it["url"]}" target="_blank" rel="nofollow noopener">{it["url"]}</a></li>' for it in crawled[:6]])
    blocks.append(Block(h1, "<ul>"+(refs or "<li>자료 수집 중</li>")+"</ul>"))

    h2="요약/근거"; heads.append(h2)
    summ=[]
    for it in crawled[:4]:
        s = summarize_html(it["html"], max_len=900); summ.append(f"<p>{s}</p>")
    blocks.append(Block(h2, ("".join(summ) if summ else "<p>요약 업데이트 중</p>")))

    h3="비교 요약"; heads.append(h3)
    comp = _table(
        ["항목","옵션 A","옵션 B","비고"],
        [["성능","▲","△","벤치/테스트링크 참조"],
         ["비용","△","▲","구독/트랜잭션비"],
         ["배포난이도","△","▲","런타임/인프라"]]
    )
    blocks.append(Block(h3, comp))

    h4="리스크 매트릭스"; heads.append(h4)
    risk = _table(
        ["리스크","영향","가능성","대응"],
        [["규제/정책 변화","높음","중간","모니터링 & 롤백 플랜"],
         ["의존성 보안","중간","중간","SCA & 패치 창구"],
         ["성능 퇴화","중간","높음","벤치 자동화/알람"]]
    )
    blocks.append(Block(h4, risk))
    return blocks, heads

def _books_blocks(category, crawled):
    blocks=[]; heads=[]
    h1="핵심 인용"; heads.append(h1)
    quotes = []
    for it in crawled[:3]:
        s = summarize_html(it["html"], max_len=400)
        quotes.append(f"<blockquote>{s}</blockquote>")
    blocks.append(Block(h1, "".join(quotes) or "<p>인용 수집 중</p>"))

    h2="이 책이 맞는 독자"; heads.append(h2)
    blocks.append(Block(h2, "<ul class='check'><li>개념 정리보다 사례를 좋아하는 독자</li><li>요약보다 원문을 선호하는 독자</li></ul>"))
    return blocks, heads

def build_post(category:str, cfg:dict)->dict:
    cat_cfg=(cfg or {}).get("categories", {}).get(category, {})
    needs_map=bool(cat_cfg.get("needs_map"))
    seeds = _default_seeds(category, cat_cfg)

    yt_item=None
    if category in {"music","movie"}:
        try: yt_item = yt_pick(os.environ.get("YOUTUBE_PLAYLIST_ID"))
        except Exception: yt_item=None

    crawled = crawl_sources(seeds, limit=8, env_prefix=category) if seeds else []

    if category in {"music","movie"}:
        blocks, heads = _music_movie_blocks(category, crawled, yt_item)
    elif category in {"travel","kcafe"}:
        blocks, heads = _travel_kcafe_blocks(category, crawled, cfg.get("map_query"))
    elif category == "books":
        blocks, heads = _books_blocks(category, crawled)
    else:
        blocks, heads = _tech_crypto_blocks(category, crawled)

    citations = [{"title": it["url"], "url": it["url"]} for it in crawled[:8]]
    hero = _hero_from(crawled, yt_item)

    # products (music/movie hidden)
    products = cfg.get("products") or []
    product_cards = []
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
