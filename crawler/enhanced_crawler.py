# -*- coding: utf-8 -*-
"""
강화된 크롤러 - 주제별 대량 크롤링 + 제품 스니펫 추출
"""
import os
import re
import json
import time
import random
import logging
import requests
from typing import List, Dict, Optional, Tuple
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
from concurrent.futures import ThreadPoolExecutor, as_completed

logger = logging.getLogger("enhanced_crawler")
logger.setLevel(os.getenv("LOG_LEVEL", "INFO"))

# 크롤링 설정
MIN_CONTENT_LENGTH = int(os.getenv("CRAWL_MIN_CHARS", "1200"))
REQUIRE_IMAGE = os.getenv("CRAWL_REQUIRE_IMAGE", "true").lower() == "true"
MAX_PAGES = int(os. getenv("CRAWL_MAX_PAGES", "40"))
REQUEST_TIMEOUT = 15
MAX_WORKERS = 5

# User-Agent 로테이션
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/119.0.0.0 Safari/537.36",
]

# 제품 관련 패턴
PRODUCT_PATTERNS = {
    "price": [
        r"\$[\d,]+\. ?\d*",
        r"₩[\d,]+",
        r"[\d,]+원",
        r"USD\s*[\d,]+\. ?\d*",
        r"[\d,]+\s*달러"
    ],
    "rating": [
        r"(\d+\. ?\d*)\s*(? :out of|\/)\s*5",
        r"★+",
        r"(\d+\.?\d*)\s*점",
        r"평점[:\s]*(\d+\.?\d*)"
    ],
    "review_count": [
        r"(\d+[\d,]*)\s*(? :reviews?|리뷰)",
        r"(\d+[\d,]*)\s*(?:ratings?|평가)"
    ]
}

# 제품 도메인 식별
PRODUCT_DOMAINS = [
    "amazon. com", "coupang.com", "musinsa.com", "ebay.com",
    "bestbuy.com", "newegg.com", "walmart.com", "target.com",
    "stockx.com", "goat.com", "nike.com", "adidas.com"
]


class EnhancedCrawler: 
    """
    강화된 크롤러:  대량 크롤링 + 제품 스니펫 추출
    """
    
    def __init__(self):
        self.session = requests.Session()
        self.crawl_stats = {
            "attempted":  0,
            "success": 0,
            "failed": 0,
            "products_found": 0,
            "images_found": 0
        }
    
    def _get_headers(self) -> Dict: 
        return {
            "User-Agent": random. choice(USER_AGENTS),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language":  "en-US,en;q=0.9,ko;q=0.8",
            "Accept-Encoding":  "gzip, deflate, br",
            "Connection": "keep-alive",
        }
    
    def fetch_html(self, url:  str) -> Optional[str]: 
        """URL에서 HTML 가져오기"""
        try:
            self.crawl_stats["attempted"] += 1
            resp = self.session. get(
                url, 
                headers=self._get_headers(), 
                timeout=REQUEST_TIMEOUT,
                allow_redirects=True
            )
            resp.raise_for_status()
            self.crawl_stats["success"] += 1
            return resp.text
        except Exception as e:
            self.crawl_stats["failed"] += 1
            logger.warning(f"Failed to fetch {url}: {e}")
            return None
    
    def extract_article_content(self, html:  str, url: str) -> Dict:
        """기사 콘텐츠 추출"""
        if not html:
            return {}
        
        soup = BeautifulSoup(html, "html.parser")
        
        # 제목 추출
        title = None
        for selector in ["h1", "title", ". article-title", ".post-title", "[itemprop='headline']"]:
            tag = soup.select_one(selector)
            if tag: 
                title = tag. get_text(strip=True)
                break
        
        # 본문 추출 (여러 전략)
        content = ""
        for selector in ["article", ". article-content", ".post-content", ".entry-content", "main", ".content"]: 
            container = soup.select_one(selector)
            if container: 
                paragraphs = container. find_all("p")
                content = " ".join(p.get_text(strip=True) for p in paragraphs if p.get_text(strip=True))
                if len(content) >= MIN_CONTENT_LENGTH // 2:
                    break
        
        # 본문이 부족하면 전체 p 태그 수집
        if len(content) < MIN_CONTENT_LENGTH // 2:
            all_paragraphs = soup.find_all("p")
            content = " ".join(p.get_text(strip=True) for p in all_paragraphs if len(p.get_text(strip=True)) > 50)
        
        # 이미지 추출 (최대 6개)
        images = []
        for img in soup.find_all("img", limit=10):
            src = img.get("src") or img.get("data-src") or img.get("data-lazy-src")
            if src:
                if not src.startswith("http"):
                    src = urljoin(url, src)
                if self._is_valid_image(src):
                    images. append(src)
                    self.crawl_stats["images_found"] += 1
                if len(images) >= 6:
                    break
        
        # OG 이미지
        og_image = None
        og_tag = soup.find("meta", property="og:image") or soup.find("meta", attrs={"name": "twitter:image"})
        if og_tag:
            og_image = og_tag.get("content")
        
        # 메타 설명
        description = ""
        desc_tag = soup. find("meta", attrs={"name": "description"}) or soup.find("meta", property="og:description")
        if desc_tag:
            description = desc_tag. get("content", "")
        
        return {
            "url": url,
            "title": title or "Untitled",
            "text": content,
            "description": description,
            "images": images,
            "og_image": og_image,
            "domain": urlparse(url).netloc
        }
    
    def extract_product_snippet(self, html:  str, url: str) -> Optional[Dict]:
        """제품 스니펫 추출 (가격, 평점, 리뷰 수, 이미지)"""
        if not html:
            return None
        
        soup = BeautifulSoup(html, "html.parser")
        domain = urlparse(url).netloc.lower()
        
        # 제품 도메인 확인
        is_product_domain = any(pd in domain for pd in PRODUCT_DOMAINS)
        
        product = {
            "url":  url,
            "domain": domain,
            "title": None,
            "price": None,
            "currency": None,
            "rating": None,
            "review_count": None,
            "image":  None,
            "buy_link": url if is_product_domain else None,
            "pros": [],
            "cons": []
        }
        
        # 제목
        for selector in ["h1", ". product-title", "[data-testid='product-title']", "#productTitle"]:
            tag = soup.select_one(selector)
            if tag: 
                product["title"] = tag.get_text(strip=True)[:200]
                break
        
        # 가격 추출
        price_text = soup.get_text()
        for pattern in PRODUCT_PATTERNS["price"]:
            match = re.search(pattern, price_text)
            if match: 
                product["price"] = match.group()
                if "$" in product["price"] or "USD" in product["price"]:
                    product["currency"] = "USD"
                elif "₩" in product["price"] or "원" in product["price"]: 
                    product["currency"] = "KRW"
                break
        
        # 평점 추출
        for pattern in PRODUCT_PATTERNS["rating"]: 
            match = re.search(pattern, price_text)
            if match: 
                product["rating"] = match.group(1) if match.groups() else match.group()
                break
        
        # 리뷰 수 추출
        for pattern in PRODUCT_PATTERNS["review_count"]:
            match = re.search(pattern, price_text)
            if match:
                product["review_count"] = match.group(1) if match.groups() else match.group()
                break
        
        # 제품 이미지
        for selector in [".product-image img", "#main-image", "[data-testid='product-image']", ".gallery img"]:
            img = soup.select_one(selector)
            if img:
                src = img.get("src") or img.get("data-src")
                if src: 
                    product["image"] = urljoin(url, src) if not src.startswith("http") else src
                    break
        
        # OG 이미지 폴백
        if not product["image"]:
            og_img = soup.find("meta", property="og:image")
            if og_img:
                product["image"] = og_img.get("content")
        
        # 장단점 추출 (리뷰 섹션에서)
        for selector in [".pros", ".advantages", "[data-testid='pros']"]:
            container = soup.select_one(selector)
            if container:
                product["pros"] = [li.get_text(strip=True) for li in container.find_all("li")][: 5]
                break
        
        for selector in [".cons", ".disadvantages", "[data-testid='cons']"]: 
            container = soup. select_one(selector)
            if container:
                product["cons"] = [li.get_text(strip=True) for li in container.find_all("li")][:5]
                break
        
        if product["title"] or product["price"]:
            self. crawl_stats["products_found"] += 1
            return product
        
        return None
    
    def _is_valid_image(self, src: str) -> bool:
        """유효한 이미지 URL인지 확인"""
        if not src:
            return False
        # 작은 아이콘/로고 제외
        exclude_patterns = ["logo", "icon", "avatar", "sprite", "1x1", "pixel", "tracking"]
        return not any(p in src.lower() for p in exclude_patterns)
    
    def crawl_sources(self, urls: List[str]) -> Tuple[List[Dict], List[Dict]]: 
        """
        여러 소스 동시 크롤링
        Returns:  (articles, products)
        """
        articles = []
        products = []
        
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            future_to_url = {executor.submit(self. fetch_html, url): url for url in urls[: MAX_PAGES]}
            
            for future in as_completed(future_to_url):
                url = future_to_url[future]
                try: 
                    html = future.result()
                    if html:
                        # 기사 콘텐츠 추출
                        article = self. extract_article_content(html, url)
                        if article. get("text") and len(article["text"]) >= MIN_CONTENT_LENGTH // 2:
                            articles.append(article)
                        
                        # 제품 스니펫 추출
                        product = self.extract_product_snippet(html, url)
                        if product:
                            products.append(product)
                        
                        # Rate limiting
                        time. sleep(random.uniform(0.5, 1.5))
                except Exception as e: 
                    logger. error(f"Error processing {url}: {e}")
        
        return articles, products
    
    def discover_links(self, base_url: str, html: str, max_links: int = 20) -> List[str]:
        """페이지에서 추가 링크 발견"""
        if not html:
            return []
        
        soup = BeautifulSoup(html, "html.parser")
        base_domain = urlparse(base_url).netloc
        links = []
        
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if not href. startswith("http"):
                href = urljoin(base_url, href)
            
            parsed = urlparse(href)
            # 같은 도메인 또는 허용된 도메인만
            if parsed.netloc == base_domain or any(pd in parsed. netloc for pd in PRODUCT_DOMAINS):
                if href not in links and "/tag/" not in href and "/category/" not in href: 
                    links. append(href)
            
            if len(links) >= max_links: 
                break
        
        return links
    
    def deep_crawl(self, seed_urls: List[str], depth: int = 2) -> Tuple[List[Dict], List[Dict]]:
        """
        깊이 기반 크롤링 (더 많은 콘텐츠 수집)
        """
        all_urls = set(seed_urls)
        visited = set()
        all_articles = []
        all_products = []
        
        for d in range(depth):
            current_batch = list(all_urls - visited)[:MAX_PAGES // depth]
            
            for url in current_batch:
                if url in visited:
                    continue
                visited.add(url)
                
                html = self.fetch_html(url)
                if html:
                    # 콘텐츠 추출
                    article = self. extract_article_content(html, url)
                    if article.get("text") and len(article["text"]) >= MIN_CONTENT_LENGTH // 2:
                        all_articles.append(article)
                    
                    product = self.extract_product_snippet(html, url)
                    if product: 
                        all_products.append(product)
                    
                    # 추가 링크 발견
                    if d < depth - 1:
                        new_links = self.discover_links(url, html)
                        all_urls.update(new_links)
                    
                    time. sleep(random.uniform(0.3, 1.0))
                
                if len(all_articles) >= MAX_PAGES: 
                    break
        
        logger.info(f"Deep crawl stats: {self.crawl_stats}")
        return all_articles, all_products
    
    def get_stats(self) -> Dict:
        """크롤링 통계 반환"""
        return self.crawl_stats


def crawl_for_topic(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """
    주제에 맞는 크롤링 수행
    """
    from config. topics import get_topic_sources
    
    sources = get_topic_sources(topic)
    crawler = EnhancedCrawler()
    
    articles, products = crawler.deep_crawl(sources, depth=2)
    
    logger.info(f"[{topic}] Crawled {len(articles)} articles, {len(products)} products")
    return articles, products
