# -*- coding: utf-8 -*-
# content/generators.py (파일 최상단)
import os
import html as _html
from jinja2 import Environment, FileSystemLoader, select_autoescape
from slugify import slugify

SMOKE_TEST = os.environ.get("SMOKE_TEST", "false").lower() == "true"

# ===== 절대 경로 템플릿 로더 =====
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TPL_DIR  = os.path.join(BASE_DIR, "content", "templates")

def _env():
    return Environment(
        loader=FileSystemLoader(TPL_DIR),
        autoescape=select_autoescape(["html", "xml"])
    )

# ===== 공용 유틸 =====
def _h(s):
    return _html.escape(s or "", quote=True)

class Block:
    def __init__(self, heading: str, html: str):
        self.heading = heading
        self.html = html

# 안전 플래그 (환경변수로 끌 수 있음)
MOCK_ON_EMPTY = os.environ.get("MOCK_ON_EMPTY", "true").lower() == "true"

# ===== 카테고리 시드 =====
def _default_seeds(category: str, cat_cfg: dict) -> list[str]:
    if (cat_cfg or {}).get("seeds"):
        return cat_cfg["seeds"]
    c = (category or "").lower()
    if c == "tech":
        return [
            "https://www.theverge.com/tech",
            "https://arstechnica.com/gadgets/",
            "https://www.tomshardware.com/news",
        ]
    if c == "crypto":
        return [
            "https://www.coindesk.com/",
            "https://cointelegraph.com/",
            "https://defillama.com/news",
        ]
    if c == "travel":
        return [
            "https://www.cntraveler.com/",
            "https://www.lonelyplanet.com/news",
            "https://www.timeout.com/travel",
        ]
    if c == "photo":
        return [
            "https://petapixel.com/",
            "https://www.dpreview.com/news",
        ]
    if c == "fashion":
        return [
            "https://www.vogue.com/fashion",
            "https://www.hypebeast.com/fashion",
        ]
    if c == "kbeauty":
        return [
            "https://www.koreancosmetics.org/en/news/",
            "https://www.stylekorean.com/blog",
        ]
    if c == "books":
        return [
            "https://www.nytimes.com/section/books/review",
            "https://www.theguardian.com/books",
        ]
    if c in {"music","movie"}:
        return [
            "https://pitchfork.com/reviews/albums/",
            "https://www.rollingstone.com/music/music-album-reviews/",
        ]
    return ["https://news.google.com/"]

# ===== 섹션 빌더 =====
def _section_links(title, crawled, k=6):
    items = crawled[:k] if crawled else []
    lis = "".join([f'<li><a href="{it["url"]}" target="_blank" rel="nofollow noopener">{_h(it["url"])}</a></li>' for it in items]) or "<li>자료 수집 중</li>"
    return Block(title, f"<ul>{lis}</ul>")

def _section_summary(title, crawled, k=4, max_len=900):
    from crawler.generic_news import summarize_html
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

# ===== 제목/부제 고정 템플릿 =====
def fixed_title_and_subtitle(category: str) -> tuple[str, str]:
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
    # 환경변수 강제 오버라이드 가능
    t = os.environ.get("TITLE_FORCE", t)
    s = os.environ.get("SUBTITLE_FORCE", s)
    return t, s

# ===== MOCK 안전망 =====
def _mock_blocks_for(category: str):
    c = (category or "").lower()
    if c in {"music","movie"}:
        return [
            Block("한줄평", "<p>연출과 사운드가 돋보인다. 2막 전개는 느리지만 3막에서 만회.</p>"),
            Block("좋았던 점", "<ul><li>미장센</li><li>캐스팅</li><li>OST</li></ul>"),
            Block("아쉬운 점", "<ul><li>러닝타임</li><li>중반부 리듬</li></ul>"),
        ]
    if c == "tech":
        return [
            Block("핵심 인사이트", "<p>최근 발표/벤치 기준으로 실사용 비용과 지연시간을 비교했다.</p>"),
            Block("표: 비용 추정", '<table class="table"><thead><tr><th>모델</th><th>지연(ms)</th><th>월비용</th></tr></thead><tbody><tr><td>A</td><td>120</td><td>$120.00</td></tr><tr><td>B</td><td>90</td><td>$95.00</td></tr></tbody></table>'),
            Block("내 생각", "<p>초기엔 소형 모델+프록시가 합리적. 확장 시 캐시/큐 관리가 관건.</p>"),
        ]
    if c == "crypto":
        return [
            Block("온체인 스냅샷", "<p>주요 프로토콜 TVL은 단기 반등세. 펀더멘털은 체인별로 분화.</p>"),
            Block("리스크/기회", "<ul><li>규제</li><li>유동성</li><li>수수료</li></ul>"),
            Block("내 생각", "<p>사용처가 분명한 영역 위주로 보수적 접근.</p>"),
        ]
    if c == "travel":
        return [
            Block("코스/동선", "<p>반나절/하루/2일 코스로 동선을 제안한다.</p>"),
            Block("예산 가이드", "<ul><li>식비/교통/입장료</li><li>현지 결제 팁</li></ul>"),
            Block("주의사항", "<p>성수기 대기/날씨 변수 고려 필수.</p>"),
        ]
    if c in {"fashion","kbeauty"}:
        return [
            Block("핵심 포인트", "<p>체형/피부타입/톤에 따라 기본 선택지를 분기한다.</p>"),
            Block("추천 룩/루틴", "<ul><li>캡슐 워드로브</li><li>성분/제형</li></ul>"),
            Block("주의/대체", "<p>민감성엔 알코올/향료 체크. 과한 레이어링 지양.</p>"),
        ]
    if c == "books":
        return [
            Block("핵심 인용", "<blockquote>중요한 것은 실행 가능한 작은 단위로 쪼개는 것이다.</blockquote>"),
            Block("이 책이 맞는 독자", "<ul><li>실전 중심</li><li>짧은 시간 학습</li></ul>"),
            Block("빠른 개요", "<p>핵심 개념/사례 중심으로 바로 써먹는 가이드를 정리했다.</p>"),
        ]
    return [
        Block("빠른 개요", "<p>자료 수집 중이더라도 오늘 적용 가능한 요점을 정리한다.</p>"),
        Block("요약", "<ul><li>핵심만 빠르게</li><li>출처/근거 표시</li></ul>"),
    ]

# ===== 본문 생성 =====
def build_post(category: str, cfg: dict) -> dict:
    from utils.translator import translate_kr
    from utils.crawler import crawl_sources
    from utils.templates import render_html
    from utils.writer import summarize_html, personal_take
    from utils.images import get_images_for_topic, get_thumbnail
    # --- SMOKE TEST: 크롤/로직 무시하고 고정 HTML 생성 ---
    if os.environ.get("SMOKE_TEST", "false").lower() == "true":
        title = f"[SMOKE] {category.capitalize()} — 오늘 바로 써먹는 가이드"
        subtitle = "스모크 테스트: 본문/목차/추천제품/썸네일/애드센스 노출 확인"
        hero = "https://placehold.co/1200x630/png?text=Smoke+Hero"

        class Block:
            def __init__(self, heading, html):
                self.heading = heading
                self.html = html

        blocks = [
            Block("빠른 개요", "<p>이 문단이 보이면 템플릿/게시 라인이 정상입니다.</p>"),
            Block("요약", "<ul><li>목차 앵커 이동 확인</li><li>광고/추천제품 표시 확인</li></ul>"),
        ]
        product_cards = [
            '<a class="card" href="https://www.amazon.com/" target="_blank" rel="nofollow noopener">'
            '<img src="https://placehold.co/640x400?text=Top+Pick" alt=""><div><strong>베스트셀러 Top Pick</strong></div></a>'
        ]

        # 절대경로 로더 (모듈 상단에서 정의한 _env 사용 가능)
        tpl = _env().get_template("base.html")
        html_out = tpl.render(
            title=title, subtitle=subtitle, hero_image_url=hero,
            headings=[b.heading for b in blocks], content_blocks=blocks,
            citations=[{"title":"예시 링크","url":"https://example.com"}],
            product_cards=product_cards,
            adsense_client=os.environ.get("ADSENSE_CLIENT"),
            adsense_slot=os.environ.get("ADSENSE_SLOT"),
            json_ld=None,
        )
        return {"title": title, "slug": slugify(title)[:80], "html": html_out}

    from crawler.generic_news import crawl_sources, extract_open_graph

    category = (category or "tech").strip().lower()
    cat_cfg = (cfg or {}).get("categories", {}).get(category, {})
    seeds = _default_seeds(category, cat_cfg)
    NO_PRODUCT_CARDS = {"music", "movie"}

    # 0) 안전 초기화
    crawled = []
    blocks = []
    citations = []
    product_cards = []
    hero = None

    # 1) 크롤링 (목록→기사 본문 2단계)
    try:
        crawled = crawl_sources(seeds, limit=8, env_prefix=category) if seeds else []
    except Exception:
        crawled = []
    citations = [{"title": it["url"], "url": it["url"]} for it in (crawled[:8] if crawled else [])]

    # 2) 섹션 구성 (카테고리별 최소 구성)
    if category == "books":
        blocks = [
            _section_links("핵심 인용", crawled, k=3),
            Block("이 책이 맞는 독자", "<ul class='check'><li>사례 중심 학습</li><li>핵심 위주</li></ul>"),
            _section_summary("빠른 개요", crawled, k=3),
        ]
    elif category in {"music","movie"}:
        blocks = [
            _section_summary("리뷰 요약", crawled, k=3),
            _section_links("참고 링크", crawled, k=6),
        ]
    elif category in {"tech","crypto","travel","photo","fashion","kbeauty"}:
        blocks = [
            _section_summary("요약/근거", crawled, k=4),
            _section_links("핵심 링크", crawled, k=6),
        ]
    else:
        blocks = [
            _section_summary("요약", crawled, k=4),
            _section_links("참고 링크", crawled, k=6),
        ]

    # 3) 추천 제품 (리뷰형 제외) — 내부 데이터 없을 경우 OG로 보충
    if category not in NO_PRODUCT_CARDS:
        try:
            from services.products import pick_products_for_category, render_product_cards
            picked = pick_products_for_category(category, crawled, limit=6)
            product_cards = render_product_cards(picked)
        except Exception:
            product_cards = []

    # 4) 히어로 이미지
    try:
        if crawled:
            og0 = extract_open_graph(crawled[0]["html"], crawled[0]["url"])
            hero = og0.get("image")
    except Exception:
        pass
    hero = hero or "https://placehold.co/1200x630/png?text=AutoPoster"

    # 5) 제목/부제: 무조건 템플릿로 고정
    title, subtitle = fixed_title_and_subtitle(category)

    # 6) 본문이 비면 MOCK 강제 주입
    if not blocks and MOCK_ON_EMPTY:
        blocks = _mock_blocks_for(category)

    # 7) 렌더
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
        json_ld=None,
    )

    # 1️⃣ 자료 수집 (크롤링)
    crawled = crawl_sources(category, limit=5, require_image=True)

    # 2️⃣ 요약
    summary = summarize_html(crawled, max_len=800)

    # 3️⃣ 내 생각 (사견)
    my_thoughts = personal_take(category, crawled)

    # 4️⃣ 이미지 선택
    thumb_url = get_thumbnail(category, crawled)
    img_gallery = get_images_for_topic(category, limit=3)

    # 5️⃣ 영문 버전
    title_en = make_title_en(category)
    html_en = render_html(category, summary, my_thoughts, img_gallery, lang="en")

    # 6️⃣ 한글 번역 버전
    summary_kr = translate_kr(summary)
    my_thoughts_kr = translate_kr(my_thoughts)
    html_kr = render_html(category, summary_kr, my_thoughts_kr, img_gallery, lang="ko")

    # 7️⃣ 최종 합치기 (탭 or 구분선 구조)
    combined_html = f"""
    <div class='post-wrapper'>
      <h1>{title_en}</h1>
      <img src='{thumb_url}' alt='thumbnail' style='width:100%;border-radius:12px;cursor:pointer;' onclick="window.open('{thumb_url}','_blank')"/>
      <hr/>
      <section id='english'>
        <h2>English Version</h2>
        {html_en}
      </section>
      <hr/>
      <section id='korean'>
        <h2>한국어 번역</h2>
        {html_kr}
      </section>
    </div>
    """

    return {
        "title": title_en,
        "slug": slugify(title_en),
        "html": combined_html,
        "thumbnail": thumb_url,
    }

    # 8) 너무 짧으면(실패 추정) — MOCK로 재렌더
    def _text_len(html):
        try:
            from bs4 import BeautifulSoup as BS
            return len(BS(html or "", "html.parser").get_text(" ", strip=True))
        except Exception:
            return len(html or "")

    if _text_len(html_out) < 300 and MOCK_ON_EMPTY:
        if not blocks:
            blocks = _mock_blocks_for(category)
        if category not in NO_PRODUCT_CARDS and not product_cards:
            product_cards = [
                '<a class="card" href="https://www.amazon.com/" target="_blank" rel="nofollow noopener">'
                '<img src="https://placehold.co/640x400?text=Top+Pick" alt=""><div><strong>베스트셀러 Top Pick</strong></div></a>'
            ]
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
            json_ld=None,
        )

    slug = slugify(title)[:80]
    return {"title": title, "slug": slug, "html": html_out}
