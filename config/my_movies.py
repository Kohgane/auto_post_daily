# -*- coding: utf-8 -*-
"""
내 영화 리스트 - TMDB API 활용
"""
import os
import json
import random
import logging
import requests
from pathlib import Path
from typing import List, Dict, Optional
from datetime import datetime, timedelta

logger = logging.getLogger("my_movies")

CACHE_FILE = Path(__file__).parent / "movies_cache.json"
CACHE_EXPIRY_DAYS = 7

TMDB_API_KEY = os.getenv("TMDB_API_KEY", "")
TMDB_LIST_ID = os.getenv("TMDB_LIST_ID", "")
TMDB_BASE_URL = "https://api.themoviedb.org/3"
TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p/w500"


class TMDBClient:
    """TMDB API 클라이언트"""
    
    def __init__(self):
        self.api_key = TMDB_API_KEY
        self.list_id = TMDB_LIST_ID
        self.session = requests.Session()
    
    def _request(self, endpoint: str, params: dict = None) -> Optional[dict]:
        if not self.api_key:
            logger.warning("TMDB_API_KEY not set")
            return None
        
        url = f"{TMDB_BASE_URL}{endpoint}"
        params = params or {}
        params["api_key"] = self.api_key
        params["language"] = "ko-KR"
        
        try:
            resp = self.session.get(url, params=params, timeout=15)
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            logger.warning(f"TMDB API error: {e}")
            return None
    
    def get_list_movies(self) -> List[Dict]:
        """내 TMDB 리스트에서 영화 가져오기"""
        if not self.list_id:
            logger.warning("TMDB_LIST_ID not set")
            return []
        
        movies = []
        page = 1
        
        while True:
            data = self._request(f"/list/{self.list_id}", {"page": page})
            if not data:
                break
            
            items = data.get("items", [])
            if not items:
                break
            
            for item in items:
                if item.get("media_type") == "tv":
                    continue  # TV 시리즈 제외
                
                movie = self._parse_movie(item)
                if movie:
                    movies.append(movie)
            
            if page >= data.get("total_pages", 1):
                break
            page += 1
        
        logger.info(f"Fetched {len(movies)} movies from TMDB list")
        return movies
    
    def get_movie_details(self, movie_id: int) -> Optional[Dict]:
        """영화 상세 정보"""
        data = self._request(f"/movie/{movie_id}", {"append_to_response": "credits,videos,reviews"})
        if not data:
            return None
        return self._parse_movie_details(data)
    
    def get_trending_movies(self, time_window: str = "week") -> List[Dict]:
        """트렌딩 영화"""
        data = self._request(f"/trending/movie/{time_window}")
        if not data:
            return []
        
        return [self._parse_movie(m) for m in data.get("results", [])[:20] if m]
    
    def get_now_playing(self) -> List[Dict]:
        """현재 상영작"""
        data = self._request("/movie/now_playing")
        if not data:
            return []
        
        return [self._parse_movie(m) for m in data.get("results", [])[:20] if m]
    
    def search_movie(self, query: str) -> List[Dict]:
        """영화 검색"""
        data = self._request("/search/movie", {"query": query})
        if not data: 
            return []
        
        return [self._parse_movie(m) for m in data.get("results", [])[:10] if m]
    
    def _parse_movie(self, data: dict) -> Optional[Dict]:
        if not data or not data.get("id"):
            return None
        
        return {
            "id": data.get("id"),
            "title": data.get("title", ""),
            "title_original": data.get("original_title", ""),
            "overview": data.get("overview", ""),
            "release_date": data.get("release_date", ""),
            "year": data.get("release_date", "")[:4] if data.get("release_date") else "",
            "poster": f"{TMDB_IMAGE_BASE}{data.get('poster_path')}" if data.get("poster_path") else "",
            "backdrop": f"{TMDB_IMAGE_BASE}{data.get('backdrop_path')}" if data.get("backdrop_path") else "",
            "rating": data.get("vote_average", 0),
            "vote_count": data.get("vote_count", 0),
            "popularity": data.get("popularity", 0),
            "genre_ids": data.get("genre_ids", []),
        }
    
    def _parse_movie_details(self, data: dict) -> Dict:
        movie = self._parse_movie(data)
        if not movie:
            return {}
        
        # 장르
        genres = [g.get("name") for g in data.get("genres", [])]
        movie["genres"] = genres
        movie["genres_str"] = ", ".join(genres)
        
        # 런타임
        movie["runtime"] = data.get("runtime", 0)
        movie["runtime_str"] = f"{data.get('runtime', 0)}분"
        
        # 감독, 출연진
        credits = data.get("credits", {})
        
        directors = [c.get("name") for c in credits.get("crew", []) if c.get("job") == "Director"]
        movie["directors"] = directors
        movie["director"] = directors[0] if directors else ""
        
        cast = [c.get("name") for c in credits.get("cast", [])[:10]]
        movie["cast"] = cast
        movie["cast_str"] = ", ".join(cast[: 5])
        
        # 트레일러
        videos = data.get("videos", {}).get("results", [])
        trailers = [v for v in videos if v.get("type") == "Trailer" and v.get("site") == "YouTube"]
        if trailers:
            movie["trailer_key"] = trailers[0].get("key")
            movie["trailer_url"] = f"https://www.youtube.com/watch?v={trailers[0].get('key')}"
        
        # 리뷰
        reviews = data.get("reviews", {}).get("results", [])[:3]
        movie["reviews"] = [{"author": r.get("author"), "content": r.get("content", "")[:500]} for r in reviews]
        
        # TMDB 링크
        movie["tmdb_url"] = f"https://www.themoviedb.org/movie/{data.get('id')}"
        
        return movie


class MovieManager:
    """영화 리스트 관리"""
    
    def __init__(self):
        self.movies = []
        self.client = TMDBClient()
        self._load_cache()
    
    def _load_cache(self):
        if CACHE_FILE.exists():
            try:
                with open(CACHE_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                
                cache_time = datetime.fromisoformat(data.get("cached_at", "2000-01-01"))
                if datetime.now() - cache_time < timedelta(days=CACHE_EXPIRY_DAYS):
                    self.movies = data.get("movies", [])
                    logger.info(f"Loaded {len(self.movies)} movies from cache")
                    return
            except: 
                pass
        
        self._fetch_movies()
    
    def _fetch_movies(self):
        # 내 리스트에서 가져오기
        self.movies = self.client.get_list_movies()
        
        # 리스트가 비어있으면 트렌딩 사용
        if not self.movies:
            logger.info("No list movies, using trending")
            self.movies = self.client.get_trending_movies()
        
        self._save_cache()
    
    def _save_cache(self):
        try:
            data = {
                "cached_at": datetime.now().isoformat(),
                "movies":  self.movies,
            }
            CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
            with open(CACHE_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except:
            pass
    
    def get_random_movies(self, count: int = 6) -> List[Dict]:
        if not self.movies:
            return []
        movies = self.movies.copy()
        random.shuffle(movies)
        return movies[:min(count, len(movies))]

    def get_movie_with_details(self, movie_id: int) -> dict:  # <- self 추가!
        """영화 상세 정보 + 비하인드 스토리"""
        api_key = os.getenv("TMDB_API_KEY", "")
        if not api_key or not movie_id:
            return {}
    
        try:
            # 기본 정보
            url = f"https://api.themoviedb.org/3/movie/{movie_id}"
            params = {"api_key": api_key, "language": "en-US"}
            resp = requests.get(url, params=params, timeout=15)
        
            if resp.status_code != 200:
                return {}
        
            data = resp.json()
        
            # 크레딧 (감독, 배우)
            credits_url = f"https://api.themoviedb.org/3/movie/{movie_id}/credits"
            credits_resp = requests.get(credits_url, params={"api_key": api_key}, timeout=15)
            credits = credits_resp.json() if credits_resp.status_code == 200 else {}
        
            director = ""
            for crew in credits.get("crew", []):
                if crew.get("job") == "Director":
                    director = crew.get("name", "")
                    break
        
            cast = [c.get("name", "") for c in credits.get("cast", [])[:5]]
        
            # ===== 비하인드 스토리 크롤링 =====
            behind_the_scenes = ""
            trivia = []
        
            try:
                reviews_url = f"https://api.themoviedb.org/3/movie/{movie_id}/reviews"
                reviews_resp = requests.get(reviews_url, params={"api_key": api_key}, timeout=10)
                if reviews_resp.status_code == 200:
                    reviews = reviews_resp.json().get("results", [])[:2]
                    for r in reviews:
                        content = r.get("content", "")[:300]
                        if content:
                            trivia.append(f"Review: {content}...")
            
                production = data.get("production_companies", [])
                production_names = [p.get("name", "") for p in production[:3]]
            
                budget = data.get("budget", 0)
                revenue = data.get("revenue", 0)
                runtime = data.get("runtime", 0)
            
                behind_parts = []
            
                if production_names:
                    behind_parts.append(f"This film was produced by {', '.join(production_names)}.")
            
                if budget and budget > 0:
                    behind_parts.append(f"The production budget was ${budget:,}.")
                    if revenue and revenue > 0:
                        profit = revenue - budget
                        if profit > 0:
                            behind_parts.append(f"It earned ${revenue:,} worldwide, making a profit of ${profit:,}.")
                        else:
                            behind_parts.append(f"It earned ${revenue:,} worldwide.")
            
                if runtime:
                    behind_parts.append(f"The final cut runs {runtime} minutes.")
            
                tagline = data.get("tagline", "")
                if tagline:
                    behind_parts.append(f'The film\'s tagline: "{tagline}"')
            
                behind_the_scenes = " ".join(behind_parts)
             
            except Exception as e:
                logger.debug(f"Behind the scenes fetch failed: {e}")
        
            return {
                "id": movie_id,
                "title": data.get("title", ""),
                "original_title": data.get("original_title", ""),  # <- 수정: title_original → original_title
                "year": data.get("release_date", "")[:4] if data.get("release_date") else "",
                "overview": data.get("overview", ""),
                "tagline": data.get("tagline", ""),
                "director": director,
                "cast": cast,
                "cast_str": ", ".join(cast),
                "genres": [g.get("name", "") for g in data.get("genres", [])],
                "genres_str": ", ".join([g.get("name", "") for g in data.get("genres", [])]),
                "vote_average": data.get("vote_average", 0),  # <- 수정: rating → vote_average
                "vote_count": data.get("vote_count", 0),
                "runtime": runtime,
                "runtime_str": f"{runtime}분" if runtime else "",
                "budget": budget,
                "revenue": revenue,
                "production_companies": production_names,  # <- 새로 추가
                "poster": f"https://image.tmdb.org/t/p/w500{data.get('poster_path', '')}" if data.get("poster_path") else "",
                "backdrop": f"https://image.tmdb.org/t/p/original{data.get('backdrop_path', '')}" if data.get("backdrop_path") else "",
                "url": f"https://www.themoviedb.org/movie/{movie_id}",  # <- 수정: tmdb_url → url
                "behind_the_scenes": behind_the_scenes,
                "trivia": trivia,
            }
        
        except Exception as e:
            logger.error(f"get_movie_with_details failed: {e}")
            return {}
    
    def get_all_movies(self) -> List[Dict]:
        return self.movies.copy()
    
    def get_movie_count(self) -> int:
        return len(self.movies)
    
    def refresh(self):
        if CACHE_FILE.exists():
            CACHE_FILE.unlink()
        self._fetch_movies()


_manager: Optional[MovieManager] = None


def _get_manager() -> MovieManager:
    global _manager
    if _manager is None:
        _manager = MovieManager()
    return _manager


# 공개 API
def get_random_movies(count: int = 6) -> List[Dict]:
    return _get_manager().get_random_movies(count)


def get_movie_with_details(movie_id: int) -> Optional[Dict]:
    return _get_manager().get_movie_with_details(movie_id)

def get_movie_details(movie_id: int) -> Optional[Dict]:  # <- 새로 추가! (별칭)
    """get_movie_with_details의 별칭 - enhanced_crawler.py 호환용"""
    return _get_manager().get_movie_with_details(movie_id)

def get_all_movies() -> List[Dict]:
    return _get_manager().get_all_movies()


def get_movie_count() -> int:
    return _get_manager().get_movie_count()


def refresh_movies():
    _get_manager().refresh()
