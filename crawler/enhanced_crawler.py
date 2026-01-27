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
    
    # ===== 1. 영화 주제 - TMDB (3개, 각각 다른 스타일) =====
    if "movie" in topic_key or "film" in topic_key:
        try:
            from config.my_movies import get_random_movies, get_movie_with_details
            
            movies = get_random_movies(6)  # 6개 가져와서 3개 선택
            
            if movies:
                articles = []
                for i, movie in enumerate(movies[:3]):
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
                    
                    is_korean = bool(re.search(r'[가-힣]', title))
                    
                    # ===== 스타일 인덱스 (각 영화마다 다르게) =====
                    style_idx = i % 3
                    
                    text_parts = []
                    
                    # 1. 인트로 (스타일별로 다르게)
                    if style_idx == 0:
                        intro = f"🎬 {title} ({year})\n\n"
                        intro += f"오늘 리뷰할 영화는 '{title}'야. {year}년 개봉작인데, 진짜 인상 깊었거든. "
                        if is_korean:
                            intro += f"한국 영화의 저력을 보여주는 작품이라고 할 수 있어.\n\n"
                        else:
                            intro += f"해외에서도 엄청 화제였던 작품이야.\n\n"
                        intro += f"처음 봤을 때 '와 이건 뭐지' 싶었어. 시작부터 끝까지 눈을 뗄 수가 없더라고. "
                        intro += f"영화 끝나고도 한동안 여운이 남았어. 그 정도로 임팩트가 강한 영화야."
                        
                    elif style_idx == 1:
                        intro = f"🎬 {title} ({year})\n\n"
                        intro += f"'{title}' 봤어? 아직 안 봤으면 꼭 봐야 해. {year}년 영화인데 지금 봐도 전혀 안 질려. "
                        intro += f"오히려 요즘 나오는 영화들보다 더 재밌을 수도 있어.\n\n"
                        intro += f"솔직히 처음엔 별 기대 없이 봤거든. 근데 보다 보니까 완전 빠져들었어. "
                        intro += f"중간에 화장실도 못 갔어, 그 정도로 몰입감이 장난 아니야."
                        
                    else:
                        intro = f"🎬 {title} ({year})\n\n"
                        intro += f"이번에 소개할 영화 '{title}'는 {year}년작이야. 왜 이제야 봤나 싶을 정도로 좋더라고. "
                        intro += f"주변에서 추천 많이 받았는데 이제야 봤어.\n\n"
                        intro += f"결론부터 말하면, 추천한 사람들한테 감사 인사 해야 할 것 같아. "
                        intro += f"진짜 명작이야. 안 봤으면 큰일 날 뻔했어."
                    
                    text_parts.append(intro)
                    
                    # 2. 장르 분석
                    if genres:
                        if style_idx == 0:
                            genre_text = f"\n\n📂 장르: {genres}\n\n"
                            genre_text += f"{genres} 장르인데, 이 조합이 진짜 잘 어울려. "
                            genre_text += f"보통 이런 장르 영화들 많이 봤잖아? 근데 이건 좀 달라. "
                            genre_text += f"클리셰에서 벗어나면서도 장르의 매력은 제대로 살렸어."
                        elif style_idx == 1:
                            genre_text = f"\n\n📂 장르: {genres}\n\n"
                            genre_text += f"장르가 {genres}거든. 근데 딱 그 장르 느낌만 있는 게 아니라 여러 가지가 섞여있어. "
                            genre_text += f"그래서 더 신선하게 느껴졌어. 예상을 자꾸 빗나가거든."
                        else:
                            genre_text = f"\n\n📂 장르: {genres}\n\n"
                            genre_text += f"{genres} 좋아하면 이거 무조건 봐. 기대 이상일 거야. "
                            genre_text += f"이 장르 영화 많이 봤는데 손에 꼽을 정도로 잘 만들었어."
                        text_parts.append(genre_text)
                    
                    # 3. 줄거리
                    if overview:
                        if style_idx == 0:
                            plot_text = f"\n\n📖 줄거리\n\n{overview}\n\n"
                            plot_text += f"스포 없이 말하면 이 정도야. 더 알고 싶으면 직접 봐! "
                            plot_text += f"근데 진짜 예상 못한 전개가 있어서 미리 알면 재미 반감될 수도 있어."
                        elif style_idx == 1:
                            plot_text = f"\n\n📖 줄거리\n\n{overview}\n\n"
                            plot_text += f"대충 이런 내용인데, 반전이 있어서 더 말 못해. "
                            plot_text += f"궁금하면 직접 봐. 후회 안 할 거야."
                        else:
                            plot_text = f"\n\n📖 줄거리\n\n{overview}\n\n"
                            plot_text += f"여기까지만 말할게. 나머지는 직접 확인해봐. "
                            plot_text += f"스포당하면 진짜 아깝거든."
                        text_parts.append(plot_text)
                    
                    # 4. 감독
                    if director:
                        if style_idx == 0:
                            dir_text = f"\n\n🎥 감독: {director}\n\n"
                            dir_text += f"{director} 감독 작품이야. 이 감독 스타일 좋아하면 이것도 좋아할 거야. "
                            dir_text += f"영상미가 진짜 예술이거든. 한 장면 한 장면이 다 그림 같아."
                        elif style_idx == 1:
                            dir_text = f"\n\n🎥 감독: {director}\n\n"
                            dir_text += f"감독이 {director}인데, 연출력이 진짜 좋아. "
                            dir_text += f"긴장감 조절을 기가 막히게 해. 심장이 쫄깃해지는 순간이 많아."
                        else:
                            dir_text = f"\n\n🎥 감독: {director}\n\n"
                            dir_text += f"{director} 감독 영화 처음 봤는데 완전 팬 됐어. "
                            dir_text += f"다른 작품도 찾아봐야겠어. 이 정도 퀄리티면 다른 것도 기대돼."
                        text_parts.append(dir_text)
                    
                    # 5. 출연진
                    if cast:
                        actors = [a.strip() for a in cast.split(",")]
                        first_actor = actors[0] if actors else ""
                        
                        if style_idx == 0:
                            cast_text = f"\n\n⭐ 출연: {cast}\n\n"
                            cast_text += f"캐스팅이 진짜 좋아. 연기력 하나는 다들 인정이지. "
                            if first_actor:
                                cast_text += f"특히 {first_actor} 연기가 미쳤어. 완전 몰입됐거든."
                        elif style_idx == 1:
                            cast_text = f"\n\n⭐ 출연: {cast}\n\n"
                            cast_text += f"이 배우들 조합 보고 바로 봐야겠다 싶었어. 케미가 미쳤거든. "
                            if first_actor:
                                cast_text += f"{first_actor}는 말할 것도 없고, 조연들도 다 찢었어."
                        else:
                            cast_text = f"\n\n⭐ 출연: {cast}\n\n"
                            cast_text += f"출연진 보면 알겠지만 연기 걱정은 안 해도 돼. 다들 찢었어. "
                            if first_actor:
                                cast_text += f"{first_actor} 팬이면 필수 시청이야. 커리어 최고 연기라고 봐도 돼."
                        text_parts.append(cast_text)
                    
                    # 6. 평점
                    if rating:
                        if style_idx == 0:
                            rate_text = f"\n\n📊 평점: {rating}/10\n\n"
                            rate_text += f"이 정도 점수면 볼 만하지 않아? 나도 비슷하게 줄 것 같아. "
                            if rating >= 8:
                                rate_text += f"8점 이상이면 거의 명작급이거든."
                        elif style_idx == 1:
                            rate_text = f"\n\n📊 평점: {rating}/10\n\n"
                            rate_text += f"평점 {rating}점인데 충분히 그럴 만해. "
                            rate_text += f"개인적으론 더 줘도 된다고 생각해."
                        else:
                            rate_text = f"\n\n📊 평점: {rating}/10\n\n"
                            rate_text += f"{rating}점? 좀 낮게 준 것 같은데. 나는 더 높게 줄 듯. "
                            rate_text += f"취향 타는 영화가 아니라서 대부분 재밌게 볼 거야."
                        text_parts.append(rate_text)
                    
                    # 7. 런타임
                    if runtime:
                        if style_idx == 0:
                            text_parts.append(f"\n\n⏱ 러닝타임: {runtime}\n\n이 정도 길이인데 지루할 틈이 없어. 체감상 더 짧게 느껴져.")
                        elif style_idx == 1:
                            text_parts.append(f"\n\n⏱ 러닝타임: {runtime}\n\n시간 가는 줄 모르고 봤어. 엔딩 크레딧 뜨는데 벌써? 싶더라.")
                        else:
                            text_parts.append(f"\n\n⏱ 러닝타임: {runtime}\n\n길이 보고 좀 걱정했는데 괜한 걱정이었어. 몰입도가 장난 아니거든.")
                    
                    # 8. 예산/흥행
                    if budget > 0 or revenue > 0:
                        box_text = "\n\n💰 흥행\n\n"
                        if budget > 0:
                            box_text += f"제작비 ${budget/1000000:.0f}M인데 "
                        if revenue > 0:
                            box_text += f"전 세계에서 ${revenue/1000000:.0f}M 벌었어. "
                            if budget > 0 and revenue > budget * 2:
                                box_text += f"대박 난 거지. 투자 대비 엄청난 성과야."
                            else:
                                box_text += f"꽤 잘한 편이야."
                        text_parts.append(box_text)
                    
                    # 9. 개인 리뷰 (Reddit/Letterboxd)
                    try:
                        personal_reviews = get_mixed_reviews(
                            title=title_original if title_original else title,
                            artist_or_director=director,
                            is_movie=True,
                            limit=2
                        )
                        
                        if personal_reviews:
                            review_text = "\n\n💬 다른 사람들 반응\n\n"
                            review_text += "해외 팬들은 이렇게 말하더라:\n\n"
                            
                            for review in personal_reviews:
                                source = review.get("source", "")
                                text = review.get("text", "")[:300]
                                text = re.sub(r'\s+', ' ', text).strip()
                                if text:
                                    review_text += f'"{text}..."\n— {source}\n\n'
                            
                            text_parts.append(review_text)
                    except Exception as e:
                        logger.debug(f"Personal reviews fetch failed: {e}")
                    
                    # 10. 트레일러
                    if trailer_url:
                        text_parts.append(f"\n\n🎬 트레일러\n\n궁금하면 예고편 먼저 봐봐: {trailer_url}\n\n")
                    
                    # 11. 최종 평가
                    if style_idx == 0:
                        verdict = f"\n\n🎯 총평\n\n'{title}' 강추야. 시간 나면 꼭 봐봐. 후회 안 할 거야! "
                        verdict += f"주말에 뭐 볼지 고민되면 이거 틀어. 만족할 거야."
                    elif style_idx == 1:
                        verdict = f"\n\n🎯 총평\n\n결론은 무조건 봐. '{title}' 안 보면 손해야. 믿고 봐도 돼! "
                        verdict += f"보고 나서 나한테 고맙다고 할 걸?"
                    else:
                        verdict = f"\n\n🎯 총평\n\n'{title}', 이거 진짜 괜찮아. 기대해도 좋아. "
                        verdict += f"다 보고 나면 주변에 추천하고 싶어질 거야. 나처럼!"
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
    # ===== 2. 음악 주제 - YouTube (3개, 각각 다른 스타일) =====
    if "music" in topic_key or "song" in topic_key:
        logger.info(f"[{topic}] Trying YouTube music fetch...")
        
        try:
            from config.my_music import get_random_tracks, get_track_with_details, get_track_count
            
            total_tracks = get_track_count()
            logger.info(f"[{topic}] Total tracks in playlist: {total_tracks}")
            
            tracks = get_random_tracks(6)  # 6개 가져와서 3개 선택
            logger.info(f"[{topic}] Got {len(tracks)} random tracks")
            
            if tracks:
                articles = []
                for i, track in enumerate(tracks[:3]):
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
                    
                    if not artist and channel:
                        artist = channel.replace(" - Topic", "").strip()
                    
                    # ===== 스타일 인덱스 (각 곡마다 다르게) =====
                    style_idx = i % 3
                    
                    text_parts = []
                    
                    # 1. 인트로 (스타일별로 다르게)
                    if style_idx == 0:
                        intro = f"🎵 {artist} - {song_title}\n\n" if artist else f"🎵 {song_title}\n\n"
                        intro += f"오늘 소개할 곡은 "
                        if artist:
                            intro += f"{artist}의 '{song_title}'야. "
                        else:
                            intro += f"'{song_title}'야. "
                        intro += f"이 곡 진짜 좋거든. 처음 듣자마자 반했어.\n\n"
                        intro += f"요즘 이 노래만 계속 듣고 있어. 질리지가 않아. "
                        intro += f"출퇴근길에도 듣고, 운동할 때도 듣고, 샤워할 때도 듣고..."
                        
                    elif style_idx == 1:
                        intro = f"🎵 {artist} - {song_title}\n\n" if artist else f"🎵 {song_title}\n\n"
                        if artist:
                            intro += f"'{song_title}' 들어봤어? {artist} 노래인데 진짜 명곡이야. "
                        else:
                            intro += f"'{song_title}' 들어봤어? 진짜 명곡이야. "
                        intro += f"안 들어봤으면 지금 당장 들어봐.\n\n"
                        intro += f"처음엔 그냥 그런가 싶었는데, 듣다 보니까 중독돼. "
                        intro += f"후렴구가 머리에서 안 떠나."
                        
                    else:
                        intro = f"🎵 {artist} - {song_title}\n\n" if artist else f"🎵 {song_title}\n\n"
                        intro += f"이번에 추천할 노래는 "
                        if artist:
                            intro += f"{artist}의 '{song_title}'야. "
                        else:
                            intro += f"'{song_title}'야. "
                        intro += f"친구가 추천해줬는데 완전 취향 저격이더라.\n\n"
                        intro += f"요즘 플레이리스트 1번 곡이야. 아침에 일어나면 제일 먼저 틀어."
                    
                    text_parts.append(intro)
                    
                    # 2. 아티스트 소개
                    if artist:
                        if style_idx == 0:
                            artist_text = f"\n\n🎤 아티스트: {artist}\n\n"
                            artist_text += f"{artist} 음악 좋아해? 나는 완전 팬이야. "
                            artist_text += f"이 아티스트 특유의 감성이 있거든. 다른 곡들도 다 좋아."
                        elif style_idx == 1:
                            artist_text = f"\n\n🎤 아티스트: {artist}\n\n"
                            artist_text += f"{artist}는 진짜 실력파야. 노래 하나하나가 다 명곡이거든. "
                            artist_text += f"아직 잘 모르면 이번 기회에 알아가봐."
                        else:
                            artist_text = f"\n\n🎤 아티스트: {artist}\n\n"
                            artist_text += f"{artist} 처음 알게 됐는데 왜 이제야 알았나 싶어. "
                            artist_text += f"다른 곡들도 다 찾아듣는 중이야."
                        text_parts.append(artist_text)
                    
                    # 3. 곡 분석
                    if style_idx == 0:
                        song_text = f"\n\n🎼 곡 분석\n\n"
                        song_text += f"이 곡의 가장 큰 매력은 멜로디야. 한번 들으면 머리에서 안 떠나. "
                        song_text += f"그리고 가사도 좋아. 공감 가는 부분이 많거든.\n\n"
                        song_text += f"프로덕션도 깔끔해. 사운드 하나하나가 다 제자리에 있는 느낌이야."
                    elif style_idx == 1:
                        song_text = f"\n\n🎼 곡 분석\n\n"
                        song_text += f"일단 비트가 좋아. 몸이 저절로 움직여. "
                        song_text += f"보컬도 완전 내 스타일이고.\n\n"
                        song_text += f"이어폰으로 들으면 더 좋아. 디테일이 살거든."
                    else:
                        song_text = f"\n\n🎼 곡 분석\n\n"
                        song_text += f"분위기가 진짜 좋아. 듣고 있으면 기분이 좋아져. "
                        song_text += f"스트레스 받을 때 들으면 힐링 돼.\n\n"
                        song_text += f"특히 후렴구가 킬링파트야. 여기서 소름 돋음."
                    text_parts.append(song_text)
                    
                    # 4. 조회수/좋아요
                    if view_count > 0 or like_count > 0:
                        if style_idx == 0:
                            stats_text = "\n\n📊 인기도\n\n"
                            if view_count >= 1000000:
                                stats_text += f"조회수 {view_count/1000000:.1f}M이야. 이 정도면 대박 난 거지. "
                            elif view_count > 0:
                                stats_text += f"조회수 {view_count:,}인데 점점 늘고 있어. "
                            if like_count >= 1000:
                                stats_text += f"좋아요도 {like_count/1000:.0f}K개. 다들 좋아하는 거 맞지?"
                        elif style_idx == 1:
                            stats_text = "\n\n📊 인기도\n\n"
                            if view_count >= 1000000:
                                stats_text += f"{view_count/1000000:.1f}M 조회수? 괜히 이렇게 된 게 아니야. "
                            elif view_count > 0:
                                stats_text += f"조회수 {view_count:,}. 아직 숨은 명곡인 듯. "
                            stats_text += f"듣고 나면 왜 인기 있는지 알 거야."
                        else:
                            stats_text = "\n\n📊 인기도\n\n"
                            if view_count >= 1000000:
                                stats_text += f"조회수 {view_count/1000000:.1f}M 돌파했어. 역시 명곡은 다르네. "
                            elif view_count > 0:
                                stats_text += f"아직 {view_count:,} 조회수인데 더 뜰 거야. 두고 봐. "
                            stats_text += f"나도 이 숫자에 기여했지 ㅋㅋ"
                        text_parts.append(stats_text)
                    
                    # 5. 장르/태그
                    if tags:
                        if style_idx == 0:
                            tag_text = f"\n\n🏷 장르: {', '.join(tags[:5])}\n\n"
                            tag_text += f"이런 장르 좋아하면 무조건 좋아할 거야. 취향 저격임."
                        elif style_idx == 1:
                            tag_text = f"\n\n🏷 장르: {', '.join(tags[:5])}\n\n"
                            tag_text += f"장르 보면 대충 감 오지? 기대해도 좋아."
                        else:
                            tag_text = f"\n\n🏷 장르: {', '.join(tags[:5])}\n\n"
                            tag_text += f"이 장르 잘 안 듣는데 이건 좋더라. 장르 불문 명곡이야."
                        text_parts.append(tag_text)
                    
                    # 6. 개인 리뷰 (Reddit/RYM)
                    try:
                        personal_reviews = get_mixed_reviews(
                            title=song_title,
                            artist_or_director=artist,
                            is_movie=False,
                            limit=2
                        )
                        
                        if personal_reviews:
                            review_text = "\n\n💬 다른 사람들 반응\n\n"
                            review_text += "해외 팬들 반응 보니까:\n\n"
                            
                            for review in personal_reviews:
                                source = review.get("source", "")
                                subreddit = review.get("subreddit", "")
                                text = review.get("text", "")[:300]
                                text = re.sub(r'\s+', ' ', text).strip()
                                
                                source_label = f"{source} ({subreddit})" if subreddit else source
                                if text:
                                    review_text += f'"{text}..."\n— {source_label}\n\n'
                            
                            text_parts.append(review_text)
                    except Exception as e:
                        logger.debug(f"Personal reviews fetch failed: {e}")
                    
                    # 7. 추천 상황
                    if style_idx == 0:
                        situation = "\n\n🎧 이럴 때 들어봐\n\n"
                        situation += f"출퇴근길에 듣기 좋아. 기분 전환됨. "
                        situation += f"운동할 때도 추천. 텐션 올라가거든."
                    elif style_idx == 1:
                        situation = "\n\n🎧 이럴 때 들어봐\n\n"
                        situation += f"밤에 혼자 있을 때 들으면 분위기 좋아. "
                        situation += f"드라이브할 때도 최고야."
                    else:
                        situation = "\n\n🎧 이럴 때 들어봐\n\n"
                        situation += f"공부하거나 작업할 때 틀어놔봐. 집중 잘 돼. "
                        situation += f"카페에서 들으면 더 좋음."
                    text_parts.append(situation)
                    
                    # 8. 최종 평가
                    if style_idx == 0:
                        verdict = f"\n\n🎯 총평\n\n"
                        if artist:
                            verdict += f"'{song_title}' 강추야. {artist} 팬 아니어도 좋아할 거야. "
                        else:
                            verdict += f"'{song_title}' 강추야. "
                        verdict += f"플레이리스트에 넣어둬. 후회 안 함!"
                    elif style_idx == 1:
                        verdict = f"\n\n🎯 총평\n\n"
                        verdict += f"결론: 무조건 들어. '{song_title}' 안 들으면 손해야. "
                        verdict += f"듣고 나서 나한테 고맙다고 할 걸?"
                    else:
                        verdict = f"\n\n🎯 총평\n\n"
                        verdict += f"'{song_title}', 이거 진짜 좋아. 믿고 들어봐. "
                        verdict += f"주변에도 추천하고 다니는 중 ㅋㅋ"
                    text_parts.append(verdict)
                    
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
