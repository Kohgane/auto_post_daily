# content/generators.py (Full automation extension)
import os, random, html, json
from dataclasses import dataclass
from slugify import slugify
import os
from jinja2 import Environment, FileSystemLoader, select_autoescape

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TPL_DIR  = os.path.join(BASE_DIR, "content", "templates")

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
import os
MOCK_ON_EMPTY = os.environ.get("MOCK_ON_EMPTY", "true").lower() == "true"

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

def _mock_blocks_for(category: str):
    c = (category or "").lower()
    if c in {"music","movie"}:
        return [
            Block("한줄평", "<p>연출과 사운드가 돋보인다. 2막 전개가 다소 늘어지지만 3막에서 만회.</p>"),
            Block("좋았던 점", "<ul><li>미장센</li><li>배우 캐스팅</li><li>OST</li></ul>"),
            Block("아쉬운 점", "<ul><li>러닝타임</li><li>중반부 리듬</li></ul>"),
        ]
    if c == "tech":
        return [
            Block("핵심 인사이트", "<p>최근 발표/벤치 기준으로 실사용 비용과 지연시간을 비교했다.</p>"),
            Block("표: 비용 추정", '<table class="table"><thead><tr><th>모델</th><th>지연(ms)</th><th>월비용</th></tr></thead><tbody><tr><td>A</td><td>120</td><td>$120.00</td></tr><tr><td>B</td><td>90</td><td>$95.00</td></tr></tbody></table>'),
            Block("내 생각", "<p>처음 도입은 소형 모델+프록시가 합리적. 확장 시 캐시/큐 관리가 관건.</p>"),
        ]
    if c == "crypto":
        return [
            Block("온체인 스냅샷", "<p>주요 프로토콜 TVL은 단기 반등세. 펀더멘털은 체인별로 분화.</p>"),
            Block("리스크/기회", "<ul><li>규제</li><li>유동성</li><li>수수료</li></ul>"),
            Block("내 생각", "<p>단기 모멘텀보다 사용처가 분명한 영역 위주로 보수적 접근.</p>"),
        ]
    if c == "travel":
        return [
            Block("코스/동선", "<p>반나절/하루/2일 코스로 나눠 동선을 제안한다.</p>"),
            Block("예산 가이드", "<ul><li>식비/교통/입장료</li><li>현지 결제 팁</li></ul>"),
            Block("주의사항", "<p>성수기 대기/날씨 변수 고려 필수.</p>"),
        ]
    if c in {"fashion","kbeauty"}:
        return [
            Block("핵심 포인트", "<p>체형/피부타입/톤에 따라 기본 선택지를 분기한다.</p>"),
            Block("추천 룩/루틴", "<ul><li>캡슐 워드로브</li><li>성분/제형</li></ul>"),
            Block("주의/대체", "<p>민감성엔 알코올/향료 체크. 과도한 레이어링 지양.</p>"),
        ]
    if c == "books":
        return [
            Block("핵심 인용", "<blockquote>중요한 것은 실행 가능한 작은 단위로 쪼개는 것이다.</blockquote>"),
            Block("이 책이 맞는 독자", "<ul><li>실전 중심</li><li>짧은 시간 학습</li></ul>"),
            Block("빠른 개요", "<p>핵심 개념/사례 중심으로 바로 써먹는 가이드를 정리했다.</p>"),
        ]
    # default
    return [
        Block("빠른 개요", "<p>자료 수집 중이더라도 오늘 적용 가능한 요점을 정리한다.</p>"),
        Block("요약", "<ul><li>핵심만 빠르게</li><li>출처/근거 표시</li></ul>"),
    ]

def _mock_products_for(category: str):
    if category in {"music","movie"}:
        return []
    # 대표 카테고리별 샘플(이미지/외부링크 포함)
    table = {
        "tech": [
            {"title":"USB-C GaN 충전기 65W","image":"https://placehold.co/640x400?text=GaN65W","buy_url":"https://www.amazon.com/","source":"mock"},
            {"title":"노이즈캔슬링 이어폰","image":"https://placehold.co/640x400?text=ANC+Earbuds","buy_url":"https://www.coupang.com/","source":"mock"},
        ],
        "travel": [
            {"title":"기내 반입 백팩 40L","image":"https://placehold.co/640x400?text=Cabin+Backpack","buy_url":"https://www.amazon.com/","source":"mock"},
        ],
        "fashion": [
            {"title":"미니멀 니트","image":"https://placehold.co/640x400?text=Knit","buy_url":"https://www.coupang.com/","source":"mock"},
        ],
        "kbeauty": [
            {"title":"저자극 토너","image":"https://placehold.co/640x400?text=Toner","buy_url":"https://www.stylekorean.com/","source":"mock"},
        ],
        "books": [
            {"title":"생산성 향상 노트","image":"https://placehold.co/640x400?text=Notebook","buy_url":"https://www.amazon.com/","source":"mock"},
        ],
    }
    return table.get(category, [
        {"title":"많이 팔린 베스트셀러","image":"https://placehold.co/640x400?text=Top+Pick","buy_url":"https://www.amazon.com/","source":"mock"}
    ])

# === 제목/부제 강제 템플릿 ===
def fixed_title_and_subtitle(category: str) -> tuple[str,str]:
    from datetime import datetime
    M = datetime.now().strftime("%m/%d")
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
    t, s = mapping.get((category or "").lower(), (f"{category.capitalize()} — 오늘 바로 써먹는 가이드 ({M})", "핵심만 빠르게 · 출처표시"))
    # 환경변수로 강제 오버라이드도 가능
    import os
    t = os.environ.get("TITLE_FORCE", t)
    s = os.environ.get("SUBTITLE_FORCE", s)
    return t, s

def _env():
    # 절대경로 고정 로더 (상대경로/작업디렉토리 꼬임 방지)
    return Environment(
        loader=FileSystemLoader(TPL_DIR),
        autoescape=select_autoescape(["html","xml"])
    )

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
    tpl = _env().get_template("base.html")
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

    # 1) 본문 블록이 비면 MOCK 주입
    if not blocks:
        blocks = _mock_blocks_for(category)

    # 2) 추천제품이 비면 MOCK 주입(리뷰형 제외)
    if category not in {"music","movie"} and not product_cards:
        try:
            mocks = _mock_products_for(category)
            # 카드 HTML 간단 생성
            product_cards = [
                f'<a class="card" href="{_h(p["buy_url"])}" target="_blank" rel="nofollow noopener">'
                f'<img src="{_h(p["image"])}" alt=""><div><strong>{_h(p["title"])}</strong></div></a>'
                for p in mocks
            ]
        except Exception:
            product_cards = []

    # 3) 썸네일이 비면 플레이스홀더
    if not hero:
        hero = "https://placehold.co/1200x630/png?text=AutoPoster"


    # 이미지 클라우디너리 변환 옵션
    if os.environ.get("REPLACE_IMAGES_WITH_CLOUDINARY", "false").lower() == "true":
        html_out = rewrite_images_to_cloudinary(html_out, folder=category)

    slug = slugify(title)[:80]
    # html_out이 너무 짧으면(실패 가능성) 강제로 본문 채운 템플릿로 재렌더
    from bs4 import BeautifulSoup as _BS
    def _text_len(html):
        try:
            return len(_BS(html, "html.parser").get_text(" ", strip=True))
        except Exception:
            return len(html or "")

    if _text_len(html_out) < 300:  # 임계값은 300~500 추천
        # 최소 본문/제품/썸네일을 강제로 구성
        if not blocks:
            blocks = [
                Block("빠른 개요","<p>자료 수집 대기 중입니다. 곧 자동 업데이트됩니다.</p>"),
                Block("요약","<ul><li>핵심 포인트를 빠르게 훑어보세요.</li></ul>")
            ]
        if category not in {"music","movie"} and not product_cards:
            product_cards = [
                '<a class="card" href="https://www.amazon.com/" target="_blank" rel="nofollow noopener">'
                '<img src="https://placehold.co/640x400?text=Top+Pick" alt=""><div><strong>베스트셀러 Top Pick</strong></div></a>'
            ]
        if not hero:
            hero = "https://placehold.co/1200x630/png?text=AutoPoster"

        html_out = _env().get_template("base.html").render(
            title=title, subtitle=subtitle, hero_image_url=hero,
            headings=[b.heading for b in blocks], content_blocks=blocks,
            citations=citations, product_cards=product_cards,
            adsense_client=os.environ.get("ADSENSE_CLIENT"),
            adsense_slot=os.environ.get("ADSENSE_SLOT"),
            json_ld=json_ld,
        )

    return {"title": title, "slug": slug, "html": html_out}
