# -*- coding: utf-8 -*-
"""
Enhanced crawler - API 연동 + 정보 추출
"""
import os
import re
import json
import random
import logging
import requests
from typing import List, Dict, Tuple, Optional
from datetime import datetime
from urllib.parse import quote_plus
import feedparser

# ===== 레전드 감독 리스트 =====
LEGEND_DIRECTORS = [
    "christopher nolan", "quentin tarantino", "martin scorsese", 
    "steven spielberg", "david fincher", "denis villeneuve",
    "ridley scott", "james cameron", "peter jackson", "tim burton",
    "coen brothers", "wes anderson", "guillermo del toro",
    "stanley kubrick", "alfred hitchcock", "akira kurosawa",
    "hayao miyazaki", "bong joon-ho", "park chan-wook",
    "wong kar-wai", "ang lee", "zhang yimou", "clint eastwood",
    "francis ford coppola", "woody allen", "paul thomas anderson",
    "darren aronofsky", "terrence malick", "david lynch",
    "spike lee", "michael mann", "tony scott", "sam mendes",
    "alfonso cuaron", "alejandro inarritu", "george miller",
]

# ===== 클래식 영화 리스트 =====
CLASSIC_MOVIES = [
    "godfather", "shawshank", "pulp fiction", "fight club",
    "inception", "interstellar", "dark knight", "matrix",
    "forrest gump", "schindler", "goodfellas", "psycho",
    "citizen kane", "casablanca", "gone with the wind",
    "2001 space odyssey", "clockwork orange", "shining",
    "blade runner", "alien", "terminator", "back to the future",
    "star wars", "lord of the rings", "jurassic park",
    "titanic", "avatar", "gladiator", "braveheart",
    "parasite", "oldboy", "spirited away", "princess mononoke",
]


def _is_classic_movie(title: str, director: str, year: str) -> bool:
    """클래식/레전드 영화인지 확인"""
    if not title:
        return False
    
    title_lower = title.lower()
    director_lower = director.lower() if director else ""
    
    # 1. 클래식 영화 리스트에 있으면 True
    if any(classic in title_lower for classic in CLASSIC_MOVIES):
        return True
    
    # 2. 레전드 감독이면 True
    if any(legend in director_lower for legend in LEGEND_DIRECTORS):
        return True
    
    # 3. 오래된 영화면 True (2000년 이전)
    if year:
        try:
            year_int = int(year[:4])
            if year_int < 2000:
                return True
        except:
            pass
    
    return False


def _get_director_context(director: str) -> str:
    """감독별 추가 컨텍스트"""
    if not director:
        return ""
    
    director_lower = director.lower()
    
    # 유명 감독별 정보
    director_info = {
        "christopher nolan": "시간과 현실의 마술사. 'Inception', 'Interstellar', 'Tenet' 등 지적 블록버스터의 대명사. IMAX와 실제 촬영에 대한 집착으로 유명.",
        "quentin tarantino": "대사와 폭력의 미학. 비선형 서사, 팝 컬처 레퍼런스, 그리고 잊을 수 없는 사운드트랙. 영화광을 위한 영화를 만든다.",
        "martin scorsese": "미국 영화의 거장. 'Taxi Driver', 'Goodfellas', 'The Departed' 등 범죄 드라마의 교과서를 썼다.",
        "steven spielberg": "블록버스터의 아버지. 'Jaws', 'E.T.', 'Jurassic Park', 'Schindler's List' - 장르를 가리지 않는 천재.",
        "david fincher": "어둠 속의 완벽주의자. 'Se7en', 'Fight Club', 'Zodiac' - 불안한 분위기와 치밀한 연출의 대가.",
        "denis villeneuve": "현대 SF의 새 지평. 'Arrival', 'Blade Runner 2049', 'Dune' - 거대한 스케일과 깊은 사유.",
        "stanley kubrick": "완벽주의의 대명사. '2001: A Space Odyssey', 'A Clockwork Orange', 'The Shining' - 모든 장르에서 걸작을 남긴 전설.",
        "alfred hitchcock": "서스펜스의 거장. 'Psycho', 'Vertigo', 'Rear Window' - 스릴러 장르를 정의한 감독.",
        "akira kurosawa": "일본 영화의 황제. '7인의 사무라이', '라쇼몽' - 서양 영화에도 지대한 영향을 끼친 거장.",
        "hayao miyazaki": "애니메이션의 신. '센과 치히로', '이웃집 토토로' - 상상력과 따뜻함이 공존하는 세계.",
        "bong joon-ho": "'기생충'으로 오스카 역사를 쓴 감독. 장르를 넘나드는 사회 비판과 블랙 코미디의 대가.",
        "park chan-wook": "'올드보이'의 감독. 복수 3부작으로 한국 영화의 위상을 높였다. 미학적 폭력의 거장.",
        "wong kar-wai": "'화양연화', '중경삼림'. 홍콩 느와르와 로맨스의 시적 표현. 독특한 색감과 슬로모션.",
        "ridley scott": "'Blade Runner', 'Gladiator', 'Alien'. SF와 역사극 모두에서 비주얼의 극한을 보여준다.",
        "james cameron": "'Titanic', 'Avatar', 'Terminator'. 기술 혁신과 흥행의 왕. 박스오피스 역사를 다시 쓴 감독.",
        "francis ford coppola": "'대부' 3부작. 미국 영화 역사상 가장 위대한 시리즈를 만든 거장.",
        "wes anderson": "'Grand Budapest Hotel', 'Moonrise Kingdom'. 대칭 구도와 파스텔 색감. 독보적인 비주얼 스타일.",
        "guillermo del toro": "'Pan's Labyrinth', 'The Shape of Water'. 다크 판타지와 괴물에 대한 사랑. 오스카 감독상 수상.",
    }
    
    for known_director, info in director_info.items():
        if known_director in director_lower:
            return info
    
    return ""

# ===== 클래식/레전드 아티스트 판별 =====
LEGEND_ARTISTS = [
    "beatles", "queen", "pink floyd", "led zeppelin", "miles davis",
    "john coltrane", "bob dylan", "david bowie", "michael jackson",
    "prince", "stevie wonder", "aretha franklin", "marvin gaye",
    "elvis", "rolling stones", "nirvana", "radiohead", "u2",
    "coldplay", "oasis", "eric clapton", "jimi hendrix", "the doors",
    "frank sinatra", "louis armstrong", "ella fitzgerald", "billie holiday",
    "nina simone", "ray charles", "james brown", "whitney houston",
    "mariah carey", "celine dion", "elton john", "billy joel",
    "fleetwood mac", "eagles", "beach boys", "simon & garfunkel",
]

def is_classic_artist(artist: str) -> bool:
    """클래식/레전드 아티스트인지 확인"""
    if not artist:
        return False
    artist_lower = artist.lower()
    return any(legend in artist_lower for legend in LEGEND_ARTISTS)


def get_artist_context(artist: str, song_title: str) -> str:
    """아티스트별 추가 컨텍스트"""
    if not artist:
        return ""
    
    artist_lower = artist.lower()
    
    # 유명 아티스트별 정보
    artist_info = {
        "miles davis": "재즈의 전설. 'Kind of Blue'는 역사상 가장 많이 팔린 재즈 앨범. 모달 재즈를 개척하고, 쿨 재즈, 퓨전까지 장르를 넘나든 혁신가.",
        "the beatles": "록 역사를 바꾼 밴드. 스튜디오 기법의 혁신, 팝음악의 예술화. 'Sgt. Pepper's'는 컨셉 앨범의 시작.",
        "queen": "프레디 머큐리의 압도적 보컬과 브라이언 메이의 기타. 'Bohemian Rhapsody'는 록 오페라의 정점.",
        "pink floyd": "프로그레시브 록의 대명사. 'The Dark Side of the Moon'은 차트에 937주 머문 전설. 앨범아트도 아이콘.",
        "led zeppelin": "하드록의 선구자. 지미 페이지의 리프는 교과서. 'Stairway to Heaven'은 록 역사 최고의 곡 중 하나.",
        "david bowie": "끊임없는 변신의 아이콘. 글램록부터 일렉트로닉까지. 음악과 비주얼 모두 혁명적.",
        "michael jackson": "팝의 황제. 'Thriller'는 역사상 가장 많이 팔린 앨범. 뮤직비디오를 예술의 경지로.",
        "nirvana": "그런지의 탄생. 'Smells Like Teen Spirit'은 90년대 록의 상징. 커트 코베인의 영향력은 여전히.",
        "radiohead": "'OK Computer'로 록의 미래를 제시. 끊임없는 실험과 진화. 'Kid A'는 일렉트로니카와 록의 융합.",
    }
    
    for known_artist, info in artist_info.items():
        if known_artist in artist_lower:
            return f"\n\n🏆 **Artist Legend Note:**\n{info}\n"
    
    return ""

# 크롤링 설정 (성공률 + 수량 대폭 강화)
MIN_TEXT_LENGTH = 30  # 더 낮춤 - 성공률 증가
MIN_TITLE_LENGTH = 3  # 더 낮춤 - 성공률 증가
MAX_ARTICLES_PER_FEED = 50  # 피드당 최대 기사 수 증가
RETRY_COUNT = 5  # 재시도 횟수 증가
REQUEST_TIMEOUT = 25  # 타임아웃 증가

# 콘텐츠 확장 배율
CONTENT_MULTIPLIER = 2.0  # 콘텐츠 2배
CRAWL_MULTIPLIER = 2.5  # 크롤링 요청 2.5배

logger = logging.getLogger(__name__)

# API 클라이언트 import
try:
    from crawler.api_clients import (
        KBeautyClient, TechClient, BlockchainClient, BookClient,
        GamingClient, FoodClient, FitnessClient, TravelClient,
        HealthClient, PetsClient, EconomyClient, FashionClient,
        ParentingClient, CoffeeClient, WorldNewsClient  # ← 추가!
    )
    API_CLIENTS_AVAILABLE = True
except ImportError:
    API_CLIENTS_AVAILABLE = False
    logger.warning("API clients not available")

# 다국어 소스 import
try:
    from crawler.multilingual_sources import get_multilingual_feeds, get_search_queries, MULTILINGUAL_RSS
    MULTILINGUAL_AVAILABLE = True
except ImportError:
    MULTILINGUAL_AVAILABLE = False
    logger.warning("Multilingual sources not available")

# 정보 추출기 import
try:
    from crawler.content_extractor import enrich_article, ContentExtractor
    EXTRACTOR_AVAILABLE = True
except ImportError:
    EXTRACTOR_AVAILABLE = False
    logger.warning("Content extractor not available")

_crawl_stats = {}

def get_crawl_stats() -> dict:
    return _crawl_stats.copy()

def update_crawl_stats(source: str, requested: int, received: int, used: int, articles: list = None):
    """크롤 통계 업데이트"""
    global _crawl_stats
    _crawl_stats["source"] = source
    _crawl_stats["requested"] = requested
    _crawl_stats["received"] = received
    _crawl_stats["count"] = used
    
    # 이미지 수 계산
    if articles:
        images = sum(len(a.get("images", [])) + (1 if a.get("og_image") else 0) for a in articles)
        _crawl_stats["images"] = images
    
    logger.info(f"📊 Crawl Stats: source={source}, requested={requested}, received={received}, used={used}")
    logger.info(f"   (요청 {requested}건 중 {received}건 수신, 필터링 후 {used}건 사용 - 정상)")
    

# ===== RSS 피드 설정 =====
RSS_FEEDS = {
    "k-beauty": [
        "https://www.allure.com/feed/rss",
        "https://www.byrdie.com/rss",
        "https://www.refinery29.com/en-us/beauty/rss.xml",
        "https://www.glamour.com/feed/rss",
        "https://www.cosmopolitan.com/beauty/rss",
        "https://feeds.feedburner.com/beautylish",
    ],
    "k-cafe": [
        "https://www.bonappetit.com/feed/rss",
        "https://www.seriouseats.com/rss",
        "https://feeds.feedburner.com/spaboravida",
    ],
    "fashion": [
        "https://www.vogue.com/feed/rss",
        "https://www.harpersbazaar.com/rss/all.xml/",
        "https://www.elle.com/rss/all.xml/",
        "https://www.gq.com/feed/rss",
        "https://fashionista.com/.rss/full/",
        "https://www.whowhatwear.com/rss",
    ],
    "book": [
        "https://www.theguardian.com/books/rss",
        "https://lithub.com/feed/",
        "https://bookriot.com/feed/",
        "https://www.publishersweekly.com/rss/",
    ],
    "blockchain": [
        "https://cointelegraph.com/rss",
        "https://www.coindesk.com/arc/outboundfeeds/rss/",
        "https://decrypt.co/feed",
        "https://bitcoinmagazine.com/.rss/full/",
        "https://www.theblock.co/rss.xml",
    ],
    "economy": [
        "https://feeds.bloomberg.com/markets/news.rss",
        "https://www.economist.com/finance-and-economics/rss.xml",
        "https://www.ft.com/rss/home",
        "https://feeds.reuters.com/reuters/businessNews",
        "https://www.wsj.com/xml/rss/3_7014.xml",
    ],
    "it-tech": [
        "https://www.theverge.com/rss/index.xml",
        "https://techcrunch.com/feed/",
        "https://feeds.arstechnica.com/arstechnica/technology-lab",
        "https://www.wired.com/feed/rss",
        "https://www.engadget.com/rss.xml",
        "https://feeds.feedburner.com/TechCrunch/",
    ],
    "coffee": [
        "https://www.perfectdailygrind.com/feed/",
        "https://sprudge.com/feed",
        "https://dailycoffeenews.com/feed/",
    ],
    "photo": [
        "https://petapixel.com/feed/",
        "https://www.dpreview.com/feeds/news.xml",
        "https://fstoppers.com/rss.xml",
    ],
    "travel": [
        "https://www.lonelyplanet.com/feeds/sitemap.xml",
        "https://www.cntraveler.com/feed/rss",
        "https://www.travelandleisure.com/feeds/all",
        "https://feeds.nationalgeographic.com/ng/Travel/",
    ],
    "living": [
        "https://www.architecturaldigest.com/feed/rss",
        "https://www.apartmenttherapy.com/main.rss",
        "https://www.dezeen.com/feed/",
    ],
    "health": [
        "https://www.healthline.com/rss/health-news",
        "https://www.medicalnewstoday.com/newsfeeds/rss/all",
        "https://www.webmd.com/rss/all-headlines.xml",
    ],
    "self-improvement": [
        "https://www.lifehack.org/feed",
        "https://jamesclear.com/feed",
        "https://zenhabits.net/feed/",
        "https://www.pickthebrain.com/feed/",
    ],
    "fitness": [
        "https://www.menshealth.com/rss/all.xml/",
        "https://www.womenshealthmag.com/rss/all.xml/",
        "https://breakingmuscle.com/feed/",
    ],
    "parenting": [
        "https://www.parents.com/feed/",
        "https://www.fatherly.com/rss",
        "https://www.todaysparent.com/feed/",
    ],
    "pets": [
        "https://www.akc.org/feed/",
        "https://www.petmd.com/rss/all",
        "https://cattime.com/feed",
    ],
    "food": [
        "https://www.bonappetit.com/feed/rss",
        "https://www.seriouseats.com/rss",
        "https://www.epicurious.com/feed/rss",
        "https://www.foodnetwork.com/fn-dish/rss",
    ],
    "gaming": [
        "https://www.ign.com/rss/articles",
        "https://www.gamespot.com/feeds/mashup/",
        "https://kotaku.com/rss",
        "https://www.polygon.com/rss/index.xml",
    ],
}
# ========================================
# 위치: crawler/enhanced_crawler.py
# 작업: 새 함수 추가 (파일 상단, 함수 정의 부분)
# ========================================

def generate_insight_section(topic: str, article: dict) -> str:
    """주제별 Insight 섹션 생성 - 깊이 있는 분석"""
    
    topic_lower = topic.lower()
    title = article.get("title", "")
    category = article.get("category", "trending")  # classic or trending
    
    insights = {
        "fashion": f"""
## 💡 Insight: 왜 이게 중요한가?

**트렌드 vs 스타일의 차이**

패션에서 트���드는 1-2시즌이면 사라지지만, 스타일은 10년을 간다.
{'이 클래식 아이템은 투자 가치가 있다. 5년 후에도 입을 수 있는가?' if category == 'classic' else '지금 핫하지만, 6개월 후에도 입을 수 있는지 스스로 물어보자.'}

**실행 포인트:**
1. 옷장에 이미 있는 것과 조합 가능한가?
2. 3가지 이상 다른 스타일로 연출 가능한가?
3. 가격 대비 착용 횟수 계산 (Cost Per Wear)

**연결고리:**
- 패션 → 자기표현 → 첫인상 → 기회
- 트렌드 따라가기 vs 나만의 시그니처 만들기
""",

        "tech": f"""
## 💡 Insight: 진짜 혁신인가, 마케팅인가?

**테크 제품 평가 프레임워크**

새 기술/제품이 나왔을 때 물어볼 3가지:
1. **문제 해결**: 실제로 어떤 문제를 해결하는가?
2. **대체재**: 기존에 이걸 어떻게 해결했나? 얼마나 나아졌나?
3. **지속성**: 1년 후에도 쓸 것인가?

{'빅테크 기업의 발표는 항상 검증이 필요하다. 발표 vs 실제 출시 vs 실사용 사이에는 큰 간극이 있다.' if 'apple' in title.lower() or 'google' in title.lower() else '스타트업 제품은 비전과 현재 상태를 구분해서 봐야 한다.'}

**실행 포인트:**
- 얼리어답터 리뷰 최소 3개 이상 확인
- 6개월 기다렸다 구매해도 늦지 않다
- "필요"와 "원함"을 구분하자

**연결고리:**
- 기술 → 생산성 → 시간 → 삶의 질
- 새 기술 배우기 vs 기존 도구 마스터하기
""",

        "economy": f"""
## 💡 Insight: 숫자 뒤에 숨은 이야기

**경제 뉴스 읽는 법**

헤드라인만 보면 안 되는 이유:
1. **누가 말하나**: 분석가? 기업? 정부? 각자 agenda가 있다
2. **시간 프레임**: 단기 변동 vs 장기 추세
3. **비교 대상**: 전월 대비? 전년 대비? 기준이 다르면 해석이 다르다

**실행 포인트:**
- 한 소스만 보지 말고 3개 이상 교차 확인
- 숫자보다 "왜?"에 집중
- 나의 상황에 어떻게 적용되는지 생각

**연결고리:**
- 거시경제 → 산업 → 기업 → 개인 재무
- 뉴스 → 시장 반응 → 실제 영향 (시차 존재)
""",

        "health": f"""
## 💡 Insight: 건강 정보 검증법

**건강 뉴스의 함정**

"연구 결과에 따르면..."으로 시작하는 기사 주의점:
1. **연구 규모**: 10명 대상 vs 10,000명 대상
2. **연구 기간**: 2주 vs 2년
3. **이해관계**: 누가 펀딩했나?

{'이 검증된 건강 상식은 수십 년간 연구로 뒷받침된다.' if category == 'classic' else '새로운 트렌드는 아직 장기 데이터가 부족하다. 조심스럽게 접근하자.'}

**실행 포인트:**
- 급격한 변화보다 작은 습관 변화
- 의사/전문가 상담 먼저
- 내 몸의 반응 관찰 (개인차 존재)

**연결고리:**
- 건강 → 에너지 → 생산성 → 성취
- 단기 다이어트 vs 장기 라이프스타일
""",

        "coffee": f"""
## 💡 Insight: 커피 한 잔의 가치

**커피 선택의 숨은 변수들**

좋은 커피란?
1. **원두**: 원산지, 품종, 가공법, 로스팅
2. **추출**: 물 온도, 시간, 비율
3. **상황**: 아침? 오후? 누구와? 어디서?

{'원산지 커피의 진가는 그 땅의 기후, 고도, 토양이 만들어낸 맛의 복잡성에 있다.' if category == 'classic' else '새로운 추출법은 다른 맛의 스펙트럼을 열어준다.'}

**실행 포인트:**
- 같은 원두로 다른 추출법 시도해보기
- 맛 노트 기록하는 습관
- 가격보다 신선도 (로스팅 날짜 확인)

**연결고리:**
- 커피 → 의식(ritual) → 하루의 시작 → 마음가짐
- 원두 생산자 → 로스터 → 바리스타 → 나 (공급망 이해)
""",

        "gaming": f"""
## 💡 Insight: 게임, 시간 낭비인가 투자인가?

**게임의 진짜 가치**

게임에서 얻을 수 있는 것:
1. **문제 해결력**: 복잡한 시스템 이해, 전략적 사고
2. **커뮤니티**: 전 세계 사람들과 연결
3. **스토리**: 다른 관점, 다른 세계 경험
4. **성취감**: 명확한 목표와 피드백

{'이 명작이 수십 년간 사랑받는 이유는 게임플레이의 본질에 충실하기 때문이다.' if category == 'classic' else '새 게임의 혁신이 진짜인지, 기존 것의 리스킨인지 구별하자.'}

**실행 포인트:**
- 플레이 시간 설정하고 지키기
- "왜 이 게임을 하는가?" 스스로 질문
- 게임에서 배운 것 현실에 적용해보기

**연결고리:**
- 게임 → 스토리텔링 → 영화/드라마/책
- 게임 커뮤니티 → 사회적 연결 → 협업 경험
""",

        "travel": f"""
## 💡 Insight: 여행의 진짜 목적

**여행 계획의 본질**

인스타 사진이 목적인가, 경험이 목적인가?
1. **Why**: 왜 이 장소인가? 뭘 얻고 싶은가?
2. **How**: 어떻게 여행할 것인가? (패키지 vs 자유)
3. **What**: 뭘 가져갈 것인가? (기억, 배움, 관계)

{'이 절경은 수천 년간 사람들에게 경외감을 줬다. 그 앞에 서면 왜인지 알게 된다.' if category == 'classic' else '트렌디한 여행지는 혼잡할 수 있다. 오프시즌을 노려보자.'}

**실행 포인트:**
- 여행 전 그 장소의 역사/문화 공부
- "꼭 해��� 할 것" 3개만 정하기
- 계획되지 않은 시간 남겨두기

**연결고리:**
- 여행 → 관점 확장 → 일상의 감사
- 낯선 곳 → 적응력 → 성장
""",

        "book": f"""
## 💡 Insight: 독서의 복리 효과

**책 선택과 읽기의 기술**

많이 읽는 것 vs 깊이 읽는 것:
1. **선택**: 왜 이 책인가? 지금 내게 필요한가?
2. **읽기**: 수동적 읽기 vs 질문하며 읽기
3. **적용**: 읽은 것 중 1가지라도 실행

{'이 클래식이 수십 년간 읽히는 이유는 보편적 진실을 담고 있기 때문이다.' if category == 'classic' else '베스트셀러라고 다 좋은 건 아니다. 리뷰보다 목차와 첫 장을 읽어보자.'}

**실행 포인트:**
- 읽기 전: "이 책에서 뭘 얻고 싶은가?" 적기
- 읽는 중: 밑줄/메모하며 대화하듯 읽기
- 읽은 후: 핵심 3가지 요약 + 1가지 실행

**연결고리:**
- 독서 → 사고 확장 → 글쓰기 → 생각 정리
- 다른 사람의 인생 경험 → 나의 선택에 반영
""",

        "parenting": f"""
## 💡 Insight: 육아의 본질

**완벽한 부모는 없다**

육아 정보의 홍수 속에서:
1. **필터링**: 모든 조언이 내 아이에게 맞지 않다
2. **관찰**: 전문가보다 내가 내 아이를 더 잘 안다
3. **유연성**: 어제 맞았던 게 오늘은 안 맞을 수 있다

{'이 발달 단계 지식은 수십 년 연구로 검증됐지만, 개인차가 있음을 기억하자.' if category == 'classic' else '새로운 육아 트렌드는 좋은 아이디어일 수 있지만, 장기 데이터는 부족하다.'}

**실행 포인트:**
- 비교하지 않기 (다른 아이, SNS 속 부모)
- 완벽하려 하지 말고 "충분히 좋은" 부모 되기
- 나의 웰빙도 아이의 웰빙

**연결고리:**
- 육아 → 내 어린 시절 돌아보기 → 치유
- 아이 성장 → 나의 성장 (함께 배우기)
""",

        "pets": f"""
## 💡 Insight: 반려동물과의 관계

**입양 전 알아야 할 진실**

귀여움 뒤에 있는 현실:
1. **시간**: 매일 산책, 놀이, 케어에 얼마나 쓸 수 있나?
2. **비용**: 사료, 의료, 용품... 월 평균 비용 계산
3. **변화**: 여행, 이사, 결혼... 생활 변화에 어떻게 대응?

{'이 인기 품종의 특성을 이해하면 더 행복한 동거가 가능하다.' if category == 'classic' else '펫테크 제품은 편리하지만 진짜 교감을 대체할 순 없다.'}

**실행 포인트:**
- 입양 전 최소 1개월 고민 기간
- 보호소 방문/봉사로 현실 체험
- 10-15년 함께할 준비 됐는지 자문

**연결고리:**
- 반려동물 → 책임감 → 루틴 → 정서적 안정
- 동물 이해 → 비언어적 소통 → 공감 능력
""",

        "blockchain": f"""
## 💡 Insight: 크립토, 투기인가 투자인가?

**건강한 접근법**

FOMO와 FUD 사이에서:
1. **이해**: 투자 전 기술/프로젝트 이해했나?
2. **리스크**: 잃어도 되는 돈인가?
3. **시간**: 단타인가 장기 보유인가?

{'비트코인/이더리움 같은 메이저 코인은 변동성이 있지만 수년간 검증됐다.' if category == 'major' else '신규 코인/밈코인은 99%가 0이 될 수 있음을 인지하자.'}

**실행 포인트:**
- 전체 자산의 5-10% 이내로 제한
- "이걸 왜 사는가?" 한 문장으로 설명 못하면 사지 않기
- 남의 추천 절대 믿지 않기 (DYOR)

**연결고리:**
- 블록체인 기술 → 탈중앙화 → 새로운 경제 시스템
- 투기 vs 투자 vs 기술 이해
""",

        "k-beauty": f"""
## 💡 Insight: 스킨케어의 본질

**제품보다 중요한 것들**

화장품 마케팅의 함정:
1. **성분**: 과학적으로 검증된 성분인가?
2. **순서**: 바르는 순서와 조합이 효과에 영향
3. **일관성**: 1주일 써보고 안 된다고 버리지 않기

{'히알루론산, 레티놀 같은 검증된 성분에 집중하자. 수십 년 연구 데이터가 있다.' if category == 'classic' else '새 트렌드 성분은 효과가 있을 수 있지만 장기 데이터는 부족하다.'}

**실행 포인트:**
- 기본에 충실: 세안 → 보습 → 자외선 차단
- 한 번에 하나씩 바꾸기 (뭐가 효과인지 알려면)
- 피부과 전문의 상담 (심각한 고민이라면)

**연결고리:**
- 스킨케어 → 셀프케어 → 자기 관리 루틴
- 외모 관리 → 자신감 → 사회적 상호작용
""",

        "food": f"""
## 💡 Insight: 요리의 진짜 가치

**레시피 그 이상**

요리가 주는 것:
1. **건강**: 뭘 먹는지 100% 통제
2. **경제**: 외식 대비 1/3 비용
3. **창의성**: 레시피 변형, 나만의 버전
4. **관계**: 함께 먹는 것의 의미

{'이 클래식 요리를 마스터하면 변형이 무한하다. 기본기가 실력이다.' if category == 'classic' else '트렌디한 레시피는 재미있지만, 매일 해먹기엔 복잡할 수 있다.'}

**실행 포인트:**
- 주 1회 새 레시피 도전
- 실패해도 OK, 다음에 뭘 바꿀지 메모
- 냉장고에 있는 것으로 만들어보기

**연결고리:**
- 요리 → 과학 (화학 반응, 온도, 시간)
- 음식 문화 → 역사 → 지리 → 경제
""",

        "fitness": f"""
## 💡 Insight: 운동의 지속가능성

**3개월 후에도 하고 있을 운동**

운동 선택의 기준:
1. **즐거움**: 싫으면 안 하게 된다
2. **접근성**: 너무 멀거나 비싸면 핑계가 생긴다
3. **현실성**: 주 5회 계획보다 주 2회 실행

{'이 기본 운동들(스쿼트, 푸시업 등)은 어디서든 할 수 있고 효과가 검증됐다.' if category == 'classic' else '새로운 운동 트렌드는 재미있지만, 기본기 없이 시작하면 부상 위험이 있다.'}

**실행 포인트:**
- 완벽한 계획 < 불완전한 실행
- 작게 시작: 5분이라도 매일
- 운동 파트너나 기록으로 책임감 만들기

**연결고리:**
- 운동 → 에너지 → 집중력 → 업무 성과
- 신체 → 정신 (운동의 정신 건강 효과)
""",
    }
    
    # 주제 매칭
    for key, insight in insights.items():
        if key in topic_lower:
            return insight
    
    # 기본 Insight
    return f"""
## 💡 Insight: 정보를 지혜로 바꾸기

**이 정보가 나에게 의미하는 것**

정보 과잉 시대에 중요한 질문:
1. **So What?**: 이게 나한테 왜 중요한가?
2. **Now What?**: 이걸 알았으니 뭘 할 건가?
3. **What If?**: 이게 맞다면/틀리다면 어떻게 되나?

**실행 포인트:**
- 읽은 것 중 1가지만 오늘 적용
- 3일 후 다시 보고 여전히 중요한지 확인
- 다른 사람과 대화해서 관점 확장

**연결고리:**
- 정보 → 지식 → 지혜 (시간과 경험 필요)
- 혼자 아는 것 → 함께 나누는 것
"""

def fetch_additional_content(topic: str, base_article: dict, multiplier: float = 2.0) -> dict:
    """기사에 추가 콘텐츠를 크롤링해서 붙이기"""
    
    title = base_article.get("title", "")
    existing_text = base_article.get("text", "")
    
    additional_content = []
    
    # 1. 관련 뉴스 RSS 크롤링
    topic_feeds = RSS_FEEDS.get(topic.lower().replace(" ", "-"), [])
    if not topic_feeds:
        # 폴백 피드
        topic_feeds = [
            "https://www.theverge.com/rss/index.xml",
            "https://techcrunch.com/feed/",
        ]
    
    for feed_url in topic_feeds[:3]:
        try:
            articles = fetch_rss_articles(feed_url, max_articles=5)
            for art in articles:
                art_text = art.get("text", "") or art.get("description", "")
                if art_text and len(art_text) > 100:
                    # 제목이 다른 기사만 추가 (중복 방지)
                    if art.get("title", "").lower() != title.lower():
                        additional_content.append({
                            "title": art.get("title", ""),
                            "text": art_text[:800],
                            "source": art.get("domain", ""),
                            "url": art.get("url", ""),
                        })
                        if len(additional_content) >= 3:
                            break
        except:
            continue
        
        if len(additional_content) >= 3:
            break
    
    # 2. 위키피디아 관련 정보 크롤링
    wiki_content = fetch_wikipedia_content(title, topic)
    if wiki_content:
        additional_content.append({
            "title": "Background Information",
            "text": wiki_content,
            "source": "Wikipedia",
            "url": "",
        })
    
    # 3. Reddit 토론 크롤링
    reddit_discussions = fetch_reddit_discussions(title, topic, limit=2)
    additional_content.extend(reddit_discussions)
    
    # 추가 콘텐츠를 기존 텍스트에 병합
    if additional_content:
        extended_text = existing_text
        
        extended_text += "\n\n---\n\n## 🔍 Related Insights\n\n"
        
        for i, content in enumerate(additional_content[:4]):
            if content.get("title"):
                extended_text += f"### {content['title']}\n\n"
            if content.get("text"):
                extended_text += f"{content['text']}\n\n"
            if content.get("source"):
                extended_text += f"*Source: {content['source']}*\n\n"
        
        base_article["text"] = extended_text
        base_article["additional_sources"] = len(additional_content)
        
        logger.info(f"[{topic}] Extended article with {len(additional_content)} additional sources")
    
    return base_article


def fetch_wikipedia_content(title: str, topic: str) -> str:
    """위키피디아에서 관련 정보 크롤링"""
    try:
        # 검색어 구성
        search_terms = [title]
        if topic:
            search_terms.append(topic.replace("-", " "))
        
        for term in search_terms:
            try:
                # 위키피디아 API
                url = "https://en.wikipedia.org/api/rest_v1/page/summary/" + quote_plus(term)
                headers = {"User-Agent": "Mozilla/5.0"}
                
                resp = requests.get(url, headers=headers, timeout=10)
                if resp.status_code == 200:
                    data = resp.json()
                    extract = data.get("extract", "")
                    if extract and len(extract) > 100:
                        return extract[:1500]
            except:
                continue
        
        return ""
    except Exception as e:
        logger.debug(f"Wikipedia fetch failed: {e}")
        return ""


def fetch_reddit_discussions(title: str, topic: str, limit: int = 2) -> List[Dict]:
    """Reddit에서 관련 토론 크롤링"""
    discussions = []
    
    try:
        query = f"{title} {topic}".strip()[:50]
        url = f"https://www.reddit.com/search.json?q={quote_plus(query)}&sort=relevance&limit={limit * 3}"
        headers = {"User-Agent": "Mozilla/5.0 (compatible; ContentBot/1.0)"}
        
        resp = requests.get(url, headers=headers, timeout=10)
        
        if resp.status_code == 200:
            data = resp.json()
            for post in data.get("data", {}).get("children", []):
                post_data = post.get("data", {})
                selftext = post_data.get("selftext", "")
                post_title = post_data.get("title", "")
                subreddit = post_data.get("subreddit", "")
                
                # 삭제되지 않은 유효한 포스트만
                if selftext and "[removed]" not in selftext and len(selftext) > 50:
                    discussions.append({
                        "title": f"Community Discussion: {post_title[:60]}...",
                        "text": selftext[:600],
                        "source": f"r/{subreddit}",
                        "url": f"https://reddit.com{post_data.get('permalink', '')}",
                    })
                    
                    if len(discussions) >= limit:
                        break
    except Exception as e:
        logger.debug(f"Reddit fetch failed: {e}")
    
    return discussions


def fetch_news_api_content(query: str, topic: str) -> List[Dict]:
    """뉴스 API에서 추가 콘텐츠 크롤링"""
    articles = []
    
    # NewsAPI (무료 티어)
    news_api_key = os.getenv("NEWS_API_KEY", "").strip()
    if news_api_key:
        try:
            url = f"https://newsapi.org/v2/everything"
            params = {
                "q": query,
                "apiKey": news_api_key,
                "pageSize": 5,
                "language": "en",
                "sortBy": "relevancy",
            }
            resp = requests.get(url, params=params, timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                for art in data.get("articles", []):
                    if art.get("content"):
                        articles.append({
                            "title": art.get("title", ""),
                            "text": art.get("content", "")[:800],
                            "source": art.get("source", {}).get("name", ""),
                            "url": art.get("url", ""),
                        })
        except:
            pass
    
    # GNews API (대안)
    gnews_api_key = os.getenv("GNEWS_API_KEY", "").strip()
    if gnews_api_key and not articles:
        try:
            url = f"https://gnews.io/api/v4/search"
            params = {
                "q": query,
                "token": gnews_api_key,
                "max": 5,
                "lang": "en",
            }
            resp = requests.get(url, params=params, timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                for art in data.get("articles", []):
                    if art.get("content"):
                        articles.append({
                            "title": art.get("title", ""),
                            "text": art.get("content", "")[:800],
                            "source": art.get("source", {}).get("name", ""),
                            "url": art.get("url", ""),
                        })
        except:
            pass
    
    return articles

def fetch_rss_articles(feed_url: str, max_articles: int = 15) -> List[Dict]:
    """RSS 피드에서 기사 가져오기 - 성공률 대폭 개선"""
    articles = []
    
    # 다양한 User-Agent 로테이션
    user_agents = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
    ]
    
    for attempt in range(RETRY_COUNT):
        try:
            # 랜덤 User-Agent 선택
            ua = user_agents[attempt % len(user_agents)]
            
            # 타임아웃 설정으로 파싱
            feed = feedparser.parse(feed_url, request_headers={
                "User-Agent": ua,
                "Accept": "application/rss+xml, application/xml, text/xml, */*",
                "Accept-Language": "en-US,en;q=0.9,ko;q=0.8",
                "Cache-Control": "no-cache",
            })
            
            if not feed.entries:
                logger.debug(f"No entries in feed (attempt {attempt+1}): {feed_url}")
                if attempt < RETRY_COUNT - 1:
                    import time
                    time.sleep(0.5 * (attempt + 1))  # 점진적 대기
                continue
            
            for entry in feed.entries[:max_articles]:
                try:
                    title = entry.get("title", "").strip()
                    
                    # 제목 최소 길이만 체크 (매우 완화)
                    if len(title) < MIN_TITLE_LENGTH:
                        continue
                    
                    # 본문 추출 (여러 필드 시도)
                    text = ""
                    for field in ["content", "summary", "description", "subtitle"]:
                        if field in entry:
                            if field == "content" and entry[field]:
                                text = entry[field][0].get("value", "")
                            else:
                                text = entry.get(field, "")
                            if text:
                                break
                    
                    # HTML 태그 제거
                    text = re.sub(r'<[^>]+>', '', str(text)).strip()
                    text = re.sub(r'\s+', ' ', text)  # 다중 공백 제거
                    
                    # 본문이 너무 짧으면 제목으로 보완
                    if len(text) < MIN_TEXT_LENGTH:
                        text = f"{title}. {text}" if text else title
                    
                    # 이미지 추출 (여러 방법 시도)
                    images = []
                    og_image = ""
                    
                    # 1. media:content
                    if "media_content" in entry:
                        for media in entry.media_content:
                            if "url" in media:
                                images.append(media["url"])
                                if not og_image:
                                    og_image = media["url"]
                    
                    # 2. media:thumbnail
                    if "media_thumbnail" in entry:
                        for thumb in entry.media_thumbnail:
                            if "url" in thumb:
                                images.append(thumb["url"])
                                if not og_image:
                                    og_image = thumb["url"]
                    
                    # 3. enclosure
                    if "enclosures" in entry:
                        for enc in entry.enclosures:
                            if enc.get("type", "").startswith("image"):
                                images.append(enc.get("href", ""))
                    
                    # 4. 본문에서 이미지 추출
                    img_matches = re.findall(r'<img[^>]+src=["\']([^"\']+)["\']', str(entry))
                    images.extend(img_matches)
                    
                    # 5. links에서 이미지 찾기
                    if "links" in entry:
                        for link in entry.links:
                            if link.get("type", "").startswith("image"):
                                images.append(link.get("href", ""))
                    
                    # 6. image 필드 직접 확인
                    if "image" in entry:
                        if isinstance(entry.image, dict):
                            images.append(entry.image.get("href", "") or entry.image.get("url", ""))
                        elif isinstance(entry.image, str):
                            images.append(entry.image)
                    
                    # 중복 제거
                    images = list(dict.fromkeys([img for img in images if img and img.startswith("http")]))
                    
                    if not og_image and images:
                        og_image = images[0]
                    
                    # URL 추출
                    url = entry.get("link", "") or entry.get("id", "")
                    
                    # 도메인 추출
                    domain = ""
                    if url:
                        try:
                            from urllib.parse import urlparse
                            domain = urlparse(url).netloc.replace("www.", "")
                        except:
                            domain = "unknown"
                    
                    article = {
                        "url": url,
                        "title": title,
                        "text": text,
                        "description": text[:500] if text else title,
                        "images": images[:5],
                        "og_image": og_image,
                        "domain": domain,
                        "published": entry.get("published", "") or entry.get("updated", ""),
                        "author": entry.get("author", ""),
                    }
                    
                    articles.append(article)
                    
                except Exception as e:
                    logger.debug(f"Entry parse error: {e}")
                    continue
            
            # 성공하면 반복 중단
            if articles:
                break
                
        except Exception as e:
            logger.debug(f"Feed fetch attempt {attempt+1} failed: {feed_url} - {e}")
            if attempt < RETRY_COUNT - 1:
                import time
                time.sleep(1 * (attempt + 1))  # 점진적 대기
            continue
    
    logger.info(f"Fetched {len(articles)} articles from {feed_url[:50]}...")
    return articles
    

# crawl_for_topic 함수를 이것으로 교체 (기존 수천 줄 → 20줄로 축소)

def crawl_for_topic(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """주제별 크롤링 - topic_handlers 모듈 사용"""
    global _crawl_stats
    
    topic_key = topic.lower().replace(" ", "-")
    _crawl_stats = {"source": "none", "requested": 0, "received": 0, "count": 0}
    
    logger.info(f"[{topic}] Starting crawl via topic_handlers...")
    
    try:
        # topic_handlers 모듈에서 적절한 크롤러 가져오기
        from crawler.topic_handlers import get_crawler_for_topic
        
        crawler_func = get_crawler_for_topic(topic)
        articles, extra = crawler_func(topic)
        
        if articles:
            logger.info(f"[{topic}] Got {len(articles)} articles from topic_handlers")
            return articles, extra
        else:
            logger.warning(f"[{topic}] topic_handlers returned empty, trying RSS fallback")
            
    except ImportError as e:
        logger.warning(f"[{topic}] topic_handlers import failed: {e}")
    except Exception as e:
        logger.warning(f"[{topic}] topic_handlers failed: {e}")
        import traceback
        traceback.print_exc()
    
    # 최종 폴백: RSS
    logger.info(f"[{topic}] Final RSS fallback...")
    return _crawl_rss_final_fallback(topic)


def _crawl_rss_final_fallback(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """최종 RSS 폴백"""
    topic_key = topic.lower().replace(" ", "-")
    feeds = RSS_FEEDS.get(topic_key, [])
    
    if not feeds:
        feeds = [
            "https://www.theverge.com/rss/index.xml",
            "https://techcrunch.com/feed/",
        ]
    
    all_articles = []
    for feed_url in feeds[:5]:
        try:
            articles = fetch_rss_articles(feed_url, max_articles=10)
            all_articles.extend(articles)
            if len(all_articles) >= 10:
                break
        except:
            continue
    
    if all_articles:
        articles = all_articles[:3]
        for art in articles:
            art = expand_article_content(art, topic)
            art["goods_keywords"] = generate_search_keywords(art, topic)
        
        articles = _enrich_with_behind_stories(articles, topic)
        update_crawl_stats("rss_final_fallback", 30, len(all_articles), len(articles), articles)
        return articles, []
    
    return [], []

def _enrich_with_behind_stories(articles: list, topic: str) -> list:
    """모든 기사에 비하인드 스토리 + 추가 크롤링 콘텐츠 추가"""
    try:
        from crawler.behind_story_fetcher import fetch_behind_story
        
        for article in articles:
            # 1. 비하인드 스토리 추가
            behind_data = fetch_behind_story(article, topic)
            if behind_data:
                article["behind_the_scenes"] = behind_data.get("behind_the_scenes", "")
                article["trivia"] = behind_data.get("trivia", [])
                
                # 텍스트에도 추가
                if behind_data.get("behind_the_scenes"):
                    existing_text = article.get("text", "")
                    behind_section = f"\n\n🎬 Behind the Scenes\n\n{behind_data['behind_the_scenes']}"
                    
                    if behind_data.get("trivia"):
                        behind_section += "\n\n**Interesting Facts:**\n"
                        for t in behind_data["trivia"][:3]:
                            behind_section += f"• {t}\n"
                    
                    article["text"] = existing_text + behind_section
            
            # 2. 추가 콘텐츠 크롤링 (콘텐츠 2배 확장)
            article = fetch_additional_content(topic, article, CONTENT_MULTIPLIER)
        
        return articles
        
    except Exception as e:
        logger.warning(f"Content enrichment failed: {e}")
        return articles
