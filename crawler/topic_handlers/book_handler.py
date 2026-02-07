# -*- coding: utf-8 -*-
"""
Book 토픽 전용 크롤러 - 특정 책에 대해 깊이 파고들기
"""
import logging
import requests
from typing import List, Dict, Tuple

from crawler.topic_handlers.base import (
    fetch_rss_articles,
    fetch_wikipedia_summary,
    fetch_reddit_content,
    update_crawl_stats,
    enrich_with_behind_stories,
    _blur_personal_info,
    GLOBAL_EXCLUDE_KEYWORDS,
)

logger = logging.getLogger(__name__)

GOOGLE_BOOKS_API = "https://www.googleapis.com/books/v1/volumes"


def crawl_book(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """책 크롤링 - 특정 책에 대해 깊이 파고들기"""
    logger.info(f"[{topic}] Starting book crawl...")
    
    articles = []
    
    # 1. 최신 베스트셀러/트렌딩 책 검색
    search_queries = [
        "bestseller 2026",
        "new release book",
        "trending fiction",
        "popular nonfiction",
    ]
    
    for query in search_queries:
        try:
            books = _fetch_google_books(query, max_results=10)
            
            for book in books:
                if len(articles) >= 3:
                    break
                
                # 책 정보 추출
                title = book.get("title", "")
                authors = book.get("authors", [])
                description = book.get("description", "")
                
                if not title or not description or len(description) < 100:
                    continue
                
                # 🔥 이 책에 대해 깊이 파고들기
                content = _build_deep_book_content(book)
                
                if len(content) < 2000:
                    continue
                
                articles.append({
                    "url": book.get("infoLink", ""),
                    "title": f"📚 {title}",
                    "text": content,
                    "description": description[:500],
                    "images": [book.get("thumbnail", "")] if book.get("thumbnail") else [],
                    "og_image": book.get("thumbnail", ""),
                    "domain": "books.google.com",
                    "author": ", ".join(authors) if authors else "",
                    "goods_keywords": [(f"{title} 책", title), ("베스트셀러", "bestseller book")],
                })
                
        except Exception as e:
            logger.debug(f"Google Books failed: {query} - {e}")
            continue
        
        if len(articles) >= 3:
            break
    
    if articles:
        update_crawl_stats("googlebooks", 100, len(articles) * 10, len(articles), articles)
        return articles, []
    
    # 폴백: RSS
    return _crawl_book_rss(topic)


def _fetch_google_books(query: str, max_results: int = 10) -> List[Dict]:
    """Google Books API로 책 정보 가져오기"""
    books = []
    
    try:
        params = {
            "q": query,
            "maxResults": max_results,
            "orderBy": "relevance",
            "langRestrict": "en",
        }
        
        resp = requests.get(GOOGLE_BOOKS_API, params=params, timeout=15)
        if resp.status_code == 200:
            data = resp.json()
            
            for item in data.get("items", []):
                vol = item.get("volumeInfo", {})
                
                book = {
                    "title": vol.get("title", ""),
                    "authors": vol.get("authors", []),
                    "publisher": vol.get("publisher", ""),
                    "publishedDate": vol.get("publishedDate", ""),
                    "description": vol.get("description", ""),
                    "pageCount": vol.get("pageCount", 0),
                    "categories": vol.get("categories", []),
                    "averageRating": vol.get("averageRating", 0),
                    "ratingsCount": vol.get("ratingsCount", 0),
                    "thumbnail": vol.get("imageLinks", {}).get("thumbnail", ""),
                    "infoLink": vol.get("infoLink", ""),
                    "previewLink": vol.get("previewLink", ""),
                }
                
                books.append(book)
                
    except Exception as e:
        logger.debug(f"Google Books API error: {e}")
    
    return books


def _build_deep_book_content(book: Dict) -> str:
    """책 하나에 대해 깊이 있는 콘텐츠 생성"""
    title = book.get("title", "")
    authors = book.get("authors", [])
    description = book.get("description", "")
    publisher = book.get("publisher", "")
    published_date = book.get("publishedDate", "")
    page_count = book.get("pageCount", 0)
    categories = book.get("categories", [])
    rating = book.get("averageRating", 0)
    ratings_count = book.get("ratingsCount", 0)
    
    author_str = ", ".join(authors) if authors else "Unknown Author"
    category_str = ", ".join(categories) if categories else "General"
    
    parts = []
    
    # ===== 1. 제목과 기본 정보 =====
    parts.append(f"# {title}\n\n")
    parts.append(f"**Author:** {author_str}\n\n")
    
    if publisher:
        parts.append(f"**Publisher:** {publisher}\n\n")
    if published_date:
        parts.append(f"**Published:** {published_date}\n\n")
    if page_count:
        parts.append(f"**Pages:** {page_count}\n\n")
    if categories:
        parts.append(f"**Genre:** {category_str}\n\n")
    if rating:
        parts.append(f"**Rating:** ⭐ {rating}/5 ({ratings_count} reviews)\n\n")
    
    # ===== 2. 책 소개 (Overview) =====
    parts.append("---\n\n## 📖 About This Book\n\n")
    parts.append(f"{description}\n\n")
    
    # ===== 3. 저자 정보 (Wikipedia) =====
    if authors:
        try:
            author_wiki = fetch_wikipedia_summary(authors[0])
            if author_wiki and len(author_wiki) > 150:
                parts.append(f"---\n\n## ✍️ About the Author: {authors[0]}\n\n")
                parts.append(f"{author_wiki}\n\n")
        except:
            pass
    
    # ===== 4. 독자 반응 (Reddit) =====
    try:
        reactions = fetch_reddit_content(f"{title} book review", limit=5)
        if reactions:
            parts.append("---\n\n## 💬 Reader Reviews & Discussions\n\n")
            parts.append("What readers are saying:\n\n")
            
            for i, reaction in enumerate(reactions):
                clean = _blur_personal_info(reaction[:500])
                parts.append(f"**Reader {i+1}:**\n> _{clean}_\n\n")
    except:
        pass
    
    # ===== 5. 이 책을 읽어야 하는 이유 =====
    parts.append("---\n\n## 🎯 Why Read This Book?\n\n")
    
    reasons = _generate_reading_reasons(book)
    for reason in reasons:
        parts.append(f"- {reason}\n")
    parts.append("\n")
    
    # ===== 6. 비슷한 책 추천 =====
    try:
        similar_books = _fetch_similar_books(title, authors[0] if authors else "")
        if similar_books:
            parts.append("---\n\n## 📚 If You Liked This, You'll Also Enjoy\n\n")
            
            for sb in similar_books[:3]:
                sb_title = sb.get("title", "")
                sb_authors = ", ".join(sb.get("authors", []))
                sb_desc = sb.get("description", "")[:300]
                
                parts.append(f"### {sb_title}\n")
                parts.append(f"**By:** {sb_authors}\n\n")
                parts.append(f"{sb_desc}...\n\n")
    except:
        pass
    
    # ===== 7. 구매/읽기 정보 =====
    parts.append("---\n\n## 🛒 Where to Get This Book\n\n")
    parts.append(f"- **Google Books:** [Read/Buy]({book.get('infoLink', '#')})\n")
    parts.append(f"- **Preview:** [Sample Chapter]({book.get('previewLink', '#')})\n")
    parts.append("- Available at major bookstores and libraries\n\n")
    
    return "".join(parts)


def _generate_reading_reasons(book: Dict) -> List[str]:
    """책을 읽어야 하는 이유 생성"""
    reasons = []
    
    rating = book.get("averageRating", 0)
    ratings_count = book.get("ratingsCount", 0)
    categories = book.get("categories", [])
    
    if rating >= 4.0:
        reasons.append(f"Highly rated by readers (⭐ {rating}/5 from {ratings_count} reviews)")
    
    if categories:
        reasons.append(f"Perfect for fans of {categories[0]}")
    
    reasons.append("Offers fresh perspectives and insights")
    reasons.append("Engaging writing style that keeps you hooked")
    reasons.append("Thought-provoking themes relevant to today's world")
    
    return reasons[:4]


def _fetch_similar_books(title: str, author: str) -> List[Dict]:
    """비슷한 책 추천"""
    similar = []
    
    try:
        # 같은 저자의 다른 책
        if author:
            author_books = _fetch_google_books(f"inauthor:{author}", max_results=5)
            for book in author_books:
                if book.get("title", "").lower() != title.lower():
                    similar.append(book)
                    if len(similar) >= 2:
                        break
        
        # 비슷한 주제의 책
        topic_books = _fetch_google_books(f"similar to {title}", max_results=5)
        for book in topic_books:
            if book.get("title", "").lower() != title.lower():
                similar.append(book)
                if len(similar) >= 3:
                    break
                    
    except:
        pass
    
    return similar[:3]


def _crawl_book_rss(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """폴백: RSS로 책 뉴스 크롤링"""
    feeds = [
        "https://www.theguardian.com/books/rss",
        "https://lithub.com/feed/",
        "https://bookriot.com/feed/",
    ]
    
    articles = []
    
    for feed_url in feeds:
        try:
            feed_articles = fetch_rss_articles(feed_url, max_articles=10)
            articles.extend(feed_articles[:3])
            
            if len(articles) >= 5:
                break
        except:
            continue
    
    if articles:
        articles = enrich_with_behind_stories(articles[:3], topic)
        update_crawl_stats("book_rss", 30, len(articles), len(articles), articles)
    
    return articles[:3], []
