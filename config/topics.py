# -*- coding: utf-8 -*-
"""
주제 로테이션 시스템 - 매일 다른 주제 자동 선택
하드코딩 없이 환경변수 + 날짜 기반 다양성 확보
"""
import os
import hashlib
from datetime import datetime
from typing import List, Dict

# 주제 정의
DEFAULT_TOPICS = [
    "k-beauty", "k-cafe", "fashion", "book", "music", "movie",
    "blockchain", "economy", "it-tech", "international-affairs",
    "coffee", "photo", "travel", "living", "health", "self-improvement"
]

# 주제별 크롤링 소스 매핑
TOPIC_SOURCES:  Dict[str, List[str]] = {
    "k-beauty": [
        "https://www.allure.com/beauty-trends",
        "https://www.byrdie.com/k-beauty-5070786",
        "https://www.amazon.com/s? k=korean+skincare",
        "https://www.coupang.com/np/search?q=한국화장품"
    ],
    "k-cafe":  [
        "https://www.timeout.com/seoul/restaurants/best-cafes-in-seoul",
        "https://www.lonelyplanet.com/south-korea/seoul/restaurants",
    ],
    "fashion": [
        "https://www.vogue.com/fashion",
        "https://www.harpersbazaar.com/fashion/",
        "https://hypebeast.com/fashion",
        "https://www.gq.com/style",
        "https://www.musinsa.com/ranking/best",
    ],
    "book": [
        "https://www.nytimes.com/section/books/review",
        "https://www.theguardian.com/books",
        "https://www.goodreads.com/list/popular_lists",
    ],
    "music": [
        "https://pitchfork.com/reviews/albums/",
        "https://www.rollingstone.com/music/music-album-reviews/",
        "https://www.billboard.com/charts/hot-100/",
    ],
    "movie": [
        "https://www.rottentomatoes.com/browse/movies_in_theaters/",
        "https://www.imdb.com/chart/top",
        "https://www.theverge.com/movies",
    ],
    "blockchain": [
        "https://www.coindesk.com/",
        "https://cointelegraph.com/",
        "https://decrypt.co/",
    ],
    "economy": [
        "https://www.bloomberg.com/markets",
        "https://www.reuters.com/markets/",
    ],
    "it-tech": [
        "https://www.theverge.com/tech",
        "https://arstechnica.com/gadgets/",
        "https://www.wired.com/category/gear/",
        "https://techcrunch.com/",
    ],
    "international-affairs": [
        "https://www.bbc.com/news/world",
        "https://www.reuters.com/world/",
    ],
    "coffee": [
        "https://www.perfectdailygrind.com/",
        "https://sprudge.com/",
    ],
    "photo": [
        "https://petapixel.com/",
        "https://www.dpreview.com/news",
    ],
    "travel": [
        "https://www.lonelyplanet.com/news",
        "https://www.cntraveler.com/",
        "https://www.timeout.com/travel",
    ],
    "living": [
        "https://www.housebeautiful.com/",
        "https://www.apartmenttherapy. com/",
    ],
    "health": [
        "https://www.healthline.com/",
        "https://www.webmd.com/",
    ],
    "self-improvement": [
        "https://www.psychologytoday.com/",
        "https://jamesclear.com/articles",
    ]
}

# 지도 API가 필요한 주제들
MAP_REQUIRED_TOPICS = ["k-cafe", "travel", "coffee"]

# 리뷰형 주제 (애드센스 위주)
REVIEW_TOPICS = ["k-beauty", "fashion", "it-tech", "living", "health", "photo", "coffee"]

# 영화/음악 주제 (관련 굿즈 위주)
ENTERTAINMENT_TOPICS = ["movie", "music"]


def get_topics() -> List[str]: 
    """환경변수에서 주제 목록 가져오기 (없으면 기본값)"""
    env_topics = os. getenv("MY_SUBJECTS", "")
    if env_topics:
        return [t.strip().lower().replace(" ", "-") for t in env_topics.split(",") if t.strip()]
    return DEFAULT_TOPICS


def get_today_topic() -> str:
    """오늘의 주제 선택 (날짜 기반 로테이션 + 랜덤성)"""
    topics = get_topics()
    today = datetime.now()
    
    # 다양성 시드 모드 확인
    seed_mode = os.getenv("DIVERSITY_SEED_MODE", "day")
    
    if seed_mode == "day":
        day_of_year = today.timetuple().tm_yday
        idx = day_of_year % len(topics)
    elif seed_mode == "hour":
        hour_seed = today.year * 10000 + today. month * 100 + today.day + today.hour
        idx = hour_seed % len(topics)
    else: 
        date_str = today.strftime("%Y-%m-%d")
        hash_val = int(hashlib.md5(date_str.encode()).hexdigest(), 16)
        idx = hash_val % len(topics)
    
    return topics[idx]


def get_topic_sources(topic: str) -> List[str]: 
    """주제에 해당하는 크롤링 소스 URL 목록"""
    topic_key = topic.lower().replace(" ", "-").replace("_", "-")
    
    if topic_key in TOPIC_SOURCES:
        return TOPIC_SOURCES[topic_key]
    
    for key in TOPIC_SOURCES:
        if topic_key in key or key in topic_key:
            return TOPIC_SOURCES[key]
    
    whitelist = os.getenv("CRAWL_WHITELIST", "")
    if whitelist: 
        return [f"https://{domain. strip()}" for domain in whitelist.split(",") if domain.strip()]
    
    return ["https://news.google.com/"]


def is_map_required(topic:  str) -> bool:
    """지도 API가 필요한 주제인지 확인"""
    return topic. lower().replace(" ", "-").replace("_", "-") in MAP_REQUIRED_TOPICS


def is_review_topic(topic: str) -> bool:
    """리뷰형 주제인지 확인 (애드센스 위주)"""
    return topic.lower().replace(" ", "-").replace("_", "-") in REVIEW_TOPICS


def is_entertainment_topic(topic: str) -> bool:
    """엔터테인먼트 주제인지 확인 (굿즈 위주)"""
    return topic.lower().replace(" ", "-").replace("_", "-") in ENTERTAINMENT_TOPICS


def get_topic_metadata(topic: str) -> Dict:
    """주제별 메타데이터 반환"""
    return {
        "topic": topic,
        "sources": get_topic_sources(topic),
        "requires_map": is_map_required(topic),
        "is_review": is_review_topic(topic),
        "is_entertainment": is_entertainment_topic(topic),
        "adsense_count": 2 if is_review_topic(topic) else 1,
        "product_focus": "goods" if is_entertainment_topic(topic) else "affiliate"
    }
