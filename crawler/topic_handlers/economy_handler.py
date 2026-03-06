# -*- coding: utf-8 -*-
"""
Economy Handler - 경제 뉴스 크롤링 - Phase 3 강화
- 실시간 글로벌 시장 데이터 연동
- 기사 + 시장 데이터 결합 콘텐츠
"""
import logging
from typing import Dict, List, Tuple

import requests

from crawler.topic_handlers.base import (
    RSS_FEEDS,
    enrich_with_behind_stories,
    fetch_rss_articles,
    update_crawl_stats,
)

logger = logging.getLogger(__name__)


def crawl_economy(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """경제 뉴스 크���링 - Phase 3 강화"""
    logger.info(f"[{topic}] Starting economy crawl (Phase 3)...")

    # ✅ Phase 3: 실시간 시장 데이터 먼저 수집
    market_data = _fetch_market_data()

    # Economy RSS 피드
    feeds = RSS_FEEDS.get("economy", [
        "https://feeds.bloomberg.com/markets/news.rss",
        "https://feeds.reuters.com/reuters/businessNews",
        "https://www.economist.com/finance-and-economics/rss.xml",
    ])

    all_articles = []
    for feed_url in feeds[:6]:
        try:
            articles = fetch_rss_articles(feed_url, max_articles=20)
            all_articles.extend(articles)
            logger.info(
                f"[{topic}] Got {len(articles)} from {feed_url[:40]}...")
            if len(all_articles) >= 30:
                break
        except Exception as e:
            logger.debug(f"Feed failed: {feed_url} - {e}")
            continue

    logger.info(f"[{topic}] Total economy articles: {len(all_articles)}")

    if all_articles:
        articles = []
        for i, art in enumerate(all_articles[:9]):
            # 원본 텍스트 보존
            original_text = art.get("text", "") or art.get("description", "")

            # ✅ Phase 3: 시장 데이터 결합 콘텐츠
            expanded_text = _generate_economy_content_v3(
                art, original_text, market_data, i)
            art["text"] = expanded_text

            # goods_keywords 다양화
            economy_goods_list = [
                ("재테크 책", "personal finance book"),
                ("투자 입문서", "investing for beginners"),
                ("주식 투자 책", "stock market book"),
                ("경제학 책", "economics textbook"),
                ("부동산 투자 책", "real estate investing book"),
                ("재무제표 분석 책", "financial statement analysis book"),
                ("워렌 버핏 책", "Warren Buffett book"),
                ("금융 계산기", "financial calculator"),
                ("주식 차트 책", "technical analysis book"),
                ("ETF 투자 책", "ETF investing book"),
            ]
            goods_idx = (i + abs(hash(art.get("title", "")))
                         ) % len(economy_goods_list)
            art["goods_keywords"] = economy_goods_list[goods_idx]

            articles.append(art)

        articles = enrich_with_behind_stories(articles, topic)
        update_crawl_stats("economy_rss", 60, len(
            all_articles), len(articles), articles)
        return articles, []

    logger.warning(f"[{topic}] No economy articles found")
    return [], []


def _fetch_market_data() -> dict:
    """실시간 글로벌 시장 데이터 수집"""
    data = {}

    # 1. CoinGecko - BTC/ETH 가격 (무료, API key 불필요)
    try:
        resp = requests.get(
            "https://api.coingecko.com/api/v3/simple/price",
            params={
                "ids": "bitcoin,ethereum,binancecoin",
                "vs_currencies": "usd,krw",
                "include_24hr_change": "true",
                "include_market_cap": "true",
            },
            timeout=10
        )
        if resp.status_code == 200:
            crypto = resp.json()
            data["crypto"] = crypto
            btc = crypto.get("bitcoin", {})
            logger.info(
                f"BTC: ${btc.get('usd', 0):,.0f} ({btc.get('usd_24h_change', 0):+.2f}%)")
    except Exception as e:
        logger.debug(f"CoinGecko price failed: {e}")

    # 2. CoinGecko Global (시장 총 시총, BTC 도미넌스)
    try:
        resp = requests.get(
            "https://api.coingecko.com/api/v3/global", timeout=10)
        if resp.status_code == 200:
            global_data = resp.json().get("data", {})
            data["global_crypto"] = {
                "total_market_cap_usd": global_data.get("total_market_cap", {}).get("usd", 0),
                "btc_dominance": global_data.get("market_cap_percentage", {}).get("btc", 0),
                "market_cap_change_24h": global_data.get("market_cap_change_percentage_24h_usd", 0),
            }
    except Exception as e:
        logger.debug(f"CoinGecko global failed: {e}")

    # 3. Exchange Rate (무료)
    try:
        resp = requests.get(
            "https://api.exchangerate-api.com/v4/latest/USD",
            timeout=10
        )
        if resp.status_code == 200:
            rates = resp.json().get("rates", {})
            data["exchange_rates"] = {
                "USD_KRW": rates.get("KRW", 0),
                "USD_JPY": rates.get("JPY", 0),
                "USD_EUR": rates.get("EUR", 0),
                "USD_CNY": rates.get("CNY", 0),
                "USD_GBP": rates.get("GBP", 0),
            }
            logger.info(f"USD/KRW: {rates.get('KRW', 0):,.0f}")
    except Exception as e:
        logger.debug(f"Exchange rate failed: {e}")

    # 4. Fear & Greed Index
    try:
        resp = requests.get(
            "https://api.alternative.me/fng/?limit=1", timeout=10)
        if resp.status_code == 200:
            fng = resp.json().get("data", [{}])[0]
            data["fear_greed"] = {
                "value": int(fng.get("value", 0)),
                "label": fng.get("value_classification", ""),
            }
    except Exception as e:
        logger.debug(f"Fear & Greed failed: {e}")

    return data


def _generate_economy_content_v3(article: dict, original_text: str, market_data: dict, article_index: int) -> str:
    """Phase 3: 시장 데이터 결합 경제 콘텐츠"""

    sections = []

    # 1. 원문 기사 (핵심)
    if original_text:
        sections.append(original_text.strip())

    # 2. 실시간 시장 데이터 (첫 번째 기사에만 전체 삽입, 나머지는 간략)
    if market_data and article_index == 0:
        sections.append("\n--- Global Market Snapshot ---")

        # 환율
        rates = market_data.get("exchange_rates", {})
        if rates:
            rate_parts = []
            if rates.get("USD_KRW"):
                rate_parts.append(f"USD/KRW: ₩{rates['USD_KRW']:,.0f}")
            if rates.get("USD_JPY"):
                rate_parts.append(f"USD/JPY: ¥{rates['USD_JPY']:.1f}")
            if rates.get("USD_EUR"):
                rate_parts.append(f"EUR/USD: €{rates['USD_EUR']:.4f}")
            if rates.get("USD_CNY"):
                rate_parts.append(f"USD/CNY: ¥{rates['USD_CNY']:.2f}")
            if rate_parts:
                sections.append("Exchange Rates: " + " | ".join(rate_parts))

        # 암호화폐
        crypto = market_data.get("crypto", {})
        if crypto:
            crypto_parts = []
            btc = crypto.get("bitcoin", {})
            if btc.get("usd"):
                change = btc.get("usd_24h_change", 0)
                direction = "📈" if change > 0 else "📉"
                crypto_parts.append(
                    f"BTC: ${btc['usd']:,.0f} ({direction}{change:+.1f}%)")
            eth = crypto.get("ethereum", {})
            if eth.get("usd"):
                change = eth.get("usd_24h_change", 0)
                direction = "📈" if change > 0 else "📉"
                crypto_parts.append(
                    f"ETH: ${eth['usd']:,.0f} ({direction}{change:+.1f}%)")
            if crypto_parts:
                sections.append("Crypto: " + " | ".join(crypto_parts))

        # 글로벌 크립토 시장
        global_crypto = market_data.get("global_crypto", {})
        if global_crypto:
            total_cap = global_crypto.get("total_market_cap_usd", 0)
            btc_dom = global_crypto.get("btc_dominance", 0)
            if total_cap:
                sections.append(
                    f"Crypto Total Market Cap: ${total_cap / 1e12:.2f}T | BTC Dominance: {btc_dom:.1f}%")

        # Fear & Greed
        fng = market_data.get("fear_greed", {})
        if fng.get("value"):
            val = fng["value"]
            emoji = "😱" if val < 25 else "😨" if val < 40 else "😐" if val < 60 else "😀" if val < 75 else "🤑"
            sections.append(
                f"Crypto Fear & Greed: {emoji} {val}/100 ({fng.get('label', '')})")

    elif market_data and article_index > 0:
        # 2번째 이후 기사에는 간략 시장 데이터만
        crypto = market_data.get("crypto", {})
        btc = crypto.get("bitcoin", {})
        rates = market_data.get("exchange_rates", {})

        brief_parts = []
        if btc.get("usd"):
            brief_parts.append(f"BTC: ${btc['usd']:,.0f}")
        if rates.get("USD_KRW"):
            brief_parts.append(f"USD/KRW: ₩{rates['USD_KRW']:,.0f}")
        if brief_parts:
            sections.append("\nMarket: " + " | ".join(brief_parts))

    content = "\n".join(sections)
    return content.strip()
