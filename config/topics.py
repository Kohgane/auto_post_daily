# -*- coding: utf-8 -*-
"""
주제 로테이션 시스템 - 매일 다른 주제 자동 선택
하드코딩 없이 환경변수 + 날짜 기반 다양성 확보
"""
import os
import hashlib
from datetime import datetime
from typing import List, Dict, Tuple

# 주제 정의 (환경변수로 오버라이드 가능)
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
        "https://www.sephora.com/brand/laneige",
        "https://www.amazon.com/s? k=korean+skincare",
        "https://www.coupang.com/np/search?q=한국화장품"
    ],
    "k-cafe":  [
        "https://www.timeout.com/seoul/restaurants/best-cafes-in-seoul",
        "https://www.lonelyplanet.com/south-korea/seoul/restaurants/cafes",
        "https://www.tripadvisor.com/Restaurants-g294197-zfn7232237-Seoul. html"
    ],
    "fashion": [
        "https://www.vogue.com/fashion",
        "https://www.harpersbazaar.com/fashion/",
        "https://hypebeast.com/fashion",
        "https://www.gq.com/style",
        "https://www.musinsa.com/ranking/best",
        "https://www.amazon.com/Best-Sellers-Clothing/zgbs/fashion"
    ],
    "book": [
        "https://www.nytimes.com/section/books/review",
        "https://www.theguardian.com/books",
        "https://www.goodreads.com/list/popular_lists",
        "https://www.amazon.com/best-sellers-books-Amazon/zgbs/books"
    ],
    "music": [
        "https://pitchfork.com/reviews/albums/",
        "https://www.rollingstone.com/music/music-album-reviews/",
        "https://www.billboard.com/charts/hot-100/",
        "https://www.amazon.com/Best-Sellers-CDs-Vinyl/zgbs/music"
    ],
    "movie": [
        "https://www.rottentomatoes.com/browse/movies_in_theaters/",
        "https://www.imdb.com/chart/top",
        "https://www.theverge.com/movies",
        "https://www.amazon.com/Best-Sellers-Movies-TV/zgbs/movies-tv"
    ],
    "blockchain": [
        "https://www.coindesk.com/",
        "https://cointelegraph.com/",
        "https://decrypt.co/",
        "https://defillama.com/",
        "https://www.coingecko.com/en/coins/trending"
    ],
    "economy": [
        "https://www.bloomberg.com/markets",
        "https://www.wsj.com/economy",
        "https://www.economist.com/",
        "https://www.reuters.com/markets/"
    ],
    "it-tech":  [
        "https://www.theverge.com/tech",
        "https://arstechnica.com/gadgets/",
        "https://www.wired.com/category/gear/",
        "https://techcrunch.com/",
        "https://www.tomshardware.com/news",
        "https://www.amazon.com/Best-Sellers-Electronics/zgbs/electronics"
    ],
    "international-affairs": [
        "https://www.bbc.com/news/world",
        "https://www.aljazeera.com/",
        "https://www.reuters.com/world/",
        "https://foreignpolicy.com/"
    ],
    "coffee": [
        "https://www.perfectdailygrind.com/",
        "https://sprudge.com/",
        "https://www.amazon.com/Best-Sellers-Grocery-Gourmet-Food-Coffee/zgbs/grocery/2251567011",
        "https://www.coupang.com/np/search?q=원두커피"
    ],
    "photo": [
        "https://petapixel.com/",
        "https://www.dpreview.com/news",
        "https://www.imaging-resource.com/",
        "https://www.amazon.com/Best-Sellers-Camera-Photo/zgbs/photo"
    ],
    "travel": [
        "https://www.lonelyplanet. com/news",
        "https://www.cntraveler.com/",
        "https://www.timeout.com/travel",
        "https://www.tripadvisor.com/"
    ],
    "living": [
        "https://www.housebeautiful.com/",
        "https://www.apartmenttherapy. com/",
        "https://www.amazon.com/Best-Sellers-Home-Kitchen/zgbs/home-garden",
        "https://www.coupang.com/np/search?q=인테리어소품"
    ],
    "health":  [
        "https://www.healthline.com/",
        "https://www.webmd.com/",
        "https://www.mayoclinic.org/",
        "https://www.amazon.com/Best-Sellers-Health-Personal-Care/zgbs/hpc"
    ],
    "self-improvement": [
        "https://www.psychologytoday.com/",
        "https://www.mindbodygreen.com/",
        "https://jamesclear.com/articles",
        "https://www.amazon.com/Best-Sellers-Self-Help/zgbs/books/4736"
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
        return [t.strip().lower() for t in env_topics.split(",") if t.strip()]
    return DEFAULT_TOPICS


def get_today_topic() -> str:
    """오늘의 주제 선택 (날짜 기반 로테이션 + 랜덤성)"""
    topics = get_topics()
    today = datetime.now()
    
    # 다양성 시드 모드 확인
    seed_mode = os.getenv("DIVERSITY_SEED_MODE", "day")
    
    if seed_mode == "day":
        # 날짜 기반 (매일 다른 주제)
        day_of_year = today.timetuple().tm_yday
        idx = day_of_year % len(topics)
    elif seed_mode == "hour":
        # 시간 기반 (더 자주 변경)
        hour_seed = today.year * 10000 + today. month * 100 + today.day + today.hour
        idx = hour_seed % len(topics)
    else: 
        # 해시 기반 (예측 불가능한 분산)
        date_str = today. strftime("%Y-%m-%d")
        hash_val = int(hashlib.md5(date_str.encode()).hexdigest(), 16)
        idx = hash_val % len(topics)
    
    return topics[idx]


def get_topic_sources(topic: str) -> List[str]: 
    """주제에 해당하는 크롤�� 소스 URL 목록"""
    topic_key = topic.lower().replace(" ", "-").replace("_", "-")
    
    # 정확한 매칭
    if topic_key in TOPIC_SOURCES:
        return TOPIC_SOURCES[topic_key]
    
    # 부분 매칭 시도
    for key in TOPIC_SOURCES:
        if topic_key in key or key in topic_key:
            return TOPIC_SOURCES[key]
    
    # 환경변수 CRAWL_WHITELIST 확인
    whitelist = os.getenv("CRAWL_WHITELIST", "")
    if whitelist:
        return [f"https://{domain. strip()}" for domain in whitelist.split(",") if domain.strip()]
    
    # 기본 소스
    return ["https://news.google.com/", "https://www.reddit.com/"]


def is_map_required(topic:  str) -> bool:
    """지도 API가 필요한 주제인지 확인"""
    return topic. lower().replace(" ", "-").replace("_", "-") in MAP_REQUIRED_TOPICS


def is_review_topic(topic: str) -> bool:
    """리뷰형 주제인지 확인 (애드센스 위주)"""
    return topic. lower().replace(" ", "-").replace("_", "-") in REVIEW_TOPICS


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
