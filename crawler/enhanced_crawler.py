# -*- coding: utf-8 -*-
"""
강화된 크롤러 - 인코딩 수정 + 이미지 추출 강화
"""
import os
import re
import time
import random
import logging
import requests
import chardet
from typing import List, Dict, Optional, Tuple
from urllib.parse import urljoin, urlparse, quote_plus
from bs4 import BeautifulSoup
from concurrent.futures import ThreadPoolExecutor, as_completed

logger = logging.getLogger("enhanced_crawler")

MIN_CONTENT_LENGTH = int(os.getenv("CRAWL_MIN_CHARS", "200"))
MAX_PAGES = int(os.getenv("CRAWL_MAX_PAGES", "50"))
REQUEST_TIMEOUT = 15
MAX_WORKERS = 6
MAX_RETRIES = 2

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:122.0) Gecko/20100101 Firefox/122.0",
]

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

_crawl_stats = {}


class EnhancedCrawler: 
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9,ko;q=0.8",
            "Accept-Encoding":  "gzip, deflate, br",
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
    
    def _detect_encoding(self, response:  requests.Response) -> str:
        """인코딩 감지 - chardet 사용"""
        # 1. Content-Type 헤더에서 charset 확인
        content_type = response.headers.get('Content-Type', '')
        if 'charset=' in content_type:
            charset = content_type.split('charset=')[-1].split(';')[0].strip()
            if charset and charset.lower() not in ['iso-8859-1', 'latin-1', 'latin1']:
                return charset
        
        # 2. HTML meta 태그에서 charset 확인
        content = response.content[: 4096]
        try:
            text_sample = content.decode('ascii', errors='ignore')
            charset_match = re.search(r'charset=["\']?([^"\'\s>]+)', text_sample, re.IGNORECASE)
            if charset_match: 
                charset = charset_match.group(1)
                if charset.lower() not in ['iso-8859-1', 'latin-1', 'latin1']:
                    return charset
        except: 
            pass
        
        # 3. chardet로 감지
        try:
            detected = chardet.detect(content)
            if detected and detected.get('encoding'):
                confidence = detected.get('confidence', 0)
                if confidence > 0.7:
                    return detected['encoding']
        except: 
            pass
        
        # 4. 기본값
        return 'utf-8'
    
    def fetch_html(self, url: str, retry:  int = 0) -> Optional[str]:
        try:
            self.stats["attempted"] += 1
            
            resp = self.session.get(
                url,
                headers=self._get_headers(),
                timeout=REQUEST_TIMEOUT,
                allow_redirects=True
            )
            resp.raise_for_status()
            
            # 인코딩 감지 및 적용
            encoding = self._detect_encoding(resp)
            
            try:
                html = resp.content.decode(encoding, errors='replace')
            except (UnicodeDecodeError, LookupError):
                try:
                    html = resp.content.decode('utf-8', errors='replace')
                except: 
                    html = resp.text
            
            # 깨진 문자 제거
            html = html.replace('\ufffd', ' ').replace('\x00', '')
            
            self.stats["success"] += 1
            return html
            
        except requests.exceptions.HTTPError as e: 
            if hasattr(e, 'response') and e.response is not None:
                if e.response.status_code in [403, 429] and retry < MAX_RETRIES:
                    self.stats["retried"] += 1
                    time.sleep(random.uniform(2, 5))
                    return self.fetch_html(url, retry + 1)
            self.stats["failed"] += 1
            logger.warning(f"HTTP error {url}: {e}")
        except requests.exceptions.Timeout:
            if retry < MAX_RETRIES:
                self.stats["retried"] += 1
                time.sleep(random.uniform(1, 3))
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
            
            for tag in soup.find_all(["script", "style", "nav", "footer", "header", "aside", "form", "iframe", "noscript", "svg"]):
                tag.decompose()
            
            # 제목 추출
            title = None
            
            # og:title 먼저 시도 (가장 깨끗함)
            og_title = soup.find("meta", property="og:title")
            if og_title and og_title.get("content"):
                title = og_title.get("content", "").strip()[:200]
            
            if not title or len(title) < 5:
                h1 = soup.find("h1")
                if h1:
                    title = h1.get_text(strip=True)[: 200]
            
            if not title or len(title) < 5:
                title_tag = soup.find("title")
                if title_tag: 
                    title = title_tag.get_text(strip=True)[:200]
            
            # 제목에서 깨진 문자 제거
            if title:
                title = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', title)
                title = re.sub(r'\s+', ' ', title).strip()
                # 깨진 문자가 많으면 폐기
                if len([c for c in title if ord(c) > 127 and ord(c) < 256]) > len(title) * 0.3:
                    title = None
            
            # 본문 추출
            content = ""
            
            # 우선순위:  article > main > div.content > body
            for selector in ["article", "main", "[class*='content']", "[class*='article']", "[class*='post']", "body"]:
                container = soup.select_one(selector) if selector.startswith("[") else soup.find(selector)
                if container:
                    paragraphs = container.find_all("p")
                    texts = []
                    for p in paragraphs: 
                        text = p.get_text(strip=True)
                        # 깨진 문자 비율 체크
                        if len(text) > 30: 
                            bad_chars = len([c for c in text if ord(c) > 127 and ord(c) < 256])
                            if bad_chars < len(text) * 0.2:
                                texts.append(text)
                    if texts:
                        content = " ".join(texts)
                        if len(content) >= MIN_CONTENT_LENGTH:
                            break
            
            # content 정리
            if content: 
                content = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', content)
                content = re.sub(r'\s+', ' ', content).strip()
            
            # 이미지 추출 - 더 많이
            images = []
            
            # og:image 먼저
            og_image = None
            og_tag = soup.find("meta", property="og:image")
            if og_tag: 
                og_image = og_tag.get("content")
                if og_image: 
                    if not og_image.startswith("http"):
                        og_image = urljoin(url, og_image)
                    if self._is_valid_image(og_image):
                        images.append(og_image)
            
            # 본문 이미지
            for img in soup.find_all("img", limit=30):
                src = img.get("src") or img.get("data-src") or img.get("data-lazy-src") or img.get("data-original")
                if src: 
                    if not src.startswith("http"):
                        src = urljoin(url, src)
                    if self._is_valid_image(src) and src not in images: 
                        images.append(src)
                        self.stats["images_found"] += 1
                if len(images) >= 12: 
                    break
            
            # srcset에서 이미지 추출
            for img in soup.find_all("img", limit=20):
                srcset = img.get("srcset", "")
                if srcset:
                    for part in srcset.split(","):
                        src = part.strip().split(" ")[0]
                        if src and not src.startswith("http"):
                            src = urljoin(url, src)
                        if src and self._is_valid_image(src) and src not in images:
                            images.append(src)
                            if len(images) >= 15:
                                break
            
            # picture > source
            for source in soup.find_all("source", limit=10):
                src = source.get("srcset", "").split(",")[0].split(" ")[0]
                if src: 
                    if not src.startswith("http"):
                        src = urljoin(url, src)
                    if self._is_valid_image(src) and src not in images: 
                        images.append(src)
            
            # 메타 설명
            description = ""
            desc_tag = soup.find("meta", attrs={"name": "description"})
            if not desc_tag: 
                desc_tag = soup.find("meta", property="og:description")
            if desc_tag:
                description = desc_tag.get("content", "")[: 500]
                description = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', description)
            
            # 최소 검증
            if not title or len(title) < 5:
                return {}
            
            if len(content) < MIN_CONTENT_LENGTH // 2 and not description:
                return {}
            
            return {
                "url": url,
                "title": title,
                "text": content,
                "description": description,
                "images":  images[: 15],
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
            
            og = soup.find("meta", property="og: title")
            if og and og.get("content"):
                product["title"] = og.get("content", "").strip()[:200]
            
            if not product["title"]:
                h1 = soup.find("h1")
                if h1:
                    product["title"] = h1.get_text(strip=True)[:200]
            
            # 제목 정리
            if product["title"]: 
                product["title"] = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', product["title"])
            
            # 가격
            page_text = soup.get_text()
            for pattern in PRICE_PATTERNS:
                try:
                    match = re.search(pattern, page_text)
                    if match:
                        product["price"] = match.group().strip()
                        break
                except: 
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
        if not src.startswith("http"):
            return False
        
        src_lower = src.lower()
        
        # 제외 패턴 (완화)
        exclude = ["logo", "icon", "avatar", "sprite", "1x1", "pixel", "tracking",
                   "badge", "button", "arrow", "loading", "blank", "spacer",
                   "data: image", "base64"]
        
        if any(p in src_lower for p in exclude):
            return False
        
        # 최소 크기 필터 완화
        if "width=1" in src_lower or "height=1" in src_lower:
            return False
        
        return True
    
    def discover_links(self, html: str, base_url: str, max_links: int = 20) -> List[str]:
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
                
                if parsed.netloc == base_domain or any(pd in parsed.netloc for pd in PRODUCT_DOMAINS):
                    skip_patterns = ["/tag/", "/category/", "/author/", "/page/", "#", "javascript:",
                                    "/login", "/signup", "/cart", "/checkout", "/search", "/privacy", "/terms"]
                    if not any(p in href.lower() for p in skip_patterns):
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
            new_links = self.discover_links(html, url, 15) if discover_more else []
            
            time.sleep(random.uniform(0.3, 0.8))
            return article, product, new_links
        
        # 첫 번째 라운드
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            futures = {executor.submit(process_url, url): url for url in all_urls}
            
            for future in as_completed(futures):
                try:
                    article, product, new_links = future. result()
                    
                    if article and article.get("title") and article.get("text"):
                        if len(article["text"]) >= MIN_CONTENT_LENGTH // 2:
                            articles.append(article)
                    
                    if product:
                        products.append(product)
                    
                    for link in new_links:
                        if link not in processed and len(all_urls) < MAX_PAGES: 
                            all_urls.append(link)
                
                except Exception as e: 
                    logger.error(f"Error processing:  {e}")
        
        # 두 번째 라운드 - 더 많은 기사 확보
        remaining_urls = [u for u in all_urls if u not in processed][: 15]
        if remaining_urls:
            with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
                futures = {executor.submit(process_url, url): url for url in remaining_urls}
                
                for future in as_completed(futures):
                    try: 
                        article, product, _ = future.result()
                        
                        if article and article.get("title") and article.get("text"):
                            articles.append(article)
                        
                        if product: 
                            products.append(product)
                    except: 
                        pass
        
        logger.info(f"Crawled:  {len(articles)} articles, {len(products)} products")
        return articles, products
    
    def get_stats(self) -> Dict:
        return self.stats


def get_crawl_stats() -> Dict:
    """외부에서 크롤링 통계 가져오기"""
    return _crawl_stats


def crawl_for_topic(topic: str) -> Tuple[List[Dict], List[Dict]]: 
    global _crawl_stats
    
    try:
        from config.topics import get_topic_sources
        sources = get_topic_sources(topic)
    except ImportError: 
        sources = ["https://news.ycombinator.com/"]
    
    crawler = EnhancedCrawler()
    articles, products = crawler.crawl_urls(sources, discover_more=True)
    
    _crawl_stats = crawler.get_stats()
    logger.info(f"[{topic}] Crawl stats: {_crawl_stats}")
    return articles, products
