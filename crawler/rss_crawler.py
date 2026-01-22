# -*- coding: utf-8 -*-
"""
RSS 피드 크롤러 - 블록체인/경제 등 뉴스용 (전체 본문 크롤링 추가)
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
from concurrent.futures import ThreadPoolExecutor, as_completed
import time
import random

logger = logging.getLogger("rss_crawler")

RSS_FEEDS:  Dict[str, List[str]] = {
    "blockchain": [
        "https://www.coindesk.com/arc/outboundfeeds/rss/",
        "https://cointelegraph.com/rss",
        "https://decrypt.co/feed",
        "https://bitcoinmagazine.com/feed",
        "https://www.theblock.co/rss.xml",
    ],
    "economy": [
        "https://feeds.a.dj.com/rss/RSSMarketsMain.xml",
        "https://www.cnbc.com/id/100003114/device/rss/rss.html",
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

# 전체 본문 크롤링 활성화
FETCH_FULL_CONTENT = True
MIN_CONTENT_LENGTH = 500  # 최소 본문 길이


class RSSCrawler: 
    def __init__(self, topic: str):
        self.topic = topic
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        })
    
    def fetch_feed(self, feed_url: str) -> Optional[str]:
        try:
            resp = self.session.get(feed_url, timeout=15, headers={
                "Accept": "application/rss+xml, application/xml, text/xml, */*",
            })
            resp.raise_for_status()
            return resp.text
        except Exception as e:
            logger.warning(f"RSS fetch failed: {feed_url} - {e}")
            return None
    
    def fetch_full_article(self, url: str) -> Optional[str]:
        """원본 기사 페이지에서 전체 본문 크롤링"""
        try:
            time.sleep(random.uniform(0.3, 0.8))
            resp = self.session.get(url, timeout=15)
            resp.raise_for_status()
            
            soup = BeautifulSoup(resp.text, "html.parser")
            
            # 불필요한 태그 제거
            for tag in soup.find_all(["script", "style", "nav", "footer", "header", "aside", "form", "iframe", "noscript"]):
                tag.decompose()
            
            content = ""
            
            # 본문 컨테이너 찾기 (우선순위대로)
            selectors = [
                "article",
                "[class*='article-body']",
                "[class*='post-content']",
                "[class*='entry-content']",
                "[class*='story-body']",
                "[class*='article-content']",
                "[class*='post-body']",
                "main",
                ".content",
            ]
            
            for selector in selectors:
                try:
                    if selector.startswith("[") or selector.startswith("."):
                        container = soup.select_one(selector)
                    else:
                        container = soup.find(selector)
                    
                    if container:
                        paragraphs = container.find_all("p")
                        texts = []
                        for p in paragraphs:
                            text = p.get_text(strip=True)
                            if len(text) > 50:  # 의미있는 문장만
                                texts.append(text)
                        
                        if texts:
                            content = " ".join(texts)
                            if len(content) >= MIN_CONTENT_LENGTH: 
                                break
                except: 
                    continue
            
            # 추가 이미지 수집
            images = []
            og_img = soup.find("meta", property="og:image")
            if og_img and og_img.get("content"):
                images.append(og_img["content"])
            
            for img in soup.find_all("img", limit=10):
                src = img.get("src") or img.get("data-src")
                if src and src.startswith("http") and self._is_good_image(src):
                    if src not in images:
                        images.append(src)
            
            if content and len(content) >= MIN_CONTENT_LENGTH:
                logger.debug(f"Full content: {len(content)} chars from {url}")
                return content, images
            
        except Exception as e:
            logger.debug(f"Full article fetch failed:  {url} - {e}")
        
        return None, []
    
    def _is_good_image(self, url: str) -> bool:
        """좋은 이미지인지 확인"""
        if not url: 
            return False
        lower = url.lower()
        # 제외 패턴
        exclude = ["logo", "icon", "avatar", "sprite", "1x1", "pixel", "tracking", 
                   "badge", "button", "arrow", "loading", "blank", "spacer", "ad-"]
        return not any(p in lower for p in exclude)
    
    def parse_feed(self, xml_content: str) -> List[Dict]:
        articles = []
        
        try:
            root = ET.fromstring(xml_content)
            
            # RSS 2.0 형식
            items = root.findall(".//item")
            if not items:
                # Atom 형식
                items = root.findall(".//{http://www.w3.org/2005/Atom}entry")
            
            for item in items[:15]: 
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
        
        # content: encoded 태그 (더 긴 본문)
        content_encoded = self._get_text(item, "{http://purl.org/rss/1.0/modules/content/}encoded")
        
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
        
        # content:encoded가 있으면 우선 사용 (더 긴 본문)
        if content_encoded and len(content_encoded) > len(description or ""):
            full_text = self._clean_html(content_encoded)
        else:
            full_text = self._clean_html(description)
        
        description_clean = self._clean_html(description)
        
        # 이미지 추출
        images = []
        
        # media:content 또는 enclosure에서 이미지
        media = item.find("{http://search.yahoo.com/mrss/}content")
        if media is not None:
            img_url = media.get("url", "")
            if img_url and self._is_image_url(img_url):
                images.append(img_url)
        
        # media: thumbnail
        media_thumb = item.find("{http://search.yahoo.com/mrss/}thumbnail")
        if media_thumb is not None:
            thumb_url = media_thumb.get("url", "")
            if thumb_url and thumb_url not in images:
                images.append(thumb_url)
        
        enclosure = item.find("enclosure")
        if enclosure is not None:
            enc_type = enclosure.get("type", "")
            enc_url = enclosure.get("url", "")
            if "image" in enc_type and enc_url: 
                images.append(enc_url)
        
        # description/content에서 이미지 추출
        html_content = content_encoded or description or ""
        img_matches = re.findall(r'<img[^>]+src=["\']([^"\']+)["\']', html_content, re.IGNORECASE)
        for img in img_matches[:3]: 
            if img not in images and self._is_image_url(img):
                images.append(img)
        
        return {
            "url": link,
            "title": title[:200],
            "text": full_text[:3000] if full_text else "",
            "description": description_clean[:500] if description_clean else "",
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
        text = html.unescape(text)
        text = re.sub(r'<[^>]+>', ' ', text)
        text = re.sub(r'\s+', ' ', text).strip()
        return text
    
    def _is_image_url(self, url: str) -> bool:
        if not url or not url.startswith("http"):
            return False
        lower = url.lower()
        return any(ext in lower for ext in [".jpg", ".jpeg", ".png", ".webp", ".gif"])
    
    def _enrich_article(self, article: Dict) -> Dict:
        """기사 본문이 짧으면 원본 페이지에서 추가 크롤링"""
        if not FETCH_FULL_CONTENT:
            return article
        
        current_text = article.get("text", "")
        
        # 본문이 충분히 길면 스킵
        if len(current_text) >= MIN_CONTENT_LENGTH: 
            return article
        
        # 원본 페이지에서 전체 본문 가져오기
        full_content, extra_images = self.fetch_full_article(article["url"])
        
        if full_content: 
            article["text"] = full_content[:4000]
            
            # 이미지도 추가
            existing_images = article.get("images", [])
            for img in extra_images:
                if img not in existing_images:
                    existing_images.append(img)
            article["images"] = existing_images[: 8]
            
            if not article.get("og_image") and extra_images:
                article["og_image"] = extra_images[0]
        
        return article
    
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
        
        # 상위 12개만 (전체 본문 크롤링 시간 고려)
        selected = unique_articles[:12]
        
        # 병렬로 전체 본문 크롤링
        if FETCH_FULL_CONTENT: 
            logger.info(f"Enriching {len(selected)} articles with full content...")
            
            with ThreadPoolExecutor(max_workers=4) as executor:
                futures = {executor.submit(self._enrich_article, art): art for art in selected}
                enriched = []
                
                for future in as_completed(futures):
                    try:
                        enriched_art = future.result()
                        enriched.append(enriched_art)
                    except Exception as e:
                        enriched.append(futures[future])
                        logger.debug(f"Enrich failed: {e}")
                
                selected = enriched
        
        # 본문 길이 로깅
        total_chars = sum(len(art.get("text", "")) for art in selected)
        avg_chars = total_chars // len(selected) if selected else 0
        logger.info(f"RSS total: {len(selected)} articles, avg {avg_chars} chars per article")
        
        return selected, []


def crawl_rss_for_topic(topic: str) -> Tuple[List[Dict], List[Dict]]:
    crawler = RSSCrawler(topic)
    return crawler.crawl()
