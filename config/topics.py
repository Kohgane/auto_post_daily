# -*- coding: utf-8 -*-
"""
주제별 크롤링 소스 - 주제 관련 키워드 필터링 강화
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

# 주제별 필수 키워드 (이 키워드가 포함된 기사만 수집)
TOPIC_KEYWORDS:  Dict[str, List[str]] = {
    "k-cafe": ["cafe", "coffee", "카페", "커피", "latte", "espresso", "barista", 
               "roast", "brew", "bean", "드립", "라떼", "에스프레소", "원두", "로스팅"],
    "coffee": ["coffee", "cafe", "espresso", "latte", "brew", "roast", "bean",
               "커피", "카페", "에스프레소", "라떼", "원두", "로스팅", "바리스타"],
    "k-beauty": ["beauty", "skincare", "makeup", "cosmetic", "serum", "cream",
                 "korean beauty", "k-beauty", "화장품", "스킨케어", "뷰티"],
    "fashion":  ["fashion", "style", "clothing", "wear", "outfit", "trend",
                "designer", "패션", "스타일", "옷", "의류"],
    "book":  ["book", "read", "author", "novel", "literature", "publish",
             "책", "독서", "작가", "소설", "문학"],
    "music":  ["music", "song", "album", "artist", "concert", "band",
              "음악", "노래", "앨범", "아티스트", "콘서트"],
    "movie": ["movie", "film", "cinema", "actor", "director", "box office",
              "영화", "필름", "시네마", "배우", "감독"],
    "blockchain": ["blockchain", "crypto", "bitcoin", "ethereum", "defi", "nft",
                   "블록체인", "암호화폐", "비트코인", "이더리움"],
    "economy":  ["economy", "market", "stock", "invest", "finance", "business",
                "경제", "시장", "주식", "투자", "금융"],
    "it-tech": ["tech", "technology", "software", "hardware", "ai", "app",
                "기술", "테크", "소프트웨어", "하드웨어", "앱"],
    "travel": ["travel", "trip", "destination", "hotel", "flight", "vacation",
               "여행", "트립", "호텔", "관광"],
    "health": ["health", "fitness", "wellness", "exercise", "nutrition", "diet",
               "건강", "피트니스", "운동", "영양"],
    "self-improvement": ["self-improvement", "productivity", "success", "leadership",
                         "motivation", "habit", "growth", "mindset",
                         "자기계발", "생산성", "성공", "리더십", "동기부여"],
}

# 주제별 제외 키워드 (이 키워드가 포함된 기사 제외)
TOPIC_EXCLUDE_KEYWORDS: Dict[str, List[str]] = {
    "k-cafe": ["horoscope", "zodiac", "astrology", "fortune", "운세", "별자리",
               "politics", "정치", "war", "전쟁", "crime", "범죄"],
    "coffee":  ["horoscope", "zodiac", "politics", "운세", "정치"],
    "k-beauty": ["politics", "war", "crime", "정치", "전쟁", "범죄"],
}

TOPIC_SOURCES:  Dict[str, List[str]] = {
    "k-cafe": [
        "https://sprudge.com/",
        "https://sprudge.com/category/news",
        "https://dailycoffeenews.com/",
        "https://dailycoffeenews.com/category/cafe/",
        "https://www.perfectdailygrind.com/",
        "https://www.perfectdailygrind.com/category/cafe/",
        "https://www.homegrounds.co/",
        "https://www.baristahustle.com/blog/",
        "https://europeancoffeetrip.com/",
        "https://www.bonappetit.com/drinks/coffee",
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
        "https://www.byrdie.com/",
        "https://www.refinery29.com/en-us/beauty",
    ],
    "fashion": [
        "https://www.vogue.com/fashion",
        "https://www.harpersbazaar.com/fashion/",
        "https://hypebeast.com/fashion",
        "https://www.gq.com/style",
        "https://www.elle.com/fashion/",
    ],
    "book": [
        "https://www.nytimes.com/section/books",
        "https://www.theguardian.com/books",
        "https://lithub.com/",
        "https://bookriot.com/",
    ],
    "music": [
        "https://pitchfork.com/",
        "https://www.rollingstone.com/music/",
        "https://www.billboard.com/",
        "https://www.nme.com/",
    ],
    "movie": [
        "https://variety.com/",
        "https://deadline.com/",
        "https://collider.com/",
        "https://www.hollywoodreporter.com/",
    ],
    "blockchain": [
        "https://www.coindesk.com/",
        "https://cointelegraph.com/",
        "https://decrypt.co/",
    ],
    "economy": [
        "https://www.cnbc.com/",
        "https://www.marketwatch.com/",
        "https://www.reuters.com/business/",
    ],
    "it-tech": [
        "https://www.theverge.com/",
        "https://arstechnica.com/",
        "https://www.wired.com/",
        "https://techcrunch.com/",
    ],
    "travel": [
        "https://www.lonelyplanet.com/",
        "https://www.cntraveler.com/",
        "https://www.afar.com/",
    ],
    "health": [
        "https://www.healthline.com/",
        "https://www.webmd.com/",
        "https://www.medicalnewstoday.com/",
    ],
    "self-improvement": [
        "https://www.inc.com/",
        "https://www.fastcompany.com/",
        "https://www.entrepreneur.com/",
        "https://hbr.org/",
    ],
    "living": [
        "https://www.apartmenttherapy. com/",
        "https://www.architecturaldigest. com/",
    ],
    "photo": [
        "https://petapixel.com/",
        "https://fstoppers.com/",
    ],
    "international-affairs": [
        "https://www.bbc.com/news/world",
        "https://www.reuters.com/world/",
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
    
    return ["https://www.bbc.com/news"]


def get_topic_keywords(topic: str) -> List[str]: 
    """주제 관련 필수 키워드 반환"""
    topic_key = topic.lower().replace(" ", "-").replace("_", "-")
    return TOPIC_KEYWORDS.get(topic_key, [])


def get_topic_exclude_keywords(topic: str) -> List[str]:
    """주제 관련 제외 키워드 반환"""
    topic_key = topic.lower().replace(" ", "-").replace("_", "-")
    return TOPIC_EXCLUDE_KEYWORDS.get(topic_key, [])
