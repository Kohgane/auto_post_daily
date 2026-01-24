# -*- coding: utf-8 -*-
"""
내 음악 리스트 - YouTube 플레이리스트 활용
"""
import os
import json
import random
import logging
import requests
from pathlib import Path
from typing import List, Dict, Optional
from datetime import datetime, timedelta

logger = logging.getLogger("my_music")

CACHE_FILE = Path(__file__).parent / "music_cache.json"
CACHE_EXPIRY_DAYS = 7

YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY", "")
YOUTUBE_PLAYLIST_ID = os.getenv("YOUTUBE_PLAYLIST_ID", "")


class YouTubeClient:
    """YouTube API 클라이언트"""
    
    def __init__(self):
        self.api_key = YOUTUBE_API_KEY
        self.playlist_id = YOUTUBE_PLAYLIST_ID
        self.session = requests.Session()
    
    def _request(self, endpoint: str, params: dict = None) -> Optional[dict]:
        if not self.api_key:
            logger.warning("YOUTUBE_API_KEY not set")
            return None
        
        url = f"https://www.googleapis.com/youtube/v3/{endpoint}"
        params = params or {}
        params["key"] = self.api_key
        
        try:
            logger.info(f"YouTube API request: {endpoint}")
            resp = self.session.get(url, params=params, timeout=15)
            
            # 에러 상세 로깅
            if resp.status_code != 200:
                logger.error(f"YouTube API error: {resp.status_code} - {resp.text[:500]}")
                return None
            
            resp.raise_for_status()
            data = resp.json()
            logger.info(f"YouTube API success: {endpoint} - {len(data.get('items', []))} items")
            return data
        except Exception as e:
            logger.error(f"YouTube API exception: {e}")
            return None
    
    def get_playlist_items(self) -> List[Dict]:
        """플레이리스트 아이템 가져오기"""
        if not self.playlist_id:
            logger.warning("YOUTUBE_PLAYLIST_ID not set")
            return []
        
        logger.info(f"Fetching playlist: {self.playlist_id}")
        
        items = []
        page_token = None
        
        while True:
            params = {
                "part": "snippet,contentDetails",
                "playlistId": self.playlist_id,
                "maxResults": 50,
            }
            if page_token:
                params["pageToken"] = page_token
            
            data = self._request("playlistItems", params)
            if not data:
                logger.error(f"Failed to fetch playlist items")
                break
            
            for item in data.get("items", []):
                parsed = self._parse_playlist_item(item)
                if parsed:
                    items.append(parsed)
            
            page_token = data.get("nextPageToken")
            if not page_token:
                break
        
        logger.info(f"Fetched {len(items)} items from YouTube playlist")
        return items
    
    def get_video_details(self, video_id: str) -> Optional[Dict]:
        """비디오 상세 정보"""
        data = self._request("videos", {
            "part": "snippet,contentDetails,statistics",
            "id": video_id,
        })
        
        if not data or not data.get("items"):
            return None
        
        return self._parse_video(data["items"][0])
    
    def _parse_playlist_item(self, item: dict) -> Optional[Dict]:
        snippet = item.get("snippet", {})
        
        video_id = snippet.get("resourceId", {}).get("videoId")
        if not video_id:
            return None
        
        # 썸네일 (최고 해상도 선택)
        thumbnails = snippet.get("thumbnails", {})
        thumbnail = (
            thumbnails.get("maxres", {}).get("url") or
            thumbnails.get("high", {}).get("url") or
            thumbnails.get("medium", {}).get("url") or
            thumbnails.get("default", {}).get("url", "")
        )
        
        title = snippet.get("title", "")
        
        # 아티스트 - 제목 파싱 시도
        artist, song_title = self._parse_music_title(title)
        
        return {
            "video_id": video_id,
            "title": title,
            "artist":  artist,
            "song_title": song_title,
            "description": snippet.get("description", "")[:500],
            "thumbnail": thumbnail,
            "channel": snippet.get("videoOwnerChannelTitle", ""),
            "published_at": snippet.get("publishedAt", ""),
            "url": f"https://www.youtube.com/watch?v={video_id}",
            "embed_url": f"https://www.youtube.com/embed/{video_id}",
        }
    
    def _parse_video(self, item: dict) -> Dict:
        snippet = item.get("snippet", {})
        statistics = item.get("statistics", {})
        content = item.get("contentDetails", {})
        
        video_id = item.get("id")
        title = snippet.get("title", "")
        artist, song_title = self._parse_music_title(title)
        
        thumbnails = snippet.get("thumbnails", {})
        thumbnail = (
            thumbnails.get("maxres", {}).get("url") or
            thumbnails.get("high", {}).get("url") or
            thumbnails.get("medium", {}).get("url", "")
        )
        
        return {
            "video_id":  video_id,
            "title": title,
            "artist":  artist,
            "song_title": song_title,
            "description": snippet.get("description", ""),
            "thumbnail": thumbnail,
            "channel": snippet.get("channelTitle", ""),
            "published_at": snippet.get("publishedAt", ""),
            "url": f"https://www.youtube.com/watch?v={video_id}",
            "embed_url": f"https://www.youtube.com/embed/{video_id}",
            "duration": content.get("duration", ""),
            "view_count": int(statistics.get("viewCount", 0)),
            "like_count": int(statistics.get("likeCount", 0)),
            "tags": snippet.get("tags", [])[: 10],
        }
    
    def _parse_music_title(self, title: str) -> tuple:
        """제목에서 아티스트와 곡명 분리"""
        separators = [" - ", " – ", " — ", " | ", " // "]
        
        for sep in separators:
            if sep in title:
                parts = title.split(sep, 1)
                if len(parts) == 2:
                    return parts[0].strip(), parts[1].strip()
        
        # Official MV, MV 등 제거
        import re
        cleaned = re.sub(r'\s*[\[\(]?(Official\s*)?(Music\s*)?(Video|MV|M/V|Audio|Lyric|lyrics)[\]\)]?\s*', '', title, flags=re.IGNORECASE)
        
        return "", cleaned.strip() or title


class MusicManager:
    """음악 리스트 관리"""
    
    def __init__(self):
        self.tracks = []
        self.client = YouTubeClient()
        self._load_cache()
    
    def _load_cache(self):
        if CACHE_FILE.exists():
            try:
                with open(CACHE_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                
                cache_time = datetime.fromisoformat(data.get("cached_at", "2000-01-01"))
                if datetime.now() - cache_time < timedelta(days=CACHE_EXPIRY_DAYS):
                    self.tracks = data.get("tracks", [])
                    logger.info(f"Loaded {len(self.tracks)} tracks from cache")
                    return
            except: 
                pass
        
        self._fetch_tracks()
    
    def _fetch_tracks(self):
        self.tracks = self.client.get_playlist_items()
        self._save_cache()
    
    def _save_cache(self):
        try:
            data = {
                "cached_at": datetime.now().isoformat(),
                "tracks": self.tracks,
            }
            CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
            with open(CACHE_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except:
            pass
    
    def get_random_tracks(self, count: int = 6) -> List[Dict]:
        if not self.tracks:
            return []
        tracks = self.tracks.copy()
        random.shuffle(tracks)
        return tracks[:min(count, len(tracks))]
    
    def get_track_with_details(self, video_id: str) -> Optional[Dict]:
        return self.client.get_video_details(video_id)
    
    def get_all_tracks(self) -> List[Dict]:
        return self.tracks.copy()
    
    def get_track_count(self) -> int:
        return len(self.tracks)
    
    def refresh(self):
        if CACHE_FILE.exists():
            CACHE_FILE.unlink()
        self._fetch_tracks()


_manager: Optional[MusicManager] = None


def _get_manager() -> MusicManager:
    global _manager
    if _manager is None:
        _manager = MusicManager()
    return _manager


# 공개 API
def get_random_tracks(count: int = 6) -> List[Dict]:
    return _get_manager().get_random_tracks(count)


def get_track_with_details(video_id: str) -> Optional[Dict]:
    return _get_manager().get_track_with_details(video_id)


def get_all_tracks() -> List[Dict]:
    return _get_manager().get_all_tracks()


def get_track_count() -> int:
    return _get_manager().get_track_count()


def refresh_tracks():
    _get_manager().refresh()
