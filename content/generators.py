# content/generators.py (Full automation extension)
import os, random, html, json
from dataclasses import dataclass
from slugify import slugify
from jinja2 import Environment, FileSystemLoader, select_autoescape

from crawler.generic_news import crawl_sources
from crawler.product_crawler import summarize_html, simple_product_card, build_amazon_url, build_coupang_deeplink, extract_open_graph
from services.maps import embed_map_iframe
from services.schema import article_ldjson, review_ldjson
from services.youtube import pick_from_playlist as yt_pick
from services.coingecko import fetch_market as cg_market
from services.coingecko_detail import fetch_detail as cg_detail
from services.defillama import fetch_tvl
from services.exchange import to_usd, usdkrw_rate
from services.benchmarks import parse_benchmarks
from services.costing import monthly_cost_table
from services.presets import (get_benchmark_json, get_volume_tokens_per_day, get_cost_days, get_crypto_coin_id, get_crypto_protocol_slug)
from services.random_mix import pick_small_goods, PHOTO_SEEDS
from utils.cloudinary_rewrite import rewrite_images_to_cloudinary
from services.products import pick_products_for_category, render_product_cards

try:
    from services.coingecko_detail import fetch_detail as cg_detail
except Exception:
    def cg_detail(_coin_id): return {}
from services.defillama import fetch_tvl

NO_PRODUCT_CARDS = {"music", "movie"}

DEFAULT_SEEDS = {
  "music": ["https://pitchfork.com/latest/","https://www.rollingstone.com/music/music-news/","https://www.nme.com/reviews"],
  "movie": ["https://www.rottentomatoes.com/browse/movies_at_home/","https://www.indiewire.com/film/"],
  "travel": ["https://www.lonelyplanet.com/articles","https://www.timeout.com/"],
  "kcafe": ["https://www.mangoplate.com/top_lists","https://www.koreabizwire.com/category/lifestyle/food"],
  "tech": ["https://www.theverge.com/tech","https://arstechnica.com/","https://techcrunch.com/"],
  "crypto": ["https://cointelegraph.com/","https://www.theblock.co/","https://decrypt.co/"],
  "books": ["https://www.nytimes.com/section/books/review","https://www.goodreads.com/quotes"],
  "fashion": ["https://www.vogue.com/fashion","https://www.gq.com/style","https://www.hypebeast.com/fashion"],
  "kbeauty": ["https://www.koreaboo.com/tag/beauty/","https://www.allure.com/beauty-trends/k-beauty","https://sokoglam.com/blogs/news"],
  "photo": PHOTO_SEEDS
}

@dataclass
class Block:
    heading: str
    html: str
    embed_map: str|None = None

# ===== generators.py – 유틸 복구 시작 =====
def _h(s):
    import html as _html
    return _html.escape(s or "", quote=True)

class Block:
    def __init__(self, heading: str, html: str):
        self.heading = heading
        self.html = html

def _table(headers, rows):
    th = "".join([f"<th>{_h(h)}</th>" for h in headers])
    trs = []
    for r in rows:
        tds = "".join([f"<td>{c}</td>" for c in r])
        trs.append(f"<tr>{tds}</tr>")
    return f'<table class="table"><thead><tr>{th}</tr></thead><tbody>{"".join(trs)}</tbody></table>'

def _section_links(title, crawled, k=6):
    items = crawled[:k] if crawled else []
    refs = "".join([f'<li><a href="{it["url"]}" target="_blank" rel="nofollow noopener">{_h(it["url"])}</a></li>' for it in items])
    if not refs:
        refs = "<li>자료 수집 중</li>"
    return Block(title, f"<ul>{refs}</ul>")

def _section_summary(title, crawled, k=4, max_len=900):
    from crawler.product_crawler import summarize_html  # 프로젝트에 이미 존재하는 함수 기준
    out = []
    for it in (crawled[:k] if crawled else []):
        try:
            s = summarize_html(it["html"], max_len=max_len)
            out.append(f"<p>{_h(s)}</p>")
        except Exception:
            continue
    if not out:
        out = ["<p>요약 업데이트 중</p>"]
    return Block(title, "".join(out))
# ===== generators.py – 유틸 복구 끝 =====

# === 제목/부제 강제 템플릿 ===
def fixed_title_and_subtitle(category: str) -> tuple[str, str]:
    import os
    from datetime import datetime
    # 1) 최우선: 환경변수 강제
    t_force = os.environ.get("TITLE_FORCE")
    s_force = os.environ.get("SUBTITLE_FORCE")
    if t_force:
        return t_force, (s_force or "")

    # 2) 카테고리별 고정 템플릿
    c = (category or "").lower()
    D = datetime.now().strftime("%Y.%m.%d")
    M = datetime.now().strftime("%m/%d")

    # 필요하면 여기 템플릿 바꿔도 됨(완전 고정)
    mapping = {
        "tech":   (f"Tech — 오늘 바로 써먹는 가이드 ({M})", "핵심 인사이트 · 벤치/비용 · 내 생각"),
        "crypto": (f"Crypto — 오늘의 핵심 인사이트 ({M})", "온체인/프로토콜 지표 · 리스크/기회"),
        "travel": (f"Travel — 오늘 바로 써먹는 가이드 ({M})", "코스/지도/비용 · 현실 꿀팁"),
        "photo":  (f"Photo — 촬영/편집 실전 가이드 ({M})", "세팅 · 후보정 · 장비 추천"),
        "fashion":(f"Fashion — 실전 코디 & 아이템 ({M})", "계절/체형별 팁 · 추천제품"),
        "kbeauty":(f"K-Beauty — 루틴/성분 핵심 ({M})", "피부타입별 루틴 · 추천제품"),
        "books":  (f"Books — 오늘 바로 써먹는 가이드 ({M})", "핵심 인용 · 대상 독자 · 빠른 개요"),
        "music":  (f"Music — 한 번에 훑는 리뷰 ({M})", "좋았던 점/아쉬운 점/한줄평"),
        "movie":  (f"Movie — 한 번에 훑는 리뷰 ({M})", "하이라이트/연출/내 생각"),
    }
    if c in mapping:
        return mapping[c]
    # fallback
    return (f"{category.capitalize()} — 오늘 바로 써먹는 가이드 ({M})", "핵심만 빠르게 · 출처표시")

def _env():
    tpl_dir = os.path.join(os.path.dirname(__file__), "templates")
    env = Environment(loader=FileSystemLoader(tpl_dir), autoescape=select_autoescape(["html"]))
    env.globals["enumerate"] = enumerate
    return env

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

def _music_movie(category, crawled, yt_item):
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

def _photo(category, crawled):
    blocks=[]; heads=[]
    h1="포토 트렌드"; heads.append(h1)
    refs = "".join([f'<li><a href="{it["url"]}" target="_blank" rel="nofollow noopener">{it["url"]}</a></li>' for it in crawled[:6]])
    blocks.append(Block(h1, "<ul>"+(refs or "<li>자료 수집 중</li>")+"</ul>"))
    h2="샘플 갤러리"; heads.append(h2)
    imgs=[]
    try:
        import bs4
        for it in crawled[:8]:
            s = bs4.BeautifulSoup(it["html"], "html.parser")
            img = s.find("img")
            if img and img.get("src"):
                src = img["src"]
                imgs.append(f"<figure><img src='{src}' loading='lazy'/></figure>")
    except Exception:
        pass
    grid = "<div class='apd-grid'>" + "".join(imgs) + "</div>" if imgs else "<p>이미지 수집 중</p>"
    blocks.append(Block(h2, grid))
    h3="촬영 팁"; heads.append(h3)
    blocks.append(Block(h3, "<ul class='check'><li>빛의 방향을 먼저 본다</li><li>셔터-조리개-ISO 삼각형을 의식</li><li>컬러 vs 흑백, 콘셉트 고정</li></ul>"))
    return blocks, heads

def _tech(category, crawled):
    blocks=[]; heads=[]
    h1="핵심 링크"; heads.append(h1)
    refs = "".join([f'<li><a href="{it["url"]}" target="_blank" rel="nofollow noopener">{it["url"]}</a></li>' for it in crawled[:6]])
    blocks.append(Block(h1, "<ul>"+(refs or "<li>자료 수집 중</li>")+"</ul>"))
    h2="요약/근거"; heads.append(h2)
    summ=[]
    for it in crawled[:4]:
        s = summarize_html(it["html"], max_len=900); summ.append(f"<p>{s}</p>")
    blocks.append(Block(h2, ("".join(summ) if summ else "<p>요약 업데이트 중</p>")))
    bench_json = get_benchmark_json()
    rows = monthly_cost_table(bench_json, tokens_per_day=int(get_volume_tokens_per_day()), days=int(get_cost_days()))
    h3="벤치마크 & 월간비용 추정"; heads.append(h3)
    blocks.append(Block(h3, _table(["모델","GPU","Latency(ms)","원가(표기)","일일토큰","일수","월간비용"], rows)))
    return blocks, heads

def _crypto(category, crawled):
    blocks=[]; heads=[]
    h1="핵심 링크"; heads.append(h1)
    refs = "".join([f'<li><a href="{it["url"]}" target="_blank" rel="nofollow noopener">{it["url"]}</a></li>' for it in crawled[:6]])
    blocks.append(Block(h1, "<ul>"+(refs or "<li>자료 수집 중</li>")+"</ul>"))
    coin_id = get_crypto_coin_id()
    m = cg_market(coin_id, "usd")
    prot = get_crypto_protocol_slug()
    detail = cg_detail(coin_id)
    tvl_val = fetch_tvl(prot) if prot else None
    h2="온체인/커뮤니티/개발"; heads.append(h2)
    rows=[]
    if m:
        rows += [
            ("코인", coin_id),
            ("가격(USD)", f"${m['price']:,}"),
            ("시가총액", f"${m['market_cap']:,}"),
            ("24h 거래량", f"${m['volume_24h']:,}"),
            ("유통량", f"{m['circ_supply']:,}"),
            ("24h 변동", f"{m['change_24h']:.2f}%"),
        ]
    if tvl_val is not None:
        rows.append(("TVL(USD)", f"${tvl_val:,.0f} (protocol: {prot})"))
    dev = detail.get("developer",{}); com = detail.get("community",{})
    if dev:
        rows.append(("개발활동(Stars)", f"{dev.get('stars',0):,}"))
        rows.append(("커밋 최근 4주", f"{dev.get('commit_count_4_weeks',0):,}"))
    if com:
        rows.append(("트위터 팔로워", f"{com.get('twitter_followers',0):,}"))
        rows.append(("레딧 구독자", f"{com.get('reddit_subscribers',0):,}"))
    blocks.append(Block(h2, _table(["지표","값"], rows) if rows else "<p>지표 수집 대기 중</p>"))
    h3="요약/리스크"; heads.append(h3)
    summ=[]
    for it in crawled[:3]:
        s = summarize_html(it["html"], max_len=600); summ.append(f"<p>{s}</p>")
    blocks.append(Block(h3, ("".join(summ) if summ else "<p>요약 업데이트 중</p>")))
    return blocks, heads

def _books(category, crawled):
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

def _fashion_kbeauty(category, crawled):
    blocks=[]; heads=[]
    h1="트렌드 레이다"; heads.append(h1)
    trends=[]
    for it in crawled[:5]:
        trends.append(f"<li><a href='{it['url']}' target='_blank' rel='nofollow noopener'>{it['url']}</a></li>")
    blocks.append(Block(h1, "<ul>"+("".join(trends) or "<li>트렌드 수집 중</li>")+"</ul>"))
    h2="룩북/무드 보드"; heads.append(h2)
    imgs=[]
    try:
        import bs4
        for it in crawled[:6]:
            s = bs4.BeautifulSoup(it["html"], "html.parser")
            img = s.find("img")
            if img and img.get("src"):
                src = img["src"]
                imgs.append(f"<figure><img src='{src}' loading='lazy'/></figure>")
    except Exception:
        pass
    grid = "<div class='apd-grid'>" + "".join(imgs) + "</div>" if imgs else "<p>이미지 수집 중</p>"
    blocks.append(Block(h2, grid))
    if category == "kbeauty":
        h3="루틴 팁"; heads.append(h3)
        blocks.append(Block(h3, "<ul class='check'><li>저자극 클렌징 → 수분 레이어링 → 자외선 차단</li><li>성분표 확인: 레티놀/비타민C/나이아신아마이드</li></ul>"))
    else:
        h3="스타일링 팁"; heads.append(h3)
        blocks.append(Block(h3, "<ul class='check'><li>실루엣 1가지에만 포인트</li><li>소재 대비(울/실크/데님)로 깊이 추가</li></ul>"))
    return blocks, heads

def build_post(category: str, cfg: dict) -> dict:
    # ---------- 0) 안전 초기화 ----------
    category = (category or "tech").strip().lower()
    cat_cfg = (cfg or {}).get("categories", {}).get(category, {})
    seeds = _default_seeds(category, cat_cfg)
    NO_PRODUCT_CARDS = {"music", "movie"}  # 리뷰형은 제품 카드 제외

    yt_item = None
    crawled: list[dict] = []      # ★ 항상 먼저 선언
    blocks: list[Block] = []      # ★ 본문 블록 컨테이너
    citations: list[dict] = []    # 출처
    product_cards: list[str] = [] # 추천제품 카드 HTML
    hero = None

    # ---------- 1) (필요 시) YouTube 픽 ----------
    if category in {"music", "movie"}:
        try:
            yt_item = yt_pick(os.environ.get("YOUTUBE_PLAYLIST_ID"))
        except Exception:
            yt_item = None

    # ---------- 2) 크롤링 ----------
    from crawler.generic_news import crawl_sources, extract_open_graph, summarize_html
    crawled = []
    try:
        crawled = crawl_sources(seeds, limit=8, env_prefix=category) if seeds else []
    except Exception:
        crawled = []

    citations = [{"title": it["url"], "url": it["url"]} for it in (crawled[:8] if crawled else [])]

    # ---------- 3) 히어로(썸네일) ----------
    try:
        if crawled:
            og0 = extract_open_graph(crawled[0]["html"], crawled[0]["url"])
            hero = og0.get("image")
    except Exception:
        pass
    hero = hero or "https://placehold.co/1200x630/png?text=AutoPoster"

    # ---------- 4) 카테고리별 본문 블록 ----------
    if category in {"music", "movie"}:
        blocks = _music_movie(category, crawled, yt_item)
    elif category == "photo":
        blocks = _photo(category, crawled)
    elif category == "books":
        blocks = [
            _section_links("핵심 인용", crawled, k=3),
            Block("이 책이 맞는 독자", "<ul class='check'><li>사례 중심 학습</li><li>핵심 위주</li></ul>"),
            _section_summary("빠른 개요", crawled, k=3),
        ]
    elif category == "crypto":
        blocks = _crypto(category, crawled)
    elif category == "tech":
        blocks = _tech(category, crawled)
    elif category in {"fashion", "kbeauty"}:
        blocks = _fashion_kbeauty(category, crawled)
    else:
        blocks = [
            _section_links("핵심 링크", crawled, k=6),
            _section_summary("요약/근거", crawled),
            Block("장단점/리스크", "<ul><li>장점: …</li><li>단점/리스크: …</li></ul>"),
        ]

    # ---------- 5) 안전망: 본문이 비면 기본 단락 주입 ----------
    if not blocks:
        blocks = [
            Block("빠른 개요", "<p>자료 수집 대기 중입니다. 잠시 후 자동으로 업데이트됩니다.</p>"),
            Block("요약", "<ul><li>핵심 포인트를 빠르게 훑어보세요.</li><li>곧 크롤링된 본문이 채워집니다.</li></ul>")
        ]

    # ---------- 6) 추천제품(주제 맞춤) ----------
    try:
        if category not in NO_PRODUCT_CARDS:
            from services.products import pick_products_for_category, render_product_cards
            picked = pick_products_for_category(category, crawled, limit=6)
            product_cards = render_product_cards(picked)
        else:
            product_cards = []
    except Exception:
        product_cards = []

    # ---------- 7) 제목/부제 (주제 맞춤) ----------
    def _first_title_from_crawled():
        try:
            if crawled:
                og0 = extract_open_graph(crawled[0]["html"], crawled[0]["url"])
                return og0.get("title")
        except Exception:
            pass
        return None

    base = (yt_item or {}).get("title") if category in {"music", "movie"} else _first_title_from_crawled()
    if not base:
        base = category.capitalize()

    if category in {"music", "movie"}:
        # --- title/subtitle: 무조건 템플릿로 고정 ---
        title, subtitle = fixed_title_and_subtitle(category)
    elif category in {"tech", "crypto"}:
        # --- title/subtitle: 무조건 템플릿로 고정 ---
        title, subtitle = fixed_title_and_subtitle(category)
    elif category == "books":
        # --- title/subtitle: 무조건 템플릿로 고정 ---
        title, subtitle = fixed_title_and_subtitle(category)
    else:
        # --- title/subtitle: 무조건 템플릿로 고정 ---
        title, subtitle = fixed_title_and_subtitle(category)

    # ---------- 8) JSON-LD ----------
    url_hint = (cfg or {}).get("url_hint") or ""
    json_ld = (review_ldjson(title, subtitle, url_hint, hero, item_name=title)
               if category in {"music", "movie"}
               else article_ldjson(title, subtitle, url_hint, hero, section=category))

    # ---------- 9) 최종 렌더 ----------
    env = _env()
    tpl = env.get_template("base.html")
    html_out = tpl.render(
        title=title,
        subtitle=subtitle,
        hero_image_url=hero,
        headings=[b.heading for b in blocks],
        content_blocks=blocks,
        citations=citations,
        product_cards=product_cards,
        adsense_client=os.environ.get("ADSENSE_CLIENT"),
        adsense_slot=os.environ.get("ADSENSE_SLOT"),
        json_ld=json_ld,
    )

    # 이미지 클라우디너리 변환 옵션
    if os.environ.get("REPLACE_IMAGES_WITH_CLOUDINARY", "false").lower() == "true":
        html_out = rewrite_images_to_cloudinary(html_out, folder=category)

    slug = slugify(title)[:80]
    return {"title": title, "slug": slug, "html": html_out}
