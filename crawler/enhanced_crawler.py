# -*- coding: utf-8 -*-
"""
강화된 크롤러 - 대량 크롤링 + 제품 추출 + 재시도 로직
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

# 설정
MIN_CONTENT_LENGTH = int(os.getenv("CRAWL_MIN_CHARS", "300"))
MAX_PAGES = int(os. getenv("CRAWL_MAX_PAGES", "40"))
REQUEST_TIMEOUT = 12
MAX_WORKERS = 8
MAX_RETRIES = 2

# User-Agent 로테이션
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
]

# 가격 패턴
PRICE_PATTERNS = [
    r"\$\s*[\d,]+(? :\.\d{2})?",
    r"₩\s*[\d,]+",
    r"[\d,]+\s*원",
    r"USD\s*[\d,]+(? :\.\d{2})?",
    r"£\s*[\d,]+(?:\.\d{2})?",
    r"€\s*[\d,]+(?:\.\d{2})?",
]

# 제품 도메인
PRODUCT_DOMAINS = [
    "amazon.com", "coupang.com", "musinsa.com", "ebay.com",
    "bestbuy.com", "walmart.com", "target.com", "sephora.com",
    "yesstyle.com", "asos.com", "ssense. com", "stockx.com"
]


class EnhancedCrawler: 
    """강화된 크롤러"""
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "Accept":  "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9,ko;q=0.8",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection":  "keep-alive",
            "Upgrade-Insecure-Requests": "1",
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
            "User-Agent": random. choice(USER_AGENTS),
            "Referer": "https://www.google.com/",
        }
    
    def fetch_html(self, url:  str, retry:  int = 0) -> Optional[str]:
        """URL에서 HTML 가져오기 (재시도 로직 포함)"""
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
            if resp.encoding is None or resp.encoding == 'ISO-8859-1':
                resp. encoding = resp.apparent_encoding or 'utf-8'
            
            self.stats["success"] += 1
            return resp.text
            
        except requests.exceptions.HTTPError as e: 
            if e.response.status_code == 403 and retry < MAX_RETRIES: 
                self.stats["retried"] += 1
                time.sleep(random. uniform(1, 3))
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
        """기사 콘텐츠 추출"""
        if not html:
            return {}
        
        try:
            soup = BeautifulSoup(html, "html.parser")
            
            # 불필요한 요소 제거
            for tag in soup.find_all(["script", "style", "nav", "footer", "header", "aside", "form", "iframe", "noscript"]):
                tag.decompose()
            
            # 제목 추출
            title = None
            for sel in ["h1", "title"]:
                tag = soup.find(sel)
                if tag:
                    title = tag.get_text(strip=True)[:200]
                    if title and len(title) > 10:
                        break
            
            # OG 제목 폴백
            if not title or len(title) < 10:
                og_title = soup. find("meta", property="og:title")
                if og_title:
                    title = og_title.get("content", "")[:200]
            
            # 본문 추출
            content = ""
            
            # 우선순위별 컨테이너 탐색
            containers = [
                soup.find("article"),
                soup.find("main"),
                soup. find("div", class_=re.compile(r"(article|post|content|entry|story)", re.I)),
                soup. find("div", id=re.compile(r"(article|post|content|main)", re.I)),
            ]
            
            for container in containers: 
                if container: 
                    paragraphs = container. find_all("p")
                    texts = [p.get_text(strip=True) for p in paragraphs if len(p.get_text(strip=True)) > 40]
                    if texts:
                        content = " ".join(texts)
                        if len(content) >= MIN_CONTENT_LENGTH:
                            break
            
            # 폴백:  전체 p 태그
            if len(content) < MIN_CONTENT_LENGTH:
                all_p = soup.find_all("p")
                texts = [p.get_text(strip=True) for p in all_p if len(p.get_text(strip=True)) > 40]
                content = " ".join(texts)
            
            # 이미지 추출 (최대 8개)
            images = []
            for img in soup.find_all("img", limit=20):
                src = img.get("src") or img.get("data-src") or img.get("data-lazy-src") or img.get("data-original")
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
                if og_image and not og_image. startswith("http"):
                    og_image = urljoin(url, og_image)
            
            # 메타 설명
            description = ""
            desc_tag = soup. find("meta", attrs={"name": "description"}) or soup.find("meta", property="og:description")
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
        """제품 정보 추출"""
        if not html:
            return None
        
        try:
            soup = BeautifulSoup(html, "html.parser")
            domain = urlparse(url).netloc.lower()
            is_product_site = any(pd in domain for pd in PRODUCT_DOMAINS)
            
            product = {
                "url": url,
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
            
            # OG 제목 폴백
            if not product["title"]:
                og = soup.find("meta", property="og: title")
                if og:
                    product["title"] = og.get("content", "")[:200]
            
            # 가격
            page_text = soup.get_text()
            for pattern in PRICE_PATTERNS:
                match = re.search(pattern, page_text)
                if match:
                    product["price"] = match.group().strip()
                    break
            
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
            
            # 리뷰 스니펫
            for sel in [".review", ".customer-review", "[data-testid='review']", ".user-review"]: 
                try:
                    review = soup.select_one(sel)
                    if review: 
                        product["review_snippet"] = review.get_text(strip=True)[:200]
                        break
                except: 
                    pass
            
            if product["title"] and (product["price"] or is_product_site):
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
        src_lower = src.lower()
        
        # 제외 패턴
        exclude = ["logo", "icon", "avatar", "sprite", "1x1", "pixel", "tracking", 
                   "badge", "button", "arrow", "loading", "placeholder", "blank",
                   ". gif", "base64,R0lGOD", "data: image/gif"]
        if any(p in src_lower for p in exclude):
            return False
        
        # 최소 크기 확인 (파일명에서 추측)
        size_match = re.search(r'(\d+)x(\d+)', src_lower)
        if size_match: 
            w, h = int(size_match. group(1)), int(size_match. group(2))
            if w < 100 or h < 100:
                return False
        
        return True
    
    def discover_links(self, html:  str, base_url: str, max_links: int = 15) -> List[str]:
        """페이지에서 추가 링크 발견"""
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
                
                # 같은 도메인 또는 제품 도메인
                if parsed.netloc == base_domain or any(pd in parsed. netloc for pd in PRODUCT_DOMAINS):
                    # 필터링
                    skip_patterns = ["/tag/", "/category/", "/author/", "/page/", "#", "javascript:", 
                                    "/login", "/signup", "/cart", "/checkout", "/search"]
                    if not any(p in href. lower() for p in skip_patterns):
                        if href not in links:
                            links.append(href)
                
                if len(links) >= max_links: 
                    break
            
            return links
        except Exception as e:
            logger. error(f"Error discovering links:  {e}")
            return []
    
    def crawl_urls(self, urls: List[str], discover_more: bool = True) -> Tuple[List[Dict], List[Dict]]:
        """여러 URL 크롤링"""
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
            
            time.sleep(random. uniform(0.2, 0.6))
            return article, product, new_links
        
        # 1차 크롤링
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            futures = {executor.submit(process_url, url): url for url in all_urls}
            
            for future in as_completed(futures):
                try:
                    article, product, new_links = future. result()
                    
                    if article and article.get("text") and len(article["text"]) >= MIN_CONTENT_LENGTH // 2:
                        articles.append(article)
                    
                    if product: 
                        products. append(product)
                    
                    # 발견된 링크 추가
                    for link in new_links:
                        if link not in processed and len(all_urls) < MAX_PAGES: 
                            all_urls.append(link)
                
                except Exception as e: 
                    logger.error(f"Error processing:  {e}")
        
        # 2차 크롤링 (발견된 링크)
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
    """주제별 크롤링 수행"""
    try:
        from config. topics import get_topic_sources
        sources = get_topic_sources(topic)
    except ImportError:
        sources = [
            "https://news.ycombinator.com/",
            f"https://www.google.com/search? q={quote_plus(topic)}+news",
        ]
    
    crawler = EnhancedCrawler()
    articles, products = crawler.crawl_urls(sources, discover_more=True)
    
    logger.info(f"[{topic}] Crawl stats: {crawler.get_stats()}")
    return articles, products
