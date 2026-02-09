# -*- coding: utf-8 -*-
"""
주제별 크롤링 소스 - 브랜드 자동 감지 + 상세 제품군
- 향수 소스/키워드 추가 (fashion)
- 커피 브랜드 소스/키워드 추가 (coffee)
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
    "coffee", "photo", "travel", "living", "health", "self-improvement",
    "food", "gaming", "sports", "science", "art", "education","interior",
    "automotive", "environment", "politics", "business", "pets", "parenting", "fitness","world-news",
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
    "bottega": "보테가베네타",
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
    "s.t.dupont": "에스티듀퐁",
    "loewe": "로에베",
    # 컨템포러리/디자이너
    "ralph lauren": "랄프로렌",
    "polo ralph lauren": "폴로 랄프로렌",
    "tommy hilfiger": "타미힐피거",
    "calvin klein": "캘빈클라인",
    "ck": "캘빈클라인",
    "michael kors": "마이클코어스",
    "coach": "코치",
    "marc jacobs": "마크제이콥스",
    "kate spade": "케이트스페이드",
    "tory burch": "토리버치",
    "theory": "띠어리",
    "acne studios": "아크네 스튜디오",
    "apc": "아페쎄",
    "a.p.c.": "아페쎄",
    "isabel marant": "이자벨마랑",
    "ami paris": "아미 파리",
    "ami": "아미",
    "jacquemus": "자크뮈스",
    "ganni": "가니",
    "sandro": "산드로",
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
    "fog": "피어오브갓",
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
    "dr. martens": "닥터마틴",
    "doc martens": "닥터마틴",
    "birkenstock": "버켄스탁",
    "crocs": "크록스",
    "ugg": "어그",
    "timberland": "팀버랜드",
    "clarks": "클락스",
    "cole haan": "콜한",
    "stuart weitzman": "스튜어트 와이츠먼",
    "jimmy choo": "지미추",
    "manolo blahnik": "마놀로 블라닉",
    "christian louboutin": "크리스찬 루부탱",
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
    "rolex": "롤렉스",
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
    "bvlgari": "불가리",
    "van cleef": "반클리프",
    "van cleef & arpels": "반클리프 아펠",
    # 향수 브랜드 (🔥 추가)
    "jo malone": "조말론",
    "diptyque": "딥티크",
    "le labo": "르라보",
    "byredo": "바이레도",
    "tom ford": "톰포드",
    "ysl beauty": "입생로랑 뷰티",
    "chanel beauty": "샤넬 뷰티",
    "memo paris": "메모파리",
    "creed": "크리드",
    "maison margiela": "메종 마르지엘라",
    "replica": "레플리카",
    "frederic malle": "프레데릭 말",
    "acqua di parma": "아쿠아 디 파르마",
    "penhaligon's": "펜할리곤스",
    "serge lutens": "세르쥬 루텐스",
    "amouage": "아무아쥬",
    "xerjoff": "제르조프",
    "parfums de marly": "파르팡 드 말리",
    "initio": "이니시오",
    "mancera": "만세라",
    "montale": "몬탈",
    "escentric molecules": "에센트릭 몰레큘스",
}

# 🔥 커피 브랜드 DB 추가
COFFEE_BRANDS: Dict[str, str] = {
    "blue bottle": "블루보틀",
    "stumptown": "스텀프타운",
    "intelligentsia": "인텔리젠시아",
    "counter culture": "카운터컬처",
    "verve": "버브",
    "onyx": "오닉스",
    "la marzocco": "라마르조코",
    "fellow": "펠로우",
    "baratza": "바라짜",
    "hario": "하리오",
    "chemex": "케멕스",
    "aeropress": "에어로프레스",
    "kalita": "칼리타",
    "origami": "오리가미",
    "acaia": "아카이아",
    "comandante": "코만단테",
    "illy": "일리",
    "lavazza": "라바짜",
    "starbucks": "스타벅스",
    "% arabica": "아라비카",
    "coffee bean": "커피빈",
}

# 상세 제품군 (카테고리: [(키워드들), 한글명, 성별])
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
        (["men's shirt", "dress shirt", "button-down"], "남성 셔��", "men"),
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
        (["unisex perfume", "unisex fragrance", "niche perfume"], "유니섹스 향수", "unisex"),
        # 🔥 향수 상세 추가
        (["eau de parfum", "edp"], "오드퍼퓸", "unisex"),
        (["eau de toilette", "edt"], "오드뚜왈렛", "unisex"),
        (["perfume oil", "attar"], "퍼퓸 오일", "unisex"),
    ],
    # 🔥 커피 상세 제품군 추가
    "coffee": [
        (["espresso machine", "espresso maker"], "에스프레소 머신", "unisex"),
        (["coffee grinder", "burr grinder"], "커피 그라인더", "unisex"),
        (["pour over", "drip coffee", "hand drip"], "핸드드립", "unisex"),
        (["french press", "press pot"], "프렌치프레스", "unisex"),
        (["moka pot", "stovetop"], "모카포트", "unisex"),
        (["cold brew", "cold drip"], "콜드브루", "unisex"),
        (["coffee beans", "whole bean", "roasted beans"], "원두", "unisex"),
        (["single origin", "specialty coffee"], "스페셜티 원두", "unisex"),
        (["coffee scale", "brewing scale"], "커피 저울", "unisex"),
        (["gooseneck kettle", "pour over kettle"], "드립 주전자", "unisex"),
        (["coffee cup", "espresso cup", "latte glass"], "커피잔", "unisex"),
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
        "perfume": ["perfume", "fragrance", "scent", "cologne", "eau de parfum", "eau de toilette"],
        "watches": ["watch", "timepiece"],
        "jewelry": ["jewelry", "necklace", "ring", "earring", "bracelet"],
        "menswear": ["menswear", "men's", "mens", "male"],
        "womenswear": ["womenswear", "women's", "womens", "female"],
        "activewear": ["activewear", "athletic", "yoga", "workout", "gym", "legging"],
    },
    # 🔥 커피 서브카테고리 추가
    "coffee": {
        "equipment": ["machine", "grinder", "kettle", "scale", "dripper"],
        "brewing": ["pour over", "espresso", "french press", "cold brew", "aeropress"],
        "beans": ["beans", "roast", "single origin", "blend", "specialty"],
        "brands": ["blue bottle", "stumptown", "intelligentsia", "counter culture"],
    },
}

SUBCATEGORY_KOREAN: Dict[str, str] = {
    "shoes": "신발",
    "bags": "가방",
    "perfume": "향수",
    "watches": "시계",
    "jewelry": "주얼리",
    "menswear": "남성 패션",
    "womenswear": "여성 패션",
    "activewear": "애슬레저",
    # 🔥 커피 추가
    "equipment": "커피 장비",
    "brewing": "브루잉",
    "beans": "원두",
    "brands": "커피 브랜드",
}

# ===== 주제별 키워드 필터 =====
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
        "leggings", "athleisure", "streetwear",
        # 🔥 향수 키워드 추가
        "scent", "cologne", "eau de parfum", "eau de toilette", "niche perfume",
        "niche fragrance", "parfum", "oud", "musk", "floral", "woody"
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
        "barista", "bean", "grind", "pour over", "cold brew", "cafe",
        # 🔥 커피 브랜드/스페셜티 키워드 추가
        "blue bottle", "counter culture", "intelligentsia", "stumptown",
        "specialty", "single origin", "third wave", "light roast", "medium roast",
        "dark roast", "arabica", "robusta", "extraction", "crema",
        "v60", "chemex", "aeropress", "french press", "moka pot"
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
    "food": [
        "food", "recipe", "cooking", "restaurant", "chef", "cuisine",
        "ingredient", "meal", "dish", "kitchen", "baking", "gourmet"
    ],
    "gaming": [
        "game", "gaming", "video game", "esports", "playstation", "xbox",
        "nintendo", "pc gaming", "streamer", "twitch", "console"
    ],
    "sports": [
        "sports", "football", "basketball", "soccer", "baseball", "tennis",
        "athlete", "nba", "nfl", "mlb", "championship", "tournament"
    ],
    "science": [
        "science", "research", "discovery", "experiment", "study",
        "physics", "chemistry", "biology", "space", "nasa", "scientist"
    ],
    "art": [
        "art", "artist", "painting", "sculpture", "gallery", "museum",
        "exhibition", "contemporary", "modern art", "design", "creative"
    ],
    "education": [
        "education", "learning", "school", "university", "student",
        "teacher", "course", "degree", "online learning", "study"
    ],
    "environment": [
        "environment", "climate", "sustainability", "green", "eco",
        "renewable", "carbon", "pollution", "conservation", "nature"
    ],
    "politics": [
        "politics", "government", "election", "policy", "congress",
        "president", "democracy", "legislation", "vote", "campaign"
    ],
    "business": [
        "business", "company", "startup", "entrepreneur", "ceo",
        "management", "strategy", "corporate", "industry", "market"
    ],
    "international-affairs": [
        "international", "global", "world", "diplomacy", "foreign",
        "united nations", "geopolitics", "summit", "treaty", "alliance"
    ],
    "pets": [
        "pet", "dog", "cat", "animal", "puppy", "kitten", "veterinary",
        "pet care", "adoption", "breed", "pet food"
    ],
    "parenting": [
        "parenting", "child", "baby", "family", "mom", "dad", "kids",
        "pregnancy", "toddler", "education", "childcare"
    ],
    "fitness": [
        "fitness", "workout", "gym", "exercise", "training", "muscle",
        "cardio", "strength", "yoga", "running", "crossfit"
    ],
}

TOPIC_EXCLUDE_KEYWORDS: Dict[str, List[str]] = {
    "blockchain": [
        "politics", "election", "president", "congress", "senate",
        "war", "military", "sports", "weather", "celebrity gossip",
        "canada", "border", "immigration"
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

# ===== 모든 주제별 크롤링 소스 =====
TOPIC_SOURCES: Dict[str, List[str]] = {
    "fashion": [
        "https://www.whowhatwear.com/fashion/trends",
        "https://www.refinery29.com/en-us/fashion",
        "https://fashionista.com/",
        "https://hypebeast.com/fashion",
        "https://www.highsnobiety.com/tag/sneakers/",
        "https://sneakernews.com/",
        "https://hypebeast.com/footwear",
        "https://www.camper.com/en_KR",
        "https://www.fragrantica.com/news/",
        "https://www.refinery29.com/en-us/fragrance",
        "https://www.gq.com/style",
        "https://www.fashionbeans.com/",
        "https://www.size.co.uk/",
        "https://marketstudio.com",
        "https://www.whowhatwear.com/",
        "https://www.musinsa.com/main/musinsa/recommend?gf=A",
        "https://www.marieclaire.com/fashion/",
        "https://www.highsnobiety.com/tag/luxury/",
        "https://www.purseblog.com/",
        "https://www.complex.com/style",
        # 🔥 향수 전문 사이트 추가
        "https://nstperfume.com/",
        "https://www.basenotes.net/",
        "https://www.cafleurebon.com/",
        "https://www.fragrantica.com/",
        "https://www.scentbird.com/blog/",
        "https://www.theperfulleblog.com/",
    ],
    "k-beauty": [
        "https://www.allure.com/topic/k-beauty",
        "https://www.byrdie.com/korean-beauty-4796838",
        "https://www.refinery29.com/en-us/korean-beauty",
        "https://www.self.com/gallery/best-korean-skin-care-products",
        "https://www.elle.com/beauty/makeup-skin-care/",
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
        "https://www.baristahustle.com/",
        "https://www.homegrounds.co/",
        # 🔥 커피 브랜드/로스터리 사이트 추가
        "https://bluebottlecoffee.com/",
        "https://counterculturecoffee.com/",
        "https://www.intelligentsia.com/",
        "https://www.stumptowncoffee.com/",
        "https://onyxcoffeelab.com/",
        "https://www.vervecoffee.com/",
        "https://www.lacolombe.com/",
        "https://sightglasscoffee.com/",
        "https://www.jamesoffee.co/",
    ],
    "book": [
        "https://www.theguardian.com/books",
        "https://lithub.com/",
        "https://bookriot.com/",
        "https://www.publishersweekly.com/",
        "https://www.bookpage.com/",
    ],
    "music": [
        "https://pitchfork.com/",
        "https://www.billboard.com/",
        "https://www.nme.com/",
        "https://www.rollingstone.com/music/",
        "https://consequence.net/",
    ],
    "movie": [
        "https://collider.com/",
        "https://screenrant.com/",
        "https://www.slashfilm.com/",
        "https://www.indiewire.com/",
        "https://www.hollywoodreporter.com/",
    ],
    "blockchain": [
        "https://www.coindesk.com/",
        "https://cointelegraph.com/",
        "https://www.reuters.com/technology/cryptocurrency/",
        "https://www.cnbc.com/cryptoworld/",
        "https://www.forbes.com/crypto-blockchain/",
        "https://www.theverge.com/cryptocurrency",
        "https://decrypt.co/",
        "https://medium.com/tag/cryptocurrency",
        "https://hackernoon.com/tagged/cryptocurrency",
    ],
    "economy": [
        "https://www.cnbc.com/",
        "https://www.marketwatch.com/",
        "https://www.reuters.com/markets/",
        "https://www.bloomberg.com/",
        "https://www.ft.com/",
    ],
    "it-tech": [
        "https://www.theverge.com/",
        "https://arstechnica.com/",
        "https://www.wired.com/",
        "https://techcrunch.com/",
        "https://www.engadget.com/",
        "https://www.cnet.com/",
    ],
    "travel": [
        "https://www.lonelyplanet.com/",
        "https://www.cntraveler.com/",
        "https://www.afar.com/",
        "https://www.travelandleisure.com/",
        "https://www.nationalgeographic.com/travel/",
    ],
    "health": [
        "https://www.healthline.com/",
        "https://www.medicalnewstoday.com/",
        "https://www.prevention.com/",
        "https://www.webmd.com/",
        "https://www.everydayhealth.com/",
    ],
    "self-improvement": [
        "https://www.inc.com/",
        "https://www.fastcompany.com/",
        "https://www.entrepreneur.com/",
        "https://jamesclear.com/",
        "https://zenhabits.net/",
    ],
    "living": [
        "https://www.apartmenttherapy.com/",
        "https://www.architecturaldigest.com/",
        "https://www.dwell.com/",
        "https://www.thespruce.com/",
    ],
    "photo": [
        "https://petapixel.com/",
        "https://fstoppers.com/",
        "https://www.dpreview.com/",
        "https://www.photographyblog.com/",
    ],
    "international-affairs": [
        "https://www.bbc.com/news/world",
        "https://www.reuters.com/world/",
        "https://www.aljazeera.com/",
        "https://foreignpolicy.com/",
        "https://www.cfr.org/",
    ],
    "food": [
        "https://www.seriouseats.com/",
        "https://www.bonappetit.com/",
        "https://www.eater.com/",
        "https://www.foodandwine.com/",
        "https://www.epicurious.com/",
    ],
    "gaming": [
        "https://kotaku.com/",
        "https://www.ign.com/",
        "https://www.gamespot.com/",
        "https://www.polygon.com/",
        "https://www.eurogamer.net/",
    ],
    "sports": [
        "https://www.espn.com/",
        "https://bleacherreport.com/",
        "https://www.cbssports.com/",
        "https://theathletic.com/",
        "https://www.si.com/",
    ],
    "science": [
        "https://www.sciencedaily.com/",
        "https://www.scientificamerican.com/",
        "https://www.newscientist.com/",
        "https://www.nature.com/",
        "https://phys.org/",
    ],
    "art": [
        "https://www.theartnewspaper.com/",
        "https://www.artsy.net/",
        "https://www.artforum.com/",
        "https://hyperallergic.com/",
        "https://www.artnews.com/",
    ],
    "education": [
        "https://www.edweek.org/",
        "https://www.edsurge.com/",
        "https://www.insidehighered.com/",
        "https://www.chronicle.com/",
    ],
    "environment": [
        "https://www.theguardian.com/environment",
        "https://grist.org/",
        "https://www.treehugger.com/",
        "https://www.climatechangenews.com/",
    ],
    "politics": [
        "https://www.politico.com/",
        "https://thehill.com/",
        "https://www.axios.com/",
        "https://fivethirtyeight.com/",
    ],
    "business": [
        "https://www.businessinsider.com/",
        "https://www.forbes.com/",
        "https://hbr.org/",
        "https://www.inc.com/",
    ],
    "pets": [
        "https://www.akc.org/",
        "https://www.petmd.com/",
        "https://www.thesprucepets.com/",
        "https://www.rover.com/blog/",
    ],
    "parenting": [
        "https://www.parents.com/",
        "https://www.todaysparent.com/",
        "https://www.fatherly.com/",
        "https://www.scarymommy.com/",
    ],
    "fitness": [
        "https://www.menshealth.com/fitness/",
        "https://www.womenshealthmag.com/fitness/",
        "https://www.self.com/fitness",
        "https://www.runnersworld.com/",
    ],
}

# 외부링크 검색어용 키워드 (주제별 다양화)
TOPIC_SEARCH_KEYWORDS: Dict[str, List[str]] = {
    "blockchain": [
        "비트코인 지갑", "이더리움", "암호화폐 거래소", "블록체인 책",
        "하드웨어 월렛", "NFT 아트", "디파이 투자", "크립토 분석"
    ],
    "fashion": [
        "명품 가방", "디자이너 신발", "향수", "선글라스",
        "레깅스", "운동복", "스트릿 패션", "럭셔리 시계",
        # 🔥 향수 검색어 추가
        "니치 향수", "남성 향수 추천", "여성 향수 추천", "향수 선물",
        "조말론", "딥티크", "르라보", "바이레도"
    ],
    "economy": [
        "주식 투자 책", "재테크", "경제 신문", "ETF 투자",
        "부동산 투자", "금융 앱", "가계부"
    ],
    "it-tech": [
        "스마트폰", "노트북", "AI 스피커", "스마트워치",
        "키보드", "모니터", "외장하드", "코딩 책"
    ],
    "movie": [
        "영화 포스터", "DVD 블루레이", "영화 굿즈", "영화 책",
        "홈시어터", "빔프로젝터", "넷플릭스 굿즈"
    ],
    "music": [
        "앨범", "LP", "이어폰", "헤드폰", "스피커",
        "턴테이블", "음악 책", "콘서트 굿즈"
    ],
    "coffee": [
        "커피 원두", "에스프레소 머신", "핸드드립", "커피 그라인더",
        "모카포트", "프렌치프레스", "커피잔",
        # 🔥 커피 브랜드 검색어 추가
        "블루보틀 원두", "스페셜티 원두", "싱글 오리진",
        "하리오 드리퍼", "케멕스", "에어로프레스",
        "펠로우 주전자", "바라짜 그라인더", "아카이아 저울"
    ],
    "food": [
        "요리책", "주방용품", "조리도구", "에어프라이어",
        "냄비세트", "칼세트", "밀키트"
    ],
    "gaming": [
        "게이밍 마우스", "게이밍 키보드", "게이밍 헤드셋", "게이밍 모니터",
        "게이밍 의자", "플레이스테이션", "닌텐도 스위치"
    ],
    "sports": [
        "운동화", "스포츠웨어", "운동기구", "헬스용품",
        "요가매트", "덤벨", "스포츠 가방"
    ],
    "travel": [
        "캐리어", "여행가방", "여권케이스", "목베개",
        "여행용파우치", "보조배터리", "카메라"
    ],
    "health": [
        "비타민", "건강보조제", "마사지건", "체중계",
        "혈압계", "건강도서", "요가매트"
    ],
    "pets": [
        "반려동물 용품", "강아지 사료", "고양이 사료", "펫 장난감",
        "펫 침대", "반려동물 간식", "목줄"
    ],
    "parenting": [
        "육아용품", "유아도서", "아기옷", "유모차",
        "아기띠", "젖병", "육아일기"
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
    sources = TOPIC_SOURCES.get(topic_key, []).copy()
    
    # 환경변수 화이트리스트 추가
    whitelist = _get_whitelist_sources()
    sources.extend(whitelist)
    
    if not sources:
        return ["https://www.bbc.com/news"]
    
    return sources


def get_topic_keywords(topic: str) -> List[str]:
    """주제별 필수 키워드 반환"""
    key = topic.lower().replace(" ", "-")
    return TOPIC_KEYWORDS.get(key, [])


def get_topic_exclude_keywords(topic: str) -> List[str]:
    """주제별 제외 키워드 반환"""
    key = topic.lower().replace(" ", "-")
    return TOPIC_EXCLUDE_KEYWORDS.get(key, [])


def get_search_keywords_for_topic(topic: str) -> List[str]:
    """주제별 다양한 검색어 반환"""
    key = topic.lower().replace(" ", "-")
    return TOPIC_SEARCH_KEYWORDS.get(key, [topic.replace("-", " ")])


def get_subcategories(topic: str) -> Dict[str, List[str]]:
    topic_key = topic.lower().replace(" ", "-")
    return TOPIC_SUBCATEGORIES.get(topic_key, {})


def get_subcategory_korean(subcategory: str) -> str:
    return SUBCATEGORY_KOREAN.get(subcategory, "")


def detect_subcategory(topic: str, text: str) -> str:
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
    
    # 패션 브랜드 검색
    for brand_en, brand_ko in FASHION_BRANDS.items():
        pattern = r'\b' + re.escape(brand_en) + r'\b'
        matches = re.findall(pattern, text_lower, re.IGNORECASE)
        if matches:
            brand_counts[(brand_en, brand_ko)] += len(matches)
    
    # 🔥 커피 브랜드도 검색
    for brand_en, brand_ko in COFFEE_BRANDS.items():
        pattern = r'\b' + re.escape(brand_en) + r'\b'
        matches = re.findall(pattern, text_lower, re.IGNORECASE)
        if matches:
            brand_counts[(brand_en, brand_ko)] += len(matches)
    
    sorted_brands = [(brand[0], brand[1], count) for brand, count in brand_counts.most_common(10)]
    return sorted_brands


def extract_detailed_product(topic: str, text: str) -> Tuple[str, str]:
    """상세 제품군 추출 - (한글명, 성별)"""
    topic_key = topic.lower().replace(" ", "-")
    if topic_key not in DETAILED_PRODUCTS:
        return "", ""
    
    text_lower = text.lower()
    products = DETAILED_PRODUCTS.get(topic_key, [])
    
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
