# -*- coding: utf-8 -*-
"""
강화된 크롤러 - 대문페이지 제외 + 중복 도메인 제한
"""
import os
import re
import time
import random
import logging
import requests
from typing import List, Dict, Optional, Tuple, Set
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
from concurrent.futures import ThreadPoolExecutor, as_completed

logger = logging.getLogger("enhanced_crawler")

MIN_CONTENT_LENGTH = int(os.getenv("CRAWL_MIN_CHARS", "300"))
MAX_PAGES = int(os.getenv("CRAWL_MAX_PAGES", "60"))
MAX_PER_DOMAIN = 2  # 도메인당 최대 기사 수
REQUEST_TIMEOUT = 20
MAX_WORKERS = 5
MAX_RETRIES = 3

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0",
]

# 대문페이지 패턴 (이런 URL은 건너뛰기)
HOMEPAGE_PATTERNS = [
    r'^https?://[^/]+/? $',  # 도메인만 있는 경우
    r'^https?://[^/]+/?(index\.html? )?$',
    r'^https?://[^/]+/?(home)?/? $',
    r'^https?://[^/]+/(fashion|beauty|style|news)/?$',  # 카테고리 메인
    r'^https?://[^/]+/[a-z-]+/?$',  # 짧은 경로 (카테고리)
]

# 실제 기사 URL 패턴 (이런 URL만 크롤링)
ARTICLE_PATTERNS = [
    r'/\d{4}/\d{2}/',  # 날짜 포함
    r'/story/',
    r'/article/',
    r'/post/',
    r'/news/',
    r'/[a-z-]+-[a-z-]+-[a-z-]+',  # 슬러그 형태 (word-word-word)
    r'/p/\d+',
    r'/\d+/',
]

_crawl_stats = {}


class EnhancedCrawler:
    def __init__(self, topic: str = ""):
        self.topic = topic
        self.session = requests.Session()
        self.session.headers.update({
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9,ko;q=0.8",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection":  "keep-alive",
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Cache-Control": "max-age=0",
        })
        self.stats = {
            "attempted":  0,
            "success": 0,
            "failed": 0,
            "filtered": 0,
            "skipped_homepage": 0,
            "images_found": 0
        }
        self.domain_count:  Dict[str, int] = {}  # 도메인별 수집 기사 수
        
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
    
    def _is_homepage(self, url:  str) -> bool:
        """대문페이지인지 확인"""
        for pattern in HOMEPAGE_PATTERNS:
            if re.match(pattern, url, re.IGNORECASE):
                return True
        return False
    
    def _is_article_url(self, url:  str) -> bool:
        """실제 기사 URL인지 확인"""
        # 대문페이지면 False
        if self._is_homepage(url):
            return False
        
        # 기사 패턴 중 하나라도 매칭되면 True
        for pattern in ARTICLE_PATTERNS:
            if re.search(pattern, url, re.IGNORECASE):
                return True
        
        # URL 경로가 충분히 길면 기사일 가능성 높음
        path = urlparse(url).path
        if len(path) > 20 and path.count('/') >= 2:
            return True
        
        return False
    
    def _can_add_from_domain(self, domain: str) -> bool:
        """해당 도메인에서 더 추가할 수 있는지 확인"""
        return self.domain_count.get(domain, 0) < MAX_PER_DOMAIN
    
    def _add_to_domain_count(self, domain: str):
        """도메인 카운트 증가"""
        self.domain_count[domain] = self.domain_count.get(domain, 0) + 1
    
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
            
            if resp.encoding is None or resp.encoding.lower() in ['iso-8859-1', 'latin-1']:
                resp.encoding = 'utf-8'
            
            html = resp.text
            html = html.replace('\ufffd', ' ').replace('\x00', '')
            
            self.stats["success"] += 1
            return html
            
        except requests.exceptions.HTTPError as e: 
            status = e.response.status_code if e.response is not None else 0
            if status in [403, 429, 503] and retry < MAX_RETRIES: 
                time.sleep((retry + 1) * random.uniform(2, 4))
                return self.fetch_html(url, retry + 1)
            self.stats["failed"] += 1
        except requests.exceptions.Timeout:
            if retry < MAX_RETRIES:
                time.sleep(random.uniform(1, 3))
                return self.fetch_html(url, retry + 1)
            self.stats["failed"] += 1
        except Exception as e:
            self.stats["failed"] += 1
            logger.warning(f"Error:  {url}:  {e}")
        
        return None
    
    def _is_relevant(self, title: str, text: str) -> bool:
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
        
        self.stats["filtered"] += 1
        return False
    
    def _is_actual_article_content(self, title: str, text:  str) -> bool:
        """실제 기사 내용인지 확인 (대문페이지 내용 필터링)"""
        if not text:
            return False
        
        # 너무 짧은 본문
        if len(text) < MIN_CONTENT_LENGTH: 
            return False
        
        # 대문페이지 특징:  여러 기사 제목이 나열됨
        # 문장이 너무 짧고 많으면 대문페이지일 가능성
        sentences = [s.strip() for s in text.split('.') if len(s.strip()) > 10]
        if sentences: 
            avg_sentence_len = sum(len(s) for s in sentences) / len(sentences)
            if avg_sentence_len < 30 and len(sentences) > 10:
                return False
        
        # 제목이 본문에 포함되어 있으면 실제 기사일 가능성 높음
        title_words = [w.lower() for w in title.split() if len(w) > 3]
        text_lower = text.lower()
        title_match_count = sum(1 for w in title_words if w in text_lower)
        
        if len(title_words) > 0 and title_match_count / len(title_words) < 0.3:
            # 제목과 본문이 거의 관련 없음 = 대문페이지일 가능성
            if len(text) < 500: 
                return False
        
        return True
    
    def extract_article(self, html: str, url: str) -> Dict:
        if not html:
            return {}
        
        try:
            soup = BeautifulSoup(html, "html.parser")
            
            for tag in soup.find_all(["script", "style", "nav", "footer", "header", "aside", "form", "iframe", "noscript", "svg"]):
                tag.decompose()
            
            # 제목 추출
            title = None
            
            for selector in [("meta", {"property": "og:title"}), ("meta", {"name": "title"})]:
                tag = soup.find(selector[0], selector[1])
                if tag and tag.get("content"):
                    title = tag.get("content", "").strip()[:200]
                    break
            
            if not title:
                h1 = soup.find("h1")
                if h1:
                    title = h1.get_text(strip=True)[:200]
            
            if not title:
                title_tag = soup.find("title")
                if title_tag: 
                    title = title_tag.get_text(strip=True)[:200]
            
            if title:
                title = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', title)
                title = re.sub(r'\s+', ' ', title).strip()
                # 사이트 이름 제거 (예: "Article Title | Site Name")
                if " | " in title:
                    title = title.split(" | ")[0].strip()
                if " - " in title and len(title.split(" - ")[0]) > 20:
                    title = title.split(" - ")[0].strip()
            
            # 본문 추출
            content = ""
            
            for selector in ["article", "main", "[class*='article-body']", "[class*='post-content']", 
                           "[class*='entry-content']", "[class*='story-body']", "[class*='content']", "body"]:
                try:
                    if selector.startswith("["):
                        container = soup.select_one(selector)
                    else:
                        container = soup.find(selector)
                    
                    if container:
                        paragraphs = container.find_all("p")
                        texts = []
                        for p in paragraphs:
                            text = p.get_text(strip=True)
                            if len(text) > 40:  # 최소 문장 길이 증가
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
            
            # 실제 기사인지 확인
            if not self._is_actual_article_content(title or "", content):
                logger.debug(f"Skipped (not article): {url}")
                return {}
            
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
            desc_tag = soup.find("meta", attrs={"name": "description"}) or soup.find("meta", property="og:description")
            if desc_tag and desc_tag.get("content"):
                description = desc_tag.get("content", "")[: 500]
            
            if not title or len(title) < 10:
                return {}
            
            return {
                "url": url,
                "title": title,
                "text": content,
                "description": description,
                "images": images[:10],
                "og_image": og_image,
                "domain": urlparse(url).netloc
            }
        except Exception as e: 
            logger.error(f"Extract error: {url}: {e}")
            return {}
    
    def _is_valid_image(self, src: str) -> bool:
        if not src or not src.startswith("http"):
            return False
        src_lower = src.lower()
        exclude = ["logo", "icon", "avatar", "sprite", "1x1", "pixel", "tracking",
                   "badge", "button", "arrow", "loading", "blank", "spacer", ". gif"]
        return not any(p in src_lower for p in exclude)
    
    def discover_article_links(self, html:  str, base_url: str, max_links: int = 20) -> List[str]:
        """기사 링크만 추출 (대문페이지 링크 제외)"""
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
                
                # 같은 도메인이고 기사 URL 패턴인 경우만
                if parsed.netloc == base_domain: 
                    if self._is_article_url(href):
                        skip = ["/tag/", "/category/", "/author/", "/page/", "#", "javascript:",
                                "/login", "/signup", "/cart", "/search", "/about", "/contact"]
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
        all_urls = []
        processed:  Set[str] = set()
        
        # 초기 URL에서 기사 링크 발견
        for url in urls[: 10]: 
            html = self.fetch_html(url)
            if html: 
                # 대문페이지에서 기사 링크 추출
                article_links = self.discover_article_links(html, url, 15)
                for link in article_links:
                    if link not in all_urls:
                        all_urls.append(link)
                
                # 자체가 기사 URL이면 추가
                if self._is_article_url(url) and url not in all_urls:
                    all_urls.append(url)
            
            time.sleep(random.uniform(0.5, 1.0))
        
        logger.info(f"Found {len(all_urls)} article URLs from {len(urls)} sources")
        
        if not all_urls:
            all_urls = urls[: MAX_PAGES]
        
        def process_url(url):
            if url in processed:
                return None
            
            domain = urlparse(url).netloc
            if not self._can_add_from_domain(domain):
                return None
            
            processed.add(url)
            
            html = self.fetch_html(url)
            if not html: 
                return None
            
            article = self.extract_article(html, url)
            
            time.sleep(random.uniform(0.5, 1.0))
            return article
        
        # 크롤링
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            futures = {executor.submit(process_url, url): url for url in all_urls[: MAX_PAGES]}
            
            for future in as_completed(futures):
                try:
                    article = future.result()
                    
                    if article and article.get("title") and article.get("text"):
                        domain = article.get("domain", "")
                        if self._can_add_from_domain(domain):
                            articles.append(article)
                            self._add_to_domain_count(domain)
                            logger.info(f"✓ {article['title'][: 50]}... ({domain})")
                except Exception as e: 
                    logger.error(f"Error:  {e}")
        
        logger.info(f"Crawled:  {len(articles)} articles from {len(self.domain_count)} domains")
        return articles, products
    
    def get_stats(self) -> Dict:
        return self.stats


def get_crawl_stats() -> Dict:
    return _crawl_stats


def crawl_for_topic(topic: str) -> Tuple[List[Dict], List[Dict]]:
    global _crawl_stats
    
    topic_key = topic.lower().replace(" ", "-")
    
    # 영화 주제면 TMDB에서 가져오기
    if "movie" in topic_key or "film" in topic_key: 
        try:
            from config.my_movies import get_random_movies, get_movie_with_details
            movies = get_random_movies(8)
            
            articles = []
            for movie in movies:
                # 상세 정보 가져오기
                details = get_movie_with_details(movie.get("id")) or movie
                
                articles.append({
                    "url": details.get("tmdb_url", ""),
                    "title": details.get("title", ""),
                    "text": details.get("overview", ""),
                    "description": f"{details.get('title')} ({details.get('year')}) - {details.get('genres_str', '')}. 감독:  {details.get('director', '')}. 출연: {details.get('cast_str', '')}. 평점: {details.get('rating', 0)}/10",
                    "images": [details.get("poster"), details.get("backdrop")],
                    "og_image": details.get("poster"),
                    "domain": "themoviedb.org",
                })
            
            logger.info(f"[{topic}] Got {len(articles)} movies from TMDB")
            _crawl_stats = {"source": "tmdb", "count": len(articles)}
            return articles, []
        except Exception as e:
            logger.warning(f"TMDB fetch failed: {e}")
    
    # 음악 주제면 YouTube에서 가져오기
    if "music" in topic_key or "song" in topic_key: 
        try:
            from config.my_music import get_random_tracks, get_track_with_details
            tracks = get_random_tracks(8)
            
            articles = []
            for track in tracks: 
                # 상세 정보 가져오기
                details = get_track_with_details(track.get("video_id")) or track
                
                articles.append({
                    "url": details.get("url", ""),
                    "title": details.get("title", ""),
                    "text": details.get("description", ""),
                    "description": f"{details.get('artist', '')} - {details.get('song_title', '')}. {details.get('channel', '')}",
                    "images": [details.get("thumbnail")],
                    "og_image": details.get("thumbnail"),
                    "domain": "youtube.com",
                    "embed_url": details.get("embed_url", ""),
                })
            
            logger.info(f"[{topic}] Got {len(articles)} tracks from YouTube")
            _crawl_stats = {"source": "youtube", "count": len(articles)}
            return articles, []
        except Exception as e:
            logger.warning(f"YouTube fetch failed: {e}")
    
    # 기존 크롤링 로직
    try:
        from config.topics import get_topic_sources
        sources = get_topic_sources(topic)
        logger.info(f"[{topic}] Crawling {len(sources)} sources")
    except Exception as e:
        logger.warning(f"Failed to get sources: {e}")
        sources = ["https://www.bbc.com/news"]
    
    crawler = EnhancedCrawler(topic=topic)
    articles, products = crawler.crawl_urls(sources, discover_more=True)
    
    _crawl_stats = crawler.get_stats()
    logger.info(f"[{topic}] Stats: {_crawl_stats}")
    return articles, products
