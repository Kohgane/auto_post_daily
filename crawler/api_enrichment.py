# -*- coding: utf-8 -*-
"""
Phase 3: 주제별 특화 데이터 소스 연동 (API Enrichment)

지원 주제:
- movie   → TMDB API  (TMDB_API_KEY)
- music   → YouTube Data API  (YOUTUBE_API_KEY)
- economy, blockchain → CoinGecko API  (무료, 키 불필요)
- it-tech → GitHub Trending  (무료, 키 불필요)

환경 변수 (선택):
  TMDB_API_KEY     - The Movie Database API 키
  YOUTUBE_API_KEY  - YouTube Data API v3 키
"""
import logging
import os
from typing import Dict, List

import requests

logger = logging.getLogger(__name__)

_SESSION = requests.Session()
_SESSION.headers.update({"User-Agent": "AutoPostDaily/1.0"})

# ──────────────────────────────────────────────
# TMDB
# ──────────────────────────────────────────────


def _enrich_with_tmdb(articles: List[Dict]) -> List[Dict]:
    """TMDB API로 영화 정보(포스터, 줄거리, 평점, 출연진) 보강"""
    api_key = os.getenv("TMDB_API_KEY", "").strip()
    if not api_key:
        logger.debug("TMDB_API_KEY not set, skipping TMDB enrichment")
        return articles

    base_url = "https://api.themoviedb.org/3"
    image_base = "https://image.tmdb.org/t/p/w500"

    for art in articles:
        title = art.get("title", "")
        if not title:
            continue
        try:
            # 영화 검색
            resp = _SESSION.get(
                f"{base_url}/search/movie",
                params={"api_key": api_key,
                        "query": title, "language": "ko-KR"},
                timeout=10,
            )
            if resp.status_code != 200:
                continue
            results = resp.json().get("results", [])
            if not results:
                continue
            movie = results[0]

            # 포스터 URL
            poster_path = movie.get("poster_path", "")
            if poster_path and not art.get("og_image"):
                art["og_image"] = f"{image_base}{poster_path}"
                art.setdefault("images", []).insert(0, art["og_image"])

            # 줄거리 보강
            overview = movie.get("overview", "")
            if overview and len(art.get("text", "")) < 200:
                art["text"] = (art.get("text", "") + " " + overview).strip()

            # 평점/출연진
            art.setdefault("rating", movie.get("vote_average"))
            art.setdefault("release_date", movie.get("release_date", ""))
            art.setdefault("tmdb_id", movie.get("id"))

            logger.debug(f"TMDB enriched: {title[:40]}")
        except Exception as e:
            logger.debug(f"TMDB enrichment failed for '{title[:40]}': {e}")

    return articles


# ──────────────────────────────────────────────
# YouTube
# ──────────────────────────────────────────────

def _enrich_with_youtube(articles: List[Dict]) -> List[Dict]:
    """YouTube Data API로 뮤직비디오/관련 영상 임베드 링크 추가"""
    api_key = os.getenv("YOUTUBE_API_KEY", "").strip()
    if not api_key:
        logger.debug("YOUTUBE_API_KEY not set, skipping YouTube enrichment")
        return articles

    for art in articles:
        title = art.get("title", "")
        if not title:
            continue
        try:
            resp = _SESSION.get(
                "https://www.googleapis.com/youtube/v3/search",
                params={
                    "key": api_key,
                    "q": title,
                    "part": "snippet",
                    "maxResults": 1,
                    "type": "video",
                    "videoCategoryId": "10",  # Music category
                },
                timeout=10,
            )
            if resp.status_code != 200:
                continue
            items = resp.json().get("items", [])
            if not items:
                continue

            video_id = items[0].get("id", {}).get("videoId", "")
            if video_id:
                embed_url = f"https://www.youtube.com/embed/{video_id}"
                art["youtube_embed"] = embed_url
                art["youtube_url"] = f"https://www.youtube.com/watch?v={video_id}"
                logger.debug(f"YouTube embed added: {title[:40]} → {video_id}")
        except Exception as e:
            logger.debug(f"YouTube enrichment failed for '{title[:40]}': {e}")

    return articles


# ──────────────────────────────────────────────
# CoinGecko (무료 / 키 불필요)
# ──────────────────────────────────────────────

_COINGECKO_COIN_MAP = {
    "bitcoin": "bitcoin",
    "btc": "bitcoin",
    "ethereum": "ethereum",
    "eth": "ethereum",
    "binance": "binancecoin",
    "bnb": "binancecoin",
    "solana": "solana",
    "sol": "solana",
    "xrp": "ripple",
    "ripple": "ripple",
    "cardano": "cardano",
    "ada": "cardano",
    "dogecoin": "dogecoin",
    "doge": "dogecoin",
}

# inline label for live coin prices (Korean)
_REALTIME_PRICE_LABEL = "[실시간 시세]"

# session-level cache for CoinGecko prices (None = not yet fetched)
_COINGECKO_CACHE = None


def _get_coingecko_prices() -> Dict[str, float]:
    """CoinGecko API로 주요 코인 가격 (USD) 조회 — 1회 캐시"""
    global _COINGECKO_CACHE
    if _COINGECKO_CACHE is not None:
        return _COINGECKO_CACHE

    coin_ids = list(set(_COINGECKO_COIN_MAP.values()))
    try:
        resp = _SESSION.get(
            "https://api.coingecko.com/api/v3/simple/price",
            params={"ids": ",".join(coin_ids), "vs_currencies": "usd"},
            timeout=10,
        )
        if resp.status_code == 200:
            data = resp.json()
            prices = {cid: data.get(cid, {}).get("usd", 0) for cid in coin_ids}
            _COINGECKO_CACHE = prices
            logger.info(f"CoinGecko: fetched {len(prices)} coin prices")
            return prices
        else:
            logger.debug(f"CoinGecko API returned {resp.status_code}")
    except Exception as e:
        logger.debug(f"CoinGecko fetch failed: {e}")
    return {}


def _enrich_with_coingecko(articles: List[Dict]) -> List[Dict]:
    """기사 제목/본문에서 코인명 감지 → 실시간 가격 주입"""
    prices = _get_coingecko_prices()
    if not prices:
        return articles

    for art in articles:
        text = (art.get("title", "") + " " + art.get("text", "")).lower()
        found: Dict[str, float] = {}
        for keyword, coin_id in _COINGECKO_COIN_MAP.items():
            if keyword in text and coin_id in prices and prices[coin_id]:
                found[coin_id] = prices[coin_id]

        if found:
            price_lines = [
                f"{cid.capitalize()}: ${price:,.2f} USD" for cid, price in found.items()]
            price_note = "  |  ".join(price_lines)
            existing = art.get("text", "")
            if price_note not in existing:
                art["text"] = (
                    existing + f"\n\n{_REALTIME_PRICE_LABEL} {price_note}").strip()
            art.setdefault("coin_prices", found)
            logger.debug(f"CoinGecko enriched: {list(found.keys())}")

    return articles


# ──────────────────────────────────────────────
# GitHub Trending (공개 API / 키 불필요)
# ──────────────────────────────────────────────

def _get_github_trending(language: str = "", limit: int = 5) -> List[Dict]:
    """GitHub Trending 레포지토리 목록 조회.

    NOTE: Uses the unofficial gh-trending-api.vercel.app endpoint which has no
    SLA guarantees. Failures are caught and return an empty list so the pipeline
    is unaffected.
    """
    try:
        params = {}
        if language:
            params["language"] = language
        resp = _SESSION.get(
            "https://gh-trending-api.vercel.app/repositories",
            params=params,
            timeout=10,
        )
        if resp.status_code == 200:
            repos = resp.json()
            logger.info(f"GitHub Trending: fetched {len(repos)} repos")
            return repos[:limit]
        else:
            logger.debug(f"GitHub Trending API returned {resp.status_code}")
    except Exception as e:
        logger.debug(f"GitHub Trending fetch failed: {e}")
    return []


def _enrich_with_github_trending(articles: List[Dict]) -> List[Dict]:
    """기사마다 GitHub Trending 컨텍스트 추가 (it-tech 주제)"""
    repos = _get_github_trending(limit=5)
    if not repos:
        return articles

    # 첫 번째 기사에 트렌딩 정보 추가
    if articles:
        repo_lines = []
        for r in repos:
            name = r.get("name", r.get("full_name", ""))
            stars = r.get("stars", r.get("stargazers_count", ""))
            desc = r.get("description", "")[:80]
            if name:
                repo_lines.append(f"⭐ {name} ({stars} stars) — {desc}")

        if repo_lines:
            trending_note = "GitHub Trending this week:\n" + \
                "\n".join(repo_lines)
            existing = articles[0].get("text", "")
            if trending_note not in existing:
                articles[0]["text"] = (
                    existing + f"\n\n{trending_note}").strip()
            articles[0].setdefault("github_trending", repos)
            logger.info(
                f"GitHub Trending: enriched first article with {len(repos)} repos")

    return articles


# ──────────────────────────────────────────────
# 공개 진입점
# ──────────────────────────────────────────────

def enrich_articles(topic: str, articles: List[Dict]) -> List[Dict]:
    """주제별 API 보강 실행

    Args:
        topic: 주제 키 (e.g. 'movie', 'music', 'blockchain', 'it-tech')
        articles: 크롤링된 기사 리스트

    Returns:
        보강된 기사 리스트 (원본 articles를 in-place 수정 후 반환)
    """
    if not articles:
        return articles

    topic_lower = topic.lower()

    try:
        if "movie" in topic_lower or "film" in topic_lower:
            articles = _enrich_with_tmdb(articles)

        elif "music" in topic_lower:
            articles = _enrich_with_youtube(articles)

        elif "blockchain" in topic_lower or "crypto" in topic_lower or "economy" in topic_lower:
            articles = _enrich_with_coingecko(articles)

        elif "it-tech" in topic_lower or "tech" in topic_lower:
            articles = _enrich_with_github_trending(articles)

    except Exception as e:
        logger.warning(
            f"enrich_articles: unexpected error for topic='{topic}': {e}")

    return articles
