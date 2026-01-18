# -*- coding: utf-8 -*-
"""
강화된 크롤러 - 주제 필터링 + 인코딩 수정
"""
import os
import re
import time
import random
import logging
import requests
from typing import List, Dict, Optional, Tuple
from urllib.parse import urljoin, urlparse, quote_plus
from bs4 import BeautifulSoup
from concurrent.futures import ThreadPoolExecutor, as_completed

logger = logging.getLogger("enhanced_crawler")

MIN_CONTENT_LENGTH = int(os.getenv("CRAWL_MIN_CHARS", "200"))
MAX_PAGES = int(os. getenv("CRAWL_MAX_PAGES", "50"))
REQUEST_TIMEOUT = 15
MAX_WORKERS = 6
MAX_RETRIES = 2

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15",
]

_crawl_stats = {}
_current_topic = ""
_topic_keywords = []
_topic_exclude = []


class EnhancedCrawler:
    def __init__(self, topic: str = ""):
        self.topic = topic
        self.session = requests.Session()
        self.session.headers. update({
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language":  "en-US,en;q=0.9,ko;q=0.8",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
        })
        self.stats = {
            "attempted":  0,
            "success": 0,
            "failed": 0,
            "filtered": 0,
            "images_found": 0
        }
        
        # 주제 키워드 로드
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
            "Referer": "https://www.google.com/",
        }
    
    def _detect_encoding(self, response:  requests.Response) -> str:
        """인코딩 감지"""
        content_type = response.headers.get('Content-Type', '')
        if 'charset=' in content_type:
            charset = content_type.split('charset=')[-1].split(';')[0].strip()
            if charset.lower() not in ['iso-8859-1', 'latin-1']:
                return charset
        
        content = response.content[: 2048]
        try: 
            text_sample = content.decode('ascii', errors='ignore')
            match = re.search(r'charset=["\']? ([^"\'\s>]+)', text_sample, re.IGNORECASE)
            if match:
                charset = match.group(1)
                if charset.lower() not in ['iso-8859-1', 'latin-1']: 
                    return charset
        except: 
            pass
        
        try:
            import chardet
            detected = chardet.detect(content)
            if detected and detected.get('confidence', 0) > 0.7:
                return detected['encoding']
        except:
            pass
        
        return 'utf-8'
    
    def fetch_html(self, url:  str, retry:  int = 0) -> Optional[str]:
        try:
            self.stats["attempted"] += 1
            
            resp = self.session.get(
                url,
                headers=self._get_headers(),
                timeout=REQUEST_TIMEOUT,
                allow_redirects=True
            )
            resp.raise_for_status()
            
            encoding = self._detect_encoding(resp)
            
            try:
                html = resp.content.decode(encoding, errors='replace')
            except: 
                html = resp.text
            
            html = html.replace('\ufffd', ' ').replace('\x00', '')
            
            self.stats["success"] += 1
            return html
            
        except requests.exceptions.HTTPError as e: 
            if hasattr(e, 'response') and e.response is not None:
                if e.response.status_code in [403, 429] and retry < MAX_RETRIES: 
                    time.sleep(random.uniform(2, 4))
                    return self.fetch_html(url, retry + 1)
            self.stats["failed"] += 1
        except requests.exceptions.Timeout:
            if retry < MAX_RETRIES:
                return self.fetch_html(url, retry + 1)
            self.stats["failed"] += 1
        except Exception as e:
            self.stats["failed"] += 1
            logger.warning(f"Failed to fetch {url}: {e}")
        
        return None
    
    def _is_relevant_to_topic(self, title: str, text: str) -> bool:
        """주제와 관련 있는 기사인지 확인"""
        if not self.keywords:
            return True
        
        combined = f"{title} {text}".lower()
        
        # 제외 키워드 체크
        for kw in self.exclude_keywords:
            if kw.lower() in combined:
                logger.debug(f"Excluded by keyword '{kw}': {title[: 50]}")
                self.stats["filtered"] += 1
                return False
        
        # 필수 키워드 체크 (하나라도 포함되면 OK)
        for kw in self.keywords:
            if kw.lower() in combined:
                return True
        
        logger.debug(f"No topic keywords found:  {title[:50]}")
        self.stats["filtered"] += 1
        return False
    
    def extract_article(self, html: str, url: str) -> Dict:
        if not html:
            return {}
        
        try:
            soup = BeautifulSoup(html, "html.parser")
            
            for tag in soup.find_all(["script", "style", "nav", "footer", "header", "aside", "form", "iframe", "noscript", "svg"]):
                tag. decompose()
            
            # 제목 추출
            title = None
            og_title = soup.find("meta", property="og:title")
            if og_title and og_title.get("content"):
                title = og_title.get("content", "").strip()[:200]
            
            if not title or len(title) < 5:
                h1 = soup. find("h1")
                if h1:
                    title = h1.get_text(strip=True)[: 200]
            
            if not title or len(title) < 5:
                title_tag = soup.find("title")
                if title_tag: 
                    title = title_tag.get_text(strip=True)[:200]
            
            if title:
                title = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', title)
                title = re.sub(r'\s+', ' ', title).strip()
            
            # ��문 추출
            content = ""
            for selector in ["article", "main", "[class*='content']", "[class*='article']", "body"]:
                container = soup.select_one(selector) if selector.startswith("[") else soup.find(selector)
                if container:
                    paragraphs = container.find_all("p")
                    texts = []
                    for p in paragraphs: 
                        text = p.get_text(strip=True)
                        if len(text) > 30:
                            texts.append(text)
                    if texts:
                        content = " ".join(texts)
                        if len(content) >= MIN_CONTENT_LENGTH:
                            break
            
            if content:
                content = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', content)
                content = re.sub(r'\s+', ' ', content).strip()
            
            # 주제 관련성 체크
            if not self._is_relevant_to_topic(title or "", content):
                return {}
            
            # 이미지 추출
            images = []
            og_image = None
            og_tag = soup.find("meta", property="og:image")
            if og_tag: 
                og_image = og_tag.get("content")
                if og_image: 
                    if not og_image.startswith("http"):
                        og_image = urljoin(url, og_image)
                    if self._is_valid_image(og_image):
                        images.append(og_image)
            
            for img in soup.find_all("img", limit=20):
                src = img.get("src") or img.get("data-src") or img.get("data-lazy-src")
                if src:
                    if not src.startswith("http"):
                        src = urljoin(url, src)
                    if self._is_valid_image(src) and src not in images:
                        images.append(src)
                        self.stats["images_found"] += 1
                if len(images) >= 10:
                    break
            
            # 메타 설명
            description = ""
            desc_tag = soup.find("meta", attrs={"name": "description"})
            if not desc_tag: 
                desc_tag = soup.find("meta", property="og:description")
            if desc_tag:
                description = desc_tag.get("content", "")[: 500]
            
            if not title or len(title) < 5:
                return {}
            
            if len(content) < MIN_CONTENT_LENGTH // 2 and not description:
                return {}
            
            return {
                "url": url,
                "title": title,
                "text": content,
                "description": description,
                "images":  images[: 10],
                "og_image": og_image,
                "domain": urlparse(url).netloc
            }
        except Exception as e: 
            logger.error(f"Error extracting article: {e}")
            return {}
    
    def _is_valid_image(self, src: str) -> bool:
        if not src or not src.startswith("http"):
            return False
        
        src_lower = src.lower()
        exclude = ["logo", "icon", "avatar", "sprite", "1x1", "pixel", "tracking",
                   "badge", "button", "arrow", "loading", "blank", "spacer", "data: image"]
        
        return not any(p in src_lower for p in exclude)
    
    def discover_links(self, html:  str, base_url: str, max_links: int = 15) -> List[str]:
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
                            "/login", "/signup", "/cart", "/search", "/privacy", "/terms"]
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
                return None, None, []
            processed.add(url)
            
            html = self.fetch_html(url)
            if not html: 
                return None, None, []
            
            article = self.extract_article(html, url)
            new_links = self.discover_links(html, url, 10) if discover_more else []
            
            time.sleep(random.uniform(0.3, 0.7))
            return article, None, new_links
        
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            futures = {executor.submit(process_url, url): url for url in all_urls}
            
            for future in as_completed(futures):
                try:
                    article, product, new_links = future.result()
                    
                    if article and article.get("title") and article.get("text"):
                        if len(article["text"]) >= MIN_CONTENT_LENGTH // 2:
                            articles.append(article)
                    
                    for link in new_links:
                        if link not in processed and len(all_urls) < MAX_PAGES: 
                            all_urls.append(link)
                
                except Exception as e:
                    logger.error(f"Error processing: {e}")
        
        # 2차 크롤링
        remaining = [u for u in all_urls if u not in processed][: 10]
        if remaining:
            with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
                futures = {executor.submit(process_url, url): url for url in remaining}
                for future in as_completed(futures):
                    try: 
                        article, _, _ = future.result()
                        if article and article.get("title") and article.get("text"):
                            articles.append(article)
                    except: 
                        pass
        
        logger.info(f"Crawled:  {len(articles)} articles (filtered: {self.stats. get('filtered', 0)})")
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
    except:
        sources = ["https://news.ycombinator.com/"]
    
    crawler = EnhancedCrawler(topic=topic)
    articles, products = crawler.crawl_urls(sources, discover_more=True)
    
    _crawl_stats = crawler.get_stats()
    logger.info(f"[{topic}] Crawl stats: {_crawl_stats}")
    return articles, products
