# -*- coding: utf-8 -*-
"""
Base - 공통 상수, 유틸리티, 통계 관리 (콘텐츠 4배 확장 버전)
원본 리스트 전체 복원
"""
import os
import re
import random
import logging
import requests
from typing import List, Dict, Tuple, Optional
from datetime import datetime
from urllib.parse import quote_plus, urlparse
import feedparser

logger = logging.getLogger(__name__)

# ===== 크롤링 설정 - 4배로 강화 =====
MIN_TEXT_LENGTH = 30
MIN_TITLE_LENGTH = 3
MAX_ARTICLES_PER_FEED = 100
RETRY_COUNT = 5
REQUEST_TIMEOUT = 25
CONTENT_MULTIPLIER = 4.0
CRAWL_MULTIPLIER = 4.0

# ===== 크롤 통계 =====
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
    
    if articles:
        images = sum(len(a.get("images", [])) + (1 if a.get("og_image") else 0) for a in articles)
        _crawl_stats["images"] = images
    
    logger.info(f"📊 Crawl Stats: source={source}, requested={requested}, received={received}, used={used}")


# ===== 레전드 감독 리스트 (전체) =====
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
    # 추가 감독들
    "roman polanski", "sergio leone", "john ford", "orson welles",
    "billy wilder", "john huston", "william wyler", "howard hawks",
    "fritz lang", "f.w. murnau", "ingmar bergman", "andrei tarkovsky",
    "federico fellini", "michelangelo antonioni", "luchino visconti",
    "jean-luc godard", "francois truffaut", "louis malle", "jean renoir",
    "werner herzog", "rainer werner fassbinder", "wim wenders",
    "pedro almodovar", "luis bunuel", "carlos saura",
    "satyajit ray", "mira nair", "deepa mehta",
    "zhang yimou", "chen kaige", "jia zhangke", "edward yang", "hou hsiao-hsien",
    "kim ki-duk", "lee chang-dong", "hong sang-soo",
    "takeshi kitano", "hirokazu kore-eda", "takashi miike", "satoshi kon",
    "john cassavetes", "robert altman", "hal ashby", "sydney pollack",
    "william friedkin", "brian de palma", "john carpenter", "george romero",
    "david cronenberg", "oliver stone", "ron howard", "barry levinson",
    "cameron crowe", "kevin smith", "richard linklater", "gus van sant",
    "todd haynes", "sofia coppola", "spike jonze", "charlie kaufman",
    "ava duvernay", "barry jenkins", "jordan peele", "ryan coogler",
    "taika waititi", "edgar wright", "matthew vaughn", "guy ritchie",
]

# ===== 클래식 영화 리스트 (전체) =====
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
    # 추가 클래식 영화들
    "vertigo", "rear window", "north by northwest", "the birds",
    "taxi driver", "raging bull", "mean streets", "the departed",
    "apocalypse now", "the conversation", "patton",
    "chinatown", "rosemary's baby", "the pianist",
    "the good the bad and the ugly", "once upon a time in the west",
    "singin in the rain", "sunset boulevard", "some like it hot",
    "the apartment", "double indemnity",
    "the wizard of oz", "e.t.", "close encounters", "jaws",
    "raiders of the lost ark", "saving private ryan",
    "kill bill", "django unchained", "inglourious basterds", "reservoir dogs",
    "the silence of the lambs", "se7en", "zodiac", "gone girl",
    "no country for old men", "fargo", "the big lebowski", "true grit",
    "grand budapest hotel", "moonrise kingdom", "rushmore",
    "pan's labyrinth", "shape of water", "hellboy",
    "leon the professional", "la femme nikita", "the fifth element",
    "amelie", "city of lost children", "delicatessen",
    "metropolis", "m", "nosferatu",
    "the seventh seal", "wild strawberries", "persona",
    "8 1/2", "la dolce vita", "amarcord",
    "seven samurai", "rashomon", "ikiru", "yojimbo", "ran",
    "stalker", "solaris", "mirror",
    "breathless", "contempt", "pierrot le fou",
    "400 blows", "jules and jim", "day for night",
    "my neighbor totoro", "howl's moving castle", "nausicaa",
    "akira", "ghost in the shell", "perfect blue",
    "the lives of others", "run lola run", "wings of desire",
    "cinema paradiso", "life is beautiful", "the bicycle thief",
    "city of god", "central station",
    "crouching tiger", "hero", "house of flying daggers", "in the mood for love",
    "memories of murder", "mother", "the host",
    "battle royale", "ring", "audition",
    "train to busan", "the wailing", "i saw the devil",
    "a separation", "the salesman",
    "pather panchali", "the apu trilogy",
    "amelie", "the intouchables", "portrait of a lady on fire",
    "la la land", "whiplash", "moonlight", "get out",
    "everything everywhere all at once", "the shape of water",
]

# ===== 클래식/레전드 아티스트 리스트 (전체) =====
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
    # 추가 레전드 아티스트들
    "the who", "deep purple", "black sabbath", "ac/dc", "aerosmith",
    "van halen", "guns n roses", "metallica", "iron maiden", "judas priest",
    "rush", "yes", "genesis", "king crimson", "emerson lake palmer",
    "the police", "sting", "dire straits", "phil collins",
    "bon jovi", "def leppard", "journey", "foreigner", "boston",
    "rem", "pearl jam", "soundgarden", "alice in chains", "smashing pumpkins",
    "red hot chili peppers", "foo fighters", "green day", "blink-182",
    "the cure", "depeche mode", "new order", "joy division", "the smiths",
    "talking heads", "blondie", "ramones", "the clash", "sex pistols",
    "madonna", "janet jackson", "tina turner", "diana ross", "cher",
    "barbra streisand", "bette midler", "carole king", "joni mitchell",
    "dolly parton", "emmylou harris", "linda ronstadt",
    "johnny cash", "willie nelson", "waylon jennings", "merle haggard",
    "garth brooks", "george strait", "alan jackson",
    "duke ellington", "count basie", "charlie parker", "dizzy gillespie",
    "thelonious monk", "charles mingus", "ornette coleman", "sonny rollins",
    "herbie hancock", "wayne shorter", "chick corea", "pat metheny",
    "bob marley", "peter tosh", "jimmy cliff",
    "fela kuti", "miriam makeba", "youssou n'dour",
    "buena vista social club", "carlos santana", "caetano veloso", "gilberto gil",
    "abba", "bee gees", "donna summer", "earth wind fire", "kool and the gang",
    "james taylor", "cat stevens", "neil young", "van morrison", "tom petty",
    "bruce springsteen", "john mellencamp", "bob seger", "jackson browne",
    "paul mccartney", "john lennon", "george harrison", "ringo starr",
    "mick jagger", "keith richards", "roger waters", "david gilmour",
    "robert plant", "jimmy page", "john bonham", "john paul jones",
    "freddie mercury", "brian may", "roger taylor", "john deacon",
    "kurt cobain", "eddie vedder", "chris cornell", "layne staley",
    "thom yorke", "bono", "chris martin", "liam gallagher", "noel gallagher",
    "amy winehouse", "adele", "beyonce", "rihanna", "lady gaga",
    "taylor swift", "ed sheeran", "bruno mars", "the weeknd", "drake",
    "kanye west", "jay-z", "eminem", "kendrick lamar", "j. cole",
    "nas", "tupac", "biggie", "notorious b.i.g.", "dr. dre", "snoop dogg",
    "outkast", "lauryn hill", "missy elliott", "queen latifah",
    "daft punk", "kraftwerk", "aphex twin", "boards of canada", "massive attack",
    "portishead", "tricky", "bjork", "sigur ros", "arcade fire",
    "bts", "blackpink", "twice", "exo", "bigbang", "2ne1", "girls generation",
    "babymetal", "x japan", "one ok rock", "l'arc-en-ciel",
]

# ===== 감독 상세 정보 =====
DIRECTOR_INFO = {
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
    "coen brothers": "'Fargo', 'No Country for Old Men', 'The Big Lebowski'. 형제 감독의 완벽한 콤비. 블랙코미디와 범죄물의 정수.",
    "tim burton": "'Edward Scissorhands', 'Beetlejuice', 'Batman'. 고딕 판타지와 기괴함의 미학.",
    "ang lee": "'Crouching Tiger', 'Brokeback Mountain', 'Life of Pi'. 동서양을 넘나드는 서사의 마술사.",
    "david lynch": "'Mulholland Drive', 'Blue Velvet', 'Twin Peaks'. 초현실주의와 악몽의 세계.",
    "spike lee": "'Do the Right Thing', 'Malcolm X', 'BlacKkKlansman'. 인종 문제와 사회 비판의 목소리.",
    "alfonso cuaron": "'Gravity', 'Roma', 'Children of Men'. 롱테이크의 마술사. 기술과 감성의 완벽한 조화.",
    "alejandro inarritu": "'Birdman', 'The Revenant', 'Babel'. 고통과 구원의 서사. 연속 오스카 수상.",
}

# ===== 아티스트 상세 정보 =====
ARTIST_INFO = {
    "miles davis": "재즈의 전설. 'Kind of Blue'는 역사상 가장 많이 팔린 재즈 앨범. 모달 재즈를 개척하고, 쿨 재즈, 퓨전까지 장르를 넘나든 혁신가.",
    "the beatles": "록 역사를 바꾼 밴드. 스튜디오 기법의 혁신, 팝음악의 예술화. 'Sgt. Pepper's'는 컨셉 앨범의 시작.",
    "queen": "프레디 머큐리의 압도적 보컬과 브라이언 메이의 기타. 'Bohemian Rhapsody'는 록 오페라의 정점.",
    "pink floyd": "프로그레시브 록의 대명사. 'The Dark Side of the Moon'은 차트에 937주 머문 전설. 앨범아트도 아이콘.",
    "led zeppelin": "하드록의 선구자. 지미 페이지의 리프는 교과서. 'Stairway to Heaven'은 록 역사 최고의 곡 중 하나.",
    "david bowie": "끊임없는 변신의 아이콘. 글램록부터 일렉트로닉까지. 음악과 비주얼 모두 혁명적.",
    "michael jackson": "팝의 황제. 'Thriller'는 역사상 가장 많이 팔린 앨범. 뮤직비디오를 예술의 경지로.",
    "nirvana": "그런지의 탄생. 'Smells Like Teen Spirit'은 90년대 록의 상징. 커트 코베인의 영향력은 여전히.",
    "radiohead": "'OK Computer'로 록의 미래를 제시. 끊임없는 실험과 진화. 'Kid A'는 일렉트로니카와 록의 융합.",
    "bob dylan": "노래하는 시인. 노벨문학상 수상. 포크와 록의 경계를 허물다.",
    "prince": "미니애폴리스의 천재. 모든 악기를 연주하고 모든 장르를 넘나든 괴물.",
    "stevie wonder": "맹인 천재 뮤지션. 70년대 소울과 펑크의 정점. 'Songs in the Key of Life'는 걸작.",
    "aretha franklin": "소울의 여왕. 'Respect'는 여성 권리의 anthem. 가스펠에서 팝까지.",
    "elvis": "로큰롤의 왕. 흑인 음악을 백인 대중에게. 문화 혁명의 상징.",
    "rolling stones": "50년 넘게 현역. 블루스 기반의 록. 믹 재거의 카리스마.",
    "jimi hendrix": "일렉트릭 기타의 신. 3년의 짧은 커리어로 영원한 레전드.",
    "frank sinatra": "크루너의 대명사. 재즈와 팝의 가교. '마이 웨이'는 불멸의 명곡.",
    "bob marley": "레게의 전설. 음악으로 세상을 바꾸려 한 혁명가. 'One Love'의 메시지.",
    "amy winehouse": "요절한 천재. 'Back to Black'은 21세기 소울의 걸작. 27세에 세상을 떠나다.",
    "adele": "목소리만으로 세계를 정복. '21', '25', '30' 모두 천만장 이상 판매.",
    "beyonce": "현대 팝의 여왕. 완벽한 퍼포먼스와 사회적 메시지의 결합.",
    "kanye west": "논란과 천재성. 힙합의 경계를 확장. 패션과 음악의 크로스오버.",
    "kendrick lamar": "퓰리처상 수상 래퍼. 'DAMN.', 'To Pimp a Butterfly'로 힙합의 예술성을 증명.",
    "daft punk": "프렌치 하우스의 전설. 'Random Access Memories'로 그래미 석권. 로봇 헬멧의 신비.",
    "bts": "K-Pop의 세계화. 빌보드 정복. 팬덤 문화의 새로운 패러다임.",
}


# ===== RSS 피드 설정 - 피드 수 확대 =====
RSS_FEEDS = {
    "k-beauty": [
        "https://www.allure.com/feed/rss",
        "https://www.byrdie.com/rss",
        "https://www.refinery29.com/en-us/beauty/rss.xml",
        "https://www.glamour.com/feed/rss",
        "https://www.cosmopolitan.com/beauty/rss",
        "https://www.instyle.com/feeds/all/ins.rss",
        "https://www.marieclaire.com/rss/all.xml/",
    ],
    "fashion": [
        "https://www.vogue.com/feed/rss",
        "https://www.harpersbazaar.com/rss/all.xml/",
        "https://www.elle.com/rss/all.xml/",
        "https://www.gq.com/feed/rss",
        "https://fashionista.com/.rss/full/",
        "https://www.whowhatwear.com/rss",
        "https://www.instyle.com/feeds/all/ins.rss",
    ],
    "book": [
        "https://www.theguardian.com/books/rss",
        "https://lithub.com/feed/",
        "https://bookriot.com/feed/",
        "https://www.publishersweekly.com/rss/",
        "https://electricliterature.com/feed/",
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
        "https://feeds.reuters.com/reuters/businessNews",
        "https://www.ft.com/rss/home",
        "https://www.marketwatch.com/rss/topstories",
        "https://feeds.reuters.com/reuters/topNews",
    ],
    "it-tech": [
        "https://www.theverge.com/rss/index.xml",
        "https://techcrunch.com/feed/",
        "https://www.wired.com/feed/rss",
        "https://feeds.arstechnica.com/arstechnica/technology-lab",
        "https://www.engadget.com/rss.xml",
        "https://thenextweb.com/feed/",
    ],
    "coffee": [
        "https://www.perfectdailygrind.com/feed/",
        "https://sprudge.com/feed",
        "https://dailycoffeenews.com/feed/",
        "https://www.barista-mag.com/feed/",
    ],
    "travel": [
        "https://www.cntraveler.com/feed/rss",
        "https://www.travelandleisure.com/feeds/all",
        "https://www.lonelyplanet.com/news/feed/",
        "https://www.afar.com/rss",
    ],
    "health": [
        "https://www.healthline.com/rss/health-news",
        "https://www.webmd.com/rss/all-headlines.xml",
        "https://www.medicalnewstoday.com/newsfeeds/rss/all",
        "https://www.health.harvard.edu/feed",
    ],
    "fitness": [
        "https://www.menshealth.com/rss/all.xml/",
        "https://www.womenshealthmag.com/rss/all.xml/",
        "https://breakingmuscle.com/feed/",
        "https://www.shape.com/feed",
    ],
    "parenting": [
        "https://www.parents.com/feed/",
        "https://www.fatherly.com/rss",
        "https://www.todaysparent.com/feed/",
        "https://www.mother.ly/rss",
    ],
    "pets": [
        "https://www.akc.org/feed/",
        "https://www.petmd.com/rss/all",
        "https://cattime.com/feed",
        "https://www.rover.com/blog/feed/",
    ],
    "food": [
        "https://www.bonappetit.com/feed/rss",
        "https://www.seriouseats.com/rss",
        "https://www.epicurious.com/feed/rss",
        "https://www.foodnetwork.com/fn-dish/rss",
        "https://smittenkitchen.com/feed/",
    ],
    "gaming": [
        "https://www.ign.com/rss/articles",
        "https://www.gamespot.com/feeds/mashup/",
        "https://kotaku.com/rss",
        "https://www.polygon.com/rss/index.xml",
        "https://www.pcgamer.com/rss/",
    ],
    "world-news": [
        "https://feeds.reuters.com/Reuters/worldNews",
        "https://feeds.bbci.co.uk/news/world/rss.xml",
        "https://rss.nytimes.com/services/xml/rss/nyt/World.xml",
        "https://www.aljazeera.com/xml/rss/all.xml",
        "https://www.theguardian.com/world/rss",
        "https://www.france24.com/en/rss",
    ],
    "international-affairs": [
        "https://feeds.reuters.com/Reuters/worldNews",
        "https://feeds.bbci.co.uk/news/world/rss.xml",
        "https://foreignpolicy.com/feed/",
        "https://www.cfr.org/rss.xml",
    ],
    "music": [
        "https://pitchfork.com/rss/news/",
        "https://www.rollingstone.com/music/feed/",
        "https://www.nme.com/music/feed",
        "https://consequence.net/feed/",
    ],
    "movie": [
        "https://www.hollywoodreporter.com/feed/",
        "https://variety.com/feed/",
        "https://deadline.com/feed/",
        "https://www.indiewire.com/feed/",
    ],
}

# ===== 주제 관련 키워드 =====
TOPIC_KEYWORDS = {
    "it-tech": ["apple", "iphone", "ipad", "google", "microsoft", "ai", "tech", "software", "app", 
                "startup", "gadget", "device", "computer", "smartphone", "android", "ios", 
                "machine learning", "cloud", "saas", "programming", "developer", "api"],
    "blockchain": ["bitcoin", "ethereum", "crypto", "blockchain", "nft", "defi", "web3", "token", 
                   "mining", "wallet", "exchange", "binance", "coinbase"],
    "economy": ["stock", "market", "economy", "finance", "investment", "bank", "inflation", 
                "interest rate", "gdp", "recession", "trading", "fed", "central bank"],
    "k-beauty": ["skincare", "beauty", "cosmetic", "makeup", "serum", "moisturizer", "korean", 
                 "k-beauty", "mask", "cream", "lotion"],
    "fashion": ["fashion", "clothing", "style", "outfit", "designer", "brand", "wear", "trend"],
    "health": ["health", "medical", "wellness", "fitness", "diet", "nutrition", "exercise", "mental"],
    "travel": ["travel", "trip", "destination", "hotel", "flight", "vacation", "tourism", "adventure"],
    "food": ["food", "recipe", "cooking", "restaurant", "chef", "cuisine", "meal", "dish"],
    "gaming": ["game", "gaming", "playstation", "xbox", "nintendo", "esports", "steam", "pc game"],
    "music": ["music", "song", "album", "artist", "concert", "spotify", "playlist", "band"],
    "movie": ["movie", "film", "cinema", "director", "actor", "netflix", "streaming", "hollywood"],
}


def is_relevant_to_topic(article: dict, topic: str) -> bool:
    """기사가 주제와 관련있는지 확인"""
    topic_key = topic.lower().replace(" ", "-")
    keywords = TOPIC_KEYWORDS.get(topic_key, [])
    
    if not keywords:
        return True  # 키워드가 없으면 통과
    
    title = article.get("title", "").lower()
    text = (article.get("text", "") or article.get("description", "")).lower()
    content = f"{title} {text}"
    
    # 최소 1개의 관련 키워드 포함 필요
    for keyword in keywords:
        if keyword in content:
            return True
    
    return False


def filter_relevant_articles(articles: List[Dict], topic: str) -> List[Dict]:
    """주제와 관련된 기사만 필터링"""
    relevant = []
    for article in articles:
        if is_relevant_to_topic(article, topic):
            relevant.append(article)
    
    logger.info(f"Topic filter: {len(articles)} -> {len(relevant)} articles for '{topic}'")
    return relevant


def extract_keywords_from_article(article: dict, topic: str) -> List[Tuple[str, str]]:
    """기사 제목/내용에서 키워드 추출하여 검색어 생성"""
    title = article.get("title", "")
    text = article.get("text", "") or article.get("description", "")
    
    # 제목에서 핵심 단어 추출 (2-3 단어)
    title_words = [w for w in title.split() if len(w) > 3 and w.isalpha()][:3]
    main_keyword = " ".join(title_words) if title_words else title[:30]
    
    # 브랜드/제품명 추출
    brands = ["Apple", "Google", "Microsoft", "Samsung", "Sony", "Nintendo", "Amazon", 
              "Tesla", "Meta", "OpenAI", "iPhone", "iPad", "MacBook", "Galaxy", "Pixel"]
    found_brand = None
    for brand in brands:
        if brand.lower() in title.lower() or brand.lower() in text.lower():
            found_brand = brand
            break
    
    keywords = []
    
    # 브랜드가 있으면 브랜드 기반 키워드
    if found_brand:
        keywords.append((f"{found_brand} 관련 제품", f"{found_brand} products"))
        keywords.append((f"{found_brand} 액세서리", f"{found_brand} accessories"))
    
    # 제목 기반 키워드
    if main_keyword:
        keywords.append((f"{main_keyword} 관련", main_keyword))
    
    # 토픽 기반 기본 키워드도 추가
    topic_keywords = generate_search_keywords(article, topic)
    keywords.extend(topic_keywords[:2])
    
    return keywords[:5]  # 최대 5개


# ===== 공통 함수들 =====

def fetch_rss_articles(feed_url: str, max_articles: int = 30) -> List[Dict]:
    """RSS 피드에서 기사 가져오기 - 4배 강화"""
    articles = []
    
    user_agents = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15",
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36",
    ]
    
    for attempt in range(RETRY_COUNT):
        try:
            ua = user_agents[attempt % len(user_agents)]
            
            feed = feedparser.parse(feed_url, request_headers={
                "User-Agent": ua,
                "Accept": "application/rss+xml, application/xml, text/xml, */*",
            })
            
            if not feed.entries:
                if attempt < RETRY_COUNT - 1:
                    import time
                    time.sleep(0.5 * (attempt + 1))
                continue
            
            for entry in feed.entries[:max_articles]:
                try:
                    title = entry.get("title", "").strip()
                    if len(title) < MIN_TITLE_LENGTH:
                        continue
                    
                    # 본문 추출 - 더 많은 필드 시도
                    text = ""
                    for field in ["content", "summary", "description", "subtitle", "body"]:
                        if field in entry:
                            if field == "content" and entry[field]:
                                text = entry[field][0].get("value", "")
                            else:
                                text = entry.get(field, "")
                            if text:
                                break
                    
                    text = re.sub(r'<[^>]+>', '', str(text)).strip()
                    text = re.sub(r'\s+', ' ', text)
                    
                    if len(text) < MIN_TEXT_LENGTH:
                        text = f"{title}. {text}" if text else title
                    
                    # 이미지 추출 - 더 많은 소스
                    images = []
                    og_image = ""
                    
                    if "media_content" in entry:
                        for media in entry.media_content:
                            if "url" in media:
                                images.append(media["url"])
                                if not og_image:
                                    og_image = media["url"]
                    
                    if "media_thumbnail" in entry:
                        for thumb in entry.media_thumbnail:
                            if "url" in thumb:
                                images.append(thumb["url"])
                    
                    if "enclosures" in entry:
                        for enc in entry.enclosures:
                            if enc.get("type", "").startswith("image"):
                                images.append(enc.get("href", ""))
                    
                    # 본문에서 이미지 추출
                    img_matches = re.findall(r'<img[^>]+src=["\']([^"\']+)["\']', str(entry))
                    images.extend(img_matches)
                    
                    images = list(dict.fromkeys([img for img in images if img and img.startswith("http")]))
                    
                    if not og_image and images:
                        og_image = images[0]
                    
                    url = entry.get("link", "") or entry.get("id", "")
                    domain = ""
                    if url:
                        try:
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
                        "published": entry.get("published", ""),
                        "author": entry.get("author", ""),
                    }
                    
                    articles.append(article)
                    
                except Exception as e:
                    logger.debug(f"Entry parse error: {e}")
                    continue
            
            if articles:
                break
                
        except Exception as e:
            logger.debug(f"Feed fetch failed: {feed_url} - {e}")
            if attempt < RETRY_COUNT - 1:
                import time
                time.sleep(1 * (attempt + 1))
            continue
    
    logger.info(f"Fetched {len(articles)} articles from {feed_url[:50]}...")
    return articles


def fetch_additional_articles(topic: str, existing_titles: set, limit: int = 10) -> List[Dict]:
    """추가 기사 크롤링 - 콘텐츠 확장용"""
    feeds = RSS_FEEDS.get(topic.lower().replace(" ", "-"), [])
    if not feeds:
        feeds = RSS_FEEDS.get("it-tech", [])  # 폴백
    
    additional = []
    for feed_url in feeds:
        try:
            articles = fetch_rss_articles(feed_url, max_articles=20)
            for art in articles:
                title = art.get("title", "").lower()
                # 중복 제외
                if title not in existing_titles:
                    additional.append(art)
                    existing_titles.add(title)
                    if len(additional) >= limit:
                        return additional
        except:
            continue
    
    return additional


def fetch_wikipedia_summary(query: str) -> str:
    """위키피디아에서 관련 정보 크롤링"""
    try:
        url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{quote_plus(query)}"
        headers = {"User-Agent": "Mozilla/5.0"}
        resp = requests.get(url, headers=headers, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            return data.get("extract", "")[:1500]
    except:
        pass
    return ""


def fetch_reddit_content(query: str, limit: int = 3) -> List[str]:
    """Reddit에서 관련 토론 크롤링"""
    contents = []
    try:
        url = f"https://www.reddit.com/search.json?q={quote_plus(query)}&sort=relevance&limit={limit * 2}"
        headers = {"User-Agent": "Mozilla/5.0 (compatible; ContentBot/1.0)"}
        resp = requests.get(url, headers=headers, timeout=10)
        
        if resp.status_code == 200:
            data = resp.json()
            for post in data.get("data", {}).get("children", []):
                post_data = post.get("data", {})
                selftext = post_data.get("selftext", "")
                if selftext and "[removed]" not in selftext and len(selftext) > 100:
                    contents.append(selftext[:800])
                    if len(contents) >= limit:
                        break
    except:
        pass
    return contents


def expand_article_content(article: dict, topic: str) -> dict:
    """기사 내용 확장 - 원본 콘텐츠 기반 확장 (외부 API 의존도 감소)"""
    text = article.get("text", "") or article.get("description", "")
    title = article.get("title", "")
    topic_name = topic.replace("-", " ").title()
    
    # 1. 원본 텍스트가 충분하면 그대로 유지
    if len(text) >= 3000:
        return article
    
    expanded_parts = []
    
    # 메인 제목과 원본 텍스트
    expanded_parts.append(f"# {title}\n\n{text}\n\n")
    
    # 2. 기사 메타데이터 활용
    author = article.get("author", "")
    published = article.get("published", "")
    domain = article.get("domain", "")
    url = article.get("url", "")
    
    if author or published or domain:
        meta_parts = []
        if author:
            meta_parts.append(f"**Author:** {author}")
        if published:
            meta_parts.append(f"**Published:** {published}")
        if domain:
            meta_parts.append(f"**Source:** [{domain}]({url})")
        
        expanded_parts.append("---\n\n## 📋 Article Details\n\n")
        expanded_parts.append(" | ".join(meta_parts) + "\n\n")
    
    # 3. 위키피디아 시도 (실패해도 계속 진행)
    try:
        wiki_content = fetch_wikipedia_summary(title)
        if wiki_content and len(wiki_content) > 100:
            expanded_parts.append(f"""
---

## 📚 Background Context

{wiki_content}

""")
            logger.info(f"Wikipedia: Got {len(wiki_content)} chars for '{title[:30]}...'")
    except Exception as e:
        logger.warning(f"Wikipedia failed: {e}")
    
    # 4. 관련 기사 크롤링 (더 많이, 실패해도 계속)
    try:
        existing_titles = {title.lower()}
        additional = fetch_additional_articles(topic, existing_titles, limit=8)
        
        if additional:
            expanded_parts.append("""
---

## 🔗 Related News

""")
            for idx, art in enumerate(additional[:8]):
                art_title = art.get("title", "")
                art_text = (art.get("text", "") or art.get("description", ""))[:1000]
                art_url = art.get("url", "")
                art_domain = art.get("domain", "Source")
                
                if art_title and len(art_text) > 50:
                    expanded_parts.append(f"""
### {idx + 1}. {art_title}

{art_text}

*Source: [{art_domain}]({art_url})*

""")
            logger.info(f"Additional articles: Got {len(additional)} for topic '{topic}'")
        else:
            logger.warning(f"No additional articles found for topic '{topic}'")
    except Exception as e:
        logger.warning(f"Additional articles failed: {e}")
    
    # 5. Reddit 시도 (실패해도 계속)
    try:
        reddit_contents = fetch_reddit_content(f"{title} {topic}", limit=3)
        if reddit_contents:
            expanded_parts.append("""
---

## 💬 What People Are Saying

""")
            for i, content in enumerate(reddit_contents):
                expanded_parts.append(f"**Comment {i+1}:**\n> {content[:600]}\n\n")
            logger.info(f"Reddit: Got {len(reddit_contents)} discussions")
    except Exception as e:
        logger.warning(f"Reddit failed: {e}")
    
    # 6. 콘텐츠가 너무 짧으면 원본 텍스트 반복 확장
    current_text = "".join(expanded_parts)
    if len(current_text) < 2000 and text:
        # 원본 텍스트를 다른 형태로 재활용
        sentences = text.split(". ")
        if len(sentences) > 3:
            expanded_parts.append("""
---

## 📝 Key Points Summary

""")
            for i, sentence in enumerate(sentences[:10]):
                if len(sentence) > 20:
                    expanded_parts.append(f"- {sentence.strip()}.\n")
    
    # 7. 출처 표시
    expanded_parts.append(f"""
---

*Content curated from {domain if domain else 'various sources'}. Visit the original source for full details.*
""")
    
    article["text"] = "".join(expanded_parts)
    logger.info(f"Expanded article: {len(article['text'])} chars total")
    return article


def generate_search_keywords(article: dict, topic: str = "") -> List[Tuple[str, str]]:
    """검색 키워드 생성 - 쿠팡용 한글 키워드 우선"""
    keywords = []
    topic_key = topic.lower().replace(" ", "-")
    topic_name = topic.replace("-", " ").title()
    
    # 쿠팡용 키워드 (한글, 영문) 쌍
    TOPIC_KW = {
        "music": [("블루투스 헤드폰", "bluetooth headphones"), ("고급 스피커", "premium speaker"), ("LP 플레이어", "vinyl record player")],
        "movie": [("영화 포스터", "movie poster"), ("블루레이 DVD", "bluray collection"), ("프로젝터", "home projector")],
        "k-beauty": [("스킨케어 세트", "Korean skincare set"), ("마스크팩 세트", "sheet mask bundle"), ("선크림", "sunscreen SPF50")],
        "fashion": [("패션 의류", "fashion clothing"), ("명품 가방", "designer bag"), ("액세서리", "fashion accessories")],
        "fitness": [("홈트레이닝 세트", "home gym set"), ("요가 매트", "yoga mat premium"), ("덤벨 세트", "dumbbell set")],
        "it-tech": [("무선 이어버드", "wireless earbuds"), ("기계식 키보드", "mechanical keyboard"), ("보조배터리", "power bank")],
        "blockchain": [("하드웨어 지갑", "hardware wallet"), ("암호화폐 책", "crypto investing book"), ("비트코인 굿즈", "bitcoin merchandise")],
        "coffee": [("원두 커피", "specialty coffee beans"), ("핸드드립 세트", "pour over coffee set"), ("커피 그라인더", "coffee grinder")],
        "economy": [("재테크 책", "personal finance book"), ("투자 입문서", "investing for beginners"), ("주식 차트 책", "stock trading book")],
        "travel": [("여행용 캐리어", "travel luggage"), ("여권 케이스", "passport holder"), ("여행 가방", "travel backpack")],
        "health": [("영양제 세트", "vitamin supplement"), ("건강 서적", "health book"), ("체중계", "digital scale")],
        "gaming": [("게이밍 마우스", "gaming mouse"), ("게이밍 헤드셋", "gaming headset"), ("게임패드", "game controller")],
        "food": [("요리 도구 세트", "cooking tools set"), ("요리책", "cookbook bestseller"), ("에어프라이어", "air fryer")],
        "pets": [("반려동물 용품", "pet supplies"), ("강아지 장난감", "dog toys"), ("고양이 타워", "cat tower")],
        "parenting": [("육아 서적", "parenting book"), ("아기 용품", "baby essentials"), ("유아 장난감", "educational toys")],
        "world-news": [("세계사 책", "world history book"), ("국제정세 책", "international affairs book"), ("지도 포스터", "world map poster")],
        "international-affairs": [("지정학 책", "geopolitics book"), ("외교사 책", "diplomacy history"), ("세계지도", "world map")],
    }
    
    for key, kws in TOPIC_KW.items():
        if key in topic_key:
            keywords.extend(kws)
            break
    
    # 기본값
    if not keywords:
        keywords = [(f"{topic_name} 관련 상품", topic.replace("-", " ")), (f"{topic_name} 베스트셀러", f"{topic} bestseller")]
    
    return keywords


def enrich_with_behind_stories(articles: List[Dict], topic: str) -> List[Dict]:
    """기사에 Behind Stories 추가 - 크롤링 기반 확장"""
    for article in articles:
        # 콘텐츠 확장
        article = expand_article_content(article, topic)
        
        # 키워드가 없으면 생성
        if "goods_keywords" not in article:
            article["goods_keywords"] = generate_search_keywords(article, topic)
    
    return articles


def is_classic_movie(title: str, director: str, year: str) -> bool:
    """클래식/레전드 영화인지 확인"""
    if not title:
        return False
    
    title_lower = title.lower()
    director_lower = director.lower() if director else ""
    
    if any(classic in title_lower for classic in CLASSIC_MOVIES):
        return True
    
    if any(legend in director_lower for legend in LEGEND_DIRECTORS):
        return True
    
    if year:
        try:
            if int(year[:4]) < 2000:
                return True
        except:
            pass
    
    return False


def is_classic_artist(artist: str) -> bool:
    """클래식/레전드 아티스트인지 확인"""
    if not artist:
        return False
    artist_lower = artist.lower()
    return any(legend in artist_lower for legend in LEGEND_ARTISTS)


def get_director_context(director: str) -> str:
    """감독별 추가 컨텍스트"""
    if not director:
        return ""
    
    director_lower = director.lower()
    
    for known_director, info in DIRECTOR_INFO.items():
        if known_director in director_lower:
            return info
    
    return ""


def get_artist_context(artist: str, song_title: str = "") -> str:
    """아티스트별 추가 컨텍스트"""
    if not artist:
        return ""
    
    artist_lower = artist.lower()
    
    for known_artist, info in ARTIST_INFO.items():
        if known_artist in artist_lower:
            return f"\n\n🏆 **Artist Legend Note:**\n{info}\n"
    
    return ""
