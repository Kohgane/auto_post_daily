# -*- coding: utf-8 -*-
"""
주제별 크롤링 소스 - 브랜드 자동 감지 + 상세 제품군
"""
import os
import re
import hashlib
from datetime import datetime
from typing import List, Dict, Tuple
from collections import Counter

DEFAULT_TOPICS = [
    "k-beauty", "k-cafe", "fashion", "book", "music", "movie",
    "blockchain", "economy", "it-tech", "international-affairs",
    "coffee", "photo", "travel", "living", "health", "self-improvement"
]

# 패션 브랜드 DB (브랜드명: 한글명)
FASHION_BRANDS: Dict[str, str] = {
    # 럭셔리
    "gucci": "구찌",
    "louis vuitton": "루이비통",
    "lv": "루이비통",
    "chanel": "샤넬",
    "prada": "프라다",
    "hermes": "에르메스",
    "hermès": "에르메스",
    "dior": "디올",
    "bottega veneta": "보테가베네타",
    "bottega":  "보테가베네타",
    "balenciaga": "발렌시아가",
    "saint laurent": "생로랑",
    "ysl": "생로랑",
    "celine": "셀린느",
    "céline": "셀린느",
    "fendi": "펜디",
    "burberry": "버버리",
    "versace": "베르사체",
    "valentino": "발렌티노",
    "givenchy": "지방시",
    "moncler": "몽클레어",
    "S.T.DUPONT" : "에스티듀퐁"
    "loewe": "로에베",
    # 컨템포러리/디자이너
    "ralph lauren": "랄프로렌",
    "polo ralph lauren": "폴로 랄프로렌",
    "tommy hilfiger": "타미힐피거",
    "calvin klein": "캘빈클라인",
    "ck":  "캘빈클라인",
    "michael kors": "마이클코어스",
    "coach": "코치",
    "marc jacobs": "마크제이콥스",
    "kate spade": "케이트스페이드",
    "tory burch": "토리버치",
    "theory": "띠어리",
    "acne studios": "아크네 스튜디오",
    "apc": "아페쎄",
    "a.p.c. ": "아페쎄",
    "isabel marant": "이자벨마랑",
    "ami paris": "아미 파리",
    "ami":  "아미",
    "jacquemus": "자크뮈스",
    "ganni": "가니",
    "sandro":  "산드로",
    "maje": "마쥬",
    # 스포츠/애슬레저
    "nike": "나이키",
    "adidas": "아디다스",
    "puma": "푸마",
    "reebok": "리복",
    "new balance": "뉴발란스",
    "asics": "아식스",
    "under armour": "언더아머",
    "lululemon": "룰루레몬",
    "alo yoga": "알로요가",
    "alo": "알로요가",
    "athleta": "애슬레타",
    "fabletics": "패블레틱스",
    "gymshark": "짐샤크",
    "outdoor voices": "아웃도어보이스",
    # 스트릿/캐주얼
    "supreme": "슈프림",
    "off-white": "오프화이트",
    "off white": "오프화이트",
    "stussy": "스투시",
    "stüssy": "스투시",
    "bape": "베이프",
    "a bathing ape": "베이프",
    "palace": "팔라스",
    "fear of god": "피어오브갓",
    "fog":  "피어오브갓",
    "essentials": "에센셜즈",
    "carhartt": "칼하트",
    "dickies": "디키즈",
    "champion": "챔피언",
    "thrasher": "트래셔",
    # SPA/패스트패션
    "zara": "자라",
    "h&m": "에이치앤엠",
    "uniqlo": "유니클로",
    "cos": "코스",
    "mango": "망고",
    "massimo dutti": "마시모두띠",
    "& other stories": "앤아더스토리즈",
    "arket": "아르켓",
    # 신발
    "converse": "컨버스",
    "vans": "반스",
    "dr.  martens": "닥터마틴",
    "doc martens": "닥터마틴",
    "birkenstock": "버켄스탁",
    "crocs": "크록스",
    "ugg": "어그",
    "timberland": "팀버랜드",
    "clarks": "클락스",
    "cole haan": "콜한",
    "stuart weitzman": "스튜어트 와이츠먼",
    "jimmy choo": "지미추",
    "manolo blahnik":  "마놀로 블라닉",
    "christian louboutin":  "크리스찬 루부탱",
    "louboutin": "루부탱",
    "golden goose": "골든구스",
    "common projects": "커먼 프로젝츠",
    # 아이웨어/액세서리
    "ray-ban": "레이밴",
    "rayban": "레이밴",
    "oakley": "오클리",
    "gentle monster": "젠틀몬스터",
    "oliver peoples": "올리버피플스",
    # 시계
    "rolex":  "롤렉스",
    "omega": "오메가",
    "cartier": "까르띠에",
    "tag heuer": "태그호이어",
    "iwc": "아이더블유씨",
    "patek philippe": "파텍필립",
    "apple watch": "애플워치",
    "garmin": "가민",
    "fitbit": "핏빗",
    # 주얼리
    "tiffany": "티파니",
    "tiffany & co": "티파니",
    "pandora": "판도라",
    "swarovski": "스와로브스키",
    "bulgari": "불가리",
    "bvlgari":  "불가리",
    "van cleef": "반클리프",
    "van cleef & arpels": "반클리프 아펠",
    # 향수
    "jo malone": "조말론",
    "diptyque": "딥티크",
    "le labo": "르라보",
    "byredo": "바이레도",
    "tom ford": "톰포드",
    "ysl beauty": "입생로랑 뷰티",
    "chanel beauty": "샤넬 뷰티",
    "Memo Paris" : "메모파리",
}

# 상세 제품군 (카테고리:  [(키워드들), 한글명, 성별])
DETAILED_PRODUCTS: Dict[str, List[Tuple[List[str], str, str]]] = {
    "fashion": [
        # 신발 - 성별/스타일별
        (["men's sneakers", "mens sneakers", "male sneakers"], "남성 스니커즈", "men"),
        (["women's sneakers", "womens sneakers", "female sneakers"], "여성 스니커즈", "women"),
        (["running shoes", "running sneakers"], "러닝화", "unisex"),
        (["basketball shoes"], "농구화", "unisex"),
        (["men's boots", "mens boots"], "남성 부츠", "men"),
        (["women's boots", "womens boots", "ankle boots"], "여성 부츠", "women"),
        (["heels", "high heels", "pumps", "stilettos"], "여성 힐", "women"),
        (["loafers", "penny loafers"], "로퍼", "unisex"),
        (["sandals", "slides"], "샌들", "unisex"),
        (["men's dress shoes", "oxford shoes", "derby shoes"], "남성 구두", "men"),
        # 상의
        (["men's t-shirt", "mens tee", "male tee"], "남성 티셔츠", "men"),
        (["women's t-shirt", "womens tee", "female tee"], "여성 티셔츠", "women"),
        (["men's shirt", "dress shirt", "button-down"], "남성 셔츠", "men"),
        (["women's blouse", "blouse"], "여성 블라우스", "women"),
        (["men's sweater", "mens sweater", "men's knitwear"], "남성 스웨터", "men"),
        (["women's sweater", "womens sweater", "cardigan"], "여성 니트", "women"),
        (["hoodie", "hoodies", "sweatshirt"], "후디/맨투맨", "unisex"),
        (["men's jacket", "mens jacket", "bomber jacket"], "남성 자켓", "men"),
        (["women's jacket", "womens jacket", "blazer"], "여성 자켓", "women"),
        (["men's coat", "overcoat", "trench coat men"], "남성 코트", "men"),
        (["women's coat", "womens coat", "trench coat women"], "여성 코트", "women"),
        (["puffer jacket", "down jacket", "padded jacket"], "패딩/다운", "unisex"),
        # 하의
        (["men's jeans", "mens jeans", "selvedge denim"], "남성 청바지", "men"),
        (["women's jeans", "womens jeans", "mom jeans", "skinny jeans"], "여성 청바지", "women"),
        (["men's pants", "mens trousers", "chinos"], "남성 팬츠", "men"),
        (["women's pants", "womens trousers", "wide leg pants"], "여성 팬츠", "women"),
        (["leggings", "yoga pants", "workout leggings"], "레깅스", "women"),
        (["shorts"], "반바지", "unisex"),
        (["skirt", "mini skirt", "midi skirt", "maxi skirt"], "스커트", "women"),
        (["dress", "dresses", "maxi dress", "midi dress", "mini dress"], "원피스", "women"),
        # 가방
        (["men's bag", "mens bag", "messenger bag", "briefcase"], "남성 가방", "men"),
        (["women's bag", "womens bag", "handbag", "tote bag"], "여성 가방", "women"),
        (["backpack", "rucksack"], "백팩", "unisex"),
        (["crossbody bag", "shoulder bag"], "크로스백", "unisex"),
        (["clutch", "clutch bag", "evening bag"], "클러치", "women"),
        # 애슬레저
        (["sports bra", "workout bra"], "스포츠 브라", "women"),
        (["yoga wear", "yoga clothes", "yoga outfit"], "요가복", "women"),
        (["gym wear", "workout clothes", "activewear"], "운동복", "unisex"),
        (["men's activewear", "mens gym"], "남성 운동복", "men"),
        (["women's activewear", "womens gym"], "여성 운동복", "women"),
        # 액세서리
        (["sunglasses", "shades"], "선글라스", "unisex"),
        (["men's watch", "mens watch"], "남성 시계", "men"),
        (["women's watch", "womens watch"], "여성 시계", "women"),
        (["necklace", "pendant"], "목걸이", "unisex"),
        (["earrings", "ear rings"], "귀걸이", "women"),
        (["bracelet", "bangle"], "팔찌", "unisex"),
        (["ring", "rings"], "반지", "unisex"),
        (["belt", "leather belt"], "벨트", "unisex"),
        (["scarf", "scarves"], "스카프", "unisex"),
        (["hat", "cap", "beanie"], "모자", "unisex"),
        # 향수
        (["men's perfume", "mens cologne", "cologne"], "남성 향수", "men"),
        (["women's perfume", "womens perfume", "women's fragrance"], "여성 향수", "women"),
        (["unisex perfume", "unisex fragrance"], "유니섹스 향수", "unisex"),
    ],
}

# 쿠팡/아마존 검색어 조합 규칙
def get_search_keyword(brand: str = "", product: str = "", gender: str = "") -> Tuple[str, str]: 
    """검색어 생성 (한글, 영어)"""
    brand_ko = FASHION_BRANDS.get(brand.lower(), brand)
    brand_en = brand.title() if brand else ""
    
    parts_ko = []
    parts_en = []
    
    if brand_ko: 
        parts_ko.append(brand_ko)
    if brand_en:
        parts_en.append(brand_en)
    
    if product:
        parts_ko.append(product)
        parts_en.append(product)
    
    keyword_ko = " ".join(parts_ko) if parts_ko else "패션"
    keyword_en = " ".join(parts_en) if parts_en else "fashion"
    
    return keyword_ko, keyword_en


# 주제별 서브카테고리
TOPIC_SUBCATEGORIES: Dict[str, Dict[str, List[str]]] = {
    "fashion": {
        "shoes": ["shoe", "sneaker", "boot", "heel", "sandal", "loafer", "footwear"],
        "bags": ["bag", "handbag", "tote", "clutch", "backpack", "purse"],
        "perfume": ["perfume", "fragrance", "scent", "cologne"],
        "watches":  ["watch", "timepiece"],
        "jewelry":  ["jewelry", "necklace", "ring", "earring", "bracelet"],
        "menswear": ["menswear", "men's", "mens", "male"],
        "womenswear": ["womenswear", "women's", "womens", "female"],
        "activewear": ["activewear", "athletic", "yoga", "workout", "gym", "legging"],
    },
}

SUBCATEGORY_KOREAN: Dict[str, str] = {
    "shoes": "신발",
    "bags": "가방",
    "perfume": "향수",
    "watches": "시계",
    "jewelry":  "주얼리",
    "menswear": "남성 패션",
    "womenswear": "여성 패션",
    "activewear":  "애슬레저",
}

# ===== 주제별 키워드 필터 (추가) =====

TOPIC_KEYWORDS: Dict[str, List[str]] = {
    "blockchain": [
        "bitcoin", "btc", "ethereum", "eth", "crypto", "cryptocurrency",
        "blockchain", "defi", "nft", "web3", "altcoin", "token", "coin",
        "binance", "coinbase", "solana", "cardano", "ripple", "xrp",
        "mining", "wallet", "decentralized", "smart contract", "stablecoin",
        "bull", "bear", "hodl", "airdrop", "dex", "cex"
    ],
    "fashion": [
        "fashion", "style", "outfit", "wear", "clothing", "shoes", "sneakers",
        "designer", "runway", "collection", "trend", "luxury", "brand",
        "dress", "jacket", "pants", "bag", "accessory", "perfume", "fragrance",
        "leggings", "athleisure", "streetwear"
    ],
    "economy": [
        "economy", "market", "stock", "investment", "finance", "bank",
        "interest rate", "inflation", "gdp", "trade", "federal reserve",
        "wall street", "nasdaq", "dow jones", "s&p 500", "earnings",
        "recession", "growth", "unemployment"
    ],
    "it-tech": [
        "technology", "tech", "software", "hardware", "ai", "artificial intelligence",
        "startup", "app", "gadget", "innovation", "digital", "smartphone",
        "computer", "internet", "cloud", "data", "cybersecurity", "programming"
    ],
    "movie": [
        "movie", "film", "cinema", "director", "actor", "actress",
        "box office", "trailer", "premiere", "oscar", "hollywood",
        "streaming", "netflix", "disney", "warner", "review", "screenplay"
    ],
    "music": [
        "music", "song", "album", "artist", "singer", "band", "concert",
        "tour", "streaming", "spotify", "billboard", "grammy", "track",
        "playlist", "vinyl", "record"
    ],
    "k-beauty": [
        "korean", "k-beauty", "skincare", "cosmetic", "beauty", "makeup",
        "serum", "moisturizer", "sunscreen", "cleanser", "toner", "sheet mask",
        "snail", "essence", "ampoule"
    ],
    "k-cafe": [
        "cafe", "coffee", "latte", "espresso", "bakery", "dessert",
        "korean cafe", "seoul", "aesthetic", "drink", "barista"
    ],
    "coffee": [
        "coffee", "espresso", "latte", "cappuccino", "brew", "roast",
        "barista", "bean", "grind", "pour over", "cold brew"
    ],
    "book": [
        "book", "novel", "author", "reading", "bestseller", "fiction",
        "nonfiction", "literary", "publisher", "story", "memoir"
    ],
    "travel": [
        "travel", "trip", "destination", "hotel", "flight", "vacation",
        "tourism", "adventure", "explore", "guide", "resort"
    ],
    "health": [
        "health", "wellness", "fitness", "exercise", "diet", "nutrition",
        "medical", "mental health", "sleep", "workout", "vitamin"
    ],
    "self-improvement": [
        "self-improvement", "productivity", "motivation", "success",
        "mindset", "habit", "goal", "growth", "learning", "skill",
        "personal development", "focus", "discipline"
    ],
    "photo": [
        "photo", "photography", "camera", "lens", "shot", "capture",
        "portrait", "landscape", "editing", "lightroom", "exposure"
    ],
    "living": [
        "interior", "home", "decor", "furniture", "design", "living",
        "apartment", "house", "room", "kitchen", "bedroom"
    ],
}

TOPIC_EXCLUDE_KEYWORDS: Dict[str, List[str]] = {
    "blockchain": [
        "politics", "election", "president", "congress", "senate",
        "war", "military", "sports", "weather", "celebrity gossip",
        "canada", "border", "immigration"  # 이번에 잘못 크롤된 주제
    ],
    "fashion": [
        "politics", "election", "war", "sports score", "stock market",
        "cryptocurrency", "bitcoin"
    ],
    "economy": [
        "celebrity", "entertainment", "sports", "fashion trend", "movie review"
    ],
    "it-tech": [
        "politics", "election", "sports", "fashion", "celebrity"
    ],
    "movie": [
        "politics", "election", "stock", "cryptocurrency", "sports score"
    ],
    "music": [
        "politics", "stock market", "cryptocurrency", "sports"
    ],
}

# 환경변수에서 화이트리스트 소스 추가
def _get_whitelist_sources() -> List[str]: 
    """환경변수 CRAWL_WHITELIST에서 추가 소스 가져오기"""
    whitelist = os.getenv("CRAWL_WHITELIST", "")
    if whitelist:
        sources = []
        for domain in whitelist.split(","):
            domain = domain.strip()
            if domain: 
                if not domain.startswith("http"):
                    domain = f"https://{domain}"
                sources.append(domain)
        return sources
    return []

TOPIC_SOURCES: Dict[str, List[str]] = {
    "fashion": [
        # 종합
        "https://www.whowhatwear.com/fashion/trends",
        "https://www.refinery29.com/en-us/fashion",
        "https://fashionista.com/",
        "https://hypebeast.com/fashion",
        # 신발
        "https://www.highsnobiety.com/tag/sneakers/",
        "https://sneakernews.com/",
        "https://hypebeast.com/footwear",
        # 향수
        "https://www.fragrantica.com/news/",
        "https://www.refinery29.com/en-us/fragrance",
        # 남성
        "https://www.gq.com/style",
        "https://www.fashionbeans.com/",
        # 여성
        "https://www.whowhatwear.com/",
        "https://www.marieclaire.com/fashion/",
        # 럭셔리
        "https://www.highsnobiety.com/tag/luxury/",
        "https://www.purseblog.com/",
        # 스트릿
        "https://www.complex.com/style",
        # 애슬레저 (환경변수에서 추가됨)
    ],
    "k-beauty": [
        "https://www.allure.com/topic/k-beauty",
        "https://www.byrdie.com/korean-beauty-4796838",
        "https://www.refinery29.com/en-us/korean-beauty",
        "https://www.self.com/gallery/best-korean-skin-care-products",
    ],
    "k-cafe": [
        "https://sprudge.com/category/news",
        "https://dailycoffeenews.com/",
        "https://www.perfectdailygrind.com/",
    ],
    "coffee": [
        "https://www.perfectdailygrind.com/",
        "https://sprudge.com/",
        "https://dailycoffeenews.com/",
    ],
    "book": [
        "https://www.theguardian.com/books",
        "https://lithub.com/",
        "https://bookriot.com/",
    ],
    "music": [
        "https://pitchfork.com/",
        "https://www.billboard.com/",
        "https://www.nme.com/",
    ],
    "movie": [
        "https://collider.com/",
        "https://screenrant.com/",
        "https://www.slashfilm.com/",
    ],
    "blockchain": [
        # RSS 피드 기반 (봇 차단 적음)
        "https://www.coindesk.com/arc/outboundfeeds/rss/",
        "https://cointelegraph.com/rss",
        # 일반 뉴스 (봇 차단 적음)
        "https://www.reuters.com/technology/cryptocurrency/",
        "https://www.cnbc.com/cryptoworld/",
        "https://www.forbes.com/crypto-blockchain/",
        "https://www.theverge.com/cryptocurrency",
        # 블로그/미디어 (덜 엄격)
        "https://medium.com/tag/cryptocurrency",
        "https://hackernoon.com/tagged/cryptocurrency",
    ],
    "economy": [
        "https://www.cnbc.com/",
        "https://www.marketwatch.com/",
        "https://www.reuters.com/markets/",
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
        "https://www.medicalnewstoday.com/",
        "https://www.prevention.com/",
    ],
    "self-improvement": [
        "https://www.inc.com/",
        "https://www.fastcompany.com/",
        "https://www.entrepreneur.com/",
    ],
    "living": ["https://www.apartmenttherapy. com/"],
    "photo": ["https://petapixel.com/", "https://fstoppers.com/"],
    "international-affairs": ["https://www.bbc.com/news/world", "https://www.reuters.com/world/"],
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
    sources = TOPIC_SOURCES.get(topic_key, []).copy()
    
    # 환경변수 화이트리스트 추가
    whitelist = _get_whitelist_sources()
    sources.extend(whitelist)
    
    if not sources:
        return ["https://www.bbc.com/news"]
    
    return sources


def get_topic_keywords(topic:str) -> List[str]:
    """주제별 필수 키워드 반환"""
    key = topic.lower().replace(" ", "-")
    return TOPIC_KEYWORDS.get(key, [])


def get_topic_exclude_keywords(topic:str) -> List[str]:
    """주제별 제외 키워드 반환"""
    key = topic.lower().replace(" ", "-")
    return TOPIC_EXCLUDE_KEYWORDS.get(key, [])

# 외부링크 검색어용 키워드 (주제별 다양화)
TOPIC_SEARCH_KEYWORDS: Dict[str, List[str]] = {
    "blockchain": [
        "비트코인 지갑", "이더리움", "암호화폐 거래소", "블록체인 책",
        "하드웨어 월렛", "NFT 아트", "디파이 투자", "크립토 분석"
    ],
    "fashion":  [
        "명품 가방", "디자이너 신발", "향수", "선글라스",
        "레깅스", "운동복", "스트릿 패션", "럭셔리 시계"
    ],
    "economy":  [
        "주식 투자 책", "재테크", "경제 신문", "ETF 투자",
        "부동산 투자", "금융 앱", "가계부"
    ],
    "it-tech": [
        "스마트폰", "노트북", "AI 스피커", "스마트워치",
        "키보드", "모니터", "외장하드", "코딩 책"
    ],
    "movie":  [
        "영화 포스터", "DVD 블루레이", "영화 굿즈", "영화 책",
        "홈시어터", "빔프로젝터", "넷플릭스 굿즈"
    ],
    "music":  [
        "앨범", "LP", "이어폰", "헤드폰", "스피커",
        "턴테이블", "음악 책", "콘서트 굿즈"
    ],
}


def get_search_keywords_for_topic(topic: str) -> List[str]:
    """주제별 다양한 검색어 반환"""
    key = topic.lower().replace(" ", "-")
    return TOPIC_SEARCH_KEYWORDS.get(key, [topic.replace("-", " ")])


def get_subcategories(topic: str) -> Dict[str, List[str]]:
    topic_key = topic.lower().replace(" ", "-")
    return TOPIC_SUBCATEGORIES.get(topic_key, {})


def get_subcategory_korean(subcategory: str) -> str:
    return SUBCATEGORY_KOREAN.get(subcategory, "")


def detect_subcategory(topic:  str, text: str) -> str:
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


def extract_brands_from_text(text: str) -> List[Tuple[str, str, int]]:
    """텍스트에서 브랜드 추출 - [(브랜드영문, 브랜드한글, 빈도)]"""
    text_lower = text.lower()
    brand_counts = Counter()
    
    for brand_en, brand_ko in FASHION_BRANDS.items():
        # 단어 경계로 매칭 (부분 매칭 방지)
        pattern = r'\b' + re.escape(brand_en) + r'\b'
        matches = re.findall(pattern, text_lower, re.IGNORECASE)
        if matches:
            brand_counts[(brand_en, brand_ko)] += len(matches)
    
    # 빈도순 정렬
    sorted_brands = [(brand[0], brand[1], count) for brand, count in brand_counts.most_common(10)]
    return sorted_brands


def extract_detailed_product(topic: str, text: str) -> Tuple[str, str]: 
    """상세 제품군 추출 - (한글명, 성별)"""
    if topic.lower().replace(" ", "-") not in DETAILED_PRODUCTS:
        return "", ""
    
    text_lower = text.lower()
    products = DETAILED_PRODUCTS.get(topic.lower().replace(" ", "-"), [])
    
    best_match = ("", "")
    best_count = 0
    
    for keywords, product_ko, gender in products:
        count = sum(1 for kw in keywords if kw.lower() in text_lower)
        if count > best_count:
            best_count = count
            best_match = (product_ko, gender)
    
    return best_match


def detect_gender_from_text(text: str) -> str:
    """텍스트에서 성별 감지"""
    text_lower = text.lower()
    
    men_keywords = ["men's", "mens", "male", "him", "his", "man", "men", "boy", "boyfriend", "husband", "남성", "남자"]
    women_keywords = ["women's", "womens", "female", "her", "she", "woman", "women", "girl", "girlfriend", "wife", "여성", "여자"]
    
    men_count = sum(1 for kw in men_keywords if kw in text_lower)
    women_count = sum(1 for kw in women_keywords if kw in text_lower)
    
    if men_count > women_count:
        return "men"
    elif women_count > men_count:
        return "women"
    return "unisex"
