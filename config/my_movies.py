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
    
    def get_movie_with_details(self, movie_id: int) -> Optional[Dict]:
        return self.client.get_movie_details(movie_id)
    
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


def get_all_movies() -> List[Dict]:
    return _get_manager().get_all_movies()


def get_movie_count() -> int:
    return _get_manager().get_movie_count()


def refresh_movies():
    _get_manager().refresh()
