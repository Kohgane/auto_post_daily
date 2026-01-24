# -*- coding: utf-8 -*-
"""
강화된 크롤러 - TMDB/YouTube 통합 + 풍부한 콘텐츠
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
MAX_PER_DOMAIN = 2
REQUEST_TIMEOUT = 20
MAX_WORKERS = 5
MAX_RETRIES = 3

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0",
]

HOMEPAGE_PATTERNS = [
    r'^https?://[^/]+/? $',
    r'^https?://[^/]+/?(index\.html? )?$',
    r'^https?://[^/]+/?(home)?/? $',
    r'^https?://[^/]+/(fashion|beauty|style|news)/?$',
    r'^https?://[^/]+/[a-z-]+/?$',
]

ARTICLE_PATTERNS = [
    r'/\d{4}/\d{2}/',
    r'/story/',
    r'/article/',
    r'/post/',
    r'/news/',
    r'/[a-z-]+-[a-z-]+-[a-z-]+',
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
            "Accept-Encoding":  "gzip, deflate, br",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
        })
        self.stats = {
            "attempted":  0,
            "success": 0,
            "failed": 0,
            "filtered": 0,
            "skipped_homepage": 0,
            "images_found": 0
        }
        self.domain_count: Dict[str, int] = {}
        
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
    
    def _is_homepage(self, url: str) -> bool:
        for pattern in HOMEPAGE_PATTERNS:
            if re.match(pattern, url, re.IGNORECASE):
                return True
        return False
    
    def _is_article_url(self, url: str) -> bool:
        if self._is_homepage(url):
            return False
        
        for pattern in ARTICLE_PATTERNS:
            if re.search(pattern, url, re.IGNORECASE):
                return True
        
        path = urlparse(url).path
        if len(path) > 20 and path.count('/') >= 2:
            return True
        
        return False
    
    def _can_add_from_domain(self, domain: str) -> bool:
        return self.domain_count.get(domain, 0) < MAX_PER_DOMAIN
    
    def _add_to_domain_count(self, domain: str):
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
        """주제 관련성 체크 - 더 엄격하게"""
        combined = f"{title} {text}".lower()
        
        # 제외 키워드 체크 (하나라도 있으면 제외)
        for kw in self.exclude_keywords:
            if kw. lower() in combined:
                self.stats["filtered"] += 1
                logger.debug(f"Excluded by keyword: {kw}")
                return False
        
        # 필수 키워드가 없으면 모든 기사 허용 (하위 호환)
        if not self.keywords:
            return True
        
        # 필수 키워드 체크 (하나 이상 포함되어야 함)
        match_count = 0
        for kw in self.keywords:
            if kw.lower() in combined:
                match_count += 1
        
        # 최소 1개 이상의 키워드 매칭 필요
        if match_count == 0:
            self.stats["filtered"] += 1
            logger.debug(f"No keyword match in:  {title[: 50]}")
            return False
        
        return True
    
    def _is_actual_article_content(self, title: str, text: str) -> bool:
        if not text:
            return False
        
        if len(text) < MIN_CONTENT_LENGTH:
            return False
        
        sentences = [s.strip() for s in text.split('.') if len(s.strip()) > 10]
        if sentences:
            avg_sentence_len = sum(len(s) for s in sentences) / len(sentences)
            if avg_sentence_len < 30 and len(sentences) > 10:
                return False
        
        title_words = [w.lower() for w in title.split() if len(w) > 3]
        text_lower = text.lower()
        title_match_count = sum(1 for w in title_words if w in text_lower)
        
        if len(title_words) > 0 and title_match_count / len(title_words) < 0.3:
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
                if " | " in title: 
                    title = title.split(" | ")[0].strip()
                if " - " in title and len(title.split(" - ")[0]) > 20:
                    title = title.split(" - ")[0].strip()
            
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
                            if len(text) > 40:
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
            
            if not self._is_actual_article_content(title or "", content):
                logger.debug(f"Skipped (not article): {url}")
                return {}
            
            if not self._is_relevant(title or "", content):
                return {}
            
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
                "images":  images[:10],
                "og_image": og_image,
                "domain": urlparse(url).netloc
            }
        except Exception as e: 
            logger.error(f"Extract error: {url}:  {e}")
            return {}
    
    def _is_valid_image(self, src: str) -> bool:
        if not src or not src.startswith("http"):
            return False
        src_lower = src.lower()
        exclude = ["logo", "icon", "avatar", "sprite", "1x1", "pixel", "tracking",
                   "badge", "button", "arrow", "loading", "blank", "spacer", ".gif"]
        return not any(p in src_lower for p in exclude)
    
    def discover_article_links(self, html:  str, base_url: str, max_links: int = 20) -> List[str]:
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
        
        for url in urls[:10]: 
            html = self.fetch_html(url)
            if html: 
                article_links = self.discover_article_links(html, url, 15)
                for link in article_links:
                    if link not in all_urls:
                        all_urls.append(link)
                
                if self._is_article_url(url) and url not in all_urls:
                    all_urls.append(url)
            
            time.sleep(random.uniform(0.5, 1.0))
        
        logger.info(f"Found {len(all_urls)} article URLs from {len(urls)} sources")
        
        if not all_urls:
            all_urls = urls[:MAX_PAGES]
        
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
        
        logger.info(f"Crawled: {len(articles)} articles from {len(self.domain_count)} domains")
        return articles, products
    
    def get_stats(self) -> Dict:
        return self.stats


def get_crawl_stats() -> Dict:
    return _crawl_stats


def crawl_for_topic(topic: str) -> Tuple[List[Dict], List[Dict]]:
    global _crawl_stats
    
    topic_key = topic.lower().replace(" ", "-")
    
    # ===== 1. 영화 주제 - TMDB (2개만, 더 풍부하게) =====
    if "movie" in topic_key or "film" in topic_key: 
        try:
            from config.my_movies import get_random_movies, get_movie_with_details
            movies = get_random_movies(2)
            
            if movies:
                articles = []
                for movie in movies:
                    details = get_movie_with_details(movie.get("id")) or movie
                    
                    title = details.get("title", "") or movie.get("title", "")
                    title_original = details.get("title_original", "") or movie.get("title_original", "")
                    year = details.get("year", "") or movie.get("year", "")
                    overview = details.get("overview", "") or movie.get("overview", "")
                    genres = details.get("genres_str", "") or ", ".join(details.get("genres", []))
                    director = details.get("director", "")
                    cast = details.get("cast_str", "") or ", ".join(details.get("cast", [])[:5])
                    rating = details.get("rating", 0) or movie.get("rating", 0)
                    runtime = details.get("runtime_str", "")
                    trailer_url = details.get("trailer_url", "")
                    reviews = details.get("reviews", [])
                    
                    import re
                    is_korean = bool(re.search(r'[가-힣]', title))
                    
                    text_parts = []
                    
                    if title and year:
                        if is_korean and title_original:
                            intro = f"🎬 {title} / {title_original} ({year})\n\n"
                            intro += f"'{title}' (English: {title_original}) is a captivating Korean film released in {year}. "
                        else:
                            intro = f"🎬 {title} ({year})\n\n"
                            intro += f"'{title}' is a compelling film released in {year}. "
                        intro += "This movie offers a unique cinematic experience."
                        text_parts.append(intro)
                    
                    if genres:
                        text_parts.append(f"\n\n📂 Genre: {genres}\n\nAs a {genres} film, it expertly blends storytelling elements.")
                    
                    if overview:
                        text_parts.append(f"\n\n📖 Synopsis:\n\n{overview}")
                    
                    if director:
                        text_parts.append(f"\n\n🎥 Director: {director}\n\nUnder {director}'s skilled direction, every frame is meticulously composed.")
                    
                    if cast:
                        text_parts.append(f"\n\n⭐ Cast: {cast}\n\nThe ensemble cast delivers exceptional performances.")
                    
                    if rating:
                        rating_desc = "masterpiece" if rating >= 8.5 else "excellent" if rating >= 8 else "great" if rating >= 7 else "good"
                        text_parts.append(f"\n\n📊 Rating: {rating}/10 ({rating_desc})")
                    
                    if runtime:
                        text_parts.append(f"\n\n⏱ Runtime: {runtime}")
                    
                    if reviews:
                        review_text = "\n\n💬 Reviews:\n\n"
                        for review in reviews[:2]:
                            content = review.get("content", "")[:200]
                            if content:
                                review_text += f'"{content}..." — {review.get("author", "Viewer")}\n\n'
                        text_parts.append(review_text)
                    
                    text_parts.append(f"\n\n🎯 Highly recommended for fans of {genres.split(',')[0] if genres else 'cinema'}!")
                    
                    full_text = "\n".join(text_parts)
                    
                    images = []
                    for img in [details.get("poster"), details.get("backdrop"), movie.get("poster"), movie.get("backdrop")]:
                        if img and str(img).startswith("http") and img not in images:
                            images.append(img)
                    
                    goods_keywords = [f"{title} 포스터", f"{title} OST", f"{title} 굿즈", f"{title} DVD"]
                    if director:
                        goods_keywords.append(f"{director} 감독 영화")
                    if cast:
                        goods_keywords.append(f"{cast.split(',')[0].strip()} 출연작")
                    
                    articles.append({
                        "url": details.get("tmdb_url", "") or f"https://www.themoviedb.org/movie/{movie.get('id')}",
                        "title": f"{title} ({year}) Review",
                        "text": full_text,
                        "description": f"🎬 {title} ({year}) | {genres} | ⭐ {rating}/10",
                        "images": images,
                        "og_image": images[0] if images else "",
                        "domain": "themoviedb.org",
                        "goods_keywords": goods_keywords,
                        "movie_title": title,
                        "director": director,
                        "cast": cast,
                    })
                
                if articles:
                    logger.info(f"[{topic}] Got {len(articles)} movies from TMDB")
                    _crawl_stats = {"source": "tmdb", "count": len(articles)}
                    return articles, []
        except Exception as e:
            logger.warning(f"TMDB fetch failed: {e}")
    
    # ===== 2. 음악 주제 - YouTube (2개만, 더 풍부하게) =====
    if "music" in topic_key or "song" in topic_key:
        try:
            from config.my_music import get_random_tracks, get_track_with_details
            tracks = get_random_tracks(2)
            
            if tracks:
                articles = []
                for track in tracks:
                    details = get_track_with_details(track.get("video_id")) or track
                    
                    title = details.get("title", "") or track.get("title", "")
                    artist = details.get("artist", "") or track.get("artist", "") or details.get("channel", "") or track.get("channel", "")
                    song_title = details.get("song_title", "") or title
                    description_text = details.get("description", "") or track.get("description", "")
                    view_count = details.get("view_count", 0)
                    like_count = details.get("like_count", 0)
                    tags = details.get("tags", [])
                    thumbnail = details.get("thumbnail") or track.get("thumbnail")
                    
                    # ===== 풍부한 본문 생성 =====
                    text_parts = []
                    
                    # 1. 소개
                    intro = f"🎵 {title}\n\n"
                    if artist:
                        intro += f"Performed by {artist}, this track showcases exceptional musical artistry. "
                    intro += "This song has resonated with listeners worldwide, offering a unique blend of melody and emotion."
                    text_parts.append(intro)
                    
                    # 2. 아티스트 정보
                    if artist:
                        artist_text = f"\n\n🎤 Artist: {artist}\n\n"
                        artist_text += f"{artist} delivers an outstanding performance in this track. "
                        artist_text += "The artist's ability to convey emotion through music is evident in every note."
                        text_parts.append(artist_text)
                    
                    # 3. 곡 설명
                    if description_text:
                        desc_clean = description_text[:600].replace("\n", " ").strip()
                        if desc_clean:
                            text_parts.append(f"\n\n📝 About:\n\n{desc_clean}")
                    
                    # 4. 통계
                    if view_count > 0 or like_count > 0:
                        stats_text = "\n\n📊 Stats:\n\n"
                        if view_count > 0:
                            view_str = f"{view_count:,}" if view_count < 1000000 else f"{view_count/1000000:.1f}M"
                            stats_text += f"Views: {view_str} | "
                        if like_count > 0:
                            like_str = f"{like_count:,}" if like_count < 100000 else f"{like_count/1000:.0f}K"
                            stats_text += f"Likes: {like_str}"
                        text_parts.append(stats_text)
                    
                    # 5. 태그
                    if tags:
                        text_parts.append(f"\n\n🏷 Tags: {', '.join(tags[:6])}")
                    
                    # 6. 추천
                    text_parts.append("\n\n🎯 Recommendation:\n\nA must-listen for music lovers. Add it to your playlist!")
                    
                    full_text = "\n".join(text_parts)
                    
                    # 관련 검색어 (아티스트/곡 관련)
                    goods_keywords = []
                    if artist:
                        goods_keywords.extend([
                            f"{artist} 앨범",
                            f"{artist} 굿즈",
                            f"{artist} 포스터",
                            f"{artist} CD",
                        ])
                    else:
                        goods_keywords.extend([
                            f"{song_title} 앨범",
                            "음악 앨범",
                            "LP 레코드",
                        ])
                    goods_keywords.append("헤드폰")
                    goods_keywords.append("블루투스 스피커")
                    
                    articles.append({
                        "url": details.get("url", "") or track.get("url", ""),
                        "title": f"{artist} - {song_title[:30]} Review" if artist else f"{title[:40]} Review",
                        "text": full_text,
                        "description": f"🎤 {artist} - {song_title}" if artist else f"🎵 {title}",
                        "images": [thumbnail] if thumbnail else [],
                        "og_image": thumbnail or "",
                        "domain": "youtube.com",
                        "embed_url": details.get("embed_url", "") or track.get("embed_url", ""),
                        "goods_keywords": goods_keywords,
                        "artist": artist,
                        "song_title": song_title,
                    })
                
                if articles:
                    logger.info(f"[{topic}] Got {len(articles)} tracks from YouTube")
                    _crawl_stats = {"source": "youtube", "count": len(articles)}
                    return articles, []
        except Exception as e:
            logger.warning(f"YouTube fetch failed: {e}")
            import traceback
            traceback.print_exc()
    
    # ===== 3. 블록체인/경제/IT - RSS =====
    if topic_key in ["blockchain", "economy", "it-tech"]:
        try:
            from crawler.rss_crawler import crawl_rss_for_topic
            articles, products = crawl_rss_for_topic(topic)
            
            if articles:
                logger.info(f"[{topic}] Got {len(articles)} articles from RSS")
                _crawl_stats = {"source": "rss", "count": len(articles)}
                return articles, products
        except Exception as e:
            logger.warning(f"RSS crawl failed: {e}")
    
    # ===== 4. 기본 웹 크롤링 =====
    try:
        from config.topics import get_topic_sources
        sources = get_topic_sources(topic)
    except:
        sources = []
    
    if sources:
        crawler = EnhancedCrawler(topic=topic)
        articles, products = crawler.crawl_urls(sources, discover_more=True)
        _crawl_stats = crawler.get_stats()
        return articles, products
    
    return [], []
