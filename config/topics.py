# -*- coding: utf-8 -*-
"""
주제 로테이션 시스템 + 풍부한 크롤링 소스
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

# 주제별 크롤링 소스 (대폭 확대)
TOPIC_SOURCES:  Dict[str, List[str]] = {
    "k-beauty": [
        "https://www.allure.com/beauty-trends",
        "https://www.byrdie.com/korean-beauty-4766811",
        "https://www.refinery29.com/en-us/k-beauty",
        "https://www.cosmopolitan.com/style-beauty/beauty/",
        "https://www.elle.com/beauty/",
        "https://www.harpersbazaar. com/beauty/",
        "https://www.vogue.com/beauty",
        "https://www.amazon.com/s? k=korean+skincare&ref=nb_sb_noss",
        "https://www.sephora.com/brand/laneige",
        "https://www.yesstyle.com/en/beauty/list. html",
    ],
    "k-cafe": [
        "https://www.timeout.com/seoul/restaurants/best-cafes-in-seoul",
        "https://www.cntraveler.com/gallery/best-coffee-shops-seoul",
        "https://www.tripadvisor.com/Restaurants-g294197-Seoul. html",
        "https://www.lonelyplanet.com/south-korea/seoul",
        "https://www.theinfatuation.com/seoul/guides",
        "https://www.eater.com/",
    ],
    "fashion": [
        "https://www.vogue.com/fashion",
        "https://www.harpersbazaar. com/fashion/",
        "https://hypebeast.com/fashion",
        "https://www.gq.com/style",
        "https://www.highsnobiety.com/fashion/",
        "https://www.ssense.com/en-us/editorial",
        "https://www.complex.com/style",
        "https://www.refinery29.com/en-us/fashion",
        "https://www.whowhatwear.com/",
        "https://www.amazon.com/Best-Sellers-Clothing/zgbs/fashion",
        "https://www.asos.com/us/women/",
        "https://www.zara.com/us/en/woman-new-in-l1180. html",
    ],
    "book":  [
        "https://www.nytimes.com/section/books/review",
        "https://www.theguardian.com/books",
        "https://www.goodreads.com/list/popular_lists",
        "https://lithub.com/",
        "https://bookriot.com/",
        "https://www.tor.com/",
        "https://www.publishersweekly. com/pw/reviews/index. html",
        "https://www.kirkusreviews.com/",
        "https://www.amazon.com/best-sellers-books-Amazon/zgbs/books",
    ],
    "music": [
        "https://pitchfork.com/reviews/albums/",
        "https://www.rollingstone.com/music/music-album-reviews/",
        "https://www.billboard.com/music/",
        "https://www.nme.com/reviews",
        "https://www.stereogum.com/",
        "https://www.spin.com/",
        "https://www.xxlmag.com/",
        "https://www.complex.com/music",
        "https://www.amazon.com/Best-Sellers-CDs-Vinyl/zgbs/music",
    ],
    "movie":  [
        "https://www.rottentomatoes. com/browse/movies_in_theaters/",
        "https://www.imdb.com/chart/moviemeter/",
        "https://www.theverge.com/movies",
        "https://variety.com/v/film/",
        "https://deadline.com/category/film/",
        "https://www.hollywoodreporter. com/movies/movie-reviews/",
        "https://www.indiewire.com/c/film/",
        "https://www.slashfilm.com/",
        "https://www.amazon.com/Best-Sellers-Movies-TV/zgbs/movies-tv",
    ],
    "blockchain": [
        "https://www.coindesk.com/",
        "https://cointelegraph.com/",
        "https://decrypt.co/",
        "https://www.theblock.co/",
        "https://defillama.com/",
        "https://www.coingecko.com/en/news",
        "https://cryptoslate.com/",
        "https://bitcoinmagazine.com/",
        "https://www.binance.com/en/feed",
    ],
    "economy": [
        "https://www.bloomberg.com/markets",
        "https://www.wsj.com/news/economy",
        "https://www.reuters.com/markets/",
        "https://www.ft.com/",
        "https://www.economist.com/",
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
        "https://www.notebookcheck.net/News. 152.0.html",
        "https://www.amazon.com/Best-Sellers-Electronics/zgbs/electronics",
    ],
    "international-affairs": [
        "https://www.bbc.com/news/world",
        "https://www.reuters.com/world/",
        "https://www.aljazeera.com/",
        "https://foreignpolicy.com/",
        "https://www.cfr.org/",
        "https://www.theguardian.com/world",
        "https://www.nytimes.com/section/world",
    ],
    "coffee": [
        "https://www.perfectdailygrind.com/",
        "https://sprudge.com/",
        "https://dailycoffeenews.com/",
        "https://www.baristahustle.com/blog/",
        "https://www.coffeegeek.com/",
        "https://www.amazon.com/Best-Sellers-Grocery-Gourmet-Food-Roasted-Coffee-Beans/zgbs/grocery/2251567011",
    ],
    "photo": [
        "https://petapixel.com/",
        "https://fstoppers.com/",
        "https://www. dpreview.com/news",
        "https://www.imaging-resource.com/news/",
        "https://www.photographyblog.com/",
        "https://www.slrlounge.com/",
        "https://www.digitalcameraworld.com/news",
        "https://www.diyphotography.net/",
        "https://www.amazon.com/Best-Sellers-Camera-Photo/zgbs/photo",
    ],
    "travel": [
        "https://www.lonelyplanet. com/news",
        "https://www.cntraveler.com/",
        "https://www.timeout.com/travel",
        "https://www.tripadvisor.com/",
        "https://www.afar.com/",
        "https://www.nomadicmatt.com/",
        "https://www.theblondeabroad.com/",
        "https://www.travelandleisure.com/",
    ],
    "living": [
        "https://www.housebeautiful.com/",
        "https://www.apartmenttherapy.com/",
        "https://www.architecturaldigest. com/",
        "https://www.designmilk.com/",
        "https://www.dezeen.com/",
        "https://www.dwell.com/",
        "https://www.amazon.com/Best-Sellers-Home-Kitchen/zgbs/home-garden",
    ],
    "health": [
        "https://www.healthline.com/",
        "https://www.webmd.com/",
        "https://www.mayoclinic.org/",
        "https://www.medicalnewstoday.com/",
        "https://www.verywellhealth. com/",
        "https://www.health.com/",
        "https://www.amazon.com/Best-Sellers-Health-Personal-Care/zgbs/hpc",
    ],
    "self-improvement": [
        "https://www.psychologytoday.com/",
        "https://www.mindbodygreen.com/",
        "https://jamesclear.com/articles",
        "https://zenhabits.net/",
        "https://www.success.com/",
        "https://www.lifehack.org/",
        "https://markmanson.net/articles",
        "https://www.amazon.com/Best-Sellers-Self-Help/zgbs/books/4736",
    ]
}

# 제품 검색 도메인 (이 도메인에서는 제품 정보 추출)
PRODUCT_DOMAINS = [
    "amazon.com", "coupang.com", "musinsa.com", "yesstyle.com",
    "sephora.com", "asos.com", "ssense.com", "zara.com"
]

# 지도 API가 필요한 주제들
MAP_REQUIRED_TOPICS = ["k-cafe", "travel", "coffee"]

# 리뷰형 주제 (애드센스 위주)
REVIEW_TOPICS = ["k-beauty", "fashion", "it-tech", "living", "health", "photo", "coffee"]

# 영화/음악 주제 (관련 굿즈 위주)
ENTERTAINMENT_TOPICS = ["movie", "music"]


def get_topics() -> List[str]: 
    """환경변수에서 주제 목록 가져오기"""
    env_topics = os. getenv("MY_SUBJECTS", "")
    if env_topics:
        return [t.strip().lower().replace(" ", "-") for t in env_topics.split(",") if t.strip()]
    return DEFAULT_TOPICS


def get_today_topic() -> str:
    """오늘의 주제 선택"""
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
    """주제에 해당하는 크롤링 소스 URL 목록"""
    topic_key = topic.lower().replace(" ", "-").replace("_", "-")
    
    # 정확한 매칭
    if topic_key in TOPIC_SOURCES: 
        return TOPIC_SOURCES[topic_key]
    
    # 부분 매칭
    for key in TOPIC_SOURCES:
        if topic_key in key or key in topic_key:
            return TOPIC_SOURCES[key]
    
    # 환경변수 CRAWL_WHITELIST
    whitelist = os.getenv("CRAWL_WHITELIST", "")
    if whitelist:
        return [f"https://{d. strip()}" for d in whitelist.split(",") if d.strip()]
    
    return ["https://news.ycombinator.com/", "https://www.reddit.com/"]


def is_product_domain(url: str) -> bool:
    """제품 도메인인지 확인"""
    return any(pd in url. lower() for pd in PRODUCT_DOMAINS)


def is_map_required(topic:  str) -> bool:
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
        "adsense_count": 3 if is_review_topic(topic) else 2,
        "product_focus": "goods" if is_entertainment_topic(topic) else "affiliate"
    }
