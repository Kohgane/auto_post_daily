# -*- coding: utf-8 -*-
"""
주제별 크롤링 소스 - 실제 기사 페이지 직접 링크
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

TOPIC_KEYWORDS: Dict[str, List[str]] = {
    "k-cafe": ["cafe", "coffee", "카페", "커피", "latte", "espresso", "barista"],
    "coffee": ["coffee", "cafe", "espresso", "latte", "brew", "roast"],
}

TOPIC_EXCLUDE_KEYWORDS: Dict[str, List[str]] = {
    "k-cafe": ["horoscope", "zodiac", "운세"],
    "coffee": ["horoscope", "zodiac", "운세"],
}

# 주제별 크롤링 소스 - 카테고리/섹션 페이지 (여기서 기사 링크 추출)
TOPIC_SOURCES:  Dict[str, List[str]] = {
    "fashion": [
        "https://www.whowhatwear.com/fashion/trends",
        "https://www.whowhatwear.com/fashion/celebrity-style",
        "https://www.refinery29.com/en-us/fashion/trends",
        "https://fashionista.com/tag/trends",
        "https://www.thecut.com/tags/fashion-trends/",
        "https://www.instyle.com/fashion/clothing",
        "https://www.popsugar.com/fashion/Fashion-Trends",
        "https://www.bustle.com/style",
        "https://www.marieclaire.com/fashion/street-style/",
        "https://hypebeast.com/fashion",
        "https://www.highsnobiety.com/tag/fashion/",
        "https://www.complex.com/style",
    ],
    "k-beauty": [
        "https://www.allure.com/topic/k-beauty",
        "https://www.byrdie.com/korean-beauty-4796838",
        "https://www.refinery29.com/en-us/korean-beauty",
        "https://www.cosmopolitan.com/style-beauty/beauty/g28567942/best-korean-skincare-products/",
        "https://www.self.com/gallery/best-korean-skin-care-products",
        "https://www.popsugar.com/beauty/Best-Korean-Beauty-Products-44504953",
        "https://www.bustle.com/style/beauty",
        "https://www.teenvogue.com/topic/k-beauty",
    ],
    "k-cafe": [
        "https://sprudge.com/category/news",
        "https://dailycoffeenews.com/category/retail/",
        "https://www.perfectdailygrind.com/category/cafe/",
        "https://europeancoffeetrip.com/category/coffee-guides/",
        "https://www.homegrounds.co/coffee-blog/",
    ],
    "coffee": [
        "https://www.perfectdailygrind.com/category/brewing/",
        "https://sprudge.com/category/news",
        "https://dailycoffeenews.com/",
        "https://www.homegrounds.co/coffee-blog/",
        "https://europeancoffeetrip.com/",
    ],
    "book": [
        "https://www.theguardian.com/books/fiction",
        "https://lithub.com/category/literary-criticism/",
        "https://bookriot.com/category/book-recommendations/",
        "https://electricliterature.com/",
        "https://www.bustle.com/entertainment/books",
    ],
    "music":  [
        "https://pitchfork.com/reviews/albums/",
        "https://www.billboard.com/music/music-news/",
        "https://www.nme.com/news/music",
        "https://consequence.net/music/",
        "https://www.stereogum.com/category/music/",
    ],
    "movie": [
        "https://collider.com/movie-news/",
        "https://screenrant.com/movie-news/",
        "https://www.slashfilm.com/movies/",
        "https://www.indiewire.com/c/film/",
        "https://www.cinemablend.com/movies/",
    ],
    "blockchain":  [
        "https://www.coindesk.com/tag/bitcoin/",
        "https://cointelegraph.com/tags/bitcoin",
        "https://decrypt.co/news",
        "https://cryptoslate.com/news/",
    ],
    "economy": [
        "https://www.cnbc.com/markets/",
        "https://www.marketwatch.com/latest-news",
        "https://www.reuters.com/markets/",
        "https://finance.yahoo.com/topic/stock-market-news/",
    ],
    "it-tech": [
        "https://www.theverge.com/tech",
        "https://arstechnica.com/gadgets/",
        "https://www.wired.com/category/gear/",
        "https://techcrunch.com/category/startups/",
        "https://www.engadget.com/news/",
    ],
    "travel": [
        "https://www.lonelyplanet.com/articles",
        "https://www.cntraveler.com/topics/travel-tips",
        "https://www.afar.com/magazine",
        "https://www.travelandleisure.com/travel-tips",
    ],
    "health": [
        "https://www.healthline.com/health-news",
        "https://www.medicalnewstoday.com/news",
        "https://www.everydayhealth.com/news/",
        "https://www.prevention.com/health/",
    ],
    "self-improvement": [
        "https://www.inc.com/productivity",
        "https://www.fastcompany.com/section/productivity",
        "https://www.entrepreneur.com/topic/productivity",
        "https://www.lifehack.org/productivity",
        "https://www.psychologytoday.com/us/basics/motivation",
    ],
    "living": [
        "https://www.apartmenttherapy.com/design",
        "https://www.thespruce.com/home-design-4127877",
        "https://www.bhg.com/decorating/",
    ],
    "photo": [
        "https://petapixel.com/category/news/",
        "https://fstoppers.com/originals",
        "https://www.digitalcameraworld.com/news",
    ],
    "international-affairs": [
        "https://www.bbc.com/news/world",
        "https://www.reuters.com/world/",
        "https://www.theguardian.com/world",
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
    
    return ["https://www.bbc.com/news", "https://www.theguardian.com/"]


def get_topic_keywords(topic: str) -> List[str]:
    topic_key = topic.lower().replace(" ", "-").replace("_", "-")
    return TOPIC_KEYWORDS.get(topic_key, [])


def get_topic_exclude_keywords(topic: str) -> List[str]:
    topic_key = topic.lower().replace(" ", "-").replace("_", "-")
    return TOPIC_EXCLUDE_KEYWORDS.get(topic_key, [])
