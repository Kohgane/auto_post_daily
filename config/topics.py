# -*- coding: utf-8 -*-
"""
주제별 크롤링 소스 - 안정적인 소스만 사용
"""
import os
import hashlib
from datetime import datetime
from typing import List, Dict

DEFAULT_TOPICS = [
    "k-beauty", "k-cafe", "fashion", "book", "music", "movie",
    "blockchain", "economy", "it-tech", "international-affairs",
    "coffee", "photo", "travel", "living", "health", "self-improvement"
]

# 쿠팡 검색용 한글 키워드
TOPIC_KOREAN_KEYWORDS = {
    "k-beauty": "한국 화장품 스킨케어",
    "k-cafe": "카페 용품 커피",
    "fashion": "패션 의류 트렌드",
    "book": "베스트셀러 도서 책",
    "music": "음악 앨범 헤드폰",
    "movie": "영화 DVD 굿즈",
    "blockchain": "비트코인 암호화폐 투자",
    "economy": "경제 투자 재테크",
    "it-tech": "IT 가젯 전자기기",
    "international-affairs": "국제 뉴스 세계정세",
    "coffee": "원두 커피 머신",
    "photo": "카메라 사진 장비",
    "travel": "여행 가방 용품",
    "living": "인테리어 홈데코 가구",
    "health": "건강 영양제 운동",
    "self-improvement": "자기계발 도서 플래너",
}

# 안정적인 크롤링 소스 (2026년 기준 작동 확인)
TOPIC_SOURCES:  Dict[str, List[str]] = {
    "k-beauty": [
        "https://www.allure.com/beauty-trends",
        "https://www.byrdie.com/skincare-4766811",
        "https://www.cosmopolitan.com/style-beauty/beauty/",
        "https://www.elle.com/beauty/",
        "https://www.vogue.com/beauty",
        "https://www.glamour.com/beauty",
    ],
    "k-cafe":  [
        "https://www.timeout.com/seoul/restaurants/best-cafes-in-seoul",
        "https://www.cntraveler.com/",
        "https://sprudge.com/",
    ],
    "fashion": [
        "https://www.vogue.com/fashion",
        "https://www.harpersbazaar.com/fashion/",
        "https://hypebeast.com/fashion",
        "https://www.gq.com/style",
        "https://www.refinery29.com/en-us/fashion",
        "https://www.whowhatwear.com/",
        "https://www.instyle.com/fashion",
        "https://www.elle.com/fashion/",
    ],
    "book": [
        "https://www.nytimes.com/section/books",
        "https://www.theguardian.com/books",
        "https://lithub.com/",
        "https://bookriot.com/",
        "https://www.npr.org/books/",
    ],
    "music": [
        "https://pitchfork.com/",
        "https://www.rollingstone.com/music/",
        "https://www.billboard.com/",
        "https://www.nme.com/",
        "https://consequence.net/",
    ],
    "movie": [
        "https://www.rottentomatoes.com/",
        "https://www.imdb.com/news/movie/",
        "https://www.theverge.com/entertainment",
        "https://variety.com/",
        "https://deadline.com/",
        "https://collider.com/",
    ],
    "blockchain": [
        "https://www.coindesk.com/",
        "https://cointelegraph.com/",
        "https://decrypt.co/",
        "https://cryptoslate.com/",
        "https://bitcoinmagazine.com/",
    ],
    "economy": [
        "https://www.cnbc.com/",
        "https://www.marketwatch.com/",
        "https://finance.yahoo.com/",
        "https://www.investopedia.com/",
    ],
    "it-tech":  [
        "https://www.theverge.com/",
        "https://arstechnica.com/",
        "https://www.wired.com/",
        "https://techcrunch.com/",
        "https://www.cnet.com/",
        "https://www.engadget.com/",
        "https://9to5mac.com/",
        "https://www.tomsguide.com/",
    ],
    "international-affairs": [
        "https://www.bbc.com/news/world",
        "https://www.reuters.com/world/",
        "https://www.aljazeera.com/",
        "https://www.theguardian.com/world",
        "https://www.npr.org/sections/world/",
    ],
    "coffee": [
        "https://www.perfectdailygrind.com/",
        "https://sprudge.com/",
        "https://dailycoffeenews.com/",
    ],
    "photo": [
        "https://petapixel.com/",
        "https://fstoppers.com/",
        "https://www.digitalcameraworld.com/",
        "https://www.dpreview.com/",
    ],
    "travel": [
        "https://www.lonelyplanet.com/",
        "https://www.cntraveler.com/",
        "https://www.afar.com/",
        "https://www.travelandleisure.com/",
    ],
    "living": [
        "https://www.housebeautiful.com/",
        "https://www.apartmenttherapy.com/",
        "https://www.architecturaldigest.com/",
        "https://www.bhg.com/",
    ],
    "health": [
        "https://www.healthline.com/",
        "https://www.webmd.com/",
        "https://www.medicalnewstoday.com/",
        "https://www.everydayhealth.com/",
        "https://www.prevention.com/",
    ],
    "self-improvement": [
        "https://www.inc.com/",
        "https://www.fastcompany.com/",
        "https://www.entrepreneur.com/",
        "https://www.forbes.com/leadership/",
        "https://hbr.org/",
        "https://www.lifehack.org/",
        "https://www.success.com/",
        "https://www.businessinsider.com/",
    ]
}


def get_topics() -> List[str]:
    env_topics = os.getenv("MY_SUBJECTS", "")
    if env_topics: 
        return [t.strip().lower().replace(" ", "-") for t in env_topics.split(",") if t.strip()]
    return DEFAULT_TOPICS


def get_today_topic() -> str:
    topics = get_topics()
    env_topic = os.getenv("CATEGORY", "").strip()
    if env_topic and env_topic != "auto":
        return env_topic
    
    seed_mode = os.getenv("DIVERSITY_SEED_MODE", "day")
    today = datetime.now()
    
    if seed_mode == "day":
        idx = today.timetuple().tm_yday % len(topics)
    elif seed_mode == "hour":
        hour_seed = today.year * 10000 + today.month * 100 + today.day + today.hour
        idx = hour_seed % len(topics)
    else: 
        date_str = today.strftime("%Y-%m-%d")
        hash_val = int(hashlib.md5(date_str.encode()).hexdigest(), 16)
        idx = hash_val % len(topics)
    
    return topics[idx]


def get_topic_sources(topic: str) -> List[str]:
    topic_key = topic.lower().replace(" ", "-").replace("_", "-")
    
    if topic_key in TOPIC_SOURCES:
        return TOPIC_SOURCES[topic_key]
    
    for key in TOPIC_SOURCES: 
        if topic_key in key or key in topic_key:
            return TOPIC_SOURCES[key]
    
    whitelist = os.getenv("CRAWL_WHITELIST", "")
    if whitelist:
        return [f"https://{d.strip()}" for d in whitelist.split(",") if d.strip()]
    
    return ["https://www.bbc.com/news"]


def get_korean_keyword(topic: str) -> str:
    """주제에 해당하는 한글 키워드 반환 (쿠팡 검색용)"""
    topic_key = topic.lower().replace(" ", "-").replace("_", "-")
    return TOPIC_KOREAN_KEYWORDS.get(topic_key, topic.replace("-", " "))


def get_product_search_url(keyword: str, region: str = "us") -> str:
    """제품 검색 URL 생성"""
    from urllib.parse import quote_plus
    
    if region.lower() == "kr":
        # 쿠팡은 한글로 검색
        q = quote_plus(keyword)
        return f"https://www.coupang.com/np/search?q={q}"
    else: 
        q = quote_plus(keyword)
        return f"https://www.amazon.com/s?k={q}"


def is_map_required(topic: str) -> bool:
    return topic.lower().replace(" ", "-") in ["k-cafe", "travel", "coffee"]
