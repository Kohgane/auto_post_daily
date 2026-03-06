# -*- coding: utf-8 -*-
"""
네이버 카페 목록 크롤링 및 콘텐츠 소스 관리
네이버 검색 API(Naver Open API)를 사용해 카페 글 목록을 가져옵니다.

환경 변수:
  NAVER_CLIENT_ID     - 네이버 Open API 클라이언트 ID
  NAVER_CLIENT_SECRET - 네이버 Open API 클라이언트 시크릿
"""
import logging
import os
import re
from typing import Dict, List, Optional
from urllib.parse import quote

import requests

logger = logging.getLogger(__name__)

# 주제별 네이버 카페 검색 키워드 매핑
TOPIC_NAVER_QUERIES: Dict[str, str] = {
    "k-beauty": "K뷰티 스킨케어 추천",
    "k-cafe": "카페 맛집 추천",
    "fashion": "패션 코디 트렌드",
    "book": "책 추천 독서 후기",
    "music": "음악 앨범 리뷰",
    "movie": "영화 리뷰 추천",
    "blockchain": "비트코인 코인 투자",
    "economy": "경제 주식 재테크",
    "it-tech": "IT 기술 가젯 리뷰",
    "international-affairs": "세계 뉴스 국제",
    "coffee": "원두 커피 브루잉",
    "photo": "사진 카메라 촬영 팁",
    "travel": "여행 국내외 추천",
    "living": "인테리어 홈데코",
    "health": "건강 영양 운동",
    "self-improvement": "자기계발 동기부여",
}

_NAVER_CAFE_SEARCH_URL = "https://openapi.naver.com/v1/search/cafearticle.json"
_NAVER_WEB_SEARCH_URL = "https://openapi.naver.com/v1/search/webkr.json"

# 네이버 API를 사용할 수 없을 때 참조할 대형 카페 RSS 목록 (주제별)
TOPIC_CAFE_RSS: Dict[str, List[str]] = {
    "k-beauty": [
        "https://section.blog.naver.com/rss/TagFeed.naver?tag=K뷰티",
    ],
    "fashion": [
        "https://section.blog.naver.com/rss/TagFeed.naver?tag=패션",
    ],
    "book": [
        "https://section.blog.naver.com/rss/TagFeed.naver?tag=독서",
    ],
    "travel": [
        "https://section.blog.naver.com/rss/TagFeed.naver?tag=여행",
    ],
    "coffee": [
        "https://section.blog.naver.com/rss/TagFeed.naver?tag=커피",
    ],
    "health": [
        "https://section.blog.naver.com/rss/TagFeed.naver?tag=건강",
    ],
}


def _get_naver_headers() -> Optional[Dict[str, str]]:
    """네이버 API 헤더 생성. 키가 없으면 None 반환."""
    client_id = os.getenv("NAVER_CLIENT_ID", "").strip()
    client_secret = os.getenv("NAVER_CLIENT_SECRET", "").strip()
    if not client_id or not client_secret:
        return None
    return {
        "X-Naver-Client-Id": client_id,
        "X-Naver-Client-Secret": client_secret,
    }


def search_cafe_articles(
    query: str,
    display: int = 10,
    sort: str = "sim",
) -> List[Dict]:
    """네이버 카페 글 검색

    Args:
        query: 검색어 (한글/영문)
        display: 결과 수 (최대 100, 기본 10)
        sort: 정렬 방식 ('sim' 유사도, 'date' 최신순)

    Returns:
        List of dicts: title, link, description, cafe_name, posted_at
    """
    headers = _get_naver_headers()
    if not headers:
        logger.debug("Naver API keys not set, skipping cafe search")
        return []

    params = {
        "query": query,
        "display": min(display, 100),
        "sort": sort,
    }

    try:
        resp = requests.get(
            _NAVER_CAFE_SEARCH_URL,
            headers=headers,
            params=params,
            timeout=10,
        )
        if resp.status_code != 200:
            logger.warning(f"Naver cafe search HTTP {resp.status_code}: {resp.text[:200]}")
            return []

        data = resp.json()
        items = data.get("items", [])

        def _strip(s: str) -> str:
            return re.sub(r'<[^>]+>', '', s or "").strip()

        results = []
        for item in items:
            results.append({
                "title": _strip(item.get("title", "")),
                "link": item.get("link", ""),
                "description": _strip(item.get("description", "")),
                "cafe_name": _strip(item.get("cafename", "")),
                "cafe_url": item.get("cafeurl", ""),
                "posted_at": item.get("postdate", ""),
                "source": "naver_cafe",
            })

        logger.info(f"Naver cafe search '{query}': {len(results)} articles")
        return results

    except Exception as e:
        logger.warning(f"Naver cafe search failed: {e}")
        return []


def get_topic_cafe_articles(topic: str, max_articles: int = 9) -> List[Dict]:
    """주제에 맞는 네이버 카페 글 가져오기

    Args:
        topic: 주제 키 (e.g. 'k-beauty', 'movie')
        max_articles: 최대 기사 수 (기본 9)

    Returns:
        List of article dicts
    """
    query = TOPIC_NAVER_QUERIES.get(topic.lower(), topic.replace("-", " "))
    articles = search_cafe_articles(query, display=max_articles * 2, sort="date")

    # 본문이 있는 기사만 필터링
    filtered = [a for a in articles if a.get("description") and len(a["description"]) > 20]
    if not filtered:
        filtered = articles

    return filtered[:max_articles]


def crawl_naver_cafe_rss(topic: str, max_articles: int = 9) -> List[Dict]:
    """네이버 블로그 RSS를 통한 카페 대체 크롤링

    API 키가 없을 때 사용할 RSS 기반 폴백입니다.

    Args:
        topic: 주제 키
        max_articles: 최대 기사 수 (기본 9)

    Returns:
        List of article dicts
    """
    feeds = TOPIC_CAFE_RSS.get(topic.lower(), [])
    if not feeds:
        return []

    articles = []
    try:
        import feedparser
        for feed_url in feeds:
            try:
                feed = feedparser.parse(feed_url)
                for entry in feed.entries[:max_articles]:
                    title = entry.get("title", "")
                    link = entry.get("link", "")
                    summary = entry.get("summary", "") or entry.get("description", "")
                    if title:
                        articles.append({
                            "title": title,
                            "link": link,
                            "url": link,
                            "description": summary[:500],
                            "source": "naver_blog_rss",
                        })
            except Exception as e:
                logger.debug(f"Naver RSS feed failed {feed_url}: {e}")
    except ImportError:
        logger.warning("feedparser not available for Naver RSS crawling")

    return articles[:max_articles]


def get_naver_content_for_topic(topic: str, max_articles: int = 9) -> List[Dict]:
    """주제별 네이버 콘텐츠 가져오기 (API → RSS 폴백)

    Args:
        topic: 주제 키
        max_articles: 최대 기사 수

    Returns:
        List of article dicts
    """
    # 1. 네이버 API 시도
    articles = get_topic_cafe_articles(topic, max_articles)
    if articles:
        logger.info(f"Naver cafe: got {len(articles)} articles via API for '{topic}'")
        return articles

    # 2. RSS 폴백
    articles = crawl_naver_cafe_rss(topic, max_articles)
    if articles:
        logger.info(f"Naver cafe: got {len(articles)} articles via RSS for '{topic}'")
        return articles

    logger.info(f"Naver cafe: no articles found for '{topic}'")
    return []
