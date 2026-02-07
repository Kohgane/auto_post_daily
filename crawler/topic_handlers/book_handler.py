# -*- coding: utf-8 -*-
"""
Book Handler - 책 크롤링 (Google Books)
"""
import logging
import random
from typing import List, Dict, Tuple

from crawler.topic_handlers.base import (
    RSS_FEEDS, CRAWL_MULTIPLIER,
    fetch_rss_articles, update_crawl_stats, enrich_with_behind_stories
)

logger = logging.getLogger(__name__)

# API 클라이언트 import
try:
    from crawler.api_clients import BookClient
    API_CLIENTS_AVAILABLE = True
except ImportError:
    API_CLIENTS_AVAILABLE = False


def crawl_book(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """책 주제 크롤링"""
    logger.info(f"[{topic}] Starting book crawl...")
    
    if API_CLIENTS_AVAILABLE:
        try:
            client = BookClient()
            
            # 다양한 검색어
            queries = [
                "fiction novel 2024",
                "nonfiction biography 2024",
                "mystery thriller bestseller",
                "self improvement motivation",
                "business leadership",
                "psychology self help",
            ]
            
            random.shuffle(queries)
            all_books = []
            
            for query in queries[:6]:
                try:
                    logger.info(f"[{topic}] Trying query: '{query}'")
                    books = client.search_books(query, limit=25)
                    if books:
                        all_books.extend(books)
                        logger.info(f"[{topic}] Query '{query}': got {len(books)} books")
                except Exception as e:
                    logger.warning(f"[{topic}] Query '{query}' failed: {e}")
                    continue
                
                if len(all_books) >= 100:
                    break
            
            if all_books:
                # 중복 제거
                seen = set()
                unique_books = []
                for book in all_books:
                    key = f"{book.get('title', '').lower()}|{book.get('author', '').lower()}"
                    if key not in seen:
                        seen.add(key)
                        unique_books.append(book)
                
                logger.info(f"[{topic}] After dedup: {len(unique_books)} books")
                
                # 중복 콘텐츠 필터
                try:
                    from crawler.used_content_tracker import filter_unused_content
                    unique_books = filter_unused_content(
                        unique_books, topic,
                        title_key="title",
                        author_key="authors",
                        year_key="published_date"
                    )
                except ImportError:
                    pass
                
                if unique_books:
                    articles = []
                    
                    for i, book in enumerate(unique_books[:3]):
                        title = book.get('title', 'Book')
                        authors = book.get('authors', [])
                        author_str = ', '.join(authors) if isinstance(authors, list) else str(authors)
                        description = book.get('description', '')
                        rating = book.get('average_rating', 0)
                        categories = book.get('categories', [])
                        
                        text = _generate_book_content(title, author_str, description, rating, categories)
                        
                        # 상품 키워드
                        book_goods_list = [
                            (f"{title} 책", f"{title} book"),
                            (f"{author_str} 저자", f"{author_str} author books"),
                            ("북스탠드", "book stand"),
                            ("독���등", "reading lamp"),
                            ("북마크", "bookmark set"),
                        ]
                        goods_idx = (i + abs(hash(title))) % len(book_goods_list)
                        
                        articles.append({
                            "url": book.get("info_link", ""),
                            "title": f"📚 {title}",
                            "text": text,
                            "description": description[:500] if description else f"Book review: {title}",
                            "images": [book.get("thumbnail")] if book.get("thumbnail") else [],
                            "og_image": book.get("thumbnail", ""),
                            "domain": "books.google.com",
                            "author": author_str,
                            "rating": rating,
                            "goods_keywords": book_goods_list[goods_idx],
                        })
                        logger.info(f"[{topic}] Built article {i+1}: {title}")
                    
                    if articles:
                        articles = enrich_with_behind_stories(articles, topic)
                        update_crawl_stats("googlebooks", 100, len(unique_books), len(articles), articles)
                        return articles, []
                        
        except Exception as e:
            logger.warning(f"BookClient failed: {e}")
            import traceback
            traceback.print_exc()
    
    # RSS 폴백
    logger.info(f"[{topic}] Trying Book RSS fallback...")
    try:
        feeds = RSS_FEEDS.get("book", [])
        if feeds:
            all_articles = []
            for feed_url in feeds[:3]:
                try:
                    articles = fetch_rss_articles(feed_url, max_articles=10)
                    all_articles.extend(articles)
                except:
                    continue
            
            if all_articles:
                articles = all_articles[:3]
                for i, art in enumerate(articles):
                    book_goods_list = [
                        ("베스트셀러", "bestseller books"),
                        ("독서등", "reading lamp"),
                        ("북마크", "bookmark set"),
                    ]
                    art["goods_keywords"] = book_goods_list[i % len(book_goods_list)]
                
                articles = enrich_with_behind_stories(articles, topic)
                update_crawl_stats("book_rss", 20, len(all_articles), len(articles), articles)
                return articles, []
                
    except Exception as e:
        logger.warning(f"Book RSS fallback failed: {e}")
    
    return [], []


def _generate_book_content(title: str, author: str, description: str, 
                          rating: float, categories: list) -> str:
    """책 콘텐츠 - 실제 내용 + 메타"""
    content = ""
    if description:
        content = description
    
    # 메타 정보
    meta = []
    if author:
        meta.append(f"Author: {author}")
    if categories:
        cat_str = ', '.join(categories[:3]) if isinstance(categories, list) else str(categories)
        if cat_str:
            meta.append(f"Genre: {cat_str}")
    if rating and rating > 0:
        meta.append(f"Rating: ⭐ {rating}/5")
    
    if meta:
        content += "\n\n" + " | ".join(meta)
    
    return content.strip()
