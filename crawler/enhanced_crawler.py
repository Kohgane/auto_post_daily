# -*- coding: utf-8 -*-
"""
강화된 크롤러 - 필터링 완화 + 에러 로깅 강화
"""
import os
import re
import time
import random
import logging
import requests
from typing import List, Dict, Optional, Tuple
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
from concurrent.futures import ThreadPoolExecutor, as_completed

logger = logging.getLogger("enhanced_crawler")

MIN_CONTENT_LENGTH = int(os.getenv("CRAWL_MIN_CHARS", "150"))
MAX_PAGES = int(os.getenv("CRAWL_MAX_PAGES", "60"))
REQUEST_TIMEOUT = 20
MAX_WORKERS = 5
MAX_RETRIES = 3

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
]

_crawl_stats = {}


class EnhancedCrawler:
    def __init__(self, topic: str = ""):
        self.topic = topic
        self.session = requests.Session()
        self.session.headers.update({
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9,ko;q=0.8",
            "Accept-Encoding":  "gzip, deflate, br",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
            "Cache-Control": "max-age=0",
        })
        self.stats = {
            "attempted":  0,
            "success": 0,
            "failed": 0,
            "filtered": 0,
            "images_found": 0
        }
        
        self.keywords = []
        self.exclude_keywords = []
        try:
            from config.topics import get_topic_keywords, get_topic_exclude_keywords
            self.keywords = get_topic_keywords(topic)
            self.exclude_keywords = get_topic_exclude_keywords(topic)
        except: 
            pass
    
    def _get_headers(self) -> Dict: 
        return {
            "User-Agent": random.choice(USER_AGENTS),
            "Referer": "https://www.google.com/search?q=" + self.topic.replace("-", "+"),
        }
    
    def fetch_html(self, url: str, retry:  int = 0) -> Optional[str]:
        try:
            self.stats["attempted"] += 1
            
            resp = self.session. get(
                url,
                headers=self._get_headers(),
                timeout=REQUEST_TIMEOUT,
                allow_redirects=True
            )
            resp.raise_for_status()
            
            # 인코딩 처리
            if resp.encoding is None or resp.encoding.lower() in ['iso-8859-1', 'latin-1']:
                content_type = resp.headers.get('Content-Type', '')
                if 'charset=' in content_type: 
                    resp.encoding = content_type.split('charset=')[-1].split(';')[0].strip()
                else:
                    resp.encoding = 'utf-8'
            
            html = resp.text
            html = html.replace('\ufffd', ' ').replace('\x00', '')
            
            self.stats["success"] += 1
            logger.debug(f"✓ Fetched:  {url}")
            return html
            
        except requests.exceptions.HTTPError as e: 
            status = e.response.status_code if e.response is not None else 0
            if status in [403, 429, 503] and retry < MAX_RETRIES: 
                wait = (retry + 1) * random.uniform(2, 4)
                logger.debug(f"Retry {retry+1} for {url} (HTTP {status})")
                time.sleep(wait)
                return self.fetch_html(url, retry + 1)
            self.stats["failed"] += 1
            logger.warning(f"HTTP {status}:  {url}")
        except requests.exceptions. Timeout:
            if retry < MAX_RETRIES:
                time.sleep(random.uniform(1, 3))
                return self.fetch_html(url, retry + 1)
            self.stats["failed"] += 1
            logger.warning(f"Timeout:  {url}")
        except requests.exceptions.ConnectionError:
            if retry < MAX_RETRIES:
                time.sleep(random.uniform(2, 5))
                return self.fetch_html(url, retry + 1)
            self.stats["failed"] += 1
            logger.warning(f"Connection error: {url}")
        except Exception as e:
            self.stats["failed"] += 1
            logger.warning(f"Error fetching {url}: {e}")
        
        return None
    
    def _is_relevant(self, title: str, text: str) -> bool:
        """주제 관련성 체크 - 키워드 없으면 필터링 안함"""
        if not self.keywords:
            return True
        
        combined = f"{title} {text}".lower()
        
        for kw in self.exclude_keywords:
            if kw.lower() in combined:
                self.stats["filtered"] += 1
                return False
        
        for kw in self.keywords:
            if kw.lower() in combined:
                return True
        
        # 키워드가 있는데 매칭 안되면 필터링
        self.stats["filtered"] += 1
        return False
    
    def extract_article(self, html: str, url: str) -> Dict:
        if not html:
            return {}
        
        try:
            soup = BeautifulSoup(html, "html.parser")
            
            for tag in soup.find_all(["script", "style", "nav", "footer", "header", "aside", "form", "iframe", "noscript", "svg", "advertisement"]):
                tag.decompose()
            
            # 제목 추출
            title = None
            
            for selector in [
                ("meta", {"property": "og:title"}),
                ("meta", {"name": "title"}),
            ]:
                tag = soup.find(selector[0], selector[1])
                if tag and tag.get("content"):
                    title = tag.get("content", "").strip()[:200]
                    break
            
            if not title:
                h1 = soup. find("h1")
                if h1:
                    title = h1.get_text(strip=True)[:200]
            
            if not title:
                title_tag = soup.find("title")
                if title_tag: 
                    title = title_tag.get_text(strip=True)[:200]
            
            if title:
                title = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', title)
                title = re.sub(r'\s+', ' ', title).strip()
            
            # 본문 추출
            content = ""
            
            for selector in ["article", "main", "[class*='article']", "[class*='content']", "[class*='post']", ".entry-content", "#content", "body"]:
                try:
                    if selector.startswith("[") or selector.startswith(". ") or selector.startswith("#"):
                        container = soup.select_one(selector)
                    else:
                        container = soup.find(selector)
                    
                    if container:
                        paragraphs = container.find_all("p")
                        texts = []
                        for p in paragraphs:
                            text = p.get_text(strip=True)
                            if len(text) > 25:
                                texts.append(text)
                        if texts:
                            content = " ".join(texts)
                            if len(content) >= MIN_CONTENT_LENGTH:
                                break
                except: 
                    continue
            
            if content:
                content = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', content)
                content = re.sub(r'\s+', ' ', content).strip()
            
            # 주제 관련성 체크
            if not self._is_relevant(title or "", content):
                return {}
            
            # 이미지 추출
            images = []
            
            og_image = None
            og_tag = soup.find("meta", property="og:image")
            if og_tag and og_tag.get("content"):
                og_image = og_tag.get("content")
                if og_image and not og_image.startswith("http"):
                    og_image = urljoin(url, og_image)
                if og_image and self._is_valid_image(og_image):
                    images.append(og_image)
            
            for img in soup.find_all("img", limit=25):
                src = img.get("src") or img.get("data-src") or img.get("data-lazy-src") or img.get("data-original")
                if src: 
                    if not src.startswith("http"):
                        src = urljoin(url, src)
                    if self._is_valid_image(src) and src not in images: 
                        images.append(src)
                        self.stats["images_found"] += 1
                if len(images) >= 12:
                    break
            
            # 메타 설명
            description = ""
            for meta_name in ["description", "og:description"]:
                desc_tag = soup.find("meta", attrs={"name": meta_name}) or soup.find("meta", property=meta_name)
                if desc_tag and desc_tag.get("content"):
                    description = desc_tag.get("content", "")[: 500]
                    break
            
            if not title or len(title) < 5:
                return {}
            
            if len(content) < MIN_CONTENT_LENGTH // 2 and len(description) < 50:
                return {}
            
            return {
                "url": url,
                "title": title,
                "text": content,
                "description": description,
                "images": images[: 12],
                "og_image": og_image,
                "domain": urlparse(url).netloc
            }
        except Exception as e: 
            logger.error(f"Error extracting from {url}: {e}")
            return {}
    
    def _is_valid_image(self, src: str) -> bool:
        if not src or not src.startswith("http"):
            return False
        
        src_lower = src.lower()
        exclude = ["logo", "icon", "avatar", "sprite", "1x1", "pixel", "tracking",
                   "badge", "button", "arrow", "loading", "blank", "spacer",
                   "data: image", "base64", "svg+xml", ".gif", "transparent"]
        
        return not any(p in src_lower for p in exclude)
    
    def discover_links(self, html:  str, base_url: str, max_links: int = 20) -> List[str]:
        if not html:
            return []
        
        try:
            soup = BeautifulSoup(html, "html.parser")
            base_domain = urlparse(base_url).netloc
            links = []
            
            for a in soup.find_all("a", href=True):
                href = a["href"]
                if not href.startswith("http"):
                    href = urljoin(base_url, href)
                
                parsed = urlparse(href)
                
                if parsed.netloc == base_domain:
                    skip = ["/tag/", "/category/", "/author/", "/page/", "#", "javascript:",
                            "/login", "/signup", "/cart", "/search", "/privacy", "/terms",
                            "/about", "/contact", "/subscribe", "/newsletter"]
                    if not any(p in href.lower() for p in skip):
                        if href not in links: 
                            links.append(href)
                
                if len(links) >= max_links: 
                    break
            
            return links
        except: 
            return []
    
    def crawl_urls(self, urls: List[str], discover_more: bool = True) -> Tuple[List[Dict], List[Dict]]:
        articles = []
        products = []
        all_urls = list(urls[: MAX_PAGES])
        processed = set()
        
        def process_url(url):
            if url in processed:
                return None, []
            processed.add(url)
            
            html = self.fetch_html(url)
            if not html: 
                return None, []
            
            article = self.extract_article(html, url)
            new_links = self.discover_links(html, url, 15) if discover_more else []
            
            time.sleep(random.uniform(0.5, 1.2))
            return article, new_links
        
        # 1차 크롤링
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            futures = {executor.submit(process_url, url): url for url in all_urls}
            
            for future in as_completed(futures):
                try:
                    article, new_links = future.result()
                    
                    if article and article.get("title") and article.get("text"):
                        articles.append(article)
                        logger.info(f"✓ Article:  {article['title'][: 50]}...")
                    
                    for link in new_links:
                        if link not in processed and len(all_urls) < MAX_PAGES: 
                            all_urls.append(link)
                except Exception as e: 
                    logger.error(f"Error:  {e}")
        
        # 2차 크롤링 - 더 많은 기사 확보
        remaining = [u for u in all_urls if u not in processed][: 15]
        if remaining:
            logger.info(f"2nd round: {len(remaining)} URLs")
            with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
                futures = {executor.submit(process_url, url): url for url in remaining}
                for future in as_completed(futures):
                    try:
                        article, _ = future.result()
                        if article and article.get("title") and article.get("text"):
                            articles.append(article)
                    except: 
                        pass
        
        logger.info(f"Crawled:  {len(articles)} articles, filtered: {self.stats. get('filtered', 0)}")
        return articles, products
    
    def get_stats(self) -> Dict:
        return self.stats


def get_crawl_stats() -> Dict:
    return _crawl_stats


def crawl_for_topic(topic:  str) -> Tuple[List[Dict], List[Dict]]:
    global _crawl_stats
    
    try:
        from config.topics import get_topic_sources
        sources = get_topic_sources(topic)
        logger.info(f"[{topic}] Crawling {len(sources)} sources:  {sources[: 3]}...")
    except Exception as e:
        logger.warning(f"Failed to get sources:  {e}")
        sources = ["https://www.bbc.com/news"]
    
    crawler = EnhancedCrawler(topic=topic)
    articles, products = crawler.crawl_urls(sources, discover_more=True)
    
    _crawl_stats = crawler.get_stats()
    logger.info(f"[{topic}] Stats: {_crawl_stats}")
    return articles, products
