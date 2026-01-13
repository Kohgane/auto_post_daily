# -*- coding: utf-8 -*-
"""
주제 로테이션 시스템 + 크롤링 소스 (공백 제거됨)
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

TOPIC_SOURCES:  Dict[str, List[str]] = {
    "k-beauty": [
        "https://www.allure.com/beauty-trends",
        "https://www.byrdie.com/korean-beauty-4766811",
        "https://www.refinery29.com/en-us/k-beauty",
        "https://www.cosmopolitan.com/style-beauty/beauty/",
        "https://www.elle.com/beauty/",
        "https://www.vogue.com/beauty",
        "https://www.glamour.com/beauty",
    ],
    "k-cafe": [
        "https://www.timeout.com/seoul/restaurants/best-cafes-in-seoul",
        "https://www.cntraveler.com/gallery/best-coffee-shops-seoul",
        "https://www.eater.com/",
    ],
    "fashion": [
        "https://www.vogue.com/fashion",
        "https://www.harpersbazaar.com/fashion/",
        "https://hypebeast.com/fashion",
        "https://www.gq.com/style",
        "https://www.highsnobiety.com/fashion/",
        "https://www.complex.com/style",
        "https://www.refinery29.com/en-us/fashion",
        "https://www.whowhatwear.com/",
        "https://www.elle.com/fashion/",
    ],
    "book": [
        "https://www.nytimes.com/section/books/review",
        "https://www.theguardian.com/books",
        "https://lithub.com/",
        "https://bookriot.com/",
        "https://www.bookpage.com/",
    ],
    "music": [
        "https://pitchfork.com/reviews/albums/",
        "https://www.rollingstone.com/music/music-album-reviews/",
        "https://www.billboard.com/music/",
        "https://www.nme.com/reviews",
        "https://www.stereogum.com/",
        "https://www.complex.com/music",
        "https://www.spin.com/",
    ],
    "movie": [
        "https://www.rottentomatoes. com/browse/movies_in_theaters/",
        "https://www.imdb.com/chart/moviemeter/",
        "https://www.theverge.com/movies",
        "https://variety.com/v/film/",
        "https://deadline.com/category/film/",
        "https://www.indiewire.com/c/film/",
        "https://www.hollywoodreporter. com/movies/",
    ],
    "blockchain": [
        "https://www.coindesk.com/",
        "https://cointelegraph.com/",
        "https://decrypt.co/",
        "https://www.theblock.co/",
        "https://cryptoslate.com/",
        "https://bitcoinmagazine.com/",
    ],
    "economy": [
        "https://www.bloomberg.com/markets",
        "https://www.reuters.com/markets/",
        "https://www.cnbc.com/economy/",
        "https://www.marketwatch.com/",
        "https://finance.yahoo.com/",
    ],
    "it-tech": [
        "https://www.theverge.com/tech",
        "https://arstechnica.com/gadgets/",
        "https://www.wired.com/category/gear/",
        "https://techcrunch.com/",
        "https://www.tomshardware.com/news",
        "https://www.cnet.com/tech/",
        "https://www.engadget.com/",
        "https://9to5mac.com/",
        "https://www.androidauthority.com/",
        "https://www.gsmarena.com/news. php3",
    ],
    "international-affairs":  [
        "https://www.bbc.com/news/world",
        "https://www.reuters.com/world/",
        "https://www.aljazeera.com/",
        "https://foreignpolicy.com/",
        "https://www.theguardian.com/world",
    ],
    "coffee": [
        "https://www.perfectdailygrind.com/",
        "https://sprudge.com/",
        "https://dailycoffeenews.com/",
        "https://www.homegrounds.co/",
    ],
    "photo": [
        "https://petapixel.com/",
        "https://fstoppers.com/",
        "https://www.digitalcameraworld.com/news",
        "https://www.photographyblog.com/",
        "https://www.slrlounge.com/",
        "https://www.imaging-resource.com/",
    ],
    "travel": [
        "https://www.lonelyplanet. com/news",
        "https://www.cntraveler.com/",
        "https://www.timeout.com/travel",
        "https://www.afar.com/",
        "https://www.travelandleisure.com/",
        "https://www.nationalgeographic.com/travel/",
    ],
    "living": [
        "https://www.housebeautiful.com/",
        "https://www.apartmenttherapy. com/",
        "https://www.architecturaldigest. com/",
        "https://www.designmilk.com/",
        "https://www.dwell.com/",
        "https://www.bhg.com/",
        "https://www.elledecor.com/",
    ],
    "health": [
        "https://www.healthline.com/",
        "https://www.webmd.com/",
        "https://www.medicalnewstoday.com/",
        "https://www.verywellhealth.com/",
        "https://www.health.com/",
        "https://www.everydayhealth. com/",
    ],
    "self-improvement": [
        "https://www.psychologytoday.com/",
        "https://www.mindbodygreen.com/",
        "https://jamesclear.com/articles",
        "https://zenhabits.net/",
        "https://www.success.com/",
        "https://www.inc.com/",
    ]
}

PRODUCT_DOMAINS = [
    "amazon.com", "coupang.com", "musinsa.com", "yesstyle.com",
    "sephora.com", "asos.com", "ssense.com", "zara.com"
]

MAP_REQUIRED_TOPICS = ["k-cafe", "travel", "coffee"]
REVIEW_TOPICS = ["k-beauty", "fashion", "it-tech", "living", "health", "photo", "coffee"]
ENTERTAINMENT_TOPICS = ["movie", "music"]


def get_topics() -> List[str]:
    env_topics = os. getenv("MY_SUBJECTS", "")
    if env_topics:
        return [t.strip().lower().replace(" ", "-") for t in env_topics.split(",") if t.strip()]
    return DEFAULT_TOPICS


def get_today_topic() -> str:
    topics = get_topics()
    env_topic = os. getenv("CATEGORY", "").strip()
    if env_topic and env_topic != "auto":
        return env_topic
    
    seed_mode = os.getenv("DIVERSITY_SEED_MODE", "day")
    today = datetime.now()
    
    if seed_mode == "day":
        idx = today.timetuple().tm_yday % len(topics)
    elif seed_mode == "hour":
        hour_seed = today.year * 10000 + today. month * 100 + today.day + today.hour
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
        return [f"https://{d. strip()}" for d in whitelist.split(",") if d.strip()]
    
    return ["https://news.ycombinator.com/"]


def is_product_domain(url: str) -> bool:
    return any(pd in url. lower() for pd in PRODUCT_DOMAINS)


def is_map_required(topic: str) -> bool:
    return topic. lower().replace(" ", "-") in MAP_REQUIRED_TOPICS


def is_review_topic(topic: str) -> bool:
    return topic.lower().replace(" ", "-") in REVIEW_TOPICS


def is_entertainment_topic(topic: str) -> bool:
    return topic.lower().replace(" ", "-") in ENTERTAINMENT_TOPICS


def get_topic_metadata(topic: str) -> Dict:
    return {
        "topic": topic,
        "sources": get_topic_sources(topic),
        "requires_map": is_map_required(topic),
        "is_review": is_review_topic(topic),
        "is_entertainment": is_entertainment_topic(topic),
    }
