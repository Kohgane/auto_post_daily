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
    
    # ===== 1. 영화 주제 - TMDB (3개, 내용 3배) =====
    if "movie" in topic_key or "film" in topic_key:
        try:
            from config.my_movies import get_random_movies, get_movie_with_details
            
            movies = get_random_movies(6)
            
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
                    tagline = details.get("tagline", "")
                    
                    is_korean = bool(re.search(r'[가-힣]', title))
                    style_idx = i % 3
                    
                    text_parts = []
                    
                    # 1. 인트로 (확장)
                    intro = f"🎬 {title} ({year})\n\n"
                    if style_idx == 0:
                        intro += f"Today we're diving deep into '{title}', a {year} release that has captured the hearts of audiences worldwide. "
                        intro += f"This isn't just another movie - it's an experience that stays with you long after the credits roll.\n\n"
                        intro += f"From the moment the film begins, you can tell this is something special. The atmosphere is perfectly crafted, drawing you into its world within the first few minutes. "
                        intro += f"Every scene is meticulously designed to evoke specific emotions, and the pacing keeps you engaged throughout.\n\n"
                        intro += f"What sets '{title}' apart from other films in its genre is the attention to detail in every aspect of production. "
                        intro += f"The cinematography is stunning, the performances are top-notch, and the story keeps you guessing until the very end."
                    elif style_idx == 1:
                        intro += f"Have you watched '{title}' yet? If not, you're seriously missing out. Released in {year}, this film has become a must-watch for cinema lovers.\n\n"
                        intro += f"I went into this movie with high expectations, and I was not disappointed. In fact, it exceeded everything I had hoped for. "
                        intro += f"The storytelling is masterful, weaving together multiple threads into a cohesive and emotionally resonant narrative.\n\n"
                        intro += f"This is the kind of film that deserves to be experienced on the biggest screen possible with the best sound system you can find. "
                        intro += f"Every technical aspect has been carefully considered to create maximum impact."
                    else:
                        intro += f"Let me introduce you to one of the best films of {year}: '{title}'. "
                        intro += f"I discovered this gem recently and immediately knew I had to share it with you.\n\n"
                        intro += f"What makes this movie so compelling is its ability to balance entertainment with substance. "
                        intro += f"It never talks down to its audience but also doesn't sacrifice accessibility for pretension.\n\n"
                        intro += f"The filmmakers have crafted something that works on multiple levels - it's thrilling, thought-provoking, and emotionally satisfying all at once."
                    text_parts.append(intro)
                    
                    # 2. 태그라인
                    if tagline:
                        text_parts.append(f'\n\n📝 "{tagline}"\n')
                    
                    # 3. 장르 분석 (확장)
                    if genres:
                        genre_text = f"\n\n📂 Genre: {genres}\n\n"
                        if style_idx == 0:
                            genre_text += f"As a {genres} film, '{title}' hits all the right notes while bringing something fresh to the table. "
                            genre_text += f"The genre elements are used skillfully to enhance the story rather than define it.\n\n"
                            genre_text += f"What I appreciate most is how the film respects genre conventions while also subverting expectations at key moments. "
                            genre_text += f"This keeps the viewing experience exciting and unpredictable.\n\n"
                            genre_text += f"Fans of {genres.split(',')[0].strip()} will find plenty to love here, but the film's appeal extends far beyond genre enthusiasts. "
                            genre_text += f"It's accessible to anyone who appreciates good storytelling."
                        elif style_idx == 1:
                            genre_text += f"The {genres} combination might seem unusual at first, but it works beautifully in this film. "
                            genre_text += f"The different genre elements complement each other perfectly, creating something unique.\n\n"
                            genre_text += f"If you're a fan of genre-bending cinema, this is right up your alley. "
                            genre_text += f"The film takes risks with its genre mixing and they all pay off handsomely.\n\n"
                            genre_text += f"Even if you don't typically enjoy {genres.split(',')[0].strip()} movies, give this one a chance. It might change your mind about the genre entirely."
                        else:
                            genre_text += f"Don't let the {genres} label fool you - this film transcends easy categorization. "
                            genre_text += f"Yes, it has all the hallmarks of its genre, but it's so much more than the sum of its parts.\n\n"
                            genre_text += f"The filmmakers understand what makes the {genres.split(',')[0].strip()} genre work, and they've used that knowledge to craft something memorable. "
                            genre_text += f"Every genre element serves the larger story being told.\n\n"
                            genre_text += f"This is the kind of film that will make you appreciate the genre in new ways."
                        text_parts.append(genre_text)
                    
                    # 4. 줄거리 (확장)
                    if overview:
                        plot_text = f"\n\n📖 Synopsis\n\n{overview}\n\n"
                        if style_idx == 0:
                            plot_text += f"The premise might sound familiar on paper, but the execution is anything but ordinary. "
                            plot_text += f"The story unfolds in surprising ways, keeping you engaged from start to finish.\n\n"
                            plot_text += f"Without giving away too much, I can say that the plot has several twists that genuinely caught me off guard. "
                            plot_text += f"But these aren't cheap surprises - they're earned through careful storytelling and character development.\n\n"
                            plot_text += f"The narrative structure is particularly impressive. The way information is revealed keeps you invested in unraveling the mystery alongside the characters."
                        elif style_idx == 1:
                            plot_text += f"I won't spoil anything for you, but trust me when I say this story goes places you won't expect. "
                            plot_text += f"The writers have crafted a narrative that respects your intelligence while still delivering entertainment.\n\n"
                            plot_text += f"What I love about the story is how every element connects. There are no wasted scenes, no unnecessary subplots. "
                            plot_text += f"Everything serves the larger narrative in meaningful ways.\n\n"
                            plot_text += f"By the time you reach the ending, you'll want to watch it again immediately to catch all the details you missed."
                        else:
                            plot_text += f"The story manages to be both original and satisfying, which is rare in today's cinema landscape. "
                            plot_text += f"It doesn't rely on shock value or gimmicks - just solid, honest storytelling.\n\n"
                            plot_text += f"I was genuinely invested in the characters and their journey. The stakes feel real, and the emotional beats land perfectly. "
                            plot_text += f"This is storytelling done right.\n\n"
                            plot_text += f"If you're tired of predictable plots and formulaic narratives, this film is exactly what you need."
                        text_parts.append(plot_text)
                    
                    # 5. 감독 분석 (확장)
                    if director:
                        dir_text = f"\n\n🎥 Director: {director}\n\n"
                        if style_idx == 0:
                            dir_text += f"Under {director}'s direction, every frame feels intentional and meaningful. "
                            dir_text += f"This is a director who understands visual storytelling at its deepest level.\n\n"
                            dir_text += f"The directorial choices throughout the film are consistently excellent. From the camera angles to the editing rhythm, "
                            dir_text += f"everything contributes to the overall impact of the story.\n\n"
                            dir_text += f"{director} has created something that will be studied and discussed for years to come. "
                            dir_text += f"This is filmmaking at its finest.\n\n"
                            dir_text += f"If you've enjoyed {director}'s previous work, this film will not disappoint. "
                            dir_text += f"And if you're new to their filmography, this is an excellent place to start."
                        elif style_idx == 1:
                            dir_text += f"{director} proves once again why they're one of the most talented directors working today. "
                            dir_text += f"The vision and execution are both impeccable.\n\n"
                            dir_text += f"What strikes me most about the direction is the confidence. "
                            dir_text += f"Every creative decision feels bold but also completely right for the story being told.\n\n"
                            dir_text += f"The way {director} handles the more challenging scenes is particularly impressive. "
                            dir_text += f"Nothing feels gratuitous or unnecessary - everything serves the narrative.\n\n"
                            dir_text += f"I'm now committed to watching everything else {director} has made. This level of craft demands attention."
                        else:
                            dir_text += f"I wasn't familiar with {director}'s work before this film, but now I'm a committed fan. "
                            dir_text += f"The direction here is simply outstanding.\n\n"
                            dir_text += f"Every scene is staged perfectly, every transition is smooth, and the overall flow of the film is seamless. "
                            dir_text += f"This is the work of a true artist.\n\n"
                            dir_text += f"{director} understands that great direction is often invisible - it serves the story without drawing attention to itself. "
                            dir_text += f"That subtlety is what elevates this film.\n\n"
                            dir_text += f"I can't wait to see what {director} does next. If it's anything like this, we're in for a treat."
                        text_parts.append(dir_text)
                    
                    # 6. 출연진 (확장)
                    if cast:
                        actors = [a.strip() for a in cast.split(",")]
                        first_actor = actors[0] if actors else ""
                        second_actor = actors[1] if len(actors) > 1 else ""
                        
                        cast_text = f"\n\n⭐ Cast: {cast}\n\n"
                        if style_idx == 0:
                            cast_text += f"The ensemble cast delivers performances that elevate the material to new heights. "
                            cast_text += f"Every actor seems perfectly suited to their role.\n\n"
                            if first_actor:
                                cast_text += f"{first_actor} is absolutely phenomenal in the lead role. "
                                cast_text += f"This is a career-defining performance that showcases incredible range and emotional depth.\n\n"
                            if second_actor:
                                cast_text += f"{second_actor} provides excellent support, bringing nuance and complexity to their character. "
                                cast_text += f"The chemistry between the leads is electric.\n\n"
                            cast_text += f"Even the smaller roles are filled with talented performers who make every scene count. "
                            cast_text += f"There's not a weak link in the entire cast."
                        elif style_idx == 1:
                            cast_text += f"Let's talk about these performances, because they deserve special recognition. "
                            cast_text += f"Every actor brings their A-game to this film.\n\n"
                            if first_actor:
                                cast_text += f"{first_actor} absolutely kills it. I've always been a fan, but this performance took it to another level. "
                                cast_text += f"The emotional range on display is remarkable.\n\n"
                            if second_actor:
                                cast_text += f"And don't sleep on {second_actor} - they nearly steal the show with some unforgettable scenes. "
                                cast_text += f"The supporting cast really elevates the entire production.\n\n"
                            cast_text += f"The casting director deserves major credit. Every choice is perfect."
                        else:
                            cast_text += f"The cast is one of the strongest elements of this film. "
                            cast_text += f"These are actors at the top of their game, fully committed to their roles.\n\n"
                            if first_actor:
                                cast_text += f"I've seen {first_actor} in many films, but this might be my favorite performance. "
                                cast_text += f"There's a vulnerability and authenticity that really resonates.\n\n"
                            if second_actor:
                                cast_text += f"{second_actor} deserves equal praise. Their scenes are some of the most memorable in the film. "
                                cast_text += f"The interplay between the leads is consistently compelling.\n\n"
                            cast_text += f"When the acting is this good, it makes everything else work better too."
                        text_parts.append(cast_text)
                    
                    # 7. 기술적 분석 (새로 추가)
                    tech_text = "\n\n🎞 Technical Excellence\n\n"
                    if style_idx == 0:
                        tech_text += f"The technical aspects of '{title}' are nothing short of impressive. "
                        tech_text += f"From cinematography to sound design, every element has been crafted with care.\n\n"
                        tech_text += f"The visual composition is stunning. Every shot could be framed and hung on a wall. "
                        tech_text += f"The use of color and light adds layers of meaning to the narrative.\n\n"
                        tech_text += f"The sound design deserves special mention. It creates an immersive atmosphere that pulls you deeper into the story. "
                        tech_text += f"When combined with the score, the audio experience is truly exceptional."
                    elif style_idx == 1:
                        tech_text += f"Technically, this film is a masterclass in filmmaking. "
                        tech_text += f"Every department has clearly brought their best work to this project.\n\n"
                        tech_text += f"The cinematography alone is worth the price of admission. "
                        tech_text += f"There are shots in this film that will stick with you for days.\n\n"
                        tech_text += f"And the score! The music enhances every emotional beat perfectly without ever becoming overbearing. "
                        tech_text += f"It's the kind of soundtrack you'll want to listen to on its own."
                    else:
                        tech_text += f"On a technical level, '{title}' excels in every category. "
                        tech_text += f"This is a film made by people who truly understand their craft.\n\n"
                        tech_text += f"The editing is particularly impressive. The rhythm of the film feels organic, "
                        tech_text += f"building tension and releasing it at exactly the right moments.\n\n"
                        tech_text += f"Production design creates a world that feels lived-in and authentic. "
                        tech_text += f"These details might go unnoticed consciously, but they contribute enormously to the overall experience."
                    text_parts.append(tech_text)
                    
                    # 8. 평점
                    if rating:
                        rate_text = f"\n\n📊 Rating: {rating}/10\n\n"
                        if style_idx == 0:
                            rate_text += f"The {rating}/10 rating is well-deserved. This film earns every point through excellent filmmaking. "
                            if rating >= 8:
                                rate_text += f"Scores above 8 are rare for a reason - they represent truly exceptional work.\n\n"
                            rate_text += f"Personally, I might even rate it slightly higher. It's one of those films that stays with you."
                        elif style_idx == 1:
                            rate_text += f"A {rating}/10 seems about right, though I'd argue it deserves even higher. "
                            rate_text += f"This is the kind of film that grows on you with each viewing.\n\n"
                            rate_text += f"Don't let ratings alone guide you though - this is a film that needs to be experienced firsthand."
                        else:
                            rate_text += f"With a {rating}/10 rating, '{title}' stands among the best in its genre. "
                            rate_text += f"The consensus is clear: this is quality filmmaking.\n\n"
                            rate_text += f"I find myself agreeing with the critical response. This is a film that deserves recognition."
                        text_parts.append(rate_text)
                    
                    # 9. 런타임
                    if runtime:
                        text_parts.append(f"\n\n⏱ Runtime: {runtime}\n\nThe pacing is perfect. Despite the runtime, there's never a dull moment. Time flies when you're this engaged.")
                    
                    # 10. 흥행
                    if budget > 0 or revenue > 0:
                        box_text = "\n\n💰 Box Office\n\n"
                        if budget > 0:
                            box_text += f"With a budget of ${budget/1000000:.0f}M, "
                        if revenue > 0:
                            box_text += f"the film earned ${revenue/1000000:.0f}M worldwide. "
                            if budget > 0 and revenue > budget * 2:
                                box_text += f"That's an impressive return that proves quality filmmaking can also be commercially successful."
                        text_parts.append(box_text)
                    
                    # 11. 개인 리뷰
                    try:
                        personal_reviews = get_mixed_reviews(
                            title=title_original if title_original else title,
                            artist_or_director=director,
                            is_movie=True,
                            limit=2
                        )
                        
                        if personal_reviews:
                            review_text = "\n\n💬 What Viewers Are Saying\n\n"
                            for review in personal_reviews:
                                source = review.get("source", "")
                                text = review.get("text", "")[:400]
                                text = re.sub(r'\s+', ' ', text).strip()
                                if text:
                                    review_text += f'"{text}..."\n— {source}\n\n'
                            text_parts.append(review_text)
                    except Exception as e:
                        logger.debug(f"Personal reviews failed: {e}")

                                        # ===== 추가 섹션들 (기존 코드 뒤, verdict 전에 삽입) =====
                    
                    # 11. 영화적 영향력
                    influence_text = "\n\n🌟 Cinematic Impact & Legacy\n\n"
                    if style_idx == 0:
                        influence_text += f"'{title}' represents a significant moment in cinema history. "
                        influence_text += f"The storytelling techniques and visual approaches used here have influenced countless filmmakers since.\n\n"
                        influence_text += f"You can see echoes of this film's influence in many recent releases. "
                        influence_text += f"That's the mark of truly groundbreaking cinema - it shapes the art form itself.\n\n"
                        influence_text += f"Years from now, film students will study this movie as an example of exceptional filmmaking. "
                        influence_text += f"Being able to experience it fresh is a privilege."
                    elif style_idx == 1:
                        influence_text += f"This film is one of those that defines what cinema can achieve. "
                        influence_text += f"It captures something essential about the human experience and puts it on screen.\n\n"
                        influence_text += f"The impact goes beyond just box office numbers or awards. "
                        influence_text += f"It's about how this movie makes people think and feel.\n\n"
                        influence_text += f"Cinema like this becomes part of our cultural conversation. "
                        influence_text += f"That kind of relevance is rare and valuable."
                    else:
                        influence_text += f"Looking at '{title}' in context, it's clear this is an important film. "
                        influence_text += f"It pushes the boundaries of storytelling while remaining deeply engaging.\n\n"
                        influence_text += f"The creative choices made here are bold but never self-indulgent. "
                        influence_text += f"That balance is incredibly difficult to achieve.\n\n"
                        influence_text += f"This is the kind of film that expands what's possible in cinema. "
                        influence_text += f"It opens doors for future filmmakers to explore new territory."
                    text_parts.append(influence_text)
                    
                    # 12. 개인적 연결
                    personal_text = "\n\n💭 Personal Connection\n\n"
                    if style_idx == 0:
                        personal_text += f"There's something deeply personal about how '{title}' connects with viewers. "
                        personal_text += f"The themes it explores are universal yet feel intimate.\n\n"
                        personal_text += f"I've found myself thinking about this film long after the credits rolled. "
                        personal_text += f"Certain scenes stay with you. That's the power of great filmmaking.\n\n"
                        personal_text += f"Whether you're looking for entertainment, emotional catharsis, or food for thought, "
                        personal_text += f"this film delivers. It meets you where you are."
                    elif style_idx == 1:
                        personal_text += f"The first time I watched this movie, I knew it would become important to me. "
                        personal_text += f"Some films just speak to you on a level that's hard to explain.\n\n"
                        personal_text += f"I've recommended it to friends and family, and watching them experience it is almost as good as my first viewing. "
                        personal_text += f"Great films are meant to be shared.\n\n"
                        personal_text += f"This is one of those movies I'll remember exactly how I felt watching it for the first time."
                    else:
                        personal_text += f"Cinema has the power to create lasting memories, and '{title}' has already done that for me. "
                        personal_text += f"It's become associated with specific feelings and reflections.\n\n"
                        personal_text += f"The way this film made me feel is hard to articulate. "
                        personal_text += f"It's thrilling and contemplative at the same time.\n\n"
                        personal_text += f"I suspect it will become one of those films I revisit regularly, "
                        personal_text += f"finding new things to appreciate each time."
                    text_parts.append(personal_text)
                    
                    # 13. 시네마토그래피 상세
                    cinema_text = "\n\n📸 Cinematography Deep Dive\n\n"
                    if style_idx == 0:
                        cinema_text += f"The cinematography in '{title}' deserves special attention. "
                        cinema_text += f"Every frame is composed with purpose and beauty.\n\n"
                        cinema_text += f"The use of light and shadow creates atmosphere that enhances every scene. "
                        cinema_text += f"The camera movements are deliberate, drawing your eye exactly where it needs to be.\n\n"
                        cinema_text += f"There are shots in this film that will stay with you. "
                        cinema_text += f"The visual storytelling is masterful - sometimes a single image conveys more than pages of dialogue could."
                    elif style_idx == 1:
                        cinema_text += f"Let's talk about the visuals, because they're stunning. "
                        cinema_text += f"The cinematographer has created something special here.\n\n"
                        cinema_text += f"The color palette perfectly complements the emotional journey of the story. "
                        cinema_text += f"Warm tones for hope, cool tones for tension - it's all carefully considered.\n\n"
                        cinema_text += f"Some sequences are so beautifully shot they could hang in a gallery. "
                        cinema_text += f"This is visual poetry."
                    else:
                        cinema_text += f"The visual language of '{title}' is sophisticated and effective. "
                        cinema_text += f"Every shot serves the story while also being aesthetically striking.\n\n"
                        cinema_text += f"The composition draws you into scenes and holds your attention. "
                        cinema_text += f"There's a rhythm to the visuals that mirrors the narrative pacing.\n\n"
                        cinema_text += f"If you appreciate cinematography as an art form, this film is a treat."
                    text_parts.append(cinema_text)
                    
                    # 14. 사운드트랙 & 스코어
                    score_text = "\n\n🎵 Soundtrack & Score\n\n"
                    if style_idx == 0:
                        score_text += f"The musical score of '{title}' perfectly complements the visuals. "
                        score_text += f"It enhances emotional moments without ever becoming overbearing.\n\n"
                        score_text += f"There are themes that recur throughout the film, building familiarity and emotional resonance. "
                        score_text += f"The composer understands exactly when to be present and when to step back.\n\n"
                        score_text += f"I've found myself seeking out the soundtrack separately - it's that good."
                    elif style_idx == 1:
                        score_text += f"The music in this film is incredible. "
                        score_text += f"It elevates already strong scenes into unforgettable moments.\n\n"
                        score_text += f"The score creates atmosphere and builds tension expertly. "
                        score_text += f"When a powerful scene is paired with perfect music, the impact multiplies.\n\n"
                        score_text += f"The soundtrack deserves its own appreciation beyond the film."
                    else:
                        score_text += f"Sound design and music play crucial roles in '{title}'. "
                        score_text += f"The audio experience is as carefully crafted as the visuals.\n\n"
                        score_text += f"The score moves between subtle and powerful as the story demands. "
                        score_text += f"It guides your emotional response without manipulating you.\n\n"
                        score_text += f"Good headphones or a quality sound system will enhance your viewing experience significantly."
                    text_parts.append(score_text)
                    
                    # 15. 재시청 가치
                    rewatch_text = "\n\n🔄 Rewatch Value\n\n"
                    if style_idx == 0:
                        rewatch_text += f"'{title}' is absolutely worth watching more than once. "
                        rewatch_text += f"There are details and nuances you'll catch on subsequent viewings.\n\n"
                        rewatch_text += f"The first watch gives you the story. The second watch reveals the craft. "
                        rewatch_text += f"Each viewing offers something new.\n\n"
                        rewatch_text += f"I've already watched it multiple times and I'm not done finding new things to appreciate."
                    elif style_idx == 1:
                        rewatch_text += f"This is definitely a film that rewards repeat viewings. "
                        rewatch_text += f"Knowing how things unfold changes how you see earlier scenes.\n\n"
                        rewatch_text += f"There's foreshadowing and subtle details that only become apparent once you know the full story. "
                        rewatch_text += f"It's a different experience the second time around.\n\n"
                        rewatch_text += f"I plan to watch it again soon with friends who haven't seen it yet."
                    else:
                        rewatch_text += f"'{title}' has high rewatch value - maybe even higher than most films in its genre. "
                        rewatch_text += f"The layers reveal themselves gradually.\n\n"
                        rewatch_text += f"First viewing: entertainment. Second viewing: appreciation. Third viewing: deeper understanding. "
                        rewatch_text += f"That's rare and valuable.\n\n"
                        rewatch_text += f"Add it to your collection - you'll want to revisit it."
                    text_parts.append(rewatch_text)
                    
                    # 16. 추천 대상
                    recommend_text = "\n\n👥 Who Should Watch This\n\n"
                    if style_idx == 0:
                        recommend_text += f"'{title}' will appeal to a wide range of viewers:\n\n"
                        recommend_text += f"• Fans of {genres.split(',')[0].strip() if genres else 'great cinema'} - this is essential viewing\n"
                        recommend_text += f"• Anyone who appreciates strong storytelling\n"
                        recommend_text += f"• Viewers looking for substance with their entertainment\n"
                        recommend_text += f"• Film students and enthusiasts studying the craft\n\n"
                        recommend_text += f"Basically, if you love movies, this one's for you."
                    elif style_idx == 1:
                        recommend_text += f"Who should watch '{title}'? Honestly, most people:\n\n"
                        recommend_text += f"• People who love being emotionally invested in stories\n"
                        recommend_text += f"• Anyone tired of predictable, formulaic films\n"
                        recommend_text += f"• Viewers who want something to think about afterward\n"
                        recommend_text += f"• Those who appreciate beautiful cinematography\n\n"
                        recommend_text += f"If any of these describe you, you'll enjoy this."
                    else:
                        recommend_text += f"'{title}' is perfect for:\n\n"
                        recommend_text += f"• Movie night with friends who appreciate quality\n"
                        recommend_text += f"• Solo viewing when you want to be fully immersed\n"
                        recommend_text += f"• Date night if you both like discussing films afterward\n"
                        recommend_text += f"• Family viewing (depending on content ratings)\n\n"
                        recommend_text += f"It's versatile enough to work in many contexts."
                    text_parts.append(recommend_text)
                    
                    # 이제 verdict 추가
                    
                    # 12. 트레일러
                    if trailer_url:
                        text_parts.append(f"\n\n🎬 Trailer\n\nWatch the trailer here: {trailer_url}")
                    
                    # 13. 최종 평가 (확장)
                    verdict = f"\n\n🎯 Final Verdict\n\n"
                    if style_idx == 0:
                        verdict += f"'{title}' is a must-watch. It's rare to find a film that excels in every department, but this one does. "
                        verdict += f"Whether you're a casual viewer or a dedicated cinephile, there's something here for you.\n\n"
                        verdict += f"I highly recommend watching this as soon as possible. It's the kind of experience that deserves to be shared and discussed. "
                        verdict += f"You won't regret the time spent with this remarkable film."
                    elif style_idx == 1:
                        verdict += f"Bottom line: watch '{title}'. Watch it now. Watch it twice. It's that good.\n\n"
                        verdict += f"This is the kind of film that reminds you why you love movies in the first place. "
                        verdict += f"Don't let it pass you by - add it to your watchlist immediately."
                    else:
                        verdict += f"'{title}' gets my highest recommendation. It's one of those rare films that lives up to the hype and then some.\n\n"
                        verdict += f"If you only watch one film this month, make it this one. You'll thank me later. "
                        verdict += f"Trust me on this - it's worth every minute of your time."
                    text_parts.append(verdict)
                    
                    full_text = "\n".join(text_parts)
                    
                    # 이미지 수집
                    images = []
                    for img in [details.get("poster"), details.get("backdrop"), movie.get("poster"), movie.get("backdrop")]:
                        if img and str(img).startswith("http") and img not in images:
                            images.append(img)
                    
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
            
    # ===== 2. 음악 주제 - YouTube (3개, 내용 3배) =====
    if "music" in topic_key or "song" in topic_key:
        logger.info(f"[{topic}] Trying YouTube music fetch...")
        
        try:
            from config.my_music import get_random_tracks, get_track_with_details, get_track_count
            
            total_tracks = get_track_count()
            logger.info(f"[{topic}] Total tracks in playlist: {total_tracks}")
            
            tracks = get_random_tracks(6)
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
                    published_at = details.get("published_at", "")
                    
                    if not artist and channel:
                        artist = channel.replace(" - Topic", "").strip()
                    
                    style_idx = i % 3
                    text_parts = []
                    
                    # 1. 인트로 (확장)
                    if artist:
                        intro = f"🎵 {artist} - {song_title}\n\n"
                    else:
                        intro = f"🎵 {song_title}\n\n"
                    
                    if style_idx == 0:
                        intro += f"Today we're featuring an incredible track that deserves your attention. "
                        if artist:
                            intro += f"'{song_title}' by {artist} is the kind of song that grabs you from the first note and doesn't let go.\n\n"
                        else:
                            intro += f"'{song_title}' is the kind of song that grabs you from the first note and doesn't let go.\n\n"
                        intro += f"I discovered this track recently and it's been on repeat ever since. "
                        intro += f"There's something magical about the way the melody flows, the way the production builds, and the emotional resonance it creates.\n\n"
                        intro += f"This isn't just background music - it's an experience. Every listen reveals new details, new layers that you might have missed before. "
                        intro += f"It's the kind of song that becomes the soundtrack to important moments in your life."
                    elif style_idx == 1:
                        if artist:
                            intro += f"Have you heard '{song_title}' yet? If not, you're missing out on one of {artist}'s best tracks. "
                        else:
                            intro += f"Have you heard '{song_title}' yet? If not, you're seriously missing out. "
                        intro += f"This song has been getting a lot of attention lately, and for good reason.\n\n"
                        intro += f"From the opening seconds, you know you're in for something special. "
                        intro += f"The production is crisp, the melody is infectious, and the overall vibe is absolutely perfect.\n\n"
                        intro += f"I've played this track more times than I can count, and somehow it never gets old. "
                        intro += f"That's the mark of a truly great song - it stays fresh no matter how many times you hear it."
                    else:
                        intro += f"Let me introduce you to a track that's been absolutely dominating my playlist: "
                        if artist:
                            intro += f"'{song_title}' by {artist}.\n\n"
                        else:
                            intro += f"'{song_title}'.\n\n"
                        intro += f"A friend recommended this to me and I was hooked immediately. "
                        intro += f"You know that feeling when you discover a song that just fits perfectly? That's exactly what happened here.\n\n"
                        intro += f"The more I listen to it, the more I appreciate its craftsmanship. "
                        intro += f"Every element is carefully placed, every sound serves a purpose. This is music made with intention and skill."
                    text_parts.append(intro)
                    
                    # 2. 아티스트 심층 분석 (확장)
                    if artist:
                        artist_text = f"\n\n🎤 Artist: {artist}\n\n"
                        if style_idx == 0:
                            artist_text += f"{artist} has established themselves as a significant force in contemporary music. "
                            artist_text += f"Their unique sound and artistic vision have earned them a dedicated following worldwide.\n\n"
                            artist_text += f"What sets {artist} apart is their ability to blend different influences into something cohesive and fresh. "
                            artist_text += f"You can hear elements of various genres, but the end result is unmistakably their own.\n\n"
                            artist_text += f"Their discography is consistently excellent, with each release showing growth and evolution. "
                            artist_text += f"If you enjoy this track, I highly recommend exploring their other work - you won't be disappointed.\n\n"
                            artist_text += f"Beyond the music itself, {artist} brings a level of authenticity that resonates with listeners. "
                            artist_text += f"In an era of manufactured pop, their genuine artistic vision is refreshing."
                        elif style_idx == 1:
                            artist_text += f"Let's talk about {artist} for a moment, because they deserve recognition. "
                            artist_text += f"This is an artist who truly understands their craft.\n\n"
                            artist_text += f"I've followed {artist}'s career for a while now, and this track represents some of their best work. "
                            artist_text += f"The growth and refinement in their sound is evident - they keep getting better.\n\n"
                            artist_text += f"What I love about {artist} is their consistency. "
                            artist_text += f"You know that when you press play on one of their tracks, you're going to get quality.\n\n"
                            artist_text += f"Their influence on contemporary music is significant, and I expect their impact will only grow."
                        else:
                            artist_text += f"I'll admit, I wasn't familiar with {artist} before hearing this track. "
                            artist_text += f"Now I'm wondering how I went so long without knowing their music.\n\n"
                            artist_text += f"After diving into their catalog, I can say with confidence that this is an artist worth your time. "
                            artist_text += f"The quality is consistent across their releases, and each song offers something unique.\n\n"
                            artist_text += f"{artist} has a distinctive sound that's immediately recognizable. "
                            artist_text += f"That kind of artistic identity is rare and valuable in today's music landscape.\n\n"
                            artist_text += f"I'm now committed to following their career. Artists like this deserve support and attention."
                        text_parts.append(artist_text)
                    
                    # 3. 곡 분석 (확장)
                    song_text = f"\n\n🎼 Track Analysis: {song_title}\n\n"
                    if style_idx == 0:
                        song_text += f"Let's break down what makes '{song_title}' such an exceptional track. "
                        song_text += f"The song structure is perfectly crafted, building tension and releasing it at all the right moments.\n\n"
                        song_text += f"The production quality is top-notch. Every element sits perfectly in the mix - "
                        song_text += f"nothing is fighting for space, everything has its place. This is the work of skilled producers who understand their craft.\n\n"
                        song_text += f"Melodically, the song is instantly memorable without being repetitive. "
                        song_text += f"The hook catches you immediately, but the verses provide enough variation to keep things interesting.\n\n"
                        song_text += f"The arrangement evolves throughout the track, keeping listeners engaged from beginning to end. "
                        song_text += f"There are subtle details that reward repeated listens - you'll notice something new each time."
                    elif style_idx == 1:
                        song_text += f"From a musical standpoint, '{song_title}' hits all the right notes - literally and figuratively. "
                        song_text += f"This is a masterclass in modern song construction.\n\n"
                        song_text += f"The beat immediately grabs your attention. It's got that perfect balance of energy and groove "
                        song_text += f"that makes you want to move while still being smooth enough to just vibe to.\n\n"
                        song_text += f"The vocal performance is exceptional. There's emotion and technique in equal measure, "
                        song_text += f"conveying the feeling of the song while also showcasing impressive skill.\n\n"
                        song_text += f"I especially appreciate the bridge section - it's unexpected but works beautifully, "
                        song_text += f"adding another dimension to an already strong track."
                    else:
                        song_text += f"'{song_title}' demonstrates everything I love about well-crafted music. "
                        song_text += f"It's accessible enough to enjoy casually, but complex enough to reward deeper listening.\n\n"
                        song_text += f"The production choices are interesting without being distracting. "
                        song_text += f"There are layers here that reveal themselves over time, keeping the track fresh.\n\n"
                        song_text += f"The song's pacing is excellent. It knows when to push forward and when to pull back, "
                        song_text += f"creating a dynamic listening experience that never feels monotonous.\n\n"
                        song_text += f"Whether you're analyzing it closely or just letting it wash over you, the track works. "
                        song_text += f"That versatility is the sign of truly great songwriting."
                    text_parts.append(song_text)
                    
                    # 4. 사운드 & 프로덕션 (새로 추가)
                    sound_text = "\n\n🎚 Sound & Production\n\n"
                    if style_idx == 0:
                        sound_text += f"The sonic quality of this track is exceptional. "
                        sound_text += f"Whether you're listening on high-end speakers or basic earbuds, it sounds great.\n\n"
                        sound_text += f"The mix is clean and balanced, with each element occupying its own space. "
                        sound_text += f"The low end is punchy without being overwhelming, and the highs are crisp without harshness.\n\n"
                        sound_text += f"There are some really creative production choices throughout the track. "
                        sound_text += f"Little details and textures add depth without cluttering the overall sound."
                    elif style_idx == 1:
                        sound_text += f"Let's appreciate the production on this track for a moment. "
                        sound_text += f"This is the kind of quality that makes audiophiles happy.\n\n"
                        sound_text += f"Every frequency has been carefully considered. The bass hits hard when it needs to, "
                        sound_text += f"the mids are warm and present, and the highs sparkle without being fatiguing.\n\n"
                        sound_text += f"For the best experience, I recommend listening with good headphones. "
                        sound_text += f"You'll hear subtle details that really enhance the overall experience."
                    else:
                        sound_text += f"The production value on '{song_title}' is immediately evident. "
                        sound_text += f"This is a track that's been crafted with care and expertise.\n\n"
                        sound_text += f"The sound design is creative and modern without feeling gimmicky. "
                        sound_text += f"Everything serves the song rather than existing just to show off.\n\n"
                        sound_text += f"I've listened on multiple systems and it translates well to all of them. "
                        sound_text += f"That consistency is a testament to the quality of the mixing and mastering."
                    text_parts.append(sound_text)
                    
                    # 5. 통계 (확장)
                    if view_count > 0 or like_count > 0:
                        stats_text = "\n\n📊 Popularity & Reception\n\n"
                        if view_count >= 1000000:
                            stats_text += f"With over {view_count/1000000:.1f} million views, this track has clearly resonated with a massive audience. "
                            stats_text += f"Numbers like these don't happen by accident - they reflect genuine quality and appeal.\n\n"
                        elif view_count > 0:
                            stats_text += f"Currently sitting at {view_count:,} views and growing steadily. "
                            stats_text += f"This might still be a hidden gem, but word is spreading.\n\n"
                        if like_count >= 1000:
                            stats_text += f"The track has accumulated {like_count/1000:.0f}K likes, showing strong listener approval. "
                            stats_text += f"That like-to-view ratio is impressive and indicates genuine appreciation.\n\n"
                        stats_text += f"The engagement on this track speaks for itself. "
                        stats_text += f"When people discover it, they tend to love it."
                        text_parts.append(stats_text)
                    
                    # 6. 장르 & 태그 (확장)
                    if tags:
                        tag_text = f"\n\n🏷 Genre & Style: {', '.join(tags[:6])}\n\n"
                        if style_idx == 0:
                            tag_text += f"The genre blend here is particularly effective. "
                            tag_text += f"You can hear various influences, but they're woven together seamlessly.\n\n"
                            tag_text += f"If you're a fan of any of these styles, this track will feel both familiar and fresh. "
                            tag_text += f"It respects genre conventions while also pushing boundaries."
                        elif style_idx == 1:
                            tag_text += f"Don't let genre labels limit your expectations. "
                            tag_text += f"While this track fits these categories, it transcends easy classification.\n\n"
                            tag_text += f"The beauty of this song is how it draws from multiple influences "
                            tag_text += f"to create something that feels genuinely new."
                        else:
                            tag_text += f"These tags give you a sense of what to expect, but the track is more than the sum of its influences. "
                            tag_text += f"It's the kind of song that appeals to listeners across different genre preferences.\n\n"
                            tag_text += f"Even if some of these genres aren't typically your thing, give it a chance. "
                            tag_text += f"Good music transcends genre boundaries."
                        text_parts.append(tag_text)
                    
                    # 7. 청취 경험 (확장)
                    listen_text = "\n\n🎧 Listening Experience\n\n"
                    if style_idx == 0:
                        listen_text += f"This track works in so many contexts. It's perfect for focused listening sessions, "
                        listen_text += f"but it also works great as background music when you need something uplifting.\n\n"
                        listen_text += f"I've found it's especially good for: commuting, working out, creative work, and relaxing at home. "
                        listen_text += f"The versatility is one of its strengths.\n\n"
                        listen_text += f"For the optimal experience, I recommend listening with good headphones at moderate volume. "
                        listen_text += f"This allows you to appreciate all the nuances in the production."
                    elif style_idx == 1:
                        listen_text += f"There's something about this track that improves any moment. "
                        listen_text += f"Morning coffee? Better with this song. Evening drive? Absolutely.\n\n"
                        listen_text += f"I've tested it in various situations and it consistently delivers. "
                        listen_text += f"It's energizing without being aggressive, chill without being boring.\n\n"
                        listen_text += f"Turn it up, put on your best headphones, and really listen. "
                        listen_text += f"You'll discover new favorite moments with each play."
                    else:
                        listen_text += f"I keep coming back to this track in different moods and situations, "
                        listen_text += f"and it always fits perfectly. That adaptability is rare.\n\n"
                        listen_text += f"It's become part of my daily playlist. "
                        listen_text += f"Whether I'm starting the day or winding down, it works.\n\n"
                        listen_text += f"Pro tip: late night listening hits different. "
                        listen_text += f"There's something about the atmosphere that makes it even more impactful."
                    text_parts.append(listen_text)
                    
                    # 8. 개인 리뷰 (Reddit/RYM)
                    try:
                        personal_reviews = get_mixed_reviews(
                            title=song_title,
                            artist_or_director=artist,
                            is_movie=False,
                            limit=2
                        )
                        
                        if personal_reviews:
                            review_text = "\n\n💬 What Listeners Are Saying\n\n"
                            for review in personal_reviews:
                                source = review.get("source", "")
                                subreddit = review.get("subreddit", "")
                                text = review.get("text", "")[:400]
                                text = re.sub(r'\s+', ' ', text).strip()
                                source_label = f"{source} ({subreddit})" if subreddit else source
                                if text:
                                    review_text += f'"{text}..."\n— {source_label}\n\n'
                            text_parts.append(review_text)
                    except Exception as e:
                        logger.debug(f"Personal reviews failed: {e}")
                    
                    # 9. 유사 추천 (새로 추가)
                    similar_text = "\n\n🔀 If You Like This\n\n"
                    if style_idx == 0:
                        similar_text += f"If '{song_title}' resonates with you, you'll probably enjoy exploring similar artists and tracks. "
                        similar_text += f"The genre and style open up a whole world of great music to discover.\n\n"
                        if artist:
                            similar_text += f"Start with more of {artist}'s catalog - there's plenty of quality material to explore."
                    elif style_idx == 1:
                        similar_text += f"Once this track is in your rotation, you'll want more like it. "
                        similar_text += f"The good news is there's a whole scene of artists making similarly excellent music.\n\n"
                        if artist:
                            similar_text += f"Check out {artist}'s other releases first, then branch out from there."
                    else:
                        similar_text += f"This track serves as a great entry point into a broader musical landscape. "
                        similar_text += f"Let it guide you to new artists and sounds.\n\n"
                        if artist:
                            similar_text += f"{artist}'s discography is a treasure trove waiting to be explored."
                    text_parts.append(similar_text)

                    # ===== 추가 섹션들 (기존 코드 뒤, verdict 전에 삽입) =====
                    
                    # 11. 음악적 영향력
                    influence_text = "\n\n🌟 Musical Impact & Legacy\n\n"
                    if style_idx == 0:
                        influence_text += f"'{song_title}' represents more than just a great song - it's a statement about where music is heading. "
                        influence_text += f"The production techniques and songwriting approaches used here are influencing other artists.\n\n"
                        influence_text += f"You can already hear echoes of this track's influence in recent releases from other artists. "
                        influence_text += f"That's the mark of truly innovative music - it shapes the landscape around it.\n\n"
                        influence_text += f"Years from now, we'll look back at tracks like this as defining moments in music history. "
                        influence_text += f"Being able to experience it in real-time is something special."
                    elif style_idx == 1:
                        influence_text += f"This track is one of those that defines a moment in music. "
                        influence_text += f"It captures something in the cultural zeitgeist and puts it into sound.\n\n"
                        influence_text += f"The impact goes beyond just chart positions or streaming numbers. "
                        influence_text += f"It's about how this song makes people feel and the memories it creates.\n\n"
                        influence_text += f"Music like this becomes the soundtrack to people's lives. "
                        influence_text += f"That kind of cultural relevance is rare and valuable."
                    else:
                        influence_text += f"Looking at '{song_title}' in context, it's clear this is an important release. "
                        influence_text += f"It pushes boundaries while remaining accessible.\n\n"
                        influence_text += f"The artistic choices made here are bold but never alienating. "
                        influence_text += f"That balance is incredibly difficult to achieve, and it's done masterfully.\n\n"
                        influence_text += f"This is the kind of track that expands what's possible in music. "
                        influence_text += f"It opens doors for future artists to explore new territory."
                    text_parts.append(influence_text)
                    
                    # 12. 개인적 연결
                    personal_text = "\n\n💭 Personal Connection\n\n"
                    if style_idx == 0:
                        personal_text += f"There's something deeply personal about how '{song_title}' connects with listeners. "
                        personal_text += f"The themes and emotions it explores are universal yet feel intimate.\n\n"
                        personal_text += f"I've found myself returning to this track during different moments in my life, "
                        personal_text += f"and it hits differently each time. That's the beauty of great music - it grows with you.\n\n"
                        personal_text += f"Whether you're celebrating, reflecting, or just need something to lift your spirits, "
                        personal_text += f"this track delivers. It meets you where you are emotionally."
                    elif style_idx == 1:
                        personal_text += f"The first time I heard this song, I knew it would become important to me. "
                        personal_text += f"Some music just speaks to you on a level that's hard to explain.\n\n"
                        personal_text += f"I've shared it with friends and family, and watching them discover it is almost as good as hearing it myself. "
                        personal_text += f"Good music is meant to be shared.\n\n"
                        personal_text += f"This is one of those tracks I'll remember exactly where I was when I first heard it. "
                        personal_text += f"It marks a moment in time."
                    else:
                        personal_text += f"Music has the power to create lasting memories, and '{song_title}' has already done that for me. "
                        personal_text += f"It's become associated with specific moments and feelings.\n\n"
                        personal_text += f"The way this track makes me feel is hard to put into words. "
                        personal_text += f"It's energizing and calming at the same time, if that makes sense.\n\n"
                        personal_text += f"I suspect it will become one of those songs I never skip, no matter how many times it comes up on shuffle. "
                        personal_text += f"It's earned a permanent place in my rotation."
                    text_parts.append(personal_text)
                    
                    # 13. 뮤직비디오 & 비주얼
                    visual_text = "\n\n🎥 Visuals & Music Video\n\n"
                    if style_idx == 0:
                        visual_text += f"The visual presentation of '{song_title}' complements the music perfectly. "
                        visual_text += f"Whether it's the official video or just the album artwork, the aesthetic choices enhance the listening experience.\n\n"
                        visual_text += f"The imagery associated with this track adds another layer to appreciate. "
                        visual_text += f"It's clear that the visual identity was carefully considered as part of the overall artistic vision.\n\n"
                        visual_text += f"If you haven't watched the video yet, I highly recommend it. "
                        visual_text += f"It adds context and depth that enriches the music."
                    elif style_idx == 1:
                        visual_text += f"The visual elements surrounding '{song_title}' are worth discussing. "
                        visual_text += f"The artistic direction perfectly captures the mood and energy of the track.\n\n"
                        visual_text += f"Modern music is a multi-sensory experience, and this release understands that. "
                        visual_text += f"Every visual touchpoint feels intentional and connected to the sound.\n\n"
                        visual_text += f"The attention to aesthetic detail shows a commitment to the complete artistic package."
                    else:
                        visual_text += f"Beyond just the audio, '{song_title}' presents a complete visual experience. "
                        visual_text += f"The imagery and visual identity are extensions of the music itself.\n\n"
                        visual_text += f"This holistic approach to releasing music is becoming more important, "
                        visual_text += f"and it's executed beautifully here.\n\n"
                        visual_text += f"The visuals don't distract from the music - they enhance it."
                    text_parts.append(visual_text)
                    
                    # 14. 라이브 퍼포먼스
                    live_text = "\n\n🎤 Live Performance Potential\n\n"
                    if style_idx == 0:
                        live_text += f"I can only imagine how '{song_title}' translates to a live setting. "
                        live_text += f"The energy of this track would be incredible in a concert environment.\n\n"
                        live_text += f"The song structure lends itself perfectly to live performance, with moments for crowd participation "
                        live_text += f"and sections that would create amazing shared experiences.\n\n"
                        live_text += f"If you ever get the chance to see this performed live, don't miss it."
                    elif style_idx == 1:
                        live_text += f"This is the kind of song that would absolutely kill at a live show. "
                        live_text += f"The dynamics and energy are perfect for connecting with a live audience.\n\n"
                        live_text += f"I'm adding this to my list of tracks I need to experience live someday. "
                        live_text += f"The studio version is great, but live would be transcendent."
                    else:
                        live_text += f"Live music hits different, and '{song_title}' has all the ingredients for an amazing live moment. "
                        live_text += f"The build-ups, the drops, the hooks - all perfect for a live setting.\n\n"
                        live_text += f"Hopefully there will be opportunities to experience this track with a crowd of people who love it as much as I do."
                    text_parts.append(live_text)
                    
                    # 15. 플레이리스트 추천
                    playlist_text = "\n\n📋 Playlist Recommendations\n\n"
                    if style_idx == 0:
                        playlist_text += f"'{song_title}' fits perfectly into so many different playlist contexts. "
                        playlist_text += f"Here are some situations where it shines:\n\n"
                        playlist_text += f"• Morning motivation - start your day with energy\n"
                        playlist_text += f"• Workout sessions - keep your intensity up\n"
                        playlist_text += f"• Creative work - find your flow state\n"
                        playlist_text += f"• Evening wind-down - transition into relaxation\n\n"
                        playlist_text += f"The versatility of this track makes it a playlist essential."
                    elif style_idx == 1:
                        playlist_text += f"I've added '{song_title}' to multiple playlists because it works in so many contexts:\n\n"
                        playlist_text += f"• Commute playlist - makes travel enjoyable\n"
                        playlist_text += f"• Focus playlist - helps concentration\n"
                        playlist_text += f"• Party playlist - brings the energy\n"
                        playlist_text += f"• Chill playlist - surprisingly works here too\n\n"
                        playlist_text += f"That's the sign of a truly great track - it adapts to your mood."
                    else:
                        playlist_text += f"If you're building playlists, '{song_title}' deserves a spot in several:\n\n"
                        playlist_text += f"• Discover weekly alternatives - new music that hits\n"
                        playlist_text += f"• Mood boosters - instant happiness\n"
                        playlist_text += f"• Late night vibes - perfect atmosphere\n"
                        playlist_text += f"• All-time favorites - where it belongs\n\n"
                        playlist_text += f"Trust me, this one earns its place."
                    text_parts.append(playlist_text)
                    
                    # 이제 verdict 추가
                    
                    # 10. 최종 평가 (확장)
                    verdict = f"\n\n🎯 Final Verdict\n\n"
                    if style_idx == 0:
                        verdict += f"'{song_title}' earns my highest recommendation. "
                        verdict += f"It's the kind of track that makes you fall in love with music all over again.\n\n"
                        if artist:
                            verdict += f"Whether you're already a {artist} fan or discovering them for the first time, this song delivers. "
                        verdict += f"Add it to your playlist immediately - you won't regret it.\n\n"
                        verdict += f"This is music that rewards attention and repeated listens. Give it the time it deserves."
                    elif style_idx == 1:
                        verdict += f"Bottom line: '{song_title}' is essential listening. "
                        verdict += f"Don't skip this one - it's too good to miss.\n\n"
                        verdict += f"I've shared this track with friends and the response has been universally positive. "
                        verdict += f"That kind of across-the-board appeal says something about the quality.\n\n"
                        verdict += f"Trust me on this one. Press play and let the music do the rest."
                    else:
                        verdict += f"'{song_title}' gets my full endorsement. "
                        verdict += f"It's one of those rare tracks that lives up to the hype and then exceeds it.\n\n"
                        verdict += f"I find myself recommending it constantly, and no one has been disappointed yet. "
                        verdict += f"It's just that good.\n\n"
                        verdict += f"Do yourself a favor and give it a listen. Your ears will thank you."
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
