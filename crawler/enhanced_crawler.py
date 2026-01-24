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
            movies = get_random_movies(2)  # 2개만!
            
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
                    
                    # 한국 영화인지 확인 (제목이 한글이면)
                    import re
                    is_korean = bool(re.search(r'[가-힣]', title))
                    
                    # ===== 매우 풍부한 본문 생성 (영어 + 한국어) =====
                    text_parts = []
                    
                    # 1. 영화 소개 (한국 영화면 영어 제목도 표시)
                    if title and year:
                        if is_korean and title_original:
                            intro = f"🎬 {title} / {title_original} ({year})\n\n"
                            intro += f"'{title}' (English: {title_original}) is a captivating Korean film released in {year}. "
                            intro += "This Korean cinema gem has garnered international attention for its unique storytelling and cultural depth."
                        else:
                            intro = f"🎬 {title} ({year})\n\n"
                            intro += f"'{title}' is a compelling film released in {year}. "
                        intro += f"This movie offers a unique cinematic experience that resonates with viewers worldwide."
                        text_parts.append(intro)
                    
                    # 2. 장르 및 분위기
                    if genres:
                        genre_text = f"\n\n📂 Genre: {genres}\n\n"
                        genre_text += f"As a {genres} film, {title} expertly blends multiple storytelling elements to create an immersive viewing experience. "
                        genre_text += "The genre combination provides a perfect balance of entertainment and emotional depth."
                        text_parts.append(genre_text)
                    
                    # 3. 줄거리 (상세하게)
                    if overview:
                        plot_text = f"\n\n📖 Synopsis:\n\n{overview}\n\n"
                        plot_text += "The story unfolds with masterful pacing, keeping viewers engaged from the opening scene to the final credits. "
                        plot_text += "Each plot development is carefully crafted to maintain tension while delivering meaningful character moments."
                        text_parts.append(plot_text)
                    
                    # 4. 감독 정보 (상세하게)
                    if director:
                        director_text = f"\n\n🎥 Director: {director}\n\n"
                        director_text += f"Under the skilled direction of {director}, every frame of {title} is meticulously composed. "
                        director_text += f"The director's unique vision brings out the best in both the narrative and the performances. "
                        director_text += f"{director}'s approach to storytelling elevates the material, creating memorable cinematic moments."
                        text_parts.append(director_text)
                    
                    # 5. 출연진 정보 (상세하게)
                    if cast:
                        cast_text = f"\n\n⭐ Cast: {cast}\n\n"
                        cast_text += f"The film boasts an exceptional ensemble cast. Each actor brings depth and authenticity to their role, "
                        cast_text += "creating characters that feel genuinely real and relatable. "
                        cast_text += "The chemistry between the cast members enhances every scene, making the emotional beats land with powerful impact."
                        text_parts.append(cast_text)
                    
                    # 6. 평점 및 런타임
                    if rating:
                        rating_desc = "masterpiece" if rating >= 8.5 else "excellent" if rating >= 8 else "great" if rating >= 7 else "good" if rating >= 6 else "decent"
                        rating_text = f"\n\n📊 Rating: {rating}/10 ({rating_desc})\n\n"
                        rating_text += f"With an impressive score of {rating}/10 on TMDB, {title} has been widely praised by both critics and audiences. "
                        rating_text += "The film's rating reflects its quality storytelling, strong performances, and overall production value."
                        text_parts.append(rating_text)
                    
                    if runtime:
                        text_parts.append(f"\n\n⏱ Runtime: {runtime}\n\nThe film's {runtime} runtime is perfectly paced, never feeling rushed or overly drawn out.")
                    
                    # 7. 리뷰 (있는 경우)
                    if reviews:
                        review_text = "\n\n💬 What Viewers Say:\n\n"
                        for review in reviews[:3]:
                            author = review.get("author", "Viewer")
                            content = review.get("content", "")[:300]
                            if content:
                                review_text += f'"{content}..." — {author}\n\n'
                        text_parts.append(review_text)
                    
                    # 8. 추천 문구
                    rec_text = f"\n\n🎯 Recommendation:\n\n"
                    rec_text += f"If you're a fan of {genres.split(',')[0] if genres else 'quality cinema'}, {title} is an absolute must-watch. "
                    rec_text += "The combination of stellar performances, thoughtful direction, and engaging storytelling makes this a standout film. "
                    rec_text += "Whether you're watching for the first time or revisiting this gem, you're in for a memorable experience."
                    text_parts.append(rec_text)
                    
                    full_text = "\n".join(text_parts)
                    
                    # 이미지 수집 (포스터 + 배경)
                    images = []
                    for img in [details.get("poster"), details.get("backdrop"), movie.get("poster"), movie.get("backdrop")]:
                        if img and str(img).startswith("http") and img not in images:
                            images.append(img)
                    
                    # 관련 굿즈 검색어 (영화 + 감독/배우 관련)
                    goods_keywords = [
                        f"{title} 포스터",
                        f"{title} OST",
                        f"{title} 굿즈",
                        f"{title} DVD",
                    ]
                    
                    # 감독 관련 검색어 추가
                    if director:
                        goods_keywords.append(f"{director} 감독 영화")
                    
                    # 배우 관련 검색어 추가
                    if cast:
                        first_actor = cast.split(",")[0].strip()
                        goods_keywords.append(f"{first_actor} 출연작")
                    
                    articles.append({
                        "url": details.get("tmdb_url", "") or f"https://www.themoviedb.org/movie/{movie.get('id')}",
                        "title": f"{title} ({year}) Review",  # 제목 간결하게
                        "text": full_text,
                        "description": f"🎬 {title} ({year}) | {genres} | ⭐ {rating}/10 | Directed by {director}",
                        "images": images,
                        "og_image": images[0] if images else "",
                        "domain": "themoviedb.org",
                        "trailer_url": trailer_url,
                        "goods_keywords": goods_keywords,
                        "movie_title": title,
                        "movie_title_en": title_original if is_korean else title,  # 영어 제목
                        "director": director,
                        "cast": cast,
                        "year": year,
                        "genres": genres,
                        "rating": rating,
                    })
                
                if articles:
                    logger.info(f"[{topic}] Got {len(articles)} movies from TMDB (detailed)")
                    _crawl_stats = {"source": "tmdb", "count": len(articles)}
                    return articles, []
        except Exception as e:
            logger.warning(f"TMDB fetch failed: {e}")
            import traceback
            traceback.print_exc()
    
    # ===== 2. 음악 주제 - YouTube (2개만, 더 풍부하게) =====
    if "music" in topic_key or "song" in topic_key:
        try:
            from config.my_music import get_random_tracks, get_track_with_details
            tracks = get_random_tracks(2)  # 2개만!
            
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
                    
                    # ===== 매우 풍부한 본문 생성 =====
                    text_parts = []
                    
                    # 1. 소개
                    intro = f"🎵 {title}\n\n"
                    if artist:
                        intro += f"Performed by the talented {artist}, this track showcases exceptional musical artistry. "
                    intro += "This song has resonated with listeners worldwide, offering a unique blend of melody and emotion."
                    text_parts.append(intro)
                    
                    # 2. 아티스트 정보
                    if artist:
                        artist_text = f"\n\n🎤 Artist: {artist}\n\n"
                        artist_text += f"{artist} delivers an outstanding performance in this track, demonstrating their signature style and vocal prowess. "
                        artist_text += "The artist's ability to convey emotion through music is evident in every note, "
                        artist_text += "creating a listening experience that is both powerful and deeply moving."
                        text_parts.append(artist_text)
                    
                    # 3. 곡 설명
                    if description_text:
                        desc_clean = description_text[:800].replace("\n", " ").strip()
                        if desc_clean:
                            text_parts.append(f"\n\n📝 About This Track:\n\n{desc_clean}")
                    
                    # 4. 통계 정보
                    stats_text = "\n\n📊 Stats:\n\n"
                    if view_count > 0:
                        view_str = f"{view_count:,}" if view_count < 1000000 else f"{view_count/1000000:.1f}M"
                        stats_text += f"With over {view_str} views, this track has clearly struck a chord with music lovers around the globe. "
                    if like_count > 0:
                        like_str = f"{like_count:,}" if like_count < 100000 else f"{like_count/1000:.0f}K"
                        stats_text += f"The track has received {like_str} likes, reflecting its positive reception. "
                    text_parts.append(stats_text)
                    
                    # 5. 태그/장르
                    if tags:
                        tags_text = f"\n\n🏷 Tags: {', '.join(tags[:8])}\n\n"
                        tags_text += "These tags capture the essence of the track's style and mood, helping listeners discover similar music they might enjoy."
                        text_parts.append(tags_text)
                    
                    # 6. 추천 문구
                    rec_text = "\n\n🎯 Recommendation:\n\n"
                    rec_text += "Whether you're relaxing at home, working out, or just need some good music, this track is a perfect choice. "
                    rec_text += "The quality of production and artistic expression make this a memorable listening experience. "
                    rec_text += "Add it to your playlist and share with friends who appreciate great music!"
                    text_parts.append(rec_text)
                    
                    full_text = "\n".join(text_parts)
                    
                    # 관련 굿즈 검색어
                    goods_keywords = [
                        f"{artist} 앨범" if artist else f"{song_title} 앨범",
                        f"{artist} 굿즈" if artist else f"{song_title} 굿즈",
                        f"{artist} 포스터" if artist else "음악 포스터",
                        f"{artist} CD" if artist else "음악 CD",
                        f"{artist} LP" if artist else "LP 레코드",
                        "헤드폰",
                    ]
                    
                    articles.append({
                        "url": details.get("url", "") or track.get("url", ""),
                        "title": f"🎵 {title}",
                        "text": full_text,
                        "description": f"🎤 {artist} - {song_title}" if artist else f"🎵 {title}",
                        "images": [details.get("thumbnail") or track.get("thumbnail")],
                        "og_image": details.get("thumbnail") or track.get("thumbnail"),
                        "domain": "youtube.com",
                        "embed_url": details.get("embed_url", "") or track.get("embed_url", ""),
                        "goods_keywords": goods_keywords,  # 굿즈 검색어 추가!
                        "artist": artist,
                        "song_title": song_title,
                    })
                
                if articles:
                    logger.info(f"[{topic}] Got {len(articles)} tracks from YouTube (detailed)")
                    _crawl_stats = {"source": "youtube", "count": len(articles)}
                    return articles, []
        except Exception as e:
            logger.warning(f"YouTube fetch failed: {e}")
            import traceback
            traceback.print_exc()
    
    # ... 나머지 코드 (blockchain, economy 등)
    
    # ===== 3. 블록체인/경제/IT-Tech - RSS 피드 우선 =====
    if topic_key in ["blockchain", "economy", "it-tech"]: 
        try:
            from crawler.rss_crawler import crawl_rss_for_topic
            articles,products = crawl_rss_for_topic(topic)
            
            if articles:
                logger.info(f"[{topic}] Got {len(articles)} articles from RSS feeds")
                _crawl_stats = {"source": "rss", "count": len(articles)}
                return articles, products
            else:
                logger.warning(f"[{topic}] RSS returned no articles, falling back to web crawl")
        except Exception as e: 
            logger.warning(f"RSS crawl failed: {e}")
            import traceback
            traceback.print_exc()
    
    # ===== 4. 기본 웹 크롤링 =====
    try:
        from config.topics import get_topic_sources
        sources = get_topic_sources(topic)
        logger.info(f"[{topic}] Web crawling {len(sources)} sources")
    except Exception as e:
        logger.warning(f"Failed to get sources: {e}")
        sources = ["https://www.bbc.com/news"]
    
    crawler = EnhancedCrawler(topic=topic)
    articles, products = crawler.crawl_urls(sources, discover_more=True)
    
    _crawl_stats = crawler.get_stats()
    logger.info(f"[{topic}] Web crawl stats: {_crawl_stats}")
    return articles, products
