# -*- coding: utf-8 -*-
"""
강화된 크롤러 - 주제별 대량 크롤링 + 제품 스니펫 추출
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

# 설정
MIN_CONTENT_LENGTH = int(os.getenv("CRAWL_MIN_CHARS", "1200"))
MAX_PAGES = int(os. getenv("CRAWL_MAX_PAGES", "40"))
REQUEST_TIMEOUT = 15
MAX_WORKERS = 5

# User-Agent 로테이션
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/119.0.0.0 Safari/537.36",
]

# 제품 가격 패턴
PRICE_PATTERNS = [
    r"\$[\d,]+\. ?\d*",
    r"₩[\d,]+",
    r"[\d,]+원",
    r"USD\s*[\d,]+\. ?\d*",
]

# 제품 도메인
PRODUCT_DOMAINS = [
    "amazon.com", "coupang.com", "musinsa.com", "ebay.com",
    "bestbuy.com", "walmart.com", "stockx.com", "goat.com"
]


class EnhancedCrawler: 
    """강화된 크롤러"""
    
    def __init__(self):
        self.session = requests.Session()
        self.stats = {
            "attempted": 0,
            "success":  0,
            "failed": 0,
            "products_found": 0,
            "images_found": 0
        }
    
    def _get_headers(self) -> Dict: 
        return {
            "User-Agent": random.choice(USER_AGENTS),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9,ko;q=0.8",
        }
    
    def fetch_html(self, url:  str) -> Optional[str]: 
        """URL에서 HTML 가져오기"""
        try:
            self.stats["attempted"] += 1
            resp = self.session. get(
                url,
                headers=self._get_headers(),
                timeout=REQUEST_TIMEOUT,
                allow_redirects=True
            )
            resp.raise_for_status()
            self.stats["success"] += 1
            return resp.text
        except Exception as e:
            self.stats["failed"] += 1
            logger.warning(f"Failed to fetch {url}: {e}")
            return None
    
    def extract_article(self, html: str, url: str) -> Dict:
        """기사 콘텐츠 추출"""
        if not html:
            return {}
        
        try:
            soup = BeautifulSoup(html, "html.parser")
            
            # 불필요한 요소 제거
            for tag in soup.find_all(["script", "style", "nav", "footer", "header", "aside"]):
                tag.decompose()
            
            # 제목 추출
            title = None
            for sel in ["h1", "title"]:
                tag = soup.find(sel)
                if tag:
                    title = tag. get_text(strip=True)[:200]
                    break
            
            # 본문 추출 - find 메서드 사용 (CSS 셀렉터 대신)
            content = ""
            
            # article 태그 먼저 시도
            container = soup.find("article")
            if not container:
                container = soup.find("main")
            if not container:
                container = soup.find("div", class_=re.compile(r"(article|post|content|entry)", re.I))
            if not container:
                container = soup.body if soup.body else soup
            
            if container:
                paragraphs = container. find_all("p")
                content = " ".join(
                    p.get_text(strip=True) 
                    for p in paragraphs 
                    if len(p.get_text(strip=True)) > 30
                )
            
            # 이미지 추출 (최대 6개)
            images = []
            for img in soup.find_all("img", limit=15):
                src = img.get("src") or img.get("data-src") or img.get("data-lazy-src")
                if src:
                    if not src.startswith("http"):
                        src = urljoin(url, src)
                    if self._is_valid_image(src):
                        images. append(src)
                        self.stats["images_found"] += 1
                    if len(images) >= 6:
                        break
            
            # OG 이미지
            og_image = None
            og_tag = soup.find("meta", property="og:image")
            if og_tag: 
                og_image = og_tag. get("content")
            
            # 메타 설명
            description = ""
            desc_tag = soup. find("meta", attrs={"name": "description"})
            if desc_tag: 
                description = desc_tag.get("content", "")[:300]
            
            return {
                "url": url,
                "title": title or "Untitled",
                "text": content,
                "description": description,
                "images":  images,
                "og_image": og_image,
                "domain": urlparse(url).netloc
            }
        except Exception as e: 
            logger.error(f"Error extracting article from {url}: {e}")
            return {}
    
    def extract_product(self, html: str, url: str) -> Optional[Dict]:
        """제품 정보 추출"""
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
                "rating": None,
                "review_snippet": None
            }
            
            # 제목
            h1 = soup. find("h1")
            if h1:
                product["title"] = h1.get_text(strip=True)[:200]
            
            # 가격
            page_text = soup.get_text()
            for pattern in PRICE_PATTERNS:
                match = re.search(pattern, page_text)
                if match: 
                    product["price"] = match. group()
                    break
            
            # 이미지
            for img in soup.find_all("img", limit=10):
                src = img.get("src") or img.get("data-src")
                if src and self._is_valid_image(src):
                    product["image"] = urljoin(url, src) if not src.startswith("http") else src
                    break
            
            # OG 이미지 폴백
            if not product["image"]:
                og = soup.find("meta", property="og: image")
                if og:
                    product["image"] = og.get("content")
            
            if product["title"] or product["price"]: 
                self.stats["products_found"] += 1
                return product
            
            return None
        except Exception as e: 
            logger.error(f"Error extracting product from {url}: {e}")
            return None
    
    def _is_valid_image(self, src: str) -> bool:
        """유효한 이미지인지 확인"""
        if not src:
            return False
        exclude = ["logo", "icon", "avatar", "sprite", "1x1", "pixel", "tracking", "badge", "button"]
        src_lower = src.lower()
        return not any(p in src_lower for p in exclude)
    
    def crawl_urls(self, urls:  List[str]) -> Tuple[List[Dict], List[Dict]]:
        """여러 URL 크롤링"""
        articles = []
        products = []
        
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            futures = {executor.submit(self. fetch_html, url): url for url in urls[: MAX_PAGES]}
            
            for future in as_completed(futures):
                url = futures[future]
                try:
                    html = future.result()
                    if html:
                        # 기사 추출
                        article = self.extract_article(html, url)
                        if article. get("text") and len(article["text"]) >= 100:
                            articles.append(article)
                        
                        # 제품 추출
                        product = self.extract_product(html, url)
                        if product: 
                            products. append(product)
                        
                        time.sleep(random. uniform(0.3, 0.8))
                except Exception as e: 
                    logger.error(f"Error processing {url}: {e}")
        
        logger.info(f"Crawled:  {len(articles)} articles, {len(products)} products")
        return articles, products
    
    def get_stats(self) -> Dict:
        return self.stats


def crawl_for_topic(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """주제별 크롤링 수행"""
    try:
        from config. topics import get_topic_sources
        sources = get_topic_sources(topic)
    except ImportError: 
        # 폴백 소스
        sources = [
            "https://news. ycombinator.com/",
            "https://www.reddit.com/r/technology/. json",
        ]
    
    crawler = EnhancedCrawler()
    articles, products = crawler.crawl_urls(sources)
    
    logger.info(f"[{topic}] Crawl stats: {crawler.get_stats()}")
    return articles, products
