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
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

# ========================================
# 파일: crawler/api_clients.py
# 위치: 파일 상단, import 다음
# 작업: 공통 필터링 함수 추가
# ========================================

# 공통 필터링 키워드 (정치/범죄 등 제외)
SKIP_KEYWORDS = [
    "trump", "biden", "president", "congress", "senate", "election",
    "vote", "politics", "government", "mayor", "governor", "republican",
    "democrat", "white house", "shooting", "murder", "crime", "arrest",
    "police", "lawsuit", "court", "judge", "prison", "jail", "killed",
    "dead", "death", "died", "bomb", "terror", "war", "military",
    "palestinian", "israeli", "gaza", "ukraine", "russia", "nato",
]


def is_relevant_article(title: str, summary: str, topic_keywords: list) -> bool:
    """기사가 주제와 관련 있는지 확인"""
    text_lower = (title + " " + summary).lower()
    
    # 1. 정치/범죄 키워드 있으면 제외
    if any(kw in text_lower for kw in SKIP_KEYWORDS):
        return False
    
    # 2. 주제 키워드 하나라도 있어야 함
    if topic_keywords and not any(kw in text_lower for kw in topic_keywords):
        return False
    
    return True

# ===== K-Beauty: Open Beauty Facts + 화해 크롤링 =====

class KBeautyClient:
    """K-Beauty 정보 클라이언트"""
    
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
                    products.append({
                        "name": product.get("product_name", ""),
                        "brand": product.get("brands", ""),
                        "categories": product.get("categories", ""),
                        "ingredients": product.get("ingredients_text", ""),
                        "image": product.get("image_url", ""),
                    })
        except Exception as e:
            logger.debug(f"Open Beauty Facts failed: {e}")
        return products
    
    def get_hwahae_reviews(self, product_name: str) -> List[Dict]:
        """화해에서 리뷰 크롤링 (간접)"""
        reviews = []
        try:
            # 화해는 API가 없어서 검색 결과 페이지 크롤링
            search_url = f"https://www.hwahae.co.kr/search?query={quote_plus(product_name)}"
            resp = self.session.get(search_url, timeout=10)
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, "html.parser")
                # 리뷰 요약 정보 추출 시도
                for item in soup.select(".product-card")[:5]:
                    rating = item.select_one(".rating")
                    name = item.select_one(".product-name")
                    if rating and name:
                        reviews.append({
                            "product": name.get_text(strip=True),
                            "rating": rating.get_text(strip=True),
                        })
        except Exception as e:
            logger.debug(f"Hwahae crawl failed: {e}")
        return reviews
    
    def extract_ingredients_info(self, ingredients_text: str) -> Dict:
        """성분 텍스트에서 주요 성분 분석"""
        key_ingredients = {
            "hyaluronic acid": {"ko": "히알루론산", "benefit": "보습, 수분 공급"},
            "niacinamide": {"ko": "나이아신아마이드", "benefit": "미백, 모공 관리"},
            "retinol": {"ko": "레티놀", "benefit": "주름 개선, 피부 재생"},
            "vitamin c": {"ko": "비타민C", "benefit": "미백, 항산화"},
            "centella asiatica": {"ko": "센텔라아시아티카", "benefit": "진정, 재생"},
            "salicylic acid": {"ko": "살리실산", "benefit": "각질 제거, 모공 관리"},
            "tea tree": {"ko": "티트리", "benefit": "항균, 진정"},
            "snail mucin": {"ko": "달팽이 점액", "benefit": "재생, 보습"},
            "ceramide": {"ko": "세라마이드", "benefit": "장벽 강화, 보습"},
            "peptide": {"ko": "펩타이드", "benefit": "탄력, 주름 개선"},
        }
        
        found = []
        text_lower = ingredients_text.lower()
        for eng, info in key_ingredients.items():
            if eng in text_lower:
                found.append({
                    "name_en": eng,
                    "name_ko": info["ko"],
                    "benefit": info["benefit"]
                })
        
        return {"key_ingredients": found, "total_count": len(ingredients_text.split(","))}


# ===== IT/Tech: Product Hunt + TechCrunch =====

class TechClient:
    """IT/Tech 정보 클라이언트"""
    
    def __init__(self):
        self.session = requests.Session()
        self.product_hunt_token = os.getenv("PRODUCT_HUNT_TOKEN", "")
    
    def get_product_hunt_trending(self, limit: int = 10) -> List[Dict]:
        """Product Hunt 트렌딩 제품"""
        products = []
        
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
                """ % limit
                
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
                        })
            except Exception as e:
                logger.debug(f"Product Hunt API failed: {e}")
        
        # 폴백: RSS 크롤링
        if not products:
            products = self._crawl_tech_rss()
        
        return products
    
    def _crawl_tech_rss(self) -> List[Dict]:
        """TechCrunch RSS 크롤링"""
        products = []
        try:
            import feedparser
            feed = feedparser.parse("https://techcrunch.com/feed/")
            for entry in feed.entries[:10]:
                products.append({
                    "name": entry.get("title", ""),
                    "tagline": entry.get("summary", "")[:200],
                    "website": entry.get("link", ""),
                    "published": entry.get("published", ""),
                })
        except Exception as e:
            logger.debug(f"TechCrunch RSS failed: {e}")
        return products
    
    def extract_specs(self, text: str) -> Dict:
        """텍스트에서 스펙 정보 추출"""
        specs = {}
        
        # 가격 추출
        price_match = re.search(r'\$[\d,]+(?:\.\d{2})?|\₩[\d,]+|[\d,]+원', text)
        if price_match:
            specs["price"] = price_match.group()
        
        # 저장용량 추출
        storage_match = re.search(r'(\d+)\s*(GB|TB|MB)', text, re.I)
        if storage_match:
            specs["storage"] = f"{storage_match.group(1)} {storage_match.group(2)}"
        
        # RAM 추출
        ram_match = re.search(r'(\d+)\s*GB\s*(RAM|memory)', text, re.I)
        if ram_match:
            specs["ram"] = f"{ram_match.group(1)} GB"
        
        # 화면 크기 추출
        screen_match = re.search(r'(\d+\.?\d*)\s*(inch|인치|")', text, re.I)
        if screen_match:
            specs["screen"] = f"{screen_match.group(1)} inch"
        
        # 배터리 추출
        battery_match = re.search(r'(\d+)\s*mAh', text, re.I)
        if battery_match:
            specs["battery"] = f"{battery_match.group(1)} mAh"
        
        return specs


# ===== Blockchain: CoinGecko API =====

class BlockchainClient:
    """블록체인/암호화폐 정보 클라이언트"""
    
    def __init__(self):
        self.base_url = "https://api.coingecko.com/api/v3"
        self.session = requests.Session()
    
    def get_trending_coins(self, limit: int = 10) -> List[Dict]:
        """트렌딩 코인 정보"""
        coins = []
        try:
            resp = self.session.get(f"{self.base_url}/search/trending", timeout=15)
            if resp.status_code == 200:
                data = resp.json()
                for item in data.get("coins", [])[:limit]:
                    coin = item.get("item", {})
                    coins.append({
                        "name": coin.get("name", ""),
                        "symbol": coin.get("symbol", ""),
                        "market_cap_rank": coin.get("market_cap_rank", 0),
                        "price_btc": coin.get("price_btc", 0),
                        "thumb": coin.get("thumb", ""),
                    })
        except Exception as e:
            logger.debug(f"CoinGecko trending failed: {e}")
        return coins
    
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


# ===== Book: Google Books API =====

class BookClient:
    """도서 정보 클라이언트"""
    
    def __init__(self):
        self.api_key = os.getenv("GOOGLE_BOOKS_API_KEY", "")
        self.session = requests.Session()
    
    def search_books(self, query: str, limit: int = 10) -> List[Dict]:
        """도서 검색"""
        books = []
        try:
            params = {
                "q": query,
                "maxResults": limit,
                "orderBy": "relevance",
            }
            if self.api_key:
                params["key"] = self.api_key
            
            resp = self.session.get(
                "https://www.googleapis.com/books/v1/volumes",
                params=params,
                timeout=15
            )
            if resp.status_code == 200:
                data = resp.json()
                for item in data.get("items", [])[:limit]:
                    info = item.get("volumeInfo", {})
                    books.append({
                        "title": info.get("title", ""),
                        "authors": info.get("authors", []),
                        "publisher": info.get("publisher", ""),
                        "published_date": info.get("publishedDate", ""),
                        "description": info.get("description", "")[:500],
                        "page_count": info.get("pageCount", 0),
                        "categories": info.get("categories", []),
                        "average_rating": info.get("averageRating", 0),
                        "ratings_count": info.get("ratingsCount", 0),
                        "image": info.get("imageLinks", {}).get("thumbnail", ""),
                        "preview_link": info.get("previewLink", ""),
                    })
        except Exception as e:
            logger.debug(f"Google Books failed: {e}")
        return books
    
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
                    "ratings_count": info.get("ratingsCount", 0),
                    "language": info.get("language", ""),
                    "preview_link": info.get("previewLink", ""),
                    "image": info.get("imageLinks", {}).get("large", "") or info.get("imageLinks", {}).get("thumbnail", ""),
                }
        except Exception as e:
            logger.debug(f"Google Books details failed: {e}")
        return {}


# ===== Gaming: RAWG API =====

class GamingClient:
    """게임 정보 클라이언트"""
    
    def __init__(self):
        self.api_key = os.getenv("RAWG_API_KEY", "")
        self.base_url = "https://api.rawg.io/api"
        self.session = requests.Session()
    
    def get_trending_games(self, limit: int = 10) -> List[Dict]:
        """트렌딩 게임"""
        games = []
        try:
            params = {
                "page_size": limit,
                "ordering": "-added",
            }
            if self.api_key:
                params["key"] = self.api_key
            
            resp = self.session.get(f"{self.base_url}/games", params=params, timeout=15)
            if resp.status_code == 200:
                data = resp.json()
                for game in data.get("results", [])[:limit]:
                    games.append({
                        "name": game.get("name", ""),
                        "released": game.get("released", ""),
                        "rating": game.get("rating", 0),
                        "ratings_count": game.get("ratings_count", 0),
                        "metacritic": game.get("metacritic", 0),
                        "playtime": game.get("playtime", 0),
                        "platforms": [p.get("platform", {}).get("name", "") for p in game.get("platforms", [])],
                        "genres": [g.get("name", "") for g in game.get("genres", [])],
                        "image": game.get("background_image", ""),
                    })
        except Exception as e:
            logger.debug(f"RAWG API failed: {e}")
        return games
    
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


# ===== Food/Recipe: Spoonacular API =====

class FoodClient:
    """음식/레시피 정보 클라이언트"""
    
    def __init__(self):
        self.api_key = os.getenv("SPOONACULAR_API_KEY", "")
        self.base_url = "https://api.spoonacular.com"
        self.session = requests.Session()
    
    def search_recipes(self, query: str, limit: int = 10) -> List[Dict]:
        """레시피 검색"""
        recipes = []
        
        if not self.api_key:
            return self._crawl_recipe_rss(query, limit)
        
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
                    recipes.append({
                        "id": recipe.get("id"),
                        "title": recipe.get("title", ""),
                        "image": recipe.get("image", ""),
                        "ready_in_minutes": recipe.get("readyInMinutes", 0),
                        "servings": recipe.get("servings", 0),
                        "source_url": recipe.get("sourceUrl", ""),
                        "summary": re.sub(r'<[^>]+>', '', recipe.get("summary", ""))[:300],
                    })
        except Exception as e:
            logger.debug(f"Spoonacular search failed: {e}")
        
        return recipes or self._crawl_recipe_rss(query, limit)
    
    def _crawl_recipe_rss(self, query: str, limit: int) -> List[Dict]:
        """레시피 RSS 폴백"""
        recipes = []
        try:
            import feedparser
            feed = feedparser.parse(f"https://www.allrecipes.com/search?q={quote_plus(query)}")
            for entry in feed.entries[:limit]:
                recipes.append({
                    "title": entry.get("title", ""),
                    "summary": entry.get("summary", "")[:300],
                    "source_url": entry.get("link", ""),
                })
        except:
            pass
        return recipes
    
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
                    "dish_types": data.get("dishTypes", []),
                    "cuisines": data.get("cuisines", []),
                    "nutrition": data.get("nutrition", {}).get("nutrients", [])[:10],
                }
        except Exception as e:
            logger.debug(f"Spoonacular details failed: {e}")
        return {}


# ===== Fitness: ExerciseDB API =====

class FitnessClient:
    """피트니스 정보 클라이언트"""
    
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
            except Exception as e:
                logger.debug(f"ExerciseDB failed: {e}")
        
        return exercises or self._get_basic_exercises()
    
    def _get_basic_exercises(self) -> List[Dict]:
        """기본 운동 정보"""
        return [
            {"name": "Push-ups", "body_part": "chest", "equipment": "body weight", "target": "pectorals"},
            {"name": "Squats", "body_part": "upper legs", "equipment": "body weight", "target": "quads"},
            {"name": "Plank", "body_part": "waist", "equipment": "body weight", "target": "abs"},
            {"name": "Lunges", "body_part": "upper legs", "equipment": "body weight", "target": "glutes"},
            {"name": "Burpees", "body_part": "full body", "equipment": "body weight", "target": "cardiovascular"},
        ]


# ===== Travel: TripAdvisor 크롤링 =====

class TravelClient:
    """여행 정보 클라이언트"""
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        })
    
    def search_destinations(self, query: str, limit: int = 10) -> List[Dict]:
        """목적지 검색 - Lonely Planet RSS"""
        destinations = []
        try:
            import feedparser
            feeds = [
                "https://www.lonelyplanet.com/news/feed",
                "https://www.cntraveler.com/feed/rss",
            ]
            
            for feed_url in feeds:
                feed = feedparser.parse(feed_url)
                for entry in feed.entries:
                    if query.lower() in entry.get("title", "").lower() or query.lower() in entry.get("summary", "").lower():
                        destinations.append({
                            "title": entry.get("title", ""),
                            "description": entry.get("summary", "")[:300],
                            "url": entry.get("link", ""),
                            "published": entry.get("published", ""),
                        })
                        if len(destinations) >= limit:
                            break
                if len(destinations) >= limit:
                    break
        except Exception as e:
            logger.debug(f"Travel RSS failed: {e}")
        return destinations
    
    def extract_travel_info(self, text: str) -> Dict:
        """텍스트에서 여행 정보 추출"""
        info = {}
        
        # 가격 추출
        price_match = re.search(r'\$[\d,]+|\€[\d,]+|[\d,]+원', text)
        if price_match:
            info["price_mentioned"] = price_match.group()
        
        # 기간 추출
        duration_match = re.search(r'(\d+)\s*(day|night|일|박)', text, re.I)
        if duration_match:
            info["duration"] = f"{duration_match.group(1)} {duration_match.group(2)}"
        
        # 계절/시기 추출
        seasons = ["spring", "summer", "fall", "autumn", "winter", "봄", "여름", "가을", "겨울"]
        for season in seasons:
            if season.lower() in text.lower():
                info["season"] = season
                break
        
        return info


# ===== Health: PubMed + Healthline =====

class HealthClient:
    """건강 정보 클라이언트"""
    
    def __init__(self):
        self.session = requests.Session()
    
    def search_pubmed(self, query: str, limit: int = 5) -> List[Dict]:
        """PubMed 연구 검색"""
        articles = []
        try:
            # PubMed E-utilities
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
                    # 상세 정보 가져오기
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
        """건강 뉴스 RSS"""
        articles = []
        try:
            import feedparser
            feeds = [
                "https://www.healthline.com/rss/health-news",
                "https://www.medicalnewstoday.com/newsfeeds/rss/all",
            ]
            
            for feed_url in feeds:
                feed = feedparser.parse(feed_url)
                for entry in feed.entries[:limit // 2]:
                    articles.append({
                        "title": entry.get("title", ""),
                        "summary": entry.get("summary", "")[:300],
                        "url": entry.get("link", ""),
                        "published": entry.get("published", ""),
                    })
        except Exception as e:
            logger.debug(f"Health RSS failed: {e}")
        return articles


# ===== Pets: PetFinder + AKC =====

class PetsClient:
    """반려동물 정보 클라이언트"""
    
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
        """품종 정보"""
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
                        breeds.append({"name": breed.get("name", "")})
            except:
                pass
        
        return breeds or self._get_basic_breeds(animal_type)
    
    def _get_basic_breeds(self, animal_type: str) -> List[Dict]:
        """기본 품종 정보"""
        if animal_type == "dog":
            return [
                {"name": "Labrador Retriever", "size": "Large", "temperament": "Friendly, Active"},
                {"name": "German Shepherd", "size": "Large", "temperament": "Loyal, Confident"},
                {"name": "Golden Retriever", "size": "Large", "temperament": "Friendly, Reliable"},
                {"name": "French Bulldog", "size": "Small", "temperament": "Playful, Adaptable"},
                {"name": "Poodle", "size": "Various", "temperament": "Intelligent, Active"},
            ]
        else:
            return [
                {"name": "Persian", "temperament": "Gentle, Quiet"},
                {"name": "Maine Coon", "temperament": "Friendly, Playful"},
                {"name": "Ragdoll", "temperament": "Docile, Affectionate"},
                {"name": "British Shorthair", "temperament": "Calm, Easy-going"},
                {"name": "Siamese", "temperament": "Social, Vocal"},
            ]
    
    def get_pet_care_rss(self, limit: int = 10) -> List[Dict]:
        """반려동물 케어 RSS"""
        articles = []
        try:
            import feedparser
            feeds = [
                "https://www.akc.org/feed/",
                "https://www.petmd.com/rss/all",
            ]
            
            for feed_url in feeds:
                feed = feedparser.parse(feed_url)
                for entry in feed.entries[:limit // 2]:
                    articles.append({
                        "title": entry.get("title", ""),
                        "summary": entry.get("summary", "")[:300],
                        "url": entry.get("link", ""),
                    })
        except:
            pass
        return articles


# ===== Economy/Finance: Alpha Vantage + Yahoo Finance =====

class EconomyClient:
    """경제/금융 정보 클라이언트"""
    
    def __init__(self):
        self.alpha_vantage_key = os.getenv("ALPHA_VANTAGE_API_KEY", "")
        self.session = requests.Session()
    
    def get_market_overview(self) -> Dict:
        """시장 개요"""
        overview = {}
        
        if self.alpha_vantage_key:
            try:
                # S&P 500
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
        """암호화폐 가격 (CoinGecko 사용)"""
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
        """금융 뉴스 RSS"""
        articles = []
        try:
            import feedparser
            feeds = [
                "https://feeds.bloomberg.com/markets/news.rss",
                "https://feeds.reuters.com/reuters/businessNews",
            ]
            
            for feed_url in feeds:
                try:
                    feed = feedparser.parse(feed_url)
                    for entry in feed.entries[:limit // 2]:
                        articles.append({
                            "title": entry.get("title", ""),
                            "summary": entry.get("summary", "")[:300],
                            "url": entry.get("link", ""),
                            "published": entry.get("published", ""),
                        })
                except:
                    continue
        except:
            pass
        return articles


# ===== Fashion: Vogue + Who What Wear RSS =====

class FashionClient:
    """패션 정보 클라이언트"""
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        })
    
    def get_fashion_trends(self, limit: int = 10) -> List[Dict]:
        """패션 트렌드 RSS"""
        articles = []
        
        feeds = [
            "https://www.vogue.com/feed/rss",
            "https://www.harpersbazaar.com/rss/all.xml/",
            "https://www.elle.com/rss/all.xml/",
            "https://fashionista.com/.rss/full/",
            "https://wwd.com/feed/",
            "https://www.highsnobiety.com/feed/",
            "https://hypebeast.com/feed",
        ]
        
        # 패션 관련 키워드
        fashion_keywords = [
            "fashion", "style", "outfit", "wear", "dress", "collection",
            "designer", "runway", "trend", "look", "clothing", "brand",
            "shoes", "bag", "accessories", "coat", "jacket", "pants",
            "jeans", "skirt", "shirt", "sweater", "luxury", "couture",
            "streetwear", "sneakers", "boots", "handbag", "jewelry"
        ]
        
        try:
            import feedparser
            import re
            
            for feed_url in feeds:
                try:
                    feed = feedparser.parse(feed_url)
                    
                    for entry in feed.entries[:8]:
                        title = entry.get("title", "").strip()
                        summary = entry.get("summary", "") or entry.get("description", "")
                        summary = re.sub(r'<[^>]+>', '', str(summary)).strip()
                        
                        # 필터링
                        if not is_relevant_article(title, summary, fashion_keywords):
                            continue
                        
                        articles.append({
                            "title": title,
                            "summary": summary[:500],
                            "url": entry.get("link", ""),
                            "published": entry.get("published", ""),
                            "source": feed.feed.get("title", "Fashion"),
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
        info = {"brands": [], "items": [], "colors": [], "materials": [], "styles": []}
        
        text_lower = text.lower()
        
        brands = [
            "Gucci", "Louis Vuitton", "Chanel", "Prada", "Dior", "Hermès", "Balenciaga",
            "Zara", "H&M", "Uniqlo", "Nike", "Adidas", "Burberry", "Versace", "Fendi",
        ]
        for brand in brands:
            if brand.lower() in text_lower:
                info["brands"].append(brand)
        
        items = ["dress", "jacket", "coat", "pants", "jeans", "skirt", "shirt", "sweater", "sneakers", "boots", "bag"]
        for item in items:
            if item in text_lower:
                info["items"].append(item)
        
        colors = ["black", "white", "red", "blue", "navy", "beige", "brown", "green", "pink"]
        for color in colors:
            if color in text_lower:
                info["colors"].append(color)
        
        return info


# ===== Parenting: Parents + BabyCenter RSS =====

class ParentingClient:
    """육아 정보 클라이언트"""
    
    def __init__(self):
        self.session = requests.Session()
    
    def get_parenting_articles(self, limit: int = 10) -> List[Dict]:
        """육아 기사 RSS"""
        articles = []
        try:
            import feedparser
            feeds = [
                "https://www.parents.com/feed/",
                "https://www.fatherly.com/rss",
            ]
            
            for feed_url in feeds:
                try:
                    feed = feedparser.parse(feed_url)
                    for entry in feed.entries[:limit // 2]:
                        articles.append({
                            "title": entry.get("title", ""),
                            "summary": re.sub(r'<[^>]+>', '', entry.get("summary", ""))[:300],
                            "url": entry.get("link", ""),
                            "published": entry.get("published", ""),
                        })
                except:
                    continue
        except:
            pass
        return articles
    
    def extract_age_info(self, text: str) -> Dict:
        """텍스트에서 연령 정보 추출"""
        info = {}
        
        # 연령 추출
        age_patterns = [
            r'(\d+)\s*(?:month|개월)',
            r'(\d+)\s*(?:year|세|살)',
            r'newborn|신생아',
            r'toddler|유아',
            r'baby|아기',
            r'infant|영아',
        ]
        
        for pattern in age_patterns:
            match = re.search(pattern, text, re.I)
            if match:
                info["age_mentioned"] = match.group()
                break
        
        # 발달 단계 추출
        stages = ["crawling", "walking", "talking", "potty training", "teething"]
        for stage in stages:
            if stage.lower() in text.lower():
                info["developmental_stage"] = stage
                break
        
        return info


# ===== Coffee: Sprudge + Perfect Daily Grind =====


class CoffeeClient:
    """커피 정보 클라이언트"""
    
    def __init__(self):
        self.session = requests.Session()
    
    def get_coffee_articles(self, limit: int = 10) -> List[Dict]:
        """커피 기사 RSS"""
        articles = []
        
        feeds = [
            "https://sprudge.com/feed",
            "https://www.perfectdailygrind.com/feed/",
            "https://dailycoffeenews.com/feed/",
            "https://www.barista-magazine.com/feed/",
        ]
        
        # 커피 관련 키워드
        coffee_keywords = [
            "coffee", "cafe", "espresso", "barista", "roast", "brew",
            "latte", "cappuccino", "beans", "grind", "pour over",
            "cold brew", "drip", "arabica", "robusta", "origin"
        ]
        
        try:
            import feedparser
            import re
            
            for feed_url in feeds:
                try:
                    feed = feedparser.parse(feed_url)
                    
                    for entry in feed.entries[:8]:
                        title = entry.get("title", "").strip()
                        summary = entry.get("summary", "") or entry.get("description", "")
                        summary = re.sub(r'<[^>]+>', '', str(summary)).strip()
                        
                        # 필터링
                        if not is_relevant_article(title, summary, coffee_keywords):
                            continue
                        
                        articles.append({
                            "title": title,
                            "summary": summary[:500],
                            "url": entry.get("link", ""),
                            "published": entry.get("published", ""),
                        })
                        
                        if len(articles) >= limit:
                            break
                            
                except:
                    continue
                
                if len(articles) >= limit:
                    break
                    
        except Exception as e:
            logger.warning(f"Coffee client error: {e}")
        
        logger.info(f"Coffee: got {len(articles)} relevant articles")
        return articles[:limit]
    
    def extract_coffee_info(self, text: str) -> Dict:
        """텍스트에서 커피 정보 추출"""
        info = {"origins": [], "roasts": [], "methods": [], "flavors": []}
        
        text_lower = text.lower()
        
        origins = [
            ("Ethiopia", "에티오피아"), ("Colombia", "콜롬비아"), ("Brazil", "브라질"),
            ("Kenya", "케냐"), ("Guatemala", "과테말라"), ("Indonesia", "인도네시아"),
        ]
        for en, ko in origins:
            if en.lower() in text_lower:
                info["origins"].append({"en": en, "ko": ko})
        
        methods = [
            ("pour over", "푸어오버"), ("french press", "프렌치프레스"),
            ("espresso", "에스프레소"), ("cold brew", "콜드브루"),
        ]
        for en, ko in methods:
            if en in text_lower:
                info["methods"].append({"en": en, "ko": ko})
        
        return info
