# -*- coding: utf-8 -*-
"""
Base - 공통 상수, 유틸리티, 통계 관리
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

# ===== 크롤링 설정 =====
MIN_TEXT_LENGTH = 30
MIN_TITLE_LENGTH = 3
MAX_ARTICLES_PER_FEED = 50
RETRY_COUNT = 5
REQUEST_TIMEOUT = 25
CONTENT_MULTIPLIER = 2.0
CRAWL_MULTIPLIER = 2.5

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

# ===== RSS 피드 설정 =====
RSS_FEEDS = {
    "k-beauty": [
        "https://www.allure.com/feed/rss",
        "https://www.byrdie.com/rss",
        "https://www.refinery29.com/en-us/beauty/rss.xml",
        "https://www.glamour.com/feed/rss",
        "https://www.cosmopolitan.com/beauty/rss",
    ],
    "fashion": [
        "https://www.vogue.com/feed/rss",
        "https://www.harpersbazaar.com/rss/all.xml/",
        "https://www.elle.com/rss/all.xml/",
        "https://www.gq.com/feed/rss",
    ],
    "book": [
        "https://www.theguardian.com/books/rss",
        "https://lithub.com/feed/",
        "https://bookriot.com/feed/",
    ],
    "blockchain": [
        "https://cointelegraph.com/rss",
        "https://www.coindesk.com/arc/outboundfeeds/rss/",
        "https://decrypt.co/feed",
    ],
    "economy": [
        "https://feeds.bloomberg.com/markets/news.rss",
        "https://www.economist.com/finance-and-economics/rss.xml",
        "https://feeds.reuters.com/reuters/businessNews",
    ],
    "it-tech": [
        "https://www.theverge.com/rss/index.xml",
        "https://techcrunch.com/feed/",
        "https://www.wired.com/feed/rss",
    ],
    "coffee": [
        "https://www.perfectdailygrind.com/feed/",
        "https://sprudge.com/feed",
    ],
    "travel": [
        "https://www.cntraveler.com/feed/rss",
        "https://www.travelandleisure.com/feeds/all",
    ],
    "health": [
        "https://www.healthline.com/rss/health-news",
        "https://www.webmd.com/rss/all-headlines.xml",
    ],
    "fitness": [
        "https://www.menshealth.com/rss/all.xml/",
        "https://www.womenshealthmag.com/rss/all.xml/",
    ],
    "parenting": [
        "https://www.parents.com/feed/",
        "https://www.fatherly.com/rss",
    ],
    "pets": [
        "https://www.akc.org/feed/",
        "https://www.petmd.com/rss/all",
    ],
    "food": [
        "https://www.bonappetit.com/feed/rss",
        "https://www.seriouseats.com/rss",
    ],
    "gaming": [
        "https://www.ign.com/rss/articles",
        "https://www.gamespot.com/feeds/mashup/",
        "https://kotaku.com/rss",
    ],
        "world-news": [
        "https://feeds.reuters.com/Reuters/worldNews",
        "https://feeds.bbci.co.uk/news/world/rss.xml",
        "https://rss.nytimes.com/services/xml/rss/nyt/World.xml",
        "https://www.aljazeera.com/xml/rss/all.xml",
        "https://www.theguardian.com/world/rss",
    ],
    "international-affairs": [
        "https://feeds.reuters.com/Reuters/worldNews",
        "https://feeds.bbci.co.uk/news/world/rss.xml",
        "https://foreignpolicy.com/feed/",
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

def fetch_rss_articles(feed_url: str, max_articles: int = 15) -> List[Dict]:
    """RSS 피드에서 기사 가져오기"""
    articles = []
    
    user_agents = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15",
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
                    
                    # 본문 추출
                    text = ""
                    for field in ["content", "summary", "description"]:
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
                    
                    # 이미지 추출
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


def expand_article_content(article: dict, topic: str) -> dict:
    """기사 내용 확장"""
    text = article.get("text", "") or article.get("description", "")
    title = article.get("title", "")
    
    if len(text) < 200:
        topic_name = topic.replace("-", " ").title()
        default_content = f"""
This article covers important developments in {topic_name}. 

{title}

{text}

The {topic_name} industry continues to evolve with new trends and innovations. 
This represents significant developments that professionals and enthusiasts should be aware of.
"""
        article["text"] = default_content
        
    return article


def generate_search_keywords(article: dict, topic: str = "") -> List[Tuple[str, str]]:
    """검색 키워드 생성"""
    keywords = []
    topic_key = topic.lower().replace(" ", "-")
    
    TOPIC_KW = {
        "music": [("헤드폰", "headphones"), ("스피커", "speaker")],
        "movie": [("포스터", "poster"), ("블루레이", "bluray")],
        "k-beauty": [("스킨케어", "skincare"), ("화장품", "cosmetics")],
        "fashion": [("의류", "clothing"), ("액세서리", "accessories")],
        "fitness": [("운동복", "workout"), ("헬스용품", "fitness gear")],
        "it-tech": [("스마트폰", "smartphone"), ("노트북", "laptop")],
        "blockchain": [("비트코인", "bitcoin"), ("암호화폐", "crypto")],
        "coffee": [("커피원두", "coffee beans"), ("커피머신", "coffee machine")],
        "economy": [("투자 책", "investing book"), ("재테크 책", "finance book")],
    }
    
    for key, kws in TOPIC_KW.items():
        if key in topic_key:
            keywords.extend(kws)
            break
    
    return keywords or [(topic.replace("-", " ").title(), topic.replace("-", " ").title())]


def enrich_with_behind_stories(articles: List[Dict], topic: str) -> List[Dict]:
    """기사에 Behind Stories 추가"""
    for article in articles:
        article = expand_article_content(article, topic)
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
