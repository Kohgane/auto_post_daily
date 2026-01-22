# -*- coding: utf-8 -*-
"""
RSS 피드 크롤러 - 블록체인/경제 등 뉴스용
"""
import os
import re
import logging
import requests
from typing import List, Dict, Tuple, Optional
from xml.etree import ElementTree as ET
from urllib.parse import urlparse
from bs4 import BeautifulSoup
import html

logger = logging.getLogger("rss_crawler")

RSS_FEEDS: Dict[str, List[str]] = {
    "blockchain": [
        "https://www.coindesk.com/arc/outboundfeeds/rss/",
        "https://cointelegraph.com/rss",
        "https://decrypt.co/feed",
        "https://bitcoinmagazine.com/feed",
        "https://www.theblock.co/rss.xml",
    ],
    "economy": [
        "https://feeds.a.dj.com/rss/RSSMarketsMain.xml",  # WSJ Markets
        "https://www.cnbc.com/id/100003114/device/rss/rss.html",  # CNBC
        "https://feeds.bloomberg.com/markets/news.rss",
        "https://www.reuters.com/rssFeed/businessNews",
    ],
    "it-tech": [
        "https://www.theverge.com/rss/index.xml",
        "https://feeds.arstechnica.com/arstechnica/technology-lab",
        "https://techcrunch.com/feed/",
        "https://www.wired.com/feed/rss",
    ],
}


class RSSCrawler:
    def __init__(self, topic: str):
        self.topic = topic
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (compatible; AutoPostDaily/1.0; +https://github.com)",
            "Accept": "application/rss+xml, application/xml, text/xml, */*",
        })
    
    def fetch_feed(self, feed_url: str) -> Optional[str]:
        try:
            resp = self.session.get(feed_url, timeout=15)
            resp.raise_for_status()
            return resp.text
        except Exception as e:
            logger.warning(f"RSS fetch failed: {feed_url} - {e}")
            return None
    
    def parse_feed(self, xml_content: str) -> List[Dict]:
        articles = []
        
        try: 
            # XML 파싱
            root = ET.fromstring(xml_content)
            
            # RSS 2.0 형식
            items = root.findall(".//item")
            if not items:
                # Atom 형식
                items = root.findall(".//{http://www.w3.org/2005/Atom}entry")
            
            for item in items[:15]:  # 최대 15개
                article = self._parse_item(item)
                if article: 
                    articles.append(article)
        except Exception as e: 
            logger.warning(f"RSS parse failed: {e}")
        
        return articles
    
    def _parse_item(self, item: ET.Element) -> Optional[Dict]:
        # RSS 2.0 태그
        title = self._get_text(item, "title")
        link = self._get_text(item, "link")
        description = self._get_text(item, "description")
        pub_date = self._get_text(item, "pubDate")
        
        # Atom 태그 (폴백)
        if not title:
            title = self._get_text(item, "{http://www.w3.org/2005/Atom}title")
        if not link: 
            link_elem = item.find("{http://www.w3.org/2005/Atom}link")
            if link_elem is not None:
                link = link_elem.get("href", "")
        if not description: 
            description = self._get_text(item, "{http://www.w3.org/2005/Atom}summary") or \
                         self._get_text(item, "{http://www.w3.org/2005/Atom}content")
        
        if not title or not link:
            return None
        
        # HTML 태그 제거
        title = self._clean_html(title)
        description = self._clean_html(description)
        
        # 이미지 추출
        images = []
        
        # media:content 또는 enclosure에서 이미지
        media = item.find("{http://search.yahoo.com/mrss/}content")
        if media is not None:
            img_url = media.get("url", "")
            if img_url and self._is_image_url(img_url):
                images.append(img_url)
        
        enclosure = item.find("enclosure")
        if enclosure is not None:
            enc_type = enclosure.get("type", "")
            enc_url = enclosure.get("url", "")
            if "image" in enc_type and enc_url:
                images.append(enc_url)
        
        # description에서 이미지 추출
        if description: 
            img_matches = re.findall(r'<img[^>]+src=["\']([^"\']+)["\']', description, re.IGNORECASE)
            for img in img_matches[:3]: 
                if img not in images and self._is_image_url(img):
                    images.append(img)
        
        return {
            "url": link,
            "title":  title[:200],
            "text": description[:2000] if description else "",
            "description": description[:500] if description else "",
            "images": images[:5],
            "og_image": images[0] if images else "",
            "domain": urlparse(link).netloc,
            "pub_date": pub_date or "",
        }
    
    def _get_text(self, elem: ET.Element, tag: str) -> str:
        child = elem.find(tag)
        if child is not None and child.text:
            return child.text.strip()
        return ""
    
    def _clean_html(self, text: str) -> str:
        if not text:
            return ""
        # HTML 엔티티 디코드
        text = html.unescape(text)
        # HTML 태그 제거
        text = re.sub(r'<[^>]+>', ' ', text)
        # 여러 공백 정리
        text = re.sub(r'\s+', ' ', text).strip()
        return text
    
    def _is_image_url(self, url: str) -> bool:
        if not url or not url.startswith("http"):
            return False
        lower = url.lower()
        return any(ext in lower for ext in [".jpg", ".jpeg", ".png", ".webp", ".gif"])
    
    def crawl(self) -> Tuple[List[Dict], List[Dict]]:
        topic_key = self.topic.lower().replace(" ", "-")
        feeds = RSS_FEEDS.get(topic_key, [])
        
        if not feeds:
            logger.info(f"No RSS feeds for topic: {topic_key}")
            return [], []
        
        all_articles = []
        
        for feed_url in feeds: 
            xml = self.fetch_feed(feed_url)
            if xml: 
                articles = self.parse_feed(xml)
                all_articles.extend(articles)
                logger.info(f"RSS: {len(articles)} articles from {feed_url}")
        
        # 중복 제거 (URL 기준)
        seen_urls = set()
        unique_articles = []
        for art in all_articles:
            if art["url"] not in seen_urls:
                seen_urls.add(art["url"])
                unique_articles.append(art)
        
        logger.info(f"RSS total:  {len(unique_articles)} unique articles for {topic_key}")
        return unique_articles[: 12], []


def crawl_rss_for_topic(topic: str) -> Tuple[List[Dict], List[Dict]]:
    crawler = RSSCrawler(topic)
    return crawler.crawl()
