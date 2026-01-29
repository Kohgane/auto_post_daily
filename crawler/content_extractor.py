# -*- coding: utf-8 -*-
"""
RSS/웹 기사에서 주제별 정보 추출
"""
import re
import logging
from typing import Dict, List, Tuple, Optional

logger = logging.getLogger(__name__)


class ContentExtractor:
    """기사 본문에서 주제별 정보 추출"""
    
    def __init__(self, topic: str):
        self.topic = topic.lower().replace(" ", "-")
    
    def extract(self, article: Dict) -> Dict:
        """기사에서 정보 추출 후 enriched_data 반환"""
        text = f"{article.get('title', '')} {article.get('text', '')} {article.get('description', '')}"
        
        enriched = {
            "entities": self._extract_entities(text),
            "numbers": self._extract_numbers(text),
            "quotes": self._extract_quotes(text),
            "key_points": self._extract_key_points(text),
        }
        
        # 주제별 특화 추출
        if "beauty" in self.topic or "k-beauty" in self.topic:
            enriched.update(self._extract_beauty_info(text))
        elif "fashion" in self.topic:
            enriched.update(self._extract_fashion_info(text))
        elif "tech" in self.topic or "it" in self.topic:
            enriched.update(self._extract_tech_info(text))
        elif "blockchain" in self.topic or "crypto" in self.topic:
            enriched.update(self._extract_crypto_info(text))
        elif "economy" in self.topic or "finance" in self.topic:
            enriched.update(self._extract_finance_info(text))
        elif "coffee" in self.topic or "cafe" in self.topic:
            enriched.update(self._extract_coffee_info(text))
        elif "fitness" in self.topic or "workout" in self.topic:
            enriched.update(self._extract_fitness_info(text))
        elif "travel" in self.topic:
            enriched.update(self._extract_travel_info(text))
        elif "health" in self.topic:
            enriched.update(self._extract_health_info(text))
        elif "book" in self.topic:
            enriched.update(self._extract_book_info(text))
        elif "gaming" in self.topic or "game" in self.topic:
            enriched.update(self._extract_gaming_info(text))
        elif "pet" in self.topic:
            enriched.update(self._extract_pet_info(text))
        elif "food" in self.topic or "recipe" in self.topic:
            enriched.update(self._extract_food_info(text))
        elif "parenting" in self.topic or "baby" in self.topic:
            enriched.update(self._extract_parenting_info(text))
        
        return enriched
    
    def _extract_entities(self, text: str) -> Dict:
        """엔티티 추출 (사람, 회사, 장소 등)"""
        entities = {"people": [], "companies": [], "places": [], "products": []}
        
        # 대문자로 시작하는 연속 단어 (이름/회사명 패턴)
        name_pattern = r'\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)\b'
        matches = re.findall(name_pattern, text)
        for match in matches[:10]:
            if len(match) > 5:
                entities["people"].append(match)
        
        # 회사 패턴 (Inc., Corp., Ltd., Co. 등)
        company_pattern = r'\b([A-Z][A-Za-z\s]+(?:Inc\.|Corp\.|Ltd\.|Co\.|LLC|Company))\b'
        companies = re.findall(company_pattern, text)
        entities["companies"] = list(set(companies))[:5]
        
        return entities
    
    def _extract_numbers(self, text: str) -> Dict:
        """숫자/통계 추출"""
        numbers = {"prices": [], "percentages": [], "counts": [], "dates": []}
        
        # 가격
        price_patterns = [
            r'\$[\d,]+(?:\.\d{2})?',
            r'₩[\d,]+',
            r'[\d,]+원',
            r'€[\d,]+',
            r'£[\d,]+',
        ]
        for pattern in price_patterns:
            matches = re.findall(pattern, text)
            numbers["prices"].extend(matches[:3])
        
        # 퍼센트
        percent_matches = re.findall(r'(\d+(?:\.\d+)?)\s*%', text)
        numbers["percentages"] = [f"{p}%" for p in percent_matches[:5]]
        
        # 날짜
        date_patterns = [
            r'\b(20\d{2})\b',
            r'\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},?\s*\d{4}\b',
        ]
        for pattern in date_patterns:
            matches = re.findall(pattern, text)
            numbers["dates"].extend(matches[:3])
        
        return numbers
    
    def _extract_quotes(self, text: str) -> List[str]:
        """인용문 추출"""
        quotes = []
        
        # 큰따옴표 인용
        quote_pattern = r'"([^"]{20,200})"'
        matches = re.findall(quote_pattern, text)
        quotes.extend(matches[:3])
        
        # 작은따옴표 인용
        single_quote_pattern = r"'([^']{20,200})'"
        matches = re.findall(single_quote_pattern, text)
        quotes.extend(matches[:2])
        
        return quotes[:5]
    
    def _extract_key_points(self, text: str) -> List[str]:
        """핵심 포인트 추출"""
        points = []
        
        # 리스트 패턴 (1. 2. 3. 또는 - 또는 •)
        list_pattern = r'(?:^|\n)\s*(?:\d+[.\)]\s*|[-•]\s*)([A-Z][^.\n]{10,100}\.?)'
        matches = re.findall(list_pattern, text)
        points.extend(matches[:5])
        
        # "Key", "Important", "Note" 등으로 시작하는 문장
        key_pattern = r'(?:Key|Important|Note|Remember|Tip)[:\s]+([^.]{10,150}\.)'
        matches = re.findall(key_pattern, text, re.I)
        points.extend(matches[:3])
        
        return points[:6]
    
    # ===== 주제별 특화 추출 =====
    
    def _extract_beauty_info(self, text: str) -> Dict:
        """뷰티/스킨케어 정보 추출"""
        info = {"ingredients": [], "skin_types": [], "benefits": [], "brands": [], "product_types": []}
        
        # 성분
        ingredients = [
            ("hyaluronic acid", "히알루론산", "보습"),
            ("niacinamide", "나이아신아마이드", "미백"),
            ("retinol", "레티놀", "주름개선"),
            ("vitamin c", "비타민C", "항산화"),
            ("salicylic acid", "살리실산", "각질제거"),
            ("centella", "센텔라", "진정"),
            ("ceramide", "세라마이드", "장벽강화"),
            ("peptide", "펩타이드", "탄력"),
            ("aha", "AHA", "각질제거"),
            ("bha", "BHA", "모공관리"),
            ("snail mucin", "달팽이점액", "재생"),
            ("tea tree", "티트리", "항균"),
            ("aloe", "알로에", "진정"),
            ("green tea", "녹차", "항산화"),
            ("propolis", "프로폴리스", "영양"),
        ]
        text_lower = text.lower()
        for eng, ko, benefit in ingredients:
            if eng in text_lower:
                info["ingredients"].append({"en": eng, "ko": ko, "benefit": benefit})
        
        # 피부 타입
        skin_types = ["oily", "dry", "combination", "sensitive", "normal", "acne-prone", "mature"]
        for st in skin_types:
            if st in text_lower:
                info["skin_types"].append(st)
        
        # 제품 유형
        product_types = [
            "serum", "toner", "moisturizer", "cleanser", "mask", "essence",
            "sunscreen", "cream", "lotion", "oil", "exfoliator", "eye cream"
        ]
        for pt in product_types:
            if pt in text_lower:
                info["product_types"].append(pt)
        
        # 브랜드
        brands = [
            "COSRX", "Innisfree", "Laneige", "Sulwhasoo", "Dr. Jart", "Missha",
            "Etude House", "Skin1004", "Klairs", "Pyunkang Yul", "Beauty of Joseon",
            "Some By Mi", "Neogen", "Banila Co", "The Ordinary", "Paula's Choice"
        ]
        for brand in brands:
            if brand.lower() in text_lower:
                info["brands"].append(brand)
        
        return info
    
    def _extract_fashion_info(self, text: str) -> Dict:
        """패션 정보 추출"""
        info = {"brands": [], "items": [], "colors": [], "materials": [], "styles": [], "seasons": []}
        
        text_lower = text.lower()
        
        # 브랜드
        brands = [
            "Gucci", "Louis Vuitton", "Chanel", "Prada", "Dior", "Hermès", "Balenciaga",
            "Zara", "H&M", "Uniqlo", "Nike", "Adidas", "Burberry", "Versace", "Fendi",
            "Valentino", "Saint Laurent", "Bottega Veneta", "Celine", "Loewe", "Miu Miu"
        ]
        for brand in brands:
            if brand.lower() in text_lower:
                info["brands"].append(brand)
        
        # 아이템
        items = [
            ("dress", "드레스"), ("jacket", "재킷"), ("coat", "코트"), ("pants", "팬츠"),
            ("jeans", "청바지"), ("skirt", "스커트"), ("blouse", "블라우스"), ("shirt", "셔츠"),
            ("sweater", "스웨터"), ("cardigan", "가디건"), ("blazer", "블레이저"),
            ("sneakers", "스니커즈"), ("heels", "힐"), ("boots", "부츠"), ("bag", "가방"),
            ("handbag", "핸드백"), ("watch", "시계"), ("sunglasses", "선글라스")
        ]
        for en, ko in items:
            if en in text_lower:
                info["items"].append({"en": en, "ko": ko})
        
        # 색상
        colors = [
            ("black", "블랙"), ("white", "화이트"), ("red", "레드"), ("blue", "블루"),
            ("navy", "네이비"), ("beige", "베이지"), ("brown", "브라운"), ("green", "그린"),
            ("pink", "핑크"), ("grey", "그레이"), ("camel", "카멜"), ("burgundy", "버건디")
        ]
        for en, ko in colors:
            if en in text_lower:
                info["colors"].append({"en": en, "ko": ko})
        
        # 소재
        materials = [
            ("leather", "가죽"), ("cotton", "코튼"), ("silk", "실크"), ("wool", "울"),
            ("cashmere", "캐시미어"), ("denim", "데님"), ("linen", "린넨"), ("velvet", "벨벳")
        ]
        for en, ko in materials:
            if en in text_lower:
                info["materials"].append({"en": en, "ko": ko})
        
        # 스타일
        styles = ["casual", "formal", "streetwear", "minimalist", "vintage", "bohemian", "preppy", "athleisure"]
        for style in styles:
            if style in text_lower:
                info["styles"].append(style)
        
        # 시즌
        seasons = [("spring", "봄"), ("summer", "여름"), ("fall", "가을"), ("winter", "겨울")]
        for en, ko in seasons:
            if en in text_lower:
                info["seasons"].append({"en": en, "ko": ko})
        
        return info
    
    def _extract_tech_info(self, text: str) -> Dict:
        """IT/테크 정보 추출"""
        info = {"specs": {}, "brands": [], "products": [], "features": [], "prices": []}
        
        text_lower = text.lower()
        
        # 스펙 추출
        # RAM
        ram_match = re.search(r'(\d+)\s*GB\s*(?:RAM|memory|메모리)', text, re.I)
        if ram_match:
            info["specs"]["ram"] = f"{ram_match.group(1)}GB"
        
        # 저장용량
        storage_match = re.search(r'(\d+)\s*(GB|TB)\s*(?:storage|SSD|HDD|저장)', text, re.I)
        if storage_match:
            info["specs"]["storage"] = f"{storage_match.group(1)}{storage_match.group(2)}"
        
        # 화면
        screen_match = re.search(r'(\d+\.?\d*)\s*(?:inch|인치|")\s*(?:display|screen|화면)?', text, re.I)
        if screen_match:
            info["specs"]["screen"] = f"{screen_match.group(1)}인치"
        
        # 배터리
        battery_match = re.search(r'(\d+)\s*mAh', text, re.I)
        if battery_match:
            info["specs"]["battery"] = f"{battery_match.group(1)}mAh"
        
        # 프로세서
        processor_patterns = [
            r'(M[1-4](?:\s*Pro|\s*Max|\s*Ultra)?)',
            r'(Snapdragon\s*\d+)',
            r'(Intel\s*Core\s*i[3579])',
            r'(AMD\s*Ryzen\s*\d)',
            r'(A\d{2}\s*Bionic)',
        ]
        for pattern in processor_patterns:
            match = re.search(pattern, text, re.I)
            if match:
                info["specs"]["processor"] = match.group(1)
                break
        
        # 브랜드
        brands = [
            "Apple", "Samsung", "Google", "Microsoft", "Sony", "LG", "Huawei",
            "Xiaomi", "OnePlus", "ASUS", "Dell", "HP", "Lenovo", "Acer"
        ]
        for brand in brands:
            if brand.lower() in text_lower:
                info["brands"].append(brand)
        
        # 제품 유형
        products = [
            ("smartphone", "스마트폰"), ("laptop", "노트북"), ("tablet", "태블릿"),
            ("smartwatch", "스마트워치"), ("earbuds", "이어버드"), ("headphones", "헤드폰"),
            ("monitor", "모니터"), ("keyboard", "키보드"), ("mouse", "마우스")
        ]
        for en, ko in products:
            if en in text_lower:
                info["products"].append({"en": en, "ko": ko})
        
        # 가격
        price_match = re.search(r'\$[\d,]+(?:\.\d{2})?', text)
        if price_match:
            info["prices"].append(price_match.group())
        
        return info
    
    def _extract_crypto_info(self, text: str) -> Dict:
        """블록체인/암호화폐 정보 추출"""
        info = {"coins": [], "prices": [], "changes": [], "technologies": [], "exchanges": []}
        
        text_lower = text.lower()
        
        # 코인
        coins = [
            ("bitcoin", "BTC", "비트코인"), ("ethereum", "ETH", "이더리움"),
            ("solana", "SOL", "솔라나"), ("cardano", "ADA", "카르다노"),
            ("ripple", "XRP", "리플"), ("polkadot", "DOT", "폴카닷"),
            ("dogecoin", "DOGE", "도지코인"), ("avalanche", "AVAX", "아발란체")
        ]
        for name, symbol, ko in coins:
            if name in text_lower or symbol.lower() in text_lower:
                info["coins"].append({"name": name, "symbol": symbol, "ko": ko})
        
        # 가격
        price_patterns = [r'\$[\d,]+(?:\.\d+)?', r'[\d,]+\s*(?:USD|달러)']
        for pattern in price_patterns:
            matches = re.findall(pattern, text)
            info["prices"].extend(matches[:3])
        
        # 변동률
        change_match = re.findall(r'([+-]?\d+(?:\.\d+)?)\s*%', text)
        info["changes"] = [f"{c}%" for c in change_match[:3]]
        
        # 기술
        technologies = [
            "blockchain", "smart contract", "DeFi", "NFT", "Web3", "DAO",
            "proof of stake", "proof of work", "layer 2", "staking", "mining"
        ]
        for tech in technologies:
            if tech.lower() in text_lower:
                info["technologies"].append(tech)
        
        # 거래소
        exchanges = ["Binance", "Coinbase", "Kraken", "Upbit", "Bithumb", "FTX", "Bybit"]
        for exchange in exchanges:
            if exchange.lower() in text_lower:
                info["exchanges"].append(exchange)
        
        return info
    
    def _extract_finance_info(self, text: str) -> Dict:
        """경제/금융 정보 추출"""
        info = {"indices": [], "companies": [], "metrics": {}, "trends": []}
        
        text_lower = text.lower()
        
        # 지수
        indices = [
            ("S&P 500", "S&P 500"), ("Dow Jones", "다우존스"), ("NASDAQ", "나스닥"),
            ("KOSPI", "코스피"), ("KOSDAQ", "코스닥"), ("Nikkei", "니케이")
        ]
        for en, ko in indices:
            if en.lower() in text_lower:
                info["indices"].append({"en": en, "ko": ko})
        
        # 지표
        gdp_match = re.search(r'GDP[:\s]+([+-]?\d+(?:\.\d+)?)\s*%', text, re.I)
        if gdp_match:
            info["metrics"]["gdp"] = f"{gdp_match.group(1)}%"
        
        inflation_match = re.search(r'inflation[:\s]+([+-]?\d+(?:\.\d+)?)\s*%', text, re.I)
        if inflation_match:
            info["metrics"]["inflation"] = f"{inflation_match.group(1)}%"
        
        interest_match = re.search(r'interest\s*rate[:\s]+([+-]?\d+(?:\.\d+)?)\s*%', text, re.I)
        if interest_match:
            info["metrics"]["interest_rate"] = f"{interest_match.group(1)}%"
        
        # 트렌드 키워드
        trends = ["bull market", "bear market", "recession", "inflation", "deflation", "rally", "correction"]
        for trend in trends:
            if trend in text_lower:
                info["trends"].append(trend)
        
        return info
    
    def _extract_coffee_info(self, text: str) -> Dict:
        """커피 정보 추출"""
        info = {"origins": [], "roasts": [], "methods": [], "flavors": [], "beans": []}
        
        text_lower = text.lower()
        
        # 원산지
        origins = [
            ("Ethiopia", "에티오피아"), ("Colombia", "콜롬비아"), ("Brazil", "브라질"),
            ("Kenya", "케냐"), ("Guatemala", "과테말라"), ("Costa Rica", "코스타리카"),
            ("Indonesia", "인도네시아"), ("Vietnam", "베트남"), ("Yemen", "예멘")
        ]
        for en, ko in origins:
            if en.lower() in text_lower:
                info["origins"].append({"en": en, "ko": ko})
        
        # 로스팅
        roasts = [
            ("light roast", "라이트 로스트"), ("medium roast", "미디엄 로스트"),
            ("dark roast", "다크 로스트"), ("espresso roast", "에스프레소 로스트")
        ]
        for en, ko in roasts:
            if en in text_lower:
                info["roasts"].append({"en": en, "ko": ko})
        
        # 추출법
        methods = [
            ("pour over", "푸어오버"), ("french press", "프렌치프레스"),
            ("espresso", "에스프레소"), ("cold brew", "콜드브루"),
            ("aeropress", "에어로프레스"), ("chemex", "케멕스"), ("v60", "V60")
        ]
        for en, ko in methods:
            if en in text_lower:
                info["methods"].append({"en": en, "ko": ko})
        
        # 풍미
        flavors = [
            ("fruity", "과일향"), ("floral", "꽃향"), ("chocolate", "초콜릿"),
            ("nutty", "견과류"), ("caramel", "캐러멜"), ("citrus", "시트러스"),
            ("berry", "베리"), ("honey", "꿀"), ("vanilla", "바닐라")
        ]
        for en, ko in flavors:
            if en in text_lower:
                info["flavors"].append({"en": en, "ko": ko})
        
        return info
    
    def _extract_fitness_info(self, text: str) -> Dict:
        """피트니스 정보 추출"""
        info = {"exercises": [], "body_parts": [], "equipment": [], "metrics": {}, "nutrition": []}
        
        text_lower = text.lower()
        
        # 운동
        exercises = [
            ("squat", "스쿼트"), ("deadlift", "데드리프트"), ("bench press", "벤치프레스"),
            ("push-up", "푸시업"), ("pull-up", "풀업"), ("plank", "플랭크"),
            ("lunge", "런지"), ("burpee", "버피"), ("running", "러닝"), ("yoga", "요가")
        ]
        for en, ko in exercises:
            if en in text_lower:
                info["exercises"].append({"en": en, "ko": ko})
        
        # 부위
        body_parts = [
            ("chest", "가슴"), ("back", "등"), ("shoulders", "어깨"), ("arms", "팔"),
            ("legs", "다리"), ("core", "코어"), ("glutes", "엉덩이"), ("abs", "복근")
        ]
        for en, ko in body_parts:
            if en in text_lower:
                info["body_parts"].append({"en": en, "ko": ko})
        
        # 장비
        equipment = ["dumbbell", "barbell", "kettlebell", "resistance band", "treadmill", "yoga mat"]
        for eq in equipment:
            if eq in text_lower:
                info["equipment"].append(eq)
        
        # 수치
        reps_match = re.search(r'(\d+)\s*(?:reps|회)', text, re.I)
        if reps_match:
            info["metrics"]["reps"] = reps_match.group(1)
        
        sets_match = re.search(r'(\d+)\s*(?:sets|세트)', text, re.I)
        if sets_match:
            info["metrics"]["sets"] = sets_match.group(1)
        
        # 영양
        nutrition = ["protein", "carbs", "calories", "creatine", "BCAA", "pre-workout"]
        for n in nutrition:
            if n.lower() in text_lower:
                info["nutrition"].append(n)
        
        return info
    
    def _extract_travel_info(self, text: str) -> Dict:
        """여행 정보 추출"""
        info = {"destinations": [], "activities": [], "accommodations": [], "transport": [], "budget": {}}
        
        text_lower = text.lower()
        
        # 활동
        activities = [
            ("hiking", "하이킹"), ("swimming", "수영"), ("diving", "다이빙"),
            ("sightseeing", "관광"), ("shopping", "쇼핑"), ("camping", "캠핑"),
            ("surfing", "서핑"), ("skiing", "스키")
        ]
        for en, ko in activities:
            if en in text_lower:
                info["activities"].append({"en": en, "ko": ko})
        
        # 숙소
        accommodations = ["hotel", "hostel", "airbnb", "resort", "guesthouse", "villa"]
        for acc in accommodations:
            if acc in text_lower:
                info["accommodations"].append(acc)
        
        # 교통
        transport = ["flight", "train", "bus", "car rental", "taxi", "subway"]
        for tr in transport:
            if tr in text_lower:
                info["transport"].append(tr)
        
        # 예산
        price_match = re.search(r'\$[\d,]+', text)
        if price_match:
            info["budget"]["mentioned"] = price_match.group()
        
        duration_match = re.search(r'(\d+)\s*(?:day|night|일|박)', text, re.I)
        if duration_match:
            info["budget"]["duration"] = duration_match.group()
        
        return info
    
    def _extract_health_info(self, text: str) -> Dict:
        """건강 정보 추출"""
        info = {"conditions": [], "treatments": [], "symptoms": [], "prevention": [], "nutrients": []}
        
        text_lower = text.lower()
        
        # 증상
        symptoms = [
            "headache", "fatigue", "fever", "pain", "inflammation", "insomnia",
            "anxiety", "stress", "nausea", "dizziness"
        ]
        for symptom in symptoms:
            if symptom in text_lower:
                info["symptoms"].append(symptom)
        
        # 영양소
        nutrients = [
            ("vitamin d", "비타민D"), ("vitamin c", "비타민C"), ("omega-3", "오메가3"),
            ("calcium", "칼슘"), ("iron", "철분"), ("zinc", "아연"),
            ("magnesium", "마그네슘"), ("probiotics", "프로바이오틱스")
        ]
        for en, ko in nutrients:
            if en in text_lower:
                info["nutrients"].append({"en": en, "ko": ko})
        
        # 예방
        prevention = ["exercise", "sleep", "hydration", "diet", "meditation", "vaccination"]
        for p in prevention:
            if p in text_lower:
                info["prevention"].append(p)
        
        return info
    
    def _extract_book_info(self, text: str) -> Dict:
        """도서 정보 추출"""
        info = {"authors": [], "genres": [], "themes": [], "awards": [], "ratings": {}}
        
        text_lower = text.lower()
        
        # 장르
        genres = [
            ("fiction", "소설"), ("non-fiction", "논픽션"), ("mystery", "미스터리"),
            ("romance", "로맨스"), ("thriller", "스릴러"), ("fantasy", "판타지"),
            ("science fiction", "SF"), ("biography", "전기"), ("self-help", "자기계발")
        ]
        for en, ko in genres:
            if en in text_lower:
                info["genres"].append({"en": en, "ko": ko})
        
        # 수상
        awards = ["Pulitzer", "Booker", "Nobel", "National Book Award", "Hugo", "Nebula"]
        for award in awards:
            if award.lower() in text_lower:
                info["awards"].append(award)
        
        # 평점
        rating_match = re.search(r'(\d(?:\.\d)?)\s*/\s*5|(\d(?:\.\d)?)\s*(?:stars?|점)', text, re.I)
        if rating_match:
            info["ratings"]["score"] = rating_match.group(1) or rating_match.group(2)
        
        return info
    
    def _extract_gaming_info(self, text: str) -> Dict:
        """게임 정보 추출"""
        info = {"platforms": [], "genres": [], "developers": [], "ratings": {}, "features": []}
        
        text_lower = text.lower()
        
        # 플랫폼
        platforms = [
            ("PlayStation", "플레이스테이션"), ("Xbox", "엑스박스"), ("Nintendo", "닌텐도"),
            ("PC", "PC"), ("Steam", "스팀"), ("mobile", "모바일")
        ]
        for en, ko in platforms:
            if en.lower() in text_lower:
                info["platforms"].append({"en": en, "ko": ko})
        
        # 장르
        genres = [
            ("RPG", "RPG"), ("FPS", "FPS"), ("action", "액션"), ("adventure", "어드벤처"),
            ("strategy", "전략"), ("puzzle", "퍼즐"), ("racing", "레이싱"), ("sports", "스포츠")
        ]
        for en, ko in genres:
            if en.lower() in text_lower:
                info["genres"].append({"en": en, "ko": ko})
        
        # 기능
        features = ["multiplayer", "online", "co-op", "single player", "open world", "VR"]
        for feature in features:
            if feature.lower() in text_lower:
                info["features"].append(feature)
        
        # 평점
        metacritic_match = re.search(r'metacritic[:\s]+(\d+)', text, re.I)
        if metacritic_match:
            info["ratings"]["metacritic"] = metacritic_match.group(1)
        
        return info
    
    def _extract_pet_info(self, text: str) -> Dict:
        """반려동물 정보 추출"""
        info = {"animals": [], "breeds": [], "care": [], "health": [], "products": []}
        
        text_lower = text.lower()
        
        # 동물
        animals = [("dog", "강아지"), ("cat", "고양이"), ("bird", "새"), ("fish", "물고기"), ("rabbit", "토끼")]
        for en, ko in animals:
            if en in text_lower:
                info["animals"].append({"en": en, "ko": ko})
        
        # 케어
        care = ["grooming", "training", "feeding", "walking", "vaccination", "neutering"]
        for c in care:
            if c in text_lower:
                info["care"].append(c)
        
        # 건강
        health = ["diet", "exercise", "vet", "checkup", "medication", "supplements"]
        for h in health:
            if h in text_lower:
                info["health"].append(h)
        
        return info
    
    def _extract_food_info(self, text: str) -> Dict:
        """음식/레시피 정보 추출"""
        info = {"ingredients": [], "techniques": [], "cuisines": [], "nutrition": {}, "time": {}}
        
        text_lower = text.lower()
        
        # 조리법
        techniques = [
            ("baking", "베이킹"), ("grilling", "그릴"), ("frying", "튀김"),
            ("steaming", "찜"), ("roasting", "로스팅"), ("sautéing", "볶음")
        ]
        for en, ko in techniques:
            if en in text_lower:
                info["techniques"].append({"en": en, "ko": ko})
        
        # 요리 종류
        cuisines = [
            ("Korean", "한식"), ("Japanese", "일식"), ("Chinese", "중식"),
            ("Italian", "이탈리안"), ("Mexican", "멕시칸"), ("Thai", "태국")
        ]
        for en, ko in cuisines:
            if en.lower() in text_lower:
                info["cuisines"].append({"en": en, "ko": ko})
        
        # 시간
        time_match = re.search(r'(\d+)\s*(?:minutes?|mins?|분)', text, re.I)
        if time_match:
            info["time"]["cooking"] = f"{time_match.group(1)}분"
        
        # 칼로리
        cal_match = re.search(r'(\d+)\s*(?:calories?|kcal|칼로리)', text, re.I)
        if cal_match:
            info["nutrition"]["calories"] = cal_match.group(1)
        
        return info
    
    def _extract_parenting_info(self, text: str) -> Dict:
        """육아 정보 추출"""
        info = {"ages": [], "milestones": [], "products": [], "activities": [], "health": []}
        
        text_lower = text.lower()
        
        # 연령
        age_patterns = [
            (r'newborn|신생아', "신생아"),
            (r'(\d+)\s*month', "개월"),
            (r'(\d+)\s*year\s*old', "세"),
            (r'toddler|유아', "유아"),
            (r'infant|영아', "영아"),
        ]
        for pattern, label in age_patterns:
            match = re.search(pattern, text, re.I)
            if match:
                info["ages"].append({"match": match.group(), "label": label})
        
        # 발달 단계
        milestones = [
            ("crawling", "기어다니기"), ("walking", "걷기"), ("talking", "말하기"),
            ("potty training", "배변훈련"), ("teething", "이앓이"), ("weaning", "이유식")
        ]
        for en, ko in milestones:
            if en in text_lower:
                info["milestones"].append({"en": en, "ko": ko})
        
        # 제품
        products = ["stroller", "car seat", "crib", "diaper", "formula", "bottle", "pacifier"]
        for p in products:
            if p in text_lower:
                info["products"].append(p)
        
        return info


def enrich_article(article: Dict, topic: str) -> Dict:
    """기사에 추출된 정보 추가"""
    extractor = ContentExtractor(topic)
    enriched_data = extractor.extract(article)
    article["enriched"] = enriched_data
    return article
