# -*- coding: utf-8 -*-
"""
주제별 크롤링 소스 - 패션 세분화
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

# 주제별 서브 카테고리 (외부링크 키워드 결정에 사용)
TOPIC_SUBCATEGORIES:  Dict[str, Dict[str, List[str]]] = {
    "fashion": {
        "shoes": ["shoe", "sneaker", "boot", "heel", "sandal", "loafer", "slipper", "footwear", "신발", "스니커즈", "부츠", "힐"],
        "bags": ["bag", "handbag", "tote", "clutch", "backpack", "purse", "가방", "백", "토트", "클러치"],
        "perfume": ["perfume", "fragrance", "scent", "cologne", "향수", "퍼퓸", "프래그런스"],
        "watches": ["watch", "timepiece", "시계", "워치"],
        "jewelry": ["jewelry", "necklace", "ring", "earring", "bracelet", "주얼리", "목걸이", "반지", "귀걸이"],
        "menswear": ["menswear", "men's", "mens", "male", "남성", "남자", "맨즈"],
        "womenswear": ["womenswear", "women's", "womens", "female", "여성", "여자", "우먼즈"],
        "tops": ["top", "shirt", "blouse", "sweater", "jacket", "coat", "hoodie", "상의", "셔츠", "자켓", "코트"],
        "bottoms": ["bottom", "pants", "jeans", "skirt", "shorts", "trousers", "하의", "팬츠", "진", "스커트"],
        "luxury": ["luxury", "designer", "gucci", "louis vuitton", "chanel", "prada", "hermes", "럭셔리", "명품"],
        "streetwear": ["streetwear", "street", "urban", "casual", "스트릿", "캐주얼"],
        "minimalist": ["minimalist", "minimal", "simple", "basic", "미니멀", "베이직"],
    },
    "k-beauty": {
        "skincare": ["skincare", "serum", "cream", "moisturizer", "cleanser", "스킨케어", "세럼", "크림"],
        "makeup":  ["makeup", "lipstick", "foundation", "mascara", "eyeshadow", "메이크업", "립스틱"],
        "sunscreen": ["sunscreen", "spf", "sun protection", "선크림", "자외선"],
    },
}

# 서브카테고리별 한글 키워드 (쿠팡 검색용)
SUBCATEGORY_KOREAN:  Dict[str, str] = {
    "shoes": "신발",
    "bags":  "가방",
    "perfume":  "향수",
    "watches": "시계",
    "jewelry": "주얼리 액세서리",
    "menswear": "남성 패션",
    "womenswear":  "여성 패션",
    "tops": "상의",
    "bottoms": "하의",
    "luxury": "명품",
    "streetwear": "스트릿 패션",
    "minimalist": "미니멀 패션",
    "skincare": "스킨케어",
    "makeup": "메이크업",
    "sunscreen": "선크림",
}

TOPIC_KEYWORDS:  Dict[str, List[str]] = {
    "k-cafe": ["cafe", "coffee", "latte", "espresso", "barista"],
    "coffee": ["coffee", "cafe", "espresso", "latte", "brew"],
}

TOPIC_EXCLUDE_KEYWORDS: Dict[str, List[str]] = {
    "k-cafe": ["horoscope", "zodiac", "운세"],
    "coffee":  ["horoscope", "zodiac", "운세"],
}

TOPIC_SOURCES: Dict[str, List[str]] = {
    "fashion": [
        # 종합
        "https://www.whowhatwear.com/fashion/trends",
        "https://www.refinery29.com/en-us/fashion",
        "https://fashionista.com/",
        "https://www.thecut.com/fashion/",
        "https://hypebeast.com/fashion",
        # 신발
        "https://www.highsnobiety.com/tag/sneakers/",
        "https://sneakernews.com/",
        "https://hypebeast.com/footwear",
        # 향수
        "https://www.fragrantica.com/news/",
        "https://www.basenotes.net/news/",
        "https://www.refinery29.com/en-us/fragrance",
        # 남성
        "https://www.gq.com/style",
        "https://www.esquire.com/style/",
        "https://www.fashionbeans.com/",
        # 여성
        "https://www.whowhatwear.com/",
        "https://www.marieclaire.com/fashion/",
        "https://www.instyle.com/fashion",
        # 럭셔리
        "https://www.highsnobiety.com/tag/luxury/",
        "https://www.purseblog.com/",
        # 스트릿
        "https://www.complex.com/style",
        "https://www.highsnobiety.com/tag/streetwear/",
    ],
    "k-beauty": [
        "https://www.allure.com/topic/k-beauty",
        "https://www.byrdie.com/korean-beauty-4796838",
        "https://www.refinery29.com/en-us/korean-beauty",
        "https://www.self.com/gallery/best-korean-skin-care-products",
        "https://www.popsugar.com/beauty",
        "https://www.bustle.com/style/beauty",
    ],
    "k-cafe": [
        "https://sprudge.com/category/news",
        "https://dailycoffeenews.com/",
        "https://www.perfectdailygrind.com/",
        "https://europeancoffeetrip.com/",
    ],
    "coffee": [
        "https://www.perfectdailygrind.com/",
        "https://sprudge.com/",
        "https://dailycoffeenews.com/",
        "https://www.homegrounds.co/",
    ],
    "book": [
        "https://www.theguardian.com/books",
        "https://lithub.com/",
        "https://bookriot.com/",
        "https://www.bustle.com/entertainment/books",
    ],
    "music":  [
        "https://pitchfork.com/reviews/albums/",
        "https://www.billboard.com/music/",
        "https://www.nme.com/news/music",
        "https://consequence.net/music/",
    ],
    "movie": [
        "https://collider.com/movie-news/",
        "https://screenrant.com/movie-news/",
        "https://www.slashfilm.com/",
        "https://www.indiewire.com/c/film/",
    ],
    "blockchain": [
        "https://www.coindesk.com/",
        "https://cointelegraph.com/",
        "https://decrypt.co/news",
    ],
    "economy": [
        "https://www.cnbc.com/markets/",
        "https://www.marketwatch.com/",
        "https://www.reuters.com/markets/",
    ],
    "it-tech": [
        "https://www.theverge.com/tech",
        "https://arstechnica.com/",
        "https://www.wired.com/",
        "https://techcrunch.com/",
    ],
    "travel": [
        "https://www.lonelyplanet.com/articles",
        "https://www.cntraveler.com/",
        "https://www.afar.com/magazine",
    ],
    "health": [
        "https://www.healthline.com/health-news",
        "https://www.medicalnewstoday.com/news",
        "https://www.prevention.com/health/",
    ],
    "self-improvement": [
        "https://www.inc.com/productivity",
        "https://www.fastcompany.com/",
        "https://www.entrepreneur.com/",
        "https://www.lifehack.org/",
    ],
    "living": [
        "https://www.apartmenttherapy.com/",
        "https://www.thespruce.com/",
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
    return ["https://www.bbc.com/news"]


def get_topic_keywords(topic: str) -> List[str]:
    topic_key = topic.lower().replace(" ", "-")
    return TOPIC_KEYWORDS.get(topic_key, [])


def get_topic_exclude_keywords(topic: str) -> List[str]:
    topic_key = topic.lower().replace(" ", "-")
    return TOPIC_EXCLUDE_KEYWORDS.get(topic_key, [])


def get_subcategories(topic:  str) -> Dict[str, List[str]]:
    """주제의 서브카테고리 반환"""
    topic_key = topic.lower().replace(" ", "-")
    return TOPIC_SUBCATEGORIES.get(topic_key, {})


def detect_subcategory(topic: str, text: str) -> str:
    """텍스트에서 서브카테고리 감지"""
    subcats = get_subcategories(topic)
    if not subcats:
        return ""
    
    text_lower = text.lower()
    best_match = ""
    best_count = 0
    
    for subcat, keywords in subcats.items():
        count = sum(1 for kw in keywords if kw.lower() in text_lower)
        if count > best_count:
            best_count = count
            best_match = subcat
    
    return best_match


def get_subcategory_korean(subcategory: str) -> str:
    """서브카테고리의 한글 키워드 반환"""
    return SUBCATEGORY_KOREAN.get(subcategory, "")
