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
    
    # ===== 1. 기본 정보 =====
    parts.append(f"# {title}\n\n")
    parts.append(f"**저자 (Author):** {author_str}\n\n")
    
    if publisher:
        parts.append(f"**출판사 (Publisher):** {publisher}\n\n")
    if published_date:
        parts.append(f"**출간일 (Published):** {published_date}\n\n")
    if page_count:
        parts.append(f"**페이지 (Pages):** {page_count}p\n\n")
    if categories:
        parts.append(f"**장르 (Genre):** {category_str}\n\n")
    if rating:
        parts.append(f"**평점 (Rating):** ⭐ {rating}/5 ({ratings_count}개 리뷰)\n\n")
    
    # ===== 2. 책 소개 / 줄거리 =====
    parts.append("---\n\n## 📖 줄거리 및 소개 (About This Book)\n\n")
    parts.append(f"{description}\n\n")
    
    # 더 긴 설명이 있으면 추가
    if len(description) > 500:
        # 핵심 문장 강조
        sentences = description.split(". ")
        if len(sentences) > 3:
            parts.append("**핵심 포인트:**\n\n")
            for sent in sentences[:5]:
                if len(sent) > 30:
                    parts.append(f"- {sent}.\n")
            parts.append("\n")
    
    # ===== 3. 이 책의 주제 / 핵심 메시지 =====
    parts.append("---\n\n## 🎯 주제와 핵심 메시지 (Theme & Key Message)\n\n")
    themes = _extract_book_themes(book)
    for theme in themes:
        parts.append(f"- **{theme}**\n")
    parts.append("\n")
    
    # ===== 4. 저자 소개 (Wikipedia) =====
    if authors:
        try:
            author_wiki = fetch_wikipedia_summary(authors[0])
            if author_wiki and len(author_wiki) > 150:
                parts.append(f"---\n\n## ✍️ 저자 소개: {authors[0]}\n\n")
                parts.append(f"{author_wiki}\n\n")
                
                # 저자의 다른 작품
                other_works = _get_author_other_works(authors[0], title)
                if other_works:
                    parts.append("**저자의 다른 작품:**\n\n")
                    for work in other_works[:3]:
                        parts.append(f"- {work}\n")
                    parts.append("\n")
        except:
            pass
    
    # ===== 5. 독자 반응 / 리뷰 (Reddit) =====
    try:
        reactions = fetch_reddit_content(f'"{title}" book review', limit=5)
        if reactions:
            parts.append("---\n\n## 💬 독자 반응 및 리뷰 (Reader Reviews)\n\n")
            parts.append("이 책을 읽은 독자들의 생각:\n\n")
            
            for i, reaction in enumerate(reactions):
                clean = _blur_personal_info(reaction[:500])
                # 긍정/부정 키워드 체크
                sentiment = _detect_sentiment(clean)
                emoji = "👍" if sentiment == "positive" else "👎" if sentiment == "negative" else "💭"
                parts.append(f"**{emoji} 독자 {i+1}:**\n> _{clean}_\n\n")
    except:
        pass
    
    # ===== 6. 이 책을 추천하는 이유 =====
    parts.append("---\n\n## 🌟 이 책을 추천하는 이유 (Why Read This?)\n\n")
    reasons = _generate_reading_reasons(book)
    for i, reason in enumerate(reasons):
        parts.append(f"{i+1}. {reason}\n")
    parts.append("\n")
    
    # ===== 7. 이런 분께 추천 =====
    parts.append("---\n\n## 👥 이런 분께 추천합니다 (Who Should Read This?)\n\n")
    target_readers = _get_target_readers(book)
    for reader in target_readers:
        parts.append(f"- {reader}\n")
    parts.append("\n")
    
    # ===== 8. 인상적인 구절 / 명언 =====
    quotes = _get_book_quotes(title, authors[0] if authors else "")
    if quotes:
        parts.append("---\n\n## 💎 인상적인 구절 (Notable Quotes)\n\n")
        for quote in quotes[:3]:
            parts.append(f"> \"{quote}\"\n\n")
    
    # ===== 9. 비슷한 책 추천 =====
    try:
        similar_books = _fetch_similar_books(title, authors[0] if authors else "")
        if similar_books:
            parts.append("---\n\n## 📚 비슷한 책 추천 (Similar Books)\n\n")
            
            for sb in similar_books[:3]:
                sb_title = sb.get("title", "")
                sb_authors = ", ".join(sb.get("authors", []))
                sb_rating = sb.get("averageRating", 0)
                
                rating_str = f"⭐ {sb_rating}" if sb_rating else ""
                parts.append(f"- **{sb_title}** - {sb_authors} {rating_str}\n")
            parts.append("\n")
    except:
        pass
    
    # 🔥 링크는 여기서 추가하지 않음! sources에 저장
    # (HTML 렌더링에서 초록상자 바깥 맨 밑에 추가)
    
    return "".join(parts)


def _extract_book_themes(book: Dict) -> List[str]:
    """책의 주제 추출"""
    themes = []
    description = book.get("description", "").lower()
    categories = book.get("categories", [])
    
    # 카테고리 기반
    for cat in categories:
        themes.append(cat)
    
    # 설명에서 키워드 기반 주제 추출
    theme_keywords = {
        "love": "사랑과 관계",
        "family": "가족의 의미",
        "success": "성공과 성취",
        "money": "재정과 투자",
        "leadership": "리더십",
        "self-help": "자기계발",
        "psychology": "심리와 마음",
        "history": "역사적 통찰",
        "science": "과학적 발견",
        "technology": "기술의 미래",
        "philosophy": "철학적 사유",
        "adventure": "모험과 도전",
        "mystery": "미스터리와 서스펜스",
    }
    
    for kw, theme in theme_keywords.items():
        if kw in description:
            themes.append(theme)
    
    if not themes:
        themes = ["삶에 대한 통찰", "새로운 관점 제시"]
    
    return themes[:5]


def _get_target_readers(book: Dict) -> List[str]:
    """대상 독자 추출"""
    readers = []
    categories = book.get("categories", [])
    description = book.get("description", "").lower()
    
    # 카테고리 기반
    category_targets = {
        "Business": "비즈니스와 경영에 관심 있는 분",
        "Self-Help": "자기계발을 원하는 분",
        "Fiction": "소설을 즐기는 분",
        "History": "역사에 관심 있는 분",
        "Science": "과학적 호기심이 있는 분",
        "Psychology": "심리학에 관심 있는 분",
    }
    
    for cat in categories:
        for key, target in category_targets.items():
            if key.lower() in cat.lower():
                readers.append(target)
    
    # 기본 대상
    if "invest" in description or "stock" in description:
        readers.append("투자에 관심 있는 분")
    if "beginner" in description:
        readers.append("해당 분야 입문자")
    
    if not readers:
        readers = ["새로운 지식을 얻고 싶은 분", "깊이 있는 독서를 원하는 분"]
    
    return readers[:4]


def _get_book_quotes(title: str, author: str) -> List[str]:
    """책에서 인용구 가져오기 (Goodreads 또는 검색)"""
    quotes = []
    
    # 일반적인 영감 주는 인용구 (실제로는 API로 가져와야 함)
    # 여기서는 책 제목/저자 기반으로 생성
    try:
        # Goodreads quotes 검색 시도 (실제 구현 필요)
        pass
    except:
        pass
    
    return quotes


def _get_author_other_works(author: str, current_title: str) -> List[str]:
    """저자의 다른 작품 가져오기"""
    other_works = []
    
    try:
        books = _fetch_google_books(f"inauthor:{author}", max_results=5)
        for book in books:
            btitle = book.get("title", "")
            if btitle.lower() != current_title.lower() and btitle:
                other_works.append(btitle)
                if len(other_works) >= 3:
                    break
    except:
        pass
    
    return other_works


def _detect_sentiment(text: str) -> str:
    """간단한 감정 분석"""
    text_lower = text.lower()
    
    positive = ["love", "great", "amazing", "excellent", "recommend", "best", "wonderful", "enjoyed"]
    negative = ["boring", "waste", "terrible", "disappointed", "bad", "poor", "skip"]
    
    pos_count = sum(1 for w in positive if w in text_lower)
    neg_count = sum(1 for w in negative if w in text_lower)
    
    if pos_count > neg_count:
        return "positive"
    elif neg_count > pos_count:
        return "negative"
    return "neutral"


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
