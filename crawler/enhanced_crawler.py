# -*- coding: utf-8 -*-
"""
강화된 크롤러 - 정규식 오류 완전 수정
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

MIN_CONTENT_LENGTH = int(os.getenv("CRAWL_MIN_CHARS", "300"))
MAX_PAGES = int(os. getenv("CRAWL_MAX_PAGES", "40"))
REQUEST_TIMEOUT = 12
MAX_WORKERS = 8
MAX_RETRIES = 2

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
]

# 안전한 가격 패턴 (정규식 오류 방지)
PRICE_PATTERNS = [
    r"\$\s*[\d,]+(? :\.\d{2})?",
    r"₩\s*[\d,]+",
    r"[\d,]+\s*원",
    r"USD\s*[\d,]+(? :\.\d{2})?",
    r"£\s*[\d,]+(?:\.\d{2})?",
    r"€\s*[\d,]+(?:\.\d{2})?",
]

PRODUCT_DOMAINS = [
    "amazon.com", "coupang.com", "musinsa.com", "ebay.com",
    "bestbuy.com", "walmart.com", "target.com", "sephora.com",
]


class EnhancedCrawler:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9,ko;q=0.8",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
        })
        self.stats = {
            "attempted":  0,
            "success": 0,
            "failed": 0,
            "retried": 0,
            "products_found": 0,
            "images_found": 0
        }
    
    def _get_headers(self) -> Dict: 
        return {
            "User-Agent": random.choice(USER_AGENTS),
            "Referer": "https://www.google.com/",
        }
    
    def fetch_html(self, url:  str, retry:  int = 0) -> Optional[str]:
        try:
            self.stats["attempted"] += 1
            
            resp = self.session. get(
                url,
                headers=self._get_headers(),
                timeout=REQUEST_TIMEOUT,
                allow_redirects=True
            )
            resp.raise_for_status()
            
            if resp.encoding is None or resp.encoding == 'ISO-8859-1':
                resp. encoding = resp.apparent_encoding or 'utf-8'
            
            self.stats["success"] += 1
            return resp.text
            
        except requests. exceptions.HTTPError as e: 
            if hasattr(e, 'response') and e.response is not None:
                if e.response. status_code in [403, 429] and retry < MAX_RETRIES: 
                    self.stats["retried"] += 1
                    time.sleep(random.uniform(2, 4))
                    return self.fetch_html(url, retry + 1)
            self.stats["failed"] += 1
            logger.warning(f"HTTP error {url}: {e}")
        except requests.exceptions. Timeout:
            if retry < MAX_RETRIES:
                self.stats["retried"] += 1
                return self.fetch_html(url, retry + 1)
            self.stats["failed"] += 1
            logger.warning(f"Timeout:  {url}")
        except Exception as e:
            self.stats["failed"] += 1
            logger.warning(f"Failed to fetch {url}:  {e}")
        
        return None
    
    def extract_article(self, html: str, url: str) -> Dict:
        if not html:
            return {}
        
        try:
            soup = BeautifulSoup(html, "html.parser")
            
            for tag in soup.find_all(["script", "style", "nav", "footer", "header", "aside", "form", "iframe", "noscript"]):
                tag.decompose()
            
            # 제목 추출
            title = None
            h1 = soup. find("h1")
            if h1:
                title = h1.get_text(strip=True)[:200]
            
            if not title or len(title) < 10:
                title_tag = soup.find("title")
                if title_tag: 
                    title = title_tag.get_text(strip=True)[:200]
            
            if not title or len(title) < 10:
                og_title = soup. find("meta", property="og:title")
                if og_title:
                    title = og_title.get("content", "")[:200]
            
            # 본문 추출
            content = ""
            
            article = soup.find("article")
            if article:
                paragraphs = article. find_all("p")
                texts = [p.get_text(strip=True) for p in paragraphs if len(p.get_text(strip=True)) > 40]
                content = " ".join(texts)
            
            if len(content) < MIN_CONTENT_LENGTH:
                main = soup.find("main")
                if main:
                    paragraphs = main. find_all("p")
                    texts = [p.get_text(strip=True) for p in paragraphs if len(p.get_text(strip=True)) > 40]
                    content = " ".join(texts)
            
            if len(content) < MIN_CONTENT_LENGTH:
                all_p = soup.find_all("p")
                texts = [p.get_text(strip=True) for p in all_p if len(p.get_text(strip=True)) > 40]
                content = " ".join(texts)
            
            # 이미지 추출
            images = []
            for img in soup.find_all("img", limit=20):
                src = img.get("src") or img.get("data-src") or img.get("data-lazy-src")
                if src:
                    if not src.startswith("http"):
                        src = urljoin(url, src)
                    if self._is_valid_image(src):
                        images. append(src)
                        self.stats["images_found"] += 1
                    if len(images) >= 8:
                        break
            
            # OG 이미지
            og_image = None
            og_tag = soup.find("meta", property="og:image")
            if og_tag: 
                og_image = og_tag. get("content")
                if og_image and not og_image.startswith("http"):
                    og_image = urljoin(url, og_image)
            
            # 메타 설명
            description = ""
            desc_tag = soup. find("meta", attrs={"name": "description"})
            if not desc_tag: 
                desc_tag = soup. find("meta", property="og:description")
            if desc_tag:
                description = desc_tag. get("content", "")[:500]
            
            return {
                "url": url,
                "title": title or "Untitled",
                "text": content,
                "description": description,
                "images": images,
                "og_image": og_image,
                "domain": urlparse(url).netloc
            }
        except Exception as e: 
            logger.error(f"Error extracting article from {url}: {e}")
            return {}
    
    def extract_product(self, html: str, url: str) -> Optional[Dict]:
        if not html: 
            return None
        
        try:
            soup = BeautifulSoup(html, "html.parser")
            domain = urlparse(url).netloc.lower()
            is_product_site = any(pd in domain for pd in PRODUCT_DOMAINS)
            
            product = {
                "url":  url,
                "domain": domain,
                "title": None,
                "price": None,
                "image": None,
                "buy_link": url if is_product_site else None,
            }
            
            # 제목
            h1 = soup. find("h1")
            if h1:
                product["title"] = h1.get_text(strip=True)[:200]
            
            if not product["title"]:
                og = soup.find("meta", property="og: title")
                if og:
                    product["title"] = og.get("content", "")[:200]
            
            # 가격 - 안전한 방식으로 추출
            page_text = soup.get_text()
            for pattern in PRICE_PATTERNS:
                try:
                    compiled = re.compile(pattern)
                    match = compiled.search(page_text)
                    if match: 
                        product["price"] = match. group().strip()
                        break
                except Exception:
                    continue
            
            # 이미지
            og_img = soup.find("meta", property="og:image")
            if og_img:
                product["image"] = og_img.get("content")
            
            if not product["image"]:
                for img in soup.find_all("img", limit=10):
                    src = img.get("src") or img.get("data-src")
                    if src and self._is_valid_image(src):
                        product["image"] = urljoin(url, src) if not src.startswith("http") else src
                        break
            
            if product["title"] and (product["price"] or is_product_site):
                self.stats["products_found"] += 1
                return product
            
            return None
        except Exception as e: 
            logger.error(f"Error extracting product from {url}: {e}")
            return None
    
    def _is_valid_image(self, src: str) -> bool:
        if not src: 
            return False
        src_lower = src.lower()
        
        exclude = ["logo", "icon", "avatar", "sprite", "1x1", "pixel", "tracking",
                   "badge", "button", "arrow", "loading", "placeholder", "blank",
                   ". gif", "base64"]
        if any(p in src_lower for p in exclude):
            return False
        
        return True
    
    def discover_links(self, html:  str, base_url: str, max_links: int = 15) -> List[str]:
        if not html:
            return []
        
        try:
            soup = BeautifulSoup(html, "html.parser")
            base_domain = urlparse(base_url).netloc
            links = []
            
            for a in soup.find_all("a", href=True):
                href = a["href"]
                if not href. startswith("http"):
                    href = urljoin(base_url, href)
                
                parsed = urlparse(href)
                
                if parsed.netloc == base_domain or any(pd in parsed. netloc for pd in PRODUCT_DOMAINS):
                    skip_patterns = ["/tag/", "/category/", "/author/", "/page/", "#", "javascript:",
                                    "/login", "/signup", "/cart", "/checkout", "/search"]
                    if not any(p in href. lower() for p in skip_patterns):
                        if href not in links:
                            links.append(href)
                
                if len(links) >= max_links:
                    break
            
            return links
        except Exception as e:
            logger.error(f"Error discovering links:  {e}")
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
            product = self.extract_product(html, url)
            new_links = self.discover_links(html, url, 10) if discover_more else []
            
            time.sleep(random. uniform(0.3, 0.8))
            return article, product, new_links
        
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            futures = {executor.submit(process_url, url): url for url in all_urls}
            
            for future in as_completed(futures):
                try:
                    article, product, new_links = future. result()
                    
                    if article and article. get("text") and len(article["text"]) >= MIN_CONTENT_LENGTH // 2:
                        articles.append(article)
                    
                    if product: 
                        products. append(product)
                    
                    for link in new_links:
                        if link not in processed and len(all_urls) < MAX_PAGES: 
                            all_urls.append(link)
                
                except Exception as e:
                    logger.error(f"Error processing:  {e}")
        
        remaining_urls = [u for u in all_urls if u not in processed][: 10]
        if remaining_urls: 
            with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
                futures = {executor.submit(process_url, url): url for url in remaining_urls}
                
                for future in as_completed(futures):
                    try: 
                        article, product, _ = future.result()
                        
                        if article and article.get("text") and len(article["text"]) >= MIN_CONTENT_LENGTH // 2:
                            articles.append(article)
                        
                        if product:
                            products.append(product)
                    except: 
                        pass
        
        logger.info(f"Crawled:  {len(articles)} articles, {len(products)} products")
        return articles, products
    
    def get_stats(self) -> Dict:
        return self.stats


def crawl_for_topic(topic: str) -> Tuple[List[Dict], List[Dict]]:
    try:
        from config. topics import get_topic_sources
        sources = get_topic_sources(topic)
    except ImportError:
        sources = ["https://news.ycombinator.com/"]
    
    crawler = EnhancedCrawler()
    articles, products = crawler.crawl_urls(sources, discover_more=True)
    
    logger.info(f"[{topic}] Crawl stats: {crawler.get_stats()}")
    return articles, products
