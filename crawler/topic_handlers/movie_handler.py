# -*- coding: utf-8 -*-
"""
Movie Handler - 영화 크롤링 (TMDB)
"""
import logging
import random
from typing import List, Dict, Tuple

from crawler.topic_handlers.base import (
    CRAWL_MULTIPLIER, LEGEND_DIRECTORS,
    update_crawl_stats, is_classic_movie, enrich_with_behind_stories
)

logger = logging.getLogger(__name__)


def crawl_movie(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """영화 주제 크롤링"""
    logger.info(f"[{topic}] Starting movie crawl...")
    
    try:
        from config.my_movies import get_random_movies, get_movie_details
        from crawler.used_content_tracker import filter_unused_content, mark_content_used
        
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
                details = get_movie_details(movie.get("id")) or movie
                
                title = details.get("title", "") or movie.get("title", "")
                director = details.get("director", "") or movie.get("director", "")
                year = details.get("year", "") or movie.get("year", "")
                overview = details.get("overview", "") or movie.get("overview", "")
                genres = details.get("genres", []) or movie.get("genres", [])
                cast = details.get("cast", []) or movie.get("cast", [])
                vote_average = details.get("vote_average", 0)
                poster = details.get("poster", "") or movie.get("poster", "")
                backdrop = details.get("backdrop", "") or movie.get("backdrop", "")
                
                text = _generate_movie_content(
                    title, director, year, overview, genres, cast, vote_average
                )
                
                # 사용 표시
                mark_content_used(
                    title=title,
                    author=director,
                    year=year,
                    topic=topic,
                    url=movie.get("url", "")
                )
                
                # 상품 키워드
                movie_goods_list = [
                    (f"{title} 블루레이", f"{title} blu-ray"),
                    (f"{title} 포스터", f"{title} poster"),
                    (f"{title} OST", f"{title} soundtrack"),
                    ("홈시어터 프로젝터", "home theater projector"),
                    ("팝콘 메이커", "popcorn maker"),
                ]
                goods_idx = (i + abs(hash(title))) % len(movie_goods_list)
                
                article_data = {
                    "url": movie.get("url", "") or f"https://www.themoviedb.org/movie/{movie.get('id', '')}",
                    "title": f"{title} ({year})" if year else title,
                    "text": text,
                    "description": overview[:500] if overview else f"Movie review: {title}",
                    "images": [poster] if poster else ([backdrop] if backdrop else []),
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
                logger.info(f"[{topic}] Built article {i+1}: {title} ({year})")
            
            if articles:
                articles = enrich_with_behind_stories(articles, topic)
                update_crawl_stats("tmdb", request_count, len(movies), len(articles), articles)
                return articles, []
                
    except ImportError as e:
        logger.warning(f"TMDB import failed: {e}")
    except Exception as e:
        logger.warning(f"TMDB failed: {e}")
        import traceback
        traceback.print_exc()
    
    return [], []


def _generate_movie_content(title: str, director: str, year: str, 
                           overview: str, genres: list, cast: list, 
                           vote_average: float) -> str:
    """영화 콘텐츠 - 실제 내용 + 메타"""
    content = ""
    if overview:
        content = overview
    
    # 메타 정보
    meta = []
    if director:
        meta.append(f"Director: {director}")
    if year:
        meta.append(f"Year: {year}")
    if genres:
        genre_str = ', '.join(genres[:3]) if isinstance(genres, list) else str(genres)
        meta.append(f"Genre: {genre_str}")
    if cast:
        cast_str = ', '.join(cast[:5]) if isinstance(cast, list) else str(cast)
        meta.append(f"Cast: {cast_str}")
    if vote_average and vote_average > 0:
        meta.append(f"Rating: ⭐ {vote_average}/10")
    
    if meta:
        content += "\n\n" + " | ".join(meta)
    
    return content.strip()
