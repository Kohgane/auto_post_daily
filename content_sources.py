# content_sources.py
# -*- coding: utf-8 -*-
"""
외부 데이터 소스에서 전문적이고 랜덤한 본문 데이터를 가져오는 모듈
- Travel: Wikivoyage
- Cafes: 랜덤 vibe (추후 확장 가능)
- Tech/Economy/Crypto: Google News RSS
- Movies: TMDB API
- Music: YouTube Data API
- Books/Self-Improvement: Google Books API + Goodreads 리뷰 크롤링
- Fashion: Vogue (RSS)
- Coffee: Daily Coffee News (RSS)
- Korean Beauty: Allure Korea (RSS)
- Photography: PetaPixel (RSS)
"""

import requests, random, re, xml.etree.ElementTree as ET

HEADERS = {"User-Agent": "MyAutoPosterBot/1.0 (+https://example.com)"}

# -------------------------
# Google News RSS (Tech/Economy/Crypto/Fashion/Coffee/KBeauty/Photography)
# -------------------------
def fetch_news_articles(keyword: str, limit: int = 3) -> list[dict]:
    """
    구글 뉴스 RSS에서 keyword 관련 기사 추출
    반환: [{title, link, desc}, ...]
    """
    url = f"https://news.google.com/rss/search?q={keyword}"
    results = []
    try:
        r = requests.get(url, headers=HEADERS, timeout=10)
        if r.status_code == 200:
            root = ET.fromstring(r.text)
            items = root.findall(".//item")
            picks = random.sample(items, k=min(limit, len(items)))
            for p in picks:
                results.append({
                    "title": p.findtext("title") or "",
                    "link": p.findtext("link") or "#",
                    "desc": p.findtext("description") or ""
                })
    except Exception:
        pass
    return results

# -------------------------
# Travel (Wikivoyage)
# -------------------------
def fetch_travel_articles(city: str, limit: int = 3) -> list[dict]:
    """
    특정 도시 이름으로 구글 뉴스에서 여행 관련 기사 추출
    반환: [{title, link, desc}, ...]
    """
    keyword = f"{city} travel"
    url = f"https://news.google.com/rss/search?q={keyword}"
    results = []
    try:
        r = requests.get(url, headers=HEADERS, timeout=10)
        if r.status_code == 200:
            root = ET.fromstring(r.text)
            items = root.findall(".//item")
            picks = random.sample(items, k=min(limit, len(items)))
            for p in picks:
                results.append({
                    "title": p.findtext("title") or "",
                    "link": p.findtext("link") or "#",
                    "desc": p.findtext("description") or ""
                })
    except Exception:
        pass
    return results

# -------------------------
# Cafes (랜덤 vibe)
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
# Google News RSS (Tech/Economy/Crypto/Fashion 등 확장 가능)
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
# Books (Google Books API)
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

# -------------------------
# Goodreads 리뷰 (HTML 크롤링)
# -------------------------
def fetch_goodreads_review(book_title: str) -> str:
    try:
        search_url = f"https://www.goodreads.com/search?q={book_title}"
        r = requests.get(search_url, headers=HEADERS, timeout=10)
        if r.status_code == 200:
            m = re.search(r'/book/show/(\d+)', r.text)
            if m:
                book_id = m.group(1)
                review_url = f"https://www.goodreads.com/book/show/{book_id}"
                rr = requests.get(review_url, headers=HEADERS, timeout=10)
                if rr.status_code == 200:
                    reviews = re.findall(r'<span class="readable">(.*?)</span>', rr.text, re.S)
                    cleaned = [re.sub(r'<.*?>', '', rv).strip() for rv in reviews if rv.strip()]
                    if cleaned:
                        return random.choice(cleaned[:5])
    except Exception:
        pass
    return f"{book_title} 관련 독자 리뷰는 준비 중입니다."

# -------------------------
# Fashion (Vogue RSS)
# -------------------------
def fetch_fashion_news(limit: int = 3) -> list[dict]:
    url = "https://www.vogue.com/rss"
    results = []
    try:
        r = requests.get(url, headers=HEADERS, timeout=10)
        if r.status_code == 200:
            root = ET.fromstring(r.text)
            items = root.findall(".//item")
            picks = random.sample(items, k=min(limit, len(items)))
            for p in picks:
                results.append({
                    "title": p.findtext("title") or "",
                    "link": p.findtext("link") or "#",
                    "desc": p.findtext("description") or ""
                })
    except Exception:
        pass
    return results

# -------------------------
# Coffee (Daily Coffee News RSS)
# -------------------------
def fetch_coffee_news(limit: int = 3) -> list[dict]:
    url = "https://dailycoffeenews.com/feed/"
    results = []
    try:
        r = requests.get(url, headers=HEADERS, timeout=10)
        if r.status_code == 200:
            root = ET.fromstring(r.text)
            items = root.findall(".//item")
            picks = random.sample(items, k=min(limit, len(items)))
            for p in picks:
                results.append({
                    "title": p.findtext("title") or "",
                    "link": p.findtext("link") or "#",
                    "desc": p.findtext("description") or ""
                })
    except Exception:
        pass
    return results

# -------------------------
# Korean Beauty (Allure Korea RSS)
# -------------------------
def fetch_kbeauty_news(limit: int = 3) -> list[dict]:
    url = "https://www.allurekorea.com/feed/"
    results = []
    try:
        r = requests.get(url, headers=HEADERS, timeout=10)
        if r.status_code == 200:
            root = ET.fromstring(r.text)
            items = root.findall(".//item")
            picks = random.sample(items, k=min(limit, len(items)))
            for p in picks:
                results.append({
                    "title": p.findtext("title") or "",
                    "link": p.findtext("link") or "#",
                    "desc": p.findtext("description") or ""
                })
    except Exception:
        pass
    return results

# -------------------------
# Photography (PetaPixel RSS)
# -------------------------
def fetch_photography_news(limit: int = 3) -> list[dict]:
    url = "https://petapixel.com/feed/"
    results = []
    try:
        r = requests.get(url, headers=HEADERS, timeout=10)
        if r.status_code == 200:
            root = ET.fromstring(r.text)
            items = root.findall(".//item")
            picks = random.sample(items, k=min(limit, len(items)))
            for p in picks:
                results.append({
                    "title": p.findtext("title") or "",
                    "link": p.findtext("link") or "#",
                    "desc": p.findtext("description") or ""
                })
    except Exception:
        pass
    return results
