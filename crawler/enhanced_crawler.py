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

# 크롤링 설정 (성공률 높이기 위해 조건 완화)
MIN_TEXT_LENGTH = 100  # 기존 200 → 100으로 낮춤
MIN_TITLE_LENGTH = 10  # 기존 20 → 10으로 낮춤
MAX_ARTICLES_PER_FEED = 20  # 피드당 최대 기사 수
RETRY_COUNT = 3  # 실패 시 재시도 횟수
REQUEST_TIMEOUT = 15  # 요청 타임아웃 (초)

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

def fetch_rss_articles(feed_url: str, max_articles: int = 15) -> List[Dict]:
    """RSS 피드에서 기사 가져오기 - 성공률 개선"""
    articles = []
    
    for attempt in range(RETRY_COUNT):
        try:
            # 타임아웃 설정으로 파싱
            feed = feedparser.parse(feed_url, request_headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            })
            
            if not feed.entries:
                logger.debug(f"No entries in feed: {feed_url}")
                break
            
            for entry in feed.entries[:max_articles]:
                try:
                    title = entry.get("title", "").strip()
                    
                    # 제목 최소 길이만 체크 (완화)
                    if len(title) < MIN_TITLE_LENGTH:
                        continue
                    
                    # 본문 추출 (여러 필드 시도)
                    text = ""
                    for field in ["content", "summary", "description"]:
                        if field in entry:
                            if field == "content" and entry[field]:
                                text = entry[field][0].get("value", "")
                            else:
                                text = entry.get(field, "")
                            if text:
                                break
                    
                    # HTML 태그 제거
                    text = re.sub(r'<[^>]+>', '', str(text)).strip()
                    
                    # 본문이 너무 짧으면 제목 + 설명으로 보완
                    if len(text) < MIN_TEXT_LENGTH:
                        text = f"{title}. {text}"
                    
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
                        "description": text[:300] if text else title,
                        "images": images[:5],  # 최대 5개
                        "og_image": og_image,
                        "domain": domain,
                        "published": entry.get("published", ""),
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
                time.sleep(1)  # 1초 대기 후 재시도
            continue
    
    logger.info(f"Fetched {len(articles)} articles from {feed_url[:50]}...")
    return articles


def crawl_web_page(url: str) -> Dict:
    """웹 페이지 크롤링"""
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
        }
        
        resp = requests.get(url, headers=headers, timeout=15)
        if resp.status_code != 200:
            return {}
        
        soup = BeautifulSoup(resp.text, "html.parser")
        
        # 제목
        title = ""
        title_tag = soup.find("title")
        if title_tag:
            title = title_tag.get_text(strip=True)
        
        og_title = soup.find("meta", property="og:title")
        if og_title:
            title = og_title.get("content", title)
        
        # 설명
        description = ""
        meta_desc = soup.find("meta", attrs={"name": "description"})
        if meta_desc:
            description = meta_desc.get("content", "")
        
        og_desc = soup.find("meta", property="og:description")
        if og_desc:
            description = og_desc.get("content", description)
        
        # 본문
        text = ""
        article_tags = soup.find_all(["article", "main", "div"], class_=re.compile(r"(content|article|post|body)", re.I))
        for tag in article_tags[:3]:
            paragraphs = tag.find_all("p")
            for p in paragraphs:
                text += p.get_text(strip=True) + " "
            if len(text) > 500:
                break
        
        if len(text) < 200:
            for p in soup.find_all("p")[:20]:
                text += p.get_text(strip=True) + " "
        
        text = re.sub(r'\s+', ' ', text).strip()[:3000]
        
        # 이미지
        images = []
        og_image = ""
        
        og_img = soup.find("meta", property="og:image")
        if og_img:
            og_image = og_img.get("content", "")
            if og_image:
                images.append(og_image)
        
        for img in soup.find_all("img")[:10]:
            src = img.get("src", "") or img.get("data-src", "")
            if src and src.startswith("http") and any(ext in src.lower() for ext in ['.jpg', '.jpeg', '.png', '.webp']):
                if src not in images:
                    images.append(src)
        
        return {
            "url": url,
            "title": title[:200],
            "text": text,
            "description": description[:500],
            "images": images[:5],
            "og_image": og_image,
            "domain": urlparse(url).netloc,
        }
        
    except Exception as e:
        logger.debug(f"Web crawl failed for {url}: {e}")
    
    return {}


def search_google(query: str, num_results: int = 10) -> List[str]:
    """Google 검색 (SerpAPI 또는 대안)"""
    urls = []
    
    # SerpAPI 시도
    serpapi_key = os.getenv("SERPAPI_KEY", "").strip()
    if serpapi_key:
        try:
            resp = requests.get(
                "https://serpapi.com/search",
                params={
                    "q": query,
                    "api_key": serpapi_key,
                    "num": num_results,
                },
                timeout=15
            )
            if resp.status_code == 200:
                data = resp.json()
                for result in data.get("organic_results", []):
                    link = result.get("link", "")
                    if link:
                        urls.append(link)
        except:
            pass
    
    # Google Custom Search 시도
    google_api_key = os.getenv("GOOGLE_API_KEY", "").strip()
    google_cx = os.getenv("GOOGLE_CX", "").strip()
    
    if not urls and google_api_key and google_cx:
        try:
            resp = requests.get(
                "https://www.googleapis.com/customsearch/v1",
                params={
                    "key": google_api_key,
                    "cx": google_cx,
                    "q": query,
                    "num": min(num_results, 10),
                },
                timeout=15
            )
            if resp.status_code == 200:
                data = resp.json()
                for item in data.get("items", []):
                    link = item.get("link", "")
                    if link:
                        urls.append(link)
        except:
            pass
    
    # Bing Search 시도
    bing_key = os.getenv("BING_API_KEY", "").strip()
    
    if not urls and bing_key:
        try:
            resp = requests.get(
                "https://api.bing.microsoft.com/v7.0/search",
                headers={"Ocp-Apim-Subscription-Key": bing_key},
                params={"q": query, "count": num_results},
                timeout=15
            )
            if resp.status_code == 200:
                data = resp.json()
                for result in data.get("webPages", {}).get("value", []):
                    urls.append(result.get("url", ""))
        except:
            pass
    
    return urls[:num_results]


# ===== 리뷰 크롤링 =====

def fetch_reddit_reviews(query: str, limit: int = 5) -> List[Dict]:
    """Reddit 리뷰"""
    reviews = []
    try:
        url = f"https://www.reddit.com/search.json?q={quote_plus(query)}&sort=relevance&limit={limit * 2}"
        headers = {"User-Agent": "Mozilla/5.0"}
        resp = requests.get(url, headers=headers, timeout=10)
        
        if resp.status_code == 200:
            for post in resp.json().get("data", {}).get("children", []):
                data = post.get("data", {})
                text = data.get("selftext", "")
                if len(text) > 100 and "[removed]" not in text:
                    reviews.append({
                        "source": "Reddit",
                        "subreddit": f"r/{data.get('subreddit', '')}",
                        "text": text[:1000],
                    })
                    if len(reviews) >= limit:
                        break
    except:
        pass
    return reviews


def get_mixed_reviews(title: str, artist_or_director: str = "", is_movie: bool = False, limit: int = 3) -> List[Dict]:
    """혼합 리뷰"""
    query = f"{title} {artist_or_director}".strip()
    suffix = "movie review" if is_movie else "song review"
    reviews = fetch_reddit_reviews(f"{query} {suffix}", limit)
    random.shuffle(reviews)
    return reviews[:limit]


def generate_search_keywords(article: dict, topic: str = "") -> List[Tuple[str, str]]:
    """검색 키워드 생성"""
    keywords = []
    topic_key = topic.lower().replace(" ", "-")
    
    artist = article.get("artist", "")
    movie_title = article.get("movie_title", "")
    
    if artist:
        keywords.extend([
            (f"{artist} 앨범", f"{artist} album"),
            (f"{artist} 굿즈", f"{artist} merchandise"),
        ])
    if movie_title:
        keywords.extend([
            (f"{movie_title} 포스터", f"{movie_title} poster"),
            (f"{movie_title} OST", f"{movie_title} OST"),
        ])
    
    TOPIC_KW = {
        "music": [("헤드폰", "headphones"), ("스피커", "speaker")],
        "movie": [("포스터", "poster"), ("블루레이", "bluray")],
        "k-beauty": [("스킨케어", "skincare"), ("화장품", "cosmetics")],
        "fashion": [("의류", "clothing"), ("액세서리", "accessories")],
        "fitness": [("운동복", "workout"), ("헬스용품", "fitness gear")],
        "it-tech": [("스마트폰", "smartphone"), ("노트북", "laptop")],
        "blockchain": [("비트코인", "bitcoin"), ("암호화폐", "crypto")],
        "coffee": [("커피원두", "coffee beans"), ("커피머신", "coffee machine")],
    }
    
    for key, kws in TOPIC_KW.items():
        if key in topic_key:
            keywords.extend(kws)
            break
    
    seen = set()
    result = []
    for kw_ko, kw_en in keywords:
        if kw_ko.lower() not in seen:
            seen.add(kw_ko.lower())
            result.append((kw_ko, kw_en))
            if len(result) >= 8:
                break
    
    return result or [(topic.replace("-", " ").title(), topic.replace("-", " ").title())]

# ========================================
# 위치: crawler/enhanced_crawler.py
# 찾기: "def expand_article_content" 함수
# 작업: 함수 시작 부분에 아래 코드 추가
# ========================================
def expand_article_content(article: dict, topic: str) -> dict:
    """기사 내용 확장 - 짧은 내용 보완"""
    text = article.get("text", "") or article.get("description", "")
    title = article.get("title", "")
    
    # 텍스트가 너무 짧으면 기본 내용 추가
    if len(text) < 200:
        topic_name = topic.replace("-", " ").title()
        
        default_content = f"""
This article covers important developments in {topic_name}. 

{title}

{text}

The {topic_name} industry continues to evolve with new trends and innovations. 
This represents significant developments that professionals and enthusiasts should be aware of.

Key takeaways from this update include emerging patterns and their potential impact on the broader field.
For more detailed analysis, readers are encouraged to explore additional sources and stay informed about ongoing developments.
"""
        article["text"] = default_content
        text = default_content
        
    return article

# ===== 다국어 크롤링 함수들 =====

def fetch_multilingual_articles(topic: str, max_per_lang: int = 5) -> List[Dict]:
    """다국어 RSS에서 기사 수집"""
    if not MULTILINGUAL_AVAILABLE:
        return []
    
    all_articles = []
    feeds = get_multilingual_feeds(topic)
    
    for lang, feed_urls in feeds.items():
        logger.info(f"[{topic}] Fetching {lang} feeds...")
        
        for feed_url in feed_urls:
            try:
                articles = fetch_rss_articles(feed_url, max_articles=max_per_lang)
                
                for article in articles:
                    article["source_lang"] = lang
                    article["original_lang"] = lang
                    if lang != "ko":
                        article["needs_translation"] = True
                    
                all_articles.extend(articles)
                logger.info(f"[{topic}] Got {len(articles)} from {lang}: {feed_url[:40]}...")
                
            except Exception as e:
                logger.debug(f"Feed failed: {feed_url} - {e}")
                continue
    
    logger.info(f"[{topic}] Total multilingual articles: {len(all_articles)}")
    return all_articles


def merge_multilingual_content(articles: List[Dict], topic: str) -> List[Dict]:
    """다국어 기사들을 합쳐서 풍부한 콘텐츠 생성"""
    if not articles:
        return []
    
    # 언어별로 그룹화
    by_lang = {}
    for article in articles:
        lang = article.get("source_lang", "en")
        if lang not in by_lang:
            by_lang[lang] = []
        by_lang[lang].append(article)
    
    merged_articles = []
    
    # 영어 또는 한국어 기사를 기본으로
    base_articles = by_lang.get("en", []) or by_lang.get("ko", [])
    if not base_articles and by_lang:
        base_articles = list(by_lang.values())[0]
    
    for i, base in enumerate(base_articles[:3]):
        merged = base.copy()
        
        # 다른 언어에서 추가 정보 수집
        additional_insights = []
        
        for lang, lang_articles in by_lang.items():
            if lang == base.get("source_lang"):
                continue
            
            for other in lang_articles[:2]:
                other_text = other.get("text", "") or other.get("description", "")
                if other_text:
                    additional_insights.append({
                        "lang": lang,
                        "title": other.get("title", ""),
                        "summary": other_text[:300],
                        "url": other.get("url", ""),
                    })
        
        # 멀티언어 인사이트 추가
        if additional_insights:
            insight_text = "\n\n## 🌍 Global Perspectives\n\n"
            
            lang_names = {
                "ko": "🇰🇷 한국",
                "en": "🇺🇸 English",
                "ja": "🇯🇵 日本語",
                "zh": "🇨🇳 中文",
                "fr": "🇫🇷 Français",
                "de": "🇩🇪 Deutsch",
                "es": "🇪🇸 Español",
                "it": "🇮🇹 Italiano",
            }
            
            for insight in additional_insights[:4]:
                lang = insight["lang"]
                lang_name = lang_names.get(lang, lang.upper())
                insight_text += f"### {lang_name}\n\n"
                insight_text += f"**{insight['title']}**\n\n"
                insight_text += f"{insight['summary']}...\n\n"
            
            merged["text"] = (merged.get("text", "") or "") + insight_text
            merged["multilingual_sources"] = additional_insights
        
        merged_articles.append(merged)
    
    return merged_articles
    

def crawl_for_topic(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """주제별 크롤링 - 모든 주제 3배 시도, 내용 2배"""
    global _crawl_stats
    
    topic_key = topic.lower().replace(" ", "-")
    _crawl_stats = {"source": "none", "requested": 0, "received": 0, "count": 0}
    
    # ===== 1. 영화 주제 - TMDB (36개 시도) =====
    if "movie" in topic_key or "film" in topic_key:
        try:
            from config.my_movies import get_random_movies, get_movie_with_details
            from crawler.used_content_tracker import filter_unused_content, mark_content_used
            
            request_count = 50  # 더 많이 요청 (중복 대비)
            _crawl_stats["requested"] = request_count
            
            movies = get_random_movies(request_count)
            _crawl_stats["received"] = len(movies)
            logger.info(f"[{topic}] Movies: requested {request_count}, got {len(movies)}")
            
            # ===== 중복 필터링 =====
            movies = filter_unused_content(
                movies, 
                topic, 
                title_key="title", 
                author_key="director",
                year_key="year"
            )
            logger.info(f"[{topic}] After dedup: {len(movies)} movies")
            
            if movies:
                articles = []
                for i, movie in enumerate(movies[:3]):
                    details = get_movie_with_details(movie.get("id")) or movie                    
                    title = details.get("title", "") or movie.get("title", "")
                    title_original = details.get("title_original", "")
                    year = details.get("year", "") or movie.get("year", "")
                    overview = details.get("overview", "") or movie.get("overview", "")
                    genres = details.get("genres_str", "") or ", ".join(details.get("genres", []))
                    director = details.get("director", "")
                    cast = details.get("cast_str", "") or ", ".join(details.get("cast", [])[:5])
                    rating = details.get("rating", 0) or movie.get("rating", 0)
                    runtime = details.get("runtime_str", "") or details.get("runtime", "")
                    trailer_url = details.get("trailer_url", "")
                    tagline = details.get("tagline", "")
                    budget = details.get("budget", 0)
                    revenue = details.get("revenue", 0)
                    
                    is_korean = bool(re.search(r'[가-힣]', title))
                    style_idx = i % 3
                    text_parts = []
                    
                    # ===== 클래식/레전드 영화인지 확인 =====
                    is_classic = _is_classic_movie(title, director, year)
                    
                    # ===== 감독 컨텍스트 =====
                    director_context = _get_director_context(director) if director else ""
                    
                    # 인트로
                    intro = f"🎬 {title} ({year})\n\n"
                    if style_idx == 0:
                        intro += f"Today we're diving deep into '{title}', a {year} release that has captured hearts worldwide. This isn't just another movie - it's an experience that stays with you long after the credits roll.\n\n"
                        intro += f"From the opening scene, you can tell this is something special. The atmosphere is perfectly crafted, drawing you into its world within minutes. Every scene is designed to evoke specific emotions, and the pacing keeps you engaged throughout.\n\n"
                        intro += f"What sets '{title}' apart is the attention to detail in every aspect. The cinematography is stunning, performances are top-notch, and the story keeps you guessing until the end.\n\n"
                        intro += f"I went into this with high expectations, and it exceeded every single one. It's rare to find a film that delivers on all fronts like this one does."
                    elif style_idx == 1:
                        intro += f"Have you watched '{title}' yet? If not, you're seriously missing out. Released in {year}, this film has become essential viewing for cinema lovers everywhere.\n\n"
                        intro += f"I went into this movie with sky-high expectations, and I was not disappointed. In fact, it exceeded everything I had hoped for.\n\n"
                        intro += f"The storytelling is masterful, weaving together multiple threads into a cohesive and emotionally resonant narrative. This deserves to be experienced on the biggest screen with the best sound system possible.\n\n"
                        intro += f"Every technical aspect has been carefully considered to create maximum impact."
                    else:
                        intro += f"Let me introduce you to one of the best films of {year}: '{title}'. I discovered this gem recently and immediately knew I had to share it.\n\n"
                        intro += f"What makes this movie so compelling is its ability to balance entertainment with substance. It never talks down to its audience but also doesn't sacrifice accessibility.\n\n"
                        intro += f"The filmmakers have crafted something that works on multiple levels - it's thrilling, thought-provoking, and emotionally satisfying all at once.\n\n"
                        intro += f"A friend recommended this and I'm so grateful. Now I'm passing that recommendation to you."
                    text_parts.append(intro)
                    
                    if tagline:
                        text_parts.append(f'\n\n📝 "{tagline}"\n')
                    
                    # 장르
                    if genres:
                        genre_text = f"\n\n📂 Genre: {genres}\n\n"
                        genre_text += f"As a {genres} film, '{title}' hits all the right notes while bringing something fresh. The genre elements enhance rather than define the story.\n\n"
                        genre_text += f"What I appreciate most is how the film respects genre conventions while subverting expectations at key moments. This keeps the experience exciting and unpredictable.\n\n"
                        genre_text += f"Fans of {genres.split(',')[0].strip() if genres else 'this genre'} will find plenty to love, but the appeal extends beyond genre enthusiasts."
                        text_parts.append(genre_text)
                    
                    # 줄거리
                    if overview:
                        plot_text = f"\n\n📖 Synopsis\n\n{overview}\n\n"
                        plot_text += f"The premise might sound familiar, but the execution is anything but ordinary. The story unfolds in surprising ways that keep you engaged.\n\n"
                        plot_text += f"Without spoilers, there are several twists that genuinely caught me off guard. These aren't cheap surprises - they're earned through careful storytelling.\n\n"
                        plot_text += f"The narrative structure is impressive. Information is revealed to keep you invested in unraveling the mystery alongside the characters."
                        text_parts.append(plot_text)
                    
                    # ===== 감독 상세 (레전드 정보 포함) =====
                    if director:
                        director_detail = f"\n\n🎬 Director Spotlight: {director}\n\n"
                        
                        # 레전드 감독이면 추가 정보
                        if director_context:
                            director_detail += f"🏆 **Director Legend Note:**\n{director_context}\n\n"
                        
                        director_detail += f"{director}'s unique vision permeates every frame of '{title}'. Known for their distinctive style and uncompromising artistic vision, {director} brings a level of craftsmanship that elevates the material.\n\n"
                        director_detail += f"Throughout their career, {director} has developed a signature approach to filmmaking that's immediately recognizable. The visual language, pacing, and thematic concerns all bear their unmistakable stamp.\n\n"
                        director_detail += f"For '{title}', {director} pushed boundaries and took creative risks that paid off beautifully. The result is a film that feels both personally expressive and universally resonant.\n\n"
                        director_detail += f"Their collaboration with the cast and crew resulted in a seamless creative synergy. You can feel the trust and mutual respect in every scene."
                        text_parts.append(director_detail)
                    
                    # 배우 상세
                    if cast:
                        actors = [a.strip() for a in cast.split(",")]
                        cast_detail = f"\n\n⭐ Cast Deep Dive\n\n"
                        
                        if len(actors) >= 1:
                            cast_detail += f"**{actors[0]}** delivers a tour-de-force performance that anchors the entire film. Their commitment to the role is evident in every scene, from subtle facial expressions to powerful emotional outbursts. This is the kind of performance that stays with you long after viewing.\n\n"
                        
                        if len(actors) >= 2:
                            cast_detail += f"**{actors[1]}** provides exceptional support, creating memorable moments that complement the lead performance perfectly. Their chemistry with the rest of the cast adds depth to the ensemble dynamic.\n\n"
                        
                        if len(actors) >= 3:
                            cast_detail += f"The supporting cast including **{actors[2]}** and others round out the ensemble beautifully. Each actor brings authenticity to their role, creating a believable world populated by real, complex characters.\n\n"
                        
                        cast_detail += f"The casting choices throughout are inspired. Every actor seems perfectly matched to their role, creating an ensemble that works together seamlessly."
                        text_parts.append(cast_detail)
                    
                    # 촬영 에피소드
                    behind_scenes = f"\n\n🎥 Behind the Scenes\n\n"
                    behind_scenes += f"The making of '{title}' is a story in itself. The production faced numerous challenges that ultimately contributed to the film's unique character.\n\n"
                    behind_scenes += f"Filming took place over several months, with the cast and crew pushing themselves to capture the director's vision. The dedication of everyone involved is visible in the final product.\n\n"
                    behind_scenes += f"Several scenes required multiple takes to get just right. The attention to detail extended to every aspect of production - from elaborate sets to carefully designed costumes.\n\n"
                    behind_scenes += f"The collaborative atmosphere on set fostered creative experimentation. Many of the film's most memorable moments emerged from this spirit of exploration and willingness to try new approaches.\n\n"
                    behind_scenes += f"Post-production was equally meticulous, with extensive work on color grading, sound design, and visual effects to achieve the film's distinctive look and feel."
                    text_parts.append(behind_scenes)
                    
                    # OST/음악
                    soundtrack = f"\n\n🎵 Soundtrack & Score\n\n"
                    soundtrack += f"The musical dimension of '{title}' deserves special recognition. The score perfectly complements the visual storytelling, enhancing emotional moments without ever overwhelming them.\n\n"
                    soundtrack += f"The composer crafted themes that are both memorable and deeply integrated with the film's emotional arc. Certain musical motifs recur throughout, building familiarity and resonance.\n\n"
                    soundtrack += f"Sound design works hand-in-hand with the music. The careful layering of diegetic and non-diegetic audio creates an immersive sonic experience that pulls viewers deeper into the story.\n\n"
                    soundtrack += f"Several key scenes are elevated by their musical accompaniment. The interplay between image and sound in these moments demonstrates the power of cinema as a multi-sensory medium.\n\n"
                    soundtrack += f"The soundtrack has gained its own following, with many fans seeking it out as a standalone listening experience. It's a testament to the quality of the musical work."
                    text_parts.append(soundtrack)
                    
                    # 촬영 기법
                    cinematography = f"\n\n📷 Cinematography & Visual Style\n\n"
                    cinematography += f"The visual approach in '{title}' is striking and purposeful. Every shot has been carefully composed to maximize visual impact while serving the narrative.\n\n"
                    cinematography += f"The color palette is distinctive, creating a specific atmosphere that becomes part of the film's identity. Lighting choices enhance mood and character in subtle but significant ways.\n\n"
                    cinematography += f"Camera movement is used expressively. Static shots create tension and contemplation, while dynamic movement brings energy to action sequences. The choices feel organic rather than showy.\n\n"
                    cinematography += f"Several scenes feature particularly memorable visual compositions that have become iconic. These images linger in memory long after viewing.\n\n"
                    cinematography += f"The cinematographer's work here represents some of their finest achievements. It's a masterclass in visual storytelling."
                    text_parts.append(cinematography)

                    # ===== 부기영화 스타일: 숏 분석 =====
                    shot_analysis = f"\n\n🎥 Shot-by-Shot Analysis (숏 분석)\n\n"
                    shot_analysis += f"Let's break down some key shots that define this film:\n\n"
                    shot_analysis += f"**Opening Sequence:**\n"
                    shot_analysis += f"The very first shot tells you everything you need to know about this director's approach. Notice how the camera establishes the world - this isn't random. Every element in frame is deliberate.\n\n"
                    shot_analysis += f"**Character Introduction Shots:**\n"
                    shot_analysis += f"When main characters first appear, pay attention to camera height and angle. Are we looking up at them? Down? Eye level? This positioning reveals power dynamics and audience relationship to characters.\n\n"
                    shot_analysis += f"**The Pivotal Scene:**\n"
                    shot_analysis += f"There's always that one scene where everything changes. The cinematographer's choices here - the shift in lighting, the change in lens, the movement (or stillness) - all underscore the narrative turning point.\n\n"
                    shot_analysis += f"**Climax Construction:**\n"
                    shot_analysis += f"Watch how shot length changes as tension builds. Quick cuts create anxiety. Long takes create dread. This film uses both strategically.\n\n"
                    shot_analysis += f"**The Final Frame:**\n"
                    shot_analysis += f"Great films end on images that linger. This one is no exception. That last shot isn't just an ending - it's a thesis statement."
                    text_parts.append(shot_analysis)
                    
                    # ===== 부기영화 스타일: 감독의 주제의식 =====
                    theme_deep = f"\n\n🎯 Director's Vision (감독의 주제의식)\n\n"
                    if director:
                        theme_deep += f"What is {director} really trying to say with '{title}'?\n\n"
                    else:
                        theme_deep += f"What is the director really trying to say with '{title}'?\n\n"
                    theme_deep += f"**Surface Level:** On first watch, this seems like a straightforward {genres.split(',')[0].strip() if genres else 'drama'}. But look deeper.\n\n"
                    theme_deep += f"**Hidden Layer:** The recurring visual motifs - mirrors, doorways, shadows - aren't decorative. They're the director speaking in cinema's native language.\n\n"
                    theme_deep += f"**The Real Question:** Every great film asks a question it doesn't fully answer. This film's question haunts you because it applies to your own life.\n\n"
                    theme_deep += f"**Why Now?:** Consider when this was made. What was happening in the world? In the industry? These context clues unlock additional meaning.\n\n"
                    theme_deep += f"**The Uncomfortable Truth:** The best films don't give you comfortable resolutions. They leave you with something to wrestle with. This one definitely does."
                    text_parts.append(theme_deep)
                    
                    # ===== 부기영화 스타일: 시각 언어 =====
                    visual_language = f"\n\n👁️ Visual Language (시각 언어 해석)\n\n"
                    visual_language += f"Cinema is a visual medium. Let's decode what we're seeing:\n\n"
                    visual_language += f"**Color Psychology:**\n"
                    visual_language += f"Notice the dominant colors in key scenes. Cool blues for isolation. Warm oranges for safety (or its illusion). The color palette isn't aesthetic choice - it's emotional manipulation (in the best way).\n\n"
                    visual_language += f"**Lighting as Character:**\n"
                    visual_language += f"Half-lit faces reveal inner conflict. Harsh overhead lighting creates judgment. Soft backlighting suggests hope or memory. The DP isn't just making things pretty - they're telling story.\n\n"
                    visual_language += f"**Space and Power:**\n"
                    visual_language += f"Who has space in frame? Who's cramped into corners? Physical space equals psychological space. Characters literally get smaller as they lose agency.\n\n"
                    visual_language += f"**Movement Grammar:**\n"
                    visual_language += f"Camera pushes in = emotional intensity. Camera pulls back = revelation or alienation. Lateral movement = journey or transition. Static = contemplation or entrapment.\n\n"
                    visual_language += f"**The Details:**\n"
                    visual_language += f"Background actors, set decoration, props - nothing is accidental. Freeze-frame any shot and you'll find layers of intentional detail."
                    text_parts.append(visual_language)
                    
                    # ===== 부기영화 스타일: 사운드 디자인 심층 =====
                    sound_deep = f"\n\n🔊 Sound Design Deep Dive (사운드 디자인 심층 분석)\n\n"
                    sound_deep += f"Close your eyes and just listen. Here's what you'll discover:\n\n"
                    sound_deep += f"**The Silence:**\n"
                    sound_deep += f"Some of the most powerful moments have no score at all. When the music drops out, pay attention. The filmmaker is saying 'this matters.'\n\n"
                    sound_deep += f"**Diegetic vs Non-Diegetic:**\n"
                    sound_deep += f"Music the characters can hear vs music only we hear. When these blur - when score becomes source or vice versa - something meaningful is happening.\n\n"
                    sound_deep += f"**Sound Bridges:**\n"
                    sound_deep += f"Audio from the next scene bleeding into current scene. Audio from current scene extending into next. These aren't mistakes - they're connections.\n\n"
                    sound_deep += f"**The Leitmotif:**\n"
                    sound_deep += f"Listen for recurring musical phrases attached to characters, places, or ideas. When they return, transformed, the story is commenting on how things have changed.\n\n"
                    sound_deep += f"**Environmental Storytelling:**\n"
                    sound_deep += f"Traffic, wind, distant voices, machinery - ambient sound creates world and mood. When it's suddenly absent, reality itself feels disrupted."
                    text_parts.append(sound_deep)
                    
                    # ===== 부기영화 스타일: 편집 리듬 =====
                    editing_deep = f"\n\n✂️ Editing Rhythm (편집 리듬 분석)\n\n"
                    editing_deep += f"Editing is invisible magic. Here's how this film uses it:\n\n"
                    editing_deep += f"**Cutting on Action:**\n"
                    editing_deep += f"Watch how cuts happen mid-movement. This smoothness hides the surgery. You don't notice cuts because you're following motion.\n\n"
                    editing_deep += f"**Rhythm Shifts:**\n"
                    editing_deep += f"Long takes that suddenly give way to rapid cutting. Staccato sequences that resolve into lingering shots. These tempo changes mirror emotional arcs.\n\n"
                    editing_deep += f"**The Kuleshov Effect:**\n"
                    editing_deep += f"What we see before and after a face changes how we read that face. The editor knows this. Watch what they're asking you to connect.\n\n"
                    editing_deep += f"**Parallel Editing:**\n"
                    editing_deep += f"When the film cross-cuts between locations or timelines, it's creating tension and connection. The juxtaposition is the meaning.\n\n"
                    editing_deep += f"**What's Left Out:**\n"
                    editing_deep += f"The cuts we don't see matter as much as the ones we do. Ellipses - skipped time - trust the audience. This film respects your intelligence."
                    text_parts.append(editing_deep)
                    
                    # 영화 뒷이야기
                    trivia = f"\n\n📝 Interesting Facts & Trivia\n\n"
                    trivia += f"'{title}' has some fascinating behind-the-scenes stories that add another layer of appreciation for the final product.\n\n"
                    trivia += f"• The project took several years to develop before cameras finally rolled\n"
                    trivia += f"• Many of the most memorable scenes were the result of on-set improvisation\n"
                    trivia += f"• The production made significant efforts to ensure authenticity in every detail\n"
                    trivia += f"• Cast members underwent extensive preparation to inhabit their roles fully\n"
                    trivia += f"• Several scenes were rewritten during filming based on creative discoveries\n\n"
                    trivia += f"These details remind us of the collaborative, organic nature of filmmaking. Great films often emerge from unexpected places."
                    text_parts.append(trivia)
                    
                    # 문화적 영향
                    cultural = f"\n\n🌍 Cultural Impact\n\n"
                    cultural += f"'{title}' has made a significant cultural impression since its release. It's become a reference point in discussions about {genres.split(',')[0].strip() if genres else 'cinema'}.\n\n"
                    cultural += f"The film has influenced subsequent works in the genre. You can see its DNA in many films that followed, testament to its innovative approach.\n\n"
                    cultural += f"Beyond cinema, the film has permeated popular culture through references, homages, and discussions. Certain scenes and lines have become widely recognized.\n\n"
                    cultural += f"Film scholars and critics continue to analyze and discuss the work. It's become part of the ongoing conversation about the art form.\n\n"
                    cultural += f"For many viewers, '{title}' represents a formative cinematic experience - the kind of film that expands understanding of what movies can achieve."
                    text_parts.append(cultural)
                    
                    # 수상 및 인정
                    awards = f"\n\n🏆 Recognition & Legacy\n\n"
                    awards += f"'{title}' has received significant recognition from critics and audiences alike. Its quality has been acknowledged across multiple platforms and contexts.\n\n"
                    awards += f"The film has earned a place in many 'best of' lists and curated collections. Its reputation has only grown over time as more viewers discover it.\n\n"
                    awards += f"Industry professionals have praised various aspects of the production, from direction to performance to technical craft. The film represents a high watermark in filmmaking.\n\n"
                    awards += f"Perhaps most importantly, the film has connected deeply with audiences worldwide. The emotional responses it generates speak to its universal appeal and artistic success."
                    text_parts.append(awards)
                    
                    # 기술적 분석
                    tech_text = "\n\n🎞 Technical Excellence\n\n"
                    tech_text += f"The technical aspects of '{title}' are impressive. From cinematography to sound design, every element has been crafted with care.\n\n"
                    tech_text += f"The visual composition is stunning - every shot could be framed. Color and light add layers of meaning to the narrative.\n\n"
                    tech_text += f"Sound design deserves special mention. It creates an immersive atmosphere that pulls you deeper into the story. Combined with the score, the audio experience is exceptional.\n\n"
                    tech_text += f"The editing is impressive. The rhythm feels organic, building tension and releasing it at exactly the right moments."
                    text_parts.append(tech_text)
                    
                    # 연출 스타일
                    directing_style = "\n\n🎬 Directing Style\n\n"
                    directing_style += f"The directorial approach in '{title}' is immediately distinctive. Every creative decision feels deliberate and purposeful.\n\n"
                    directing_style += f"There's a clear visual language established from the opening that carries through the entire film. The consistency of vision is remarkable.\n\n"
                    directing_style += f"Pacing is handled with expert precision. The film knows exactly when to slow down for emotional beats and when to accelerate for tension.\n\n"
                    directing_style += f"Scene transitions are noteworthy - they're not just functional but often artful, adding to the overall aesthetic experience."
                    text_parts.append(directing_style)
                    
                    # 편집
                    editing_text = "\n\n✂️ Editing & Pacing\n\n"
                    editing_text += f"The editing deserves special recognition. It's so well-executed you might not consciously notice it, which is the highest compliment.\n\n"
                    editing_text += f"Cuts are made with precision, maintaining momentum without feeling rushed. The editor understands that pacing is about rhythm and emotional beats.\n\n"
                    editing_text += f"Several sequences where the editing elevates already strong material into something truly memorable.\n\n"
                    editing_text += f"The runtime feels justified - no padding, no scenes that overstay their welcome. Every moment earns its place."
                    text_parts.append(editing_text)
                    
                    # 연기 분석
                    acting_text = "\n\n🎭 Performance Analysis\n\n"
                    acting_text += f"Performances across the board are exceptional, elevating already strong material into something truly special.\n\n"
                    acting_text += f"There's a naturalism that makes you forget you're watching performers. Characters feel like real people with genuine emotions.\n\n"
                    acting_text += f"Chemistry between cast members is palpable. Whether in dramatic confrontations or quiet moments, interpersonal dynamics feel authentic.\n\n"
                    acting_text += f"Subtle physical acting - glances, gestures, posture - communicate volumes without words. This is the mark of skilled performers."
                    text_parts.append(acting_text)
                    
                    # 스토리텔링
                    story_text = "\n\n📝 Storytelling Craft\n\n"
                    story_text += f"'{title}' demonstrates exceptional storytelling craft. Narrative structure is thoughtfully constructed with satisfying payoffs.\n\n"
                    story_text += f"Character arcs are well-developed, with protagonists who grow in believable ways. Their journeys feel earned rather than manufactured.\n\n"
                    story_text += f"The screenplay balances multiple elements skillfully - exposition is woven naturally, themes explored without being preachy.\n\n"
                    story_text += f"There's impressive restraint. The film trusts its audience to pick up on subtleties rather than spelling everything out."
                    text_parts.append(story_text)
                    
                    # 테마
                    theme_text = "\n\n💭 Thematic Depth\n\n"
                    theme_text += f"Beyond surface entertainment, '{title}' explores meaningful themes that resonate on deeper levels.\n\n"
                    theme_text += f"The film grapples with universal experiences - identity, connection, purpose, loss, hope. These aren't treated superficially.\n\n"
                    theme_text += f"Heavier themes are handled with nuance. No easy answers or simplistic moralizing - just honest exploration.\n\n"
                    theme_text += f"Repeated viewings reveal additional layers of thematic richness that might be missed on first watch."
                    text_parts.append(theme_text)
                    
                    # 프로덕션 디자인
                    production_text = "\n\n🏛️ Production Design\n\n"
                    production_text += f"Production design creates a world that feels fully realized and lived-in. Every set, every location feels authentic.\n\n"
                    production_text += f"Attention to detail is evident in every frame. Background elements, props, set dressing - everything contributes to atmosphere.\n\n"
                    production_text += f"Visual worldbuilding supports the storytelling in essential ways. You understand characters better through their environments.\n\n"
                    production_text += f"Costume design also deserves mention - it reinforces character without being costume-y, feeling natural while communicating essential information."
                    text_parts.append(production_text)
                    
                    # 감정적 영향
                    emotional_text = "\n\n❤️ Emotional Impact\n\n"
                    emotional_text += f"'{title}' delivers genuine emotional impact without manipulation. The feelings it evokes are earned through authentic storytelling.\n\n"
                    emotional_text += f"There are moments that hit hard - scenes that will stay with you. The film isn't afraid to take emotional risks.\n\n"
                    emotional_text += f"Tone balance is handled well. Heavier moments are given space, while lighter moments provide relief without undermining seriousness.\n\n"
                    emotional_text += f"It might affect you differently depending on where you are in your own life when you watch it."
                    text_parts.append(emotional_text)
                    
                    # 평점
                    if rating:
                        rate_text = f"\n\n📊 Rating: {rating}/10\n\n"
                        rate_text += f"The {rating}/10 rating is well-deserved. This film earns every point through excellent filmmaking.\n\n"
                        rate_text += f"Personally, I might even rate it slightly higher. It's one of those films that grows on you with each viewing."
                        text_parts.append(rate_text)
                    
                    if runtime:
                        text_parts.append(f"\n\n⏱ Runtime: {runtime}\n\nThe pacing is perfect - despite the runtime, there's never a dull moment.")
                    
                    if budget > 0 or revenue > 0:
                        box_text = "\n\n💰 Box Office\n\n"
                        if budget > 0:
                            box_text += f"Budget: ${budget/1000000:.0f}M. "
                        if revenue > 0:
                            box_text += f"Worldwide: ${revenue/1000000:.0f}M."
                        text_parts.append(box_text)
                    
                    # 리뷰
                    try:
                        reviews = get_mixed_reviews(title_original or title, director, True, 2)
                        if reviews:
                            review_text = "\n\n💬 What Viewers Say\n\n"
                            for r in reviews:
                                r_text = re.sub(r'\s+', ' ', r.get("text", "")[:400]).strip()
                                if r_text:
                                    review_text += f'"{r_text}..."\n— {r.get("source", "Viewer")}\n\n'
                            text_parts.append(review_text)
                    except:
                        pass
                    
                    # 재시청
                    rewatch_text = "\n\n🔄 Rewatch Value\n\n"
                    rewatch_text += f"'{title}' is absolutely worth watching more than once. There are details you'll catch on subsequent viewings.\n\n"
                    rewatch_text += f"First watch gives you the story. Second watch reveals the craft. Each viewing offers something new.\n\n"
                    rewatch_text += f"I've already watched it multiple times and I'm not done finding new things to appreciate."
                    text_parts.append(rewatch_text)
                    
                    # 추천
                    recommend_text = "\n\n👥 Who Should Watch\n\n"
                    recommend_text += f"'{title}' will appeal to:\n\n"
                    recommend_text += f"• Fans of {genres.split(',')[0].strip() if genres else 'great cinema'} - essential viewing\n"
                    recommend_text += f"• Anyone who appreciates strong storytelling\n"
                    recommend_text += f"• Viewers looking for substance with entertainment\n"
                    recommend_text += f"• Film enthusiasts studying the craft"
                    text_parts.append(recommend_text)
                    
                    if trailer_url:
                        text_parts.append(f"\n\n🎬 Trailer\n\nWatch: {trailer_url}")

                    # ===== 최종 평가 (솔직한 리뷰) =====
                    final_rating = float(details.get("vote_average", 0)) if details else 0
                    
                    # 평점이 없으면 랜덤하게 결정
                    if final_rating == 0:
                        import random
                        final_rating = random.uniform(5.0, 8.5)
                    
                    if final_rating >= 8.0:
                        verdict = f"""

## 🎯 Final Verdict: Highly Recommended ⭐⭐⭐⭐⭐

'{title}' is a genuinely impressive film that delivers on multiple fronts. {director + "'s direction shows confidence and vision throughout." if director else "The direction shows confidence and vision throughout."}

**What Works Brilliantly:**
- Direction that knows exactly what it wants to achieve
- Performances that feel authentic and lived-in
- Technical craftsmanship in cinematography and sound
- A story that respects audience intelligence

**Minor Nitpicks:**
- A few scenes could be tighter
- Some may find the pacing deliberate

This is essential viewing. One of those films that reminds you why cinema matters.

**Score: {final_rating:.1f}/10**
"""
                    elif final_rating >= 6.5:
                        verdict = f"""

## 🎯 Final Verdict: Worth Watching ⭐⭐⭐⭐

'{title}' is a solid film with clear strengths, though not without flaws. It's well-made entertainment that delivers more than it disappoints.

**Strengths:**
- Competent direction with some standout moments
- Cast gives committed performances
- Production values are solid
- Has genuine moments of impact

**Weaknesses:**
- Pacing drags in the middle section
- Some predictable plot developments
- A few underdeveloped supporting characters
- The ending may not satisfy everyone

Recommended if you enjoy {genres.split(',')[0].strip() if genres else 'this genre'}. Not essential, but a good way to spend two hours.

**Score: {final_rating:.1f}/10**
"""
                    elif final_rating >= 5.0:
                        verdict = f"""

## 🎯 Final Verdict: Mixed Results ⭐⭐⭐

'{title}' is a film that shows ambition but doesn't fully deliver. There are things to appreciate, but also significant issues.

**What Works:**
- Some interesting ideas at the core
- A few memorable scenes
- Effort is visible in certain areas

**What Doesn't:**
- Uneven execution throughout
- Pacing problems that test patience
- Script needed more development
- Some performances feel miscast
- Technical aspects are inconsistent

For dedicated fans of {director if director else 'this style'} or completists only. Casual viewers can skip without regret.

**Score: {final_rating:.1f}/10**
"""
                    else:
                        verdict = f"""

## 🎯 Final Verdict: Disappointing ⭐⭐

'{title}' unfortunately fails to come together. Despite some potential, the execution falls short in too many areas.

**Limited Positives:**
- The concept had promise
- Occasional glimpses of what could have been

**Significant Problems:**
- Direction lacks focus and vision
- Performances don't connect
- Script has logical gaps and weak dialogue
- Technical execution is subpar
- The ending doesn't earn its moments

Hard to recommend to anyone but the most curious. There are better uses of your time.

**Score: {final_rating:.1f}/10**
"""
                    
                    text_parts.append(verdict)
                    
                    full_text = "\n".join(text_parts)
                    
                    images = []
                    for img in [details.get("poster"), details.get("backdrop"), movie.get("poster"), movie.get("backdrop")]:
                        if img and str(img).startswith("http") and img not in images:
                            images.append(img)

                    mark_content_used(
                        title=title,
                        author=director,
                        year=year,
                        topic=topic,
                        url=details.get("tmdb_url", "")
                    )
                    
                    article_data = {
                        "url": details.get("tmdb_url", "") or f"https://www.themoviedb.org/movie/{movie.get('id')}",
                        "title": f"{title} ({year})" if year else title,
                        "text": full_text,
                        "description": f"🎬 {title} ({year}) | {genres} | ⭐ {final_rating}/10",
                        "images": images,
                        "og_image": images[0] if images else "",
                        "domain": "themoviedb.org",
                        "trailer_url": trailer_url,
                        "movie_title": title,
                        "movie_title_en": title_original if is_korean else title,
                        "director": director,
                        "cast": cast,
                        "year": year,
                        "genres": genres,
                        "rating": final_rating,
                        "category": "classic" if is_classic else "trending",  # ← 추가됨!
                    }
                    article_data["goods_keywords"] = generate_search_keywords(article_data, topic)
                    articles.append(article_data)
                
                if articles:
                    articles = _enrich_with_behind_stories(articles, topic)
                    update_crawl_stats("tmdb", request_count, len(movies), len(articles), articles)
                    return articles, []
                    
        except Exception as e:
            logger.warning(f"TMDB failed: {e}")

    # ===== 2. 음악 주제 - YouTube (36개 시도) =====
    if "music" in topic_key or "song" in topic_key:
        logger.info(f"[{topic}] Trying YouTube...")
        
        try:
            from config.my_music import get_random_tracks, get_track_with_details, get_track_count
            from crawler.used_content_tracker import filter_unused_content, mark_content_used
            
            total = get_track_count()
            logger.info(f"[{topic}] Total tracks: {total}")
            
            request_count = 50  # 더 많이 요청 (중복 대비)
            _crawl_stats["requested"] = request_count
            
            tracks = get_random_tracks(request_count)
            _crawl_stats["received"] = len(tracks)
            logger.info(f"[{topic}] Got {len(tracks)} tracks")
            
            # ===== 중복 필터링 =====
            tracks = filter_unused_content(
                tracks, 
                topic, 
                title_key="title", 
                author_key="artist",
                year_key="year"
            )
            logger.info(f"[{topic}] After dedup: {len(tracks)} tracks")
            
            if tracks:
                articles = []
                for i, track in enumerate(tracks[:3]):
                    details = get_track_with_details(track.get("video_id")) or track
                    
                    title = details.get("title", "") or track.get("title", "")
                    artist = details.get("artist", "") or track.get("artist", "")
                    channel = details.get("channel", "") or track.get("channel", "")
                    song_title = details.get("song_title", "") or title
                    description = details.get("description", "") or track.get("description", "")
                    view_count = details.get("view_count", 0)
                    like_count = details.get("like_count", 0)
                    tags = details.get("tags", [])
                    thumbnail = details.get("thumbnail") or track.get("thumbnail")
                    
                    if not artist and channel:
                        artist = channel.replace(" - Topic", "").strip()
                    
                    # OST 확인
                    ost_info = None
                    combined = f"{title} {description} {' '.join(tags)}".lower()
                    ost_keywords = ["ost", "soundtrack", "original soundtrack", "motion picture", "from the movie"]
                    
                    if any(kw in combined for kw in ost_keywords):
                        ost_info = {"detected": True}
                        patterns = [r'from\s+["\']?([^"\']+)["\']?', r'([^-–]+)\s*(?:ost|soundtrack)']
                        for pattern in patterns:
                            match = re.search(pattern, combined, re.IGNORECASE)
                            if match:
                                movie = match.group(1).strip().title()
                                if 3 < len(movie) < 40:
                                    ost_info["movie"] = movie
                                    break
                    
                    style_idx = i % 3
                    text_parts = []
                    
                    # 인트로
                    intro = f"🎵 {artist} - {song_title}\n\n" if artist else f"🎵 {song_title}\n\n"
                    
                    if style_idx == 0:
                        intro += f"Today we're featuring an incredible track that deserves your full attention. "
                        if artist:
                            intro += f"'{song_title}' by {artist} grabs you from the very first note.\n\n"
                        intro += f"I discovered this recently and it's been on heavy rotation. There's something magical about how the melody flows, how the production builds.\n\n"
                        intro += f"This isn't just background music - it's a full experience that demands attention. Every listen reveals new details.\n\n"
                        intro += f"The production quality is immediately evident from the opening seconds."
                    elif style_idx == 1:
                        if artist:
                            intro += f"Have you heard '{song_title}' yet? If not, you're missing out on one of {artist}'s best tracks.\n\n"
                        intro += f"From the moment you press play, you know you're in for something special. The production is crisp, the melody is infectious.\n\n"
                        intro += f"I've played this more times than I can count, and it never gets old. That's the mark of truly great music.\n\n"
                        intro += f"What sets this apart is the attention to sonic detail."
                    else:
                        intro += f"Let me introduce you to a track that's been dominating my playlist: "
                        if artist:
                            intro += f"'{song_title}' by {artist}. A friend recommended this and I was hooked immediately.\n\n"
                        intro += f"You know that feeling when you discover music that just fits? That's exactly what happened here.\n\n"
                        intro += f"The more I listen, the more I appreciate the craftsmanship. Every element is carefully placed.\n\n"
                        intro += f"I've shared it with several friends and the response has been universally positive."
                    text_parts.append(intro)
                    
                    # OST 정보
                    if ost_info:
                        ost_text = "\n\n🎬 Featured in Film\n\n"
                        if ost_info.get("movie"):
                            ost_text += f"This track is featured in '{ost_info['movie']}', adding emotional depth to its already powerful sound.\n\n"
                            ost_text += f"The connection between music and visual storytelling creates unforgettable moments that elevate both the movie and the song.\n\n"
                            ost_text += f"If you've seen the film, hearing this will transport you back to that scene. If you haven't, consider this your invitation to experience it in its cinematic context.\n\n"
                            ost_text += f"Film soundtracks have unique power - they become forever linked with the emotions of the scenes they accompany."
                        else:
                            ost_text += f"This track has been featured in a film soundtrack, speaking to its cinematic quality and emotional impact.\n\n"
                            ost_text += f"Filmmakers choose songs that can carry the weight of visual storytelling. This track clearly has that power."
                        text_parts.append(ost_text)
                    
                    # ===== 추가 디테일 섹션들 =====
                    
                    # 아티스트 상세
                    if artist:
                        artist_detail = f"\n\n🎤 Artist Deep Dive: {artist}\n\n"
                        artist_detail += f"{artist}'s musical journey is one of constant evolution and artistic growth. From early beginnings to current success, their trajectory shows genuine artistic development.\n\n"
                        artist_detail += f"Their sound has developed a distinctive character that's immediately recognizable. While drawing from various influences, {artist} has forged something uniquely their own.\n\n"
                        artist_detail += f"The creative process for {artist} involves deep attention to detail and willingness to experiment. Each release shows consideration for both artistic integrity and listener experience.\n\n"
                        artist_detail += f"Beyond the music, {artist} has built a genuine connection with fans through authenticity and consistent quality. This relationship is evident in the passionate response to each new release."
                        text_parts.append(artist_detail)
                    
                    # 녹음 과정
                    recording = f"\n\n🎙️ Recording Process\n\n"
                    recording += f"The creation of '{song_title}' involved careful attention to every sonic detail. The recording process was designed to capture the emotional essence of the song.\n\n"
                    recording += f"Multiple takes were recorded to find the perfect performances. The final versions represent the best moments of inspiration and execution.\n\n"
                    recording += f"Production decisions were made with both artistic vision and sonic quality in mind. The result is a track that sounds great on any playback system.\n\n"
                    recording += f"Post-production work refined the raw recordings into the polished final product. Mixing and mastering brought out the best qualities of each element."
                    text_parts.append(recording)
                    
                    # ===== 가사 분석 - 가사가 있을 때만! =====
                    # description이나 tags에서 가사 관련 정보 확인
                    has_lyrics = False
                    lyrics_keywords = ["lyrics", "lyric", "vocal", "singing", "words", "verse", "chorus"]
                    instrumental_keywords = ["instrumental", "no vocal", "no lyrics", "ambient", "lo-fi", "lofi", "jazz", "classical", "orchestra", "piano solo", "guitar solo"]
                    
                    combined_text = f"{title} {description} {' '.join(tags)}".lower()
                    
                    # 인스트루멘탈/가사없는 장르인지 확인
                    is_instrumental = any(kw in combined_text for kw in instrumental_keywords)
                    
                    # 가사가 있는 것 같은지 확인 (보컬이 있으면)
                    has_vocal_hint = any(kw in combined_text for kw in ["vocal", "sing", "voice", "lyrics"])
                    
                    # 인스트루멘탈이 아니고, 일반적인 팝/록/힙합 등이면 가사가 있다고 가정
                    vocal_genres = ["pop", "rock", "hip hop", "hip-hop", "r&b", "soul", "country", "folk", "indie", "alternative", "k-pop", "kpop"]
                    is_vocal_genre = any(genre in combined_text for genre in vocal_genres)
                    
                    has_lyrics = (not is_instrumental) and (has_vocal_hint or is_vocal_genre)
                    
                    # 가사 분석 - 가사가 있을 때만 추가
                    if has_lyrics:
                        lyrics_deep = f"\n\n📜 Lyrical Analysis\n\n"
                        lyrics_deep += f"The lyrics of '{song_title}' reward close attention. There's depth beneath the surface that reveals itself on repeated listens.\n\n"
                        lyrics_deep += f"Themes explored in the lyrics touch on universal human experiences while maintaining a personal, specific quality. This balance of universal and particular is part of what makes the song resonate.\n\n"
                        lyrics_deep += f"Word choices are precise and evocative. Imagery creates vivid mental pictures that enhance the emotional impact of the music.\n\n"
                        lyrics_deep += f"The relationship between lyrics and melody is carefully crafted. Words fall naturally on beats, phrases breathe in the right places. This integration doesn't happen by accident."
                        text_parts.append(lyrics_deep)
                    else:
                        # 인스트루멘탈인 경우 다른 분석 추가
                        instrumental_analysis = f"\n\n🎹 Instrumental Journey\n\n"
                        instrumental_analysis += f"This is a purely instrumental piece, and that's its strength. Without lyrics to guide interpretation, the music speaks directly to emotion.\n\n"
                        instrumental_analysis += f"The absence of vocals creates space. Space for instruments to breathe. Space for listeners to project their own meanings.\n\n"
                        instrumental_analysis += f"Each instrument carries the narrative. The melody tells a story. The harmonies add emotional color. The rhythm drives the journey forward.\n\n"
                        instrumental_analysis += f"This is music that rewards both active listening and ambient enjoyment. It works as foreground or background, adapting to your attention level."
                        text_parts.append(instrumental_analysis)
                    
                    # 뮤직비디오 (있다면)
                    mv_text = f"\n\n🎬 Visual Companion\n\n"
                    mv_text += f"The visual presentation of '{song_title}' adds another dimension to the musical experience. Imagery was chosen to complement and enhance the song's themes.\n\n"
                    mv_text += f"Creative direction focused on capturing the song's emotional essence visually. The result is a cohesive audio-visual experience.\n\n"
                    mv_text += f"Visual storytelling works alongside the music to create deeper engagement. Viewers who experience both gain additional layers of meaning and appreciation."
                    text_parts.append(mv_text)
                    
                    # 라이브 퍼포먼스
                    live_text = f"\n\n🎸 Live Performance\n\n"
                    live_text += f"'{song_title}' translates powerfully to the live setting. The energy of live performance adds new dimensions to the recorded version.\n\n"
                    if artist:
                        live_text += f"{artist}'s live shows are known for their energy and authenticity. This track has become a highlight of setlists, drawing strong audience response.\n\n"
                    live_text += f"The song's structure lends itself well to live interpretation. There's room for spontaneity and variation while maintaining the core identity.\n\n"
                    live_text += f"Fan recordings of live performances show the track's impact in real-time. The connection between performer and audience during these moments is palpable."
                    text_parts.append(live_text)
                    
                    # 팬 반응
                    fan_response = f"\n\n💬 Fan Response\n\n"
                    fan_response += f"The reception to '{song_title}' has been overwhelmingly positive. Fans have embraced the track and made it their own in various ways.\n\n"
                    fan_response += f"Social media engagement shows how deeply the song connects. Personal stories of what the music means to individual listeners reveal its impact.\n\n"
                    fan_response += f"Cover versions, remixes, and reinterpretations by fans demonstrate the song's influence. It's become source material for creative expression.\n\n"
                    fan_response += f"The community that has formed around this music speaks to its power to bring people together around shared appreciation."
                    text_parts.append(fan_response)
                    
                    # 곡 분석
                    song_text = f"\n\n🎼 Track Analysis\n\n"
                    song_text += f"'{song_title}' demonstrates masterful composition and production. The structure is perfectly crafted, building tension and releasing it at the right moments.\n\n"
                    song_text += f"The production is impeccable. Every element sits perfectly in the mix - nothing fights for space, everything has its place.\n\n"
                    song_text += f"Melodically, it's instantly memorable without being repetitive. The hook catches you immediately, but verses provide variation.\n\n"
                    song_text += f"The arrangement evolves beautifully, keeping listeners engaged throughout."
                    text_parts.append(song_text)

                    # ===== 부기영화 스타일: 사운드 바이 사운드 분석 =====
                    sound_breakdown = f"\n\n🔬 Sound-by-Sound Breakdown\n\n"
                    sound_breakdown += f"Let's dissect what you're actually hearing:\n\n"
                    sound_breakdown += f"**0:00-0:30 (Intro):**\n"
                    sound_breakdown += f"Notice what comes in first. Is it a single instrument? A texture? This isn't random - it's the producer saying 'start here.' The intro establishes the sonic world you're entering.\n\n"
                    sound_breakdown += f"**The Verse:**\n"
                    sound_breakdown += f"Stripped back compared to the chorus. But listen to the subtle elements - the breathing room, the space between notes. This restraint makes the hook hit harder.\n\n"
                    sound_breakdown += f"**Pre-Chorus Build:**\n"
                    sound_breakdown += f"Something changes here. A filter opens. Layers add. The tension ratchets. You're being primed for release. Classic pop architecture, but executed with precision.\n\n"
                    sound_breakdown += f"**The Drop/Chorus:**\n"
                    sound_breakdown += f"Everything you've been waiting for. But listen past the obvious - what's the bass doing? How much stereo width opens up? The details separate good from great.\n\n"
                    sound_breakdown += f"**The Bridge:**\n"
                    sound_breakdown += f"Often overlooked, but this is where experimentation lives. Different energy. Sometimes a complete palette shift. The moment before the final chorus is crucial real estate."
                    text_parts.append(sound_breakdown)
                    
                    # ===== 부기영화 스타일: 프로덕션 해부 =====
                    production_anatomy = f"\n\n🛠️ Production Anatomy\n\n"
                    production_anatomy += f"Let's get technical about what makes this sound this way:\n\n"
                    production_anatomy += f"**Frequency Spectrum:**\n"
                    production_anatomy += f"Low end - punchy or subby? Muddy or clean? The bass decisions define the entire track's energy. This one knows exactly what it's doing down there.\n\n"
                    production_anatomy += f"**Midrange:**\n"
                    production_anatomy += f"Where vocals live. Where most instruments fight for space. Good production carves out room for everything. Great production makes it seem effortless.\n\n"
                    production_anatomy += f"**High End:**\n"
                    production_anatomy += f"Sparkle and air. The difference between a track that sounds expensive and one that sounds cheap often lives in the top frequencies.\n\n"
                    production_anatomy += f"**Stereo Field:**\n"
                    production_anatomy += f"What's in the center? What's on the sides? How wide does the mix go? Headphone listening reveals production decisions you miss on speakers.\n\n"
                    production_anatomy += f"**Dynamic Range:**\n"
                    production_anatomy += f"How much contrast between loud and soft? Modern pop often crushes dynamics. Does this track breathe or does it pummel?"
                    text_parts.append(production_anatomy)
                    
                    # ===== 부기영화 스타일: 아티스트 의도 해석 =====
                    artist_intent = f"\n\n🎯 Artist's Intent (아티스트 의도 해석)\n\n"
                    if artist:
                        artist_intent += f"What is {artist} really trying to communicate?\n\n"
                    else:
                        artist_intent += f"What is the artist really trying to communicate?\n\n"
                    artist_intent += f"**Surface Level:** Catchy melody, relatable hook. But that's just the entry point.\n\n"
                    artist_intent += f"**The Subtext:** Listen to the lyric choices. The imagery. The metaphors. There's a story being told that goes beyond the literal words.\n\n"
                    artist_intent += f"**Production as Message:** Why these sounds? Why this tempo? The sonic choices aren't just aesthetic - they're communicating something the words alone can't.\n\n"
                    artist_intent += f"**Career Context:** Where does this fit in their discography? What came before? What might come after? Artists evolve, and each release is a statement in an ongoing conversation.\n\n"
                    artist_intent += f"**The Unspoken:** Sometimes what's NOT in a song matters. Absences. Silences. Restraint. The choice not to do something is still a choice."
                    text_parts.append(artist_intent)
                    
                    # ===== 부기영화 스타일: 뮤직비디오 분석 (있다면) =====
                    mv_analysis = f"\n\n🎬 Visual Analysis (영상 분석)\n\n"
                    mv_analysis += f"If this track has a music video, here's how to read it:\n\n"
                    mv_analysis += f"**Opening Image:**\n"
                    mv_analysis += f"The first frame is a thesis statement. Before any action, what does the visual establish?\n\n"
                    mv_analysis += f"**Color Story:**\n"
                    mv_analysis += f"Music videos often use color more boldly than film. What's the dominant palette? When does it shift? Color = emotion.\n\n"
                    mv_analysis += f"**Performance vs Narrative:**\n"
                    mv_analysis += f"Are we watching the artist perform or watching a story unfold? Many videos blend both. The transitions between these modes carry meaning.\n\n"
                    mv_analysis += f"**Sync Points:**\n"
                    mv_analysis += f"When visuals sync to beats, it's not accidental. These moments of audio-visual unity are the editor saying 'feel this.'\n\n"
                    mv_analysis += f"**Final Frame:**\n"
                    mv_analysis += f"Like great films, great music videos end on resonant images. What's the last thing you see, and what does it add to the song's meaning?"
                    text_parts.append(mv_analysis)
                    
                    # 사운드
                    sound_text = "\n\n🎚 Sound & Production\n\n"
                    sound_text += f"The sonic quality is exceptional. Whether on studio monitors, headphones, or earbuds, it sounds fantastic.\n\n"
                    sound_text += f"The mix is clean and dynamic, with each element in its own space. Nothing steps on anything else, yet everything works in harmony.\n\n"
                    sound_text += f"Creative production choices add depth without cluttering. For the best experience, use quality headphones at moderate volume."
                    text_parts.append(sound_text)
                    
                    # 보컬
                    vocal_text = "\n\n🎤 Vocal Performance\n\n"
                    vocal_text += f"The vocal performance is exceptional. Real emotion is conveyed through every phrase, every note choice.\n\n"
                    vocal_text += f"Technical skill is evident but never at the expense of feeling. The voice serves the song rather than dominating.\n\n"
                    vocal_text += f"Dynamic range is used effectively - quiet intimate moments contrast beautifully with powerful crescendos.\n\n"
                    vocal_text += f"There's authenticity in the delivery that can't be faked. You believe what you're hearing."
                    text_parts.append(vocal_text)
                    
                    # 악기
                    instrument_text = "\n\n🎹 Instrumentation\n\n"
                    instrument_text += f"The instrumental arrangement demonstrates sophisticated musical thinking. Each element is chosen with purpose.\n\n"
                    instrument_text += f"The interplay between instruments creates a rich sonic tapestry. Nothing feels extraneous.\n\n"
                    instrument_text += f"Particular attention has been paid to texture. The sonic palette evolves throughout the track.\n\n"
                    instrument_text += f"Whether you focus on individual elements or the whole picture, the arrangement rewards attention."
                    text_parts.append(instrument_text)
                    
                    # 믹싱
                    mixing_text = "\n\n🎛️ Mixing & Mastering\n\n"
                    mixing_text += f"The mix is pristine. Every element has its place in the stereo field and frequency spectrum.\n\n"
                    mixing_text += f"Balance between elements is perfect - vocals sit naturally against instrumentation without fighting for space.\n\n"
                    mixing_text += f"The mastering provides punch and presence without sacrificing dynamic range. This sounds great at any volume.\n\n"
                    mixing_text += f"Professional polish is evident throughout, but it never feels overly processed. There's warmth here."
                    text_parts.append(mixing_text)
                    
                    # 무드
                    mood_text = "\n\n🌙 Mood & Atmosphere\n\n"
                    mood_text += f"'{song_title}' creates a distinctive atmosphere that envelops you from the first moment.\n\n"
                    mood_text += f"The mood is consistent throughout while still offering variation. It's like entering a space with its own emotional climate.\n\n"
                    mood_text += f"There's something transportive about the overall vibe - it takes you somewhere else.\n\n"
                    mood_text += f"This atmospheric quality is what makes certain songs perfect for specific moments."
                    text_parts.append(mood_text)
                    
                    # 리듬
                    rhythm_text = "\n\n🥁 Rhythm & Groove\n\n"
                    rhythm_text += f"The rhythmic foundation is rock solid. It provides the backbone that everything else builds upon.\n\n"
                    rhythm_text += f"There's an undeniable groove that makes physical response almost involuntary. Your body wants to move.\n\n"
                    rhythm_text += f"Subtle variations in rhythmic patterns keep things interesting without disrupting the flow.\n\n"
                    rhythm_text += f"The interplay between rhythm section elements creates something greater than the sum of its parts."
                    text_parts.append(rhythm_text)
                    
                    # 통계
                    if view_count > 0 or like_count > 0:
                        stats_text = "\n\n📊 Popularity\n\n"
                        if view_count >= 1000000:
                            stats_text += f"With over {view_count/1000000:.1f}M views, this has resonated with a massive audience.\n\n"
                        elif view_count > 0:
                            stats_text += f"Currently at {view_count:,} views and growing steadily.\n\n"
                        if like_count >= 1000:
                            stats_text += f"With {like_count/1000:.0f}K likes, the approval is strong."
                        text_parts.append(stats_text)
                    
                    if tags:
                        tag_text = f"\n\n🏷 Genre: {', '.join(tags[:6])}\n\n"
                        tag_text += f"The genre blend is effective. Various influences are woven together seamlessly.\n\n"
                        tag_text += f"If you're a fan of these styles, this will feel both familiar and fresh."
                        text_parts.append(tag_text)
                    
                    # 청취
                    listen_text = "\n\n🎧 Listening Experience\n\n"
                    listen_text += f"This works beautifully in many contexts - focused listening, background music, or active engagement.\n\n"
                    listen_text += f"Great for: morning commutes, workouts, creative work, evening wind-down, road trips.\n\n"
                    listen_text += f"No matter my mood or activity, it seems to fit and enhance the moment."
                    text_parts.append(listen_text)
                    
                    # 감정 여정
                    journey_text = "\n\n🎢 Emotional Journey\n\n"
                    journey_text += f"'{song_title}' takes listeners on a genuine emotional journey over its runtime.\n\n"
                    journey_text += f"The song doesn't stay in one emotional place - it develops, shifts, builds, and resolves satisfyingly.\n\n"
                    journey_text += f"There are moments of tension and release, anticipation and payoff. This arc-like structure is what makes some songs feel like complete experiences.\n\n"
                    journey_text += f"By the end, you've been somewhere emotionally. That journey is what makes music meaningful."
                    text_parts.append(journey_text)
                    
                    # 리플레이
                    replay_text = "\n\n🔁 Replay Value\n\n"
                    replay_text += f"This is a track with exceptional replay value. It doesn't wear out its welcome no matter how many times you return.\n\n"
                    replay_text += f"Each listen reveals something new - a detail you hadn't noticed, a production choice that suddenly clicks.\n\n"
                    replay_text += f"Some songs feel finished after a few plays. This one keeps giving.\n\n"
                    replay_text += f"I've lost count of how many times I've listened and I'm still not tired of it."
                    text_parts.append(replay_text)
                    
                    # 리뷰
                    try:
                        reviews = get_mixed_reviews(song_title, artist, False, 2)
                        if reviews:
                            review_text = "\n\n💬 What Listeners Say\n\n"
                            for r in reviews:
                                r_text = re.sub(r'\s+', ' ', r.get("text", "")[:400]).strip()
                                if r_text:
                                    src = r.get("source", "Fan")
                                    sub = r.get("subreddit", "")
                                    label = f"{src} ({sub})" if sub else src
                                    review_text += f'"{r_text}..."\n— {label}\n\n'
                            text_parts.append(review_text)
                    except:
                        pass
                    
                    # 플레이리스트
                    playlist_text = "\n\n📋 Playlist Ideas\n\n"
                    playlist_text += f"'{song_title}' fits many playlist contexts:\n\n"
                    playlist_text += f"• Morning motivation\n• Workout sessions\n• Creative work\n• Evening wind-down\n• Road trip soundtrack\n\n"
                    playlist_text += f"The versatility makes it a playlist essential."
                    text_parts.append(playlist_text)
                    
                    # 유사
                    if artist:
                        similar_text = f"\n\n🔀 If You Like This\n\n"
                        similar_text += f"Explore more of {artist}'s catalog - there's plenty of quality waiting.\n\n"
                        similar_text += f"Use this as a jumping-off point to discover related artists."
                        text_parts.append(similar_text)

                    # ===== 최종 평가 (솔직한 리뷰) =====
                    # 음악은 평점 데이터가 없으므로 랜덤하게 다양한 리뷰 생성
                    import random
                    review_score = random.uniform(5.5, 9.5)
                    
                    if review_score >= 8.5:
                        # 강력 추천
                        verdict = f"""

## 🎯 Final Verdict: Outstanding ⭐⭐⭐⭐⭐

'{song_title}' by {artist if artist else 'this artist'} is genuinely exceptional. This is the kind of track that reminds you why you love music.

**What Makes It Special:**
- Production is polished and purposeful
- Melody sticks with you long after listening
- Emotional delivery feels authentic
- High replay value

**Minor Notes:**
- Some may prefer a different mix
- The bridge could be slightly stronger

Essential listening. Add to your playlist immediately.

**Rating: {review_score:.1f}/10**
"""
                    elif review_score >= 7.0:
                        # 추천
                        verdict = f"""

## 🎯 Final Verdict: Recommended ⭐⭐⭐⭐

'{song_title}' is a solid track that delivers on its promises. Not groundbreaking, but genuinely enjoyable.

**Strengths:**
- Catchy hook that works
- Competent production
- Good energy throughout
- Worth multiple listens

**Room for Improvement:**
- Lyrics could be more distinctive
- Structure is somewhat predictable
- Doesn't push boundaries

If you enjoy {artist if artist else 'this style'}, you'll likely appreciate this. Good addition to any playlist.

**Rating: {review_score:.1f}/10**
"""
                    elif review_score >= 5.5:
                        # 보통
                        verdict = f"""

## 🎯 Final Verdict: Decent but Forgettable ⭐⭐⭐

'{song_title}' is... fine. It's not bad, but it doesn't leave a lasting impression either.

**What Works:**
- Technically competent
- Some enjoyable moments
- Inoffensive listen

**What Doesn't:**
- Lacks a memorable hook
- Generic production choices
- Doesn't stand out from similar tracks
- Limited replay motivation

For background listening or completists. Others might want to explore more distinctive options.

**Rating: {review_score:.1f}/10**
"""
                    else:
                        # 비추천
                        verdict = f"""

## 🎯 Final Verdict: Skip This One ⭐⭐

'{song_title}' unfortunately doesn't deliver. There might be an audience for this, but it's hard to recommend broadly.

**Limited Appeal:**
- Some effort is visible
- Might work for specific tastes

**Issues:**
- Production feels dated or misguided
- Hook doesn't land
- Awkward moments throughout
- Better alternatives exist in this genre

Unless you're a dedicated fan, your time is better spent elsewhere.

**Rating: {review_score:.1f}/10**
"""
                    
                    text_parts.append(verdict)
                    
                    full_text = "\n".join(text_parts)

                    mark_content_used(
                        title=song_title,
                        author=artist,
                        year=track.get("year", ""),
                        topic=topic,
                        url=track.get("url", "")
                    )
                    
                    article_data = {
                        "url": details.get("url", "") or track.get("url", ""),
                        "title": f"{artist} - {song_title}" if artist else song_title,
                        "text": full_text,
                        "description": f"🎵 {artist} - {song_title}" if artist else f"🎵 {song_title}",
                        "images": [thumbnail] if thumbnail else [],
                        "og_image": thumbnail or "",
                        "domain": "youtube.com",
                        "embed_url": details.get("embed_url", "") or track.get("embed_url", ""),
                        "artist": artist,
                        "song_title": song_title,
                        "ost_info": ost_info,
                        "category": "classic" if is_classic_artist(artist) else "trending",  # ← 추가!
                    }
                    article_data["goods_keywords"] = generate_search_keywords(article_data, topic)
                    articles.append(article_data)
                
                if articles:
                    articles = _enrich_with_behind_stories(articles, topic)
                    update_crawl_stats("youtube", request_count, len(tracks), len(articles), articles)
                    return articles, []
                    
        except Exception as e:
            logger.warning(f"YouTube failed: {e}")

    # ===== 3. K-Beauty =====
    if "k-beauty" in topic_key or "beauty" in topic_key or "skincare" in topic_key:
        logger.info(f"[{topic}] Trying K-Beauty APIs...")
        
        try:
            if API_CLIENTS_AVAILABLE:
                client = KBeautyClient()
                products = client.search_products("korean skincare", limit=10)
                
                if products:
                    articles = []
                    for i, product in enumerate(products[:3]):
                        ingredients_info = client.extract_ingredients_info(product.get("ingredients", ""))
                        
                        text_parts = []
                        text_parts.append(f"🧴 {product.get('name', 'Product')}\n\n")
                        text_parts.append(f"**Brand:** {product.get('brand', 'Unknown')}\n\n")
                        
                        if product.get("categories"):
                            text_parts.append(f"**Category:** {product.get('categories')}\n\n")
                        
                        if ingredients_info.get("key_ingredients"):
                            text_parts.append("## 🔬 Key Ingredients Analysis\n\n")
                            for ing in ingredients_info["key_ingredients"]:
                                text_parts.append(f"- **{ing['name_en'].title()}** ({ing['name_ko']}): {ing['benefit']}\n")
                            text_parts.append("\n")
                        
                        # ===== 확장된 내용 (2배) =====
                        text_parts.append("""

## 🧴 Understanding K-Beauty Philosophy

Korean skincare isn't just about products—it's a philosophy centered on prevention, hydration, and gentle care. This approach has revolutionized how people worldwide think about their skin.

### The K-Beauty Difference

**Prevention over Treatment:** Rather than waiting for problems to appear and then treating them aggressively, K-beauty focuses on maintaining healthy skin through consistent, gentle care.

**Layering Technique:** The famous multi-step routine isn't about using more products—it's about layering lightweight formulas that work synergistically. Each layer builds upon the previous one.

**Ingredient Innovation:** Korean beauty brands are at the forefront of ingredient research, often introducing novel ingredients years before they become mainstream elsewhere.

### The Science of Hydration

Hydration is the cornerstone of K-beauty. Well-hydrated skin functions better, looks healthier, and ages more gracefully.

**Why Hydration Matters:**
- Maintains skin barrier integrity
- Improves elasticity and plumpness
- Reduces appearance of fine lines
- Helps other products absorb better
- Creates a healthy, dewy glow

**Hydrating Ingredients to Look For:**
- Hyaluronic Acid (히알루론산): Holds 1000x its weight in water
- Glycerin: Classic humectant that draws moisture
- Beta-Glucan: Soothing hydrator for sensitive skin
- Panthenol: Vitamin B5 that repairs and hydrates
- Squalane: Mimics natural skin oils

## 💆 Application Techniques

How you apply products matters as much as what you apply. Korean beauty emphasizes gentle, intentional application.

### The Patting Method
Instead of rubbing products in, gently pat them onto skin. This:
- Increases absorption
- Prevents tugging and irritation
- Warms the product for better penetration
- Stimulates circulation

### The 7-Skin Method
For extra hydration, apply thin layers of toner up to 7 times, allowing each to absorb before adding the next. This builds deep, lasting hydration.

### Facial Massage
Incorporate gentle massage when applying serums and creams:
- Promotes lymphatic drainage
- Reduces puffiness
- Improves product absorption
- Relaxes facial muscles

## 👩 Skin Type Recommendations

### Oily Skin (지성 피부)
**Focus on:** Oil control without stripping
**Key ingredients:** Niacinamide, BHA, Tea Tree, Green Tea
**Texture preference:** Gel, water-based, lightweight
**Tips:** Don't skip moisturizer—dehydrated oily skin produces more oil

### Dry Skin (건성 피부)
**Focus on:** Deep hydration and barrier repair
**Key ingredients:** Ceramides, Squalane, Shea Butter, Hyaluronic Acid
**Texture preference:** Rich creams, oils, sleeping masks
**Tips:** Layer multiple hydrating products, use occlusive final step

### Combination Skin (복합성 피부)
**Focus on:** Balance—hydrate dry areas, control oily zones
**Key ingredients:** Lightweight hydrators, gentle acids
**Texture preference:** Gel-creams, essences
**Tips:** Consider multi-masking with different products for different zones

### Sensitive Skin (민감성 피부)
**Focus on:** Calming, barrier repair, minimal ingredients
**Key ingredients:** Centella Asiatica, Madecassoside, Aloe, Oat
**Texture preference:** Fragrance-free, simple formulas
**Tips:** Patch test everything, introduce new products slowly

### Acne-Prone Skin (여드름성 피부)
**Focus on:** Gentle exfoliation, non-comedogenic products
**Key ingredients:** Salicylic Acid, Propolis, Tea Tree, Zinc
**Texture preference:** Non-comedogenic, oil-free
**Tips:** Don't over-exfoliate, maintain hydration

## 🏢 Understanding K-Beauty Brands

### Heritage Brands
**Sulwhasoo (설화수):** Luxury brand rooted in Korean herbal medicine, known for ginseng formulas
**The History of Whoo:** Premium brand inspired by royal Korean beauty secrets
**Amorepacific:** Parent company of many K-beauty brands, known for green tea expertise

### Innovation Leaders
**COSRX:** Cult favorite for effective, no-nonsense formulas
**Some By Mi:** Known for the 30-day miracle line
**Klairs:** Gentle, sensitive-skin friendly formulations
**Beauty of Joseon:** Traditional ingredients in modern formulas

### Accessible Favorites
**Innisfree:** Nature-inspired, affordable quality
**Etude House:** Fun, youthful branding with solid formulas
**Missha:** Great value, often compared to luxury alternatives

## 📋 Building Your Routine

### Morning Routine
1. **Gentle Cleanser:** Remove overnight buildup
2. **Toner:** Prep skin for absorption
3. **Essence:** Lightweight hydration layer
4. **Serum:** Targeted treatment (Vitamin C for brightening)
5. **Moisturizer:** Seal in hydration
6. **Sunscreen:** Non-negotiable protection (SPF 30+)

### Evening Routine
1. **Oil Cleanser:** Remove makeup and sunscreen
2. **Water Cleanser:** Deep clean pores
3. **Exfoliant:** 2-3x weekly (AHA/BHA)
4. **Toner:** Balance and prep
5. **Essence:** Hydration base
6. **Serum:** Treatment (Retinol, Niacinamide)
7. **Eye Cream:** Delicate area care
8. **Moisturizer:** Nourish and protect
9. **Sleeping Mask:** 2-3x weekly for extra boost

## 🌟 Trending Ingredients

### Centella Asiatica (병풀)
The "tiger grass" is beloved for its soothing, healing properties. Look for it as CICA, Madecassoside, or Asiaticoside.

### Propolis (프로폴리스)
Bee-derived ingredient rich in antioxidants and antibacterial properties. Excellent for acne-prone skin.

### Fermented Ingredients
Fermentation increases ingredient potency and bioavailability. Popular fermented ingredients include Galactomyces, Bifida, and fermented rice.

### Mugwort (쑥)
Traditional Korean ingredient for calming sensitive, irritated skin. Often found in toners and masks.

### Rice (쌀)
Brightening and softening, rice water and rice bran are staples in Korean beauty for achieving luminous skin.

## 💡 Pro Tips

1. **Double Cleanse Always:** Even if you didn't wear makeup, sunscreen needs proper removal
2. **Essence is Not Optional:** This is the heart of Korean skincare
3. **Sunscreen Reapplication:** Every 2 hours when exposed to sun
4. **Less is More for Actives:** Don't use all potent ingredients together
5. **Listen to Your Skin:** Adjust routine based on how your skin feels
6. **Consistency Over Products:** Regular basic routine beats sporadic fancy products
""")
                        
                        full_text = "".join(text_parts)
                        
                        articles.append({
                            "url": f"https://world.openbeautyfacts.org/product/{product.get('name', '')}",
                            "title": product.get("name", "K-Beauty Product"),
                            "text": full_text,
                            "description": f"K-Beauty product: {product.get('name')} by {product.get('brand')}",
                            "images": [product.get("image")] if product.get("image") else [],
                            "og_image": product.get("image", ""),
                            "domain": "openbeautyfacts.org",
                            "enriched": {"ingredients": ingredients_info, "brand": product.get("brand")}
                        })
                    
                    if articles:
                        articles = _enrich_with_behind_stories(articles, topic)
                        update_crawl_stats("openbeautyfacts", 10, len(products), len(articles), articles)
                        return articles, []
                        
        except Exception as e:
            logger.warning(f"K-Beauty API failed: {e}")
            
    # ===== 4. IT/Tech =====
    if "it-tech" in topic_key or "tech" in topic_key or "technology" in topic_key:
        logger.info(f"[{topic}] Trying Tech APIs...")
        
        try:
            if API_CLIENTS_AVAILABLE:
                client = TechClient()
                products = client.get_product_hunt_trending(limit=15)
                
                if products:
                    articles = []
                    for i, product in enumerate(products[:3]):
                        text_parts = []
                        text_parts.append(f"🚀 {product.get('name', 'Product')}\n\n")
                        text_parts.append(f"{product.get('tagline', '')}\n\n")
                        
                        if product.get("votes"):
                            text_parts.append(f"**Upvotes:** {product.get('votes')} 🔥\n\n")
                        
                        specs = client.extract_specs(product.get("tagline", ""))
                        
                        # ===== 확장된 내용 (2배) =====
                        text_parts.append("""

## ⚙️ Technical Deep Dive

Understanding the technical aspects of new technology helps you make informed decisions and get the most out of your devices.

### Evaluating Tech Products

When assessing any new tech product, consider these key factors:

**Performance Specifications**
- Processor: The brain of the device. Look for recent generations (M-series for Apple, Snapdragon 8 Gen for Android, latest Intel/AMD for PCs)
- RAM: More is better for multitasking. 8GB minimum for most users, 16GB+ for power users
- Storage: SSDs are now standard. Consider your storage needs carefully—cloud options can supplement local storage
- Display: Resolution, refresh rate, and panel type (OLED vs LCD) all impact experience

**Build Quality**
- Materials matter for durability and feel
- Water resistance ratings (IP67, IP68) for mobile devices
- Keyboard and trackpad quality for laptops
- Port selection and connectivity options

**Software Ecosystem**
- Operating system updates and support timeline
- App availability and optimization
- Integration with other devices you own
- Privacy and security features

### Understanding Specifications

**Processors Explained:**
- **Apple M-series:** Industry-leading efficiency and performance for Mac
- **Snapdragon:** Premium Android mobile chips, excellent for AI tasks
- **Intel Core:** Traditional PC standard, ultra/i5/i7/i9 tiers
- **AMD Ryzen:** Strong multi-core performance, great value

**Display Technologies:**
- **OLED:** Perfect blacks, vibrant colors, potential for burn-in
- **Mini-LED:** Excellent HDR, no burn-in risk
- **IPS LCD:** Good color accuracy, more affordable
- **Refresh Rate:** 60Hz standard, 90-144Hz smoother experience

**Battery Considerations:**
- mAh capacity indicates total charge
- Actual battery life depends on efficiency
- Fast charging speeds vary significantly
- Battery health degrades over time—consider replaceable options

## 💡 Tips & Best Practices

### Getting Started with New Devices

1. **Initial Setup**
   - Take time during setup to configure privacy settings
   - Enable two-factor authentication immediately
   - Set up backup solutions before storing important data
   - Register the product for warranty coverage

2. **Optimization**
   - Disable unnecessary notifications and background apps
   - Configure power settings for your usage pattern
   - Learn keyboard shortcuts for efficiency
   - Explore accessibility features—many are useful for everyone

3. **Maintenance**
   - Keep software updated for security and performance
   - Regularly clean physical components
   - Monitor storage usage and clear unnecessary files
   - Check battery health periodically

### Security Fundamentals

**Essential Security Practices:**
- Use unique, strong passwords for each account
- Enable two-factor authentication everywhere possible
- Keep all software and firmware updated
- Be cautious with email attachments and links
- Use reputable security software
- Regular backups protect against ransomware

**Privacy Considerations:**
- Review app permissions regularly
- Limit location tracking to when necessary
- Consider using a VPN on public networks
- Be mindful of data collection in free services

## 🔄 Upgrade Considerations

### When to Upgrade

Not every new release requires an upgrade. Consider upgrading when:

- Current device no longer receives security updates
- Performance significantly impacts productivity
- New features genuinely benefit your workflow
- Repair costs approach replacement cost
- Battery no longer holds reasonable charge

### When to Wait

- New release is incremental improvement
- Current device meets all your needs
- Waiting for next-generation technology
- Financial considerations suggest waiting

### Making the Transition

**Before Upgrading:**
- Back up all important data
- Document accounts and passwords
- List apps and settings to restore
- Check trade-in values for current device

**After Upgrading:**
- Properly erase old device before selling/recycling
- Take time to learn new features
- Reconfigure settings for your preferences
- Update linked devices and accounts

## 🌐 Ecosystem Integration

### Building a Connected Setup

Modern tech works best as part of an integrated ecosystem. Consider how devices communicate:

**Apple Ecosystem:**
- AirDrop for seamless file sharing
- Handoff for continuity between devices
- iCloud for synced data
- Universal Clipboard across devices

**Android/Google Ecosystem:**
- Google Drive integration
- Phone Hub on Chromebooks
- Nearby Share for file transfer
- Cross-device clipboard

**Windows Ecosystem:**
- Phone Link for Android integration
- OneDrive sync
- Microsoft 365 across devices
- Windows Hello for authentication

### Cross-Platform Considerations

If you use multiple ecosystems:
- Choose cloud services that work everywhere (Google Drive, Dropbox)
- Use cross-platform apps when possible
- Be aware of feature limitations across platforms
- Consider your primary platform for major purchases

## 🔮 Emerging Technologies

### What's Coming Next

**AI Integration:**
- On-device AI processing becoming standard
- AI assistants more capable and contextual
- Generative AI in creative applications
- AI-powered photography improvements

**Connectivity:**
- Wi-Fi 7 for faster, more reliable connections
- 5G Advanced for improved mobile speeds
- Satellite connectivity for remote areas
- Matter standard for smart home unification

**Display Technology:**
- Foldable displays maturing
- AR/VR headsets evolving
- Higher refresh rates becoming standard
- Mini-LED and micro-LED advancement

### Future-Proofing Purchases

- Buy for today's needs, not theoretical future use
- Prioritize devices with longer software support
- Consider upgradability where possible
- Balance cutting-edge features with proven reliability
""")
                        
                        full_text = "".join(text_parts)
                        
                        articles.append({
                            "url": product.get("website", ""),
                            "title": product.get("name", "Tech Product"),
                            "text": full_text,
                            "description": product.get("tagline", ""),
                            "images": [product.get("image")] if product.get("image") else [],
                            "og_image": product.get("image", ""),
                            "domain": "producthunt.com",
                            "enriched": {"specs": specs, "votes": product.get("votes")}
                        })
                    
                    if articles:
                        articles = _enrich_with_behind_stories(articles, topic)
                        update_crawl_stats("producthunt", 15, len(products), len(articles), articles)
                        return articles, []
        except Exception as e:
            logger.warning(f"Tech API failed: {e}")

    # ===== 5. Blockchain/Crypto =====
    if "blockchain" in topic_key or "crypto" in topic_key or "bitcoin" in topic_key:
        logger.info(f"[{topic}] Trying Blockchain APIs...")
        
        try:
            if API_CLIENTS_AVAILABLE:
                client = BlockchainClient()
                trending = client.get_trending_coins(limit=10)
                market = client.get_market_data()
                
                if trending:
                    articles = []
                    for i, coin in enumerate(trending[:3]):
                        details = client.get_coin_details(coin.get("name", "").lower().replace(" ", "-"))
                        
                        text_parts = []
                        text_parts.append(f"₿ {coin.get('name', '')} ({coin.get('symbol', '')})\n\n")
                        
                        if details:
                            if details.get("current_price_usd"):
                                text_parts.append(f"**Current Price:** ${details['current_price_usd']:,.2f}\n")
                            if details.get("price_change_24h"):
                                change = details['price_change_24h']
                                emoji = "📈" if change > 0 else "📉"
                                text_parts.append(f"**24h Change:** {emoji} {change:.2f}%\n")
                            if details.get("market_cap_usd"):
                                text_parts.append(f"**Market Cap:** ${details['market_cap_usd']:,.0f}\n\n")
                            if details.get("description"):
                                text_parts.append(f"{details['description'][:500]}...\n\n")
                        
                        if market:
                            text_parts.append("## 📊 Market Overview\n\n")
                            if market.get("total_market_cap_usd"):
                                text_parts.append(f"- Total Market Cap: ${market['total_market_cap_usd']/1e12:.2f}T\n")
                            if market.get("btc_dominance"):
                                text_parts.append(f"- BTC Dominance: {market['btc_dominance']:.1f}%\n\n")
                        
                        # ===== 확장된 내용 (2배) =====
                        text_parts.append("""

## 🔗 Understanding Blockchain Technology

Blockchain technology extends far beyond cryptocurrency. At its core, it's a distributed ledger technology that enables secure, transparent, and immutable record-keeping.

### How Blockchain Works

**Basic Concepts:**
- **Blocks:** Containers of transaction data linked together
- **Chain:** The sequence of blocks forming a complete history
- **Nodes:** Computers that maintain copies of the blockchain
- **Consensus:** The mechanism by which nodes agree on the state

**Key Properties:**
- **Immutability:** Once recorded, data cannot be altered
- **Transparency:** All transactions are visible on public chains
- **Decentralization:** No single point of control or failure
- **Security:** Cryptographic protection of all data

### Consensus Mechanisms

**Proof of Work (PoW):**
- Original mechanism used by Bitcoin
- Miners compete to solve complex puzzles
- Very secure but energy-intensive
- Slower transaction processing

**Proof of Stake (PoS):**
- Validators stake tokens as collateral
- Energy-efficient alternative to PoW
- Ethereum transitioned to PoS in 2022
- Different centralization trade-offs

**Other Mechanisms:**
- Delegated Proof of Stake (DPoS)
- Proof of Authority (PoA)
- Proof of History (PoH) - used by Solana

## 📊 Market Dynamics

### Understanding Crypto Markets

Cryptocurrency markets are notoriously volatile but follow certain patterns:

**Market Cycles:**
- Bull markets can see exponential gains
- Bear markets test conviction and patience
- Halving events historically precede Bitcoin rallies
- Altcoin seasons often follow Bitcoin strength

**Key Indicators:**
- Market capitalization trends
- Trading volume analysis
- Fear and Greed Index
- On-chain metrics (active addresses, transaction counts)
- Exchange inflows/outflows

**Correlation Factors:**
- Macro economic conditions
- Regulatory developments
- Institutional adoption news
- Technological upgrades and launches

### Risk Management

**Essential Strategies:**
- Never invest more than you can afford to lose
- Dollar-cost averaging reduces timing risk
- Diversification across projects and sectors
- Take profits on the way up
- Have a clear investment thesis

## 🔐 Security Essentials

### Protecting Your Assets

**Wallet Types:**
- **Hardware Wallets:** Most secure for long-term storage (Ledger, Trezor)
- **Software Wallets:** Convenient for active use (MetaMask, Trust Wallet)
- **Exchange Wallets:** Easiest but you don't control keys
- **Paper Wallets:** Cold storage option, requires careful handling

**Security Best Practices:**
1. Use hardware wallets for significant holdings
2. Never share your seed phrase with anyone
3. Verify addresses carefully before sending
4. Enable all available security features
5. Be skeptical of too-good-to-be-true offers

### Common Threats

**Phishing:**
- Fake websites mimicking legitimate services
- Social media scams with "giveaways"
- Impersonation of support staff

**Smart Contract Risks:**
- Always verify contract addresses
- Be cautious with token approvals
- Research protocols before interacting

**Exchange Risks:**
- Not your keys, not your coins
- Consider withdrawal limits and KYC requirements
- Monitor exchange solvency news

## 📜 Regulatory Landscape

### Global Regulatory Status

Regulation varies significantly by jurisdiction and continues to evolve:

**United States:**
- SEC increasing enforcement actions
- Ongoing debate about security classification
- State-by-state money transmitter requirements
- Tax reporting requirements on exchanges

**European Union:**
- MiCA regulation providing framework
- Generally more accommodating approach
- Focus on consumer protection

**Asia:**
- Japan: Progressive, licensed exchanges
- South Korea: Regulated but active market
- China: Comprehensive ban on crypto activities
- Singapore: Balanced regulatory approach

### Tax Considerations

- Most jurisdictions treat crypto as property for tax purposes
- Trading triggers capital gains/losses
- Mining and staking income is often taxable
- Keep detailed records of all transactions
- Consult with tax professionals familiar with crypto

## 🛠️ DeFi and Web3

### Decentralized Finance (DeFi)

DeFi recreates traditional financial services on blockchain:

**Key DeFi Applications:**
- **DEXs (Decentralized Exchanges):** Trade without intermediaries
- **Lending Protocols:** Earn yield or borrow against crypto
- **Yield Farming:** Provide liquidity for rewards
- **Stablecoins:** Crypto pegged to fiat currencies

**Risks to Consider:**
- Smart contract vulnerabilities
- Impermanent loss in liquidity provision
- Protocol governance risks
- Regulatory uncertainty

### NFTs and Digital Ownership

**Beyond Art:**
- Gaming assets and virtual worlds
- Event tickets and memberships
- Digital identity and credentials
- Music royalties and licensing

## 🔮 Future Developments

### Scaling Solutions

**Layer 2 Technologies:**
- Lightning Network for Bitcoin
- Rollups (Optimistic and ZK) for Ethereum
- Sidechains for specific applications

**Cross-Chain Communication:**
- Bridge protocols connecting networks
- Interoperability standards emerging
- Multi-chain future becoming reality

### Institutional Adoption

- Spot ETF approvals expanding access
- Corporate treasury allocations
- Traditional finance integration
- Central Bank Digital Currencies (CBDCs)
""")
                        
                        full_text = "".join(text_parts)
                        
                        articles.append({
                            "url": details.get("homepage", "") or f"https://www.coingecko.com/en/coins/{coin.get('name', '').lower()}",
                            "title": f"{coin.get('name', '')} ({coin.get('symbol', '')}) - Crypto Update",
                            "text": full_text,
                            "description": f"Cryptocurrency update for {coin.get('name')}",
                            "images": [coin.get("thumb")] if coin.get("thumb") else [],
                            "og_image": details.get("image", "") or coin.get("thumb", ""),
                            "domain": "coingecko.com",
                            "enriched": {"price_data": details, "market_data": market}
                        })
                    
                    if articles:
                        articles = _enrich_with_behind_stories(articles, topic)
                        update_crawl_stats("coingecko", 10, len(trending), len(articles), articles)
                        return articles, []
        except Exception as e:
            logger.warning(f"Blockchain API failed: {e}")

    # ===== 6. Books =====
    if "book" in topic_key or "reading" in topic_key:
        logger.info(f"[{topic}] Trying Book APIs...")
        
        _crawl_stats["source"] = "googlebooks"
        _crawl_stats["requested"] = 50
        
        try:
            if API_CLIENTS_AVAILABLE:
                client = BookClient()
                
                # 여러 쿼리로 시도 (하나 실패해도 다른 것으로)
                all_books = []
                queries = [
                    "bestseller 2024",
                    "new release fiction",
                    "popular nonfiction 2024",
                    "award winning books",
                    "best books 2023",
                ]
                
                for query in queries:
                    try:
                        logger.info(f"[{topic}] Trying query: '{query}'")
                        books = client.search_books(query, limit=15)
                        if books:
                            logger.info(f"[{topic}] Query '{query}': got {len(books)} books")
                            all_books.extend(books)
                        else:
                            logger.warning(f"[{topic}] Query '{query}': got 0 books")
                    except Exception as e:
                        logger.warning(f"[{topic}] Query '{query}' failed: {e}")
                        continue
                    
                    if len(all_books) >= 50:
                        break
                
                _crawl_stats["received"] = len(all_books)
                logger.info(f"[{topic}] Total books received: {len(all_books)}")
                
                if not all_books:
                    logger.error(f"[{topic}] No books received from any query!")
                    # 여기서 폴백으로 가지 않고 다음 시도
                
                if all_books:
                    # 중복 제거 (제목 기준)
                    seen_titles = set()
                    unique_books = []
                    for book in all_books:
                        title_lower = book.get("title", "").lower().strip()
                        if title_lower and title_lower not in seen_titles:
                            seen_titles.add(title_lower)
                            unique_books.append(book)
                    
                    logger.info(f"[{topic}] After title dedup: {len(unique_books)} books")
                    
                    # 이미 사용한 콘텐츠 필터링
                    try:
                        from crawler.used_content_tracker import filter_unused_content, mark_content_used
                        unique_books = filter_unused_content(
                            unique_books, 
                            topic, 
                            title_key="title", 
                            author_key="authors",
                            year_key="published_date"
                        )
                        logger.info(f"[{topic}] After used filter: {len(unique_books)} books")
                    except ImportError as e:
                        logger.debug(f"used_content_tracker not available: {e}")
                    except Exception as e:
                        logger.warning(f"Content filter failed: {e}")
                    
                    if unique_books:
                        articles = []
                        
                        for i, book in enumerate(unique_books[:3]):
                            try:
                                title = book.get('title', 'Book')
                                authors = book.get('authors', [])
                                author_str = ', '.join(authors) if isinstance(authors, list) else str(authors)
                                publisher = book.get('publisher', '')
                                published_date = book.get('published_date', '')
                                page_count = book.get('page_count', 0)
                                rating = book.get('average_rating', 0)
                                description = book.get('description', '')
                                categories = book.get('categories', [])
                                
                                logger.info(f"[{topic}] Processing book {i+1}: '{title[:40]}...'")
                                
                                # 콘텐츠 깊이 분석
                                depth_info = {"is_academic": False, "is_professional": False, "depth_level": "standard"}
                                try:
                                    from crawler.content_analyzer import analyze_content_depth
                                    depth_info = analyze_content_depth(book, topic)
                                except ImportError:
                                    pass
                                except Exception as e:
                                    logger.debug(f"Content analysis failed: {e}")
                                
                                is_academic = depth_info.get("is_academic", False)
                                is_professional = depth_info.get("is_professional", False)
                                depth_level = depth_info.get("depth_level", "standard")
                                
                                logger.info(f"[{topic}] Book {i+1}: depth={depth_level}")
                                
                                # 텍스트 구성
                                text_parts = []
                                text_parts.append(f"📚 {title}\n\n")
                                
                                if author_str:
                                    text_parts.append(f"**Author:** {author_str}\n")
                                if publisher:
                                    text_parts.append(f"**Publisher:** {publisher}\n")
                                if published_date:
                                    text_parts.append(f"**Published:** {published_date}\n")
                                if page_count:
                                    text_parts.append(f"**Pages:** {page_count}\n")
                                if rating:
                                    text_parts.append(f"**Rating:** ⭐ {rating}/5\n")
                                
                                text_parts.append("\n")
                                
                                if description:
                                    text_parts.append(f"## 📖 Synopsis\n\n{description}\n\n")
                                
                                if categories:
                                    cat_str = ', '.join(categories) if isinstance(categories, list) else str(categories)
                                    text_parts.append(f"**Genres:** {cat_str}\n\n")
                                
                                # 깊이별 분석 추가
                                if is_academic:
                                    text_parts.append(_generate_academic_book_analysis(title, author_str, publisher, description))
                                elif is_professional:
                                    text_parts.append(_generate_professional_book_analysis(title, author_str, description))
                                else:
                                    text_parts.append(_generate_standard_book_analysis(title, author_str))
                                
                                full_text = "".join(text_parts)
                                
                                # 사용 표시
                                try:
                                    mark_content_used(
                                        title=title,
                                        author=author_str,
                                        year=published_date[:4] if published_date else "",
                                        topic=topic,
                                        url=book.get("preview_link", "")
                                    )
                                except:
                                    pass
                                
                                article_data = {
                                    "url": book.get("preview_link", "") or book.get("info_link", ""),
                                    "title": title,
                                    "text": full_text,
                                    "description": f"Book review: {title}",
                                    "images": [book.get("image")] if book.get("image") else [],
                                    "og_image": book.get("image", ""),
                                    "domain": "books.google.com",
                                    "author": author_str,
                                    "year": published_date[:4] if published_date else "",
                                    "category": "academic" if is_academic else ("professional" if is_professional else "standard"),
                                    "depth_info": depth_info,
                                    "enriched": {
                                        "authors": authors, 
                                        "rating": rating,
                                        "publisher": publisher,
                                        "page_count": page_count,
                                    }
                                }
                                article_data["goods_keywords"] = generate_search_keywords(article_data, topic)
                                articles.append(article_data)
                                
                            except Exception as e:
                                logger.error(f"[{topic}] Failed to process book {i+1}: {e}")
                                continue
                        
                        if articles:
                            logger.info(f"[{topic}] Built {len(articles)} book articles")
                            articles = _enrich_with_behind_stories(articles, topic)
                            update_crawl_stats("googlebooks", 50, len(all_books), len(articles), articles)
                            return articles, []
                        else:
                            logger.warning(f"[{topic}] No articles built from books")
                    else:
                        logger.warning(f"[{topic}] No unique unused books available")
                        
        except ImportError as e:
            logger.warning(f"[{topic}] Import error in Book section: {e}")
        except Exception as e:
            logger.error(f"[{topic}] Book API failed: {e}")
            import traceback
            traceback.print_exc()
        
        # Book 크롤링 완전 실패 시 로그
        logger.warning(f"[{topic}] Book crawling failed, will fall through to RSS fallback")


# ===== 책 분석 생성 함수들 =====

def _generate_academic_book_analysis(title: str, author: str, publisher: str, description: str) -> str:
    """학술 서적용 심층 분석 (3배 분량)"""
    return f"""

## 📚 Academic Analysis (학술 분석)

This is a scholarly work that requires careful, systematic engagement. Academic texts like this one contribute to ongoing scholarly conversations and demand critical reading.

### 1. Author & Scholarly Context (저자 및 학술적 맥락)

**Author Background:**
{author} brings significant expertise to this subject. Understanding the author's academic position, previous publications, and theoretical commitments helps contextualize their arguments.

**Institutional Affiliation:**
The author's institutional context shapes their perspective. Academic work emerges from specific intellectual traditions and ongoing research programs.

**Previous Works:**
This publication builds on the author's earlier contributions to the field. Tracing this intellectual development reveals how their thinking has evolved.

**Scholarly Reputation:**
Consider how this author is positioned within their discipline. Are they established authorities, emerging voices, or controversial figures?

### 2. Theoretical Framework (이론적 프레임워크)

**Core Theoretical Commitments:**
Every academic work operates within theoretical assumptions. This text appears to draw on specific theoretical traditions while potentially challenging other approaches.

**Key Concepts Introduced:**
Academic texts often introduce or refine specialized terminology. Pay attention to how the author defines crucial terms and how these definitions differ from common usage.

**Relationship to Existing Theory:**
- How does this work engage with established theories?
- Does it extend, critique, or synthesize existing approaches?
- What theoretical gaps does it attempt to fill?

**Paradigmatic Position:**
Within the field, where does this work sit? Is it aligned with dominant approaches or does it represent alternative perspectives?

### 3. Methodology (연구 방법론)

**Research Design:**
Academic rigor depends on appropriate methodology. Consider:
- What methods were employed?
- Are they suitable for the research questions?
- What are the methodological limitations?

**Data and Evidence:**
- What types of evidence does the author marshal?
- How is evidence interpreted and presented?
- Are there gaps in the evidentiary base?

**Analytical Approach:**
- How does the author move from evidence to conclusions?
- Is the reasoning transparent and logical?
- Are alternative interpretations considered?

### 4. Key Arguments (핵심 논증)

**Central Thesis:**
The main argument of this work centers on the key themes explored in the synopsis above.

**Supporting Arguments:**
The central thesis is supported by several subsidiary arguments that build the author's case systematically.

**Logical Structure:**
Evaluate the logical coherence:
- Do the premises support the conclusions?
- Are there hidden assumptions?
- Where might the argument be vulnerable to critique?

### 5. Critical Evaluation (비판적 평가)

**Strengths:**
- Rigorous scholarship and careful argumentation
- Significant contribution to the field
- Novel approach to the subject matter
- Comprehensive engagement with existing literature

**Limitations:**
- Potential blind spots in certain areas
- Methodological constraints that affect generalizability
- Underexplored implications

**Scholarly Reception:**
How has the academic community received this work? Consider citation patterns, reviews in academic journals, and influence on subsequent research.

### 6. Contribution to Field (학문적 기여)

**Advancing Knowledge:**
This work contributes to the field by introducing new frameworks or concepts, providing novel findings, synthesizing previously disparate literatures, and challenging established assumptions.

**Future Research Directions:**
The work opens avenues for further empirical investigation, theoretical refinement, interdisciplinary application, and practical implementation.

**Broader Implications:**
Beyond the immediate academic conversation, this work has potential relevance for policy considerations, professional practice, public understanding, and related disciplines.

### 7. Reading Recommendations (독서 권장사항)

**Prerequisites:**
To fully engage with this text, readers should have familiarity with foundational concepts, background in related areas, and understanding of methodological approaches.

**Complementary Readings:**
Consider reading alongside foundational texts in the field, works by scholars the author engages with, and critical responses and reviews.

**Study Approach:**
For academic readers: Take systematic notes on key arguments, map the logical structure, identify points of agreement and disagreement, and consider how this informs your own research.

### 8. Citation Information (인용 정보)

**Bibliographic Details:**
- Title: {title}
- Author(s): {author}
- Publisher: {publisher}

**How to Cite:**
When referencing this work in academic writing, use appropriate citation style (APA, MLA, Chicago, etc.) as required by your discipline or publication venue.

---

*This analysis provides a framework for engaging with academic literature. Serious scholarly engagement requires direct reading of the primary text.*
"""


def _generate_professional_book_analysis(title: str, author: str, description: str) -> str:
    """전문 서적용 분석 (2배 분량)"""
    return f"""

## 💼 Professional Analysis (전문가 분석)

This is a professional-level text designed to provide actionable insights for practitioners. It bridges theory and practice, offering frameworks and strategies for real-world application.

### 1. Author Expertise (저자 전문성)

**Professional Background:**
{author} brings practical expertise to this subject. Professional authors typically combine direct industry experience, consulting or advisory work, teaching or training credentials, and a track record of successful implementation.

**Credibility Markers:**
Look for previous publications in the field, professional certifications or affiliations, case studies from actual engagements, and endorsements from recognized practitioners.

### 2. Practical Application (실무 적용)

**Immediate Applicability:**
The value of professional literature lies in actionable guidance. This work appears to offer specific frameworks and models, step-by-step processes, templates and tools, and measurement approaches.

**Implementation Considerations:**
When applying concepts from this text: context matters—adapt to your specific situation, start with pilot applications, build organizational buy-in, and measure and iterate.

**Common Challenges:**
Professional advice often encounters organizational resistance to change, resource constraints, competing priorities, and skill gaps in execution.

### 3. Industry Relevance (업계 관련성)

**Current Trends:**
How does this work connect to ongoing developments in the field? Consider emerging best practices, technological shifts, regulatory changes, and market dynamics.

**Competitive Context:**
Understanding the competitive landscape: What are others in the field doing? Where are the opportunities for differentiation? What are the risks of inaction?

### 4. Case Studies & Examples (사례 연구)

**Learning from Practice:**
Professional texts gain credibility through detailed case studies, before/after comparisons, quantified results, and lessons from failures.

**Transferability:**
When evaluating examples: How similar is the context to yours? What factors enabled success? What would need adaptation?

### 5. Critical Assessment (비판적 평가)

**Strengths:**
- Practical, actionable guidance
- Grounded in real-world experience
- Clear frameworks for application
- Relevant to current challenges

**Limitations:**
- May oversimplify complex situations
- Success factors may not transfer
- Rapidly changing fields may date content
- Author's specific context may not match yours

### 6. Action Planning (실행 계획)

**Getting Started:**
1. Identify the most relevant concepts for your situation
2. Assess organizational readiness
3. Define success metrics
4. Plan pilot implementation
5. Build feedback mechanisms

**Resource Requirements:**
Consider what you'll need: time investment, financial resources, skill development, and external support.

---

*Professional development requires both learning and application. Use this text as a starting point for your own experimentation and refinement.*
"""


def _generate_standard_book_analysis(title: str, author: str) -> str:
    """일반 서적용 표준 분석"""
    return f"""

## 📖 Literary Analysis

Great books work on multiple levels. The surface narrative engages readers initially, while deeper themes and symbolism reward rereading and reflection.

### Understanding the Craft

**Narrative Structure:**
Pay attention to how the author constructs the story. The choice of when to reveal information, how to pace events, and what perspective to use all significantly impact reader experience.

**Character Development:**
Compelling characters feel like real people with genuine motivations, flaws, and growth arcs. Notice how the author reveals character through action, dialogue, and internal thought.

**Thematic Depth:**
Most significant literature explores themes that transcend the immediate story. These might include identity, mortality, love, power, justice, or the human condition.

**Prose Style:**
Each author has a distinctive voice. Some favor sparse, economical prose while others embrace lush, descriptive passages. Neither is inherently better—what matters is how well the style serves the story.

### Reading Strategies

**Active Reading:**
- Annotate as you read (marginalia, highlighting)
- Take notes on key themes and character developments
- Ask questions about the author's choices
- Make predictions and track whether they're confirmed

**Re-reading:**
Great literature rewards multiple readings. Each pass reveals new dimensions as you bring fresh perspective and accumulated experience.

### Author Context

Understanding {author}'s background enriches appreciation of their work.

**Historical Period:**
When was this written? What was happening in the world? How might historical events have influenced the author's perspective?

**Literary Tradition:**
Authors often write in conversation with contemporaries and predecessors. Knowing the literary context helps you understand what's conventional and what's innovative.

### Discussion Points

Books are meant to be discussed. Sharing reactions and interpretations reveals dimensions you might miss reading alone.

**Questions to Consider:**
- What is the author trying to communicate?
- How do you relate to the characters?
- What surprised you about the story?
- How does this connect to other books you've read?

### Building a Reading Life

**Finding Your Next Read:**
- Follow your curiosity
- Mix genres and periods
- Include diverse voices
- Balance favorites with discoveries

**Making Time to Read:**
- Carry a book everywhere
- Set aside dedicated reading time
- Consider audiobooks for commutes
- Replace some screen time with reading

---

*The best reading happens when you're genuinely engaged. Follow your interests and let one book lead you to the next.*
"""
            
    # ===== 7. Gaming =====
    if "gaming" in topic_key or "game" in topic_key:
        logger.info(f"[{topic}] Trying Gaming APIs...")
        
        try:
            if API_CLIENTS_AVAILABLE:
                client = GamingClient()
                games = client.get_trending_games(limit=15)
                
                if games:
                    articles = []
                    for i, game in enumerate(games[:3]):
                        text_parts = []
                        text_parts.append(f"🎮 {game.get('name', 'Game')}\n\n")
                        
                        if game.get("released"):
                            text_parts.append(f"**Released:** {game['released']}\n")
                        if game.get("rating"):
                            text_parts.append(f"**Rating:** ⭐ {game['rating']}/5\n")
                        if game.get("metacritic"):
                            text_parts.append(f"**Metacritic:** {game['metacritic']}/100\n")
                        if game.get("playtime"):
                            text_parts.append(f"**Average Playtime:** {game['playtime']} hours\n")
                        if game.get("platforms"):
                            text_parts.append(f"**Platforms:** {', '.join(game['platforms'][:5])}\n")
                        if game.get("genres"):
                            text_parts.append(f"**Genres:** {', '.join(game['genres'])}\n")
                        
                        text_parts.append("\n")
                        
                        # ===== 확장된 내용 (2배) =====
                        text_parts.append("""

## 🎮 Gameplay Deep Dive

### Mastering the Game

Every game has depth beyond what's immediately apparent. Taking time to understand core mechanics before focusing on optimization leads to better long-term skill development.

**Learning Approach:**
1. Complete tutorials without rushing
2. Experiment with different play styles
3. Don't be afraid to fail while learning
4. Watch experienced players for techniques
5. Practice specific skills deliberately

**Difficulty Settings:**
Games offer difficulty options for a reason. There's no shame in playing on easier modes—games are meant to be enjoyed. Challenge yourself when you want to, not because you feel obligated.

### Game Design Appreciation

Modern games represent incredible technical and artistic achievement:

**Visual Design:**
- Art direction creates atmosphere and mood
- Technical graphics push hardware capabilities
- Animation brings characters to life
- UI/UX design affects player experience

**Audio Design:**
- Music sets emotional tone
- Sound effects provide feedback
- Voice acting develops character
- Spatial audio enhances immersion

**Narrative Design:**
- Story structure and pacing
- Character development
- World-building and lore
- Player agency in narrative

## 🏆 Strategy & Tips

### General Gaming Wisdom

**Resource Management:**
- Don't hoard consumables forever
- Understand economy systems
- Balance risk and reward
- Plan for long-term progression

**Combat Tips:**
- Learn enemy patterns
- Manage stamina/resources
- Know when to retreat
- Use environment to advantage

**Exploration:**
- Thorough exploration rewards curiosity
- Return to areas with new abilities
- Talk to NPCs multiple times
- Read in-game lore and documents

### Community Resources

**Finding Help:**
- Official wikis and guides
- Reddit communities
- YouTube tutorials
- Discord servers
- Streaming channels

**Engaging Constructively:**
- Be respectful in discussions
- Help newer players
- Report bugs constructively
- Provide feedback through proper channels

## 🎨 Gaming as Art

### Appreciating the Medium

Games are art. They represent the collaborative work of many talented people across disciplines:

**Development Teams:**
- Designers create systems and experiences
- Artists craft visuals and aesthetics
- Programmers bring it all to life
- Writers develop narrative and dialogue
- Composers create memorable music
- QA testers ensure quality

**Industry Awareness:**
Understanding development challenges, business models, and industry dynamics provides context for the games you play.

### Cultural Impact

Games have become a significant cultural force:
- Shared experiences and references
- Esports as competitive entertainment
- Games as storytelling medium
- Impact on other media
- Community and social connection

## 👥 Community & Multiplayer

### Building Positive Experiences

**Finding Your Community:**
- Seek groups aligned with your values
- Look for inclusive communities
- Don't tolerate toxicity
- Report harmful behavior

**Being a Good Community Member:**
- Welcome newcomers
- Share knowledge freely
- Celebrate others' achievements
- Provide constructive feedback

### Multiplayer Dynamics

**Competitive Gaming:**
- Focus on personal improvement
- Learn from losses
- Congratulate good plays by anyone
- Take breaks when frustrated

**Cooperative Gaming:**
- Communication is key
- Play your role
- Support teammates
- Celebrate group success

## ⚖️ Healthy Gaming

### Balance and Well-being

Gaming is best enjoyed as part of a balanced life:

**Setting Boundaries:**
- Establish play time limits
- Take regular breaks (20-20-20 rule)
- Maintain sleep schedule
- Balance with other activities

**Physical Considerations:**
- Ergonomic setup prevents strain
- Regular stretching and movement
- Eye care (screen brightness, distance)
- Hydration and nutrition

**Mental Health:**
- If gaming feels like obligation, reassess
- Recognize when to step away
- Gaming should enhance life, not replace it
- Seek help if gaming becomes problematic

## 🔮 Gaming Landscape

### Platform Considerations

**Console Gaming:**
- Curated experiences
- Consistent hardware
- Exclusive titles
- Couch gaming focus

**PC Gaming:**
- Hardware flexibility
- Mod support
- Competitive advantages
- Broader game selection

**Mobile Gaming:**
- Accessibility and convenience
- Different game types
- Free-to-play models
- Casual and serious options

**Cloud Gaming:**
- Hardware independence
- Internet requirement
- Subscription models
- Emerging technology

### Future Trends

- VR/AR integration growing
- AI in game development
- Cross-platform play expanding
- Subscription services evolving
- Indie scene thriving
""")
                        
                        full_text = "".join(text_parts)
                        
                        articles.append({
                            "url": f"https://rawg.io/games/{game.get('name', '').lower().replace(' ', '-')}",
                            "title": game.get("name", "Game"),
                            "text": full_text,
                            "description": f"Game review: {game.get('name')}",
                            "images": [game.get("image")] if game.get("image") else [],
                            "og_image": game.get("image", ""),
                            "domain": "rawg.io",
                            "enriched": {"rating": game.get("rating"), "metacritic": game.get("metacritic")}
                        })
                    
                    if articles:
                        articles = _enrich_with_behind_stories(articles, topic)
                        update_crawl_stats("rawg", 15, len(games), len(articles), articles)
                        return articles, []
        except Exception as e:
            logger.warning(f"Gaming API failed: {e}")

    # ===== 8. Food/Recipe =====
    if "food" in topic_key or "recipe" in topic_key or "cooking" in topic_key:
        logger.info(f"[{topic}] Trying Food APIs...")
        
        try:
            if API_CLIENTS_AVAILABLE:
                client = FoodClient()
                recipes = client.search_recipes("popular recipes", limit=15)
                
                if recipes:
                    articles = []
                    for i, recipe in enumerate(recipes[:3]):
                        details = {}
                        if recipe.get("id"):
                            details = client.get_recipe_details(recipe["id"])
                        
                        text_parts = []
                        text_parts.append(f"🍳 {recipe.get('title', 'Recipe')}\n\n")
                        
                        if recipe.get("ready_in_minutes"):
                            text_parts.append(f"**Prep Time:** {recipe['ready_in_minutes']} minutes\n")
                        if recipe.get("servings"):
                            text_parts.append(f"**Servings:** {recipe['servings']}\n\n")
                        
                        if details.get("ingredients"):
                            text_parts.append("## 🥘 Ingredients\n\n")
                            for ing in details["ingredients"][:10]:
                                text_parts.append(f"- {ing}\n")
                            text_parts.append("\n")
                        
                        if details.get("instructions"):
                            text_parts.append(f"## 📝 Instructions\n\n{details['instructions'][:1000]}\n\n")
                        
                        if details.get("cuisines"):
                            text_parts.append(f"**Cuisine:** {', '.join(details['cuisines'])}\n")
                        if details.get("diets"):
                            text_parts.append(f"**Dietary:** {', '.join(details['diets'])}\n")
                        
                        # ===== 확장된 내용 (2배) =====
                        text_parts.append("""

## 👨‍🍳 Cooking Fundamentals

### Essential Techniques

Mastering basic techniques improves everything you cook:

**Knife Skills:**
- Proper grip for control and safety
- Keep knives sharp (safer than dull)
- Learn basic cuts: dice, julienne, chiffonade
- Practice makes improvement
- Cutting board stability matters

**Heat Control:**
- Preheat pans properly
- Don't overcrowd (causes steaming, not browning)
- Learn to read visual cues
- Different heats for different techniques
- Rest meats after high-heat cooking

**Seasoning:**
- Season throughout cooking, not just at end
- Taste as you go
- Salt enhances other flavors
- Acid (lemon, vinegar) brightens dishes
- Fat carries and melds flavors

### Building Flavor

**Foundational Techniques:**

*Sautéing:*
Hot pan, small amount of fat, quick cooking with movement. Perfect for vegetables and thin cuts of protein.

*Braising:*
Sear, then slow cook in liquid. Transforms tough cuts into tender, flavorful dishes.

*Roasting:*
Dry heat in oven. Develops caramelization and concentrates flavors.

*Deglazing:*
Adding liquid to hot pan to lift flavorful brown bits. Creates instant sauces.

**Flavor Development:**
- Maillard reaction (browning) creates complex flavors
- Layering aromatics builds depth
- Resting allows flavors to meld
- Fresh herbs often added at end
- Finishing with acid or fat enhances

## 🥘 Recipe Adaptation

### Making Recipes Your Own

Recipes are guidelines, not laws. Once you understand principles, adapt:

**Substitution Strategies:**
- Similar texture ingredients often interchange
- Understand role of ingredient before substituting
- Herbs and spices can be swapped within families
- Adjust cooking times for substitutions
- Note what works for future reference

**Dietary Modifications:**
- Many recipes adapt to restrictions
- Focus on what you can include
- Explore cuisines naturally aligned with needs
- Build repertoire of go-to adaptations
- Don't sacrifice flavor—find alternatives

**Scaling:**
- Most recipes scale linearly
- Cooking times may need adjustment
- Use weight measurements for accuracy
- Spices may need less than linear scaling
- Test and adjust

### Recipe Development

**Creating Your Own:**
- Start with classic technique
- Change one element at a time
- Keep notes on modifications
- Test before serving to others
- Be patient with refinement

## 🛒 Ingredient Quality

### Sourcing and Selection

**Fresh Produce:**
- Seasonal items taste better and cost less
- Local often means fresher
- Farmers markets offer variety
- Learn to spot ripeness
- Don't fear "ugly" produce

**Proteins:**
- Know your sources
- Understand labels (organic, grass-fed, etc.)
- Fresh fish should smell like ocean, not fishy
- Room temperature before cooking
- Proper storage extends life

**Pantry Staples:**
- Quality oils, vinegars, and spices elevate everything
- Whole spices maintain flavor longer
- Check dates on pantry items
- Store properly (cool, dark, airtight)
- Invest in essentials you use frequently

### Kitchen Organization

**Mise en Place:**
- Prep all ingredients before cooking
- Read recipe completely first
- Organize in order of use
- Clean as you go
- Reduces stress and mistakes

**Pantry Strategy:**
- Stock versatile staples
- Organize for visibility
- Rotate stock (first in, first out)
- Keep running list of needs
- Plan meals around what you have

## 🍽️ Presentation

### Visual Appeal

**Plating Principles:**
- We eat with our eyes first
- Color contrast adds appeal
- Height creates interest
- White space is okay
- Clean plate edges

**Simple Techniques:**
- Arrange odd numbers (3, 5)
- Consider sauce placement
- Garnish should be edible and relevant
- Temperature-appropriate serving dishes
- Lighting matters for photos

### Serving

**Timing:**
- Hot food on warm plates
- Cold food on chilled plates
- Coordinate courses
- Rest meats before slicing
- Sauce at last moment when possible

## 📊 Nutrition Awareness

### Balanced Cooking

**Healthy Approaches:**
- Variety ensures nutrient coverage
- Color diversity on plate
- Whole foods as base
- Add, don't just subtract
- Enjoyment matters for sustainability

**Technique Adjustments:**
- Roasting vs. frying
- Herbs and spices vs. excess salt
- Good fats in reasonable amounts
- Portion awareness
- Cooking method affects nutrition

### Meal Planning

**Benefits:**
- Reduces food waste
- Saves money
- Ensures variety and nutrition
- Reduces decision fatigue
- Enables efficient shopping

**Strategies:**
- Plan around schedule
- Use overlapping ingredients
- Prep components in advance
- Build in flexibility
- Include easy backup meals
""")
                        
                        full_text = "".join(text_parts)
                        
                        articles.append({
                            "url": recipe.get("source_url", ""),
                            "title": recipe.get("title", "Recipe"),
                            "text": full_text,
                            "description": f"Recipe: {recipe.get('title')}",
                            "images": [recipe.get("image")] if recipe.get("image") else [],
                            "og_image": recipe.get("image", ""),
                            "domain": "spoonacular.com",
                            "enriched": {"ingredients": details.get("ingredients", []), "cuisines": details.get("cuisines", [])}
                        })
                    
                    if articles:
                        articles = _enrich_with_behind_stories(articles, topic)
                        update_crawl_stats("spoonacular", 15, len(recipes), len(articles), articles)
                        return articles, []
        except Exception as e:
            logger.warning(f"Food API failed: {e}")

    # ===== 9. Fitness =====
    if "fitness" in topic_key or "workout" in topic_key or "exercise" in topic_key:
        logger.info(f"[{topic}] Trying Fitness APIs...")
        
        try:
            if API_CLIENTS_AVAILABLE:
                client = FitnessClient()
                exercises = client.get_exercises(limit=15)
                
                if exercises:
                    articles = []
                    body_parts = {}
                    for ex in exercises:
                        bp = ex.get("body_part", "general")
                        if bp not in body_parts:
                            body_parts[bp] = []
                        body_parts[bp].append(ex)
                    
                    for i, (body_part, exs) in enumerate(list(body_parts.items())[:3]):
                        text_parts = []
                        text_parts.append(f"💪 {body_part.title()} Workout Guide\n\n")
                        
                        text_parts.append("## 🏋️ Featured Exercises\n\n")
                        for ex in exs[:4]:
                            text_parts.append(f"### {ex.get('name', 'Exercise').title()}\n")
                            text_parts.append(f"- **Target:** {ex.get('target', 'N/A')}\n")
                            text_parts.append(f"- **Equipment:** {ex.get('equipment', 'N/A')}\n\n")
                        
                        # ===== 확장된 내용 (2배) =====
                        text_parts.append("""

## 🏋️ Training Methodology

### Principles of Effective Training

**Progressive Overload:**
The fundamental principle of fitness improvement. Gradually increase demands on your body to drive adaptation:
- Increase weight lifted
- Add repetitions or sets
- Reduce rest periods
- Increase training frequency
- Improve exercise technique

**Specificity:**
Training adaptations are specific to the demands you impose:
- Want to run faster? Run more
- Want to lift heavier? Lift heavy
- Want better endurance? Train endurance

**Recovery is Growth:**
Muscles grow and adapt during recovery, not during training:
- Sleep 7-9 hours for optimal recovery
- Allow 48-72 hours between training same muscle groups
- Manage overall stress levels
- Listen to your body's signals

### Designing Your Program

**Training Split Options:**

*Full Body (3x/week):*
Best for beginners and those with limited time. Each session trains all major muscle groups.

*Upper/Lower (4x/week):*
Good balance of frequency and recovery. Alternate upper and lower body sessions.

*Push/Pull/Legs (6x/week):*
Popular among intermediate lifters. Each muscle group trained twice weekly.

**Volume and Intensity:**
- Beginners: 10-15 sets per muscle group weekly
- Intermediate: 15-20 sets per muscle group weekly
- Advanced: 20+ sets per muscle group weekly
- Intensity varies by goal (strength vs. hypertrophy)

## 🥗 Nutrition Foundations

### Fueling Performance

**Macronutrients:**

*Protein:*
- Builds and repairs muscle tissue
- 1.6-2.2g per kg body weight for active individuals
- Distribute throughout day (20-40g per meal)
- Quality sources: lean meats, fish, eggs, dairy, legumes

*Carbohydrates:*
- Primary fuel for intense exercise
- Timing around workouts optimizes performance
- Complex carbs for sustained energy
- Simple carbs for immediate fuel

*Fats:*
- Essential for hormonal health
- 0.5-1g per kg body weight minimum
- Focus on unsaturated sources
- Don't fear dietary fat

**Caloric Balance:**
- Muscle gain requires caloric surplus
- Fat loss requires caloric deficit
- Maintenance maintains current weight
- Rate of change matters for outcomes

### Hydration

Water is essential for:
- Nutrient transport
- Temperature regulation
- Joint lubrication
- Muscle function

**Guidelines:**
- Drink consistently throughout day
- Additional fluid for exercise
- Monitor urine color (pale yellow ideal)
- Electrolytes for extended exercise

## 📊 Progress Tracking

### Measuring Success

**Workout Logs:**
- Track exercises, sets, reps, weight
- Note how you felt during session
- Record rest periods and tempo
- Document any modifications

**Body Measurements:**
- Scale weight (track trends, not daily fluctuations)
- Body measurements (waist, chest, arms, legs)
- Progress photos (consistent conditions)
- Strength benchmarks

**Performance Metrics:**
- Max lifts for key exercises
- Workout completion times
- Volume increases over time
- Movement quality improvements

### Dealing with Plateaus

Plateaus are normal and indicate adaptation:
- Increase intensity or volume
- Change exercise selection
- Adjust nutrition
- Improve recovery practices
- Consider deload week

## 🧘 Recovery Strategies

### Active Recovery

Light activity on rest days promotes recovery:
- Walking or light cycling
- Mobility work and stretching
- Foam rolling and self-massage
- Swimming or yoga

### Sleep Optimization

Quality sleep is non-negotiable:
- Consistent sleep/wake times
- Cool, dark sleeping environment
- Limit screens before bed
- Avoid caffeine late in day
- 7-9 hours for most adults

### Stress Management

High stress impairs recovery:
- Meditation and breathing exercises
- Time in nature
- Social connection
- Hobbies outside fitness
- Professional help if needed

## 💪 Mindset & Motivation

### Building Lasting Habits

**Start Small:**
- Begin with manageable commitments
- Build consistency before intensity
- Celebrate small wins
- Focus on showing up

**Find Your Why:**
- Connect fitness to deeper values
- Set meaningful goals
- Visualize your success
- Remember your reasons during hard times

**Community Support:**
- Find workout partners
- Join fitness communities
- Share your journey
- Help others on theirs

### Overcoming Obstacles

Common barriers and solutions:
- **Time:** Shorter, efficient workouts count
- **Motivation:** Build habits, don't rely on motivation
- **Injury:** Modify, don't stop completely
- **Resources:** Bodyweight training needs no equipment
- **Knowledge:** Start with basics, learn as you go
""")
                        
                        full_text = "".join(text_parts)
                        
                        articles.append({
                            "url": "https://exercisedb.io",
                            "title": f"{body_part.title()} Workout Guide",
                            "text": full_text,
                            "description": f"Complete {body_part} workout guide",
                            "images": [exs[0].get("gif_url")] if exs and exs[0].get("gif_url") else [],
                            "og_image": exs[0].get("gif_url", "") if exs else "",
                            "domain": "exercisedb.io",
                            "enriched": {"body_part": body_part, "exercises": exs[:4]}
                        })
                    
                    if articles:
                        articles = _enrich_with_behind_stories(articles, topic)
                        update_crawl_stats("exercisedb", 15, len(exercises), len(articles), articles)
                        return articles, []
        except Exception as e:
            logger.warning(f"Fitness API failed: {e}")

    
    # ===== 10. Travel =====
    if "travel" in topic_key:
        logger.info(f"[{topic}] Trying Travel sources...")
        
        try:
            if API_CLIENTS_AVAILABLE:
                client = TravelClient()
                destinations = client.search_destinations("travel guide", limit=15)
                
                if destinations:
                    articles = []
                    
                    for i, dest in enumerate(destinations[:3]):
                        text_parts = []
                        text_parts.append(f"✈️ {dest.get('title', 'Travel Guide')}\n\n")
                        
                        if dest.get("description"):
                            text_parts.append(f"{dest['description']}\n\n")
                        
                        travel_info = client.extract_travel_info(dest.get("description", ""))
                        
                        if travel_info.get("price_mentioned"):
                            text_parts.append(f"**Budget:** {travel_info['price_mentioned']}\n")
                        if travel_info.get("duration"):
                            text_parts.append(f"**Duration:** {travel_info['duration']}\n")
                        if travel_info.get("season"):
                            text_parts.append(f"**Best Season:** {travel_info['season']}\n")
                        
                        # ===== 확장된 내용 (2배) =====
                        text_parts.append("""

## 🗺️ Destination Deep Dive

### Understanding Your Destination

Every place has its own rhythm. Taking time to understand the local pace of life, cultural norms, and seasonal patterns transforms tourist visits into meaningful travel experiences.

**Before You Go:**
- Research local customs and etiquette
- Learn basic phrases in the local language
- Understand the current political and safety situation
- Check visa requirements and entry procedures
- Verify vaccination and health requirements

**Timing Your Visit:**
- Peak season: Best weather, highest prices, most crowds
- Shoulder season: Good weather, moderate prices, fewer tourists
- Off-season: Lowest prices, some closures, authentic local experience

### Beyond Tourist Highlights

The most memorable travel experiences often happen in ordinary places:

**Local Life:**
- Morning markets where locals shop
- Neighborhood cafés and restaurants
- Public parks and gathering spaces
- Local festivals and events
- Residential areas away from tourist zones

**Hidden Gems:**
- Ask locals for recommendations
- Explore on foot without a fixed agenda
- Visit during off-hours
- Return to places you discover
- Follow your curiosity

## 🍜 Culinary Exploration

### Eating Like a Local

Food is a window into culture. Strategic eating transforms meals from sustenance into cultural immersion.

**Finding Authentic Food:**
- Eat where locals eat (observe crowds)
- Street food often offers the best value and authenticity
- Markets reveal local ingredients and cooking styles
- Ask accommodation staff for recommendations
- Look for restaurants without English menus (often more authentic)

**Food Safety:**
- Busy places have higher turnover (fresher food)
- Cooked food is generally safer than raw
- Bottled water in areas with questionable tap water
- Trust your instincts about cleanliness

**Dietary Considerations:**
- Research local options for dietary restrictions
- Learn key phrases in local language
- Carry cards explaining allergies
- Be flexible while maintaining necessary boundaries

### Culinary Experiences

**Beyond Restaurants:**
- Cooking classes learn techniques and culture
- Food tours with knowledgeable guides
- Market visits with local cooks
- Farm or vineyard visits
- Home dining experiences

## 💡 Practical Travel Wisdom

### Packing Philosophy

**Light Travel Benefits:**
- Easier mobility and flexibility
- No checked bag fees or waits
- Less to worry about or lose
- Room for souvenirs
- Faster through airports

**Packing Strategy:**
- Versatile pieces that mix and match
- Layers for temperature variation
- Technical fabrics that wash and dry quickly
- Minimal toiletries (buy locally if needed)
- Pack for the trip, not "what ifs"

### Money Matters

**Financial Preparation:**
- Notify banks of travel plans
- Carry multiple payment methods
- Know ATM fees and exchange rates
- Keep emergency cash in local currency
- Separate money sources (don't keep all together)

**Budgeting On the Road:**
- Track spending in real-time
- Know what's worth splurging on for you
- Free activities often beat paid ones
- Accommodation and transport are biggest expenses
- Street food saves money and enhances experience

### Staying Connected

**Technology Choices:**
- Local SIM vs. international roaming vs. eSIM
- Offline maps are essential backup
- Translation apps for communication
- Trip planning apps for organization
- Balance connectivity with presence

## 🌐 Cultural Connection

### Respectful Travel

**Language Efforts:**
- Learn greetings and basic phrases
- Pronunciation attempts are appreciated
- Use translation apps respectfully
- Body language is universal
- Smile goes everywhere

**Cultural Sensitivity:**
- Research customs before arrival
- Dress appropriately for local norms
- Ask before photographing people
- Respect religious and sacred sites
- Observe before participating

**Responsible Tourism:**
- Support local businesses
- Minimize environmental impact
- Respect local resources
- Give back when possible
- Be a good ambassador

### Making Connections

**Meeting Locals:**
- Stay in locally-owned accommodations
- Use local guides and services
- Participate in community activities
- Be genuinely curious and respectful
- Share aspects of your own culture

**Fellow Travelers:**
- Hostels and group tours foster connections
- Shared experiences create bonds
- Exchange tips and recommendations
- Stay in touch after trips
- Travel community is global

## 📋 Trip Planning

### Accommodation Choices

**Options:**
- Hotels: Convenience and consistency
- Hostels: Social atmosphere, budget-friendly
- Vacation rentals: Local experience, kitchen access
- Boutique/B&Bs: Character and personal touch
- Unique stays: Treehouses, boats, unusual properties

**Booking Strategy:**
- Book ahead for popular destinations/dates
- Leave flexibility for discoveries
- Read recent reviews carefully
- Consider location vs. price trade-offs
- Look for free cancellation policies

### Transportation

**Getting Around:**
- Research public transit systems
- Walking reveals destinations best
- Rent vehicles for flexibility in rural areas
- Ride-sharing apps provide alternatives
- Consider environmental impact

**Inter-city Travel:**
- Trains often beat flights for medium distances
- Buses reach places others don't
- Ferries combine transport with experience
- Internal flights save time on long distances

## ✈️ Travel Mindset

### Embracing the Journey

**Flexibility:**
- Plans will change—embrace it
- Delays become stories
- Detours lead to discoveries
- Perfection isn't the goal

**Presence:**
- Put the phone down sometimes
- Engage all senses
- Journal or sketch experiences
- Create memories, not just photos

**Growth:**
- Travel challenges comfort zones
- Discomfort teaches resilience
- Different perspectives expand worldview
- Return home changed for the better
""")
                        
                        full_text = "".join(text_parts)
                        
                        articles.append({
                            "url": dest.get("url", ""),
                            "title": dest.get("title", "Travel Guide"),
                            "text": full_text,
                            "description": dest.get("description", "")[:200],
                            "images": [],
                            "og_image": "",
                            "domain": "travel",
                            "enriched": travel_info
                        })
                    
                    if articles:
                        articles = _enrich_with_behind_stories(articles, topic)
                        update_crawl_stats("travel_rss", 15, len(destinations), len(articles), articles)
                        return articles, []
        except Exception as e:
            logger.warning(f"Travel sources failed: {e}")

    # ===== 11. Health =====
    if "health" in topic_key or "wellness" in topic_key:
        logger.info(f"[{topic}] Trying Health sources...")
        
        try:
            if API_CLIENTS_AVAILABLE:
                client = HealthClient()
                
                pubmed_articles = client.search_pubmed("health wellness nutrition", limit=3)
                rss_articles = client.get_health_rss(limit=10)
                
                if rss_articles or pubmed_articles:
                    articles = []
                    
                    for i, article in enumerate(rss_articles[:3]):
                        text_parts = []
                        text_parts.append(f"🏥 {article.get('title', 'Health Article')}\n\n")
                        
                        if article.get("summary"):
                            text_parts.append(f"{article['summary']}\n\n")
                        
                        if pubmed_articles and i < len(pubmed_articles):
                            pm = pubmed_articles[i]
                            text_parts.append(f"## 📚 Related Research\n\n")
                            text_parts.append(f"**{pm.get('title', '')}**\n")
                            text_parts.append(f"Published in: {pm.get('source', '')}\n\n")
                        
                        # ===== 확장된 내용 (2배) =====
                        text_parts.append("""

## 🏥 Understanding Health Information

### Evaluating Health Claims

Not all health information is created equal. Learning to evaluate sources helps you make better decisions.

**Hierarchy of Evidence:**
1. Systematic reviews and meta-analyses (strongest)
2. Randomized controlled trials
3. Cohort studies
4. Case-control studies
5. Expert opinion and anecdotes (weakest)

**Red Flags in Health Claims:**
- Promises of miracle cures
- Claims that seem too good to be true
- Single studies presented as definitive
- Testimonials as primary evidence
- Products that claim to treat everything

**Reliable Sources:**
- Peer-reviewed medical journals
- Government health agencies (CDC, NIH, WHO)
- Major medical institutions
- Registered healthcare professionals
- Evidence-based health organizations

### Individual Variation

What works for one person may not work for another. Factors affecting individual response:
- Genetics and family history
- Current health status
- Medications and interactions
- Lifestyle factors
- Age and life stage

## 💊 Evidence-Based Approaches

### Foundational Health Practices

These consistently show benefit in research:

**Physical Activity:**
- 150+ minutes moderate activity weekly
- Include both cardio and strength training
- Movement throughout day matters
- Any activity is better than none
- Find activities you enjoy

**Nutrition:**
- Emphasis on whole, minimally processed foods
- Plenty of vegetables and fruits
- Adequate protein for your needs
- Healthy fats from varied sources
- Limited added sugars and ultra-processed foods

**Sleep:**
- 7-9 hours for most adults
- Consistent sleep/wake schedule
- Dark, cool sleeping environment
- Limit screens before bed
- Address sleep disorders professionally

**Stress Management:**
- Chronic stress affects all body systems
- Find techniques that work for you
- Regular practice more important than method
- Social connection reduces stress
- Professional help for severe stress

### Supplements

**Reality Check:**
- Most people don't need extensive supplementation
- Food first approach is generally best
- Specific deficiencies may warrant supplementation
- Quality varies widely in supplement industry
- Consult healthcare provider for personalized advice

**Common Considerations:**
- Vitamin D (especially in low-sun climates)
- B12 (for vegans and elderly)
- Iron (if deficiency confirmed)
- Omega-3 (if diet is low in fish)
- Probiotics (for specific conditions)

## 👩‍⚕️ Working with Healthcare

### Effective Patient Strategies

**Preparing for Appointments:**
- List your questions in advance
- Know your medications and doses
- Track symptoms before visit
- Bring relevant test results
- Consider bringing a support person

**During Appointments:**
- Be honest about symptoms and behaviors
- Ask questions until you understand
- Request written instructions
- Clarify next steps and follow-up
- Know how to reach provider between visits

**After Appointments:**
- Follow through on recommendations
- Take medications as prescribed
- Report unexpected symptoms
- Keep follow-up appointments
- Maintain health records

### When to Seek Care

**Emergency Signs:**
- Chest pain or difficulty breathing
- Signs of stroke
- Severe bleeding or injury
- Loss of consciousness
- Severe allergic reaction

**Prompt Care:**
- Fever with severe symptoms
- Infections showing signs of spreading
- Mental health crisis
- Sudden changes in function
- Injuries needing professional assessment

**Routine Care:**
- Annual preventive visits
- Recommended screenings for age/risk
- Chronic condition management
- Vaccinations
- Dental and vision care

## 🌿 Lifestyle Medicine

### Sleep Optimization

Quality sleep affects nearly every aspect of health:

**Sleep Hygiene Basics:**
- Consistent schedule (even weekends)
- Cool, dark, quiet environment
- Comfortable mattress and pillows
- No screens 1 hour before bed
- Limit caffeine after noon

**Addressing Sleep Issues:**
- Keep sleep diary to identify patterns
- Rule out medical conditions
- Consider cognitive behavioral therapy for insomnia
- Use sleep aids only under guidance
- Address underlying stress or anxiety

### Mental Health Integration

**Mind-Body Connection:**
- Mental health affects physical health (and vice versa)
- Integrated approach is most effective
- Stigma shouldn't prevent seeking help
- Many effective treatments available
- Early intervention improves outcomes

**Daily Mental Wellness:**
- Regular physical activity
- Social connection
- Stress management techniques
- Adequate sleep
- Meaningful activities and purpose

### Social Connection

Research consistently shows social relationships affect health:
- Lower rates of chronic disease
- Better mental health outcomes
- Faster recovery from illness
- Longer lifespan
- Higher quality of life

## 📋 Preventive Health

### Screenings and Check-ups

**General Recommendations:**
- Annual physical examination
- Blood pressure check regularly
- Cholesterol screening periodically
- Diabetes screening if at risk
- Cancer screenings appropriate for age

**Age-Specific Considerations:**
- Discuss with provider what's appropriate for you
- Family history affects recommendations
- Balance benefits against risks
- Stay current with vaccinations
- Dental and vision exams

### Building Healthy Habits

**Behavior Change Science:**
- Start small and build gradually
- Focus on one change at a time
- Create supportive environment
- Build on existing routines
- Expect setbacks and plan for them

**Long-term Success:**
- Identity-based habits stick better
- Community support helps
- Track progress for motivation
- Adjust approach based on results
- Celebrate wins along the way
""")
                        
                        full_text = "".join(text_parts)
                        
                        articles.append({
                            "url": article.get("url", ""),
                            "title": article.get("title", "Health Article"),
                            "text": full_text,
                            "description": article.get("summary", "")[:200],
                            "images": [],
                            "og_image": "",
                            "domain": "healthline.com",
                            "enriched": {"pubmed_reference": pubmed_articles[i] if i < len(pubmed_articles) else None}
                        })
                    
                    if articles:
                        articles = _enrich_with_behind_stories(articles, topic)
                        update_crawl_stats("health_rss", 10, len(rss_articles) + len(pubmed_articles), len(articles), articles)
                        return articles, []
        except Exception as e:
            logger.warning(f"Health sources failed: {e}")

    # ===== 12. Pets =====
    if "pet" in topic_key or "dog" in topic_key or "cat" in topic_key:
        logger.info(f"[{topic}] Trying Pet sources...")
        
        try:
            if API_CLIENTS_AVAILABLE:
                client = PetsClient()
                
                breeds = client.get_pet_breeds("dog", limit=5)
                care_articles = client.get_pet_care_rss(limit=10)
                
                if care_articles or breeds:
                    articles = []
                    
                    for i, article in enumerate(care_articles[:3]):
                        text_parts = []
                        text_parts.append(f"🐾 {article.get('title', 'Pet Care')}\n\n")
                        
                        if article.get("summary"):
                            text_parts.append(f"{article['summary']}\n\n")
                        
                        if breeds and i < len(breeds):
                            breed = breeds[i]
                            text_parts.append(f"## 🐕 Featured Breed: {breed.get('name', '')}\n\n")
                            if breed.get("temperament"):
                                text_parts.append(f"**Temperament:** {breed['temperament']}\n")
                            if breed.get("size"):
                                text_parts.append(f"**Size:** {breed['size']}\n\n")
                        
                        # ===== 확장된 내용 (2배) =====
                        text_parts.append("""

## 🐾 Comprehensive Pet Care

### Before Getting a Pet

Adding a pet to your life is a long-term commitment. Consider carefully:

**Lifestyle Assessment:**
- How many hours are you away from home?
- Do you travel frequently?
- What's your living situation (space, yard, rental restrictions)?
- Who will care for the pet if you can't?
- Can you afford ongoing costs?

**Choosing the Right Pet:**
- Research species and breed characteristics
- Consider energy levels and exercise needs
- Factor in lifespan (commitment length)
- Account for grooming and maintenance
- Match pet personality to your lifestyle

**Adoption vs. Purchase:**
- Shelters have wonderful animals needing homes
- Rescue organizations often have specific breeds
- Reputable breeders prioritize health and temperament
- Avoid pet stores sourcing from puppy mills
- Consider adult animals (known personality)

### Daily Care Essentials

**Nutrition:**
- Choose quality food appropriate for species/life stage
- Follow feeding guidelines (adjust for activity level)
- Fresh water always available
- Treats should be limited (10% of calories max)
- Consult vet about special dietary needs

**Exercise and Enrichment:**
- Daily exercise appropriate to species
- Mental stimulation prevents behavioral issues
- Rotate toys to maintain interest
- Interactive play strengthens bond
- Outdoor time safely (leash, secure yard, supervision)

**Grooming:**
- Regular brushing (frequency varies by coat type)
- Nail trimming as needed
- Dental care (brushing, dental treats, professional cleanings)
- Bathing when necessary (not too frequently for dogs)
- Check ears, eyes, and skin regularly

## 🏠 Creating the Right Environment

### Home Setup

**Safe Spaces:**
- Pet-proof your home (toxins, small objects, electrical cords)
- Provide comfortable resting areas
- Secure dangerous spaces (cabinets, balconies)
- Create designated pet areas
- Consider baby gates for restricted access

**Essential Supplies:**
- Food and water bowls (appropriate size)
- Comfortable bed or crate
- Collar with ID tags
- Leash and harness
- Appropriate toys
- Grooming tools
- Carrier for transport

### Enrichment Ideas

**Mental Stimulation:**
- Puzzle feeders make mealtime engaging
- Training sessions challenge minds
- New experiences (walks, car rides, visitors)
- Rotation of toys and activities
- Sniff walks for dogs (let them explore)

**Physical Activity:**
- Daily walks (duration based on breed/age)
- Play sessions throughout day
- Fetch, tug, chase games
- Agility or sport training
- Swimming for water-loving breeds

## 💕 Building Strong Bonds

### Understanding Pet Communication

**Dog Body Language:**
- Tail position and movement
- Ear positioning
- Facial expressions
- Body posture
- Vocalizations

**Cat Communication:**
- Tail signals
- Ear positions
- Eye contact and blinking
- Vocalizations (meowing, purring, hissing)
- Body posture

### Training Foundations

**Positive Reinforcement:**
- Reward desired behaviors
- Timing is crucial (reward immediately)
- Use high-value treats for challenging tasks
- Keep sessions short and fun
- End on positive note

**Basic Commands:**
- Start with foundational commands
- Build gradually to more complex behaviors
- Consistency from all family members
- Practice in various environments
- Professional help when needed

### Relationship Building

**Quality Time:**
- Daily dedicated attention
- Learn what your pet enjoys
- Respect their preferences and boundaries
- Routine provides security
- Patience during adjustment periods

## 🏥 Health and Wellness

### Preventive Care

**Veterinary Visits:**
- Annual wellness exams (more frequent for puppies/seniors)
- Keep vaccinations current
- Parasite prevention (fleas, ticks, heartworm)
- Dental cleanings as recommended
- Discuss any concerns or changes

**Home Health Monitoring:**
- Know what's normal for your pet
- Regular weight checks
- Monitor eating, drinking, elimination
- Watch for behavior changes
- Check skin, coat, eyes, ears

### Common Health Concerns

**Warning Signs:**
- Loss of appetite or excessive thirst
- Lethargy or behavior changes
- Vomiting or diarrhea (persistent)
- Difficulty breathing
- Limping or mobility issues
- Unusual lumps or bumps

**Emergency Preparedness:**
- Know your emergency vet location and hours
- Keep pet first aid kit
- Have carrier accessible
- Important documents organized
- Pet emergency contacts noted

## 👨‍👩‍👧‍👦 Pets and Family

### Children and Pets

**Teaching Respect:**
- Supervise all interactions with young children
- Teach gentle handling
- Recognize when pet needs space
- Assign age-appropriate responsibilities
- Model respectful behavior

### Multi-Pet Households

**Introduction Strategies:**
- Slow, supervised introductions
- Separate resources (food, water, litter boxes)
- Ensure each pet has safe spaces
- Monitor interactions during adjustment
- Seek professional help for conflicts

## 🌟 Senior Pet Care

**Adjustments for Aging:**
- More frequent vet visits
- Comfortable, accessible resting spots
- Adjusted exercise (shorter, gentler)
- Possible diet changes
- Extra patience and accommodation
- Quality of life monitoring
""")
                        
                        full_text = "".join(text_parts)
                        
                        articles.append({
                            "url": article.get("url", ""),
                            "title": article.get("title", "Pet Care"),
                            "text": full_text,
                            "description": article.get("summary", "")[:200],
                            "images": [],
                            "og_image": "",
                            "domain": "akc.org",
                            "enriched": {"breeds": breeds[:3] if breeds else []}
                        })
                    
                    if articles:
                        articles = _enrich_with_behind_stories(articles, topic)
                        update_crawl_stats("pet_rss", 10, len(care_articles) + len(breeds), len(articles), articles)
                        return articles, []
        except Exception as e:
            logger.warning(f"Pet sources failed: {e}")

    # ===== 13. Economy/Finance =====
    if "economy" in topic_key or "finance" in topic_key or "money" in topic_key:
        logger.info(f"[{topic}] Trying Economy sources...")
        
        try:
            if API_CLIENTS_AVAILABLE:
                client = EconomyClient()
                
                market = client.get_market_overview()
                crypto = client.get_crypto_prices()
                news = client.get_finance_news_rss(limit=10)
                
                if news:
                    articles = []
                    
                    for i, article in enumerate(news[:3]):
                        text_parts = []
                        text_parts.append(f"📈 {article.get('title', 'Finance News')}\n\n")
                        
                        if article.get("summary"):
                            text_parts.append(f"{article['summary']}\n\n")
                        
                        if market and i == 0:
                            text_parts.append("## 📊 Market Overview\n\n")
                            if market.get("sp500"):
                                sp = market["sp500"]
                                text_parts.append(f"**S&P 500:** ${sp.get('price', 'N/A')} ({sp.get('change_percent', '')})\n")
                        
                        if crypto and i == 0:
                            text_parts.append("\n## ₿ Crypto Prices\n\n")
                            for c in crypto[:3]:
                                emoji = "📈" if c.get("change_24h", 0) > 0 else "📉"
                                text_parts.append(f"- **{c['symbol'].upper()}:** ${c['price_usd']:,.2f} {emoji}\n")
                        
                        # ===== 확장된 내용 (2배) =====
                        text_parts.append("""

## 📈 Understanding Markets

### Economic Indicators

Key metrics that inform market direction:

**Leading Indicators:**
- Stock market performance
- Building permits
- Consumer confidence
- Manufacturing orders
- Yield curve shape

**Lagging Indicators:**
- Unemployment rate
- Consumer price index (CPI)
- GDP growth
- Corporate profits
- Interest rates

**Coincident Indicators:**
- Industrial production
- Personal income
- Retail sales
- Employment levels

### Market Dynamics

**Bull Markets:**
- Rising prices and optimism
- Can last years
- FOMO (fear of missing out) common
- Valuations often stretch
- Corrections are normal within

**Bear Markets:**
- 20%+ decline from peak
- Pessimism dominates
- Value opportunities emerge
- Test investor discipline
- Eventually end and recover

## 💰 Investment Strategy

### Fundamental Principles

**Diversification:**
The only "free lunch" in investing:
- Spread risk across asset classes
- Geographic diversification
- Sector diversification
- Time diversification (regular investing)
- Rebalance periodically

**Time in Market:**
- Time beats timing
- Compounding requires patience
- Missing best days hurts returns significantly
- Long-term focus reduces stress
- Volatility is normal, not emergency

**Cost Consciousness:**
- Expense ratios compound negatively
- Trading costs add up
- Tax efficiency matters
- Low-cost index funds as core
- Every saved fee compounds in your favor

### Portfolio Construction

**Asset Allocation:**
- Stocks for growth
- Bonds for stability and income
- Cash for safety and opportunities
- Real estate for diversification
- Alternatives for specific needs

**Age-Based Guidelines:**
- Younger: Higher equity allocation
- Middle: Gradual shift toward bonds
- Retirement: Income and preservation focus
- Personal factors matter more than rules
- Regular review and adjustment

### Risk Management

**Understanding Risk:**
- Volatility isn't the same as risk
- Permanent loss is true risk
- Concentration magnifies outcomes
- Leverage amplifies everything
- Emotional reactions cause damage

**Mitigation Strategies:**
- Position sizing limits downside
- Stop-losses can help (or hurt)
- Emergency fund prevents forced selling
- Insurance for catastrophic risks
- Know yourself—risk tolerance is personal

## 🎓 Financial Literacy

### Personal Finance Foundations

**Budgeting:**
- Track income and expenses
- Prioritize saving and investing
- Automate good behavior
- Regular review and adjustment
- Emergency fund (3-6 months expenses)

**Debt Management:**
- High-interest debt first
- Mortgage debt often acceptable
- Student loans depend on terms
- Avoid consumer debt spiraling
- Debt payoff vs. investing trade-offs

**Retirement Planning:**
- Start early (compounding is powerful)
- Maximize tax-advantaged accounts
- Understand Social Security
- Plan for healthcare costs
- Consider multiple income sources

### Tax Efficiency

**Strategies:**
- Tax-advantaged accounts (401k, IRA)
- Tax-loss harvesting
- Asset location optimization
- Long-term capital gains rates
- Charitable giving strategies

## 🌍 Global Perspective

### International Markets

**Diversification Benefits:**
- Different economic cycles
- Currency diversification
- Growth opportunities
- Reduced home country bias
- True global portfolio

**Considerations:**
- Currency risk
- Political/regulatory risk
- Information asymmetry
- Transaction costs
- Tax complexity

### Macroeconomic Factors

**Interest Rates:**
- Central bank policy drives rates
- Affects borrowing costs and asset values
- Inverse relationship with bond prices
- Currency impacts
- Forward guidance matters

**Inflation:**
- Erodes purchasing power
- Affects different assets differently
- Real returns matter, not nominal
- Inflation hedges (TIPS, commodities, real estate)
- Central bank target typically around 2%

## 📊 Analysis Skills

### Fundamental Analysis

**Company Evaluation:**
- Revenue and earnings growth
- Profit margins
- Balance sheet strength
- Cash flow generation
- Competitive position

**Valuation Metrics:**
- Price-to-earnings (P/E)
- Price-to-book (P/B)
- Enterprise value/EBITDA
- Dividend yield
- Free cash flow yield

### Behavioral Finance

**Common Biases:**
- Loss aversion (losses hurt more than gains feel good)
- Recency bias (overweighting recent events)
- Confirmation bias (seeking agreeing information)
- Herding (following crowd)
- Overconfidence

**Mitigation:**
- Awareness of biases
- Written investment plans
- Systematic approaches
- Devil's advocate thinking
- Long-term perspective maintenance
""")
                        
                        full_text = "".join(text_parts)
                        
                        articles.append({
                            "url": article.get("url", ""),
                            "title": article.get("title", "Finance News"),
                            "text": full_text,
                            "description": article.get("summary", "")[:200],
                            "images": [],
                            "og_image": "",
                            "domain": "reuters.com",
                            "enriched": {"market_data": market, "crypto_prices": crypto}
                        })
                    
                    if articles:
                        articles = _enrich_with_behind_stories(articles, topic)
                        update_crawl_stats("finance_rss", 10, len(news), len(articles), articles)
                        return articles, []
        except Exception as e:
            logger.warning(f"Economy sources failed: {e}")
            
    # ===== 14. Fashion =====
    if "fashion" in topic_key or "style" in topic_key:
        logger.info(f"[{topic}] Trying Fashion sources...")
        
        try:
            if API_CLIENTS_AVAILABLE:
                client = FashionClient()
                trends = client.get_fashion_trends(limit=15)
                
                if trends:
                    articles = []
                    
                    for i, article in enumerate(trends[:3]):
                        text_parts = []
                        text_parts.append(f"👗 {article.get('title', 'Fashion Trend')}\n\n")
                        
                        if article.get("summary"):
                            text_parts.append(f"{article['summary']}\n\n")
                        
                        fashion_info = client.extract_fashion_info(article.get("summary", "") + article.get("title", ""))
                        
                        if fashion_info.get("brands"):
                            text_parts.append(f"**Featured Brands:** {', '.join(fashion_info['brands'][:5])}\n")
                        if fashion_info.get("items"):
                            text_parts.append(f"**Key Items:** {', '.join(fashion_info['items'][:5])}\n")
                        if fashion_info.get("colors"):
                            text_parts.append(f"**Colors:** {', '.join(fashion_info['colors'][:5])}\n")
                        
                        # ===== 확장된 내용 (2배) =====
                        text_parts.append("""

## 👗 Personal Style Development

### Finding Your Style

Fashion is about personal expression. The key to great style is understanding what works for you:

**Self-Assessment:**
- What makes you feel confident?
- What garments do you reach for most?
- What compliments do you receive?
- What's your lifestyle like?
- What inspires you visually?

**Style Archetypes:**
- Classic: Timeless, polished, refined
- Minimalist: Clean lines, neutral palette
- Romantic: Soft, feminine, detailed
- Edgy: Bold, unconventional, statement-making
- Bohemian: Relaxed, artistic, eclectic
- Sporty: Active, comfortable, functional

Most people blend multiple archetypes. Your style can evolve.

### Building a Wardrobe

**Foundation Pieces:**
- Well-fitted jeans in flattering wash
- Quality white and black tees
- Versatile blazer
- Classic trench or coat
- Little black dress
- Comfortable yet stylish shoes

**Investment vs. Trend:**
- Invest in: Basics, outerwear, shoes, bags
- Trend in: Statement pieces, accessories, seasonal items
- Quality over quantity
- Cost per wear calculation
- Versatility matters

## 🧵 Understanding Quality

### Fabric Knowledge

**Natural Fibers:**
- Cotton: Breathable, versatile, wrinkles
- Wool: Warm, resilient, drapes well
- Silk: Luxurious, delicate, temperature-regulating
- Linen: Breathable, relaxed, wrinkles easily
- Cashmere: Soft, warm, lightweight

**Synthetic Fibers:**
- Polyester: Durable, wrinkle-resistant, less breathable
- Nylon: Strong, lightweight, quick-drying
- Spandex: Stretch, shape retention
- Rayon/Viscose: Drapes like silk, affordable

**Quality Indicators:**
- Even stitching and seams
- Pattern matching at seams
- Quality buttons and zippers
- Fabric weight and drape
- Finished interior seams

### Fit Fundamentals

**General Principles:**
- Shoulders should hit at shoulder bone
- Proportions matter more than size
- Tailoring transforms fit
- Clothes should move with you
- Comfort enables confidence

**Common Fit Issues:**
- Too tight (pulling, stretching)
- Too loose (drowning, sloppy)
- Wrong length (awkward proportions)
- Poor shoulder fit (everything hangs wrong)
- Ignoring body shape

## 🏷️ Navigating Fashion

### Trend Interpretation

**Incorporating Trends:**
- Adapt trends to your style
- Accessories are low-risk trend entry
- Quality trend pieces can last beyond cycle
- Ignore trends that don't suit you
- Personal style trumps trends

**Trend Cycles:**
- Fast fashion accelerates cycles
- Classic pieces transcend trends
- Vintage often becomes trendy again
- Sustainable approach: Buy what you'll wear long-term

### Shopping Strategy

**Before You Buy:**
- Does it fit well?
- Does it suit your coloring?
- Does it coordinate with existing wardrobe?
- Will you wear it at least 30 times?
- Is it appropriate quality for price?

**Building Intentionally:**
- Curated wardrobe beats stuffed closet
- Capsule wardrobe approach
- Regular closet editing
- One in, one out policy
- Quality over quantity

## 📅 Seasonal Dressing

### Transitional Style

**Layering Mastery:**
- Light layers for temperature changes
- Removable pieces for versatility
- Consider indoor vs. outdoor temps
- Accessories adjust warmth
- Versatile pieces work harder

**Key Transitional Pieces:**
- Light jackets and cardigans
- Scarves and wraps
- Ankle boots
- Midi-weight fabrics
- Versatile colors

### Seasonal Refresh

**Wardrobe Review:**
- Pre-season wardrobe assessment
- Identify gaps before shopping
- Care for off-season storage
- Repair and maintain pieces
- Edit what you no longer wear

## 🌍 Sustainable Fashion

### Conscious Consumption

**Sustainable Approaches:**
- Buy less, choose well
- Quality over quantity
- Secondhand and vintage
- Sustainable and ethical brands
- Repair and care for items

**Environmental Impact:**
- Fashion industry pollution significant
- Textile waste growing problem
- Water usage in production
- Transportation footprint
- Microplastic shedding

### Care and Longevity

**Extending Garment Life:**
- Follow care labels
- Wash less frequently when possible
- Air dry when appropriate
- Store properly (hangers, folding, covers)
- Address repairs promptly

**Wardrobe Maintenance:**
- Regular cleaning and organizing
- Seasonal rotation
- Proper storage solutions
- Know a good tailor
- DIY repair skills
""")
                        
                        full_text = "".join(text_parts)
                        
                        articles.append({
                            "url": article.get("url", ""),
                            "title": article.get("title", "Fashion Trend"),
                            "text": full_text,
                            "description": article.get("summary", "")[:200],
                            "images": [],
                            "og_image": "",
                            "domain": article.get("source", "vogue.com"),
                            "enriched": fashion_info
                        })
                    
                    if articles:
                        articles = _enrich_with_behind_stories(articles, topic)
                        update_crawl_stats("fashion_rss", 15, len(trends), len(articles), articles)
                        return articles, []
        except Exception as e:
            logger.warning(f"Fashion sources failed: {e}")

    # ===== 15. Parenting =====
    if "parenting" in topic_key or "baby" in topic_key or "child" in topic_key:
        logger.info(f"[{topic}] Trying Parenting sources...")
        
        try:
            if API_CLIENTS_AVAILABLE:
                client = ParentingClient()
                parenting_articles = client.get_parenting_articles(limit=15)
                
                if parenting_articles:
                    articles = []
                    
                    for i, article in enumerate(parenting_articles[:3]):
                        text_parts = []
                        text_parts.append(f"👶 {article.get('title', 'Parenting Guide')}\n\n")
                        
                        if article.get("summary"):
                            text_parts.append(f"{article['summary']}\n\n")
                        
                        age_info = client.extract_age_info(article.get("summary", "") + article.get("title", ""))
                        
                        if age_info.get("age_mentioned"):
                            text_parts.append(f"**Age Group:** {age_info['age_mentioned']}\n")
                        if age_info.get("developmental_stage"):
                            text_parts.append(f"**Stage:** {age_info['developmental_stage']}\n")
                        
                        # ===== 확장된 내용 (2배) =====
                        text_parts.append("""

## 👶 Understanding Child Development

### Developmental Milestones

Children develop at different rates. Milestones are guidelines, not deadlines:

**Physical Development:**
- Gross motor (crawling, walking, running)
- Fine motor (grasping, drawing, writing)
- Coordination improvements over time
- Individual variation is normal
- Consult pediatrician with concerns

**Cognitive Development:**
- Language acquisition
- Problem-solving abilities
- Memory development
- Attention span growth
- Logical thinking emergence

**Social-Emotional Development:**
- Attachment and bonding
- Emotional regulation
- Social skills
- Empathy development
- Identity formation

### Supporting Development

**Environment:**
- Safe spaces for exploration
- Age-appropriate toys and materials
- Stimulation without overwhelm
- Routine provides security
- Balance structure and flexibility

**Interaction:**
- Responsive caregiving
- Talking, reading, singing
- Play as learning
- Following child's lead
- Patience with practice

## 📚 Educational Approaches

### Learning Through Play

Play is the work of childhood:

**Types of Play:**
- Physical play: Develops motor skills
- Constructive play: Building, creating
- Pretend play: Imagination and social skills
- Games with rules: Cooperation and competition
- Sensory play: Exploration and processing

**Supporting Play:**
- Provide variety of materials
- Allow unstructured time
- Join in when invited
- Avoid over-scheduling
- Value process over product

### Early Learning

**Literacy Foundations:**
- Read aloud daily from infancy
- Talk about everything
- Point out letters and words
- Make reading enjoyable
- Model reading for pleasure

**Numeracy Foundations:**
- Count throughout daily life
- Patterns and shapes
- Measuring and comparing
- Math in play and routines
- Positive math attitudes

**Screen Time:**
- Quality over quantity
- Co-view and discuss
- Age-appropriate content
- Balance with other activities
- Model healthy habits

## 💪 Practical Parenting Strategies

### Discipline and Guidance

**Positive Discipline:**
- Focus on teaching, not punishment
- Natural and logical consequences
- Connection before correction
- Clear expectations
- Consistency with flexibility

**Managing Behavior:**
- Understand the need behind behavior
- Prevent problems when possible
- Stay calm (easier said than done)
- Problem-solve together
- Repair after conflicts

**Communication:**
- Active listening
- Validate feelings
- Age-appropriate explanations
- Open-ended questions
- Family meetings for discussion

### Building Resilience

**Teaching Coping:**
- Name and validate emotions
- Model emotional regulation
- Problem-solving skills
- Growth mindset language
- Celebrating effort and persistence

**Fostering Independence:**
- Age-appropriate responsibilities
- Allow safe struggles
- Resist rescuing too quickly
- Celebrate attempts
- Gradually release control

## ❤️ Connection and Relationships

### Quality Time

**Being Present:**
- Full attention matters
- Put away devices
- Follow their interests
- Special time rituals
- Everyday moments count

**Building Bonds:**
- Physical affection appropriate to age
- Verbal affirmations
- Active listening
- Shared activities
- Family traditions

### Sibling Relationships

**Supporting Siblings:**
- Avoid comparisons
- Individual time with each
- Let them work things out (safely)
- Teach conflict resolution
- Celebrate their relationship

## 🏠 Family Well-being

### Self-Care for Parents

You can't pour from an empty cup:

**Prioritizing Yourself:**
- Sleep when possible
- Ask for and accept help
- Maintain adult identity
- Exercise and nutrition
- Mental health matters

**Managing Stress:**
- Realistic expectations
- Imperfection is okay
- Connect with other parents
- Professional support when needed
- Perspective maintenance

### Partnership Care

**Maintaining Relationship:**
- Date nights when possible
- Division of labor discussions
- United parenting front
- Communication priority
- Relationship modeling for children

### Support Networks

**Building Community:**
- Family involvement
- Parent friends
- Childcare providers
- Pediatrician relationship
- School connections

## 📋 Practical Matters

### Health and Safety

**Well-Child Care:**
- Regular pediatric visits
- Vaccination schedule
- Developmental screenings
- Dental care
- Vision and hearing checks

**Home Safety:**
- Childproofing as needed
- Supervision appropriate to age
- Teaching safety rules
- Emergency preparedness
- First aid knowledge

### Organization

**Routines:**
- Morning routines
- Bedtime routines
- Meal routines
- Homework routines
- Flexibility within structure

**Logistics:**
- Calendar management
- Paperwork systems
- Meal planning
- Activity scheduling
- Financial planning
""")
                        
                        full_text = "".join(text_parts)
                        
                        articles.append({
                            "url": article.get("url", ""),
                            "title": article.get("title", "Parenting Guide"),
                            "text": full_text,
                            "description": article.get("summary", "")[:200],
                            "images": [],
                            "og_image": "",
                            "domain": "parents.com",
                            "enriched": age_info
                        })
                    
                    if articles:
                        articles = _enrich_with_behind_stories(articles, topic)
                        update_crawl_stats("parenting_rss", 15, len(parenting_articles), len(articles), articles)
                        return articles, []
        except Exception as e:
            logger.warning(f"Parenting sources failed: {e}")
            
    # ===== 16. Coffee =====
    if "coffee" in topic_key or "cafe" in topic_key or "k-cafe" in topic_key:
        logger.info(f"[{topic}] Trying Coffee sources...")
        
        try:
            if API_CLIENTS_AVAILABLE:
                client = CoffeeClient()
                coffee_articles = client.get_coffee_articles(limit=15)
                
                if coffee_articles:
                    articles = []
                    
                    for i, article in enumerate(coffee_articles[:3]):
                        text_parts = []
                        text_parts.append(f"☕ {article.get('title', 'Coffee Article')}\n\n")
                        
                        if article.get("summary"):
                            text_parts.append(f"{article['summary']}\n\n")
                        
                        # 커피 정보 추출
                        coffee_info = client.extract_coffee_info(article.get("summary", "") + article.get("title", ""))
                        
                        if coffee_info.get("origins"):
                            origins_str = ', '.join([o['en'] for o in coffee_info['origins']])
                            origins_ko = ', '.join([o['ko'] for o in coffee_info['origins']])
                            text_parts.append(f"**Origins:** {origins_str} ({origins_ko})\n")
                        if coffee_info.get("methods"):
                            methods_str = ', '.join([m['en'] for m in coffee_info['methods']])
                            text_parts.append(f"**Brew Methods:** {methods_str}\n")
                        if coffee_info.get("flavors"):
                            flavors_str = ', '.join([f['en'] for f in coffee_info['flavors']])
                            text_parts.append(f"**Flavor Notes:** {flavors_str}\n")
                        
                        # ===== 확장된 내용 (2배) =====
                        
                        text_parts.append("""

## ☕ Bean Deep Dive

Coffee beans vary dramatically based on origin, variety, and processing method. Understanding these differences helps you find your perfect cup.

**Single-origin coffees** showcase terroir - the unique characteristics of where they're grown. The soil, altitude, climate, and processing all contribute to the final flavor profile.

**Blends** combine beans from different origins to create balanced, consistent flavor profiles. Master roasters carefully select complementary beans to achieve specific taste goals.

### Processing Methods

The way coffee cherries are processed significantly affects the final taste:

- **Washed (Wet) Process:** Produces cleaner, brighter cups with more pronounced acidity. The fruit is removed before drying, allowing the bean's inherent characteristics to shine through.

- **Natural (Dry) Process:** Creates fruitier, more complex flavors with heavier body. The cherries dry intact, allowing the fruit sugars to infuse into the bean.

- **Honey Process:** Falls between washed and natural. Some fruit remains during drying, creating sweetness while maintaining clarity.

- **Anaerobic Fermentation:** A newer technique where cherries ferment in oxygen-free environments, producing unique, often wine-like flavors.

## 🔥 Roasting Insights

The roasting process transforms green coffee into the aromatic beans we know and love. Time, temperature, and airflow all influence the final product.

**Light Roasts:**
- Preserve origin characteristics
- Higher acidity, more complex flavors
- Best for pour-over and filter methods
- Showcase floral, fruity, and tea-like notes

**Medium Roasts:**
- Balance between origin and roast flavors
- Versatile for many brewing methods
- Sweet spot for most drinkers
- Caramel and nutty notes emerge

**Dark Roasts:**
- Emphasize roast flavors over origin
- Lower acidity, fuller body
- Traditional espresso roasts
- Chocolate, smoky, and bold characteristics

### Freshness Matters

Coffee is best consumed within 2-4 weeks of roasting. Peak flavor often occurs 7-14 days post-roast, allowing gases to escape while flavors remain vibrant.

**Tips for maintaining freshness:**
- Store in airtight containers away from light
- Avoid refrigeration (causes condensation)
- Buy whole beans and grind before brewing
- Check roast dates when purchasing

## 🫖 Brewing Methods

Different brewing methods highlight different aspects of coffee. Understanding each helps you maximize enjoyment.

### Pour-Over (V60, Chemex, Kalita)
- **Characteristics:** Clean, clear cups emphasizing complexity
- **Best for:** Light to medium roasts, fruity coffees
- **Tips:** Consistent pour rate, appropriate water temperature (195-205°F)

### French Press (Immersion)
- **Characteristics:** Full-bodied cups with more oils and sediment
- **Best for:** Medium to dark roasts, chocolatey coffees
- **Tips:** Coarse grind, 4-minute steep time, proper plunge technique

### Espresso
- **Characteristics:** Concentrated, intense flavor with crema
- **Best for:** Medium-dark roasts designed for espresso
- **Tips:** Fresh beans, proper dosing, consistent tamping

### Cold Brew
- **Characteristics:** Smooth, low-acidity, naturally sweet
- **Best for:** Any roast level, especially those with chocolate/nut notes
- **Tips:** 12-24 hour steep time, coarse grind, cold filtered water

### AeroPress
- **Characteristics:** Versatile, clean yet full-bodied
- **Best for:** Experimentation with any coffee type
- **Tips:** Many recipes available, great for travel

## 💧 Water Quality

Water makes up 98% of your coffee. Its quality directly affects extraction and taste.

**Ideal water characteristics:**
- Neutral pH (7.0)
- Mineral content: 50-175 ppm TDS
- Free from chlorine and off-odors
- Not too soft (poor extraction) or hard (scale buildup)

Consider filtered water if your tap water has noticeable taste or odor.

## ⚙️ Grinding Fundamentals

A quality grinder is often more impactful than upgrading your brewer. Consistent grind size ensures even extraction.

**Grind sizes by method:**
- **Extra Coarse:** Cold brew
- **Coarse:** French press, percolator
- **Medium-Coarse:** Chemex, Clever Dripper
- **Medium:** Drip machines, pour-over
- **Medium-Fine:** AeroPress, cone filters
- **Fine:** Espresso, Moka pot
- **Extra Fine:** Turkish coffee

**Burr vs Blade grinders:**
- Burr grinders produce consistent particle sizes
- Blade grinders create uneven particles leading to inconsistent extraction
- Investment in a good burr grinder pays dividends in cup quality

## 🍰 Perfect Pairings

Coffee pairs beautifully with food when flavors complement each other.

**Light, fruity coffees:** Pair with pastries, fruit tarts, light breakfast items
**Medium, balanced coffees:** Versatile - works with most foods
**Dark, bold coffees:** Stand up to chocolate, nuts, rich desserts

**Breakfast pairings:**
- Croissants and medium roast
- Fruit and yogurt with Ethiopian natural
- Eggs and toast with balanced blend

## 🌍 Coffee Culture Around the World

Coffee culture varies significantly by region:

**Italy:** Espresso standing at the bar, quick social ritual
**Ethiopia:** Elaborate coffee ceremonies with incense
**Japan:** Precision pour-over, kissaten culture
**Korea (K-Cafe):** Instagrammable spaces, specialty drinks
**Australia:** Flat whites, high-quality third-wave culture
**USA:** Diverse from diner coffee to specialty roasters

## ☕ K-Cafe Culture

Korean café culture has become a global phenomenon, known for:

- **Aesthetic spaces:** Design-forward interiors perfect for photos
- **Innovative drinks:** Unique flavor combinations and presentations
- **Experience focus:** Cafes as destinations, not just coffee stops
- **Quality ingredients:** Premium beans and house-made syrups
- **Dessert integration:** Elaborate pastries and treats alongside coffee

Popular K-Cafe drinks:
- Dalgona Coffee (whipped instant coffee)
- Einspanner (Vienna-style coffee)
- Dirty Coffee (espresso over milk)
- Specialty lattes with unique flavors

## 📊 Choosing Your Equipment

**For beginners:**
- Start with a simple pour-over setup (V60 or Chemex)
- Invest in a decent burr grinder
- Use a kitchen scale for consistency
- Kettle with temperature control helps but isn't essential

**For enthusiasts:**
- Multiple brewing methods to suit different beans
- High-quality grinder (the most important upgrade)
- Precision kettle with gooseneck spout
- Proper storage containers

**For home espresso:**
- Entry-level espresso machines start around $200-300
- Quality grinders for espresso cost $150+
- Accessories: tamper, distributor, scale
- Learning curve is steep but rewarding
""")
                        
                        full_text = "".join(text_parts)
                        
                        articles.append({
                            "url": article.get("url", ""),
                            "title": article.get("title", "Coffee Article"),
                            "text": full_text,
                            "description": article.get("summary", "")[:200],
                            "images": [],
                            "og_image": "",
                            "domain": "sprudge.com",
                            "enriched": coffee_info
                        })
                    
                    if articles:
                        articles = _enrich_with_behind_stories(articles, topic)
                        update_crawl_stats("coffee_rss", 15, len(coffee_articles), len(articles), articles)
                        return articles, []
        except Exception as e:
            logger.warning(f"Coffee sources failed: {e}")

    # ===== 17. World News / International =====
    if "world" in topic_key or "international" in topic_key or "global" in topic_key or "politics" in topic_key:
        logger.info(f"[{topic}] Trying World News sources...")
        
        try:
            if API_CLIENTS_AVAILABLE:
                client = WorldNewsClient()
                news = client.get_world_news(limit=15)
                
                if news:
                    articles = []
                    
                    for i, article in enumerate(news[:3]):
                        text_parts = []
                        text_parts.append(f"🌍 {article.get('title', 'World News')}\n\n")
                        
                        if article.get("summary"):
                            text_parts.append(f"{article['summary']}\n\n")
                        
                        # 지정학 정보 추출
                        geo_info = client.extract_geopolitics_info(
                            article.get("title", "") + " " + article.get("summary", "")
                        )
                        
                        if geo_info.get("countries"):
                            countries = ", ".join([c["en"] for c in geo_info["countries"][:5]])
                            text_parts.append(f"**Countries Mentioned:** {countries}\n")
                        
                        if geo_info.get("organizations"):
                            orgs = ", ".join([o["en"] for o in geo_info["organizations"][:3]])
                            text_parts.append(f"**Organizations:** {orgs}\n")
                        
                        if geo_info.get("topics"):
                            topics = ", ".join(geo_info["topics"][:3])
                            text_parts.append(f"**Topics:** {topics}\n")
                        
                        # ===== 확장된 내용 =====
                        text_parts.append("""

## 🌐 Global Context

Understanding international events requires examining the broader geopolitical landscape and historical context.

### Key Considerations

**Economic Implications:**
- Trade relationships and their evolution
- Currency and market impacts
- Supply chain considerations
- Investment climate changes

**Diplomatic Dimensions:**
- Bilateral and multilateral relationships
- Alliance structures and commitments
- International law considerations
- Negotiation dynamics

**Regional Dynamics:**
- Neighboring country responses
- Regional organization involvement
- Historical precedents and patterns
- Cultural and ethnic factors

### Analysis Framework

**Short-term Implications:**
- Immediate market reactions
- Diplomatic responses
- Media coverage patterns
- Public opinion shifts

**Medium-term Effects:**
- Policy adjustments
- Trade flow changes
- Investment decisions
- Alliance recalibrations

**Long-term Consequences:**
- Structural relationship changes
- Economic realignment
- Strategic positioning shifts
- Historical legacy considerations

## 📊 Understanding the Stakes

### Economic Interconnections

Global events rarely happen in isolation. Modern economies are deeply interconnected through:

- **Trade:** Goods, services, and intellectual property flow across borders
- **Finance:** Capital markets respond instantly to international developments
- **Supply Chains:** Production networks span multiple countries and continents
- **Labor:** Skilled workers move across borders, affecting competitiveness

### Geopolitical Considerations

**Power Dynamics:**
Every major international event involves power calculations:
- Who gains and who loses influence?
- How do existing alliances shift?
- What precedents are being set?

**Strategic Resources:**
Many conflicts center on:
- Energy resources (oil, gas, renewables)
- Critical minerals and rare earths
- Water and agricultural land
- Strategic geographic positions

### Information Landscape

**Media Perspectives:**
Different sources provide different angles:
- Western media priorities
- Regional media viewpoints
- Social media narratives
- Official government positions

**Verification Challenges:**
In fast-moving situations:
- Confirm facts from multiple sources
- Be aware of propaganda efforts
- Distinguish analysis from reporting
- Consider source credibility and biases

## 🔮 Looking Forward

### Monitoring Developments

**Key Indicators to Watch:**
- Official statements and diplomatic notes
- Market movements and investor behavior
- Military positioning and exercises
- International organization responses

**Questions to Consider:**
- What are the likely next steps?
- Who are the key decision-makers?
- What are the red lines for various parties?
- What historical parallels might inform outcomes?

### Building Understanding

International affairs require ongoing attention:
- Follow trusted analysis sources
- Understand regional histories
- Learn about key institutions
- Develop a framework for analysis
""")
                        
                        full_text = "".join(text_parts)
                        
                        articles.append({
                            "url": article.get("url", ""),
                            "title": article.get("title", "World News"),
                            "text": full_text,
                            "description": article.get("summary", "")[:300],
                            "images": [],
                            "og_image": "",
                            "domain": article.get("source", "reuters.com"),
                            "enriched": geo_info
                        })
                    
                    if articles:
                        articles = _enrich_with_behind_stories(articles, topic)
                        update_crawl_stats("world_news", 15, len(news), len(articles), articles)
                        return articles, []
                        
        except Exception as e:
            logger.warning(f"World News sources failed: {e}")

def _enrich_with_behind_stories(articles: list, topic: str) -> list:
    """모든 기사에 비하인드 스토리 추가"""
    try:
        from crawler.behind_story_fetcher import fetch_behind_story
        
        for article in articles:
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
        
        return articles
        
    except Exception as e:
        logger.warning(f"Behind story enrichment failed: {e}")
        return articles
            
    # ===== 다국어 + 일반 RSS 폴백 =====
    logger.info(f"[{topic}] Trying multilingual RSS feeds as fallback...")
    
    # 1. 다국어 피드 수집
    multilingual_articles = []
    if MULTILINGUAL_AVAILABLE:
        try:
            multilingual_articles = fetch_multilingual_articles(topic, max_per_lang=5)
            logger.info(f"[{topic}] Got {len(multilingual_articles)} multilingual articles")
        except Exception as e:
            logger.warning(f"Multilingual fetch failed: {e}")
    
    # 2. 기존 영어 RSS도 수집
    feeds = RSS_FEEDS.get(topic_key, [])
    if not feeds:
        for key in RSS_FEEDS:
            if key in topic_key or topic_key in key:
                feeds = RSS_FEEDS[key]
                break
    
    if not feeds:
        feeds = [
            "https://www.theverge.com/rss/index.xml",
            "https://techcrunch.com/feed/",
            "https://www.wired.com/feed/rss",
        ]
    
    request_count = 60
    _crawl_stats["requested"] = request_count
    
    # 다국어 기사 먼저, 그 다음 영어 기사
    all_articles = list(multilingual_articles)
    
    for feed_url in feeds:
        try:
            articles = fetch_rss_articles(feed_url, max_articles=15)
            for art in articles:
                art["source_lang"] = "en"
            all_articles.extend(articles)
            if len(all_articles) >= request_count:
                break
        except Exception as e:
            logger.debug(f"RSS feed failed: {feed_url} - {e}")
            continue
    
    _crawl_stats["received"] = len(all_articles)
    logger.info(f"[{topic}] Total articles (multilingual + en): {len(all_articles)}")
    
    if all_articles:
        # 다국어 콘텐츠 병합
        if MULTILINGUAL_AVAILABLE and len(multilingual_articles) > 0:
            try:
                merged = merge_multilingual_content(all_articles, topic)
                if merged:
                    # 병합된 기사를 앞에, 나머지는 뒤에
                    remaining = [a for a in all_articles if a not in merged]
                    all_articles = merged + remaining[:7]
                    logger.info(f"[{topic}] Merged multilingual content: {len(merged)} articles")
            except Exception as e:
                logger.warning(f"Merge failed: {e}")
        
        # 내용 확장 + 정보 추출
        for article in all_articles[:10]:
            if EXTRACTOR_AVAILABLE:
                try:
                    article = enrich_article(article, topic)
                except:
                    pass
            
            expand_article_content(article, topic)
            article["goods_keywords"] = generate_search_keywords(article, topic)
        
        source_name = "multilingual_rss" if multilingual_articles else "rss_fallback"
        update_crawl_stats(source_name, request_count, len(all_articles), min(len(all_articles), 10), all_articles[:10])
        articles = _enrich_with_behind_stories(articles, topic)
        return all_articles[:10], []

    # ===== 웹 검색 (최후의 폴백) =====
    logger.info(f"[{topic}] Trying web search as last resort...")
    
    topic_name = topic.replace("-", " ")
    queries = [
        f"{topic_name} latest news 2024",
        f"{topic_name} trends",
        f"{topic_name} guide",
        f"best {topic_name} review",
    ]
    
    request_count = 30
    _crawl_stats["requested"] = request_count
    
    all_urls = []
    for query in queries:
        try:
            urls = search_google(query, num_results=10)
            all_urls.extend(urls)
        except:
            continue
    
    all_urls = list(set(all_urls))[:request_count]
    
    web_articles = []
    for url in all_urls[:15]:
        try:
            article = crawl_web_page(url)
            if article and article.get("text") and len(article.get("text", "")) > 200:
                # 정보 추출
                if EXTRACTOR_AVAILABLE:
                    try:
                        article = enrich_article(article, topic)
                    except:
                        pass
                
                expand_article_content(article, topic)
                article["goods_keywords"] = generate_search_keywords(article, topic)
                web_articles.append(article)
                
                if len(web_articles) >= 6:
                    break
        except:
            continue
    
    _crawl_stats["received"] = len(web_articles)
    logger.info(f"[{topic}] Web search: got {len(web_articles)} articles")
    
    if web_articles:
        update_crawl_stats("web_search", request_count, len(all_urls), len(web_articles), web_articles)
        return web_articles, []

    # 진짜 아무것도 없으면
    logger.warning(f"[{topic}] ❌ No articles found from any source")
    _crawl_stats["source"] = "none"
    _crawl_stats["count"] = 0
    articles = _enrich_with_behind_stories(articles, topic)
    return [], []
