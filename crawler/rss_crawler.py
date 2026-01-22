# -*- coding: utf-8 -*-
"""
RSS 피드 크롤러 - 블록체인/경제 등 뉴스용 (전체 본문 크롤링 강화)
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

# 전체 본문 크롤링 설정
FETCH_FULL_CONTENT = True
MIN_CONTENT_LENGTH = 1500  # 최소 본문 길이 (더 늘림)
TARGET_CONTENT_LENGTH = 3000  # 목표 본문 길이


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
    
    def fetch_full_article(self, url: str) -> Tuple[Optional[str], List[str]]:
        """원본 기사 페이지에서 전체 본문 크롤링"""
        try: 
            time.sleep(random.uniform(0.3, 0.8))
            
            resp = self.session.get(url, timeout=20, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            })
            resp.raise_for_status()
            
            # 인코딩 처리
            if resp.encoding is None or resp.encoding.lower() in ['iso-8859-1', 'latin-1']:
                resp.encoding = 'utf-8'
            
            soup = BeautifulSoup(resp.text, "html.parser")
            
            # 불필요한 태그 제거
            for tag in soup.find_all(["script", "style", "nav", "footer", "header", 
                                      "aside", "form", "iframe", "noscript", "svg",
                                      "button", "input", "select", "textarea"]):
                tag.decompose()
            
            # 광고/관련기사 등 제거
            for selector in [".ad", ".ads", ".advertisement", ".related", ".recommended",
                           ".sidebar", ".share", ".social", ".comments", ".newsletter",
                           "[class*='promo']", "[class*='banner']", "[class*='sponsor']"]:
                for elem in soup.select(selector):
                    elem.decompose()
            
            content = ""
            
            # 본문 컨테이너 찾기 (사이트별 우선순위)
            selectors = [
                # CoinDesk
                "[class*='at-content-wrapper']",
                "[class*='article-body']",
                "[class*='article__body']",
                # Cointelegraph
                "[class*='post-content']",
                "[class*='post__content']",
                # Decrypt
                "[class*='entry-content']",
                "[class*='article-content']",
                # The Block
                "[class*='article__content']",
                "[class*='story-body']",
                # Bitcoin Magazine
                "[class*='single-post-content']",
                "[class*='post-body']",
                # 일반
                "article",
                "main article",
                "[role='main']",
                "main",
                ".content",
                "#content",
                "body",
            ]
            
            for selector in selectors:
                try: 
                    container = soup.select_one(selector)
                    
                    if container:
                        # 모든 텍스트 요소 수집 (더 많은 태그 포함)
                        text_elements = container.find_all(["p", "h2", "h3", "h4", "li", "blockquote", "div"])
                        texts = []
                        
                        for elem in text_elements:
                            # div는 직접 텍스트만
                            if elem.name == "div":
                                direct_text = elem.find(string=True, recursive=False)
                                if direct_text:
                                    text = direct_text.strip()
                                else:
                                    continue
                            else:
                                text = elem.get_text(strip=True)
                            
                            # 의미있는 문장만 (20자 이상으로 낮춤)
                            if len(text) > 20:
                                # 불필요한 텍스트 제외
                                if not self._is_boilerplate(text):
                                    texts.append(text)
                        
                        if texts:
                            content = " ".join(texts)
                            # 충분한 길이면 중단
                            if len(content) >= TARGET_CONTENT_LENGTH:
                                logger.info(f"Found {len(content)} chars with selector: {selector}")
                                break
                except Exception as e:
                    logger.debug(f"Selector {selector} failed: {e}")
                    continue
            
            # 추가 이미지 수집
            images = []
            og_img = soup.find("meta", property="og:image")
            if og_img and og_img.get("content"):
                img_url = og_img["content"]
                if img_url.startswith("http"):
                    images.append(img_url)
            
            for img in soup.find_all("img", limit=15):
                src = img.get("src") or img.get("data-src") or img.get("data-lazy-src")
                if src and src.startswith("http") and self._is_good_image(src):
                    if src not in images:
                        images.append(src)
            
            # 최소 길이 체크 낮춤
            if content and len(content) >= 500:
                logger.info(f"✓ Full content: {len(content)} chars from {urlparse(url).netloc}")
                return content, images
            else:
                logger.warning(f"✗ Content too short: {len(content)} chars from {url}")
            
        except Exception as e: 
            logger.warning(f"Full article fetch failed: {url} - {e}")
        
        return None, []
    
    def _is_boilerplate(self, text: str) -> bool:
        """보일러플레이트 텍스트인지 확인"""
        boilerplate = [
            "subscribe", "newsletter", "sign up", "read more", "click here",
            "follow us", "share this", "related articles", "advertisement",
            "sponsored", "cookie", "privacy policy", "terms of service",
            "all rights reserved", "copyright", "loading", "log in", "sign in"
        ]
        text_lower = text.lower()
        
        # 너무 짧은 문장은 체크
        if len(text) < 30:
            return any(bp in text_lower for bp in boilerplate)
        
        return False
    
    def _is_good_image(self, url: str) -> bool:
        """좋은 이미지인지 확인"""
        if not url:
            return False
        lower = url.lower()
        exclude = ["logo", "icon", "avatar", "sprite", "1x1", "pixel", "tracking",
                   "badge", "button", "arrow", "loading", "blank", "spacer", "ad-",
                   "social", "share", "twitter", "facebook", "linkedin", "email"]
        return not any(p in lower for p in exclude)
    
    def parse_feed(self, xml_content: str) -> List[Dict]:
        articles = []
        
        try: 
            root = ET.fromstring(xml_content)
            
            items = root.findall(". //item")
            if not items:
                items = root.findall(".//{http://www.w3.org/2005/Atom}entry")
            
            for item in items[:15]: 
                article = self._parse_item(item)
                if article: 
                    articles.append(article)
        except Exception as e:
            logger.warning(f"RSS parse failed: {e}")
        
        return articles
    
    def _parse_item(self, item:  ET.Element) -> Optional[Dict]:
        title = self._get_text(item, "title")
        link = self._get_text(item, "link")
        description = self._get_text(item, "description")
        pub_date = self._get_text(item, "pubDate")
        
        content_encoded = self._get_text(item, "{http://purl.org/rss/1.0/modules/content/}encoded")
        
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
        
        title = self._clean_html(title)
        
        if content_encoded and len(content_encoded) > len(description or ""):
            full_text = self._clean_html(content_encoded)
        else:
            full_text = self._clean_html(description)
        
        description_clean = self._clean_html(description)
        
        images = []
        
        for ns in ["{http://search.yahoo.com/mrss/}", "{http://purl.org/rss/1.0/modules/media/}"]:
            media = item.find(f"{ns}content")
            if media is not None:
                img_url = media.get("url", "")
                if img_url and self._is_image_url(img_url):
                    images.append(img_url)
            
            thumb = item.find(f"{ns}thumbnail")
            if thumb is not None:
                thumb_url = thumb.get("url", "")
                if thumb_url and thumb_url not in images:
                    images.append(thumb_url)
        
        enclosure = item.find("enclosure")
        if enclosure is not None:
            enc_type = enclosure.get("type", "")
            enc_url = enclosure.get("url", "")
            if "image" in enc_type and enc_url: 
                images.append(enc_url)
        
        html_content = content_encoded or description or ""
        img_matches = re.findall(r'<img[^>]+src=["\']([^"\']+)["\']', html_content, re.IGNORECASE)
        for img in img_matches[:5]:
            if img not in images and self._is_image_url(img):
                images.append(img)
        
        return {
            "url": link,
            "title": title[:200],
            "text": full_text[:5000] if full_text else "",
            "description": description_clean[:500] if description_clean else "",
            "images": images[:8],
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
        """기사 본문을 원본 페이지에서 크롤링 - 항상 시도"""
        current_text = article.get("text", "")
        
        # 이미 충분히 길면 스킵
        if len(current_text) >= MIN_CONTENT_LENGTH:
            logger.debug(f"Already long enough ({len(current_text)} chars): {article['title'][:30]}")
            return article
        
        logger.info(f"Enriching ({len(current_text)} chars → target {MIN_CONTENT_LENGTH}): {article['title'][:40]}...")
        
        # 원본 페이지에서 전체 본문 가져오기
        full_content, extra_images = self.fetch_full_article(article["url"])
        
        if full_content and len(full_content) > len(current_text):
            article["text"] = full_content[:8000]  # 최대 8000자로 늘림
            
            # 이미지도 추가
            existing_images = article.get("images", [])
            for img in extra_images:
                if img not in existing_images: 
                    existing_images.append(img)
            article["images"] = existing_images[: 10]
            
            if not article.get("og_image") and extra_images:
                article["og_image"] = extra_images[0]
            
            logger.info(f"✓ Enriched: {len(current_text)} → {len(article['text'])} chars")
        else:
            logger.warning(f"✗ Enrich failed: {article['title'][:30]}")
        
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
                logger.info(f"RSS: {len(articles)} articles from {urlparse(feed_url).netloc}")
        
        # 중복 제거
        seen_urls = set()
        unique_articles = []
        for art in all_articles:
            if art["url"] not in seen_urls:
                seen_urls.add(art["url"])
                unique_articles.append(art)
        
        selected = unique_articles[:12]
        
        # ===== 모든 기사 본문 보강 (병렬 처리) =====
        logger.info(f"=== Enriching ALL {len(selected)} articles ===")
        
        enriched_articles = []
        with ThreadPoolExecutor(max_workers=4) as executor:
            futures = {executor.submit(self._enrich_article, art): art for art in selected}
            
            for future in as_completed(futures):
                try:
                    enriched = future.result()
                    enriched_articles.append(enriched)
                except Exception as e:
                    logger.warning(f"Enrich failed: {e}")
                    enriched_articles.append(futures[future])
        
        # 통계 로깅
        total_chars = sum(len(art.get("text", "")) for art in enriched_articles)
        avg_chars = total_chars // len(enriched_articles) if enriched_articles else 0
        long_count = sum(1 for art in enriched_articles if len(art.get("text", "")) >= MIN_CONTENT_LENGTH)
        
        logger.info(f"=== RSS Crawl Complete ===")
        logger.info(f"  Articles: {len(enriched_articles)}")
        logger.info(f"  Total chars: {total_chars: ,}")
        logger.info(f"  Avg chars: {avg_chars:,} per article")
        logger.info(f"  Long articles (>={MIN_CONTENT_LENGTH}): {long_count}/{len(enriched_articles)}")
        
        return enriched_articles, []


def crawl_rss_for_topic(topic: str) -> Tuple[List[Dict], List[Dict]]:
    crawler = RSSCrawler(topic)
    return crawler.crawl()
