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
    
    # ===== 1. 영화 주제 - TMDB (2개만, 매우 풍부하게) =====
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
                    
                    # ===== 매우 풍부한 본문 생성 (3배 확장) =====
                    text_parts = []
                    
                    # 1. 인트로 (확장)
                    intro = ""
                    if is_korean and title_original:
                        intro = f"🎬 {title} / {title_original} ({year})\n\n"
                        intro += f"Today we're reviewing '{title}' (English: {title_original}), a remarkable Korean film that has captivated audiences worldwide. "
                        intro += f"Released in {year}, this cinematic masterpiece showcases the best of Korean filmmaking with its compelling narrative and exceptional production values.\n\n"
                        intro += "Korean cinema has gained tremendous global recognition in recent years, and this film is a perfect example of why. "
                        intro += "The unique storytelling approach and cultural depth make it a must-watch for any film enthusiast."
                    else:
                        intro = f"🎬 {title} ({year})\n\n"
                        intro += f"Today we're featuring '{title}', a captivating film that has left an indelible mark on cinema. "
                        intro += f"Released in {year}, this movie represents the pinnacle of filmmaking craft, combining stellar performances with masterful direction.\n\n"
                        intro += "From the opening scene to the final credits, this film delivers an unforgettable cinematic experience. "
                        intro += "Whether you're a casual moviegoer or a dedicated cinephile, this is one film that deserves your attention."
                    text_parts.append(intro)
                    
                    # 2. 장르 및 분위기 (확장)
                    if genres:
                        genre_section = f"\n\n📂 Genre: {genres}\n\n"
                        first_genre = genres.split(',')[0].strip() if genres else "drama"
                        genre_section += f"As a {genres} film, '{title}' expertly blends multiple storytelling elements to create an immersive viewing experience. "
                        genre_section += f"The {first_genre} elements are particularly well-executed, providing the emotional core of the narrative.\n\n"
                        genre_section += "The genre combination offers a perfect balance of entertainment and artistic merit. "
                        genre_section += "Viewers can expect a thoughtfully crafted story that engages both the mind and heart."
                        text_parts.append(genre_section)
                    
                    # 3. 줄거리 (확장)
                    if overview:
                        plot_section = f"\n\n📖 Synopsis\n\n{overview}\n\n"
                        plot_section += "The narrative unfolds with masterful pacing, keeping viewers engaged from start to finish. "
                        plot_section += "Each plot development is carefully crafted to maintain tension while delivering meaningful character moments.\n\n"
                        plot_section += "Without revealing spoilers, the story takes unexpected turns that challenge viewer expectations. "
                        plot_section += "The screenplay balances exposition with action, ensuring that every scene serves a purpose in the overall narrative."
                        text_parts.append(plot_section)
                    
                    # 4. 감독 정보 (확장)
                    if director:
                        director_section = f"\n\n🎥 Director: {director}\n\n"
                        director_section += f"Under the skilled direction of {director}, every frame of '{title}' is meticulously composed. "
                        director_section += f"{director}'s unique vision brings out the best in both the narrative and the performances.\n\n"
                        director_section += f"The director's approach to storytelling elevates the material, creating memorable cinematic moments. "
                        director_section += f"Fans of {director}'s previous work will recognize their signature style, while newcomers will discover a masterful filmmaker at the height of their craft.\n\n"
                        director_section += "The directorial choices in framing, pacing, and visual storytelling demonstrate a deep understanding of the cinematic medium."
                        text_parts.append(director_section)
                    
                    # 5. 출연진 정보 (확장)
                    if cast:
                        cast_section = f"\n\n⭐ Cast: {cast}\n\n"
                        first_actor = cast.split(",")[0].strip() if cast else ""
                        cast_section += f"The film boasts an exceptional ensemble cast, with each actor bringing depth and authenticity to their role. "
                        if first_actor:
                            cast_section += f"{first_actor} delivers a particularly standout performance that anchors the entire film.\n\n"
                        cast_section += "The chemistry between the cast members enhances every scene, making the emotional beats land with powerful impact. "
                        cast_section += "Supporting performances are equally impressive, creating a fully realized world populated by memorable characters.\n\n"
                        cast_section += "It's rare to see such consistent quality across an entire cast, and this film achieves that rare feat."
                        text_parts.append(cast_section)
                    
                    # 6. 기술적 성취 (새로 추가)
                    technical = "\n\n🎞 Technical Excellence\n\n"
                    technical += f"'{title}' showcases impressive technical achievements in cinematography, sound design, and visual effects. "
                    technical += "The visual language of the film complements the narrative, using lighting and composition to enhance emotional moments.\n\n"
                    technical += "The sound design deserves special mention, creating an immersive audio experience that draws viewers deeper into the story. "
                    technical += "Whether in quiet, intimate scenes or intense action sequences, the technical craft is consistently excellent."
                    text_parts.append(technical)
                    
                    # 7. 평점 및 런타임 (확장)
                    if rating:
                        rating_desc = "masterpiece" if rating >= 8.5 else "excellent" if rating >= 8 else "great" if rating >= 7 else "good" if rating >= 6 else "decent"
                        rating_section = f"\n\n📊 Rating: {rating}/10 ({rating_desc})\n\n"
                        rating_section += f"With an impressive score of {rating}/10 on TMDB, '{title}' has been widely praised by both critics and audiences. "
                        rating_section += "This rating reflects the film's quality storytelling, strong performances, and overall production value.\n\n"
                        rating_section += "The critical consensus highlights the film's strengths while acknowledging its lasting impact on viewers. "
                        rating_section += "This is the kind of film that sparks conversations and stays with you long after the credits roll."
                        text_parts.append(rating_section)
                    
                    if runtime:
                        runtime_section = f"\n\n⏱ Runtime: {runtime}\n\n"
                        runtime_section += f"At {runtime}, the film is perfectly paced, never feeling rushed or overly drawn out. "
                        runtime_section += "Every minute serves the story, with no unnecessary padding or filler content."
                        text_parts.append(runtime_section)
                    
                    # 8. 리뷰 (확장)
                    if reviews:
                        review_section = "\n\n💬 What Viewers Say\n\n"
                        for review in reviews[:2]:
                            author = review.get("author", "Viewer")
                            content = review.get("content", "")[:300]
                            if content:
                                review_section += f'"{content}..." — {author}\n\n'
                        review_section += "These reviews reflect the film's ability to connect with diverse audiences and create meaningful viewing experiences."
                        text_parts.append(review_section)
                    
                    # 9. 시청 추천 (새로 추가)
                    viewing = "\n\n🎧 Viewing Recommendations\n\n"
                    viewing += "For the best experience, we recommend watching this film in a quiet environment where you can fully immerse yourself in the story. "
                    viewing += "If possible, use a large screen and quality audio to appreciate the technical craftsmanship.\n\n"
                    viewing += "This is the kind of film that rewards attentive viewing, so minimize distractions and let yourself be drawn into the narrative."
                    text_parts.append(viewing)
                    
                    # 10. 최종 평가 (확장)
                    verdict = f"\n\n🎯 Final Verdict\n\n"
                    verdict += f"'{title}' is an essential watch for anyone who appreciates quality cinema. "
                    if genres:
                        verdict += f"Fans of {genres.split(',')[0].strip()} films will find much to love here, but the film's appeal extends far beyond genre boundaries.\n\n"
                    verdict += "The combination of stellar performances, thoughtful direction, and engaging storytelling makes this a standout film. "
                    verdict += "Whether you're watching for the first time or revisiting this gem, you're in for a memorable cinematic experience.\n\n"
                    verdict += "Don't miss this film - add it to your watchlist today and discover why it has earned such critical acclaim!"
                    text_parts.append(verdict)
                    
                    full_text = "\n".join(text_parts)
                    
                    # 이미지 수집
                    images = []
                    for img in [details.get("poster"), details.get("backdrop"), movie.get("poster"), movie.get("backdrop")]:
                        if img and str(img).startswith("http") and img not in images:
                            images.append(img)
                    
                    # 관련 검색어 (영화/감독/배우 맞춤)
                    goods_keywords = [
                        f"{title} 포스터",
                        f"{title} OST",
                        f"{title} 굿즈",
                        f"{title} DVD",
                        f"{title} 블루레이",
                    ]
                    if director:
                        goods_keywords.append(f"{director} 감독 영화")
                    if cast:
                        first_actor = cast.split(",")[0].strip()
                        goods_keywords.append(f"{first_actor} 출연작")
                    # 공통 영화 관련 제품
                    goods_keywords.extend([
                        "홈시어터",
                        "프로젝터",
                        "사운드바",
                    ])
                    
                    articles.append({
                        "url": details.get("tmdb_url", "") or f"https://www.themoviedb.org/movie/{movie.get('id')}",
                        "title": f"{title} ({year})" if year else title,
                        "text": full_text,
                        "description": f"🎬 {title} ({year}) | {genres} | ⭐ {rating}/10",
                        "images": images,
                        "og_image": images[0] if images else "",
                        "domain": "themoviedb.org",
                        "trailer_url": trailer_url,
                        "goods_keywords": goods_keywords,
                        "movie_title": title,
                        "movie_title_en": title_original if is_korean else title,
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
    
    # ===== 2. 음악 주제 - YouTube (2개만, 매우 풍부하게) =====
    if "music" in topic_key or "song" in topic_key:
        logger.info(f"[{topic}] Trying YouTube music fetch...")
        
        try:
            from config.my_music import get_random_tracks, get_track_with_details, get_track_count
            
            total_tracks = get_track_count()
            logger.info(f"[{topic}] Total tracks in playlist: {total_tracks}")
            
            tracks = get_random_tracks(2)
            logger.info(f"[{topic}] Got {len(tracks)} random tracks")
            
            if tracks:
                articles = []
                for i, track in enumerate(tracks):
                    logger.info(f"[{topic}] Processing track {i+1}: {track.get('title', 'Unknown')[:50]}")
                    
                    details = get_track_with_details(track.get("video_id")) or track
                    
                    title = details.get("title", "") or track.get("title", "")
                    artist = details.get("artist", "") or track.get("artist", "")
                    channel = details.get("channel", "") or track.get("channel", "") or details.get("videoOwnerChannelTitle", "")
                    song_title = details.get("song_title", "") or title
                    description_text = details.get("description", "") or track.get("description", "")
                    view_count = details.get("view_count", 0)
                    like_count = details.get("like_count", 0)
                    tags = details.get("tags", [])
                    thumbnail = details.get("thumbnail") or track.get("thumbnail")
                    
                    # 아티스트 추출 개선
                    if not artist and channel:
                        artist = channel.replace(" - Topic", "").strip()
                    
                    # ===== 매우 풍부한 본문 생성 (3배 확장) =====
                    text_parts = []
                    
                    # 1. 인트로
                    intro = f"🎵 {song_title}\n\n"
                    intro += f"Today we're featuring an incredible track that has captivated music lovers around the world. "
                    if artist:
                        intro += f"Performed by the talented {artist}, this song showcases exceptional musical artistry and creative expression. "
                    intro += f"'{song_title}' represents a perfect blend of melody, rhythm, and emotional depth that resonates with listeners of all backgrounds.\n\n"
                    intro += "This track stands out for its unique sound and the way it connects with audiences on a deeper level. "
                    intro += "Whether you're a long-time fan or discovering this artist for the first time, this song is sure to leave a lasting impression."
                    text_parts.append(intro)
                    
                    # 2. 아티스트 정보 (확장)
                    if artist:
                        artist_section = f"\n\n🎤 About the Artist: {artist}\n\n"
                        artist_section += f"{artist} has established themselves as a significant force in the music industry. "
                        artist_section += f"Known for their distinctive style and artistic vision, {artist} continues to push creative boundaries with each release. "
                        artist_section += f"Their music reflects a deep understanding of their craft and an unwavering commitment to quality.\n\n"
                        artist_section += f"Fans of {artist} appreciate the authenticity and passion that shines through in every performance. "
                        artist_section += f"From studio recordings to live shows, {artist} consistently delivers memorable musical experiences that resonate with audiences worldwide."
                        text_parts.append(artist_section)
                    
                    # 3. 곡 분석 (새로 추가)
                    analysis = f"\n\n🎼 Musical Analysis\n\n"
                    analysis += f"'{song_title}' demonstrates masterful composition and production quality. "
                    analysis += "The arrangement balances various musical elements to create a cohesive and engaging listening experience. "
                    analysis += "From the opening notes to the final chord, the song maintains a compelling flow that keeps listeners engaged throughout.\n\n"
                    analysis += "The production values are evident in the clarity of the mix and the thoughtful layering of instruments. "
                    analysis += "Each element serves a purpose, contributing to the overall sonic landscape without overwhelming the core melody."
                    text_parts.append(analysis)
                    
                    # 4. 가사/설명 (확장)
                    if description_text:
                        desc_clean = description_text[:1000].replace("\n", " ").strip()
                        if desc_clean and len(desc_clean) > 50:
                            desc_section = f"\n\n📝 Track Information\n\n{desc_clean}\n\n"
                            desc_section += "The song's message resonates with listeners who appreciate thoughtful and meaningful music. "
                            desc_section += "Each listen reveals new layers and nuances that deepen the appreciation for the artist's craft."
                            text_parts.append(desc_section)
                    
                    # 5. 통계 (확장)
                    if view_count > 0 or like_count > 0:
                        stats_section = "\n\n📊 Popularity & Reception\n\n"
                        if view_count > 0:
                            if view_count >= 1000000000:
                                view_str = f"{view_count/1000000000:.1f} billion"
                            elif view_count >= 1000000:
                                view_str = f"{view_count/1000000:.1f} million"
                            else:
                                view_str = f"{view_count:,}"
                            stats_section += f"With an impressive {view_str} views, this track has clearly resonated with a massive global audience. "
                        if like_count > 0:
                            if like_count >= 1000000:
                                like_str = f"{like_count/1000000:.1f} million"
                            elif like_count >= 1000:
                                like_str = f"{like_count/1000:.0f}K"
                            else:
                                like_str = f"{like_count:,}"
                            stats_section += f"The track has received {like_str} likes, reflecting its overwhelmingly positive reception.\n\n"
                        stats_section += "These numbers speak to the universal appeal of the music and its ability to connect with diverse audiences across different cultures and backgrounds."
                        text_parts.append(stats_section)
                    
                    # 6. 태그/장르 (확장)
                    if tags:
                        tags_section = f"\n\n🏷 Genre & Style: {', '.join(tags[:8])}\n\n"
                        tags_section += "These tags help categorize the track's style and mood, making it easier for music enthusiasts to discover similar artists and songs. "
                        tags_section += "The genre-blending nature of this track showcases the artist's versatility and willingness to experiment with different musical influences."
                        text_parts.append(tags_section)
                    
                    # 7. 청취 경험 (새로 추가)
                    experience = "\n\n🎧 Listening Experience\n\n"
                    experience += "For the best experience, we recommend listening with quality headphones or speakers to fully appreciate the production details. "
                    experience += "The track works well in various settings - whether you're relaxing at home, commuting, working out, or simply need some background music.\n\n"
                    experience += "Many listeners report that this song grows on them with repeated listens, revealing subtle details and nuances that weren't immediately apparent."
                    text_parts.append(experience)
                    
                    # 8. 추천 (확장)
                    recommendation = "\n\n🎯 Final Verdict\n\n"
                    recommendation += f"'{song_title}'"
                    if artist:
                        recommendation += f" by {artist}"
                    recommendation += " is an essential addition to any music lover's playlist. "
                    recommendation += "The combination of exceptional artistry, quality production, and emotional depth makes this a standout track.\n\n"
                    recommendation += "Whether you're a dedicated fan or a casual listener, this song offers something special. "
                    recommendation += "Don't miss out on this musical gem - add it to your favorites and share it with friends who appreciate great music!"
                    text_parts.append(recommendation)
                    
                    full_text = "\n".join(text_parts)
                    
                    # 관련 검색어 (아티스트/곡 맞춤)
                    goods_keywords = []
                    if artist:
                        goods_keywords = [
                            f"{artist} 앨범",
                            f"{artist} LP",
                            f"{artist} 굿즈",
                            f"{artist} 포스터",
                            f"{artist} 콘서트",
                            f"{artist} CD",
                        ]
                    else:
                        goods_keywords = [
                            f"{song_title} 앨범",
                            "음악 LP",
                            "음악 굿즈",
                        ]
                    # 공통 음악 관련 제품
                    goods_keywords.extend([
                        "프리미엄 헤드폰",
                        "블루투스 스피커",
                        "LP 턴테이블",
                    ])
                    
                    articles.append({
                        "url": details.get("url", "") or track.get("url", ""),
                        "title": f"{artist} - {song_title}" if artist else song_title,
                        "text": full_text,
                        "description": f"🎵 {artist} - {song_title}" if artist else f"🎵 {song_title}",
                        "images": [thumbnail] if thumbnail else [],
                        "og_image": thumbnail or "",
                        "domain": "youtube.com",
                        "embed_url": details.get("embed_url", "") or track.get("embed_url", ""),
                        "goods_keywords": goods_keywords,
                        "artist": artist,
                        "song_title": song_title,
                    })
                
                if articles:
                    logger.info(f"[{topic}] Successfully created {len(articles)} music articles")
                    _crawl_stats = {"source": "youtube", "count": len(articles)}
                    return articles, []
            else:
                logger.warning(f"[{topic}] No tracks returned from get_random_tracks()")
                
        except Exception as e:
            logger.warning(f"[{topic}] YouTube fetch failed: {e}")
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
