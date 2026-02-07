# -*- coding: utf-8 -*-
"""
Economy Handler - 경제 뉴스 크롤링 (5배 콘텐츠)
"""
import logging
import random
from typing import List, Dict, Tuple

from crawler.topic_handlers.base import (
    RSS_FEEDS, CRAWL_MULTIPLIER,
    fetch_rss_articles, update_crawl_stats,
    expand_article_content, enrich_with_behind_stories, generate_search_keywords
)

logger = logging.getLogger(__name__)


def crawl_economy(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """경제 뉴스 크롤링"""
    logger.info(f"[{topic}] Starting economy crawl...")
    
    # Economy RSS 피드
    feeds = RSS_FEEDS.get("economy", [
        "https://feeds.bloomberg.com/markets/news.rss",
        "https://feeds.reuters.com/reuters/businessNews",
        "https://www.economist.com/finance-and-economics/rss.xml",
    ])
    
    all_articles = []
    for feed_url in feeds[:6]:
        try:
            articles = fetch_rss_articles(feed_url, max_articles=20)
            all_articles.extend(articles)
            logger.info(f"[{topic}] Got {len(articles)} from {feed_url[:40]}...")
            if len(all_articles) >= 30:
                break
        except Exception as e:
            logger.debug(f"Feed failed: {feed_url} - {e}")
            continue
    
    logger.info(f"[{topic}] Total economy articles: {len(all_articles)}")
    
    if all_articles:
        articles = []
        for i, art in enumerate(all_articles[:3]):
            # 원본 텍스트 보존
            original_text = art.get("text", "") or art.get("description", "")
            
            # 5배 확장된 콘텐츠 생성
            expanded_text = _generate_economy_content(art, original_text)
            art["text"] = expanded_text
            
            # goods_keywords 다양화
            economy_goods_list = [
                ("재테크 책", "personal finance book"),
                ("투자 입문서", "investing for beginners"),
                ("주식 투자 책", "stock market book"),
                ("경제학 책", "economics textbook"),
                ("부동산 투자 책", "real estate investing book"),
                ("재무제표 분석 책", "financial statement analysis book"),
                ("워렌 버핏 책", "Warren Buffett book"),
                ("금융 계산기", "financial calculator"),
                ("주식 차트 책", "technical analysis book"),
                ("ETF 투자 책", "ETF investing book"),
            ]
            goods_idx = (i + abs(hash(art.get("title", "")))) % len(economy_goods_list)
            art["goods_keywords"] = economy_goods_list[goods_idx]
            
            articles.append(art)
        
        articles = enrich_with_behind_stories(articles, topic)
        update_crawl_stats("economy_rss", 60, len(all_articles), len(articles), articles)
        return articles, []
    
    logger.warning(f"[{topic}] No economy articles found")
    return [], []


def _generate_economy_content(article: dict, original_text: str) -> str:
    """경제 콘텐츠 - 실제 내용만"""
    return original_text.strip()

