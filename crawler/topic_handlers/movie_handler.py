# -*- coding: utf-8 -*-
"""
Movie Handler - 영화 크롤링 (TMDB) - Phase 3 강화
- get_movie_with_details() 사용 (비하인드 스토리, 리뷰, 제작비 포함)
- 유사 영화 / 감독 필모그래피 / 깊이 있는 분석 콘텐츠
"""
import logging
import os
from typing import Dict, List, Tuple

import requests

from crawler.topic_handlers.base import (
    CRAWL_MULTIPLIER,
    enrich_with_behind_stories,
    is_classic_movie,
    update_crawl_stats,
)

logger = logging.getLogger(__name__)

TMDB_API_KEY = os.getenv("TMDB_API_KEY", "")
TMDB_BASE_URL = "https://api.themoviedb.org/3"


def crawl_movie(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """영화 주제 크롤링 - Phase 3 강화"""
    logger.info(f"[{topic}] Starting movie crawl (Phase 3)...")

    try:
        from config.my_movies import get_movie_with_details, get_random_movies
        from crawler.used_content_tracker import (
            filter_unused_content,
            mark_content_used,
        )

        request_count = int(125 * CRAWL_MULTIPLIER)

        movies = get_random_movies(request_count)
        logger.info(f"[{topic}] Got {len(movies)} movies")

        # 중복 필터링
        movies = filter_unused_content(
            movies, topic,
            title_key="title",
            author_key="director",
            year_key="year"
        )
        logger.info(f"[{topic}] After dedup: {len(movies)} movies")

        if movies:
            articles = []

            for i, movie in enumerate(movies[:3]):
                # ✅ Phase 3: get_movie_with_details() 사용 (비하인드, 리뷰, 제작비 포함)
                details = get_movie_with_details(movie.get("id")) or movie

                title = details.get("title", "") or movie.get("title", "")
                director = details.get(
                    "director", "") or movie.get("director", "")
                year = details.get("year", "") or movie.get("year", "")
                overview = details.get(
                    "overview", "") or movie.get("overview", "")
                genres = details.get("genres", []) or movie.get("genres", [])
                cast = details.get("cast", []) or movie.get("cast", [])
                vote_average = details.get(
                    "rating", 0) or details.get("vote_average", 0)
                poster = details.get("poster", "") or movie.get("poster", "")
                backdrop = details.get(
                    "backdrop", "") or movie.get("backdrop", "")

                # ✅ Phase 3: 추가 데이터 수집
                behind_the_scenes = details.get("behind_the_scenes", "")
                trivia = details.get("trivia", [])
                tagline = details.get("tagline", "")
                runtime = details.get("runtime", 0)
                budget = details.get("budget", 0)
                revenue = details.get("revenue", 0)
                reviews = details.get("reviews", [])

                # ✅ Phase 3: 유사 영화 + 감독 필모그래피
                similar_movies = _fetch_similar_movies(movie.get("id"))
                director_filmography = _fetch_director_filmography(
                    director, movie.get("id"))

                # ✅ Phase 3: 깊이 있는 콘텐츠 생성
                text = _generate_movie_content_v3(
                    title=title,
                    director=director,
                    year=year,
                    overview=overview,
                    genres=genres,
                    cast=cast,
                    vote_average=vote_average,
                    tagline=tagline,
                    runtime=runtime,
                    budget=budget,
                    revenue=revenue,
                    behind_the_scenes=behind_the_scenes,
                    trivia=trivia,
                    reviews=reviews,
                    similar_movies=similar_movies,
                    director_filmography=director_filmography,
                )

                # 사용 표시
                mark_content_used(
                    title=title,
                    author=director,
                    year=year,
                    topic=topic,
                    url=movie.get("url", "")
                )

                # 이미지 수집
                images = []
                if poster:
                    images.append(poster)
                if backdrop and backdrop != poster:
                    images.append(backdrop)

                # 상품 키워드 - 실물 상품 우선, 영화 관련 굿즈는 보조
                movie_goods_list = [
                    ("홈시어터 빔프로젝터", "home theater projector"),
                    ("4K 스트리밍 스틱", "4K streaming stick HDMI"),
                    ("팝콘 메이커", "popcorn maker machine"),
                    (f"{title} 블루레이", f"{title} blu-ray"),
                    (f"{title} 포스터", f"{title} movie poster"),
                ]
                goods_idx = (i + abs(hash(title))) % len(movie_goods_list)

                article_data = {
                    "url": movie.get("url", "") or f"https://www.themoviedb.org/movie/{movie.get('id', '')}",
                    "title": f"{title} ({year})" if year else title,
                    "text": text,
                    "description": overview[:500] if overview else f"Movie review: {title}",
                    "images": images,
                    "og_image": poster or backdrop or "",
                    "domain": "themoviedb.org",
                    "director": director,
                    "movie_title": title,
                    "year": year,
                    "genres": genres,
                    "cast": cast,
                    "vote_average": vote_average,
                    "category": "classic" if is_classic_movie(title, director, year) else "trending",
                    "goods_keywords": movie_goods_list[goods_idx],
                }
                articles.append(article_data)
                logger.info(
                    f"[{topic}] Built article {i+1}: {title} ({year}) - {len(text)} chars")

            if articles:
                articles = enrich_with_behind_stories(articles, topic)
                update_crawl_stats("tmdb", request_count, len(
                    movies), len(articles), articles)
                return articles, []

    except ImportError as e:
        logger.warning(f"TMDB import failed: {e}")
    except Exception as e:
        logger.warning(f"TMDB failed: {e}")
        import traceback
        traceback.print_exc()

    return [], []


def _fetch_similar_movies(movie_id: int) -> List[Dict]:
    """유사 영화 가져오기"""
    if not TMDB_API_KEY or not movie_id:
        return []

    try:
        url = f"{TMDB_BASE_URL}/movie/{movie_id}/similar"
        params = {"api_key": TMDB_API_KEY, "language": "en-US", "page": 1}
        resp = requests.get(url, params=params, timeout=10)
        if resp.status_code == 200:
            results = resp.json().get("results", [])[:5]
            return [
                {
                    "title": m.get("title", ""),
                    "year": m.get("release_date", "")[:4] if m.get("release_date") else "",
                    "rating": m.get("vote_average", 0),
                }
                for m in results if m.get("title")
            ]
    except Exception as e:
        logger.debug(f"Similar movies fetch failed: {e}")

    return []


def _fetch_director_filmography(director: str, exclude_movie_id: int = None) -> List[Dict]:
    """감독 필모그래피 (TMDB person search → movie credits)"""
    if not TMDB_API_KEY or not director:
        return []

    try:
        # 감독 검색
        search_url = f"{TMDB_BASE_URL}/search/person"
        params = {"api_key": TMDB_API_KEY,
                  "query": director, "language": "en-US"}
        resp = requests.get(search_url, params=params, timeout=10)
        if resp.status_code != 200:
            return []

        results = resp.json().get("results", [])
        if not results:
            return []

        person_id = results[0].get("id")

        # 감독의 영화 크레딧
        credits_url = f"{TMDB_BASE_URL}/person/{person_id}/movie_credits"
        params = {"api_key": TMDB_API_KEY, "language": "en-US"}
        resp = requests.get(credits_url, params=params, timeout=10)
        if resp.status_code != 200:
            return []

        crew = resp.json().get("crew", [])
        directed = [
            c for c in crew
            if c.get("job") == "Director" and c.get("id") != exclude_movie_id
        ]
        # 인기순 정렬 → 상위 5개
        directed.sort(key=lambda x: x.get("popularity", 0), reverse=True)

        return [
            {
                "title": m.get("title", ""),
                "year": m.get("release_date", "")[:4] if m.get("release_date") else "",
                "rating": m.get("vote_average", 0),
            }
            for m in directed[:5] if m.get("title")
        ]

    except Exception as e:
        logger.debug(f"Director filmography fetch failed: {e}")

    return []


def _generate_movie_content_v3(
    title: str, director: str, year: str, overview: str,
    genres: list, cast: list, vote_average: float,
    tagline: str, runtime: int, budget: int, revenue: int,
    behind_the_scenes: str, trivia: list, reviews: list,
    similar_movies: list, director_filmography: list,
) -> str:
    """Phase 3: 깊이 있는 영화 콘텐츠 생성"""

    sections = []

    # 1. 태그라인 + 개요
    if tagline:
        sections.append(f'"{tagline}"')
    if overview:
        sections.append(f"\n{overview}")

    # 2. 핵심 정보
    meta_parts = []
    if director:
        meta_parts.append(f"Directed by {director}")
    if year:
        meta_parts.append(f"Released in {year}")
    if genres:
        genre_str = ", ".join(genres[:4]) if isinstance(
            genres, list) else str(genres)
        meta_parts.append(f"Genre: {genre_str}")
    if runtime and runtime > 0:
        hours = runtime // 60
        mins = runtime % 60
        meta_parts.append(
            f"Runtime: {hours}h {mins}m" if hours else f"Runtime: {mins} min")
    if vote_average and vote_average > 0:
        meta_parts.append(f"Rating: ⭐ {vote_average:.1f}/10")
    if meta_parts:
        sections.append("\n" + " | ".join(meta_parts))

    # 3. 출연진
    if cast:
        cast_str = ", ".join(cast[:7]) if isinstance(cast, list) else str(cast)
        sections.append(f"\nStarring: {cast_str}")

    # 4. 제작 비하인드
    if behind_the_scenes:
        sections.append(f"\n--- Behind the Scenes ---\n{behind_the_scenes}")

    # 5. 제작비/수익
    if budget and budget > 0:
        budget_str = f"Production Budget: ${budget:,}"
        if revenue and revenue > 0:
            profit = revenue - budget
            roi = (profit / budget * 100) if budget > 0 else 0
            budget_str += f" | Box Office: ${revenue:,}"
            if profit > 0:
                budget_str += f" (Profit: ${profit:,}, ROI: {roi:.0f}%)"
            else:
                budget_str += f" (Loss: ${abs(profit):,})"
        sections.append(f"\n{budget_str}")

    # 6. 트리비아
    if trivia:
        sections.append("\n--- Trivia ---")
        for t in trivia[:3]:
            sections.append(f"• {t}")

    # 7. 리뷰
    if reviews:
        sections.append("\n--- Reviews ---")
        for r in reviews[:2]:
            author = r.get("author", "Anonymous")
            content = r.get("content", "")[:400]
            if content:
                sections.append(f'"{content}..." — {author}')

    # 8. 감독 필모그래피
    if director_filmography:
        sections.append(f"\n--- More from {director} ---")
        for m in director_filmography[:5]:
            line = f"• {m['title']}"
            if m.get("year"):
                line += f" ({m['year']})"
            if m.get("rating") and m["rating"] > 0:
                line += f" ⭐ {m['rating']:.1f}"
            sections.append(line)

    # 9. 유사 영화 추천
    if similar_movies:
        sections.append("\n--- Similar Movies ---")
        for m in similar_movies[:5]:
            line = f"• {m['title']}"
            if m.get("year"):
                line += f" ({m['year']})"
            if m.get("rating") and m["rating"] > 0:
                line += f" ⭐ {m['rating']:.1f}"
            sections.append(line)

    content = "\n".join(sections)
    logger.info(f"Movie content generated: {len(content)} chars for {title}")
    return content.strip()
