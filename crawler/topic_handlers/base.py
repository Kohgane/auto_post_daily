# -*- coding: utf-8 -*-
"""
Base - 공통 상수, 유틸리티, 통계 관리 (콘텐츠 4배 확장 버전)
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
MAX_ARTICLES_PER_FEED = 100  # 50 -> 100
RETRY_COUNT = 5
REQUEST_TIMEOUT = 25
CONTENT_MULTIPLIER = 4.0  # 2.0 -> 4.0
CRAWL_MULTIPLIER = 4.0    # 2.5 -> 4.0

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
}

# ===== 레전드 리스트 =====
LEGEND_DIRECTORS = [
    "christopher nolan", "quentin tarantino", "martin scorsese", 
    "steven spielberg", "david fincher", "denis villeneuve",
    "ridley scott", "james cameron", "peter jackson", "tim burton",
    "stanley kubrick", "alfred hitchcock", "akira kurosawa",
    "hayao miyazaki", "bong joon-ho", "park chan-wook",
]

CLASSIC_MOVIES = [
    "godfather", "shawshank", "pulp fiction", "fight club",
    "inception", "interstellar", "dark knight", "matrix",
    "forrest gump", "schindler", "goodfellas", "psycho",
    "blade runner", "alien", "star wars", "lord of the rings",
]

LEGEND_ARTISTS = [
    "beatles", "queen", "pink floyd", "led zeppelin", "miles davis",
    "bob dylan", "david bowie", "michael jackson", "nirvana", "radiohead",
]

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
    """기사 내용 확장 - 크롤링 기반 4배 확장"""
    text = article.get("text", "") or article.get("description", "")
    title = article.get("title", "")
    topic_name = topic.replace("-", " ").title()
    
    # 1. 원본 텍스트가 충���하면 그대로 유지
    if len(text) >= 2000:
        return article
    
    expanded_parts = [f"# {title}\n\n{text}\n\n"]
    
    # 2. 위키피디아에서 배경 정보 크롤링
    wiki_content = fetch_wikipedia_summary(title)
    if wiki_content:
        expanded_parts.append(f"""
---

## 📚 Background Context

{wiki_content}

""")
    
    # 3. Reddit에서 커뮤니티 의견 크롤링
    reddit_contents = fetch_reddit_content(f"{title} {topic}", limit=2)
    if reddit_contents:
        expanded_parts.append(f"""
---

## 💬 Community Perspectives

What people are saying about this topic:

""")
        for i, content in enumerate(reddit_contents):
            expanded_parts.append(f"**Discussion {i+1}:**\n{content[:600]}...\n\n")
    
    # 4. 관련 기사 크롤링해서 추가
    existing_titles = {title.lower()}
    additional = fetch_additional_articles(topic, existing_titles, limit=3)
    
    if additional:
        expanded_parts.append(f"""
---

## 🔗 Related Developments

""")
        for art in additional[:3]:
            art_title = art.get("title", "")
            art_text = art.get("text", "")[:500] or art.get("description", "")[:500]
            art_url = art.get("url", "")
            if art_title and art_text:
                expanded_parts.append(f"""
### {art_title}

{art_text}...

*Source: [{art.get('domain', 'Link')}]({art_url})*

""")
    
    # 5. 분석 섹션 추가 (크롤링된 내용 기반)
    expanded_parts.append(f"""
---

## 💡 Analysis & Insights

This development in {topic_name} represents significant trends worth monitoring.

**Key Takeaways:**
- The {topic_name} sector continues to evolve rapidly
- These developments have implications for consumers and professionals alike
- Staying informed helps in making better decisions

**What This Means for You:**
1. Consider how this affects your interests or work
2. Follow developments from multiple sources
3. Evaluate claims critically before acting

---

*This content was curated from multiple sources to provide comprehensive coverage.*
""")
    
    article["text"] = "".join(expanded_parts)
    return article


def generate_search_keywords(article: dict, topic: str = "") -> List[Tuple[str, str]]:
    """검색 키워드 생성 - 쿠팡용 한글 키워드 우선"""
    keywords = []
    topic_key = topic.lower().replace(" ", "-")
    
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
