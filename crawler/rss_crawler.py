# -*- coding: utf-8 -*-
"""
RSS 피드 크롤러 - 블록체인/경제 등 뉴스용 (안정 버전)
"""
import re
import logging
import requests
from typing import List, Dict, Tuple, Optional
from xml.etree import ElementTree as ET
from urllib.parse import urlparse
import html

logger = logging.getLogger("rss_crawler")

RSS_FEEDS: Dict[str, List[str]] = {
    "blockchain": [
        "https://www.coindesk.com/arc/outboundfeeds/rss/",
        "https://cointelegraph.com/rss",
        "https://decrypt.co/feed",
        "https://bitcoinmagazine.com/feed",
    ],
    "economy": [
        "https://feeds.a.dj.com/rss/RSSMarketsMain.xml",
        "https://www.cnbc.com/id/100003114/device/rss/rss.html",
    ],
    "it-tech": [
        "https://www.theverge.com/rss/index.xml",
        "https://techcrunch.com/feed/",
    ],
}


class RSSCrawler: 
    def __init__(self, topic: str):
        self.topic = topic
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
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
            root = ET.fromstring(xml_content)
            items = root.findall(".//item")
            if not items:
                items = root.findall(".//{http://www.w3.org/2005/Atom}entry")
            
            for item in items[:15]: 
                article = self._parse_item(item)
                if article:
                    articles.append(article)
        except Exception as e:
            logger.warning(f"RSS parse failed: {e}")
        return articles
    
    def _parse_item(self, item: ET.Element) -> Optional[Dict]:
        title = self._get_text(item, "title") or self._get_text(item, "{http://www.w3.org/2005/Atom}title")
        link = self._get_text(item, "link")
        if not link:
            link_elem = item.find("{http://www.w3.org/2005/Atom}link")
            if link_elem is not None: 
                link = link_elem.get("href", "")
        
        description = self._get_text(item, "description") or self._get_text(item, "{http://www.w3.org/2005/Atom}summary")
        content_encoded = self._get_text(item, "{http://purl.org/rss/1.0/modules/content/}encoded")
        
        if not title or not link:
            return None
        
        title = self._clean_html(title)
        full_text = self._clean_html(content_encoded) if content_encoded else self._clean_html(description)
        
        # 이미지 추출
        images = []
        for ns in ["{http://search.yahoo.com/mrss/}", "{http://purl.org/rss/1.0/modules/media/}"]:
            media = item.find(f"{ns}content")
            if media is not None and media.get("url"):
                images.append(media.get("url"))
            thumb = item.find(f"{ns}thumbnail")
            if thumb is not None and thumb.get("url"):
                images.append(thumb.get("url"))
        
        enclosure = item.find("enclosure")
        if enclosure is not None and "image" in enclosure.get("type", ""):
            images.append(enclosure.get("url", ""))
        
        # HTML에서 이미지 추출
        html_content = content_encoded or description or ""
        img_matches = re.findall(r'<img[^>]+src=["\']([^"\']+)["\']', html_content, re.IGNORECASE)
        for img in img_matches[:3]: 
            if img not in images:
                images.append(img)
        
        return {
            "url": link,
            "title": title[:200],
            "text": full_text[:5000] if full_text else "",
            "description": self._clean_html(description)[:500],
            "images": [img for img in images if img][:5],
            "og_image": images[0] if images else "",
            "domain": urlparse(link).netloc,
        }
    
    def _get_text(self, elem: ET.Element, tag: str) -> str:
        child = elem.find(tag)
        return child.text.strip() if child is not None and child.text else ""
    
    def _clean_html(self, text: str) -> str:
        if not text:
            return ""
        text = html.unescape(text)
        text = re.sub(r'<[^>]+>', ' ', text)
        text = re.sub(r'\s+', ' ', text).strip()
        return text
    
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
                logger.info(f"RSS: {len(articles)} from {urlparse(feed_url).netloc}")
        
        # 중복 제거
        seen = set()
        unique = []
        for art in all_articles:
            if art["url"] not in seen:
                seen.add(art["url"])
                unique.append(art)
        
        logger.info(f"RSS total: {len(unique[:12])} articles")
        return unique[:12], []


def crawl_rss_for_topic(topic: str) -> Tuple[List[Dict], List[Dict]]:
    return RSSCrawler(topic).crawl()
