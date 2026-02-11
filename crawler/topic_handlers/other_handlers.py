# -*- coding: utf-8 -*-
"""
Other Handlers - 기타 주제 크롤링 (Beauty, Tech, Blockchain, Gaming, Food, Fitness, Travel, Health, Pets, Fashion, Parenting, Coffee)
"""
import logging
import random
from typing import List, Dict, Tuple

from crawler.topic_handlers.base import (
    RSS_FEEDS, CRAWL_MULTIPLIER,
    fetch_rss_articles, update_crawl_stats,
    expand_article_content, enrich_with_behind_stories, generate_search_keywords
)

logger = logging.getLogger(__name__)

# API 클라이언트 import
try:
    from crawler.api_clients import (
        KBeautyClient, TechClient, BlockchainClient,
        GamingClient, FoodClient, FitnessClient, TravelClient,
        HealthClient, PetsClient, FashionClient, ParentingClient, CoffeeClient
    )
    API_CLIENTS_AVAILABLE = True
except ImportError:
    API_CLIENTS_AVAILABLE = False


# ========== K-Beauty ==========
def crawl_beauty(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """K-Beauty 크롤링"""
    logger.info(f"[{topic}] Starting beauty crawl...")
    
    if API_CLIENTS_AVAILABLE:
        try:
            client = KBeautyClient()
            products = client.search_products("korean skincare", limit=int(25 * CRAWL_MULTIPLIER))
            
            if products:
                articles = []
                for i, product in enumerate(products[:3]):
                    text = _generate_beauty_content(product)
                    
                    beauty_goods_list = [
                        ("한국 스킨케어 세트", "Korean skincare set"),
                        ("히알루론산 세럼", "hyaluronic acid serum"),
                        ("마스크팩", "sheet mask variety pack"),
                        ("선크림 SPF50", "sunscreen SPF50"),
                    ]
                    goods_idx = (i + abs(hash(product.get("name", "")))) % len(beauty_goods_list)
                    
                    articles.append({
                        "url": f"https://world.openbeautyfacts.org/product/{product.get('name', '')}",
                        "title": product.get("name", "K-Beauty Product"),
                        "text": text,
                        "description": f"K-Beauty product: {product.get('name')}",
                        "images": [product.get("image")] if product.get("image") else [],
                        "og_image": product.get("image", ""),
                        "domain": "openbeautyfacts.org",
                        "goods_keywords": beauty_goods_list[goods_idx],
                    })
                
                if articles:
                    articles = enrich_with_behind_stories(articles, topic)
                    update_crawl_stats("openbeautyfacts", 25, len(products), len(articles), articles)
                    return articles, []
                    
        except Exception as e:
            logger.warning(f"KBeautyClient failed: {e}")
    
    return _crawl_rss_generic(topic, "k-beauty")


def _generate_beauty_content(product: dict) -> str:
    """뷰티 콘텐츠 - 실제 내용만"""
    name = product.get("name", "")
    brand = product.get("brand", "")
    text = product.get("text", "") or product.get("description", "")
    return f"{name} by {brand}\n\n{text}".strip() if text else f"{name} by {brand}"

# ========== Tech ==========
def crawl_tech(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """Tech 크롤링 - 주제 필터링 강화"""
    logger.info(f"[{topic}] Starting tech crawl...")
    
    if API_CLIENTS_AVAILABLE:
        try:
            client = TechClient()
            products = client.get_product_hunt_trending(limit=int(50 * CRAWL_MULTIPLIER))
            
            if products:
                # 🔥 주제 필터링 추가!
                from crawler.topic_handlers.base import filter_relevant_articles, extract_keywords_from_article
                
                # 기사로 변환
                temp_articles = []
                for product in products:
                    temp_articles.append({
                        "title": product.get("name", ""),
                        "text": product.get("tagline", "") + " " + product.get("description", ""),
                        "description": product.get("tagline", ""),
                        **product
                    })
                
                # 주제 관련 기사만 필터링
                filtered = filter_relevant_articles(temp_articles, topic)
                logger.info(f"[{topic}] After topic filter: {len(filtered)} products")
                
                if not filtered:
                    # 필터링 후 없으면 원본에서 3개
                    filtered = temp_articles[:3]
                    logger.warning(f"[{topic}] No relevant products, using top 3")
                
                articles = []
                for i, product in enumerate(filtered[:3]):
                    text = _generate_tech_content(product, i)  # index 전달!
                    
                    # 🔥 기사 기반 동적 키워드 - 리스트 전체 저장!
                    all_keywords = extract_keywords_from_article(product, topic)
                    
                    # 첫번째 키워드는 기본, 나머지는 대체 옵션으로
                    primary_keyword = all_keywords[0] if all_keywords else ("기술 제품", "tech product")
                    
                    articles.append({
                        "url": product.get("website", ""),
                        "title": product.get("name", "Tech Product"),
                        "text": text,
                        "description": product.get("tagline", ""),
                        "images": [product.get("image")] if product.get("image") else [],
                        "og_image": product.get("image", ""),
                        "domain": "producthunt.com",
                        "goods_keywords": primary_keyword,
                        "all_keywords": all_keywords,  # 🔥 전체 키워드도 저장!
                    })
                
                if articles:
                    articles = enrich_with_behind_stories(articles, topic)
                    update_crawl_stats("producthunt", 50, len(products), len(articles), articles)
                    return articles, []
                    
        except Exception as e:
            logger.warning(f"TechClient failed: {e}")
    
    return _crawl_rss_generic(topic, "it-tech")


def _generate_tech_content(product: dict, index: int = 0) -> str:
    """테크 콘텐츠 - 실제 내용만"""
    tagline = product.get("tagline", "")
    text = product.get("text", "") or product.get("description", "")
    return f"{tagline}\n\n{text}".strip() if text else tagline

# ========== Photo ==========
def crawl_photo(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """사진/포토그래피 크롤링"""
    logger.info(f"[{topic}] Starting photo crawl...")
    
    articles = []
    
    feeds = [
        "https://petapixel.com/feed/",
        "https://www.dpreview.com/feeds/news.xml",
        "https://fstoppers.com/rss.xml",
        "https://www.diyphotography.net/feed/",
    ]
    
    for feed_url in feeds[:4]:
        try:
            feed_articles = fetch_rss_articles(feed_url, max_articles=10)
            
            for art in feed_articles:
                if len(articles) >= 5:
                    break
                
                title = art.get("title", "")
                text = art.get("text", "") or art.get("description", "")
                url = art.get("url", "")
                
                if not title or len(text) < 50:
                    continue
                
                # 콘텐츠 생성
                content = _generate_photo_content(art)
                
                # 키워드 추출
                from crawler.topic_handlers.base import extract_keywords_from_article
                keywords = extract_keywords_from_article(art, topic)
                
                articles.append({
                    "url": url,
                    "title": title,
                    "text": content,
                    "description": text[:500],
                    "images": art.get("images", []),
                    "og_image": art.get("og_image", ""),
                    "domain": art.get("domain", "photo-news"),
                    "goods_keywords": keywords[0] if keywords else ("카메라", "camera"),
                })
                
        except Exception as e:
            logger.debug(f"Photo RSS failed: {feed_url} - {e}")
            continue
    
    if articles:
        articles = enrich_with_behind_stories(articles, topic)
        update_crawl_stats("photo_rss", 40, len(articles) * 2, len(articles), articles)
        return articles, []
    
    return _crawl_rss_generic(topic, "photo")


def _generate_photo_content(item: dict) -> str:
    """사진 콘텐츠 - 실제 내용 + 메타"""
    text = item.get("text", "") or item.get("description", "")
    
    content = text
    
    # 메타 정보
    meta = []
    camera = item.get("camera", "") or item.get("gear", "")
    photographer = item.get("photographer", "") or item.get("author", "")
    category = item.get("category", "")
    
    if camera:
        meta.append(f"Gear: {camera}")
    if photographer:
        meta.append(f"Photographer: {photographer}")
    if category:
        meta.append(f"Category: {category}")
    
    if meta:
        content += "\n\n" + " | ".join(meta)
    
    return content.strip()

# ========== Blockchain (Phase 3 강화) ==========
def crawl_blockchain(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """Blockchain 크롤링 - Phase 3: 실시간 데이터 연동"""
    logger.info(f"[{topic}] Starting blockchain crawl (Phase 3)...")

    # ✅ Phase 3: 글로벌 시장 데이터 먼저 수집
    market_overview = _fetch_crypto_market_overview()

    if API_CLIENTS_AVAILABLE:
        try:
            client = BlockchainClient()
            trending = client.get_trending_coins(limit=int(25 * CRAWL_MULTIPLIER))

            if trending:
                articles = []
                for i, coin in enumerate(trending[:3]):
                    coin_id = coin.get("name", "").lower().replace(" ", "-")
                    details = client.get_coin_details(coin_id)

                    # ✅ Phase 3: 2파라미터 올바르게 전달
                    text = _generate_blockchain_content_v3(coin, details, market_overview)

                    crypto_goods_list = [
                        ("레저 나노 X", "Ledger Nano X"),
                        ("트레저 모델 T", "Trezor Model T"),
                        ("암호화폐 투자 책", "cryptocurrency investing book"),
                        ("비트코인 티셔츠", "Bitcoin t-shirt"),
                    ]
                    goods_idx = (i + abs(hash(coin.get("name", "")))) % len(crypto_goods_list)

                    # 이미지 수집
                    images = []
                    thumb = coin.get("thumb") or coin.get("large") or ""
                    if thumb:
                        images.append(thumb)

                    articles.append({
                        "url": f"https://www.coingecko.com/en/coins/{coin_id}",
                        "title": f"{coin.get('name', '')} ({coin.get('symbol', '')}) - Crypto Update",
                        "text": text,
                        "description": f"Cryptocurrency update for {coin.get('name')}",
                        "images": images,
                        "og_image": thumb,
                        "domain": "coingecko.com",
                        "goods_keywords": crypto_goods_list[goods_idx],
                    })

                if articles:
                    articles = enrich_with_behind_stories(articles, topic)
                    update_crawl_stats("coingecko", 25, len(trending), len(articles), articles)
                    return articles, []

        except Exception as e:
            logger.warning(f"BlockchainClient failed: {e}")

    return _crawl_rss_generic(topic, "blockchain")


def _fetch_crypto_market_overview() -> dict:
    """CoinGecko 글로벌 시장 데이터 + Fear & Greed Index"""
    overview = {}

    # 1. CoinGecko Global
    try:
        resp = requests.get("https://api.coingecko.com/api/v3/global", timeout=10)
        if resp.status_code == 200:
            data = resp.json().get("data", {})
            overview["total_market_cap_usd"] = data.get("total_market_cap", {}).get("usd", 0)
            overview["total_volume_24h_usd"] = data.get("total_volume", {}).get("usd", 0)
            overview["btc_dominance"] = data.get("market_cap_percentage", {}).get("btc", 0)
            overview["eth_dominance"] = data.get("market_cap_percentage", {}).get("eth", 0)
            overview["active_cryptocurrencies"] = data.get("active_cryptocurrencies", 0)
            overview["market_cap_change_24h"] = data.get("market_cap_change_percentage_24h_usd", 0)
            logger.info(f"Crypto global data: BTC dominance {overview.get('btc_dominance', 0):.1f}%")
    except Exception as e:
        logger.debug(f"CoinGecko global failed: {e}")

    # 2. Fear & Greed Index
    try:
        resp = requests.get("https://api.alternative.me/fng/?limit=1", timeout=10)
        if resp.status_code == 200:
            fng_data = resp.json().get("data", [{}])[0]
            overview["fear_greed_value"] = int(fng_data.get("value", 0))
            overview["fear_greed_label"] = fng_data.get("value_classification", "")
            logger.info(f"Fear & Greed: {overview.get('fear_greed_value')} ({overview.get('fear_greed_label')})")
    except Exception as e:
        logger.debug(f"Fear & Greed failed: {e}")

    return overview


def _generate_blockchain_content_v3(coin: dict, details: dict, market_overview: dict) -> str:
    """Phase 3: 깊이 있는 블록체인 콘텐츠"""

    sections = []
    name = coin.get("name", "Unknown")
    symbol = coin.get("symbol", "").upper()

    # 1. 코인 기본 정보
    sections.append(f"📊 {name} ({symbol}) — Crypto Market Update")

    # 2. 실시간 시장 개요
    if market_overview:
        market_parts = []
        total_cap = market_overview.get("total_market_cap_usd", 0)
        if total_cap:
            if total_cap >= 1e12:
                market_parts.append(f"Total Market Cap: ${total_cap / 1e12:.2f}T")
            else:
                market_parts.append(f"Total Market Cap: ${total_cap / 1e9:.1f}B")

        btc_dom = market_overview.get("btc_dominance", 0)
        if btc_dom:
            market_parts.append(f"BTC Dominance: {btc_dom:.1f}%")

        eth_dom = market_overview.get("eth_dominance", 0)
        if eth_dom:
            market_parts.append(f"ETH Dominance: {eth_dom:.1f}%")

        cap_change = market_overview.get("market_cap_change_24h", 0)
        if cap_change:
            direction = "📈" if cap_change > 0 else "📉"
            market_parts.append(f"24h Change: {direction} {cap_change:+.2f}%")

        if market_parts:
            sections.append("\n--- Global Crypto Market ---")
            sections.append(" | ".join(market_parts))

        # Fear & Greed
        fng_value = market_overview.get("fear_greed_value", 0)
        fng_label = market_overview.get("fear_greed_label", "")
        if fng_value:
            emoji = "😱" if fng_value < 25 else "😨" if fng_value < 40 else "😐" if fng_value < 60 else "😀" if fng_value < 75 else "🤑"
            sections.append(f"Fear & Greed Index: {emoji} {fng_value}/100 ({fng_label})")

    # 3. 코인 상세 정보 (CoinGecko details)
    if details and isinstance(details, dict):
        detail_parts = []

        # 가격 정보
        market_data = details.get("market_data", {})
        if market_data:
            current_price = market_data.get("current_price", {}).get("usd", 0)
            if current_price:
                detail_parts.append(f"Current Price: ${current_price:,.2f}")

            price_change_24h = market_data.get("price_change_percentage_24h", 0)
            if price_change_24h:
                direction = "📈" if price_change_24h > 0 else "📉"
                detail_parts.append(f"24h: {direction} {price_change_24h:+.2f}%")

            price_change_7d = market_data.get("price_change_percentage_7d", 0)
            if price_change_7d:
                detail_parts.append(f"7d: {price_change_7d:+.2f}%")

            price_change_30d = market_data.get("price_change_percentage_30d", 0)
            if price_change_30d:
                detail_parts.append(f"30d: {price_change_30d:+.2f}%")

            market_cap = market_data.get("market_cap", {}).get("usd", 0)
            if market_cap:
                if market_cap >= 1e9:
                    detail_parts.append(f"Market Cap: ${market_cap / 1e9:.2f}B")
                else:
                    detail_parts.append(f"Market Cap: ${market_cap / 1e6:.1f}M")

            total_volume = market_data.get("total_volume", {}).get("usd", 0)
            if total_volume:
                if total_volume >= 1e9:
                    detail_parts.append(f"24h Volume: ${total_volume / 1e9:.2f}B")
                else:
                    detail_parts.append(f"24h Volume: ${total_volume / 1e6:.1f}M")

            ath = market_data.get("ath", {}).get("usd", 0)
            if ath:
                detail_parts.append(f"ATH: ${ath:,.2f}")

        if detail_parts:
            sections.append(f"\n--- {name} ({symbol}) Details ---")
            sections.append("\n".join(detail_parts))

        # 프로젝트 설명
        desc = details.get("description", {})
        if isinstance(desc, dict):
            desc_en = desc.get("en", "")
        else:
            desc_en = str(desc) if desc else ""

        if desc_en:
            # HTML 태그 제거
            import re as re_mod
            clean_desc = re_mod.sub(r'<[^>]+>', '', desc_en)
            if len(clean_desc) > 100:
                sections.append(f"\n--- About {name} ---")
                sections.append(clean_desc[:1000])

    # 4. 코인에 description/text가 직접 있는 경우 (RSS 폴백)
    text = coin.get("text", "") or coin.get("description", "")
    if text and len(text) > 50 and "--- About" not in "\n".join(sections):
        sections.append(f"\n{text}")

    content = "\n".join(sections)
    logger.info(f"Blockchain content generated: {len(content)} chars for {name}")
    return content.strip()
    
# ========== World News / International ==========
def crawl_world_news(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """국제정세/세계뉴스 크롤링"""
    logger.info(f"[{topic}] Starting world news crawl...")
    
    try:
        from crawler.api_clients import WorldNewsClient
        client = WorldNewsClient()
        news = client.get_world_news(limit=int(25 * CRAWL_MULTIPLIER))
        
        if news:
            articles = []
            for i, item in enumerate(news[:3]):
                text = _generate_world_news_content(item)
                
                world_goods_list = [
                    ("세계지도 포스터", "world map poster"),
                    ("국제정세 책", "international affairs book"),
                    ("외교 역사책", "diplomacy history book"),
                    ("지정학 책", "geopolitics book"),
                    ("여권 케이스", "passport case"),
                    ("세계사 책", "world history book"),
                ]
                goods_idx = (i + abs(hash(item.get("title", "")))) % len(world_goods_list)
                
                articles.append({
                    "url": item.get("url", ""),
                    "title": item.get("title", "World News"),
                    "text": text,
                    "description": item.get("summary", "")[:500],
                    "images": [],
                    "og_image": "",
                    "domain": item.get("source", "world-news"),
                    "goods_keywords": world_goods_list[goods_idx],
                })
            
            if articles:
                articles = enrich_with_behind_stories(articles, topic)
                update_crawl_stats("world_news_api", 25, len(news), len(articles), articles)
                return articles, []
                
    except Exception as e:
        logger.warning(f"WorldNewsClient failed: {e}")
    
    # RSS 폴백
    return _crawl_rss_generic(topic, "world-news")


def _generate_world_news_content(item: dict) -> str:
    """국제뉴스 콘텐츠 - 실제 내용만"""
    summary = item.get("summary", "") or item.get("text", "") or item.get("description", "")
    return summary.strip()


# ========== Interior ==========
def crawl_interior(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """인테리어 크롤링"""
    logger.info(f"[{topic}] Starting interior crawl...")
    
    articles = []
    
    # RSS 크롤링
    feeds = RSS_FEEDS.get("interior", [])
    
    for feed_url in feeds[:4]:
        try:
            feed_articles = fetch_rss_articles(feed_url, max_articles=10)
            
            for art in feed_articles:
                if len(articles) >= 5:
                    break
                
                title = art.get("title", "")
                text = art.get("text", "") or art.get("description", "")
                url = art.get("url", "")
                
                if not title or len(text) < 50:
                    continue
                
                # 콘텐츠 생성
                content = _generate_interior_content(art)
                
                # 키워드 추출
                from crawler.topic_handlers.base import extract_keywords_from_article
                keywords = extract_keywords_from_article(art, topic)
                
                articles.append({
                    "url": url,
                    "title": title,
                    "text": content,
                    "description": text[:500],
                    "images": art.get("images", []),
                    "og_image": art.get("og_image", ""),
                    "domain": art.get("domain", "interior-news"),
                    "goods_keywords": keywords[0] if keywords else ("인테리어 소품", "interior decor"),
                })
                
        except Exception as e:
            logger.debug(f"Interior RSS failed: {feed_url} - {e}")
            continue
    
    if articles:
        articles = enrich_with_behind_stories(articles, topic)
        update_crawl_stats("interior_rss", 40, len(articles) * 2, len(articles), articles)
        return articles, []
    
    return _crawl_rss_generic(topic, "interior")


def _generate_interior_content(item: dict) -> str:
    """인테리어 콘텐츠 - 실제 내용 + 메타"""
    text = item.get("text", "") or item.get("description", "")
    
    content = text
    
    meta = []
    style = item.get("style", "")
    room = item.get("room", "") or item.get("space", "")
    designer = item.get("designer", "") or item.get("author", "")
    
    if style:
        meta.append(f"Style: {style}")
    if room:
        meta.append(f"Space: {room}")
    if designer:
        meta.append(f"Designer: {designer}")
    
    if meta:
        content += "\n\n" + " | ".join(meta)
    
    return content.strip()


# ========== Automotive ==========
def crawl_automotive(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """자동차 크롤링"""
    logger.info(f"[{topic}] Starting automotive crawl...")
    
    articles = []
    
    # RSS 크롤링
    feeds = RSS_FEEDS.get("automotive", [])
    
    for feed_url in feeds[:4]:
        try:
            feed_articles = fetch_rss_articles(feed_url, max_articles=10)
            
            for art in feed_articles:
                if len(articles) >= 5:
                    break
                
                title = art.get("title", "")
                text = art.get("text", "") or art.get("description", "")
                url = art.get("url", "")
                
                if not title or len(text) < 50:
                    continue
                
                # 콘텐츠 생성
                content = _generate_automotive_content(art)
                
                # 키워드 추출
                from crawler.topic_handlers.base import extract_keywords_from_article
                keywords = extract_keywords_from_article(art, topic)
                
                articles.append({
                    "url": url,
                    "title": title,
                    "text": content,
                    "description": text[:500],
                    "images": art.get("images", []),
                    "og_image": art.get("og_image", ""),
                    "domain": art.get("domain", "auto-news"),
                    "goods_keywords": keywords[0] if keywords else ("자동차 용품", "car accessories"),
                })
                
        except Exception as e:
            logger.debug(f"Automotive RSS failed: {feed_url} - {e}")
            continue
    
    if articles:
        articles = enrich_with_behind_stories(articles, topic)
        update_crawl_stats("automotive_rss", 40, len(articles) * 2, len(articles), articles)
        return articles, []
    
    return _crawl_rss_generic(topic, "automotive")


def _generate_automotive_content(item: dict) -> str:
    """자동차 콘텐츠 - 실제 내용 + 메타"""
    text = item.get("text", "") or item.get("description", "")
    
    content = text
    
    meta = []
    make = item.get("make", "") or item.get("brand", "")
    model = item.get("model", "")
    year = item.get("year", "")
    price = item.get("price", "")
    engine = item.get("engine", "") or item.get("powertrain", "")
    
    if make:
        meta.append(f"Make: {make}")
    if model:
        meta.append(f"Model: {model}")
    if year:
        meta.append(f"Year: {year}")
    if price:
        meta.append(f"Price: {price}")
    if engine:
        meta.append(f"Engine: {engine}")
    
    if meta:
        content += "\n\n" + " | ".join(meta)
    
    return content.strip()


def _generate_beauty_content(product: dict) -> str:
    """뷰티 콘텐츠 - 실제 내용만"""
    name = product.get("name", "")
    brand = product.get("brand", "")
    text = product.get("text", "") or product.get("description", "")
    
    content = f"{name}"
    if brand:
        content += f" by {brand}"
    if text:
        content += f"\n\n{text}"
    return content.strip()


def _generate_world_news_content(item: dict) -> str:
    """국제뉴스 콘텐츠 - 실제 내용만"""
    summary = item.get("summary", "") or item.get("text", "") or item.get("description", "")
    return summary.strip()


def _generate_fashion_content(item: dict) -> str:
    """패션 콘텐츠 - 실제 내용만"""
    text = item.get("text", "") or item.get("description", "")
    brand = item.get("brand", "")
    
    content = text
    if brand:
        content += f"\n\nBrand: {brand}"
    return content.strip()


def _generate_travel_content(item: dict) -> str:
    """여행 콘텐츠 - 실제 내용만"""
    text = item.get("text", "") or item.get("description", "")
    location = item.get("location", "") or item.get("destination", "")
    
    content = text
    if location:
        content += f"\n\nLocation: {location}"
    return content.strip()


def _generate_health_content(item: dict) -> str:
    """건강 콘텐츠 - 실제 내용만"""
    text = item.get("text", "") or item.get("description", "")
    return text.strip()


def _generate_food_content(item: dict) -> str:
    """음식 콘텐츠 - 실제 내용만"""
    text = item.get("text", "") or item.get("description", "")
    cuisine = item.get("cuisine", "")
    
    content = text
    if cuisine:
        content += f"\n\nCuisine: {cuisine}"
    return content.strip()


def _generate_gaming_content(item: dict) -> str:
    """게이밍 콘텐츠 - 실제 내용 + 메타"""
    text = item.get("text", "") or item.get("description", "")
    
    content = text
    
    # 메타 정보
    meta = []
    platform = item.get("platform", "")
    developer = item.get("developer", "")
    genre = item.get("genre", "")
    
    if platform:
        meta.append(f"Platform: {platform}")
    if developer:
        meta.append(f"Developer: {developer}")
    if genre:
        meta.append(f"Genre: {genre}")
    
    if meta:
        content += "\n\n" + " | ".join(meta)
    
    return content.strip()


def _generate_coffee_content(item: dict) -> str:
    """커피 콘텐츠 - 실제 내용만"""
    text = item.get("text", "") or item.get("description", "")
    origin = item.get("origin", "")
    roast = item.get("roast", "")
    
    content = text
    meta = []
    if origin:
        meta.append(f"Origin: {origin}")
    if roast:
        meta.append(f"Roast: {roast}")
    
    if meta:
        content += "\n\n" + " | ".join(meta)
    
    return content.strip()


def _generate_pets_content(item: dict) -> str:
    """반려동물 콘텐츠 - 실제 내용 + 메타"""
    text = item.get("text", "") or item.get("description", "")
    
    content = text
    
    # 메타 정보
    meta = []
    pet_type = item.get("pet_type", "") or item.get("animal", "")
    breed = item.get("breed", "")
    
    if pet_type:
        meta.append(f"Pet: {pet_type}")
    if breed:
        meta.append(f"Breed: {breed}")
    
    if meta:
        content += "\n\n" + " | ".join(meta)
    
    return content.strip()


def _generate_parenting_content(item: dict) -> str:
    """육아 콘텐츠 - 실제 내용 + 메타"""
    text = item.get("text", "") or item.get("description", "")
    
    content = text
    
    # 메타 정보
    meta = []
    age_group = item.get("age_group", "") or item.get("child_age", "")
    category = item.get("category", "")
    
    if age_group:
        meta.append(f"Age: {age_group}")
    if category:
        meta.append(f"Category: {category}")
    
    if meta:
        content += "\n\n" + " | ".join(meta)
    
    return content.strip()


def _generate_fitness_content(item: dict) -> str:
    """피트니스 콘텐츠 - 실제 내용 + 메타"""
    text = item.get("text", "") or item.get("description", "")
    
    content = text
    
    # 메타 정보
    meta = []
    workout_type = item.get("workout_type", "") or item.get("exercise", "")
    duration = item.get("duration", "")
    difficulty = item.get("difficulty", "")
    
    if workout_type:
        meta.append(f"Workout: {workout_type}")
    if duration:
        meta.append(f"Duration: {duration}")
    if difficulty:
        meta.append(f"Level: {difficulty}")
    
    if meta:
        content += "\n\n" + " | ".join(meta)
    
    return content.strip()


# ========== Gaming ==========
def crawl_gaming(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """Gaming 크롤링"""
    logger.info(f"[{topic}] Starting gaming crawl...")
    return _crawl_rss_generic(topic, "gaming")


# ========== Food ==========
def crawl_food(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """Food 크롤링"""
    logger.info(f"[{topic}] Starting food crawl...")
    return _crawl_rss_generic(topic, "food")


# ========== Fitness ==========
def crawl_fitness(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """Fitness 크롤링"""
    logger.info(f"[{topic}] Starting fitness crawl...")
    return _crawl_rss_generic(topic, "fitness")


# ========== Travel ==========
def crawl_travel(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """Travel 크롤링"""
    logger.info(f"[{topic}] Starting travel crawl...")
    return _crawl_rss_generic(topic, "travel")


# ========== Health ==========
def crawl_health(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """Health 크롤링"""
    logger.info(f"[{topic}] Starting health crawl...")
    return _crawl_rss_generic(topic, "health")


# ========== Pets ==========
def crawl_pets(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """Pets 크롤링"""
    logger.info(f"[{topic}] Starting pets crawl...")
    return _crawl_rss_generic(topic, "pets")


# ========== Fashion ==========
def crawl_fashion(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """Fashion 크롤링"""
    logger.info(f"[{topic}] Starting fashion crawl...")
    return _crawl_rss_generic(topic, "fashion")


# ========== Parenting ==========
def crawl_parenting(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """Parenting 크롤링"""
    logger.info(f"[{topic}] Starting parenting crawl...")
    return _crawl_rss_generic(topic, "parenting")


# ========== Coffee ==========
def crawl_coffee(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """Coffee 크롤링"""
    logger.info(f"[{topic}] Starting coffee crawl...")
    return _crawl_rss_generic(topic, "coffee")


# ========== RSS Fallback ==========
def crawl_rss_fallback(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """일반 RSS 폴백 크롤링"""
    logger.info(f"[{topic}] Starting RSS fallback crawl...")
    return _crawl_rss_generic(topic, topic.lower().replace(" ", "-"))


# 파일 맨 끝의 _crawl_rss_generic 함수 수정

def _crawl_rss_generic(topic: str, feed_key: str) -> Tuple[List[Dict], List[Dict]]:
    """범용 RSS 크롤링 - 주제 필터링 + 동적 키워드"""
    from crawler.topic_handlers.base import filter_relevant_articles, extract_keywords_from_article
    
    feeds = RSS_FEEDS.get(feed_key, [])
    
    if not feeds:
        feeds = [
            "https://www.theverge.com/rss/index.xml",
            "https://techcrunch.com/feed/",
        ]
    
    all_articles = []
    for feed_url in feeds[:10]:
        try:
            articles = fetch_rss_articles(feed_url, max_articles=30)
            all_articles.extend(articles)
            logger.info(f"[{topic}] Got {len(articles)} from {feed_url[:40]}...")
            if len(all_articles) >= 60:
                break
        except Exception as e:
            logger.debug(f"Feed failed: {feed_url} - {e}")
            continue
    
    logger.info(f"[{topic}] Total articles collected: {len(all_articles)}")
    
    if all_articles:
        # 🔥 주제 필터링!
        filtered = filter_relevant_articles(all_articles, topic)
        if not filtered:
            filtered = all_articles[:6]
            logger.warning(f"[{topic}] No relevant articles, using first 6")
        
        articles = filtered[:6]
        
        for i, art in enumerate(articles):
            original_text = art.get("text", "") or art.get("description", "")
            
            art = expand_article_content(art, topic)
            
            if original_text and len(original_text) > 100:
                current_text = art.get("text", "")
                if original_text not in current_text:
                    art["text"] = f"## 📰 Original Report\n\n{original_text}\n\n{current_text}"
            
            # 🔥 기사 기반 동적 키워드!
            if "goods_keywords" not in art:
                dynamic_keywords = extract_keywords_from_article(art, topic)
                art["goods_keywords"] = dynamic_keywords[0] if dynamic_keywords else generate_search_keywords(art, topic)[0]
        
        articles = enrich_with_behind_stories(articles, topic)
        update_crawl_stats(f"{feed_key}_rss", len(feeds) * 30, len(all_articles), len(articles), articles)
        
        return articles, []
    
    logger.warning(f"[{topic}] No articles found in RSS feeds")
    return [], []
