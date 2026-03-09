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
            logger.warning(
                f"Naver cafe search HTTP {resp.status_code}: {resp.text[:200]}")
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
    articles = search_cafe_articles(
        query, display=max_articles * 2, sort="date")

    # 본문이 있는 기사만 필터링
    filtered = [a for a in articles if a.get(
        "description") and len(a["description"]) > 20]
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
                    summary = entry.get("summary", "") or entry.get(
                        "description", "")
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
        logger.info(
            f"Naver cafe: got {len(articles)} articles via API for '{topic}'")
        return articles

    # 2. RSS 폴백
    articles = crawl_naver_cafe_rss(topic, max_articles)
    if articles:
        logger.info(
            f"Naver cafe: got {len(articles)} articles via RSS for '{topic}'")
        return articles

    logger.info(f"Naver cafe: no articles found for '{topic}'")
    return []


# ============================================================
# Phase 3 Prep: NaverCafeManager stub
# TODO: Full implementation pending TMDB and YouTube API integration
# ============================================================

class NaverCafeManager:
    """네이버 카페 목록 관리 및 포스팅 관리자 (Phase 3 스텁)

    TODO: TMDB API 연동으로 영화/드라마 관련 카페 자동 감지
    TODO: YouTube API 연동으로 인기 동영상 관련 카페 포스팅
    TODO: 네이버 카페 가입/탈퇴 자동화 (네이버 OpenAPI 확장)
    """

    def __init__(self, client_id: str = "", client_secret: str = ""):
        """
        Args:
            client_id: 네이버 Open API 클라이언트 ID
                       (환경 변수 NAVER_CLIENT_ID 우선)
            client_secret: 네이버 Open API 클라이언트 시크릿
                           (환경 변수 NAVER_CLIENT_SECRET 우선)
        """
        self.client_id = client_id or os.getenv("NAVER_CLIENT_ID", "")
        self.client_secret = client_secret or os.getenv(
            "NAVER_CLIENT_SECRET", "")
        self._cafe_list: List[Dict] = []

    # ----------------------------------------------------------
    # TODO: TMDB integration point
    #   from services.tmdb import get_trending_movies
    #   movies = get_trending_movies()
    #   → search naver cafes related to these movies
    # ----------------------------------------------------------

    # ----------------------------------------------------------
    # TODO: YouTube API integration point
    #   from services.youtube_client import get_trending_videos
    #   videos = get_trending_videos(topic)
    #   → cross-post summaries to relevant naver cafes
    # ----------------------------------------------------------

    def list_cafes(self, query: str = "", max_results: int = 20) -> List[Dict]:
        """카페 목록 조회

        현재는 네이버 카페 검색 API를 통해 관련 카페 글을 검색합니다.
        Phase 3에서는 가입된 카페 목록 직접 관리 기능으로 확장 예정.

        Args:
            query: 검색할 카페 키워드
            max_results: 최대 결과 수

        Returns:
            List of dicts with cafe info (name, url, description)

        TODO: 네이버 카페 API가 가입 카페 목록을 제공할 때 구현
        TODO: 카페별 활동 지표(조회수, 댓글수) 포함 예정
        """
        if not query:
            logger.info(
                "NaverCafeManager.list_cafes: no query provided, returning cached list")
            return self._cafe_list

        results = search_cafe_articles(query, display=max_results, sort="sim")
        # 카페 이름 기준으로 중복 제거
        seen_cafes: set = set()
        cafes = []
        for r in results:
            cafe_name = r.get("cafe_name", "")
            cafe_url = r.get("cafe_url", "")
            if cafe_name and cafe_name not in seen_cafes:
                seen_cafes.add(cafe_name)
                cafes.append({
                    "name": cafe_name,
                    "url": cafe_url,
                    "description": r.get("description", ""),
                })
        self._cafe_list = cafes
        logger.info(
            f"NaverCafeManager.list_cafes: found {len(cafes)} cafes for '{query}'")
        return cafes

    def post_to_cafe(
        self,
        cafe_id: str,
        title: str,
        content: str,
        category_id: str = "",
    ) -> Dict:
        """카페에 글 포스팅

        Args:
            cafe_id: 네이버 카페 ID 또는 URL
            title: 포스팅 제목
            content: 포스팅 내용 (HTML 또는 텍스트)
            category_id: 카테고리 ID (카페별 상이)

        Returns:
            Dict with keys: success (bool), message (str), post_url (str)

        TODO: 네이버 카페 글쓰기 API 또는 자동화 구현 필요
        TODO: 이미지 첨부 기능 추가 예정
        TODO: 카페별 글쓰기 권한 확인 로직 필요
        """
        # TODO: 실제 포스팅 구현
        # 현재는 스텁 - 네이버 카페 자동 포스팅 API 미제공
        cafe_id_repr = repr(cafe_id)
        title_short = repr(title[:40])
        logger.warning(
            f"NaverCafeManager.post_to_cafe: stub not yet implemented "
            f"(cafe_id={cafe_id_repr}, title={title_short})"
        )
        return {
            "success": False,
            "message": "NaverCafeManager.post_to_cafe is not yet implemented (Phase 3)",
            "post_url": "",
        }

    def manage_cafe_list(
        self,
        action: str,
        cafe_info: Optional[Dict] = None,
    ) -> List[Dict]:
        """카페 목록 관리 (추가/삭제/조회)

        Args:
            action: 'add', 'remove', 'list' 중 하나
            cafe_info: action이 'add'/'remove'일 때 카페 정보
                       {'name': str, 'url': str, 'topics': List[str]}

        Returns:
            현재 카페 목록

        TODO: 영구 저장소(DB 또는 config 파일) 연동 예정
        TODO: 카페별 활성화/비활성화 토글 기능 예정
        """
        if action == "add" and cafe_info:
            name = cafe_info.get("name", "")
            if name and not any(c["name"] == name for c in self._cafe_list):
                self._cafe_list.append(cafe_info)
                logger.info(f"NaverCafeManager: added cafe '{name}'")
        elif action == "remove" and cafe_info:
            name = cafe_info.get("name", "")
            self._cafe_list = [
                c for c in self._cafe_list if c.get("name") != name]
            logger.info(f"NaverCafeManager: removed cafe '{name}'")
        elif action == "list":
            logger.info(
                f"NaverCafeManager: {len(self._cafe_list)} cafes in list")
        else:
            logger.warning(
                f"NaverCafeManager.manage_cafe_list: unknown action '{action}'")

        return self._cafe_list
