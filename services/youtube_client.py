# -*- coding: utf-8 -*-
"""
YouTube Data API v3 클라이언트
주제별 인기 YouTube 영상 검색 및 임베드 링크 생성
환경 변수: YOUTUBE_API_KEY
"""
import logging
import os
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

# 주제별 YouTube 검색 키워드 매핑
TOPIC_YOUTUBE_QUERIES: Dict[str, str] = {
    "k-beauty": "K-beauty skincare tutorial",
    "k-cafe": "Korean cafe vlog",
    "fashion": "fashion trends lookbook",
    "book": "book review bestseller",
    "music": "music review album",
    "movie": "movie review trailer",
    "blockchain": "crypto blockchain explained",
    "economy": "economy market analysis",
    "it-tech": "technology review gadget",
    "international-affairs": "world news analysis",
    "coffee": "coffee brewing guide",
    "photo": "photography tips tutorial",
    "travel": "travel vlog destination",
    "living": "home decor interior design",
    "health": "health wellness tips",
    "self-improvement": "self improvement motivation",
}


def _get_api_key() -> Optional[str]:
    return os.getenv("YOUTUBE_API_KEY", "").strip() or None


def search_videos(
    query: str,
    max_results: int = 5,
    order: str = "relevance",
    video_duration: str = "medium",
) -> List[Dict]:
    """YouTube 영상 검색

    Args:
        query: 검색어
        max_results: 최대 결과 수 (기본 5)
        order: 정렬 방식 ('relevance', 'viewCount', 'date', 'rating')
        video_duration: 영상 길이 ('short' <4분, 'medium' 4-20분, 'long' >20분)

    Returns:
        List of dicts with keys: video_id, title, channel, thumbnail, embed_url, watch_url
    """
    api_key = _get_api_key()
    if not api_key:
        logger.debug("YOUTUBE_API_KEY not set, skipping YouTube search")
        return []

    try:
        from googleapiclient.discovery import build

        yt = build("youtube", "v3", developerKey=api_key)
        request = yt.search().list(
            part="snippet",
            q=query,
            type="video",
            maxResults=max_results,
            order=order,
            videoDuration=video_duration,
            safeSearch="moderate",
        )
        response = request.execute()

        results = []
        for item in response.get("items", []):
            video_id = item.get("id", {}).get("videoId", "")
            snippet = item.get("snippet", {})
            if not video_id:
                continue
            results.append({
                "video_id": video_id,
                "title": snippet.get("title", ""),
                "channel": snippet.get("channelTitle", ""),
                "thumbnail": snippet.get("thumbnails", {}).get("high", {}).get("url", ""),
                "description": snippet.get("description", "")[:200],
                "published_at": snippet.get("publishedAt", ""),
                "embed_url": f"https://www.youtube.com/embed/{video_id}",
                "watch_url": f"https://www.youtube.com/watch?v={video_id}",
            })

        logger.info(f"YouTube search '{query}': {len(results)} videos found")
        return results

    except Exception as e:
        logger.warning(f"YouTube search failed for '{query}': {e}")
        return []


def get_topic_videos(topic: str, max_results: int = 3) -> List[Dict]:
    """주제에 맞는 YouTube 인기 영상 검색

    Args:
        topic: 주제 키 (e.g. 'k-beauty', 'movie')
        max_results: 최대 결과 수 (기본 3)

    Returns:
        List of video dicts
    """
    query = TOPIC_YOUTUBE_QUERIES.get(topic.lower(), topic.replace("-", " "))
    return search_videos(query, max_results=max_results, order="viewCount")


def build_video_embed_html(video: Dict, width: str = "100%", height: str = "315") -> str:
    """YouTube 영상 임베드 HTML 생성

    Args:
        video: search_videos() 결과 딕셔너리
        width: iframe 너비 (기본 '100%')
        height: iframe 높이 px (기본 '315')

    Returns:
        Embed HTML string
    """
    embed_url = video.get("embed_url", "")
    title = video.get("title", "YouTube Video")
    channel = video.get("channel", "")

    if not embed_url:
        return ""

    return f'''
<div style="margin:24px 0;text-align:center;">
  <iframe
    width="{width}"
    height="{height}"
    src="{embed_url}?rel=0&modestbranding=1"
    title="{title}"
    frameborder="0"
    allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
    allowfullscreen
    style="border-radius:12px;max-width:720px;">
  </iframe>
  <p style="font-size:13px;color:#666;margin-top:8px;">
    📺 <a href="{video.get('watch_url', '#')}" target="_blank" rel="noopener noreferrer"
       style="color:#1976D2;">{title[:60]}</a>
    {f"· {channel}" if channel else ""}
  </p>
</div>
'''


def build_topic_video_section(topic: str, max_videos: int = 2) -> str:
    """주제별 YouTube 영상 섹션 HTML 생성

    Args:
        topic: 주제 키
        max_videos: 포함할 영상 수 (기본 2)

    Returns:
        HTML string (영상 없으면 빈 문자열)
    """
    videos = get_topic_videos(topic, max_results=max_videos)
    if not videos:
        return ""

    embeds = "".join(build_video_embed_html(v) for v in videos)
    topic_name = topic.replace("-", " ").title()

    return f'''
<section style="margin:50px 0;padding:30px;background:linear-gradient(135deg,#f9f9f9,#ececec);border-radius:20px;">
  <h2 style="font-size:22px;text-align:center;margin:0 0 20px 0;color:#333;">
    🎬 Related Videos: {topic_name}
  </h2>
  {embeds}
</section>
'''
