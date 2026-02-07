# -*- coding: utf-8 -*-
"""
Music Handler - 음악 크롤링 (YouTube)
"""
import re
import logging
import random
from typing import List, Dict, Tuple

from crawler.topic_handlers.base import (
    CRAWL_MULTIPLIER, LEGEND_ARTISTS,
    update_crawl_stats, is_classic_artist, enrich_with_behind_stories
)

logger = logging.getLogger(__name__)


def crawl_music(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """음악 주제 크롤링"""
    logger.info(f"[{topic}] Starting music crawl...")
    
    try:
        from config.my_music import get_random_tracks, get_track_with_details, get_track_count
        from crawler.used_content_tracker import filter_unused_content, mark_content_used
        
        total = get_track_count()
        logger.info(f"[{topic}] Total tracks: {total}")
        
        request_count = int(125 * CRAWL_MULTIPLIER)
        
        tracks = get_random_tracks(request_count)
        logger.info(f"[{topic}] Got {len(tracks)} tracks")
        
        # 중복 필터링
        tracks = filter_unused_content(
            tracks, topic,
            title_key="title",
            author_key="artist",
            year_key="year"
        )
        logger.info(f"[{topic}] After dedup: {len(tracks)} tracks")
        
        if tracks:
            articles = []
            
            for i, track in enumerate(tracks[:3]):
                details = get_track_with_details(track.get("video_id")) or track
                
                title = details.get("title", "") or track.get("title", "")
                artist = details.get("artist", "") or track.get("artist", "")
                channel = details.get("channel", "") or track.get("channel", "")
                song_title = details.get("song_title", "") or title
                description = details.get("description", "") or track.get("description", "")
                thumbnail = details.get("thumbnail") or track.get("thumbnail")
                
                if not artist and channel:
                    artist = channel.replace(" - Topic", "").strip()
                
                text = _generate_music_content(song_title, artist, description)
                
                # 사용 표시
                mark_content_used(
                    title=song_title,
                    author=artist,
                    year=track.get("year", ""),
                    topic=topic,
                    url=track.get("url", "")
                )
                
                # 상품 키워드
                music_goods_list = [
                    (f"{artist} LP 앨범", f"{artist} vinyl record"),
                    (f"{artist} 포스터", f"{artist} poster"),
                    ("블루투스 스피커", "Bluetooth speaker"),
                    ("노이즈 캔슬링 헤드폰", "noise canceling headphones"),
                    ("LP 턴테이블", "vinyl record player"),
                ]
                goods_idx = (i + abs(hash(song_title))) % len(music_goods_list)
                
                article_data = {
                    "url": details.get("url", "") or track.get("url", ""),
                    "title": f"{artist} - {song_title}" if artist else song_title,
                    "text": text,
                    "description": description[:500] if description else f"🎵 {artist} - {song_title}",
                    "images": [thumbnail] if thumbnail else [],
                    "og_image": thumbnail or "",
                    "domain": "youtube.com",
                    "embed_url": details.get("embed_url", "") or track.get("embed_url", ""),
                    "artist": artist,
                    "song_title": song_title,
                    "category": "classic" if is_classic_artist(artist) else "trending",
                    "goods_keywords": music_goods_list[goods_idx],
                }
                articles.append(article_data)
                logger.info(f"[{topic}] Built article {i+1}: {artist} - {song_title}")
            
            if articles:
                articles = enrich_with_behind_stories(articles, topic)
                update_crawl_stats("youtube", request_count, len(tracks), len(articles), articles)
                return articles, []
                
    except ImportError as e:
        logger.warning(f"YouTube import failed: {e}")
    except Exception as e:
        logger.warning(f"YouTube failed: {e}")
        import traceback
        traceback.print_exc()
    
    return [], []


def _generate_music_content(song_title: str, artist: str, description: str) -> str:
    """음악 콘텐츠 - 실제 내용 + 메타"""
    content = ""
    if description:
        content = description
    
    # 메타 정보
    meta = []
    if artist:
        meta.append(f"Artist: {artist}")
    if song_title:
        meta.append(f"Track: {song_title}")
    
    if meta:
        content += "\n\n" + " | ".join(meta)
    
    return content.strip()
