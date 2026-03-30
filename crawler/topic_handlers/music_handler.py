# -*- coding: utf-8 -*-
"""
Music Handler - 음악 크롤링 (YouTube) - Phase 3 강화
- YouTube description 분석 강화
- 아티스트 컨텍스트 (Wikipedia) 보충
- 음악 뉴스 RSS로 관련 기사 연결
"""
import logging
import re
from typing import Dict, List, Tuple

from crawler.topic_handlers.base import (
    CRAWL_MULTIPLIER,
    enrich_with_behind_stories,
    fetch_wikipedia_summary,
    is_classic_artist,
    update_crawl_stats,
)

logger = logging.getLogger(__name__)


def crawl_music(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """음악 주제 크롤링 - Phase 3 강화"""
    logger.info(f"[{topic}] Starting music crawl (Phase 3)...")

    try:
        from config.my_music import (
            get_random_tracks,
            get_track_count,
            get_track_with_details,
        )
        from crawler.used_content_tracker import (
            filter_unused_content,
            mark_content_used,
        )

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
                details = get_track_with_details(
                    track.get("video_id")) or track

                title = details.get("title", "") or track.get("title", "")
                artist = details.get("artist", "") or track.get("artist", "")
                channel = details.get(
                    "channel", "") or track.get("channel", "")
                song_title = details.get("song_title", "") or title
                description = details.get(
                    "description", "") or track.get("description", "")
                thumbnail = details.get("thumbnail") or track.get("thumbnail")

                if not artist and channel:
                    artist = channel.replace(" - Topic", "").strip()

                # ✅ Phase 3: 아티스트 컨텍스트 수집
                artist_context = _fetch_artist_context(artist)

                # ✅ Phase 3: YouTube description 정리
                clean_desc = _clean_youtube_description(description)

                # ✅ Phase 3: 깊이 있는 콘텐츠 생성
                text = _generate_music_content_v3(
                    song_title=song_title,
                    artist=artist,
                    description=clean_desc,
                    artist_context=artist_context,
                    is_classic=is_classic_artist(artist),
                )

                # 사용 표시
                mark_content_used(
                    title=song_title,
                    author=artist,
                    year=track.get("year", ""),
                    topic=topic,
                    url=track.get("url", "")
                )

                # 상품 키워드 - artist가 있으면 아티스트 관련 굿즈 포함, 없으면 일반 음악 기기
                if artist and len(artist.strip()) > 1:
                    music_goods_list = [
                        ("무선 노이즈캔슬링 헤드폰", "wireless noise cancelling headphones"),
                        ("LP 턴테이블", "vinyl record player turntable"),
                        (f"{artist.strip()} LP 앨범",
                         f"{artist.strip()} vinyl record"),
                        ("블루투스 포터블 스피커", "bluetooth portable speaker"),
                        ("인이어 무선 이어버드", "wireless in-ear earbuds"),
                    ]
                else:
                    music_goods_list = [
                        ("무선 노이즈캔슬링 헤드폰", "wireless noise cancelling headphones"),
                        ("LP 턴테이블", "vinyl record player turntable"),
                        ("블루투스 포터블 스피커", "bluetooth portable speaker"),
                        ("인이어 무선 이어버드", "wireless in-ear earbuds"),
                        ("하이파이 오디오 앰프", "hi-fi stereo amplifier"),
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
                logger.info(
                    f"[{topic}] Built article {i+1}: {artist} - {song_title} ({len(text)} chars)")

            if articles:
                articles = enrich_with_behind_stories(articles, topic)
                update_crawl_stats("youtube", request_count,
                                   len(tracks), len(articles), articles)
                return articles, []

    except ImportError as e:
        logger.warning(f"YouTube import failed: {e}")
    except Exception as e:
        logger.warning(f"YouTube failed: {e}")
        import traceback
        traceback.print_exc()

    return [], []


def _clean_youtube_description(description: str) -> str:
    """YouTube description에서 실제 콘텐츠만 추출 (링크/저작권 노이즈 제���)"""
    if not description:
        return ""

    lines = description.split("\n")
    clean_lines = []

    # 제거할 패턴들
    skip_patterns = [
        r'^https?://',           # URL만 있는 줄
        r'^#\w+',                # 해시태그만
        r'^\s*$',                # 빈 줄
        r'℗|©|®',               # 저작권 기호
        r'auto-generated',       # YouTube 자동생성
        r'provided to youtube',  # 배급사 안내
        r'released on:',         # 발매일 기계문구
        r'subscribe',            # 구독 유도
        r'follow.*on.*:',        # SNS 팔로우 안내
        r'official\s*(music\s*)?video',  # "Official Music Video" 단독
    ]

    for line in lines:
        line_stripped = line.strip()
        if not line_stripped:
            continue

        # 패턴 매칭 제외
        skip = False
        for pattern in skip_patterns:
            if re.search(pattern, line_stripped, re.IGNORECASE):
                skip = True
                break

        if not skip:
            # 줄 안에 URL 제거
            cleaned = re.sub(r'https?://\S+', '', line_stripped).strip()
            if len(cleaned) > 10:
                clean_lines.append(cleaned)

    return "\n".join(clean_lines[:30])  # 최대 30줄


def _fetch_artist_context(artist: str) -> str:
    """아티스트 Wikipedia 요약 크롤"""
    if not artist:
        return ""

    try:
        # Wikipedia 검색
        wiki_summary = fetch_wikipedia_summary(f"{artist} musician")
        if wiki_summary and len(wiki_summary) > 50:
            return wiki_summary[:800]

        wiki_summary = fetch_wikipedia_summary(artist)
        if wiki_summary and len(wiki_summary) > 50:
            return wiki_summary[:800]

    except Exception as e:
        logger.debug(f"Artist context fetch failed for {artist}: {e}")

    return ""


def _generate_music_content_v3(
    song_title: str, artist: str, description: str,
    artist_context: str, is_classic: bool,
) -> str:
    """Phase 3: 깊이 있는 음악 콘텐츠 생성"""

    sections = []

    # 1. 곡 소개
    if artist and song_title:
        if is_classic:
            sections.append(f"🎵 {artist} — \"{song_title}\"")
            sections.append(
                f"{artist} is one of the most influential artists in music history.")
        else:
            sections.append(f"🎵 {artist} — \"{song_title}\"")

    # 2. YouTube description (정리된 버전)
    if description:
        sections.append(f"\n{description}")

    # 3. 아티스트 컨텍스트 (Wikipedia)
    if artist_context:
        sections.append(f"\n--- About {artist} ---")
        sections.append(artist_context)

    # 4. 메타 정보
    meta = []
    if artist:
        meta.append(f"Artist: {artist}")
    if song_title:
        meta.append(f"Track: {song_title}")
    if is_classic:
        meta.append("Category: Classic / Legend")
    else:
        meta.append("Category: Trending / Contemporary")

    if meta:
        sections.append("\n" + " | ".join(meta))

    content = "\n".join(sections)
    logger.info(
        f"Music content generated: {len(content)} chars for {artist} - {song_title}")
    return content.strip()
