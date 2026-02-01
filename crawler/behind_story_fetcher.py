# -*- coding: utf-8 -*-
"""
비하인드 스토리 크롤링 - 모든 주제 지원
"""
import os
import re
import logging
import requests

logger = logging.getLogger(__name__)


def fetch_behind_story(item: dict, topic: str) -> dict:
    """주제별 비하인드 스토리 크롤링"""
    topic_lower = topic.lower()
    
    try:
        if "movie" in topic_lower or "film" in topic_lower:
            return _fetch_movie_behind(item)
        elif "music" in topic_lower:
            return _fetch_music_behind(item)
        elif "book" in topic_lower:
            return _fetch_book_behind(item)
        elif "travel" in topic_lower:
            return _fetch_travel_behind(item)
        elif "k-cafe" in topic_lower or "coffee" in topic_lower:
            return _fetch_coffee_behind(item)
        elif "fashion" in topic_lower:
            return _fetch_fashion_behind(item)
        elif "k-beauty" in topic_lower:
            return _fetch_beauty_behind(item)
        elif "economy" in topic_lower:
            return _fetch_economy_behind(item)
        elif "blockchain" in topic_lower:
            return _fetch_blockchain_behind(item)
        elif "international" in topic_lower:
            return _fetch_international_behind(item)
        else:
            return _fetch_generic_behind(item, topic)
    except Exception as e:
        logger.warning(f"Behind story fetch failed: {e}")
        return {}


def _fetch_movie_behind(item: dict) -> dict:
    """영화 비하인드 스토리"""
    api_key = os.getenv("TMDB_API_KEY", "")
    movie_id = item.get("id")
    
    if not api_key or not movie_id:
        return {}
    
    try:
        # 기본 정보
        url = f"https://api.themoviedb.org/3/movie/{movie_id}"
        resp = requests.get(url, params={"api_key": api_key}, timeout=15)
        data = resp.json() if resp.status_code == 200 else {}
        
        behind_parts = []
        trivia = []
        
        # 제작사
        production = data.get("production_companies", [])
        if production:
            names = [p.get("name", "") for p in production[:3] if p.get("name")]
            if names:
                behind_parts.append(f"Produced by {', '.join(names)}.")
        
        # 제작비/수익
        budget = data.get("budget", 0)
        revenue = data.get("revenue", 0)
        if budget and budget > 0:
            behind_parts.append(f"Budget: ${budget:,}.")
            if revenue and revenue > 0:
                profit = revenue - budget
                behind_parts.append(f"Box office: ${revenue:,} ({'+' if profit > 0 else ''}{profit:,}).")
        
        # 런타임
        runtime = data.get("runtime", 0)
        if runtime:
            behind_parts.append(f"Runtime: {runtime} minutes.")
        
        # 태그라인
        tagline = data.get("tagline", "")
        if tagline:
            trivia.append(f'Tagline: "{tagline}"')
        
        # 리뷰에서 인용
        reviews_url = f"https://api.themoviedb.org/3/movie/{movie_id}/reviews"
        reviews_resp = requests.get(reviews_url, params={"api_key": api_key}, timeout=10)
        if reviews_resp.status_code == 200:
            reviews = reviews_resp.json().get("results", [])[:2]
            for r in reviews:
                content = r.get("content", "")[:200]
                author = r.get("author", "Reviewer")
                if content:
                    trivia.append(f'"{content}..." - {author}')
        
        return {
            "behind_the_scenes": " ".join(behind_parts),
            "trivia": trivia,
        }
        
    except Exception as e:
        logger.debug(f"Movie behind fetch failed: {e}")
        return {}


def _fetch_music_behind(item: dict) -> dict:
    """음악 비하인드 스토리"""
    artist = item.get("artist", "")
    title = item.get("title", "")
    album = item.get("album", "")
    year = item.get("year", "")
    
    behind_parts = []
    trivia = []
    
    # 기본 정보 구성
    if artist and title:
        behind_parts.append(f"'{title}' by {artist}.")
    if album:
        behind_parts.append(f"From the album '{album}'.")
    if year:
        behind_parts.append(f"Released in {year}.")
    
    # Last.fm API로 추가 정보 (있으면)
    lastfm_key = os.getenv("LASTFM_API_KEY", "")
    if lastfm_key and artist and title:
        try:
            url = "http://ws.audioscrobbler.com/2.0/"
            params = {
                "method": "track.getInfo",
                "api_key": lastfm_key,
                "artist": artist,
                "track": title,
                "format": "json"
            }
            resp = requests.get(url, params=params, timeout=10)
            if resp.status_code == 200:
                data = resp.json().get("track", {})
                
                # 재생 수
                playcount = data.get("playcount", 0)
                if playcount:
                    behind_parts.append(f"Over {int(playcount):,} plays on Last.fm.")
                
                # 위키 요약
                wiki = data.get("wiki", {}).get("summary", "")
                if wiki:
                    # HTML 태그 제거
                    wiki_clean = re.sub(r'<[^>]+>', '', wiki)[:300]
                    if wiki_clean:
                        trivia.append(wiki_clean)
        except:
            pass
    
    return {
        "behind_the_scenes": " ".join(behind_parts),
        "trivia": trivia,
    }


def _fetch_book_behind(item: dict) -> dict:
    """도서 비하인드 스토리"""
    title = item.get("title", "")
    authors = item.get("authors", [])
    publisher = item.get("publisher", "")
    published_date = item.get("published_date", "")
    page_count = item.get("page_count", 0)
    categories = item.get("categories", [])
    
    behind_parts = []
    trivia = []
    
    if authors:
        author_str = ", ".join(authors) if isinstance(authors, list) else str(authors)
        behind_parts.append(f"Written by {author_str}.")
    if publisher:
        behind_parts.append(f"Published by {publisher}.")
    if published_date:
        behind_parts.append(f"First published: {published_date}.")
    if page_count:
        behind_parts.append(f"{page_count} pages.")
    if categories:
        cat_str = ", ".join(categories[:3]) if isinstance(categories, list) else str(categories)
        trivia.append(f"Categories: {cat_str}")
    
    return {
        "behind_the_scenes": " ".join(behind_parts),
        "trivia": trivia,
    }


def _fetch_travel_behind(item: dict) -> dict:
    """여행지 비하인드 스토리"""
    name = item.get("name", "") or item.get("title", "")
    location = item.get("location", "")
    country = item.get("country", "")
    
    behind_parts = []
    trivia = []
    
    if name:
        behind_parts.append(f"Destination: {name}.")
    if location or country:
        behind_parts.append(f"Located in {location or country}.")
    
    # 위키피디아에서 정보 가져오기 시도
    if name:
        try:
            wiki_url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{name.replace(' ', '_')}"
            resp = requests.get(wiki_url, timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                extract = data.get("extract", "")[:300]
                if extract:
                    trivia.append(extract)
        except:
            pass
    
    return {
        "behind_the_scenes": " ".join(behind_parts),
        "trivia": trivia,
    }


def _fetch_coffee_behind(item: dict) -> dict:
    """카페/커피 비하인드 스토리"""
    name = item.get("name", "") or item.get("title", "")
    origin = item.get("origin", "")
    roast = item.get("roast", "")
    
    behind_parts = []
    trivia = []
    
    if name:
        behind_parts.append(f"Featured: {name}.")
    if origin:
        behind_parts.append(f"Origin: {origin}.")
    if roast:
        behind_parts.append(f"Roast level: {roast}.")
    
    return {
        "behind_the_scenes": " ".join(behind_parts),
        "trivia": trivia,
    }


def _fetch_fashion_behind(item: dict) -> dict:
    """패션 비하인드 스토리"""
    brand = item.get("brand", "")
    designer = item.get("designer", "")
    season = item.get("season", "")
    
    behind_parts = []
    trivia = []
    
    if brand:
        behind_parts.append(f"Brand: {brand}.")
    if designer:
        behind_parts.append(f"Designer: {designer}.")
    if season:
        behind_parts.append(f"Collection: {season}.")
    
    return {
        "behind_the_scenes": " ".join(behind_parts),
        "trivia": trivia,
    }


def _fetch_beauty_behind(item: dict) -> dict:
    """K-뷰티 비하인드 스토리"""
    brand = item.get("brand", "")
    ingredients = item.get("ingredients", [])
    
    behind_parts = []
    trivia = []
    
    if brand:
        behind_parts.append(f"Brand: {brand}.")
    if ingredients:
        ing_str = ", ".join(ingredients[:5]) if isinstance(ingredients, list) else str(ingredients)
        trivia.append(f"Key ingredients: {ing_str}")
    
    return {
        "behind_the_scenes": " ".join(behind_parts),
        "trivia": trivia,
    }


def _fetch_economy_behind(item: dict) -> dict:
    """경제 비하인드 스토리"""
    source = item.get("source", "") or item.get("domain", "")
    date = item.get("date", "") or item.get("published", "")
    
    behind_parts = []
    trivia = []
    
    if source:
        behind_parts.append(f"Source: {source}.")
    if date:
        behind_parts.append(f"Published: {date}.")
    
    return {
        "behind_the_scenes": " ".join(behind_parts),
        "trivia": trivia,
    }


def _fetch_blockchain_behind(item: dict) -> dict:
    """블록체인 비하인드 스토리"""
    source = item.get("source", "") or item.get("domain", "")
    
    behind_parts = []
    trivia = []
    
    if source:
        behind_parts.append(f"Source: {source}.")
    
    trivia.append("Always DYOR (Do Your Own Research) before any investment.")
    
    return {
        "behind_the_scenes": " ".join(behind_parts),
        "trivia": trivia,
    }


def _fetch_international_behind(item: dict) -> dict:
    """국제정세 비하인드 스토리"""
    source = item.get("source", "") or item.get("domain", "")
    date = item.get("date", "") or item.get("published", "")
    region = item.get("region", "")
    
    behind_parts = []
    trivia = []
    
    if source:
        behind_parts.append(f"Source: {source}.")
    if date:
        behind_parts.append(f"Published: {date}.")
    if region:
        behind_parts.append(f"Region: {region}.")
    
    return {
        "behind_the_scenes": " ".join(behind_parts),
        "trivia": trivia,
    }


def _fetch_generic_behind(item: dict, topic: str) -> dict:
    """일반 비하인드 스토리"""
    source = item.get("source", "") or item.get("domain", "")
    
    behind_parts = []
    trivia = []
    
    if source:
        behind_parts.append(f"Source: {source}.")
    
    return {
        "behind_the_scenes": " ".join(behind_parts),
        "trivia": trivia,
    }
