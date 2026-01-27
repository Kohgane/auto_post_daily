# -*- coding: utf-8 -*-
"""
강화된 크롤러 - TMDB/YouTube 통합 + 풍부한 콘텐츠 + 키워드 자동 추출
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
from collections import Counter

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
    r'^https?://[^/]+/?$',
    r'^https?://[^/]+/?(index\.html?)?$',
    r'^https?://[^/]+/?(home)?/?$',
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

# ===== 불용어 (검색어로 부적합한 단어들) =====
STOPWORDS = {
    # 영어
    'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with',
    'by', 'from', 'is', 'are', 'was', 'were', 'be', 'been', 'being', 'have', 'has',
    'had', 'do', 'does', 'did', 'will', 'would', 'could', 'should', 'may', 'might',
    'this', 'that', 'these', 'those', 'it', 'its', 'they', 'their', 'them', 'we', 'our',
    'you', 'your', 'i', 'my', 'me', 'he', 'she', 'his', 'her', 'who', 'which', 'what',
    'when', 'where', 'why', 'how', 'all', 'each', 'every', 'both', 'few', 'more', 'most',
    'other', 'some', 'such', 'no', 'not', 'only', 'same', 'so', 'than', 'too', 'very',
    'just', 'also', 'now', 'here', 'there', 'then', 'once', 'new', 'first', 'last',
    'about', 'after', 'before', 'between', 'into', 'through', 'during', 'above', 'below',
    'up', 'down', 'out', 'off', 'over', 'under', 'again', 'further', 'can', 'get',
    'film', 'movie', 'music', 'song', 'track', 'album', 'review', 'daily', 'update',
    'today', 'released', 'features', 'featuring', 'experience', 'world', 'worldwide',
    'best', 'great', 'good', 'well', 'really', 'much', 'many', 'make', 'made', 'makes',
    # 한글
    '이', '그', '저', '것', '수', '등', '및', '또는', '하는', '있는', '되는', '된',
    '의', '를', '을', '에', '에서', '로', '으로', '와', '과', '이다', '있다', '하다',
    '그리고', '하지만', '그러나', '때문에', '위해', '통해', '대한', '관한', '있습니다',
}


def extract_keywords_from_text(text: str, title: str = "", max_keywords: int = 6) -> List[str]:
    """기사 본문에서 키워드 자동 추출"""
    combined = f"{title} {text}"
    
    keywords = []
    
    # 1. 고유명사 추출 (대문자로 시작하는 단어들 - 연속된 것도 포함)
    proper_nouns = re.findall(r'\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\b', combined)
    for noun in proper_nouns:
        noun_lower = noun.lower()
        if len(noun) > 2 and noun_lower not in STOPWORDS:
            keywords.append(noun)
    
    # 2. 한글 명사 추출 (2글자 이상)
    korean_words = re.findall(r'[가-힣]{2,}', combined)
    for word in korean_words:
        if word not in STOPWORDS and len(word) >= 2:
            keywords.append(word)
    
    # 3. 영어 단어 추출 (5글자 이상, 더 의미있는 단어)
    english_words = re.findall(r'\b[a-zA-Z]{5,}\b', combined.lower())
    for word in english_words:
        if word not in STOPWORDS:
            keywords.append(word.capitalize())
    
    # 4. 빈도수 기반 정렬
    word_counts = Counter(keywords)
    
    # 5. 상위 키워드 선택 (중복 제거)
    seen = set()
    result = []
    for word, count in word_counts.most_common(max_keywords * 3):
        word_lower = word.lower()
        if word_lower not in seen and len(word) > 2:
            seen.add(word_lower)
            result.append(word)
            if len(result) >= max_keywords:
                break
    
    return result

def generate_search_keywords(article: dict, topic: str = "") -> List[Tuple[str, str]]:
    """기사 데이터에서 검색어 자동 생성 - (한글, 영어) 튜플 리스트"""
    keywords = []  # [(한글, 영어), ...]
    
    title = article.get("title", "")
    text = article.get("text", "")
    topic_key = topic.lower().replace(" ", "-").replace("_", "-")
    
    # 특수 필드에서 먼저 추출
    artist = article.get("artist", "")
    song_title = article.get("song_title", "")
    movie_title = article.get("movie_title", "")
    director = article.get("director", "")
    cast = article.get("cast", "")
    genres = article.get("genres", "")
    
    # 음악: 아티스트 기반
    if artist:
        keywords.extend([
            (f"{artist} 앨범", f"{artist} album"),
            (f"{artist} 굿즈", f"{artist} merchandise"),
            (f"{artist} 콘서트", f"{artist} concert"),
            (f"{artist} LP", f"{artist} vinyl"),
        ])
    if song_title and len(song_title) > 3:
        keywords.append((song_title, song_title))
    
    # 영화: 제목/감독/배우 기반
    if movie_title:
        keywords.append((f"{movie_title} 포스터", f"{movie_title} poster"))
        keywords.append((f"{movie_title} OST", f"{movie_title} OST"))
        keywords.append((f"{movie_title} 굿즈", f"{movie_title} merchandise"))
    if director:
        keywords.append((f"{director} 감독", f"{director} director"))
    if cast:
        first_actor = cast.split(",")[0].strip()
        if first_actor:
            keywords.append((first_actor, first_actor))
    if genres:
        first_genre = genres.split(",")[0].strip()
        if first_genre:
            keywords.append((first_genre, first_genre))
    
    # ===== 주제별 기본 검색어 (한글, 영어) =====
    TOPIC_DEFAULT_KEYWORDS = {
        "parenting": [
            ("육아용품", "baby products"),
            ("아기옷", "baby clothes"),
            ("유아도서", "children books"),
            ("유모차", "stroller"),
            ("아기띠", "baby carrier"),
        ],
        "pets": [
            ("반려동물용품", "pet supplies"),
            ("강아지사료", "dog food"),
            ("고양이장난감", "cat toys"),
            ("펫간식", "pet treats"),
        ],
        "coffee": [
            ("커피원두", "coffee beans"),
            ("에스프레소머신", "espresso machine"),
            ("핸드드립", "pour over"),
            ("커피그라인더", "coffee grinder"),
        ],
        "food": [
            ("요리책", "cookbook"),
            ("주방용품", "kitchen tools"),
            ("에어프라이어", "air fryer"),
            ("조리도구", "cooking utensils"),
        ],
        "travel": [
            ("여행가방", "travel bag"),
            ("캐리어", "luggage"),
            ("여권케이스", "passport holder"),
            ("여행용파우치", "travel pouch"),
        ],
        "health": [
            ("비타민", "vitamins"),
            ("건강보조제", "supplements"),
            ("마사지건", "massage gun"),
            ("체중계", "weight scale"),
        ],
        "fitness": [
            ("운동복", "workout clothes"),
            ("요가매트", "yoga mat"),
            ("덤벨", "dumbbells"),
            ("헬스용품", "gym equipment"),
            ("런닝화", "running shoes"),
        ],
        "gaming": [
            ("게이밍마우스", "gaming mouse"),
            ("게이밍키보드", "gaming keyboard"),
            ("게이밍헤드셋", "gaming headset"),
            ("게이밍모니터", "gaming monitor"),
        ],
        "sports": [
            ("운동화", "sneakers"),
            ("스포츠웨어", "sportswear"),
            ("운동기구", "sports equipment"),
        ],
        "book": [
            ("베스트셀러", "bestseller"),
            ("신간도서", "new books"),
            ("전자책리더기", "e-reader"),
        ],
        "fashion": [
            ("명품가방", "designer bag"),
            ("디자이너신발", "designer shoes"),
            ("향수", "perfume"),
            ("선글라스", "sunglasses"),
        ],
        "blockchain": [
            ("비트코인", "bitcoin"),
            ("암호화폐지갑", "crypto wallet"),
            ("블록체인책", "blockchain book"),
            ("하드웨어월렛", "hardware wallet"),
        ],
        "economy": [
            ("주식투자책", "stock investing book"),
            ("재테크", "finance guide"),
            ("경제신문", "economy news"),
            ("ETF투자", "ETF investment"),
        ],
        "it-tech": [
            ("스마트폰", "smartphone"),
            ("노트북", "laptop"),
            ("스마트워치", "smart watch"),
            ("무선이어폰", "wireless earbuds"),
        ],
        "movie": [
            ("영화포스터", "movie poster"),
            ("블루레이", "blu-ray"),
            ("홈시어터", "home theater"),
            ("프로젝터", "projector"),
        ],
        "music": [
            ("앨범", "album"),
            ("LP", "vinyl"),
            ("헤드폰", "headphones"),
            ("스피커", "speaker"),
            ("턴테이블", "turntable"),
        ],
        "living": [
            ("인테리어소품", "home decor"),
            ("가구", "furniture"),
            ("홈데코", "interior design"),
        ],
        "photo": [
            ("카메라", "camera"),
            ("렌즈", "lens"),
            ("삼각대", "tripod"),
        ],
        "art": [
            ("미술도구", "art supplies"),
            ("스케치북", "sketchbook"),
            ("아트프린트", "art print"),
        ],
        "science": [
            ("과학도서", "science book"),
            ("실험키트", "experiment kit"),
            ("현미경", "microscope"),
        ],
        "education": [
            ("학습도서", "study book"),
            ("전자사전", "electronic dictionary"),
            ("온라인강의", "online course"),
        ],
        "environment": [
            ("에코백", "eco bag"),
            ("텀블러", "tumbler"),
            ("친환경제품", "eco-friendly products"),
        ],
        "k-beauty": [
            ("한국화장품", "korean cosmetics"),
            ("스킨케어", "skincare"),
            ("마스크팩", "face mask"),
        ],
        "k-cafe": [
            ("카페용품", "cafe supplies"),
            ("커피잔", "coffee mug"),
            ("디저트", "dessert"),
        ],
        "self-improvement": [
            ("자기계발서", "self-help book"),
            ("플래너", "planner"),
            ("다이어리", "diary"),
        ],
        "international-affairs": [
            ("세계사책", "world history book"),
            ("외교전문서적", "diplomacy book"),
            ("세계지도", "world map"),
        ],
        "politics": [
            ("정치도서", "politics book"),
            ("시사매거진", "news magazine"),
        ],
        "business": [
            ("경영도서", "business book"),
            ("창업가이드", "startup guide"),
            ("비즈니스서적", "business management"),
        ],
    }
    
    # 주제별 기본 검색어 추가
    for key, default_kws in TOPIC_DEFAULT_KEYWORDS.items():
        if key in topic_key:
            keywords.extend(default_kws[:4])  # 상위 4개
            break
    
    # 본문에서 키워드 추출 (주제 기본 검색어가 없을 때만)
    if len(keywords) < 3:
        try:
            extracted = extract_keywords_from_text(text, title, max_keywords=5)
            for kw in extracted:
                if len(kw) >= 2:
                    # 추출된 키워드는 한/영 동일하게
                    keywords.append((kw, kw))
        except:
            pass
    
    # 중복 제거 및 최대 8개
    seen = set()
    result = []
    for item in keywords:
        if isinstance(item, tuple) and len(item) == 2:
            kw_ko, kw_en = item
        else:
            # 기존 형식 호환
            kw_ko = str(item)
            kw_en = str(item)
        
        kw_lower = kw_ko.lower().strip()
        if kw_lower not in seen and len(kw_ko.strip()) >= 2:
            seen.add(kw_lower)
            result.append((kw_ko.strip(), kw_en.strip()))
            if len(result) >= 8:
                break
    
    # 결과가 없으면 주제 기반 기본값
    if not result:
        topic_name = topic.replace("-", " ").title()
        result = [(topic_name, topic_name)]
    
    return result
    
class EnhancedCrawler:
    def __init__(self, topic: str = ""):
        self.topic = topic
        self.session = requests.Session()
        self.session.headers.update({
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9,ko;q=0.8",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
        })
        self.stats = {
            "attempted": 0,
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
    
    def fetch_html(self, url: str, retry: int = 0) -> Optional[str]:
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
            logger.warning(f"Error: {url}: {e}")
        
        return None
    
    def _is_relevant(self, title: str, text: str) -> bool:
        """주제 관련성 체크"""
        combined = f"{title} {text}".lower()
        
        for kw in self.exclude_keywords:
            if kw.lower() in combined:
                self.stats["filtered"] += 1
                logger.debug(f"Excluded by keyword: {kw}")
                return False
        
        if not self.keywords:
            return True
        
        match_count = 0
        for kw in self.keywords:
            if kw.lower() in combined:
                match_count += 1
        
        if match_count == 0:
            self.stats["filtered"] += 1
            logger.debug(f"No keyword match in: {title[:50]}")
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
                description = desc_tag.get("content", "")[:500]
            
            if not title or len(title) < 10:
                return {}
            
            # 키워드 자동 추출
            article_data = {
                "url": url,
                "title": title,
                "text": content,
                "description": description,
                "images": images[:10],
                "og_image": og_image,
                "domain": urlparse(url).netloc
            }
            article_data["goods_keywords"] = generate_search_keywords(article_data, self.topic)
            
            return article_data
            
        except Exception as e:
            logger.error(f"Extract error: {url}: {e}")
            return {}
    
    def _is_valid_image(self, src: str) -> bool:
        if not src or not src.startswith("http"):
            return False
        src_lower = src.lower()
        exclude = ["logo", "icon", "avatar", "sprite", "1x1", "pixel", "tracking",
                   "badge", "button", "arrow", "loading", "blank", "spacer", ".gif"]
        return not any(p in src_lower for p in exclude)
    
    def discover_article_links(self, html: str, base_url: str, max_links: int = 20) -> List[str]:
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
        processed: Set[str] = set()
        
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
            futures = {executor.submit(process_url, url): url for url in all_urls[:MAX_PAGES]}
            
            for future in as_completed(futures):
                try:
                    article = future.result()
                    
                    if article and article.get("title") and article.get("text"):
                        domain = article.get("domain", "")
                        if self._can_add_from_domain(domain):
                            articles.append(article)
                            self._add_to_domain_count(domain)
                            logger.info(f"✓ {article['title'][:50]}... ({domain})")
                except Exception as e:
                    logger.error(f"Error: {e}")
        
        logger.info(f"Crawled: {len(articles)} articles from {len(self.domain_count)} domains")
        return articles, products
    
    def get_stats(self) -> Dict:
        return self.stats

def get_crawl_stats() -> Dict:
    return _crawl_stats

def crawl_for_topic(topic: str) -> Tuple[List[Dict], List[Dict]]:
    global _crawl_stats
    
    topic_key = topic.lower().replace(" ", "-")
    
    # ===== 1. 영화 주제 - TMDB (4개, 본문 4배 확장) =====
    if "movie" in topic_key or "film" in topic_key:
        try:
            from config.my_movies import get_random_movies, get_movie_with_details
            movies = get_random_movies(4)  # 2 → 4개로 증가
            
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
                    
                    is_korean = bool(re.search(r'[가-힣]', title))
                    
                    # ===== 본문 4배 확장 =====
                    text_parts = []
                    
                    # 1. 인트로 (확장)
                    if is_korean and title_original:
                        intro = f"🎬 {title} / {title_original} ({year})\n\n"
                        intro += f"Today we're reviewing '{title}' (English: {title_original}), a remarkable Korean film that has captivated audiences worldwide. "
                        intro += f"Released in {year}, this cinematic masterpiece showcases the best of Korean filmmaking and storytelling.\n\n"
                        intro += f"Korean cinema has experienced a golden age in recent years, gaining tremendous global recognition and acclaim. "
                        intro += f"This film is a perfect example of why Korean movies have become a cultural phenomenon, blending artistic vision with universal themes that resonate across cultures.\n\n"
                        intro += f"From the very first frame, '{title}' establishes its unique visual identity and narrative tone. "
                        intro += f"The film demonstrates the kind of meticulous craftsmanship that has become synonymous with the best of Korean cinema."
                    else:
                        intro = f"🎬 {title} ({year})\n\n"
                        intro += f"Today we're featuring '{title}', a captivating film that has left an indelible mark on cinema. "
                        intro += f"Released in {year}, this movie represents the pinnacle of filmmaking craft and storytelling excellence.\n\n"
                        intro += f"From the opening scene to the final credits, this film delivers an unforgettable experience that lingers long after the screen fades to black. "
                        intro += f"The attention to detail in every aspect of production reflects a deep commitment to cinematic artistry.\n\n"
                        intro += f"What sets this film apart is its ability to balance entertainment with substance, creating a work that appeals to both casual viewers and dedicated cinephiles alike."
                    text_parts.append(intro)
                    
                    # 2. 장르 분석 (확장)
                    if genres:
                        first_genre = genres.split(',')[0].strip()
                        genre_section = f"\n\n📂 Genre Analysis: {genres}\n\n"
                        genre_section += f"As a {genres} film, '{title}' expertly blends multiple storytelling elements to create a rich and layered narrative experience. "
                        genre_section += f"The {first_genre} elements provide the emotional core of the narrative, while secondary genre influences add depth and complexity.\n\n"
                        genre_section += f"The film navigates genre conventions with confidence, knowing when to embrace familiar tropes and when to subvert expectations. "
                        genre_section += f"This balance between the familiar and the surprising keeps viewers engaged throughout the runtime.\n\n"
                        genre_section += f"Genre-blending has become increasingly common in modern cinema, but few films execute it as effectively as '{title}'. "
                        genre_section += f"The seamless integration of different storytelling modes demonstrates a sophisticated understanding of cinematic language."
                        text_parts.append(genre_section)
                    
                    # 3. 줄거리 (확장)
                    if overview:
                        plot_section = f"\n\n📖 Synopsis & Story\n\n{overview}\n\n"
                        plot_section += f"The narrative unfolds with masterful pacing, carefully revealing information to maintain suspense while building emotional investment in the characters. "
                        plot_section += f"Each scene serves a purpose, either advancing the plot or deepening our understanding of the characters' motivations.\n\n"
                        plot_section += f"What makes the story particularly compelling is its attention to character development. "
                        plot_section += f"The protagonists feel like real people with genuine struggles, making their journey all the more impactful.\n\n"
                        plot_section += f"Without revealing spoilers, the film's conclusion provides a satisfying resolution while leaving room for contemplation. "
                        plot_section += f"It's the kind of ending that rewards repeat viewings and extended discussion."
                        text_parts.append(plot_section)
                    
                    # 4. 감독 분석 (확장)
                    if director:
                        director_section = f"\n\n🎥 Director Spotlight: {director}\n\n"
                        director_section += f"Under {director}'s skilled direction, every frame is meticulously composed to serve the story's emotional and thematic goals. "
                        director_section += f"The director's unique vision elevates the material, transforming a good script into an exceptional film.\n\n"
                        director_section += f"{director} demonstrates a masterful command of cinematic language, using camera movement, editing rhythm, and visual composition to convey meaning beyond dialogue. "
                        director_section += f"This visual storytelling adds layers of subtext that reward attentive viewers.\n\n"
                        director_section += f"The director's previous work has established a distinctive style, and this film represents both a continuation and evolution of those artistic sensibilities. "
                        director_section += f"Fans of {director}'s filmography will find familiar themes explored with fresh perspectives.\n\n"
                        director_section += f"Working with a talented crew and cast, {director} has created a cohesive vision where every department contributes to the whole. "
                        director_section += f"This collaborative excellence is evident in every aspect of the production."
                        text_parts.append(director_section)
                    
                    # 5. 출연진 분석 (확장)
                    if cast:
                        actors = [a.strip() for a in cast.split(",")]
                        first_actor = actors[0] if actors else ""
                        cast_section = f"\n\n⭐ Cast & Performances: {cast}\n\n"
                        cast_section += f"The ensemble cast delivers exceptional performances that bring these characters to life with nuance and authenticity. "
                        if first_actor:
                            cast_section += f"{first_actor} particularly stands out with a memorable portrayal that anchors the emotional core of the film.\n\n"
                        cast_section += f"Each actor brings depth to their role, creating characters that feel fully realized rather than mere plot devices. "
                        cast_section += f"The chemistry between cast members enhances key scenes, making relationships feel genuine and earned.\n\n"
                        cast_section += f"Supporting performances deserve special mention, as they provide crucial texture to the world of the film. "
                        cast_section += f"Even characters with limited screen time leave lasting impressions thanks to committed performances.\n\n"
                        cast_section += f"The casting choices reflect a careful consideration of each actor's strengths, resulting in a perfectly matched ensemble. "
                        cast_section += f"This attention to casting contributes significantly to the film's overall impact."
                        text_parts.append(cast_section)
                    
                    # 6. 기술적 성취 (확장)
                    technical = "\n\n🎞 Technical Excellence\n\n"
                    technical += f"'{title}' showcases impressive cinematography that captures both intimate moments and grand spectacle with equal skill. "
                    technical += f"The visual palette complements the story's emotional arc, using color and light to enhance mood and meaning.\n\n"
                    technical += f"Sound design plays a crucial role in creating the film's atmosphere, from subtle ambient sounds to powerful musical cues. "
                    technical += f"The audio-visual synchronization demonstrates sophisticated post-production work that enhances every scene.\n\n"
                    technical += f"The editing maintains perfect rhythm, knowing exactly when to linger and when to cut. "
                    technical += f"This invisible craftsmanship serves the story without calling attention to itself, a sign of true expertise.\n\n"
                    technical += f"Production design creates a believable world that supports the narrative, with attention to period accuracy or stylistic consistency as the story demands. "
                    technical += f"Costumes, sets, and props all contribute to the film's visual coherence."
                    text_parts.append(technical)
                    
                    # 7. 평점 분석 (확장)
                    if rating:
                        rating_desc = "masterpiece" if rating >= 8.5 else "excellent" if rating >= 8 else "great" if rating >= 7 else "good"
                        rating_section = f"\n\n📊 Critical Reception: {rating}/10 ({rating_desc})\n\n"
                        rating_section += f"This rating reflects the film's quality storytelling, technical achievements, and emotional resonance with audiences worldwide. "
                        rating_section += f"Both critics and general audiences have responded positively to the film's ambitious vision and skilled execution.\n\n"
                        rating_section += f"The film has generated substantial discussion in film communities, with viewers analyzing its themes, techniques, and cultural significance. "
                        rating_section += f"This kind of engaged response indicates a work that rewards deeper consideration.\n\n"
                        rating_section += f"Awards recognition has followed, with nominations and wins across various categories. "
                        rating_section += f"This critical validation confirms what audiences already sensed: this is a film of exceptional quality."
                        text_parts.append(rating_section)
                    
                    # 8. 런타임
                    if runtime:
                        text_parts.append(f"\n\n⏱ Runtime: {runtime}\n\nThe pacing justifies every minute of the runtime, maintaining engagement throughout without unnecessary padding.")
                    
                    # 9. 리뷰 (확장)
                    if reviews:
                        review_section = "\n\n💬 Audience & Critical Voices\n\n"
                        for review in reviews[:2]:
                            content = review.get("content", "")[:300]
                            if content:
                                review_section += f'"{content}..." — {review.get("author", "Viewer")}\n\n'
                        review_section += "These perspectives represent just a sample of the diverse responses this film has generated. "
                        review_section += "The range of interpretations speaks to the film's richness and depth."
                        text_parts.append(review_section)
                    
                    # 10. 최종 평가 (확장)
                    verdict = f"\n\n🎯 Final Verdict\n\n"
                    verdict += f"'{title}' is an essential watch for cinema lovers and casual viewers alike. "
                    verdict += f"The film succeeds on multiple levels – as entertainment, as art, and as a meaningful exploration of its themes.\n\n"
                    verdict += f"Whether you're drawn by the performances, the visual style, or the story itself, this film offers rewards for every type of viewer. "
                    verdict += f"It's the kind of movie that deserves to be seen on the biggest screen possible with full attention.\n\n"
                    verdict += f"Highly recommended for anyone seeking a memorable cinematic experience. "
                    verdict += f"Don't miss this opportunity to discover why this film has earned such acclaim!"
                    text_parts.append(verdict)
                    
                    full_text = "\n".join(text_parts)
                    
                    # 이미지 수집
                    images = []
                    for img in [details.get("poster"), details.get("backdrop"), movie.get("poster"), movie.get("backdrop")]:
                        if img and str(img).startswith("http") and img not in images:
                            images.append(img)
                    
                    # 기사 데이터 생성
                    article_data = {
                        "url": details.get("tmdb_url", "") or f"https://www.themoviedb.org/movie/{movie.get('id')}",
                        "title": f"{title} ({year})" if year else title,
                        "text": full_text,
                        "description": f"🎬 {title} ({year}) | {genres} | ⭐ {rating}/10",
                        "images": images,
                        "og_image": images[0] if images else "",
                        "domain": "themoviedb.org",
                        "trailer_url": trailer_url,
                        "movie_title": title,
                        "movie_title_en": title_original if is_korean else title,
                        "director": director,
                        "cast": cast,
                        "year": year,
                        "genres": genres,
                        "rating": rating,
                    }
                    
                    # 키워드 자동 추출 (한/영 분리)
                    article_data["goods_keywords"] = generate_search_keywords(article_data, topic)
                    
                    articles.append(article_data)
                
                if articles:
                    logger.info(f"[{topic}] Got {len(articles)} movies from TMDB")
                    _crawl_stats = {"source": "tmdb", "count": len(articles)}
                    return articles, []
        except Exception as e:
            logger.warning(f"TMDB fetch failed: {e}")
            import traceback
            traceback.print_exc()

    # ===== 2. 음악 주제 - YouTube (4개, 본문 4배 확장) =====
    if "music" in topic_key or "song" in topic_key:
        logger.info(f"[{topic}] Trying YouTube music fetch...")
        
        try:
            from config.my_music import get_random_tracks, get_track_with_details, get_track_count
            
            total_tracks = get_track_count()
            logger.info(f"[{topic}] Total tracks in playlist: {total_tracks}")
            
            tracks = get_random_tracks(4)  # 2 → 4개로 증가
            logger.info(f"[{topic}] Got {len(tracks)} random tracks")
            
            if tracks:
                articles = []
                for i, track in enumerate(tracks):
                    logger.info(f"[{topic}] Processing track {i+1}: {track.get('title', 'Unknown')[:50]}")
                    
                    details = get_track_with_details(track.get("video_id")) or track
                    
                    title = details.get("title", "") or track.get("title", "")
                    artist = details.get("artist", "") or track.get("artist", "")
                    channel = details.get("channel", "") or track.get("channel", "")
                    song_title = details.get("song_title", "") or title
                    description_text = details.get("description", "") or track.get("description", "")
                    view_count = details.get("view_count", 0)
                    like_count = details.get("like_count", 0)
                    tags = details.get("tags", [])
                    thumbnail = details.get("thumbnail") or track.get("thumbnail")
                    
                    if not artist and channel:
                        artist = channel.replace(" - Topic", "").strip()
                    
                    # ===== 본문 4배 확장 =====
                    text_parts = []
                    
                    # 1. 인트로 (확장)
                    intro = f"🎵 {song_title}\n\n"
                    intro += f"Today we're featuring an incredible track that has captivated music lovers around the world. "
                    if artist:
                        intro += f"Performed by the talented {artist}, this song showcases exceptional musical artistry and creative expression. "
                        intro += f"'{song_title}' represents a perfect blend of melody, rhythm, and emotional depth that resonates with listeners of all backgrounds.\n\n"
                        intro += f"When you first hear this track, you immediately notice the distinctive style that {artist} brings to every performance. "
                        intro += f"The production quality is outstanding, with carefully layered sounds that create an immersive listening experience. "
                        intro += f"From the opening notes to the final fade-out, '{song_title}' takes you on a musical journey that's both familiar and refreshingly new."
                    else:
                        intro += f"'{song_title}' represents a perfect blend of melody, rhythm, and emotional depth."
                    text_parts.append(intro)
                    
                    # 2. 아티스트 심층 분석 (확장)
                    if artist:
                        artist_deep = f"\n\n🎤 Deep Dive: {artist}\n\n"
                        artist_deep += f"{artist} has carved out a unique place in the music industry with their distinctive approach to sound and performance. "
                        artist_deep += f"What sets {artist} apart from other artists is their ability to blend different musical influences into a cohesive and instantly recognizable style.\n\n"
                        artist_deep += f"Throughout their career, {artist} has consistently pushed creative boundaries, experimenting with new sounds while staying true to their artistic vision. "
                        artist_deep += f"Their work has influenced countless other musicians and has earned them a dedicated fanbase that spans across different generations and cultures.\n\n"
                        artist_deep += f"The artistic journey of {artist} reflects a deep commitment to musical excellence. "
                        artist_deep += f"Each release demonstrates growth and evolution, while maintaining the core elements that fans have come to love. "
                        artist_deep += f"This balance between innovation and consistency is what makes {artist}'s discography so compelling.\n\n"
                        artist_deep += f"Critics and fellow musicians alike have praised {artist} for their authentic approach to music-making. "
                        artist_deep += f"In an industry often dominated by trends, {artist} remains focused on creating music that is meaningful and lasting."
                        text_parts.append(artist_deep)
                    
                    # 3. 곡 상세 분석 (확장)
                    song_analysis = f"\n\n🎼 Track Analysis: {song_title}\n\n"
                    song_analysis += f"'{song_title}' demonstrates masterful composition and production quality that sets it apart from typical releases. "
                    song_analysis += f"The arrangement balances various musical elements to create a cohesive and engaging listening experience.\n\n"
                    song_analysis += f"From a technical standpoint, the production of '{song_title}' is impeccable. "
                    song_analysis += f"The mixing ensures that each instrument and vocal layer can be clearly heard while contributing to the overall sonic landscape. "
                    song_analysis += f"The mastering gives the track the punch and clarity needed to sound great on any audio system.\n\n"
                    song_analysis += f"Lyrically, the song explores themes that resonate with a wide audience. "
                    song_analysis += f"The words are carefully chosen to evoke specific emotions while remaining open enough for personal interpretation. "
                    song_analysis += f"This lyrical approach allows listeners to form their own connection with the song based on their unique experiences.\n\n"
                    song_analysis += f"The melodic structure of '{song_title}' follows a satisfying arc that builds tension and releases it at just the right moments. "
                    song_analysis += f"The chorus is memorable without being repetitive, and the verses provide the perfect setup for those powerful hook moments."
                    text_parts.append(song_analysis)
                    
                    # 4. 음악적 맥락 (새로 추가)
                    context = "\n\n🌍 Musical Context & Influence\n\n"
                    context += f"To fully appreciate '{song_title}', it helps to understand the musical context from which it emerged. "
                    context += f"The track draws from various musical traditions while creating something that feels fresh and contemporary.\n\n"
                    context += f"The genre influences are evident but not limiting. "
                    if artist:
                        context += f"{artist} has always been known for transcending genre boundaries, and this track is no exception. "
                    context += f"You can hear elements of different styles woven together in a way that feels natural rather than forced.\n\n"
                    context += f"In the broader landscape of current music releases, this track stands out for its attention to detail and artistic integrity. "
                    context += f"While many songs prioritize commercial appeal above all else, '{song_title}' manages to be accessible while maintaining artistic depth."
                    text_parts.append(context)
                    
                    # 5. 트랙 정보 (확장)
                    if description_text and len(description_text) > 50:
                        desc_clean = description_text[:1000].replace("\n", " ").strip()
                        desc_section = f"\n\n📝 Track Information\n\n{desc_clean}\n\n"
                        desc_section += "This additional context helps listeners understand the creative process and inspiration behind the track. "
                        desc_section += "Understanding the artist's intentions can often deepen our appreciation for the final product."
                        text_parts.append(desc_section)
                    
                    # 6. 통계 및 반응 (확장)
                    if view_count > 0 or like_count > 0:
                        stats_section = "\n\n📊 Popularity & Fan Reception\n\n"
                        if view_count >= 1000000:
                            stats_section += f"With an impressive {view_count/1000000:.1f} million views, this track has clearly resonated with a massive global audience. "
                        elif view_count > 0:
                            stats_section += f"With {view_count:,} views, this track continues to attract new listeners. "
                        if like_count >= 1000:
                            stats_section += f"The track has received {like_count/1000:.0f}K likes, reflecting its overwhelmingly positive reception.\n\n"
                        stats_section += "These numbers speak to the universal appeal of the music. "
                        stats_section += "The engagement metrics suggest that listeners aren't just clicking play – they're staying, enjoying, and coming back for more. "
                        stats_section += "This kind of genuine listener engagement is increasingly rare in an age of algorithmic playlists and passive listening."
                        text_parts.append(stats_section)
                    
                    # 7. 태그/장르 (확장)
                    if tags:
                        tags_section = f"\n\n🏷 Genre & Style: {', '.join(tags[:8])}\n\n"
                        tags_section += "These tags help categorize the track's style and mood, making it easier for music enthusiasts to discover similar artists and songs. "
                        tags_section += "The genre-blending nature of this track showcases the artist's versatility and willingness to experiment with different musical influences.\n\n"
                        tags_section += "Modern music discovery relies heavily on accurate tagging and categorization. "
                        tags_section += "The tags associated with this track accurately represent its sonic qualities while hinting at the broader musical traditions it draws from."
                        text_parts.append(tags_section)
                    
                    # 8. 청취 경험 (확장)
                    experience = "\n\n🎧 The Listening Experience\n\n"
                    experience += "For the optimal listening experience, we recommend using quality headphones or speakers to fully appreciate the production details. "
                    experience += "The track works well in various settings – whether you're relaxing at home, commuting, working out, or simply need some background music.\n\n"
                    experience += "Many listeners report that this song grows on them with repeated listens, revealing subtle details and nuances that weren't immediately apparent. "
                    experience += "There are layers to unpack here, and each listening session can offer new discoveries.\n\n"
                    experience += "The emotional journey of the track is best experienced from start to finish without interruption. "
                    experience += "While it works great as part of a playlist, there's something special about giving it your full attention for its entire duration."
                    text_parts.append(experience)
                    
                    # 9. 추천 & 마무리 (확장)
                    recommendation = "\n\n🎯 Final Verdict & Recommendations\n\n"
                    recommendation += f"'{song_title}'"
                    if artist:
                        recommendation += f" by {artist}"
                    recommendation += " is an essential addition to any music lover's playlist. "
                    recommendation += "The combination of exceptional artistry, quality production, and emotional depth makes this a standout track.\n\n"
                    recommendation += "Whether you're a dedicated fan or a casual listener, this song offers something special. "
                    recommendation += "Don't miss out on this musical gem – add it to your favorites and share it with friends who appreciate great music!\n\n"
                    if artist:
                        recommendation += f"If you enjoy this track, we highly recommend exploring more of {artist}'s discography. "
                        recommendation += f"Each release offers a unique perspective on their artistic vision while maintaining the quality and creativity that fans have come to expect.\n\n"
                    recommendation += "Music has the power to move us, inspire us, and bring people together. "
                    recommendation += "Tracks like this remind us why we fell in love with music in the first place."
                    text_parts.append(recommendation)
                    
                    full_text = "\n".join(text_parts)
                    
                    # 기사 데이터 생성
                    article_data = {
                        "url": details.get("url", "") or track.get("url", ""),
                        "title": f"{artist} - {song_title}" if artist else song_title,
                        "text": full_text,
                        "description": f"🎵 {artist} - {song_title}" if artist else f"🎵 {song_title}",
                        "images": [thumbnail] if thumbnail else [],
                        "og_image": thumbnail or "",
                        "domain": "youtube.com",
                        "embed_url": details.get("embed_url", "") or track.get("embed_url", ""),
                        "artist": artist,
                        "song_title": song_title,
                    }
                    
                    # 키워드 자동 추출 (한/영 분리)
                    article_data["goods_keywords"] = generate_search_keywords(article_data, topic)
                    
                    articles.append(article_data)
                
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
    
    # ===== 나머지 RSS/웹 크롤링 부분은 기존 코드 유지 =====
    RSS_FEEDS = {
        "blockchain": [
            "https://cointelegraph.com/rss",
            "https://cryptonews.com/news/feed/",
            "https://decrypt.co/feed",
        ],
        "economy": [
            "https://rss.nytimes.com/services/xml/rss/nyt/Economy.xml",
            "https://feeds.bloomberg.com/markets/news.rss",
        ],
        "it-tech": [
            "https://feeds.feedburner.com/TechCrunch/",
            "https://www.wired.com/feed/rss",
            "https://www.theverge.com/rss/index.xml",
        ],
        "international": [
            "https://rss.nytimes.com/services/xml/rss/nyt/World.xml",
            "https://feeds.bbci.co.uk/news/world/rss.xml",
        ],
        "sports": [
            "https://rss.nytimes.com/services/xml/rss/nyt/Sports.xml",
            "https://www.espn.com/espn/rss/news",
        ],
        "health": [
            "https://rss.nytimes.com/services/xml/rss/nyt/Health.xml",
            "https://www.medicalnewstoday.com/rss",
        ],
        "science": [
            "https://rss.nytimes.com/services/xml/rss/nyt/Science.xml",
            "https://www.sciencedaily.com/rss/all.xml",
        ],
        "coffee": [
            "https://www.perfectdailygrind.com/feed/",
            "https://sprudge.com/feed",
        ],
        "food": [
            "https://www.seriouseats.com/feeds/main",
            "https://www.bonappetit.com/feed/rss",
        ],
        "travel": [
            "https://rss.nytimes.com/services/xml/rss/nyt/Travel.xml",
            "https://www.lonelyplanet.com/news/feed/atom",
        ],
        "fashion": [
            "https://www.vogue.com/feed/rss",
            "https://fashionista.com/.rss/full/",
        ],
        "gaming": [
            "https://kotaku.com/rss",
            "https://www.polygon.com/rss/index.xml",
        ],
        "art": [
            "https://www.theartnewspaper.com/rss",
            "https://hyperallergic.com/feed/",
        ],
        "education": [
            "https://rss.nytimes.com/services/xml/rss/nyt/Education.xml",
            "https://www.edsurge.com/feeds/articles",
        ],
        "environment": [
            "https://rss.nytimes.com/services/xml/rss/nyt/Climate.xml",
            "https://grist.org/feed/",
        ],
        "politics": [
            "https://rss.nytimes.com/services/xml/rss/nyt/Politics.xml",
            "https://thehill.com/feed/",
        ],
        "business": [
            "https://rss.nytimes.com/services/xml/rss/nyt/Business.xml",
            "https://www.forbes.com/business/feed/",
        ],
        "book": [
            "https://www.theguardian.com/books/rss",
            "https://lithub.com/feed/",
        ],
        "photo": [
            "https://petapixel.com/feed/",
            "https://fstoppers.com/rss.xml",
        ],
        "living": [
            "https://www.apartmenttherapy.com/main.rss",
            "https://www.thespruce.com/rss",
        ],
        "k-beauty": [
            "https://www.allure.com/feed/rss",
            "https://www.byrdie.com/rss",
        ],
        "k-cafe": [
            "https://sprudge.com/feed",
            "https://dailycoffeenews.com/feed/",
        ],
        "self-improvement": [
            "https://www.inc.com/rss",
            "https://jamesclear.com/feed",
        ],
        "pets": [
            "https://www.akc.org/feed/",
            "https://www.petmd.com/rss.xml",
        ],
        "parenting": [
            "https://www.parents.com/feed/",
            "https://www.fatherly.com/feed/",
            "https://www.scarymommy.com/feed/",
        ],
        "fitness": [
            "https://www.runnersworld.com/rss/all.xml/",
            "https://www.self.com/feed/rss",
        ],
    }
    
    # RSS 피드 매칭
    matched_feeds = []
    for key, feeds in RSS_FEEDS.items():
        if key in topic_key:
            matched_feeds = feeds
            break
    
    if matched_feeds:
        logger.info(f"[{topic}] Trying RSS feeds...")
        try:
            import feedparser
            
            articles = []
            for feed_url in matched_feeds:
                if len(articles) >= 8:  # 최대 8개로 증가
                    break
                try:
                    feed = feedparser.parse(feed_url)
                    for entry in feed.entries[:5]:  # 피드당 5개로 증가
                        entry_title = entry.get("title", "")
                        link = entry.get("link", "")
                        summary = entry.get("summary", "") or entry.get("description", "")
                        
                        if entry_title and link:
                            # HTML 태그 제거
                            clean_summary = re.sub(r'<[^>]+>', '', summary) if summary else ""
                            
                            # 풍부한 본문 생성
                            text = f"📰 {entry_title}\n\n"
                            if clean_summary:
                                text += f"{clean_summary}\n\n"
                            text += "This article provides important insights into current developments. "
                            text += "Stay informed about the latest news and trends.\n\n"
                            text += "🔗 Read the full article for more details."
                            
                            article_data = {
                                "url": link,
                                "title": entry_title,
                                "text": text,
                                "description": clean_summary[:200] if clean_summary else entry_title,
                                "images": [],
                                "og_image": "",
                                "domain": urlparse(feed_url).netloc,
                            }
                            
                            # 키워드 자동 추출 (주제 전달!)
                            article_data["goods_keywords"] = generate_search_keywords(article_data, topic)
                            
                            articles.append(article_data)
                            
                            if len(articles) >= 8:
                                break
                                
                except Exception as e:
                    logger.warning(f"RSS feed failed {feed_url}: {e}")
                    continue
            
            if articles:
                logger.info(f"[{topic}] Got {len(articles)} articles from RSS")
                _crawl_stats = {"source": "rss", "count": len(articles)}
                return articles, []
                
        except ImportError:
            logger.warning("feedparser not installed, skipping RSS")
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
    
    # ===== 5. 모든 방법 실패 시 빈 결과 =====
    logger.warning(f"[{topic}] All crawl methods failed")
    return [], []
