import os, random, html
from dataclasses import dataclass
from slugify import slugify
from jinja2 import Environment, FileSystemLoader, select_autoescape

from crawler.generic_news import crawl_sources
from crawler.product_crawler import summarize_html, simple_product_card, build_amazon_url, build_coupang_deeplink
from services.maps import embed_map_iframe
from services.schema import article_ldjson, review_ldjson
from services.youtube import pick_from_playlist as yt_pick
from services.coingecko import fetch_market as cg_market
from services.exchange import to_usd, usdkrw_rate
from services.benchmarks import parse_benchmarks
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

# ====== Category composers ======

def _music_movie_blocks(category, crawled, yt_item):
    # mood tags simple heuristic
    mood = "<span class='badge'>chill</span> <span class='badge'>cinematic</span>" if category=='movie' else "<span class='badge'>energetic</span> <span class='badge'>nostalgic</span>"
    blocks=[]; heads=[]

    h1="핵심 한눈에"; heads.append(h1)
    hero_note = f"<p>오늘의 픽: <b>{_h(yt_item['title'])}</b> · {mood}</p>" if yt_item else "<p>큐레이션 업데이트 중</p>"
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

    # budget calculator
    nights = int(os.environ.get("TRAVEL_NIGHTS","3"))
    daily_transport = int(os.environ.get("TRAVEL_TRANSPORT_KRW","15000"))
    daily_food = int(os.environ.get("TRAVEL_FOOD_KRW","30000"))
    daily_ticket = int(os.environ.get("TRAVEL_TICKET_KRW","10000"))
    daily_misc = int(os.environ.get("TRAVEL_MISC_KRW","10000"))
    total_krw = nights*(daily_transport+daily_food+daily_ticket+daily_misc)
    total_usd = to_usd(total_krw)

    h3="예산 가이드"; heads.append(h3)
    rows=[
        ("교통 (1일)", f"{daily_transport:,}₩ (~${to_usd(daily_transport)})","지하철/버스 1일권 고려"),
        ("식비 (1일)", f"{daily_food:,}₩ (~${to_usd(daily_food)})","현지 인기 카페/맛집 중심"),
        ("입장료 (1일)", f"{daily_ticket:,}₩ (~${to_usd(daily_ticket)})","주요 명소 패스 비교"),
        ("기타 (1일)", f"{daily_misc:,}₩ (~${to_usd(daily_misc)})","심부름/기념품/팁"),
        ("합계", f"{total_krw:,}₩ (~${total_usd})", f"{nights}일")
    ]
    table = _table(["항목","예산","메모"], rows)
    note = f"<p class='note'>환율 가정: 1 USD ≈ {usdkrw_rate():,.0f}₩ (env: EXCHANGE_USDKRW)</p>"
    blocks.append(Block(h3, table + note))

    # simple itinerary
    h4="간단 일정표"; heads.append(h4)
    days_html = []
    for d in range(1, nights+1):
        poi = (crawled[d-1]["url"] if d-1 < len(crawled) else f"{category} spot {d}")
        days_html.append(f"<p><b>Day {d}</b> — 추천 포인트: <a target='_blank' href='{poi}'>링크</a></p>")
    blocks.append(Block(h4, "".join(days_html)))

    h5="체크리스트"; heads.append(h5)
    checks="<ul class='check'><li>운영시간/휴무일 확인</li><li>피크타임 회피 루트</li><li>현금/교통카드/심카드</li></ul>"
    blocks.append(Block(h5, checks))
    return blocks, heads

def _tech_blocks(category, crawled):
    blocks=[]; heads=[]
    h1="핵심 링크"; heads.append(h1)
    refs = "".join([f'<li><a href="{it["url"]}" target="_blank" rel="nofollow noopener">{it["url"]}</a></li>' for it in crawled[:6]])
    blocks.append(Block(h1, "<ul>"+(refs or "<li>자료 수집 중</li>")+"</ul>"))

    h2="요약/근거"; heads.append(h2)
    summ=[]
    for it in crawled[:4]:
        s = summarize_html(it["html"], max_len=900); summ.append(f"<p>{s}</p>")
    blocks.append(Block(h2, ("".join(summ) if summ else "<p>요약 업데이트 중</p>")))

    # benchmark standardization
    benches = parse_benchmarks(os.environ.get("BENCHMARK_JSON"))
    if benches:
        h3="벤치마크 표준화"; heads.append(h3)
        rows = []
        for b in benches:
            rows.append([_h(b.get("name","-")), _h(b.get("cpu","-")), _h(b.get("gpu","-")), str(b.get("latency_ms","-")), _h(b.get("cost","-")), _h(b.get("notes",""))])
        blocks.append(Block(h3, _table(["모델","CPU","GPU","Latency(ms)","Cost","비고"], rows)))
    else:
        h3="장단점/리스크"; heads.append(h3)
        blocks.append(Block(h3, "<ul><li>장점: 생산성/확장성/유지보수성</li><li>리스크: 러닝코스트/속도/의존성</li></ul>"))
    return blocks, heads

def _crypto_blocks(category, crawled):
    blocks=[]; heads=[]
    h1="핵심 링크"; heads.append(h1)
    refs = "".join([f'<li><a href="{it["url"]}" target="_blank" rel="nofollow noopener">{it["url"]}</a></li>' for it in crawled[:6]])
    blocks.append(Block(h1, "<ul>"+(refs or "<li>자료 수집 중</li>")+"</ul>"))

    # on-chain snapshot (coingecko)
    coin_id = os.environ.get("CRYPTO_COIN_ID","bitcoin")
    m = cg_market(coin_id, "usd")
    if m:
        h2="온체인 스냅샷"; heads.append(h2)
        rows = [
            ("가격(USD)", f"${m['price']:,}"),
            ("시가총액", f"${m['market_cap']:,}"),
            ("24h 거래량", f"${m['volume_24h']:,}"),
            ("유통량", f"{m['circ_supply']:,}"),
            ("24h 변동", f"{m['change_24h']:.2f}%"),
        ]
        blocks.append(Block(h2, _table(["지표","값"], rows)))
    else:
        h2="온체인 스냅샷"; heads.append(h2)
        blocks.append(Block(h2, "<p>API 제한으로 실시간 지표를 불러오지 못했어요. 잠시 후 자동 재시도됩니다.</p>"))

    h3="요약/리스크"; heads.append(h3)
    summ=[]
    for it in crawled[:3]:
        s = summarize_html(it["html"], max_len=600); summ.append(f"<p>{s}</p>")
    blocks.append(Block(h3, ("".join(summ) if summ else "<p>요약 업데이트 중</p>")))
    return blocks, heads

def _books_blocks(category, crawled):
    blocks=[]; heads=[]
    h1="핵심 인용"; heads.append(h1)
    quotes = []
    for it in crawled[:3]:
        s = summarize_html(it["html"], max_len=300)
        quotes.append(f"<blockquote>{s}</blockquote>")
    blocks.append(Block(h1, "".join(quotes) or "<p>인용 수집 중</p>"))

    h2="이 책이 맞는 독자"; heads.append(h2)
    blocks.append(Block(h2, "<ul class='check'><li>사례 중심의 학습을 선호</li><li>핵심만 빠르게 훑고 싶은 독자</li></ul>"))

    h3="빠른 개요"; heads.append(h3)
    blocks.append(Block(h3, "<ul><li>문제 정의 → 접근법 → 사례</li><li>핵심 개념과 도구</li></ul>"))
    return blocks, heads

# ====== build_post ======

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
    elif category == "crypto":
        blocks, heads = _crypto_blocks(category, crawled)
    else:
        blocks, heads = _tech_blocks(category, crawled)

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
