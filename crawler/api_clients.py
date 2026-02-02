# -*- coding: utf-8 -*-
"""
주제별 API 클라이언트 모음
"""
import os
import re
import json
import logging
import requests
from typing import List, Dict, Optional, Tuple
from urllib.parse import quote_plus

logger = logging.getLogger(__name__)

# BeautifulSoup은 선택적
try:
    from bs4 import BeautifulSoup
    BS4_AVAILABLE = True
except ImportError:
    BS4_AVAILABLE = False

# ========================================
# 공통 필터링 시스템
# ========================================

# 모든 주제에서 제외할 키워드 (범죄/폭력/선정성)
ALWAYS_SKIP_KEYWORDS = [
    "shooting", "murder", "crime", "arrest", "prison", "jail", "killed",
    "dead body", "died", "bomb", "terror", "rape", "assault",
]

# 정치/국제 관련 키워드 (일부 주제에서만 제외)
POLITICAL_KEYWORDS = [
    "trump", "biden", "president", "congress", "senate", "election",
    "vote", "politics", "government", "mayor", "governor", "republican",
    "democrat", "white house", "palestinian", "israeli", "gaza", 
    "ukraine", "russia", "nato", "military", "war",
]

# 정치 키워드를 허용하는 주제들
ALLOW_POLITICAL_TOPICS = [
    "economy", "finance", "world-news", "international", "politics",
    "blockchain", "crypto",  # 규제 뉴스 포함
]


def is_relevant_article(title: str, summary: str, topic_keywords: list, topic: str = "") -> bool:
    """
    기사가 주제와 관련 있는지 확인
    
    Args:
        title: 기사 제목
        summary: 기사 요약
        topic_keywords: 해당 주제의 키워드 리스트
        topic: 현재 주제 (정치 키워드 허용 여부 판단용)
    """
    text_lower = (title + " " + summary).lower()
    topic_lower = topic.lower() if topic else ""
    
    # 1. 항상 제외할 키워드 (범죄/폭력)
    if any(kw in text_lower for kw in ALWAYS_SKIP_KEYWORDS):
        return False
    
    # 2. 정치 키워드 체크 (일부 주제에서만)
    allow_political = any(t in topic_lower for t in ALLOW_POLITICAL_TOPICS)
    if not allow_political:
        if any(kw in text_lower for kw in POLITICAL_KEYWORDS):
            return False
    
    # 3. 주제 키워드 하나라도 ���어야 함 (키워드가 주어진 경우)
    if topic_keywords and not any(kw in text_lower for kw in topic_keywords):
        return False
    
    return True


# ========================================
# K-Beauty: Open Beauty Facts
# ========================================

class KBeautyClient:
    """K-Beauty 정보 클라이언트 - 트렌드 + 클래식 성분"""
    
    # 클래식/검증된 성분
    CLASSIC_INGREDIENTS = [
        "hyaluronic acid", "niacinamide", "retinol", "vitamin c",
        "centella asiatica", "salicylic acid", "glycolic acid",
        "ceramide", "peptide", "collagen", "aloe vera", "green tea"
    ]
    
    # 트렌디 K-뷰티
    TRENDING_KBEAUTY = [
        "glass skin", "skin barrier", "double cleansing", "7 skin method",
        "sheet mask", "essence", "ampoule", "sleeping mask", "sunscreen",
        "snail mucin", "propolis", "cica", "mugwort", "rice water",
        "skin cycling", "slugging", "korean skincare routine"
    ]
    
    # K-뷰티 브랜드
    KBEAUTY_BRANDS = [
        "sulwhasoo", "laneige", "innisfree", "etude", "missha",
        "cosrx", "some by mi", "beauty of joseon", "klairs", "torriden",
        "anua", "round lab", "isntree", "medicube", "skin1004"
    ]
    
    KEYWORDS = [
        "beauty", "skincare", "cosmetic", "makeup", "serum", "cream",
        "moisturizer", "cleanser", "toner", "mask", "sunscreen", "spf",
        "korean", "k-beauty", "glow", "hydrating", "anti-aging", "acne",
        "skin", "face", "lip", "eye", "foundation", "concealer"
    ] + CLASSIC_INGREDIENTS + TRENDING_KBEAUTY + KBEAUTY_BRANDS
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        })
    
    def search_products(self, query: str, limit: int = 10) -> List[Dict]:
        """Open Beauty Facts에서 제품 검색"""
        products = []
        try:
            url = f"https://world.openbeautyfacts.org/cgi/search.pl"
            params = {
                "search_terms": query,
                "search_simple": 1,
                "action": "process",
                "json": 1,
                "page_size": limit
            }
            resp = self.session.get(url, params=params, timeout=15)
            if resp.status_code == 200:
                data = resp.json()
                for product in data.get("products", [])[:limit]:
                    name = product.get("product_name", "").lower()
                    ingredients = product.get("ingredients_text", "").lower()
                    
                    # 클래식 성분인지 확인
                    is_classic = any(ing in ingredients for ing in self.CLASSIC_INGREDIENTS)
                    
                    products.append({
                        "name": product.get("product_name", ""),
                        "brand": product.get("brands", ""),
                        "categories": product.get("categories", ""),
                        "ingredients": product.get("ingredients_text", ""),
                        "image": product.get("image_url", ""),
                        "category": "classic" if is_classic else "trending",
                    })
            logger.info(f"K-Beauty: got {len(products)} products")
        except Exception as e:
            logger.debug(f"Open Beauty Facts failed: {e}")
        
        # 폴백: RSS
        if not products:
            products = self._get_kbeauty_rss(limit)
        
        return products
    
    def _get_kbeauty_rss(self, limit: int) -> List[Dict]:
        """K-Beauty RSS 폴백"""
        articles = []
        
        feeds = [
            "https://www.allure.com/feed/rss",
            "https://www.byrdie.com/rss",
            "https://theklog.co/feed/",
            "https://www.soompi.com/rss",
        ]
        
        try:
            import feedparser
            
            for feed_url in feeds:
                try:
                    feed = feedparser.parse(feed_url)
                    for entry in feed.entries[:6]:
                        title = entry.get("title", "").strip()
                        summary = entry.get("summary", "") or entry.get("description", "")
                        summary = re.sub(r'<[^>]+>', '', str(summary)).strip()
                        
                        if not is_relevant_article(title, summary, self.KEYWORDS, "k-beauty"):
                            continue
                        
                        text_lower = (title + " " + summary).lower()
                        is_classic = any(ing in text_lower for ing in self.CLASSIC_INGREDIENTS)
                        
                        articles.append({
                            "name": title,
                            "brand": "",
                            "summary": summary[:300],
                            "url": entry.get("link", ""),
                            "category": "classic" if is_classic else "trending",
                        })
                        
                        if len(articles) >= limit:
                            break
                except:
                    continue
                
                if len(articles) >= limit:
                    break
                    
        except Exception as e:
            logger.debug(f"K-Beauty RSS failed: {e}")
        
        logger.info(f"K-Beauty: got {len(articles)} articles from RSS")
        return articles[:limit]
    
    def extract_ingredients_info(self, ingredients_text: str) -> Dict:
        """성분 텍스트에서 주요 성분 분석"""
        key_ingredients = {
            "hyaluronic acid": {"ko": "히알루론산", "benefit": "보습, 수분 공급", "type": "classic"},
            "niacinamide": {"ko": "나이아신아마이드", "benefit": "미백, 모공 관리", "type": "classic"},
            "retinol": {"ko": "레티놀", "benefit": "주름 개선, 피부 재생", "type": "classic"},
            "vitamin c": {"ko": "비타민C", "benefit": "미백, 항산화", "type": "classic"},
            "centella asiatica": {"ko": "센텔라아시아티카", "benefit": "진정, 재생", "type": "trending"},
            "salicylic acid": {"ko": "살리실산", "benefit": "각질 제거, 모공 관리", "type": "classic"},
            "tea tree": {"ko": "티트리", "benefit": "항균, 진정", "type": "classic"},
            "snail mucin": {"ko": "달팽이 점액", "benefit": "재생, 보습", "type": "trending"},
            "ceramide": {"ko": "세라마이드", "benefit": "장벽 강화, 보습", "type": "classic"},
            "peptide": {"ko": "펩타이드", "benefit": "탄력, 주름 개선", "type": "classic"},
            "propolis": {"ko": "프로폴리스", "benefit": "진정, 영양 공급", "type": "trending"},
            "mugwort": {"ko": "쑥", "benefit": "진정, 트러블 케어", "type": "trending"},
            "rice": {"ko": "쌀", "benefit": "미백, 보습", "type": "trending"},
            "green tea": {"ko": "녹차", "benefit": "항산화, 진정", "type": "classic"},
        }
        
        found = []
        text_lower = ingredients_text.lower()
        for eng, info in key_ingredients.items():
            if eng in text_lower:
                found.append({
                    "name_en": eng,
                    "name_ko": info["ko"],
                    "benefit": info["benefit"],
                    "type": info["type"],
                })
        
        return {
            "key_ingredients": found,
            "total_count": len(ingredients_text.split(",")),
            "has_classic": any(f["type"] == "classic" for f in found),
            "has_trending": any(f["type"] == "trending" for f in found),
        }


# ========================================
# IT/Tech: Product Hunt + TechCrunch
# ========================================


class TechClient:
    """IT/Tech 정보 클라이언트 - 빅테크 + 트렌디"""
    
    # 트렌디 키워드
    TRENDING_KEYWORDS = [
        "ai", "artificial intelligence", "chatgpt", "openai", "gemini",
        "machine learning", "startup", "funding", "ipo", "acquisition",
        "metaverse", "vr", "ar", "quantum", "5g", "6g", "robotics",
        "autonomous", "electric vehicle", "ev", "fintech", "saas"
    ]
    
    # 빅테크 기업들
    BIG_TECH = [
        "apple", "google", "microsoft", "amazon", "meta", "facebook",
        "nvidia", "tesla", "samsung", "intel", "amd", "qualcomm",
        "oracle", "ibm", "cisco", "adobe", "salesforce", "netflix",
        "spotify", "uber", "airbnb", "openai", "anthropic"
    ]
    
    # 모든 키워드
    KEYWORDS = [
        "tech", "technology", "software", "hardware", "app", "device",
        "smartphone", "laptop", "computer", "gadget", "innovation",
        "programming", "developer", "code", "digital", "internet",
        "cloud", "data", "security", "privacy", "blockchain",
    ] + TRENDING_KEYWORDS + BIG_TECH
    
    def __init__(self):
        self.session = requests.Session()
        self.product_hunt_token = os.getenv("PRODUCT_HUNT_TOKEN", "")
    
    def get_product_hunt_trending(self, limit: int = 10) -> List[Dict]:
        """Product Hunt 트렌딩 + 빅테크 뉴스"""
        products = []
        
        # 1. Product Hunt API (트렌딩 스타트업)
        if self.product_hunt_token:
            try:
                headers = {
                    "Authorization": f"Bearer {self.product_hunt_token}",
                    "Content-Type": "application/json"
                }
                query = """
                query {
                    posts(first: %d) {
                        edges {
                            node {
                                name
                                tagline
                                votesCount
                                website
                                thumbnail { url }
                            }
                        }
                    }
                }
                """ % (limit // 2)
                
                resp = requests.post(
                    "https://api.producthunt.com/v2/api/graphql",
                    headers=headers,
                    json={"query": query},
                    timeout=15
                )
                if resp.status_code == 200:
                    data = resp.json()
                    for edge in data.get("data", {}).get("posts", {}).get("edges", []):
                        node = edge.get("node", {})
                        products.append({
                            "name": node.get("name", ""),
                            "tagline": node.get("tagline", ""),
                            "votes": node.get("votesCount", 0),
                            "website": node.get("website", ""),
                            "image": node.get("thumbnail", {}).get("url", ""),
                            "category": "trending_startup",
                        })
            except Exception as e:
                logger.debug(f"Product Hunt API failed: {e}")
        
        # 2. 빅테크 뉴스 RSS
        bigtech_articles = self._get_bigtech_news(limit // 2)
        products.extend(bigtech_articles)
        
        # 3. 일반 테크 뉴스 (폴백)
        if len(products) < limit:
            tech_articles = self._crawl_tech_rss(limit - len(products))
            products.extend(tech_articles)
        
        logger.info(f"Tech: got {len(products)} items (startups + bigtech)")
        return products[:limit]
    
    def _get_bigtech_news(self, limit: int) -> List[Dict]:
        """빅테크 기업 뉴스"""
        articles = []
        
        # 빅테크 전문 RSS
        feeds = [
            "https://9to5mac.com/feed/",  # Apple
            "https://9to5google.com/feed/",  # Google
            "https://www.windowscentral.com/rss",  # Microsoft
            "https://electrek.co/feed/",  # Tesla/EV
            "https://www.theverge.com/apple/rss/index.xml",
            "https://www.theverge.com/google/rss/index.xml",
        ]
        
        try:
            import feedparser
            
            for feed_url in feeds:
                try:
                    feed = feedparser.parse(feed_url)
                    for entry in feed.entries[:3]:
                        title = entry.get("title", "").strip()
                        summary = entry.get("summary", "") or entry.get("description", "")
                        summary = re.sub(r'<[^>]+>', '', str(summary)).strip()
                        
                        # 빅테크 관련인지 확인
                        text_lower = (title + " " + summary).lower()
                        is_bigtech = any(company in text_lower for company in self.BIG_TECH)
                        
                        if not is_bigtech:
                            continue
                        
                        articles.append({
                            "name": title,
                            "tagline": summary[:200],
                            "website": entry.get("link", ""),
                            "category": "bigtech",
                        })
                        
                        if len(articles) >= limit:
                            break
                except:
                    continue
                
                if len(articles) >= limit:
                    break
                    
        except Exception as e:
            logger.debug(f"BigTech RSS failed: {e}")
        
        return articles[:limit]
    
    def _crawl_tech_rss(self, limit: int) -> List[Dict]:
        """일반 테크 뉴스 RSS"""
        products = []
        
        feeds = [
            "https://techcrunch.com/feed/",
            "https://www.theverge.com/rss/index.xml",
            "https://www.wired.com/feed/rss",
            "https://arstechnica.com/feed/",
            "https://www.engadget.com/rss.xml",
        ]
        
        try:
            import feedparser
            
            for feed_url in feeds:
                try:
                    feed = feedparser.parse(feed_url)
                    for entry in feed.entries[:5]:
                        title = entry.get("title", "").strip()
                        summary = entry.get("summary", "") or entry.get("description", "")
                        summary = re.sub(r'<[^>]+>', '', str(summary)).strip()
                        
                        if not is_relevant_article(title, summary, self.KEYWORDS, "tech"):
                            continue
                        
                        products.append({
                            "name": title,
                            "tagline": summary[:200],
                            "website": entry.get("link", ""),
                            "category": "tech_news",
                        })
                        
                        if len(products) >= limit:
                            break
                except:
                    continue
                
                if len(products) >= limit:
                    break
                    
        except Exception as e:
            logger.debug(f"Tech RSS failed: {e}")
        
        return products[:limit]
    
    def extract_specs(self, text: str) -> Dict:
        """텍스트에서 스펙 정보 추출"""
        specs = {}
        
        price_match = re.search(r'\$[\d,]+(?:\.\d{2})?|\₩[\d,]+|[\d,]+원', text)
        if price_match:
            specs["price"] = price_match.group()
        
        storage_match = re.search(r'(\d+)\s*(GB|TB|MB)', text, re.I)
        if storage_match:
            specs["storage"] = f"{storage_match.group(1)} {storage_match.group(2)}"
        
        ram_match = re.search(r'(\d+)\s*GB\s*(RAM|memory)', text, re.I)
        if ram_match:
            specs["ram"] = f"{ram_match.group(1)} GB"
        
        screen_match = re.search(r'(\d+\.?\d*)\s*(inch|인치|")', text, re.I)
        if screen_match:
            specs["screen"] = f"{screen_match.group(1)} inch"
        
        # 빅테크 기업 언급
        text_lower = text.lower()
        mentioned_companies = [c for c in self.BIG_TECH if c in text_lower]
        if mentioned_companies:
            specs["companies"] = mentioned_companies
        
        return specs


# ========================================
# Blockchain: CoinGecko API
# ========================================


class BlockchainClient:
    """블록체인/암호화폐 정보 클라이언트 - 트렌딩 + 기초"""
    
    # 기초/메이저 코인
    MAJOR_COINS = [
        "bitcoin", "ethereum", "solana", "cardano", "polkadot",
        "chainlink", "avalanche", "polygon", "cosmos", "litecoin"
    ]
    
    # 블록체인 기초
    BLOCKCHAIN_BASICS = [
        "blockchain", "decentralized", "smart contract", "consensus",
        "proof of work", "proof of stake", "mining", "staking",
        "gas fee", "wallet", "private key", "public key"
    ]
    
    # 트렌딩
    TRENDING_CRYPTO = [
        "defi", "nft", "dao", "web3", "metaverse", "layer 2",
        "airdrop", "yield farming", "liquidity", "dex", "cefi",
        "memecoin", "altcoin", "bull run", "bear market"
    ]
    
    KEYWORDS = [
        "crypto", "cryptocurrency", "token", "coin", "exchange",
        "trading", "investment", "portfolio", "market cap", "volume"
    ] + MAJOR_COINS + BLOCKCHAIN_BASICS + TRENDING_CRYPTO
    
    def __init__(self):
        self.base_url = "https://api.coingecko.com/api/v3"
        self.session = requests.Session()
    
    def get_trending_coins(self, limit: int = 10) -> List[Dict]:
        """트렌딩 + 메이저 코인 정보"""
        coins = []
        
        try:
            # 1. 트렌딩 코인
            resp = self.session.get(f"{self.base_url}/search/trending", timeout=15)
            if resp.status_code == 200:
                data = resp.json()
                for item in data.get("coins", [])[:limit // 2]:
                    coin = item.get("item", {})
                    coins.append({
                        "name": coin.get("name", ""),
                        "symbol": coin.get("symbol", ""),
                        "market_cap_rank": coin.get("market_cap_rank", 0),
                        "price_btc": coin.get("price_btc", 0),
                        "thumb": coin.get("thumb", ""),
                        "category": "trending",
                    })
            
            # 2. 메이저 코인 (상위 시총)
            resp2 = self.session.get(
                f"{self.base_url}/coins/markets",
                params={"vs_currency": "usd", "order": "market_cap_desc", "per_page": limit // 2},
                timeout=15
            )
            if resp2.status_code == 200:
                for coin in resp2.json():
                    coins.append({
                        "name": coin.get("name", ""),
                        "symbol": coin.get("symbol", ""),
                        "market_cap_rank": coin.get("market_cap_rank", 0),
                        "current_price": coin.get("current_price", 0),
                        "price_change_24h": coin.get("price_change_percentage_24h", 0),
                        "thumb": coin.get("image", ""),
                        "category": "major",
                    })
                    
            logger.info(f"Blockchain: got {len(coins)} coins (trending + major)")
        except Exception as e:
            logger.debug(f"CoinGecko failed: {e}")
        
        return coins[:limit]
    
    def get_coin_details(self, coin_id: str) -> Dict:
        """코인 상세 정보"""
        try:
            resp = self.session.get(
                f"{self.base_url}/coins/{coin_id}",
                params={"localization": "false", "tickers": "false"},
                timeout=15
            )
            if resp.status_code == 200:
                data = resp.json()
                return {
                    "name": data.get("name", ""),
                    "symbol": data.get("symbol", ""),
                    "description": data.get("description", {}).get("en", "")[:500],
                    "current_price_usd": data.get("market_data", {}).get("current_price", {}).get("usd", 0),
                    "market_cap_usd": data.get("market_data", {}).get("market_cap", {}).get("usd", 0),
                    "price_change_24h": data.get("market_data", {}).get("price_change_percentage_24h", 0),
                    "price_change_7d": data.get("market_data", {}).get("price_change_percentage_7d", 0),
                    "image": data.get("image", {}).get("large", ""),
                    "homepage": data.get("links", {}).get("homepage", [""])[0],
                }
        except Exception as e:
            logger.debug(f"CoinGecko details failed: {e}")
        return {}
    
    def get_market_data(self) -> Dict:
        """전체 시장 데이터"""
        try:
            resp = self.session.get(f"{self.base_url}/global", timeout=15)
            if resp.status_code == 200:
                data = resp.json().get("data", {})
                return {
                    "total_market_cap_usd": data.get("total_market_cap", {}).get("usd", 0),
                    "total_volume_usd": data.get("total_volume", {}).get("usd", 0),
                    "btc_dominance": data.get("market_cap_percentage", {}).get("btc", 0),
                    "active_cryptocurrencies": data.get("active_cryptocurrencies", 0),
                }
        except Exception as e:
            logger.debug(f"CoinGecko global failed: {e}")
        return {}

# ========================================
# Book: Google Books API
# ========================================


class BookClient:
    # 클래식 문학/작가
    CLASSIC_LITERATURE = [
        "shakespeare", "hemingway", "fitzgerald", "orwell", "austen",
        "dickens", "tolstoy", "dostoevsky", "kafka", "joyce",
        "twain", "poe", "melville", "bronte", "woolf"
    ]
    
    # 트렌디
    TRENDING_BOOKS = [
        "bestseller", "new release", "book club", "debut novel",
        "literary fiction", "thriller", "romance", "fantasy",
        "self-help", "memoir", "audiobook", "kindle"
    ]
    
    KEYWORDS = [
        "book", "novel", "author", "reading", "literature", "fiction",
        "nonfiction", "publish", "writing", "story", "chapter",
        "library", "bookstore", "review", "genre", "prize", "award"
    ] + CLASSIC_LITERATURE + TRENDING_BOOKS
    
    def __init__(self):
        self.api_key = os.getenv("GOOGLE_BOOKS_API_KEY", "").strip()
        if not self.api_key:
            logger.warning("BookClient: GOOGLE_BOOKS_API_KEY not set!")
    
    def search_books(self, query: str = "", limit: int = 15) -> list:
        """Google Books API로 책 검색 - 실제 책만 필터링"""
        if not self.api_key:
            logger.error("BookClient: No API key")
            return []
        
        try:
            if not query:
                import random
                queries = [
                    "fiction bestseller 2024",
                    "nonfiction new release 2024",
                    "novel award winner",
                    "biography memoir 2024",
                    "self help popular",
                    "mystery thriller 2024",
                ]
                query = random.choice(queries)
            
            url = "https://www.googleapis.com/books/v1/volumes"
            params = {
                "q": query,
                "maxResults": min(limit, 40),
                "orderBy": "relevance",
                "printType": "books",
                "langRestrict": "en",
                "key": self.api_key,
            }
            
            logger.info(f"BookClient: Searching '{query}'")
            
            resp = requests.get(url, params=params, timeout=30)
            
            if resp.status_code != 200:
                logger.error(f"BookClient: API error {resp.status_code}")
                return []
            
            data = resp.json()
            items = data.get("items", [])
            
            logger.info(f"BookClient: Got {len(items)} items")
            
            books = []
            
            # 제외할 키워드 (잡지, 저널, 카탈로그 등)
            exclude_keywords = [
                "best sellers", "bestsellers", "bestseller list",
                "publishers weekly", "catalog", "catalogue",
                "journal", "magazine", "periodical", "annual report",
                "directory", "handbook of", "encyclopedia",
                "proceedings", "conference", "symposium",
                "bulletin", "newsletter", "gazette",
                "trade journal", "industry report",
            ]
            
            for item in items:
                vol = item.get("volumeInfo", {})
                
                title = vol.get("title", "")
                if not title:
                    continue
                
                title_lower = title.lower()
                
                # 제외 키워드 체크
                is_excluded = False
                for kw in exclude_keywords:
                    if kw in title_lower:
                        logger.debug(f"BookClient: Excluded '{title}' (contains '{kw}')")
                        is_excluded = True
                        break
                
                if is_excluded:
                    continue
                
                # 저자가 있어야 실제 책
                authors = vol.get("authors", [])
                if not authors:
                    logger.debug(f"BookClient: Excluded '{title}' (no authors)")
                    continue
                
                # 설명이 너무 짧으면 제외
                description = vol.get("description", "")
                if len(description) < 50:
                    logger.debug(f"BookClient: Excluded '{title}' (description too short)")
                    continue
                
                # 페이지 수 체크 (너무 짧으면 제외)
                page_count = vol.get("pageCount", 0)
                if page_count and page_count < 50:
                    logger.debug(f"BookClient: Excluded '{title}' (only {page_count} pages)")
                    continue
                
                books.append({
                    "id": item.get("id", ""),
                    "title": title,
                    "authors": authors,
                    "author": ", ".join(authors),
                    "publisher": vol.get("publisher", ""),
                    "published_date": vol.get("publishedDate", ""),
                    "year": vol.get("publishedDate", "")[:4] if vol.get("publishedDate") else "",
                    "description": description,
                    "page_count": page_count,
                    "categories": vol.get("categories", []),
                    "average_rating": vol.get("averageRating", 0),
                    "ratings_count": vol.get("ratingsCount", 0),
                    "image": vol.get("imageLinks", {}).get("thumbnail", ""),
                    "preview_link": vol.get("previewLink", ""),
                    "info_link": vol.get("infoLink", ""),
                    "url": vol.get("infoLink", "") or vol.get("previewLink", ""),
                })
            
            logger.info(f"BookClient: Filtered to {len(books)} real books")
            return books
            
        except Exception as e:
            logger.error(f"BookClient error: {e}")
            import traceback
            traceback.print_exc()
            return []
    
    def get_book_details(self, volume_id: str) -> Dict:
        """도서 상세 정보"""
        try:
            params = {}
            if self.api_key:
                params["key"] = self.api_key
            
            resp = self.session.get(
                f"https://www.googleapis.com/books/v1/volumes/{volume_id}",
                params=params,
                timeout=15
            )
            if resp.status_code == 200:
                data = resp.json()
                info = data.get("volumeInfo", {})
                return {
                    "title": info.get("title", ""),
                    "subtitle": info.get("subtitle", ""),
                    "authors": info.get("authors", []),
                    "publisher": info.get("publisher", ""),
                    "published_date": info.get("publishedDate", ""),
                    "description": info.get("description", ""),
                    "page_count": info.get("pageCount", 0),
                    "categories": info.get("categories", []),
                    "average_rating": info.get("averageRating", 0),
                    "language": info.get("language", ""),
                    "preview_link": info.get("previewLink", ""),
                    "image": info.get("imageLinks", {}).get("large", "") or info.get("imageLinks", {}).get("thumbnail", ""),
                }
        except Exception as e:
            logger.debug(f"Google Books details failed: {e}")
        return {}

# ========================================
# Gaming: RAWG API
# ========================================


class GamingClient:
    """게임 정보 클라이언트 - 신작 + 명작"""
    
    # 레전��/명작 게임
    LEGENDARY_GAMES = [
        "zelda", "mario", "grand theft auto", "gta", "final fantasy",
        "the witcher", "dark souls", "elden ring", "god of war",
        "red dead redemption", "minecraft", "world of warcraft",
        "league of legends", "counter-strike", "half-life", "portal"
    ]
    
    # 트렌디
    TRENDING_GAMING = [
        "esports", "streaming", "twitch", "speedrun", "early access",
        "battle royale", "live service", "season pass", "dlc",
        "indie game", "game pass", "playstation plus"
    ]
    
    KEYWORDS = [
        "game", "gaming", "video game", "playstation", "xbox", "nintendo",
        "pc gaming", "steam", "multiplayer", "rpg", "fps", "mmorpg",
        "console", "gamer", "review", "release", "launch", "update"
    ] + LEGENDARY_GAMES + TRENDING_GAMING
    
    def __init__(self):
        self.api_key = os.getenv("RAWG_API_KEY", "")
        self.base_url = "https://api.rawg.io/api"
        self.session = requests.Session()
    
    def get_trending_games(self, limit: int = 10) -> List[Dict]:
        """트렌딩 + 명작 게임"""
        games = []
        
        try:
            # 1. 최신 인기작
            params_new = {
                "page_size": limit // 2,
                "ordering": "-added",
            }
            if self.api_key:
                params_new["key"] = self.api_key
            
            resp = self.session.get(f"{self.base_url}/games", params=params_new, timeout=15)
            if resp.status_code == 200:
                data = resp.json()
                for game in data.get("results", []):
                    games.append(self._parse_game(game, "trending"))
            
            # 2. 높은 평점 (명작)
            params_classic = {
                "page_size": limit // 2,
                "ordering": "-metacritic",
                "metacritic": "90,100",
            }
            if self.api_key:
                params_classic["key"] = self.api_key
            
            resp2 = self.session.get(f"{self.base_url}/games", params=params_classic, timeout=15)
            if resp2.status_code == 200:
                data2 = resp2.json()
                for game in data2.get("results", []):
                    games.append(self._parse_game(game, "classic"))
                    
        except Exception as e:
            logger.debug(f"RAWG API failed: {e}")
        
        # 폴백: RSS
        if not games:
            games = self._get_gaming_rss(limit)
        
        logger.info(f"Gaming: got {len(games)} games (trending + classic)")
        return games[:limit]
    
    def _parse_game(self, game: dict, category: str) -> Dict:
        """게임 데이터 파싱"""
        return {
            "name": game.get("name", ""),
            "released": game.get("released", ""),
            "rating": game.get("rating", 0),
            "ratings_count": game.get("ratings_count", 0),
            "metacritic": game.get("metacritic", 0),
            "playtime": game.get("playtime", 0),
            "platforms": [p.get("platform", {}).get("name", "") for p in game.get("platforms", [])],
            "genres": [g.get("name", "") for g in game.get("genres", [])],
            "image": game.get("background_image", ""),
            "category": category,
        }
    
    def _get_gaming_rss(self, limit: int) -> List[Dict]:
        """게임 뉴스 RSS"""
        games = []
        
        feeds = [
            "https://www.ign.com/rss/articles/feed",
            "https://www.gamespot.com/feeds/mashup/",
            "https://kotaku.com/rss",
            "https://www.polygon.com/rss/index.xml",
        ]
        
        try:
            import feedparser
            
            for feed_url in feeds:
                try:
                    feed = feedparser.parse(feed_url)
                    for entry in feed.entries[:5]:
                        title = entry.get("title", "").strip()
                        summary = entry.get("summary", "") or entry.get("description", "")
                        summary = re.sub(r'<[^>]+>', '', str(summary)).strip()
                        
                        if not is_relevant_article(title, summary, self.KEYWORDS, "gaming"):
                            continue
                        
                        # 명작 언급 체크
                        text_lower = (title + " " + summary).lower()
                        is_legendary = any(game in text_lower for game in self.LEGENDARY_GAMES)
                        
                        games.append({
                            "name": title,
                            "summary": summary[:300],
                            "url": entry.get("link", ""),
                            "category": "classic" if is_legendary else "trending",
                        })
                        
                        if len(games) >= limit:
                            break
                except:
                    continue
                
                if len(games) >= limit:
                    break
                    
        except Exception as e:
            logger.debug(f"Gaming RSS failed: {e}")
        
        return games[:limit]
    
    def get_game_details(self, game_id: int) -> Dict:
        """게임 상세 정보"""
        try:
            params = {}
            if self.api_key:
                params["key"] = self.api_key
            
            resp = self.session.get(f"{self.base_url}/games/{game_id}", params=params, timeout=15)
            if resp.status_code == 200:
                data = resp.json()
                return {
                    "name": data.get("name", ""),
                    "description": re.sub(r'<[^>]+>', '', data.get("description", ""))[:1000],
                    "released": data.get("released", ""),
                    "rating": data.get("rating", 0),
                    "metacritic": data.get("metacritic", 0),
                    "playtime": data.get("playtime", 0),
                    "platforms": [p.get("platform", {}).get("name", "") for p in data.get("platforms", [])],
                    "genres": [g.get("name", "") for g in data.get("genres", [])],
                    "developers": [d.get("name", "") for d in data.get("developers", [])],
                    "publishers": [p.get("name", "") for p in data.get("publishers", [])],
                    "esrb_rating": data.get("esrb_rating", {}).get("name", ""),
                    "website": data.get("website", ""),
                    "image": data.get("background_image", ""),
                }
        except Exception as e:
            logger.debug(f"RAWG details failed: {e}")
        return {}

# ========================================
# Food/Recipe: Spoonacular API
# ========================================


class FoodClient:
    """음식/레시피 정보 클라이언트 - 트렌디 + 클래식"""
    
    # 클래식 요리
    CLASSIC_DISHES = [
        "pasta", "risotto", "steak", "roast chicken", "beef bourguignon",
        "lasagna", "ramen", "sushi", "pizza", "croissant", "souffle",
        "coq au vin", "paella", "dim sum", "curry", "tacos"
    ]
    
    # 트렌디 푸드
    TRENDING_FOOD = [
        "air fryer", "meal prep", "one pot", "instant pot", "sheet pan",
        "plant-based", "vegan", "keto", "low carb", "gluten free",
        "fermented", "sourdough", "kombucha", "matcha", "acai bowl"
    ]
    
    KEYWORDS = [
        "recipe", "cook", "food", "ingredient", "meal", "dish", "cuisine",
        "restaurant", "chef", "bake", "grill", "kitchen", "dinner",
        "lunch", "breakfast", "dessert", "appetizer", "sauce",
        "vegetable", "meat", "fish", "chicken", "salad", "soup",
        "flavor", "taste", "delicious", "homemade", "organic"
    ] + CLASSIC_DISHES + TRENDING_FOOD
    
    def __init__(self):
        self.api_key = os.getenv("SPOONACULAR_API_KEY", "")
        self.base_url = "https://api.spoonacular.com"
        self.session = requests.Session()
    
    def search_recipes(self, query: str, limit: int = 10) -> List[Dict]:
        """레시피 검색 - 트렌디 + 클래식"""
        recipes = []
        
        if self.api_key:
            try:
                params = {
                    "apiKey": self.api_key,
                    "query": query,
                    "number": limit,
                    "addRecipeInformation": True,
                }
                resp = self.session.get(f"{self.base_url}/recipes/complexSearch", params=params, timeout=15)
                if resp.status_code == 200:
                    data = resp.json()
                    for recipe in data.get("results", [])[:limit]:
                        title = recipe.get("title", "").lower()
                        is_classic = any(dish in title for dish in self.CLASSIC_DISHES)
                        
                        recipes.append({
                            "id": recipe.get("id"),
                            "title": recipe.get("title", ""),
                            "image": recipe.get("image", ""),
                            "ready_in_minutes": recipe.get("readyInMinutes", 0),
                            "servings": recipe.get("servings", 0),
                            "source_url": recipe.get("sourceUrl", ""),
                            "summary": re.sub(r'<[^>]+>', '', recipe.get("summary", ""))[:300],
                            "category": "classic" if is_classic else "trending",
                        })
                    logger.info(f"Food: got {len(recipes)} recipes from API")
                    return recipes
            except Exception as e:
                logger.debug(f"Spoonacular search failed: {e}")
        
        return self._get_food_rss(limit)
    
    def _get_food_rss(self, limit: int) -> List[Dict]:
        """음식 RSS 폴백"""
        recipes = []
        
        feeds = [
            # 트렌디
            "https://www.bonappetit.com/feed/rss",
            "https://www.eater.com/rss/index.xml",
            # 클래식
            "https://www.seriouseats.com/rss",
            "https://www.epicurious.com/feed/rss",
        ]
        
        try:
            import feedparser
            
            for feed_url in feeds:
                try:
                    feed = feedparser.parse(feed_url)
                    for entry in feed.entries[:6]:
                        title = entry.get("title", "").strip()
                        summary = entry.get("summary", "") or entry.get("description", "")
                        summary = re.sub(r'<[^>]+>', '', str(summary)).strip()
                        
                        if not is_relevant_article(title, summary, self.KEYWORDS, "food"):
                            continue
                        
                        text_lower = (title + " " + summary).lower()
                        is_classic = any(dish in text_lower for dish in self.CLASSIC_DISHES)
                        
                        recipes.append({
                            "title": title,
                            "summary": summary[:300],
                            "source_url": entry.get("link", ""),
                            "category": "classic" if is_classic else "trending",
                        })
                        
                        if len(recipes) >= limit:
                            break
                except:
                    continue
                
                if len(recipes) >= limit:
                    break
                    
        except Exception as e:
            logger.warning(f"Food RSS error: {e}")
        
        logger.info(f"Food: got {len(recipes)} relevant articles from RSS")
        return recipes[:limit]
    
    def get_recipe_details(self, recipe_id: int) -> Dict:
        """레시피 상세 정보"""
        if not self.api_key:
            return {}
        
        try:
            params = {"apiKey": self.api_key}
            resp = self.session.get(f"{self.base_url}/recipes/{recipe_id}/information", params=params, timeout=15)
            if resp.status_code == 200:
                data = resp.json()
                return {
                    "title": data.get("title", ""),
                    "image": data.get("image", ""),
                    "ready_in_minutes": data.get("readyInMinutes", 0),
                    "servings": data.get("servings", 0),
                    "source_url": data.get("sourceUrl", ""),
                    "summary": re.sub(r'<[^>]+>', '', data.get("summary", "")),
                    "instructions": re.sub(r'<[^>]+>', '', data.get("instructions", "")),
                    "ingredients": [i.get("original", "") for i in data.get("extendedIngredients", [])],
                    "diets": data.get("diets", []),
                    "cuisines": data.get("cuisines", []),
                }
        except Exception as e:
            logger.debug(f"Spoonacular details failed: {e}")
        return {}


# ========================================
# Fitness: ExerciseDB API
# ========================================

class FitnessClient:
    """피트니스 정보 클라이언트"""
    
    KEYWORDS = [
        "workout", "exercise", "fitness", "gym", "training", "muscle",
        "cardio", "strength", "yoga", "running", "weight", "protein",
        "squat", "deadlift", "bench", "pushup", "pullup", "plank",
        "crossfit", "hiit", "stretch", "recovery", "bodybuilding",
        "marathon", "cycling", "swimming", "pilates", "endurance"
    ]
    
    def __init__(self):
        self.api_key = os.getenv("RAPIDAPI_KEY", "")
        self.session = requests.Session()
    
    def get_exercises(self, body_part: str = "", limit: int = 10) -> List[Dict]:
        """운동 정보"""
        exercises = []
        
        if self.api_key:
            try:
                headers = {
                    "X-RapidAPI-Key": self.api_key,
                    "X-RapidAPI-Host": "exercisedb.p.rapidapi.com"
                }
                url = f"https://exercisedb.p.rapidapi.com/exercises"
                if body_part:
                    url = f"https://exercisedb.p.rapidapi.com/exercises/bodyPart/{body_part}"
                
                resp = self.session.get(url, headers=headers, timeout=15)
                if resp.status_code == 200:
                    data = resp.json()
                    for ex in data[:limit]:
                        exercises.append({
                            "name": ex.get("name", ""),
                            "body_part": ex.get("bodyPart", ""),
                            "equipment": ex.get("equipment", ""),
                            "target": ex.get("target", ""),
                            "gif_url": ex.get("gifUrl", ""),
                        })
                    logger.info(f"Fitness: got {len(exercises)} exercises from API")
                    return exercises
            except Exception as e:
                logger.debug(f"ExerciseDB failed: {e}")
        
        return self._get_fitness_rss(limit) or self._get_basic_exercises()
    
    def _get_fitness_rss(self, limit: int) -> List[Dict]:
        """피트니스 RSS"""
        articles = []
        
        feeds = [
            "https://www.menshealth.com/rss/all.xml",
            "https://www.womenshealthmag.com/rss/all.xml",
            "https://www.runnersworld.com/rss/all.xml",
        ]
        
        try:
            import feedparser
            
            for feed_url in feeds:
                try:
                    feed = feedparser.parse(feed_url)
                    for entry in feed.entries[:8]:
                        title = entry.get("title", "").strip()
                        summary = entry.get("summary", "") or entry.get("description", "")
                        summary = re.sub(r'<[^>]+>', '', str(summary)).strip()
                        
                        if not is_relevant_article(title, summary, self.KEYWORDS, "fitness"):
                            continue
                        
                        articles.append({
                            "name": title,
                            "body_part": "general",
                            "equipment": "various",
                            "target": "fitness",
                            "summary": summary[:300],
                            "url": entry.get("link", ""),
                        })
                        
                        if len(articles) >= limit:
                            break
                except:
                    continue
                
                if len(articles) >= limit:
                    break
                    
        except Exception as e:
            logger.warning(f"Fitness RSS error: {e}")
        
        logger.info(f"Fitness: got {len(articles)} relevant articles")
        return articles[:limit]
    
    def _get_basic_exercises(self) -> List[Dict]:
        """기본 운동 정보"""
        return [
            {"name": "Push-ups", "body_part": "chest", "equipment": "body weight", "target": "pectorals"},
            {"name": "Squats", "body_part": "upper legs", "equipment": "body weight", "target": "quads"},
            {"name": "Plank", "body_part": "waist", "equipment": "body weight", "target": "abs"},
            {"name": "Lunges", "body_part": "upper legs", "equipment": "body weight", "target": "glutes"},
            {"name": "Burpees", "body_part": "full body", "equipment": "body weight", "target": "cardiovascular"},
        ]


# ========================================
# Travel
# ========================================

class TravelClient:
    """여행 정보 클라이언트 - 절경 + 트렌디"""
    
    # 세계 절경/명소
    ICONIC_DESTINATIONS = [
        "grand canyon", "machu picchu", "great wall", "taj mahal",
        "eiffel tower", "colosseum", "petra", "christ the redeemer",
        "santorini", "maldives", "bora bora", "northern lights", "aurora",
        "great barrier reef", "victoria falls", "mount fuji", "angkor wat",
        "swiss alps", "patagonia", "iceland", "new zealand", "norway fjords"
    ]
    
    # 트렌디 여행
    TRENDING_TRAVEL = [
        "hidden gem", "off the beaten path", "instagram", "photogenic",
        "sustainable travel", "eco tourism", "digital nomad", "workation",
        "solo travel", "budget travel", "luxury travel", "boutique hotel"
    ]
    
    KEYWORDS = [
        "travel", "destination", "trip", "vacation", "hotel", "flight",
        "tourism", "adventure", "explore", "beach", "mountain", "city",
        "resort", "tour", "journey", "backpack", "cruise", "island",
        "passport", "airport", "booking", "itinerary", "sightseeing",
        "landmark", "culture", "local", "guide", "attraction",
        "unesco", "world heritage", "national park", "scenic"
    ] + ICONIC_DESTINATIONS + TRENDING_TRAVEL
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        })
    
    def search_destinations(self, query: str, limit: int = 10) -> List[Dict]:
        """목적지 검색 - 절경 + 트렌디"""
        destinations = []
        
        feeds = [
            # 트렌디
            "https://www.lonelyplanet.com/news/feed",
            "https://www.travelandleisure.com/feeds/all",
            "https://www.cntraveler.com/feed/rss",
            # 내셔널지오그래픽 (절경)
            "https://www.nationalgeographic.com/travel/feed",
            # BBC Travel
            "https://feeds.bbci.co.uk/travel/rss.xml",
        ]
        
        try:
            import feedparser
            
            for feed_url in feeds:
                try:
                    feed = feedparser.parse(feed_url)
                    for entry in feed.entries[:6]:
                        title = entry.get("title", "").strip()
                        summary = entry.get("summary", "") or entry.get("description", "")
                        summary = re.sub(r'<[^>]+>', '', str(summary)).strip()
                        
                        if not is_relevant_article(title, summary, self.KEYWORDS, "travel"):
                            continue
                        
                        # 절경인지 트렌디인지 분류
                        text_lower = (title + " " + summary).lower()
                        is_iconic = any(dest in text_lower for dest in self.ICONIC_DESTINATIONS)
                        
                        destinations.append({
                            "title": title,
                            "description": summary[:500],
                            "url": entry.get("link", ""),
                            "published": entry.get("published", ""),
                            "category": "iconic" if is_iconic else "trending",
                        })
                        
                        if len(destinations) >= limit:
                            break
                except:
                    continue
                
                if len(destinations) >= limit:
                    break
                    
        except Exception as e:
            logger.warning(f"Travel RSS error: {e}")
        
        logger.info(f"Travel: got {len(destinations)} relevant articles")
        return destinations[:limit]
    
    def extract_travel_info(self, text: str) -> Dict:
        """텍스트에서 여행 정보 추출"""
        info = {"destinations": [], "type": "", "price": "", "duration": ""}
        
        text_lower = text.lower()
        
        # 절경 언급 체크
        for dest in self.ICONIC_DESTINATIONS:
            if dest in text_lower:
                info["destinations"].append(dest.title())
        
        # 가격
        price_match = re.search(r'\$[\d,]+|\€[\d,]+|[\d,]+원', text)
        if price_match:
            info["price"] = price_match.group()
        
        # 기간
        duration_match = re.search(r'(\d+)\s*(day|night|일|박)', text, re.I)
        if duration_match:
            info["duration"] = f"{duration_match.group(1)} {duration_match.group(2)}"
        
        # 시즌
        seasons = ["spring", "summer", "fall", "autumn", "winter"]
        for season in seasons:
            if season in text_lower:
                info["season"] = season
                break
        
        return info

# ========================================
# Health: PubMed + RSS
# ========================================


class HealthClient:
    """건강 정보 클라이언트 - 트렌드 + 기본상식"""
    
    # 기본 건강상식
    HEALTH_BASICS = [
        "sleep", "water", "hydration", "exercise", "nutrition", "vitamin",
        "immune", "heart health", "blood pressure", "cholesterol",
        "posture", "stretching", "walking", "breathing", "meditation"
    ]
    
    # 트렌디 건강
    TRENDING_HEALTH = [
        "intermittent fasting", "keto", "gut health", "microbiome",
        "mental health", "mindfulness", "stress relief", "burnout",
        "longevity", "biohacking", "wearable", "health tech",
        "plant-based", "vegan", "organic", "superfood"
    ]
    
    KEYWORDS = [
        "health", "wellness", "nutrition", "diet", "fitness", "medical",
        "doctor", "hospital", "disease", "treatment", "symptom", "medicine",
        "healthy", "weight", "skin", "bone", "diabetes", "prevention",
        "therapy", "recovery", "supplement"
    ] + HEALTH_BASICS + TRENDING_HEALTH
    
    def __init__(self):
        self.session = requests.Session()
    
    def search_pubmed(self, query: str, limit: int = 5) -> List[Dict]:
        """PubMed 연구 검색"""
        articles = []
        try:
            search_url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
            params = {
                "db": "pubmed",
                "term": query,
                "retmax": limit,
                "retmode": "json"
            }
            resp = self.session.get(search_url, params=params, timeout=15)
            if resp.status_code == 200:
                ids = resp.json().get("esearchresult", {}).get("idlist", [])
                
                if ids:
                    fetch_url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"
                    fetch_params = {
                        "db": "pubmed",
                        "id": ",".join(ids),
                        "retmode": "json"
                    }
                    fetch_resp = self.session.get(fetch_url, params=fetch_params, timeout=15)
                    if fetch_resp.status_code == 200:
                        result = fetch_resp.json().get("result", {})
                        for pmid in ids:
                            if pmid in result:
                                article = result[pmid]
                                articles.append({
                                    "pmid": pmid,
                                    "title": article.get("title", ""),
                                    "authors": article.get("authors", [])[:3],
                                    "source": article.get("source", ""),
                                    "pubdate": article.get("pubdate", ""),
                                })
        except Exception as e:
            logger.debug(f"PubMed search failed: {e}")
        return articles
    
    def get_health_rss(self, limit: int = 10) -> List[Dict]:
        """건강 뉴스 RSS - 트렌드 + 기본상식"""
        articles = []
        
        feeds = [
            # 트렌디
            "https://www.healthline.com/rss/health-news",
            "https://www.medicalnewstoday.com/newsfeeds/rss/all",
            # 기본상식
            "https://www.health.harvard.edu/feed",
            "https://www.mayoclinic.org/rss/all-health-information-topics",
            # WebMD
            "https://www.webmd.com/rss/rss.aspx",
        ]
        
        try:
            import feedparser
            
            for feed_url in feeds:
                try:
                    feed = feedparser.parse(feed_url)
                    for entry in feed.entries[:6]:
                        title = entry.get("title", "").strip()
                        summary = entry.get("summary", "") or entry.get("description", "")
                        summary = re.sub(r'<[^>]+>', '', str(summary)).strip()
                        
                        if not is_relevant_article(title, summary, self.KEYWORDS, "health"):
                            continue
                        
                        # 기본상식인지 트렌디인지 분류
                        text_lower = (title + " " + summary).lower()
                        is_basic = any(basic in text_lower for basic in self.HEALTH_BASICS)
                        
                        articles.append({
                            "title": title,
                            "summary": summary[:500],
                            "url": entry.get("link", ""),
                            "published": entry.get("published", ""),
                            "category": "basics" if is_basic else "trending",
                        })
                        
                        if len(articles) >= limit:
                            break
                except:
                    continue
                
                if len(articles) >= limit:
                    break
                    
        except Exception as e:
            logger.warning(f"Health RSS error: {e}")
        
        logger.info(f"Health: got {len(articles)} relevant articles")
        return articles[:limit]


# ========================================
# Pets: PetFinder + RSS
# ========================================


class PetsClient:
    """반려동물 정보 클라이언트 - 품종 클래식 + 트렌디 케어"""
    
    # 인기 품종 (클래식)
    POPULAR_BREEDS = [
        "labrador", "golden retriever", "german shepherd", "bulldog",
        "poodle", "beagle", "rottweiler", "dachshund", "corgi", "shiba",
        "persian", "maine coon", "ragdoll", "british shorthair", "siamese"
    ]
    
    # 기본 케어 (클래식)
    CLASSIC_CARE = [
        "vaccination", "neutering", "spaying", "dental care", "grooming",
        "nutrition", "exercise", "training", "socialization", "health check"
    ]
    
    # 트렌디 펫 케어
    TRENDING_PET = [
        "raw diet", "grain free", "organic pet food", "pet insurance",
        "pet tech", "gps tracker", "smart feeder", "pet camera",
        "dog cafe", "cat cafe", "pet friendly", "pet travel",
        "separation anxiety", "enrichment", "mental stimulation"
    ]
    
    KEYWORDS = [
        "dog", "cat", "pet", "puppy", "kitten", "animal", "breed",
        "veterinary", "vet", "adoption", "shelter", "rescue",
        "leash", "collar", "food", "treat", "toy", "behavior", "walking"
    ] + POPULAR_BREEDS + CLASSIC_CARE + TRENDING_PET
    
    def __init__(self):
        self.session = requests.Session()
        self.petfinder_key = os.getenv("PETFINDER_API_KEY", "")
        self.petfinder_secret = os.getenv("PETFINDER_API_SECRET", "")
        self._access_token = None
    
    def _get_token(self):
        """PetFinder OAuth 토큰"""
        if self._access_token:
            return self._access_token
        
        if not (self.petfinder_key and self.petfinder_secret):
            return None
        
        try:
            resp = self.session.post(
                "https://api.petfinder.com/v2/oauth2/token",
                data={
                    "grant_type": "client_credentials",
                    "client_id": self.petfinder_key,
                    "client_secret": self.petfinder_secret,
                },
                timeout=15
            )
            if resp.status_code == 200:
                self._access_token = resp.json().get("access_token")
                return self._access_token
        except:
            pass
        return None
    
    def get_pet_breeds(self, animal_type: str = "dog", limit: int = 10) -> List[Dict]:
        """품종 정보 - 인기 + 희귀"""
        breeds = []
        token = self._get_token()
        
        if token:
            try:
                headers = {"Authorization": f"Bearer {token}"}
                resp = self.session.get(
                    f"https://api.petfinder.com/v2/types/{animal_type}/breeds",
                    headers=headers,
                    timeout=15
                )
                if resp.status_code == 200:
                    for breed in resp.json().get("breeds", [])[:limit]:
                        name = breed.get("name", "").lower()
                        is_popular = any(pop in name for pop in self.POPULAR_BREEDS)
                        breeds.append({
                            "name": breed.get("name", ""),
                            "category": "classic" if is_popular else "rare",
                        })
                    return breeds
            except:
                pass
        
        return self._get_basic_breeds(animal_type)
    
    def _get_basic_breeds(self, animal_type: str) -> List[Dict]:
        """기본 품종 정보"""
        if animal_type == "dog":
            return [
                {"name": "Labrador Retriever", "size": "Large", "temperament": "Friendly, Active", "category": "classic"},
                {"name": "German Shepherd", "size": "Large", "temperament": "Loyal, Confident", "category": "classic"},
                {"name": "Golden Retriever", "size": "Large", "temperament": "Friendly, Reliable", "category": "classic"},
                {"name": "French Bulldog", "size": "Small", "temperament": "Playful, Adaptable", "category": "trending"},
                {"name": "Poodle", "size": "Various", "temperament": "Intelligent, Active", "category": "classic"},
                {"name": "Corgi", "size": "Small", "temperament": "Playful, Smart", "category": "trending"},
                {"name": "Shiba Inu", "size": "Medium", "temperament": "Alert, Confident", "category": "trending"},
            ]
        else:
            return [
                {"name": "Persian", "temperament": "Gentle, Quiet", "category": "classic"},
                {"name": "Maine Coon", "temperament": "Friendly, Playful", "category": "classic"},
                {"name": "Ragdoll", "temperament": "Docile, Affectionate", "category": "classic"},
                {"name": "British Shorthair", "temperament": "Calm, Easy-going", "category": "classic"},
                {"name": "Siamese", "temperament": "Social, Vocal", "category": "classic"},
                {"name": "Scottish Fold", "temperament": "Sweet, Calm", "category": "trending"},
                {"name": "Bengal", "temperament": "Active, Playful", "category": "trending"},
            ]
    
    def get_pet_care_rss(self, limit: int = 10) -> List[Dict]:
        """반려동물 케어 RSS - 클래식 + 트렌디"""
        articles = []
        
        feeds = [
            # 클래식/전문
            "https://www.akc.org/feed/",
            "https://www.petmd.com/rss/all",
            # 트렌디/라이프스타일
            "https://www.catster.com/feed/",
            "https://www.dogster.com/feed/",
            "https://www.rover.com/blog/feed/",
        ]
        
        try:
            import feedparser
            
            for feed_url in feeds:
                try:
                    feed = feedparser.parse(feed_url)
                    for entry in feed.entries[:6]:
                        title = entry.get("title", "").strip()
                        summary = entry.get("summary", "") or entry.get("description", "")
                        summary = re.sub(r'<[^>]+>', '', str(summary)).strip()
                        
                        if not is_relevant_article(title, summary, self.KEYWORDS, "pets"):
                            continue
                        
                        text_lower = (title + " " + summary).lower()
                        is_classic = any(care in text_lower for care in self.CLASSIC_CARE)
                        is_breed = any(breed in text_lower for breed in self.POPULAR_BREEDS)
                        
                        articles.append({
                            "title": title,
                            "summary": summary[:300],
                            "url": entry.get("link", ""),
                            "category": "classic" if (is_classic or is_breed) else "trending",
                        })
                        
                        if len(articles) >= limit:
                            break
                except:
                    continue
                
                if len(articles) >= limit:
                    break
                    
        except Exception as e:
            logger.warning(f"Pets RSS error: {e}")
        
        logger.info(f"Pets: got {len(articles)} relevant articles")
        return articles[:limit]
    
    def extract_pet_info(self, text: str) -> Dict:
        """텍스트에서 펫 정보 추출"""
        info = {"breeds": [], "care_topics": [], "category": ""}
        
        text_lower = text.lower()
        
        # 품종 체크
        for breed in self.POPULAR_BREEDS:
            if breed in text_lower:
                info["breeds"].append(breed.title())
                info["category"] = "classic"
        
        # 케어 토픽 체크
        for care in self.CLASSIC_CARE:
            if care in text_lower:
                info["care_topics"].append(care)
                if not info["category"]:
                    info["category"] = "classic"
        
        for trend in self.TRENDING_PET:
            if trend in text_lower:
                info["care_topics"].append(trend)
                info["category"] = "trending"
        
        return info


# ========================================
# Economy/Finance + World News
# ========================================


class EconomyClient:
    """경제/금융/국제정세 정보 클라이언트 - 시장동향 + 경제상식"""
    
    # 경제 기초/상식
    ECONOMY_BASICS = [
        "interest rate", "inflation", "gdp", "unemployment", "federal reserve",
        "central bank", "bond", "treasury", "fiscal policy", "monetary policy",
        "supply demand", "recession", "bull market", "bear market", "diversification"
    ]
    
    # 트렌디/핫이슈
    TRENDING_ECONOMY = [
        "earnings", "ipo", "acquisition", "merger", "layoffs", "hiring",
        "crypto", "bitcoin", "ai stocks", "tech stocks", "real estate",
        "housing market", "oil price", "gold", "commodity"
    ]
    
    # 빅플레이어
    BIG_PLAYERS = [
        "warren buffett", "elon musk", "jpmorgan", "goldman sachs",
        "blackrock", "vanguard", "berkshire", "fed", "ecb", "imf"
    ]
    
    KEYWORDS = [
        "economy", "finance", "stock", "market", "invest", "trading",
        "business", "money", "bank", "dividend", "profit", "revenue",
        "growth", "index", "nasdaq", "dow", "s&p", "forex", "currency",
        "geopolitics", "trade war", "tariff", "sanction", "treaty",
        "summit", "diplomacy", "international", "global", "world"
    ] + ECONOMY_BASICS + TRENDING_ECONOMY + BIG_PLAYERS
    
    def __init__(self):
        self.alpha_vantage_key = os.getenv("ALPHA_VANTAGE_API_KEY", "")
        self.session = requests.Session()
    
    def get_market_overview(self) -> Dict:
        """시장 개요"""
        overview = {}
        
        if self.alpha_vantage_key:
            try:
                resp = self.session.get(
                    "https://www.alphavantage.co/query",
                    params={
                        "function": "GLOBAL_QUOTE",
                        "symbol": "SPY",
                        "apikey": self.alpha_vantage_key
                    },
                    timeout=15
                )
                if resp.status_code == 200:
                    quote = resp.json().get("Global Quote", {})
                    overview["sp500"] = {
                        "price": quote.get("05. price", ""),
                        "change": quote.get("09. change", ""),
                        "change_percent": quote.get("10. change percent", ""),
                    }
            except:
                pass
        
        return overview
    
    def get_crypto_prices(self, symbols: List[str] = None) -> List[Dict]:
        """암호화폐 가격"""
        if not symbols:
            symbols = ["bitcoin", "ethereum", "solana"]
        
        prices = []
        try:
            ids = ",".join(symbols)
            resp = self.session.get(
                f"https://api.coingecko.com/api/v3/simple/price",
                params={"ids": ids, "vs_currencies": "usd", "include_24hr_change": "true"},
                timeout=15
            )
            if resp.status_code == 200:
                data = resp.json()
                for symbol in symbols:
                    if symbol in data:
                        prices.append({
                            "symbol": symbol,
                            "price_usd": data[symbol].get("usd", 0),
                            "change_24h": data[symbol].get("usd_24h_change", 0),
                        })
        except:
            pass
        return prices
    
    def get_finance_news_rss(self, limit: int = 10) -> List[Dict]:
        """금융/경제 뉴스 RSS - 시장동향 + 경제상식"""
        articles = []
        
        feeds = [
            # 시장 동향
            "https://feeds.bloomberg.com/markets/news.rss",
            "https://www.cnbc.com/id/100003114/device/rss/rss.html",
            "https://feeds.reuters.com/reuters/businessNews",
            # 경제 분석/상식
            "https://www.economist.com/finance-and-economics/rss.xml",
            "https://www.ft.com/rss/home",
            # 투자
            "https://seekingalpha.com/feed.xml",
        ]
        
        try:
            import feedparser
            
            for feed_url in feeds:
                try:
                    feed = feedparser.parse(feed_url)
                    for entry in feed.entries[:6]:
                        title = entry.get("title", "").strip()
                        summary = entry.get("summary", "") or entry.get("description", "")
                        summary = re.sub(r'<[^>]+>', '', str(summary)).strip()
                        
                        # economy 주제는 정치 키워드 허용
                        if not is_relevant_article(title, summary, self.KEYWORDS, "economy"):
                            continue
                        
                        # 분류
                        text_lower = (title + " " + summary).lower()
                        is_basics = any(basic in text_lower for basic in self.ECONOMY_BASICS)
                        
                        articles.append({
                            "title": title,
                            "summary": summary[:300],
                            "url": entry.get("link", ""),
                            "published": entry.get("published", ""),
                            "category": "basics" if is_basics else "trending",
                        })
                        
                        if len(articles) >= limit:
                            break
                except:
                    continue
                
                if len(articles) >= limit:
                    break
                    
        except Exception as e:
            logger.warning(f"Finance RSS error: {e}")
        
        logger.info(f"Economy: got {len(articles)} relevant articles")
        return articles[:limit]


# ========================================
# World News / International (새로 추가)
# ========================================

class WorldNewsClient:
    """국제정세/세계뉴스 클라이언트"""
    
    KEYWORDS = [
        "international", "global", "world", "diplomacy", "summit",
        "trade", "tariff", "sanction", "treaty", "alliance",
        "geopolitics", "foreign policy", "united nations", "g7", "g20",
        "europe", "asia", "middle east", "africa", "latin america",
        "china", "russia", "india", "japan", "korea", "germany", "france",
        "brexit", "nato", "eu", "opec", "imf", "world bank"
    ]
    
    def __init__(self):
        self.session = requests.Session()
    
    def get_world_news(self, limit: int = 10) -> List[Dict]:
        """국제 뉴스 RSS"""
        articles = []
        
        feeds = [
            "https://feeds.reuters.com/Reuters/worldNews",
            "https://feeds.bbci.co.uk/news/world/rss.xml",
            "https://rss.nytimes.com/services/xml/rss/nyt/World.xml",
            "https://www.aljazeera.com/xml/rss/all.xml",
            "https://www.theguardian.com/world/rss",
        ]
        
        try:
            import feedparser
            
            for feed_url in feeds:
                try:
                    feed = feedparser.parse(feed_url)
                    for entry in feed.entries[:8]:
                        title = entry.get("title", "").strip()
                        summary = entry.get("summary", "") or entry.get("description", "")
                        summary = re.sub(r'<[^>]+>', '', str(summary)).strip()
                        
                        # world-news는 정치 키워드 허용
                        if not is_relevant_article(title, summary, self.KEYWORDS, "world-news"):
                            continue
                        
                        articles.append({
                            "title": title,
                            "summary": summary[:500],
                            "url": entry.get("link", ""),
                            "published": entry.get("published", ""),
                            "source": feed.feed.get("title", "World News"),
                        })
                        
                        if len(articles) >= limit:
                            break
                except:
                    continue
                
                if len(articles) >= limit:
                    break
                    
        except Exception as e:
            logger.warning(f"World News RSS error: {e}")
        
        logger.info(f"World News: got {len(articles)} articles")
        return articles[:limit]
    
    def extract_geopolitics_info(self, text: str) -> Dict:
        """텍스트에서 지정학 정보 추출"""
        info = {"countries": [], "organizations": [], "topics": []}
        
        text_lower = text.lower()
        
        countries = [
            ("United States", "미국"), ("China", "중국"), ("Russia", "러시아"),
            ("Japan", "일본"), ("South Korea", "한국"), ("North Korea", "북한"),
            ("Germany", "독일"), ("France", "프랑스"), ("United Kingdom", "영국"),
            ("India", "인도"), ("Brazil", "브라질"), ("Israel", "이스라엘"),
            ("Iran", "이란"), ("Saudi Arabia", "사우디아라비아"), ("Ukraine", "우크라이나"),
        ]
        for en, ko in countries:
            if en.lower() in text_lower:
                info["countries"].append({"en": en, "ko": ko})
        
        orgs = [
            ("United Nations", "유엔"), ("NATO", "나토"), ("EU", "유럽연합"),
            ("G7", "G7"), ("G20", "G20"), ("OPEC", "OPEC"), ("IMF", "IMF"),
            ("World Bank", "세계은행"), ("WTO", "WTO"),
        ]
        for en, ko in orgs:
            if en.lower() in text_lower:
                info["organizations"].append({"en": en, "ko": ko})
        
        topics = ["trade war", "sanctions", "summit", "treaty", "alliance", "conflict"]
        for topic in topics:
            if topic in text_lower:
                info["topics"].append(topic)
        
        return info


# ========================================
# Fashion: Vogue + RSS
# ========================================


class FashionClient:
    """패션 정보 클라이언트 - 트렌드 + 럭셔리/클래식"""
    
    # 럭셔리/클래식 브랜드
    LUXURY_BRANDS = [
        "chanel", "hermès", "hermes", "louis vuitton", "gucci", "prada",
        "dior", "balenciaga", "bottega veneta", "saint laurent", "celine",
        "valentino", "givenchy", "burberry", "fendi", "versace", "cartier"
    ]
    
    # 트렌디/스트리트
    TRENDING_FASHION = [
        "streetwear", "hypebeast", "supreme", "off-white", "yeezy",
        "sustainable fashion", "vintage", "thrift", "capsule wardrobe",
        "quiet luxury", "old money", "y2k", "minimalist"
    ]
    
    KEYWORDS = [
        "fashion", "style", "outfit", "wear", "dress", "collection",
        "designer", "runway", "trend", "look", "clothing", "brand",
        "shoes", "bag", "accessories", "coat", "jacket", "pants",
        "jeans", "skirt", "shirt", "sweater", "couture", "vogue",
        "model", "wardrobe", "chic", "elegant", "sneakers", "boots"
    ] + LUXURY_BRANDS + TRENDING_FASHION
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        })
    
    def get_fashion_trends(self, limit: int = 10) -> List[Dict]:
        """패션 트렌드 - 트렌디 + 럭셔리"""
        articles = []
        
        feeds = [
            # 럭셔리/하이패션
            "https://www.vogue.com/feed/rss",
            "https://www.harpersbazaar.com/rss/all.xml/",
            "https://www.elle.com/rss/all.xml/",
            # 스트리트/트렌디
            "https://hypebeast.com/feed",
            "https://www.highsnobiety.com/feed/",
            # 일반
            "https://fashionista.com/.rss/full/",
            "https://wwd.com/feed/",
        ]
        
        try:
            import feedparser
            
            for feed_url in feeds:
                try:
                    feed = feedparser.parse(feed_url)
                    for entry in feed.entries[:6]:
                        title = entry.get("title", "").strip()
                        summary = entry.get("summary", "") or entry.get("description", "")
                        summary = re.sub(r'<[^>]+>', '', str(summary)).strip()
                        
                        if not is_relevant_article(title, summary, self.KEYWORDS, "fashion"):
                            continue
                        
                        # 럭셔리인지 트렌디인지 분류
                        text_lower = (title + " " + summary).lower()
                        is_luxury = any(brand in text_lower for brand in self.LUXURY_BRANDS)
                        
                        articles.append({
                            "title": title,
                            "summary": summary[:500],
                            "url": entry.get("link", ""),
                            "published": entry.get("published", ""),
                            "source": feed.feed.get("title", "Fashion"),
                            "category": "luxury" if is_luxury else "trending",
                        })
                        
                        if len(articles) >= limit:
                            break
                except Exception as e:
                    logger.debug(f"Fashion feed failed: {feed_url} - {e}")
                    continue
                
                if len(articles) >= limit:
                    break
                    
        except Exception as e:
            logger.warning(f"Fashion client error: {e}")
        
        logger.info(f"Fashion: got {len(articles)} relevant articles")
        return articles[:limit]
    
    def extract_fashion_info(self, text: str) -> Dict:
        """텍스트에서 패션 정보 추출"""
        info = {"brands": [], "items": [], "colors": [], "category": ""}
        
        text_lower = text.lower()
        
        # 럭셔리 브랜드
        for brand in self.LUXURY_BRANDS:
            if brand in text_lower:
                info["brands"].append(brand.title())
                info["category"] = "luxury"
        
        # 트렌디 브랜드
        trendy_brands = ["zara", "h&m", "uniqlo", "nike", "adidas", "new balance"]
        for brand in trendy_brands:
            if brand in text_lower:
                info["brands"].append(brand.upper() if len(brand) <= 3 else brand.title())
                if not info["category"]:
                    info["category"] = "trending"
        
        items = [
            "dress", "jacket", "coat", "pants", "jeans", "skirt", "shirt",
            "sweater", "sneakers", "boots", "bag", "handbag", "heels", "blazer"
        ]
        for item in items:
            if item in text_lower:
                info["items"].append(item)
        
        colors = ["black", "white", "red", "blue", "navy", "beige", "brown", "green", "pink", "grey"]
        for color in colors:
            if color in text_lower:
                info["colors"].append(color)
        
        return info


# ========================================
# Parenting: Parents + BabyCenter RSS
# ========================================


class ParentingClient:
    """육아 정보 클라이언트 - 발달 클래식 + 트렌디"""
    
    # 클래식 발달 단계
    DEVELOPMENTAL_CLASSICS = [
        "newborn", "infant", "toddler", "preschool", "milestone",
        "crawling", "walking", "talking", "potty training", "teething",
        "breastfeeding", "formula", "weaning", "sleep training",
        "vaccination", "pediatrician", "growth chart"
    ]
    
    # 클래식 육아 원칙
    PARENTING_CLASSICS = [
        "attachment parenting", "positive discipline", "montessori",
        "routine", "bedtime", "nutrition", "safety", "bonding"
    ]
    
    # 트렌디 육아
    TRENDING_PARENTING = [
        "screen time", "digital parenting", "gentle parenting",
        "baby led weaning", "sensory play", "stem education",
        "mindfulness for kids", "emotional intelligence", "co-parenting",
        "work life balance", "parental burnout", "self care for parents",
        "eco friendly baby", "sustainable parenting"
    ]
    
    KEYWORDS = [
        "parenting", "baby", "child", "kid", "toddler", "family",
        "mother", "father", "mom", "dad", "pregnancy", "education",
        "development", "nursery", "childcare", "school", "learning"
    ] + DEVELOPMENTAL_CLASSICS + PARENTING_CLASSICS + TRENDING_PARENTING
    
    def __init__(self):
        self.session = requests.Session()
    
    def get_parenting_articles(self, limit: int = 10) -> List[Dict]:
        """육아 기사 RSS - 발달 클래식 + 트렌디"""
        articles = []
        
        feeds = [
            # 전문/클래식
            "https://www.parents.com/feed/",
            "https://www.whattoexpect.com/feed/",
            # 트렌디/라이프스타일
            "https://www.fatherly.com/rss",
            "https://www.todaysparent.com/feed/",
            "https://www.mother.ly/feed/",
        ]
        
        try:
            import feedparser
            
            for feed_url in feeds:
                try:
                    feed = feedparser.parse(feed_url)
                    for entry in feed.entries[:6]:
                        title = entry.get("title", "").strip()
                        summary = entry.get("summary", "") or entry.get("description", "")
                        summary = re.sub(r'<[^>]+>', '', str(summary)).strip()
                        
                        if not is_relevant_article(title, summary, self.KEYWORDS, "parenting"):
                            continue
                        
                        text_lower = (title + " " + summary).lower()
                        is_classic = any(dev in text_lower for dev in self.DEVELOPMENTAL_CLASSICS)
                        is_classic = is_classic or any(par in text_lower for par in self.PARENTING_CLASSICS)
                        
                        articles.append({
                            "title": title,
                            "summary": summary[:500],
                            "url": entry.get("link", ""),
                            "published": entry.get("published", ""),
                            "category": "classic" if is_classic else "trending",
                        })
                        
                        if len(articles) >= limit:
                            break
                except:
                    continue
                
                if len(articles) >= limit:
                    break
                    
        except Exception as e:
            logger.warning(f"Parenting RSS error: {e}")
        
        logger.info(f"Parenting: got {len(articles)} relevant articles")
        return articles[:limit]
    
    def extract_age_info(self, text: str) -> Dict:
        """텍스트에서 연령 정보 추출"""
        info = {"age": "", "stage": "", "topics": [], "category": ""}
        
        text_lower = text.lower()
        
        # 연령 추출
        age_patterns = [
            (r'newborn|신생아', "신생아", "0-1개월"),
            (r'(\d+)\s*week', "주", None),
            (r'(\d+)\s*month', "개월", None),
            (r'(\d+)\s*year\s*old', "세", None),
            (r'infant|영아', "영아", "0-12개월"),
            (r'toddler|유아', "유아", "1-3세"),
            (r'preschool|유치원', "유치원", "3-5세"),
            (r'baby|아기', "아기", "0-12개월"),
        ]
        
        for pattern, label, age_range in age_patterns:
            match = re.search(pattern, text, re.I)
            if match:
                info["stage"] = label
                if age_range:
                    info["age"] = age_range
                elif match.groups():
                    info["age"] = f"{match.group(1)} {label}"
                break
        
        # 발달 단계 토픽
        for dev in self.DEVELOPMENTAL_CLASSICS:
            if dev in text_lower:
                info["topics"].append(dev)
                info["category"] = "classic"
        
        for trend in self.TRENDING_PARENTING:
            if trend in text_lower:
                info["topics"].append(trend)
                info["category"] = "trending"
        
        if not info["category"]:
            info["category"] = "general"
        
        return info

# ========================================
# Coffee: Sprudge + RSS
# ========================================


class CoffeeClient:
    """커피 정보 클라이언트 - 원산지 + 트렌디"""
    
    # 클래식/원산지
    CLASSIC_COFFEE = [
        "ethiopia", "colombia", "brazil", "kenya", "guatemala",
        "jamaica blue mountain", "kona", "sumatra", "java",
        "arabica", "robusta", "single origin", "espresso"
    ]
    
    # 트렌디
    TRENDING_COFFEE = [
        "specialty coffee", "third wave", "latte art", "oat milk",
        "cold brew", "nitro", "pour over", "aeropress", "chemex",
        "home barista", "coffee subscription", "sustainable coffee"
    ]
    
    KEYWORDS = [
        "coffee", "cafe", "espresso", "barista", "roast", "brew",
        "latte", "cappuccino", "beans", "grind", "drip",
        "extraction", "crema", "origin", "blend", "cupping"
    ] + CLASSIC_COFFEE + TRENDING_COFFEE
    
    def __init__(self):
        self.session = requests.Session()
    
    def get_coffee_articles(self, limit: int = 10) -> List[Dict]:
        """커피 기사 RSS - 원산지 + 트렌디"""
        articles = []
        
        feeds = [
            "https://sprudge.com/feed",
            "https://www.perfectdailygrind.com/feed/",
            "https://dailycoffeenews.com/feed/",
            "https://www.barista-magazine.com/feed/",
        ]
        
        try:
            import feedparser
            
            for feed_url in feeds:
                try:
                    feed = feedparser.parse(feed_url)
                    for entry in feed.entries[:8]:
                        title = entry.get("title", "").strip()
                        summary = entry.get("summary", "") or entry.get("description", "")
                        summary = re.sub(r'<[^>]+>', '', str(summary)).strip()
                        
                        if not is_relevant_article(title, summary, self.KEYWORDS, "coffee"):
                            continue
                        
                        text_lower = (title + " " + summary).lower()
                        is_classic = any(origin in text_lower for origin in self.CLASSIC_COFFEE)
                        
                        articles.append({
                            "title": title,
                            "summary": summary[:500],
                            "url": entry.get("link", ""),
                            "published": entry.get("published", ""),
                            "category": "classic" if is_classic else "trending",
                        })
                        
                        if len(articles) >= limit:
                            break
                except:
                    continue
                
                if len(articles) >= limit:
                    break
                    
        except Exception as e:
            logger.warning(f"Coffee RSS error: {e}")
        
        logger.info(f"Coffee: got {len(articles)} relevant articles")
        return articles[:limit]
    
    def extract_coffee_info(self, text: str) -> Dict:
        """텍스트에서 커피 정보 추출"""
        info = {"origins": [], "roasts": [], "methods": [], "flavors": [], "category": ""}
        
        text_lower = text.lower()
        
        origins = [
            ("Ethiopia", "에티오피아"), ("Colombia", "콜롬비아"), ("Brazil", "브라질"),
            ("Kenya", "케냐"), ("Guatemala", "과테말라"), ("Indonesia", "인도네시아"),
            ("Costa Rica", "코스타리카"), ("Honduras", "온두라스"), ("Peru", "페루"),
            ("Jamaica", "자메이카"), ("Hawaii", "하와이"), ("Yemen", "예멘"),
        ]
        for en, ko in origins:
            if en.lower() in text_lower:
                info["origins"].append({"en": en, "ko": ko})
                info["category"] = "classic"
        
        roasts = [
            ("light roast", "라이트 로스트"), ("medium roast", "미디엄 로스트"),
            ("dark roast", "다크 로스트"), ("city roast", "시티 로스트"),
            ("french roast", "프렌치 로스트"), ("italian roast", "이탈리안 로스트"),
        ]
        for en, ko in roasts:
            if en in text_lower:
                info["roasts"].append({"en": en, "ko": ko})
        
        methods = [
            ("pour over", "푸어오버"), ("french press", "프렌치프레스"),
            ("espresso", "에스프레소"), ("cold brew", "콜드브루"),
            ("aeropress", "에어로프레스"), ("chemex", "케멕스"),
            ("v60", "브이식스티"), ("drip", "드립"), ("moka pot", "모카포트"),
            ("siphon", "사이폰"),
        ]
        for en, ko in methods:
            if en in text_lower:
                info["methods"].append({"en": en, "ko": ko})
                if en in ["cold brew", "aeropress", "chemex"]:
                    info["category"] = "trending"
        
        flavors = ["fruity", "nutty", "chocolate", "floral", "citrus", "berry", "caramel", "honey", "earthy"]
        for flavor in flavors:
            if flavor in text_lower:
                info["flavors"].append(flavor)
        
        if not info["category"]:
            info["category"] = "trending"
        
        return info
