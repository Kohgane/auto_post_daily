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

# ===== 개인 리뷰 크롤링 함수들 =====

def fetch_reddit_reviews(query: str, limit: int = 5) -> List[Dict]:
    """Reddit에서 리뷰/의견 가져오기"""
    reviews = []
    
    try:
        # Reddit JSON API (인증 불필요)
        search_url = f"https://www.reddit.com/search.json?q={query}&sort=relevance&limit={limit * 2}"
        
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        
        resp = requests.get(search_url, headers=headers, timeout=10)
        
        if resp.status_code == 200:
            data = resp.json()
            posts = data.get("data", {}).get("children", [])
            
            for post in posts:
                post_data = post.get("data", {})
                title = post_data.get("title", "")
                selftext = post_data.get("selftext", "")
                score = post_data.get("score", 0)
                subreddit = post_data.get("subreddit", "")
                url = f"https://reddit.com{post_data.get('permalink', '')}"
                
                # 너무 짧거나 삭제된 글 제외
                if len(selftext) > 100 and "[removed]" not in selftext and "[deleted]" not in selftext:
                    reviews.append({
                        "source": "Reddit",
                        "subreddit": f"r/{subreddit}",
                        "title": title,
                        "text": selftext[:1000],
                        "score": score,
                        "url": url,
                    })
                    
                    if len(reviews) >= limit:
                        break
        
        logger.info(f"Reddit: got {len(reviews)} reviews for '{query}'")
        
    except Exception as e:
        logger.warning(f"Reddit fetch failed: {e}")
    
    return reviews


def fetch_letterboxd_reviews(movie_title: str, limit: int = 3) -> List[Dict]:
    """Letterboxd에서 영화 리뷰 가져오기"""
    reviews = []
    
    try:
        # 영화 검색
        search_query = movie_title.lower().replace(" ", "-").replace(":", "")
        search_query = re.sub(r'[^a-z0-9\-]', '', search_query)
        
        # 인기 리뷰 페이지
        url = f"https://letterboxd.com/film/{search_query}/reviews/by/activity/"
        
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        
        resp = requests.get(url, headers=headers, timeout=10)
        
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, "html.parser")
            
            # 리뷰 컨테이너 찾기
            review_items = soup.select(".film-detail-content .body-text")
            
            for item in review_items[:limit * 2]:
                text = item.get_text(strip=True)
                
                if len(text) > 50:
                    # 별점 찾기
                    parent = item.find_parent(class_="film-detail")
                    rating = ""
                    if parent:
                        rating_span = parent.select_one(".rating")
                        if rating_span:
                            rating = rating_span.get_text(strip=True)
                    
                    reviews.append({
                        "source": "Letterboxd",
                        "text": text[:800],
                        "rating": rating,
                        "url": url,
                    })
                    
                    if len(reviews) >= limit:
                        break
        
        logger.info(f"Letterboxd: got {len(reviews)} reviews for '{movie_title}'")
        
    except Exception as e:
        logger.warning(f"Letterboxd fetch failed: {e}")
    
    return reviews

def fetch_rateyourmusic_reviews(artist: str, album: str = "", limit: int = 3) -> List[Dict]:
    """RateYourMusic에서 음악 리뷰 가져오기"""
    reviews = []
    
    try:
        # 아티스트명 정리
        artist_slug = artist.lower().replace(" ", "-").replace("'", "")
        artist_slug = re.sub(r'[^a-z0-9\-]', '', artist_slug)
        
        # 아티스트 페이지
        url = f"https://rateyourmusic.com/artist/{artist_slug}"
        
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept-Language": "en-US,en;q=0.9",
        }
        
        resp = requests.get(url, headers=headers, timeout=10)
        
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, "html.parser")
            
            # 리뷰 찾기
            review_items = soup.select(".review_body")
            
            for item in review_items[:limit * 2]:
                text = item.get_text(strip=True)
                
                if len(text) > 50:
                    reviews.append({
                        "source": "RateYourMusic",
                        "text": text[:800],
                        "artist": artist,
                        "url": url,
                    })
                    
                    if len(reviews) >= limit:
                        break
        
        # RYM이 안 되면 Reddit 음악 서브레딧에서 가져오기
        if not reviews:
            reddit_reviews = fetch_reddit_reviews(f"{artist} review music", limit)
            for r in reddit_reviews:
                r["source"] = "Reddit Music"
            reviews = reddit_reviews
        
        logger.info(f"RYM: got {len(reviews)} reviews for '{artist}'")
        
    except Exception as e:
        logger.warning(f"RYM fetch failed: {e}")
        # 폴백: Reddit
        reviews = fetch_reddit_reviews(f"{artist} album review", limit)
    
    return reviews

def get_mixed_reviews(title: str, artist_or_director: str = "", is_movie: bool = False, limit: int = 3) -> List[Dict]:
    """여러 소스에서 리뷰 믹스해서 가져오기"""
    all_reviews = []
    
    query = f"{title} {artist_or_director}".strip()
    
    if is_movie:
        # 영화: Letterboxd + Reddit
        letterboxd = fetch_letterboxd_reviews(title, limit=2)
        reddit = fetch_reddit_reviews(f"{query} movie review", limit=2)
        all_reviews = letterboxd + reddit
    else:
        # 음악: RYM + Reddit
        rym = fetch_rateyourmusic_reviews(artist_or_director, title, limit=2)
        reddit = fetch_reddit_reviews(f"{query} song review", limit=2)
        all_reviews = rym + reddit
    
    # 섞기
    random.shuffle(all_reviews)
    
    return all_reviews[:limit]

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
    
    # ===== 1. 영화 주제 - TMDB (3개, 내용 최대화) =====
    if "movie" in topic_key or "film" in topic_key:
        try:
            from config.my_movies import get_random_movies, get_movie_with_details
            
            # 6개 가져와서 3개 선택 (더 좋은 데이터 선별)
            movies = get_random_movies(6)
            
            if movies:
                articles = []
                for movie in movies[:3]:  # 3개만 사용
                    details = get_movie_with_details(movie.get("id")) or movie
                    
                    title = details.get("title", "") or movie.get("title", "")
                    title_original = details.get("title_original", "") or movie.get("title_original", "")
                    year = details.get("year", "") or movie.get("year", "")
                    overview = details.get("overview", "") or movie.get("overview", "")
                    genres = details.get("genres_str", "") or ", ".join(details.get("genres", []))
                    director = details.get("director", "")
                    cast = details.get("cast_str", "") or ", ".join(details.get("cast", [])[:5])
                    rating = details.get("rating", 0) or movie.get("rating", 0)
                    runtime = details.get("runtime_str", "") or details.get("runtime", "")
                    trailer_url = details.get("trailer_url", "")
                    reviews = details.get("reviews", [])
                    budget = details.get("budget", 0)
                    revenue = details.get("revenue", 0)
                    production_companies = details.get("production_companies", [])
                    keywords = details.get("keywords", [])
                    
                    is_korean = bool(re.search(r'[가-힣]', title))
                    
                    # ===== 본문 최대 확장 (6배) =====
                    text_parts = []
                    
                    # 1. 인트로 (대폭 확장)
                    if is_korean and title_original:
                        intro = f"🎬 {title} / {title_original} ({year})\n\n"
                        intro += f"Today we're presenting an in-depth review of '{title}' (English title: {title_original}), a truly remarkable Korean film that has captivated audiences worldwide and earned critical acclaim across international film festivals. "
                        intro += f"Released in {year}, this cinematic masterpiece showcases the very best of Korean filmmaking, demonstrating why Korean cinema has become a dominant force in global entertainment.\n\n"
                        intro += f"Korean cinema has experienced an unprecedented golden age in recent years, gaining tremendous global recognition, prestigious awards, and devoted international fanbases. "
                        intro += f"Films from Korea have won Academy Awards, dominated streaming charts worldwide, and fundamentally changed how international audiences perceive Asian cinema. "
                        intro += f"This film is a perfect, shining example of why Korean movies have become a genuine cultural phenomenon, masterfully blending artistic vision with universal themes that resonate deeply across cultures, languages, and borders.\n\n"
                        intro += f"From the very first frame, '{title}' establishes its unique visual identity, distinctive narrative tone, and unmistakable artistic sensibility. "
                        intro += f"The film demonstrates the kind of meticulous craftsmanship, attention to detail, and uncompromising vision that has become synonymous with the absolute best of Korean cinema. "
                        intro += f"Every shot is composed with purpose, every scene advances the story meaningfully, and every performance rings with authenticity and emotional truth.\n\n"
                        intro += f"What makes this film particularly noteworthy is how it balances commercial entertainment value with genuine artistic ambition. "
                        intro += f"Too often, films must choose between being accessible crowd-pleasers or challenging art pieces, but '{title}' manages to be both simultaneously—a rare and impressive achievement that speaks to the skill of everyone involved in its creation."
                    else:
                        intro = f"🎬 {title} ({year})\n\n"
                        intro += f"Today we're featuring an extensive, in-depth review of '{title}', a truly captivating film that has left an indelible, lasting mark on cinema history and in the hearts of audiences worldwide. "
                        intro += f"Released in {year}, this movie represents the absolute pinnacle of filmmaking craft, storytelling excellence, and artistic achievement.\n\n"
                        intro += f"From the opening scene that immediately draws you into its world to the final credits that leave you reflecting on what you've experienced, this film delivers an unforgettable cinematic journey that lingers in your mind and heart long after the screen fades to black. "
                        intro += f"The meticulous attention to detail evident in every single aspect of production reflects a deep, unwavering commitment to cinematic artistry and storytelling excellence.\n\n"
                        intro += f"What truly sets this film apart from countless other releases is its remarkable ability to balance pure entertainment with genuine substance, creating a work that appeals equally to casual viewers seeking enjoyment and dedicated cinephiles seeking art. "
                        intro += f"This is the kind of film that rewards multiple viewings, revealing new layers and details each time you return to it.\n\n"
                        intro += f"The filmmakers have crafted something that transcends mere entertainment to become a genuine artistic statement. "
                        intro += f"'{title}' doesn't just tell a story—it creates an immersive experience that engages your emotions, challenges your thinking, and leaves you with something meaningful to carry forward."
                    text_parts.append(intro)
                    
                    # 2. 장르 심층 분석 (대폭 확장)
                    if genres:
                        genre_list = [g.strip() for g in genres.split(',')]
                        first_genre = genre_list[0] if genre_list else ""
                        genre_section = f"\n\n📂 Genre Analysis & Stylistic Elements: {genres}\n\n"
                        genre_section += f"As a {genres} film, '{title}' expertly, seamlessly blends multiple storytelling elements, cinematic techniques, and thematic concerns to create an extraordinarily rich, multi-layered narrative experience that defies simple categorization. "
                        genre_section += f"The {first_genre} elements provide the emotional core and driving force of the narrative, while secondary genre influences add remarkable depth, complexity, and unexpected dimensions.\n\n"
                        genre_section += f"The film navigates genre conventions with supreme confidence and sophistication, demonstrating an intimate understanding of what makes each genre work while knowing precisely when to embrace familiar, beloved tropes and when to boldly subvert audience expectations. "
                        genre_section += f"This masterful balance between the comfortingly familiar and the thrillingly surprising keeps viewers completely engaged, emotionally invested, and genuinely uncertain about what will happen next throughout the entire runtime.\n\n"
                        genre_section += f"Genre-blending has become increasingly common and even expected in modern cinema, but remarkably few films execute it as effectively, naturally, and purposefully as '{title}' manages to do. "
                        genre_section += f"The seamless, invisible integration of different storytelling modes, tonal shifts, and genre conventions demonstrates a highly sophisticated, almost scholarly understanding of cinematic language and film history.\n\n"
                        genre_section += f"For fans of {first_genre} films, this movie delivers everything you love about the genre while adding fresh elements that elevate it beyond typical genre fare. "
                        genre_section += f"And for viewers less familiar with the genre, '{title}' serves as a perfect introduction, showcasing why these kinds of stories have captivated audiences for generations."
                        text_parts.append(genre_section)
                    
                    # 3. 줄거리 & 스토리 분석 (대폭 확장)
                    if overview:
                        plot_section = f"\n\n📖 Synopsis, Story & Narrative Structure\n\n{overview}\n\n"
                        plot_section += f"The narrative unfolds with absolutely masterful pacing, carefully and strategically revealing information to maintain suspense, build tension, and develop deep emotional investment in the characters and their fates. "
                        plot_section += f"Each scene serves multiple purposes simultaneously, either advancing the plot forward, deepening our understanding of character motivations and relationships, building the world, or developing the film's central themes—often accomplishing all of these at once.\n\n"
                        plot_section += f"What makes the story particularly compelling, memorable, and emotionally affecting is its unwavering attention to authentic character development and psychological truth. "
                        plot_section += f"The protagonists feel like genuinely real people with complex inner lives, contradictory impulses, and authentic struggles, making their journey all the more impactful, relatable, and emotionally resonant.\n\n"
                        plot_section += f"The screenplay demonstrates exceptional craft in its structure, dialogue, and thematic development. "
                        plot_section += f"Plot points that seem incidental early on prove to be essential later, rewarding attentive viewers and encouraging repeat viewings to catch all the carefully planted seeds and foreshadowing.\n\n"
                        plot_section += f"Without revealing any spoilers that might diminish the viewing experience, the film's conclusion provides a deeply satisfying resolution to the central conflicts while leaving appropriate room for contemplation, interpretation, and discussion. "
                        plot_section += f"It's precisely the kind of ending that rewards repeat viewings, extended analysis, and passionate discussion with fellow film lovers."
                        text_parts.append(plot_section)
                    
                    # 4. 감독 심층 분석 (대폭 확장)
                    if director:
                        director_section = f"\n\n🎥 Director Spotlight & Artistic Vision: {director}\n\n"
                        director_section += f"Under {director}'s extraordinarily skilled, visionary direction, every single frame is meticulously composed with purpose and intentionality to serve the story's emotional resonance, thematic depth, and artistic goals. "
                        director_section += f"The director's unique, personal vision elevates the already strong material, transforming what could have been merely a good script into a genuinely exceptional, memorable film.\n\n"
                        director_section += f"{director} demonstrates absolute mastery of cinematic language throughout this film, using camera movement, shot composition, editing rhythm, color palette, sound design, and visual symbolism to convey layers of meaning far beyond what dialogue alone could express. "
                        director_section += f"This sophisticated, multi-dimensional visual storytelling adds incredible depth of subtext, emotional resonance, and thematic richness that generously rewards attentive, engaged viewers.\n\n"
                        director_section += f"The director's previous body of work has established a distinctive, recognizable style and set of thematic preoccupations, and this film represents both a confident continuation and exciting evolution of those artistic sensibilities and concerns. "
                        director_section += f"Devoted fans of {director}'s filmography will discover familiar themes, visual motifs, and storytelling approaches explored with fresh perspectives, new techniques, and deeper maturity.\n\n"
                        director_section += f"What truly sets {director} apart from many contemporary filmmakers is the ability to maintain a coherent, personal artistic vision while remaining completely in service to the story being told. "
                        director_section += f"The direction never becomes self-indulgent or overly stylized at the expense of narrative and emotional clarity.\n\n"
                        director_section += f"Working in close, harmonious collaboration with an exceptionally talented crew and a committed, skilled cast, {director} has created a unified, cohesive artistic vision where every department contributes meaningfully to the whole. "
                        director_section += f"This collaborative excellence, creative synergy, and shared commitment to quality is evident in absolutely every aspect of the production, from the largest set pieces to the smallest background details."
                        text_parts.append(director_section)
                    
                    # 5. 출연진 분석 (대폭 확장)
                    if cast:
                        actors = [a.strip() for a in cast.split(",")]
                        first_actor = actors[0] if actors else ""
                        second_actor = actors[1] if len(actors) > 1 else ""
                        cast_section = f"\n\n⭐ Cast, Performances & Acting Excellence: {cast}\n\n"
                        cast_section += f"The remarkable ensemble cast delivers exceptional, nuanced performances that bring these complex characters vividly to life with extraordinary nuance, depth, authenticity, and emotional truth. "
                        if first_actor:
                            cast_section += f"{first_actor} particularly stands out with a truly memorable, tour-de-force portrayal that anchors the emotional core of the film and provides viewers with a compelling protagonist to follow through the story.\n\n"
                            cast_section += f"The performance by {first_actor} demonstrates remarkable range, moving seamlessly between moments of quiet vulnerability, explosive emotion, subtle humor, and profound depth. "
                            cast_section += f"It's the kind of performance that reminds you why great acting matters and how it can elevate every other element of a film.\n\n"
                        if second_actor:
                            cast_section += f"{second_actor} delivers equally impressive work, creating a character that perfectly complements and challenges the protagonist while maintaining their own compelling arc and emotional journey. "
                            cast_section += f"The chemistry between the lead actors is palpable and electric, making their scenes together among the film's most memorable moments.\n\n"
                        cast_section += f"Each actor in the ensemble brings remarkable depth, specificity, and humanity to their role, creating characters that feel fully realized, three-dimensional, and authentically human rather than mere plot devices or archetypes. "
                        cast_section += f"The chemistry between cast members enhances key scenes immeasurably, making relationships feel genuine, earned, and emotionally true.\n\n"
                        cast_section += f"Supporting performances absolutely deserve special recognition and mention, as they provide crucial texture, variety, and richness to the world of the film. "
                        cast_section += f"Even characters with relatively limited screen time leave lasting impressions and contribute meaningfully to the overall tapestry thanks to committed, thoughtful performances from every actor involved.\n\n"
                        cast_section += f"The casting choices throughout reflect extremely careful, thoughtful consideration of each actor's unique strengths, screen presence, and suitability for their role, resulting in a perfectly matched ensemble where every piece fits. "
                        cast_section += f"This meticulous attention to casting contributes enormously to the film's overall impact and believability."
                        text_parts.append(cast_section)
                    
                    # 6. 기술적 성취 (대폭 확장)
                    technical = "\n\n🎞 Technical Excellence & Cinematic Craft\n\n"
                    technical += f"'{title}' showcases absolutely stunning, masterful cinematography that captures both intimate, quiet character moments and grand, spectacular spectacle with equal skill, beauty, and purposefulness. "
                    technical += f"The carefully chosen visual palette perfectly complements and enhances the story's emotional arc, using color, light, shadow, and composition to reinforce mood, meaning, and thematic content in every frame.\n\n"
                    technical += f"The cinematographer has created a visual language specific to this film that supports the storytelling at every moment. "
                    technical += f"Camera movements are never arbitrary—each dolly, pan, crane, or handheld choice serves the narrative and emotional needs of the scene. "
                    technical += f"The result is a film that's visually stunning while never sacrificing substance for style.\n\n"
                    technical += f"Sound design plays an absolutely crucial, often underappreciated role in creating the film's immersive atmosphere and emotional impact, from subtle ambient environmental sounds to powerful, goosebump-inducing musical cues. "
                    technical += f"The sophisticated, nuanced audio-visual synchronization demonstrates incredibly sophisticated post-production work that enhances every scene without ever becoming obtrusive or distracting.\n\n"
                    technical += f"The film's score deserves special mention, providing emotional support and thematic development throughout. "
                    technical += f"The music knows when to swell dramatically and when to step back, always serving the story rather than overwhelming it. "
                    technical += f"Several musical themes will stay with you long after viewing.\n\n"
                    technical += f"The editing maintains absolutely perfect rhythm throughout, demonstrating an intuitive understanding of when to linger on a moment and when to cut away for maximum impact. "
                    technical += f"This largely invisible craftsmanship serves the story seamlessly without calling attention to itself, which is the surest sign of truly expert, professional editing.\n\n"
                    technical += f"Production design creates a completely believable, immersive world that fully supports the narrative, with meticulous attention to period accuracy, cultural authenticity, or stylistic consistency as the story demands. "
                    technical += f"Costumes, sets, props, and all visual elements contribute meaningfully to the film's visual coherence, character development, and thematic expression. "
                    technical += f"You could pause on any frame and find carefully considered details that enrich the world of the film."
                    text_parts.append(technical)
                    
                    # 7. 평점 & 비평적 반응 (대폭 확장)
                    if rating:
                        rating_desc = "absolute masterpiece" if rating >= 8.5 else "excellent achievement" if rating >= 8 else "great film" if rating >= 7 else "solid movie"
                        rating_section = f"\n\n📊 Critical Reception & Audience Response: {rating}/10 ({rating_desc})\n\n"
                        rating_section += f"This impressive rating accurately reflects the film's exceptional quality storytelling, outstanding technical achievements, memorable performances, and deep emotional resonance with audiences and critics worldwide. "
                        rating_section += f"Both professional critics writing for major publications and general audiences sharing their thoughts online have responded enthusiastically and positively to the film's ambitious vision and skilled, confident execution.\n\n"
                        rating_section += f"The film has generated substantial, ongoing discussion and analysis in film communities, academic circles, and social media platforms, with viewers passionately analyzing its themes, dissecting its techniques, debating its meanings, and celebrating its cultural significance. "
                        rating_section += f"This kind of deeply engaged, thoughtful response strongly indicates a work that rewards deeper consideration, repeated viewing, and extended discussion.\n\n"
                        rating_section += f"Awards recognition has followed the critical acclaim, with nominations and wins across various prestigious categories at major film festivals and award ceremonies. "
                        rating_section += f"This institutional validation confirms what audiences already sensed upon viewing: this is a film of truly exceptional, lasting quality that will be remembered and discussed for years to come.\n\n"
                        rating_section += f"What's particularly notable about the reception is how it has resonated across different audience demographics and international markets. "
                        rating_section += f"The film has found passionate audiences far beyond its country of origin, demonstrating the universal appeal of great storytelling and emotional truth."
                        text_parts.append(rating_section)
                    
                    # 8. 런타임 & 페이싱
                    if runtime:
                        runtime_section = f"\n\n⏱ Runtime & Pacing: {runtime}\n\n"
                        runtime_section += f"The pacing of '{title}' brilliantly justifies every minute of its runtime, maintaining complete viewer engagement throughout without any unnecessary padding, self-indulgent tangents, or momentum-killing lulls. "
                        runtime_section += f"The film knows exactly how long each scene needs to be and moves with purpose and confidence from beginning to end.\n\n"
                        runtime_section += f"Despite the substantial runtime, the film never feels long or tedious. "
                        runtime_section += f"By the time the credits roll, you'll likely wish there was more—the mark of a truly engaging cinematic experience. "
                        runtime_section += f"Every scene earns its place in the final cut, contributing to character development, plot advancement, or thematic exploration."
                        text_parts.append(runtime_section)
                    
                    # 9. 예산 & 흥행 (새로 추가)
                    if budget > 0 or revenue > 0:
                        box_office = "\n\n💰 Box Office & Commercial Performance\n\n"
                        if budget > 0:
                            box_office += f"With a production budget of ${budget/1000000:.0f} million, the film demonstrates how resources can be used effectively when guided by strong creative vision and careful planning. "
                        if revenue > 0:
                            box_office += f"The film has earned ${revenue/1000000:.0f} million worldwide, proving that quality filmmaking and commercial success are not mutually exclusive.\n\n"
                        box_office += f"These numbers reflect the film's ability to connect with broad audiences while maintaining its artistic integrity. "
                        box_office += f"Commercial success of this magnitude ensures that similar ambitious projects will continue to find funding, benefiting film lovers everywhere."
                        text_parts.append(box_office)
                    
                    # 10. 관객 & 비평가 리뷰 (대폭 확장)
                    if reviews:
                        review_section = "\n\n💬 What Critics & Audiences Are Saying\n\n"
                        for review in reviews[:3]:
                            content = review.get("content", "")[:400]
                            author = review.get("author", "Viewer")
                            if content:
                                review_section += f'"{content}..." \n— {author}\n\n'
                        review_section += "These selected perspectives represent just a small sample of the diverse, passionate responses this remarkable film has generated from viewers and critics around the world. "
                        review_section += "The remarkable range of interpretations, emotional responses, and analytical approaches speaks to the film's extraordinary richness, thematic depth, and artistic complexity. "
                        review_section += "Great films invite discussion and debate, and this one certainly delivers on that front."
                        text_parts.append(review_section)

                    # ===== 개인 리뷰 가져와서 추가 =====
                    personal_reviews = get_mixed_reviews(
                        title=title,
                        artist_or_director=director,
                        is_movie=True,
                        limit=3
                    )
                    
                    if personal_reviews:
                        review_section = "\n\n💬 What Viewers Are Saying (Fan Reviews)\n\n"
                        review_section += "Here's what real movie fans and cinephiles are saying:\n\n"
                        
                        for i, review in enumerate(personal_reviews):
                            source = review.get("source", "Viewer")
                            text = review.get("text", "")[:400]
                            rating = review.get("rating", "")
                            subreddit = review.get("subreddit", "")
                            
                            # 텍스트 정리
                            text = re.sub(r'\s+', ' ', text).strip()
                            
                            if subreddit:
                                source_label = f"{source} ({subreddit})"
                            elif rating:
                                source_label = f"{source} {rating}"
                            else:
                                source_label = source
                            
                            review_section += f'"{text}..."\n— {source_label}\n\n'
                        
                        review_section += "These authentic viewer perspectives reveal the emotional impact this film has on real audiences. "
                        review_section += "The diversity of reactions speaks to the film's ability to connect with viewers on multiple levels.\n"
                        
                        text_parts.append(review_section)
                    
                    # 기존 verdict 추가 전에 위 코드 삽입
                    
                    # 11. 최종 평가 & 추천 (대폭 확장)
                    verdict = f"\n\n🎯 Final Verdict & Strong Recommendation\n\n"
                    verdict += f"'{title}' is an absolutely essential, unmissable watch for dedicated cinema lovers, casual viewers seeking quality entertainment, and everyone in between. "
                    verdict += f"The film succeeds brilliantly on multiple levels—as pure entertainment that keeps you engaged, as art that challenges and moves you, and as a meaningful exploration of its themes that stays with you long afterward.\n\n"
                    verdict += f"Whether you're drawn to this film by the outstanding performances, the striking visual style, the compelling story, or the directorial vision, you will find rich rewards for your time and attention. "
                    verdict += f"It's the kind of movie that absolutely deserves to be seen on the biggest screen possible with the best sound system available, giving it your complete, undivided attention.\n\n"
                    verdict += f"We cannot recommend this film highly enough for anyone seeking a memorable, enriching, and genuinely moving cinematic experience. "
                    verdict += f"Don't miss this extraordinary opportunity to discover why this film has earned such widespread acclaim, passionate devotion, and lasting cultural impact!\n\n"
                    verdict += f"Add it to your watchlist immediately—you won't regret the time spent with this remarkable piece of cinema."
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

    # ===== 2. 음악 주제 - YouTube (3개, 내용 최대화) =====
    if "music" in topic_key or "song" in topic_key:
        logger.info(f"[{topic}] Trying YouTube music fetch...")
        
        try:
            from config.my_music import get_random_tracks, get_track_with_details, get_track_count
            
            total_tracks = get_track_count()
            logger.info(f"[{topic}] Total tracks in playlist: {total_tracks}")
            
            # 6개 가져와서 3개 선택 (더 좋은 데이터 선별)
            tracks = get_random_tracks(6)
            logger.info(f"[{topic}] Got {len(tracks)} random tracks")
            
            if tracks:
                articles = []
                for i, track in enumerate(tracks[:3]):  # 3개만 사용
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
                    duration = details.get("duration", "")
                    published_at = details.get("published_at", "")
                    
                    if not artist and channel:
                        artist = channel.replace(" - Topic", "").strip()
                    
                    # ===== 본문 최대 확장 (6배) =====
                    text_parts = []
                    
                    # 1. 인트로 (대폭 확장)
                    intro = f"🎵 {song_title}\n\n"
                    intro += f"Today we're featuring an incredible track that has captivated music lovers around the world. "
                    if artist:
                        intro += f"Performed by the immensely talented {artist}, this song showcases exceptional musical artistry, creative expression, and emotional depth that few artists can achieve. "
                        intro += f"'{song_title}' represents a perfect blend of melody, rhythm, harmony, and lyrical content that resonates deeply with listeners of all backgrounds and musical preferences.\n\n"
                        intro += f"When you first hear this track, you immediately notice the distinctive sonic signature that {artist} brings to every performance and recording. "
                        intro += f"The production quality is outstanding, with carefully layered sounds, precise mixing, and masterful arrangement that create an immersive listening experience unlike any other. "
                        intro += f"From the very opening notes to the final fade-out, '{song_title}' takes you on a musical journey that's simultaneously familiar and refreshingly innovative.\n\n"
                        intro += f"What makes this track particularly special is how {artist} manages to balance technical excellence with genuine emotional expression. "
                        intro += f"Too often, modern music sacrifices one for the other, but here we have a perfect marriage of skill and soul. "
                        intro += f"Every note, every beat, every vocal inflection serves the greater purpose of connecting with the listener on a profound level."
                    else:
                        intro += f"'{song_title}' represents a perfect blend of melody, rhythm, and emotional depth that resonates with listeners worldwide."
                    text_parts.append(intro)
                    
                    # 2. 아티스트 심층 분석 (대폭 확장)
                    if artist:
                        artist_deep = f"\n\n🎤 Artist Spotlight: {artist}\n\n"
                        artist_deep += f"{artist} has carved out a truly unique and influential place in the contemporary music landscape with their distinctive approach to sound, performance, and artistic expression. "
                        artist_deep += f"What sets {artist} apart from countless other artists is their remarkable ability to blend diverse musical influences into a cohesive, instantly recognizable, and deeply personal style.\n\n"
                        artist_deep += f"Throughout their career spanning multiple albums and countless performances, {artist} has consistently pushed creative boundaries and challenged conventional expectations. "
                        artist_deep += f"They experiment fearlessly with new sounds, unconventional structures, and innovative production techniques while always staying true to their core artistic vision and authentic self-expression. "
                        artist_deep += f"This creative courage has earned them respect from critics, admiration from fellow musicians, and devoted love from fans across the globe.\n\n"
                        artist_deep += f"The artistic journey of {artist} reflects a deep, unwavering commitment to musical excellence and personal growth. "
                        artist_deep += f"Each new release demonstrates clear evolution and maturation while maintaining the essential elements that fans have come to love and expect. "
                        artist_deep += f"This delicate balance between innovation and consistency, between experimentation and accessibility, is what makes {artist}'s entire discography so compelling and rewarding to explore.\n\n"
                        artist_deep += f"Beyond the music itself, {artist} has shown a remarkable ability to connect with audiences through live performances that are nothing short of transcendent. "
                        artist_deep += f"Their stage presence, energy, and genuine interaction with fans create memorable experiences that extend far beyond just hearing songs played live. "
                        artist_deep += f"It's this holistic approach to artistry that elevates {artist} from merely being a musician to being a true artist in every sense of the word.\n\n"
                        artist_deep += f"Critics and fellow musicians alike have praised {artist} extensively for their authentic, uncompromising approach to music-making. "
                        artist_deep += f"In an industry often dominated by fleeting trends, manufactured images, and commercial calculations, {artist} remains focused on creating music that is meaningful, lasting, and true to their artistic vision."
                        text_parts.append(artist_deep)
                    
                    # 3. 곡 상세 분석 (대폭 확장)
                    song_analysis = f"\n\n🎼 In-Depth Track Analysis: {song_title}\n\n"
                    song_analysis += f"'{song_title}' demonstrates masterful composition, exceptional production quality, and artistic vision that clearly sets it apart from typical contemporary releases. "
                    song_analysis += f"The arrangement expertly balances various musical elements—melody, harmony, rhythm, texture, and dynamics—to create a cohesive, engaging, and emotionally satisfying listening experience.\n\n"
                    song_analysis += f"From a technical standpoint, the production of '{song_title}' is nothing short of impeccable. "
                    song_analysis += f"The mixing ensures that each instrument, every vocal layer, and all sonic elements can be clearly heard and appreciated while simultaneously contributing to the overall sonic landscape. "
                    song_analysis += f"The mastering provides the track with the punch, clarity, warmth, and dynamic range needed to sound exceptional on any audio system, from high-end speakers to everyday earbuds.\n\n"
                    song_analysis += f"The song structure of '{song_title}' deserves special attention and analysis. "
                    song_analysis += f"Rather than following a predictable verse-chorus-verse formula, the track takes listeners on a carefully crafted journey with unexpected turns, satisfying resolutions, and moments of pure musical magic. "
                    song_analysis += f"The transitions between sections are seamless, creating a sense of flow that keeps you engaged from the first second to the last.\n\n"
                    song_analysis += f"Lyrically, the song explores universal themes that resonate deeply with a wide and diverse audience. "
                    song_analysis += f"The words are carefully chosen to evoke specific emotions while remaining open enough for personal interpretation and individual connection. "
                    song_analysis += f"This lyrical approach allows each listener to form their own unique relationship with the song based on their personal experiences, memories, and emotional state.\n\n"
                    song_analysis += f"The melodic structure of '{song_title}' follows a deeply satisfying arc that builds tension masterfully and releases it at precisely the right moments. "
                    song_analysis += f"The chorus is immediately memorable without being repetitive or predictable, and the verses provide the perfect setup for those powerful, goosebump-inducing hook moments that stay with you long after the song ends."
                    text_parts.append(song_analysis)
                    
                    # 4. 음악적 맥락과 영향 (대폭 확장)
                    context = "\n\n🌍 Musical Context, Influences & Cultural Impact\n\n"
                    context += f"To fully appreciate '{song_title}' and understand its significance, it helps to consider the broader musical context and historical moment from which it emerged. "
                    context += f"The track draws from various musical traditions, genres, and eras while creating something that feels undeniably fresh, contemporary, and forward-looking.\n\n"
                    context += f"The genre influences present in this track are evident to the trained ear but never feel limiting or derivative. "
                    if artist:
                        context += f"{artist} has always been known for transcending genre boundaries and defying easy categorization, and this track is certainly no exception to that pattern. "
                    context += f"You can clearly hear elements of different musical styles and traditions woven together in a way that feels organic, natural, and intentional rather than forced or calculated.\n\n"
                    context += f"In the broader landscape of current music releases and the contemporary musical moment, this track stands out remarkably for its attention to detail, artistic integrity, and genuine emotional resonance. "
                    context += f"While many songs today prioritize commercial appeal, streaming algorithm optimization, and viral potential above all else, '{song_title}' manages to be widely accessible while maintaining substantial artistic depth and authentic expression.\n\n"
                    context += f"The cultural impact of music like this extends far beyond mere entertainment. "
                    context += f"Songs that achieve this level of artistic excellence become part of our collective cultural memory, soundtracking important moments in people's lives and creating lasting connections between strangers who share a love for the same music. "
                    context += f"'{song_title}' has that rare quality that suggests it will continue to resonate with listeners for years and decades to come."
                    text_parts.append(context)
                    
                    # 5. 제작 비하인드 & 트랙 정보
                    if description_text and len(description_text) > 50:
                        desc_clean = description_text[:1500].replace("\n", " ").strip()
                        desc_section = f"\n\n📝 Behind the Music & Track Information\n\n{desc_clean}\n\n"
                        desc_section += "This additional context and background information helps listeners understand the creative process, artistic intentions, and inspiration behind the track. "
                        desc_section += "Understanding what the artist was thinking and feeling during the creation of a song often deepens our appreciation for the final product and reveals layers of meaning we might otherwise miss. "
                        desc_section += "Music is always richer when we understand the story behind it."
                        text_parts.append(desc_section)
                    
                    # 6. 통계, 인기도 & 팬 반응 (대폭 확장)
                    if view_count > 0 or like_count > 0:
                        stats_section = "\n\n📊 Popularity, Statistics & Global Reception\n\n"
                        if view_count >= 1000000:
                            stats_section += f"With an absolutely impressive {view_count/1000000:.1f} million views and counting, this track has clearly resonated with a massive global audience that spans continents, cultures, and demographics. "
                            stats_section += f"These numbers are a testament to the universal appeal and exceptional quality of the music. "
                        elif view_count > 0:
                            stats_section += f"With {view_count:,} views and growing, this track continues to attract new listeners and convert casual fans into dedicated supporters every single day. "
                        if like_count >= 1000:
                            stats_section += f"The track has received {like_count/1000:.0f}K likes, reflecting its overwhelmingly positive reception and the strong emotional connection listeners feel with this music.\n\n"
                        stats_section += "These engagement numbers speak volumes about the universal, cross-cultural appeal of this music. "
                        stats_section += "The metrics clearly suggest that listeners aren't just passively clicking play—they're actively staying, deeply enjoying, repeatedly returning, and enthusiastically sharing this music with friends and family. "
                        stats_section += "This kind of genuine, organic listener engagement is increasingly rare in an age dominated by algorithmic playlists, passive background listening, and short attention spans. "
                        stats_section += "When music achieves these numbers through authentic connection rather than marketing manipulation, you know you're witnessing something special."
                        text_parts.append(stats_section)
                    
                    # 7. 장르 & 스타일 분석 (대폭 확장)
                    if tags:
                        tags_section = f"\n\n🏷 Genre Classification & Stylistic Elements: {', '.join(tags[:10])}\n\n"
                        tags_section += "These tags and genre classifications help categorize the track's overall style, mood, and sonic characteristics, making it easier for music enthusiasts and casual listeners alike to discover similar artists and songs they might enjoy. "
                        tags_section += "The genre-blending, boundary-crossing nature of this track beautifully showcases the artist's versatility, musical education, and fearless willingness to experiment with different musical influences and traditions.\n\n"
                        tags_section += "Modern music discovery relies heavily on accurate, nuanced tagging and intelligent categorization by streaming platforms and recommendation algorithms. "
                        tags_section += "The tags associated with this particular track accurately represent its complex sonic qualities while simultaneously hinting at the broader musical traditions and influences it draws from. "
                        tags_section += "For listeners looking to expand their musical horizons, following these genre threads can lead to countless hours of wonderful new discoveries."
                        text_parts.append(tags_section)
                    
                    # 8. 청취 경험 & 추천 (대폭 확장)
                    experience = "\n\n🎧 The Optimal Listening Experience\n\n"
                    experience += "For the absolutely optimal listening experience that does full justice to this track, we strongly recommend using quality headphones or a good speaker system to fully appreciate all the intricate production details, subtle nuances, and sonic layers. "
                    experience += "While the song certainly works and sounds enjoyable on any device, the careful production work truly shines when heard through equipment that can reproduce the full frequency range and dynamic range.\n\n"
                    experience += "This track works wonderfully in various settings and contexts—whether you're relaxing at home after a long day, commuting on public transportation, powering through an intense workout, focusing on creative work, or simply need some excellent background music to enhance your mood. "
                    experience += "Its versatility is one of its many strengths.\n\n"
                    experience += "Many listeners report that this song grows significantly on them with repeated listens, revealing subtle details, hidden layers, and musical nuances that weren't immediately apparent on first hearing. "
                    experience += "There are many layers to unpack and appreciate here, and each listening session can offer new discoveries, fresh perspectives, and deeper emotional connections.\n\n"
                    experience += "The emotional and musical journey of this track is best experienced from start to finish without interruption or distraction. "
                    experience += "While it certainly works great as part of a playlist or shuffled mix, there's something uniquely special and rewarding about giving it your complete, undivided attention for its entire duration and allowing yourself to be fully immersed in the sonic world it creates."
                    text_parts.append(experience)
                    # ===== 개인 리뷰 가져와서 추가 =====
                    personal_reviews = get_mixed_reviews(
                        title=song_title,
                        artist_or_director=artist,
                        is_movie=False,
                        limit=3
                    )
                    
                    if personal_reviews:
                        review_section = "\n\n💬 What People Are Saying (Fan Reviews)\n\n"
                        review_section += "Here's what real fans and music lovers are saying about this track:\n\n"
                        
                        for i, review in enumerate(personal_reviews):
                            source = review.get("source", "Fan")
                            text = review.get("text", "")[:400]
                            subreddit = review.get("subreddit", "")
                            
                            # 텍스트 정리
                            text = re.sub(r'\s+', ' ', text).strip()
                            
                            if subreddit:
                                source_label = f"{source} ({subreddit})"
                            else:
                                source_label = source
                            
                            review_section += f'"{text}..."\n— {source_label}\n\n'
                        
                        review_section += "These authentic fan perspectives show how this music connects with real listeners around the world. "
                        review_section += "It's always fascinating to see the diverse ways people experience and interpret the same piece of music.\n"
                        
                        text_parts.append(review_section)
                    # 기존 text_parts.append(recommendation) 전에 위 코드 삽입
                    
                    # 9. 최종 평가 & 추천 (대폭 확장)
                    recommendation = "\n\n🎯 Final Verdict & Strong Recommendations\n\n"
                    recommendation += f"'{song_title}'"
                    if artist:
                        recommendation += f" by {artist}"
                    recommendation += " is an absolutely essential addition to any serious music lover's playlist, library, and regular rotation. "
                    recommendation += "The exceptional combination of outstanding artistry, top-tier production quality, genuine emotional depth, and memorable musical moments makes this a truly standout track that deserves recognition and repeated listening.\n\n"
                    recommendation += "Whether you're a dedicated, longtime fan who has followed this artist's entire career or a casual listener just discovering them for the first time, this song offers something genuinely special and rewarding. "
                    recommendation += "Don't miss out on this musical gem—add it to your favorites immediately, download it for offline listening, and share it enthusiastically with friends and family who appreciate great music!\n\n"
                    if artist:
                        recommendation += f"If you find yourself enjoying this track as much as we do, we highly recommend taking the time to explore more of {artist}'s discography. "
                        recommendation += f"Each release offers a unique, distinct perspective on their evolving artistic vision while maintaining the consistent quality, creativity, and authenticity that fans have come to love and expect.\n\n"
                    recommendation += "Music has the extraordinary power to move us emotionally, inspire us creatively, comfort us in difficult times, and bring complete strangers together through shared appreciation. "
                    recommendation += "Exceptional tracks like this one remind us exactly why we fell in love with music in the first place and why it continues to be such an important part of our lives."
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
                    
                    # 키워드 자동 추출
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
