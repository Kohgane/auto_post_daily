# -*- coding: utf-8 -*-
"""
주제별 크롤링 소스 - 카페 소스 대폭 확대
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

TOPIC_SOURCES:   Dict[str, List[str]] = {
    "k-cafe": [
        # 카페/커피 전문 사이트
        "https://sprudge.com/",
        "https://sprudge.com/category/news",
        "https://dailycoffeenews.com/",
        "https://dailycoffeenews.com/category/cafe/",
        "https://www.perfectdailygrind.com/",
        "https://www.perfectdailygrind.com/category/cafe/",
        "https://www.homegrounds.co/",
        "https://www.homegrounds.co/best-coffee-shops/",
        
        # 여행/카페 리뷰
        "https://www.timeout.com/seoul/restaurants/best-cafes-in-seoul",
        "https://www.timeout.com/tokyo/restaurants/best-cafes",
        "https://www.cntraveler.com/galleries/best-coffee-shops-in-the-world",
        "https://www.afar.com/magazine/best-coffee-shops",
        
        # 라이프스타일/카페
        "https://www.eater.com/coffee",
        "https://www.bonappetit.com/drinks/coffee",
        "https://www.seriouseats.com/coffee-5117093",
        "https://www.thrillist.com/drink/nation/best-coffee-shops-in-america",
        
        # 한국 카페 관련
        "https://www.koreaherald.com/search/index.php?q=cafe",
        "https://www.koreatimes.co.kr/www2/common/search.asp?keyword=cafe",
    ],
    "coffee": [
        "https://www.perfectdailygrind.com/",
        "https://sprudge.com/",
        "https://dailycoffeenews.com/",
        "https://www.homegrounds.co/",
        "https://www.baristahustle.com/blog/",
        "https://www.coffeereview.com/",
        "https://europeancoffeetrip.com/",
    ],
    "k-beauty": [
        "https://www.allure.com/beauty-trends",
        "https://www.allure.com/story/best-korean-skin-care-products",
        "https://www.cosmopolitan.com/style-beauty/beauty/",
        "https://www.elle.com/beauty/",
        "https://www.vogue.com/beauty",
        "https://www.glamour.com/beauty",
        "https://www.refinery29.com/en-us/beauty",
        "https://www.harpersbazaar.com/beauty/",
        "https://www.instyle.com/beauty",
        "https://www.byrdie.com/",
        "https://www.marieclaire.com/beauty/",
        "https://www.self.com/beauty",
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
        "https://www.cosmopolitan.com/style-beauty/fashion/",
        "https://www.esquire.com/style/",
    ],
    "book": [
        "https://www.nytimes.com/section/books",
        "https://www.theguardian.com/books",
        "https://lithub.com/",
        "https://bookriot.com/",
        "https://www.npr.org/books/",
        "https://www.goodreads.com/news",
        "https://www.bustle.com/entertainment/books",
    ],
    "music": [
        "https://pitchfork.com/",
        "https://www.rollingstone.com/music/",
        "https://www.billboard.com/",
        "https://www.nme.com/",
        "https://consequence.net/",
        "https://www.stereogum.com/",
        "https://www.spin.com/",
    ],
    "movie": [
        "https://www.rottentomatoes.com/",
        "https://variety.com/",
        "https://deadline.com/",
        "https://collider.com/",
        "https://www.hollywoodreporter.com/",
        "https://www.indiewire.com/",
        "https://screenrant.com/",
    ],
    "blockchain": [
        "https://www.coindesk.com/",
        "https://cointelegraph.com/",
        "https://decrypt.co/",
        "https://cryptoslate.com/",
        "https://bitcoinmagazine.com/",
        "https://www.theblock.co/",
    ],
    "economy": [
        "https://www.cnbc.com/",
        "https://www.marketwatch.com/",
        "https://finance.yahoo.com/",
        "https://www.investopedia.com/",
        "https://www.reuters.com/business/",
    ],
    "it-tech": [
        "https://www.theverge.com/",
        "https://arstechnica.com/",
        "https://www.wired.com/",
        "https://techcrunch.com/",
        "https://www.cnet.com/",
        "https://www.engadget.com/",
        "https://9to5mac.com/",
        "https://www.tomsguide.com/",
        "https://www.zdnet.com/",
    ],
    "international-affairs":  [
        "https://www.bbc.com/news/world",
        "https://www.reuters.com/world/",
        "https://www.aljazeera.com/",
        "https://www.theguardian.com/world",
        "https://www.npr.org/sections/world/",
        "https://foreignpolicy.com/",
    ],
    "photo": [
        "https://petapixel.com/",
        "https://fstoppers.com/",
        "https://www.digitalcameraworld.com/",
        "https://www.dpreview.com/",
        "https://www.photographyblog.com/",
    ],
    "travel": [
        "https://www.lonelyplanet.com/",
        "https://www.cntraveler.com/",
        "https://www.afar.com/",
        "https://www.travelandleisure.com/",
        "https://www.timeout.com/travel",
    ],
    "living": [
        "https://www.housebeautiful.com/",
        "https://www.apartmenttherapy.com/",
        "https://www.architecturaldigest.com/",
        "https://www.bhg.com/",
        "https://www.realsimple.com/",
    ],
    "health": [
        "https://www.healthline.com/",
        "https://www.webmd.com/",
        "https://www.medicalnewstoday.com/",
        "https://www.everydayhealth.com/",
        "https://www.prevention.com/",
        "https://www.health.com/",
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
        "https://www.psychologytoday.com/",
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
