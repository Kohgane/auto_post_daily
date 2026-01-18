# -*- coding: utf-8 -*-
"""
주제별 크롤링 소스 - 안정적인 소스 확대 + 키워드 완화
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

# 주제별 키워드 - 비어있으면 필터링 없음 (모든 기사 수집)
TOPIC_KEYWORDS:  Dict[str, List[str]] = {
    "k-cafe": ["cafe", "coffee", "카페", "커피", "latte", "espresso", "barista", 
               "roast", "brew", "bean", "드립", "라떼"],
    "coffee": ["coffee", "cafe", "espresso", "latte", "brew", "roast", "bean"],
}

TOPIC_EXCLUDE_KEYWORDS: Dict[str, List[str]] = {
    "k-cafe": ["horoscope", "zodiac", "astrology", "운세", "별자리"],
    "coffee": ["horoscope", "zodiac", "운세"],
}

# 주제별 크롤링 소스 - 봇 차단이 적은 사이트 위주
TOPIC_SOURCES: Dict[str, List[str]] = {
    "fashion": [
        # 접근 가능한 패션 사이트들
        "https://www.whowhatwear.com/",
        "https://www.whowhatwear.com/fashion",
        "https://www.refinery29.com/en-us/fashion",
        "https://www.instyle.com/fashion",
        "https://www.thecut.com/fashion/",
        "https://fashionista.com/",
        "https://www.fashionbeans.com/",
        "https://www.highsnobiety.com/fashion/",
        "https://hypebeast.com/fashion",
        "https://www.complex.com/style/",
        "https://www.bustle.com/style",
        "https://www.popsugar.com/fashion",
        "https://www.marieclaire.com/fashion/",
        "https://www.cosmopolitan.com/style-beauty/fashion/",
    ],
    "k-beauty": [
        "https://www.allure.com/topic/k-beauty",
        "https://www.byrdie.com/k-beauty-4796838",
        "https://www.refinery29.com/en-us/beauty",
        "https://www.cosmopolitan.com/style-beauty/beauty/",
        "https://www.self.com/beauty",
        "https://www.bustle.com/beauty",
        "https://www.popsugar.com/beauty",
        "https://www.marieclaire.com/beauty/",
        "https://www.instyle.com/beauty",
        "https://www.teenvogue.com/beauty",
    ],
    "k-cafe": [
        "https://sprudge.com/",
        "https://sprudge.com/category/news",
        "https://dailycoffeenews.com/",
        "https://www.perfectdailygrind.com/",
        "https://www.homegrounds.co/",
        "https://europeancoffeetrip.com/",
        "https://www.barista-magazine.com/",
    ],
    "coffee": [
        "https://www.perfectdailygrind.com/",
        "https://sprudge.com/",
        "https://dailycoffeenews.com/",
        "https://www.homegrounds.co/",
        "https://europeancoffeetrip.com/",
        "https://www.barista-magazine.com/",
    ],
    "book": [
        "https://www.theguardian.com/books",
        "https://lithub.com/",
        "https://bookriot.com/",
        "https://electricliterature.com/",
        "https://www.bustle.com/entertainment/books",
        "https://www.popsugar.com/books",
    ],
    "music": [
        "https://pitchfork.com/",
        "https://www.billboard.com/",
        "https://www.nme.com/",
        "https://consequence.net/",
        "https://www.stereogum.com/",
        "https://www.popsugar.com/celebrity/music",
    ],
    "movie": [
        "https://collider.com/",
        "https://screenrant.com/",
        "https://www.slashfilm.com/",
        "https://www.indiewire.com/",
        "https://www.cinemablend.com/",
        "https://www.polygon.com/movies",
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
        "https://www.reuters.com/business/",
        "https://www.investopedia.com/",
        "https://finance.yahoo.com/",
    ],
    "it-tech": [
        "https://www.theverge.com/",
        "https://arstechnica.com/",
        "https://www.wired.com/",
        "https://techcrunch.com/",
        "https://www.engadget.com/",
        "https://9to5mac.com/",
        "https://www.tomsguide.com/",
    ],
    "travel": [
        "https://www.lonelyplanet.com/",
        "https://www.cntraveler.com/",
        "https://www.afar.com/",
        "https://www.travelandleisure.com/",
        "https://www.timeout.com/travel",
    ],
    "health": [
        "https://www.healthline.com/",
        "https://www.medicalnewstoday.com/",
        "https://www.everydayhealth.com/",
        "https://www.prevention.com/",
        "https://www.health.com/",
        "https://www.self.com/wellness",
    ],
    "self-improvement": [
        "https://www.inc.com/",
        "https://www.fastcompany.com/",
        "https://www.entrepreneur.com/",
        "https://www.lifehack.org/",
        "https://www.success.com/",
        "https://www.psychologytoday.com/",
        "https://www.mindbodygreen.com/",
    ],
    "living": [
        "https://www.apartmenttherapy.com/",
        "https://www.bhg.com/",
        "https://www.realsimple.com/",
        "https://www.thespruce.com/",
        "https://www.housebeautiful.com/",
    ],
    "photo": [
        "https://petapixel.com/",
        "https://fstoppers.com/",
        "https://www.digitalcameraworld.com/",
        "https://www.dpreview.com/",
    ],
    "international-affairs": [
        "https://www.bbc.com/news/world",
        "https://www.reuters.com/world/",
        "https://www.theguardian.com/world",
        "https://www.aljazeera.com/",
    ],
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
    
    today = datetime.now()
    idx = today.timetuple().tm_yday % len(topics)
    return topics[idx]


def get_topic_sources(topic: str) -> List[str]: 
    topic_key = topic.lower().replace(" ", "-").replace("_", "-")
    
    if topic_key in TOPIC_SOURCES:
        return TOPIC_SOURCES[topic_key]
    
    for key in TOPIC_SOURCES:
        if topic_key in key or key in topic_key:
            return TOPIC_SOURCES[key]
    
    # 기본 폴백
    return [
        "https://www.bbc.com/news",
        "https://www.theguardian.com/",
        "https://www.reuters.com/",
    ]


def get_topic_keywords(topic: str) -> List[str]:
    """주제 관련 필수 키워드 - 비어있으면 필터링 없음"""
    topic_key = topic.lower().replace(" ", "-").replace("_", "-")
    return TOPIC_KEYWORDS.get(topic_key, [])


def get_topic_exclude_keywords(topic: str) -> List[str]:
    """주제 관련 제외 키워드"""
    topic_key = topic.lower().replace(" ", "-").replace("_", "-")
    return TOPIC_EXCLUDE_KEYWORDS.get(topic_key, [])
