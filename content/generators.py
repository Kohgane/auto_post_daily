# -*- coding: utf-8 -*-
import os
from datetime import datetime
from jinja2 import Environment, FileSystemLoader, select_autoescape
# 상단 import에 추가
from services.product_extractor import extract_product_cards
from services.parsers.photo_fashion_beauty import parse_category
from utils.translate import to_korean
from bs4 import BeautifulSoup as BS
from content.category_config import BASE_SOURCES, QUERY_BANK
from crawler.generic_crawler import crawl_with_queries
from services.product_extractor import extract_product_cards
from utils.summarize import summarize_html
from services.parsers.kbeauty_ingredients import extract_ingredients
from services.parsers.fashion_care import extract_fabric_care
from services.parsers.music_movie import get_tmdb_movies, get_youtube_items, fetch_external_reviews
from services.parsers.crypto_insights import fetch_coin_data, fetch_defillama_tvl, fetch_top_articles
from services.recommender import recommend_products

TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), "templates")
env = Environment(loader=FileSystemLoader(TEMPLATE_DIR),
                  autoescape=select_autoescape(["html", "xml"]))

def _text_len(html: str) -> int:
    try: return len(BS(html or "", "html.parser").get_text(" ", strip=True))
    except Exception: return len(html or "")

def _make_summary(items, max_paras=6, max_len=220):
    paras = []
    for it in items[:max_paras]:
        t = (it.get("title") or "").strip()
        s = (it.get("text") or "").strip()
        if not (t or s): continue
        if s: s = s.replace("\n"," ").strip()
        paras.append(f"<p><b>{t[:120]}</b> — {s[:max_len]}</p>")
    if not paras: paras = ["<p>Noisy day — but a few things stand out.</p>"]
    return "".join(paras)

def _make_sources(items, limit=12):
    out = []
    for it in items[:limit]:
        u = it.get("url"); t = it.get("title") or u
        if not u: continue
        out.append({"title": t[:140], "url": u})
    return out

def _hero_and_gallery(items):
    hero = None; gallery = []
    for it in items:
        og = it.get("og_image")
        imgs = it.get("images") or []
        if og and not hero: hero = og
        for u in [og] + imgs:
            if u and u not in gallery: gallery.append(u)
        if hero and len(gallery) >= 4: break
    return hero, gallery[:8]

def _plain_len(html: str) -> int:
    try:
        return len(BS(html or "", "html.parser").get_text(" ", strip=True))
    except Exception:
        return 0

def _merge_items(items_list):
    seen = set()
    out = []
    for it in items_list:
        url = (it.get("url") or "").strip()
        if not url or url in seen:
            continue
        seen.add(url)
        out.append(it)
    return out

def _pick_topic_for_title(category, crawled, tmdb_items=None, yt_items=None):
    """
    카테고리별 제목에 쓸 핵심 토픽을 하나 뽑는다.
    - music/movie: TMDB/YouTube 우선
    - books: 크롤 결과에서 가장 긴 제목 or 첫 제목
    - 그 외: 크롤 제목 최빈치
    """
    title = ""
    if category in ("music", "movie"):
        cand = []
        if tmdb_items:
            cand += [x.get("title") for x in tmdb_items if x.get("title")]
        if yt_items:
            cand += [x.get("title") for x in yt_items if x.get("title")]
        title = (cand[0] if cand else "") or (crawled[0].get("title") if crawled else "")
    elif category == "books":
        cand = [ (it.get("title") or "") for it in crawled ]
        cand = sorted(cand, key=lambda s: len(s), reverse=True)
        title = cand[0] if cand else ""
    else:
        # 일반: 가장 많이 등장한 제목 조각
        from collections import Counter
        cand = [ (it.get("title") or "") for it in crawled if it.get("title") ]
        most = Counter(cand).most_common(1)
        title = most[0][0] if most else (crawled[0].get("title") if crawled else "")
    return (title or "").strip()

def _auto_title(category, topic_title):
    """
    최종 포스트 제목 자동 생성
    """
    cat = (category or "auto").capitalize()
    if topic_title:
        # 카테고리 + 핵심 토픽
        return f"{cat} — {topic_title}"
    # 토픽 없으면 What Matters Now 계열로 폴백
    return f"{cat} — What Matters Now"

def build_post(category: str, cfg: dict):
    """
    1) CATEGORY=auto 인 경우: 카테고리 로테이션 시도(랜덤한 우선순위)
    2) 각 카테고리 내에서: 텍스트가 부족하면 소스·페이지 확대해서 재시도
    3) 하드필 없이 전부 크롤 결과만으로 본문 구성
    """
    import os, random

    min_text_len = int(os.environ.get("MIN_HTML_TEXT_LEN") or 900)
    crawl_min_chars = int(os.environ.get("CRAWL_MIN_CHARS") or 2000)

    # ① 후보 카테고리 큐 생성
    if (category or "auto").lower() == "auto":
        pool = ["photo","fashion","kbeauty","travel","tech","crypto","books","music"]
        random.shuffle(pool)
    else:
        pool = [category]

    # ② 카테고리별 시도 루프
    for cat in pool:
        # 2-1) 1차 크롤
        base_sources = BASE_SOURCES.get(cat, [])
        crawled, products = parse_category(cat, base_sources)

        # 2-2) 텍스트 부족하면 보강 크롤(소스 혼합 & 더 긁기)
        def _gather_text(items):
            return " ".join((c.get("text") or "") for c in items)

        agg_text = _gather_text(crawled)
        if len(agg_text) < crawl_min_chars:
            # 추가 소스: 같은 카테고리 + 인접 카테고리 일부 합류
            neighbors = {
                "photo": ["fashion","kbeauty"],
                "fashion": ["photo","kbeauty"],
                "kbeauty": ["fashion","photo"],
                "travel": ["photo","fashion"],
                "tech": ["photo","fashion"],
                "crypto": ["tech"],
                "books": ["tech","fashion"],
                "music": ["fashion","photo"],
            }
            extra_cats = neighbors.get(cat, [])[:2]
            extra_sources = []
            for ex in extra_cats:
                extra_sources += BASE_SOURCES.get(ex, [])
            # **보강 크롤** (최대 2라운드)
            round_items = []
            for src in extra_sources[:10]:
                more, _ = parse_category(cat, [src])  # 동일 파서로 긁어서 텍스트만 보강
                round_items += more
                if len(_gather_text(crawled + round_items)) >= crawl_min_chars:
                    break
            crawled = _merge_items(crawled + round_items)
            # 제품 카드도 부족하면 재추출
            if len(products) < 4:
                products = extract_product_cards(crawled, limit=8)
        if cat == "crypto":
            coin_ids = (os.environ.get("CRYPTO_COIN_IDS") or "bitcoin,ethereum,solana").split(",")
            blocks=[]
            for cid in coin_ids[:3]:
                cd = fetch_coin_data(cid)
                tvl = fetch_defillama_tvl(cid)
                blocks.append(f"<h3>{cd['name']} ({cd['symbol']})</h3>"
                              f"<p>💰 ${cd['price']:,} ({cd['change']:+.2f}%)</p>"
                              f"<p>{cd['summary']}</p>"
                              f"<p>TVL: {tvl.get('tvl','?')} / Chains: {tvl.get('chain','')}</p>"
                              f"<a href='{tvl.get('url','#')}' target='_blank'>Protocol Page</a>")
            articles = fetch_top_articles("crypto market", limit=3)
            for link in articles:
                blocks.append(f"<p>📰 <a href='{link}' target='_blank'>{link}</a></p>")
            html_body = "<hr>".join(blocks)
            summary_en = "Latest on-chain metrics, top coins, and DeFi protocols summarized here."
            summary_kr = "최근 주요 암호화폐 및 디파이 프로토콜의 동향을 요약했습니다."
            product_cards=[]  # 크립토는 제품 비활성
        
        if cat in ("music","movie"):
            tmdb_key = os.environ.get("TMDB_API_KEY")
            tmdb_list = os.environ.get("TMDB_LIST_ID")
            yt_key = os.environ.get("YOUTUBE_API_KEY")
            yt_playlist = os.environ.get("YOUTUBE_PLAYLIST_ID")

            # TMDB & YT 데이터 섞기
            tmdb_items = get_tmdb_movies(tmdb_key, tmdb_list, limit=3)
            yt_items = get_youtube_items(yt_key, yt_playlist, limit=3)
            reviews = fetch_external_reviews(cat, limit=3)

            content_blocks = []
            for i in tmdb_items:
                block = f"<h3>{i['title']}</h3>"
                if i.get("poster"):
                    block += f"<img src='{i['poster']}' alt='{i['title']}' style='max-width:100%;border-radius:8px;'>"
                block += f"<p>{i['overview']}</p>"
                block += f"<p><a href='{i['url']}' target='_blank'>View on TMDB</a></p>"
                content_blocks.append(block)

            for y in yt_items:
                content_blocks.append(
                    f"<h3>{y['title']}</h3><a href='{y['url']}' target='_blank'><img src='{y['thumb']}'></a>"
                )

            for link in reviews:
                content_blocks.append(f"<p>📰 External review: <a href='{link}' target='_blank'>{link}</a></p>")

            html_body = "<hr>".join(content_blocks)
            summary_en = f"Latest {cat} picks, videos, and public reviews summarized here."
            summary_kr = f"최근 {cat} 관련 영상, 리뷰, 추천작을 한 곳에 모았습니다."
            product_cards = []  # music/movie는 추천제품 제거
            
        # 2-3) 요약 & 번역
        all_text = _gather_text(crawled)[:8000]
        summary_en = summarize_html(all_text, max_len=600)
        try:
            summary_kr = translate_text(summary_en, "ko")
        except Exception:
            summary_kr = ""

        # 2-4) 이미지(히어로/갤러리)
        gallery = []
        for c in crawled:
            gallery += (c.get("images") or [])
        gallery = [g for g in gallery if g][:8]
        hero = gallery[0] if gallery else None

        # 2-5) 출처
        sources_data = [{"title": c.get("title") or c.get("domain") or "source",
                         "url": c.get("url")} for c in crawled[:12] if c.get("url")]
        
        kbeauty_ings = extract_ingredients(crawled, limit=12) if cat == "kbeauty" else []
        fashion_care = extract_fabric_care(crawled, limit=10) if cat == "fashion" else []
   
        # --- Kbeauty 전용 섹션 ---
        if cat == "kbeauty":
            if not summary_kr.strip():
                summary_kr = "이번 포스트에서는 주요 화장품 성분과 그 효능, 주의성분, 안전성 정보를 정리했습니다."
            if not kbeauty_ings:
                kbeauty_ings = extract_ingredients(crawled, limit=15)
        
        # -------------- [새로 추가/교체 시작] --------------
        # topic(음악/영화용) 구성: TMDB/YouTube 결과가 있으면 제목 토픽으로 사용
        topic = {}
        if cat in ("music", "movie"):
            # tmdb_items / yt_items는 너의 기존 코드에서 이미 받아온 리스트라고 가정
            first_tmdb_title = (tmdb_items[0]["title"] if (locals().get("tmdb_items") and tmdb_items) else "")
            first_yt_title   = (yt_items[0]["title"] if (locals().get("yt_items") and yt_items) else "")
            topic_title = first_tmdb_title or first_yt_title
            topic = {
                "title": topic_title,
                "movie": first_tmdb_title if cat == "movie" else "",
                "album": "", "artist": ""
            }
        else:
            topic_title = _pick_topic_for_title(cat, crawled)

        # 모든 카테고리 공통: 추천제품(음악/영화는 굿즈/소품 키워드로 자동 매칭)
        region = os.environ.get("REGION") or "KR"
        product_cards = recommend_products(cat, crawled, topic=topic, region=region, limit=8)

        # 최종 제목 자동 생성(카테고리 + 핵심 토픽)
        final_title = _auto_title(cat, topic.get("title") if topic else topic_title)

# -------------- [새로 추가/교체 끝] --------------

        # 2-6) 렌더
        meta_desc = BS(summary_en or "", "html.parser").get_text(" ", strip=True)[:280]
        html_out = env.get_template("base.html").render(
            title=final_title,
            category=cat,
            date_str=datetime.now().strftime("%Y-%m-%d"),
            meta_desc=meta_desc,
            hero_image_url=hero,
            gallery=gallery,
            summary_en=summary_en,
            summary_kr=summary_kr,
            thoughts_en="",
            thoughts_kr="",
            product_cards=products_cards,
            sources=sources_data,
            kbeauty_ings=kbeauty_ings,
            fashion_care=fashion_care,
        )

        # 2-7) 길이 가드 만족하면 반환, 아니면 다음 카테고리로 재시도
        if _plain_len(html_out) >= min_text_len:
            return {
                "category": cat,
                "title": f"{cat.capitalize()} — What Matters Now",
                "slug": f"{cat}-what-matters-now",
                "html": html_out
            }

    # 모든 카테고리 시도에도 실패 → 상위에서 LEN_GUARD로 실패 처리
    return {
        "category": cat,
        "title": final_title,
        "slug": slugify(final_title) if 'slugify' in globals() else f"{cat}-what-matters-now",
        "html": html_out
    }