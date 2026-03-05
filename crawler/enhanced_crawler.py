# -*- coding: utf-8 -*-
"""
Enhanced Crawler - 최소화 버전
모든 실제 로직은 topic_handlers 모듈로 이동됨
이 파일은 하위 호환성을 위한 래퍼 역할만 수행
"""
import logging
from typing import Dict, List, Tuple

logger = logging.getLogger(__name__)

# ===== base.py에서 공통 함수/상수 re-export (하위 호환성) =====
try:
    from crawler.topic_handlers.base import (  # 상수; 통계 함수; 크롤링 함수; 콘텐츠 확장 함수; 유틸리티 함수
        CLASSIC_MOVIES,
        CONTENT_MULTIPLIER,
        CRAWL_MULTIPLIER,
        LEGEND_ARTISTS,
        LEGEND_DIRECTORS,
        MAX_ARTICLES_PER_FEED,
        MIN_TEXT_LENGTH,
        MIN_TITLE_LENGTH,
        REQUEST_TIMEOUT,
        RETRY_COUNT,
        RSS_FEEDS,
        enrich_with_behind_stories,
        expand_article_content,
        fetch_additional_articles,
        fetch_reddit_content,
        fetch_rss_articles,
        fetch_wikipedia_summary,
        generate_search_keywords,
        get_crawl_stats,
        is_classic_artist,
        is_classic_movie,
        update_crawl_stats,
    )
    BASE_AVAILABLE = True
except ImportError as e:
    logger.warning(f"base.py import failed: {e}")
    BASE_AVAILABLE = False

    # 폴백 상수
    MIN_TEXT_LENGTH = 30
    MIN_TITLE_LENGTH = 3
    CONTENT_MULTIPLIER = 4.0
    CRAWL_MULTIPLIER = 4.0
    RSS_FEEDS = {}

    def get_crawl_stats():
        return {}

    def update_crawl_stats(*args, **kwargs):
        pass


# ===== 하위 호환성을 위한 별칭 =====
# 기존 코드에서 enhanced_crawler에서 import하던 것들 지원
_crawl_stats = {}


def _enrich_with_behind_stories(articles: list, topic: str) -> list:
    """하위 호환성 래퍼"""
    if BASE_AVAILABLE:
        return enrich_with_behind_stories(articles, topic)
    return articles


def _crawl_rss_final_fallback(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """최종 RSS 폴백 - 동적 피드 사용"""
    if not BASE_AVAILABLE:
        return [], []

    # 🔥 topic 변수 확인
    if not topic:
        logger.error("_crawl_rss_final_fallback: topic is empty!")
        return [], []

    topic.lower().replace(" ", "-")

    # 🔥 동적으로 피드 가져오기
    feeds = []
    try:
        from crawler.topic_handlers.base import get_rss_feeds_for_topic
        feeds = get_rss_feeds_for_topic(topic)
    except Exception as e:
        logger.debug(f"Dynamic feed fetch failed: {e}")

    # 🔥 동적 피드도 없으면 Google News 직접
    if not feeds:
        from urllib.parse import quote_plus
        topic_query = topic.replace("-", " ")
        feeds = [
            f"https://news.google.com/rss/search?q={quote_plus(topic_query)}&hl=en-US&gl=US&ceid=US:en",
        ]

    all_articles = []
    for feed_url in feeds[:5]:
        try:
            articles = fetch_rss_articles(feed_url, max_articles=15)
            all_articles.extend(articles)
            if len(all_articles) >= 15:
                break
        except Exception as e:
            logger.debug(f"Feed failed: {feed_url[:50]} - {e}")
            continue

    if all_articles:
        articles = all_articles[:3]
        for i, art in enumerate(articles):
            try:
                art = expand_article_content(art, topic)
                art["goods_keywords"] = generate_search_keywords(art, topic)
                # 본문이 여전히 짧으면 title + description + summary 조합으로 보강
                if not art.get("text") or len(art.get("text", "")) < 200:
                    parts = []
                    for field in ("title", "description", "summary"):
                        val = art.get(field, "")
                        if val and val not in parts:
                            parts.append(val)
                    combined = " ".join(filter(None, parts))
                    if combined:
                        art["text"] = combined
                articles[i] = art
            except Exception as e:
                logger.debug(f"Article expand failed: {e}")

        try:
            articles = enrich_with_behind_stories(articles, topic)
        except Exception as e:
            logger.debug(f"Enrich failed: {e}")

        update_crawl_stats("rss_final_fallback", 30, len(
            all_articles), len(articles), articles)
        return articles, []

    return [], []


def crawl_for_topic(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """주제별 크롤링"""
    logger.info(f"[{topic}] Starting crawl...")

    # 🔥 변수 초기화
    articles = []
    products = []

    # 새 토픽 시작할 때 기사 캐시 초기화
    try:
        from crawler.topic_handlers.base import clear_article_cache
        clear_article_cache()
    except:
        pass

    try:
        from crawler.topic_handlers import get_crawler_for_topic

        crawler_func = get_crawler_for_topic(topic)
        articles, products = crawler_func(topic)

        if articles:
            logger.info(
                f"[{topic}] Got {len(articles)} articles from topic_handlers")
            return articles, products
        else:
            logger.warning(
                f"[{topic}] topic_handlers returned empty, trying RSS fallback")

    except ImportError as e:
        logger.warning(f"[{topic}] topic_handlers import failed: {e}")
    except Exception as e:
        logger.warning(f"[{topic}] topic_handlers failed: {e}")
        import traceback
        traceback.print_exc()

    # 🔥 최종 폴백: RSS final fallback
    if not articles:
        logger.info(f"[{topic}] Final RSS fallback...")
        articles, products = _crawl_rss_final_fallback(topic)

        if articles:
            logger.info(f"[{topic}] RSS fallback: {len(articles)} articles")
            return articles, products

    # 🔥 그래도 없으면: Google News RSS 직접
    if not articles:
        logger.warning(
            f"[{topic}] All handlers failed, final Google News fallback")
        try:
            from urllib.parse import quote_plus

            from crawler.topic_handlers.base import (
                enrich_with_behind_stories,
                expand_article_content,
                generate_search_keywords,
            )

            topic_query = topic.replace("-", " ").replace("_", " ")
            google_news_url = f"https://news.google.com/rss/search?q={quote_plus(topic_query)}&hl=en-US&gl=US&ceid=US:en"

            feed_articles = fetch_rss_articles(
                google_news_url, max_articles=20)

            for art in feed_articles[:5]:
                try:
                    art = expand_article_content(art, topic)
                    art["goods_keywords"] = generate_search_keywords(
                        art, topic)
                    # 본문이 여전히 짧으면 title + description + summary 조합으로 보강
                    if not art.get("text") or len(art.get("text", "")) < 200:
                        parts = []
                        for field in ("title", "description", "summary"):
                            val = art.get(field, "")
                            if val and val not in parts:
                                parts.append(val)
                        combined = " ".join(filter(None, parts))
                        if combined:
                            art["text"] = combined
                    articles.append(art)
                except Exception as e:
                    logger.debug(f"Article process failed: {e}")
                    articles.append(art)

            if articles:
                try:
                    articles = enrich_with_behind_stories(articles, topic)
                except:
                    pass
                update_crawl_stats("google_news_fallback", 20, len(
                    feed_articles), len(articles), articles)
                logger.info(
                    f"[{topic}] Google News fallback: {len(articles)} articles")

        except Exception as e:
            logger.error(f"Google News fallback failed: {e}")
            import traceback
            traceback.print_exc()

    return articles, products


# ===== 하위 호환성: 기존에 이 파일에서 import하던 함수들 =====
# 다른 파일에서 from crawler.enhanced_crawler import XXX 하던 것들 지원

def fetch_wikipedia_content(title: str, topic: str) -> str:
    """하위 호환성 래퍼"""
    if BASE_AVAILABLE:
        return fetch_wikipedia_summary(title)
    return ""


def fetch_reddit_discussions(title: str, topic: str, limit: int = 2) -> List[Dict]:
    """하위 호환성 래퍼"""
    if BASE_AVAILABLE:
        contents = fetch_reddit_content(f"{title} {topic}", limit=limit)
        return [{"title": f"Discussion {i+1}", "text": c, "source": "Reddit"} for i, c in enumerate(contents)]
    return []


def fetch_additional_content(topic: str, base_article: dict, multiplier: float = 2.0) -> dict:
    """하위 호환성 래퍼 - 기사 확장"""
    if BASE_AVAILABLE:
        return expand_article_content(base_article, topic)
    return base_article


def get_artist_context(artist: str, song_title: str) -> str:
    """아티스트 컨텍스트 (하위 호환성)"""
    return ""


def _get_director_context(director: str) -> str:
    """감독 컨텍스트 (하위 호환성)"""
    return ""


def _is_classic_movie(title: str, director: str, year: str) -> bool:
    """하위 호환성 래퍼"""
    if BASE_AVAILABLE:
        return is_classic_movie(title, director, year)
    return False


# 기존에 사용되던 함수명 그대로 export
__all__ = [
    'crawl_for_topic',
    'get_crawl_stats',
    'update_crawl_stats',
    'fetch_rss_articles',
    'expand_article_content',
    'generate_search_keywords',
    'fetch_wikipedia_content',
    'fetch_reddit_discussions',
    'fetch_additional_content',
    'is_classic_artist',
    '_is_classic_movie',
    '_get_director_context',
    'get_artist_context',
    'RSS_FEEDS',
    'CONTENT_MULTIPLIER',
    'CRAWL_MULTIPLIER',
]
