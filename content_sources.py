# content_sources.py
# -*- coding: utf-8 -*-
"""
외부 데이터 소스에서 전문적이고 랜덤한 본문 데이터를 가져오는 모듈
- Travel: Wikivoyage API
- Cafes: (더미) 랜덤 vibe 텍스트 (추후 Maps/인스타그램 크롤링 확장 가능)
- Tech/Economy/Crypto: Google News RSS
- Movies: TMDB API
- Music: YouTube Data API
- Books/Self-Improvement: Google Books API
"""

import requests, random, re, xml.etree.ElementTree as ET

HEADERS = {"User-Agent": "MyAutoPosterBot/1.0 (+https://example.com)"}

# -------------------------
# Travel (Wikivoyage)
# -------------------------
def fetch_travel_intro(city: str) -> str:
    url = f"https://en.wikivoyage.org/api/rest_v1/page/summary/{city}"
    try:
        r = requests.get(url, headers=HEADERS, timeout=10)
        if r.status_code == 200:
            data = r.json()
            return data.get("extract") or f"{city} 여행 정보는 준비 중입니다."
    except Exception:
        pass
    return f"{city} 여행 정보는 준비 중입니다."

# -------------------------
# Cafes (랜덤 vibe 더미)
# -------------------------
def fetch_cafe_vibes(cafe_name: str) -> str:
    vibes = [
        "모던한 인테리어와 조용한 분위기",
        "브런치와 함께 즐기기 좋은 감성 카페",
        "빈티지 소품으로 가득한 공간",
        "디저트가 유명한 핫플레이스",
        "창밖 풍경이 아름다운 루프탑 카페",
        "로컬 커피 로스터리의 진한 향"
    ]
    return random.choice(vibes)

# -------------------------
# Tech/Economy/Crypto 뉴스 (구글 뉴스 RSS)
# -------------------------
def fetch_news_highlights(keyword: str, limit: int = 3) -> str:
    url = f"https://news.google.com/rss/search?q={keyword}"
    try:
        r = requests.get(url, headers=HEADERS, timeout=10)
        if r.status_code == 200:
            root = ET.fromstring(r.text)
            items = root.findall(".//item")
            picks = random.sample(items, k=min(limit, len(items)))
            return " / ".join([p.findtext("title") for p in picks if p.findtext("title")])
    except Exception:
        pass
    return f"{keyword} 관련 최신 뉴스는 준비 중입니다."

# -------------------------
# Movies (TMDB API)
# -------------------------
def fetch_movie_overview(title: str, api_key: str) -> str:
    url = "https://api.themoviedb.org/3/search/movie"
    try:
        r = requests.get(url, params={"api_key": api_key, "query": title}, headers=HEADERS, timeout=10)
        if r.status_code == 200:
            js = r.json()
            if js.get("results"):
                return js["results"][0].get("overview") or f"{title} 영화 소개는 준비 중입니다."
    except Exception:
        pass
    return f"{title} 영화 소개는 준비 중입니다."

# -------------------------
# Music (YouTube Data API)
# -------------------------
def fetch_music_description(query: str, api_key: str) -> str:
    url = "https://www.googleapis.com/youtube/v3/search"
    try:
        r = requests.get(url, params={"part":"snippet","q":query,"key":api_key,"maxResults":1}, headers=HEADERS, timeout=10)
        if r.status_code == 200:
            js = r.json()
            items = js.get("items", [])
            if items:
                return items[0]["snippet"].get("description") or f"{query} 음악 설명은 준비 중입니다."
    except Exception:
        pass
    return f"{query} 음악 설명은 준비 중입니다."

# -------------------------
# Books / Self-Improvement (Google Books API)
# -------------------------
def fetch_book_description(title: str, api_key: str) -> str:
    url = "https://www.googleapis.com/books/v1/volumes"
    try:
        r = requests.get(url, params={"q": title, "key": api_key, "maxResults": 1}, headers=HEADERS, timeout=10)
        if r.status_code == 200:
            js = r.json()
            items = js.get("items", [])
            if items:
                vol = items[0].get("volumeInfo", {})
                return vol.get("description") or f"{title} 책 소개는 준비 중입니다."
    except Exception:
        pass
    return f"{title} 책 소개는 준비 중입니다."