# -*- coding: utf-8 -*-
"""
Topic Handlers - 주제별 크롤러 모듈
"""

from crawler.topic_handlers.book_handler import crawl_book
from crawler.topic_handlers.economy_handler import crawl_economy
from crawler.topic_handlers.movie_handler import crawl_movie
from crawler.topic_handlers.music_handler import crawl_music
from crawler.topic_handlers.other_handlers import (
    crawl_automotive,
    crawl_beauty,
    crawl_blockchain,
    crawl_coffee,
    crawl_fashion,
    crawl_fitness,
    crawl_food,
    crawl_gaming,
    crawl_health,
    crawl_interior,
    crawl_parenting,
    crawl_pets,
    crawl_photo,
    crawl_rss_fallback,
    crawl_tech,
    crawl_travel,
    crawl_world_news,
)

# 주제별 크롤러 매핑
TOPIC_CRAWLERS = {
    "movie": crawl_movie,
    "film": crawl_movie,
    "music": crawl_music,
    "song": crawl_music,
    "book": crawl_book,
    "reading": crawl_book,
    "economy": crawl_economy,
    "finance": crawl_economy,
    "k-beauty": crawl_beauty,
    "beauty": crawl_beauty,
    "skincare": crawl_beauty,
    "it-tech": crawl_tech,
    "tech": crawl_tech,
    "photo": crawl_photo,
    "technology": crawl_tech,
    "blockchain": crawl_blockchain,
    "crypto": crawl_blockchain,
    "bitcoin": crawl_blockchain,
    "gaming": crawl_gaming,
    "game": crawl_gaming,
    "food": crawl_food,
    "recipe": crawl_food,
    "fitness": crawl_fitness,
    "workout": crawl_fitness,
    "travel": crawl_travel,
    "health": crawl_health,
    "pets": crawl_pets,
    "pet": crawl_pets,
    "fashion": crawl_fashion,
    "parenting": crawl_parenting,
    "interior": crawl_interior,
    "automotive": crawl_automotive,
    # ===== 국제정세 =====
    "world-news": crawl_world_news,
    "world": crawl_world_news,
    "international": crawl_world_news,
    "global": crawl_world_news,
    "international-affairs": crawl_world_news,
    "coffee": crawl_coffee,
    "cafe": crawl_coffee,
    # ===== 누락 주제 추가 (RSS fallback 매핑) =====
    "self-improvement": crawl_rss_fallback,
    "self": crawl_rss_fallback,
    "improvement": crawl_rss_fallback,
    "living": crawl_rss_fallback,
    "sports": crawl_rss_fallback,
    "sport": crawl_rss_fallback,
    "science": crawl_rss_fallback,
    "art": crawl_rss_fallback,
    "education": crawl_rss_fallback,
    "environment": crawl_rss_fallback,
    "politics": crawl_rss_fallback,
    "business": crawl_rss_fallback,
    "k-cafe": crawl_coffee,
}


def get_crawler_for_topic(topic: str):
    """주제에 맞는 크롤러 함수 반환"""
    topic_key = topic.lower().replace(" ", "-")

    # 1. 정확한 매칭 우선
    if topic_key in TOPIC_CRAWLERS:
        return TOPIC_CRAWLERS[topic_key]

    # 2. 부분 매칭
    for key, crawler_func in TOPIC_CRAWLERS.items():
        if key in topic_key:
            return crawler_func

    # 폴백: RSS 크롤링
    return crawl_rss_fallback


__all__ = [
    'TOPIC_CRAWLERS',
    'get_crawler_for_topic',
    'crawl_movie',
    'crawl_music',
    'crawl_book',
    'crawl_economy',
    'crawl_beauty',
    'crawl_tech',
    'crawl_blockchain',
    'crawl_gaming',
    'crawl_food',
    'crawl_fitness',
    'crawl_travel',
    'crawl_health',
    'crawl_pets',
    'crawl_fashion',
    'crawl_parenting',
    'crawl_coffee',
    'crawl_world_news',
    'crawl_rss_fallback',
    'crawl_photo',
    'crawl_interior',
    'crawl_automotive',
]
