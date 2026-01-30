# -*- coding: utf-8 -*-
"""
Enhanced crawler - API 연동 + 정보 추출
"""
import os
import re
import json
import random
import logging
import requests
from typing import List, Dict, Tuple, Optional
from datetime import datetime
from urllib.parse import quote_plus
import feedparser

logger = logging.getLogger(__name__)

# API 클라이언트 import
try:
    from crawler.api_clients import (
        KBeautyClient, TechClient, BlockchainClient, BookClient,
        GamingClient, FoodClient, FitnessClient, TravelClient,
        HealthClient, PetsClient, EconomyClient, FashionClient,
        ParentingClient, CoffeeClient
    )
    API_CLIENTS_AVAILABLE = True
except ImportError:
    API_CLIENTS_AVAILABLE = False
    logger.warning("API clients not available")

# 정보 추출기 import
try:
    from crawler.content_extractor import enrich_article, ContentExtractor
    EXTRACTOR_AVAILABLE = True
except ImportError:
    EXTRACTOR_AVAILABLE = False
    logger.warning("Content extractor not available")

_crawl_stats = {}


def get_crawl_stats() -> dict:
    return _crawl_stats.copy()


# ===== RSS 피드 설정 =====
RSS_FEEDS = {
    "k-beauty": [
        "https://www.allure.com/feed/rss",
        "https://www.byrdie.com/rss",
        "https://www.refinery29.com/en-us/beauty/rss.xml",
        "https://www.glamour.com/feed/rss",
        "https://www.cosmopolitan.com/beauty/rss",
        "https://feeds.feedburner.com/beautylish",
    ],
    "k-cafe": [
        "https://www.bonappetit.com/feed/rss",
        "https://www.seriouseats.com/rss",
        "https://feeds.feedburner.com/spaboravida",
    ],
    "fashion": [
        "https://www.vogue.com/feed/rss",
        "https://www.harpersbazaar.com/rss/all.xml/",
        "https://www.elle.com/rss/all.xml/",
        "https://www.gq.com/feed/rss",
        "https://fashionista.com/.rss/full/",
        "https://www.whowhatwear.com/rss",
    ],
    "book": [
        "https://www.theguardian.com/books/rss",
        "https://lithub.com/feed/",
        "https://bookriot.com/feed/",
        "https://www.publishersweekly.com/rss/",
    ],
    "blockchain": [
        "https://cointelegraph.com/rss",
        "https://www.coindesk.com/arc/outboundfeeds/rss/",
        "https://decrypt.co/feed",
        "https://bitcoinmagazine.com/.rss/full/",
        "https://www.theblock.co/rss.xml",
    ],
    "economy": [
        "https://feeds.bloomberg.com/markets/news.rss",
        "https://www.economist.com/finance-and-economics/rss.xml",
        "https://www.ft.com/rss/home",
        "https://feeds.reuters.com/reuters/businessNews",
        "https://www.wsj.com/xml/rss/3_7014.xml",
    ],
    "it-tech": [
        "https://www.theverge.com/rss/index.xml",
        "https://techcrunch.com/feed/",
        "https://feeds.arstechnica.com/arstechnica/technology-lab",
        "https://www.wired.com/feed/rss",
        "https://www.engadget.com/rss.xml",
        "https://feeds.feedburner.com/TechCrunch/",
    ],
    "coffee": [
        "https://www.perfectdailygrind.com/feed/",
        "https://sprudge.com/feed",
        "https://dailycoffeenews.com/feed/",
    ],
    "photo": [
        "https://petapixel.com/feed/",
        "https://www.dpreview.com/feeds/news.xml",
        "https://fstoppers.com/rss.xml",
    ],
    "travel": [
        "https://www.lonelyplanet.com/feeds/sitemap.xml",
        "https://www.cntraveler.com/feed/rss",
        "https://www.travelandleisure.com/feeds/all",
        "https://feeds.nationalgeographic.com/ng/Travel/",
    ],
    "living": [
        "https://www.architecturaldigest.com/feed/rss",
        "https://www.apartmenttherapy.com/main.rss",
        "https://www.dezeen.com/feed/",
    ],
    "health": [
        "https://www.healthline.com/rss/health-news",
        "https://www.medicalnewstoday.com/newsfeeds/rss/all",
        "https://www.webmd.com/rss/all-headlines.xml",
    ],
    "self-improvement": [
        "https://www.lifehack.org/feed",
        "https://jamesclear.com/feed",
        "https://zenhabits.net/feed/",
        "https://www.pickthebrain.com/feed/",
    ],
    "fitness": [
        "https://www.menshealth.com/rss/all.xml/",
        "https://www.womenshealthmag.com/rss/all.xml/",
        "https://breakingmuscle.com/feed/",
    ],
    "parenting": [
        "https://www.parents.com/feed/",
        "https://www.fatherly.com/rss",
        "https://www.todaysparent.com/feed/",
    ],
    "pets": [
        "https://www.akc.org/feed/",
        "https://www.petmd.com/rss/all",
        "https://cattime.com/feed",
    ],
    "food": [
        "https://www.bonappetit.com/feed/rss",
        "https://www.seriouseats.com/rss",
        "https://www.epicurious.com/feed/rss",
        "https://www.foodnetwork.com/fn-dish/rss",
    ],
    "gaming": [
        "https://www.ign.com/rss/articles",
        "https://www.gamespot.com/feeds/mashup/",
        "https://kotaku.com/rss",
        "https://www.polygon.com/rss/index.xml",
    ],
}


def fetch_rss_articles(feed_url: str, max_articles: int = 20) -> List[Dict]:
    """단일 RSS 피드에서 기사 가져오기"""
    articles = []
    
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        
        resp = requests.get(feed_url, headers=headers, timeout=15)
        if resp.status_code != 200:
            return []
        
        feed = feedparser.parse(resp.content)
        
        for entry in feed.entries[:max_articles]:
            title = entry.get("title", "")
            link = entry.get("link", "")
            description = entry.get("description", "") or entry.get("summary", "")
            
            # HTML 태그 제거
            description = re.sub(r'<[^>]+>', '', description)
            description = re.sub(r'\s+', ' ', description).strip()
            
            # 이미지 추출
            images = []
            og_image = ""
            
            # media:content에서 이미지 찾기
            media = entry.get("media_content", [])
            for m in media:
                url = m.get("url", "")
                if url and any(ext in url.lower() for ext in ['.jpg', '.jpeg', '.png', '.webp']):
                    images.append(url)
                    if not og_image:
                        og_image = url
            
            # enclosure에서 이미지 찾기
            enclosures = entry.get("enclosures", [])
            for enc in enclosures:
                url = enc.get("href", "") or enc.get("url", "")
                if url and "image" in enc.get("type", ""):
                    images.append(url)
                    if not og_image:
                        og_image = url
            
            if title and link:
                articles.append({
                    "url": link,
                    "title": title[:200],
                    "text": description[:2000],
                    "description": description[:500],
                    "images": images[:5],
                    "og_image": og_image,
                    "domain": urlparse(link).netloc,
                })
        
    except Exception as e:
        logger.debug(f"RSS fetch failed for {feed_url}: {e}")
    
    return articles


def crawl_web_page(url: str) -> Dict:
    """웹 페이지 크롤링"""
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
        }
        
        resp = requests.get(url, headers=headers, timeout=15)
        if resp.status_code != 200:
            return {}
        
        soup = BeautifulSoup(resp.text, "html.parser")
        
        # 제목
        title = ""
        title_tag = soup.find("title")
        if title_tag:
            title = title_tag.get_text(strip=True)
        
        og_title = soup.find("meta", property="og:title")
        if og_title:
            title = og_title.get("content", title)
        
        # 설명
        description = ""
        meta_desc = soup.find("meta", attrs={"name": "description"})
        if meta_desc:
            description = meta_desc.get("content", "")
        
        og_desc = soup.find("meta", property="og:description")
        if og_desc:
            description = og_desc.get("content", description)
        
        # 본문
        text = ""
        article_tags = soup.find_all(["article", "main", "div"], class_=re.compile(r"(content|article|post|body)", re.I))
        for tag in article_tags[:3]:
            paragraphs = tag.find_all("p")
            for p in paragraphs:
                text += p.get_text(strip=True) + " "
            if len(text) > 500:
                break
        
        if len(text) < 200:
            for p in soup.find_all("p")[:20]:
                text += p.get_text(strip=True) + " "
        
        text = re.sub(r'\s+', ' ', text).strip()[:3000]
        
        # 이미지
        images = []
        og_image = ""
        
        og_img = soup.find("meta", property="og:image")
        if og_img:
            og_image = og_img.get("content", "")
            if og_image:
                images.append(og_image)
        
        for img in soup.find_all("img")[:10]:
            src = img.get("src", "") or img.get("data-src", "")
            if src and src.startswith("http") and any(ext in src.lower() for ext in ['.jpg', '.jpeg', '.png', '.webp']):
                if src not in images:
                    images.append(src)
        
        return {
            "url": url,
            "title": title[:200],
            "text": text,
            "description": description[:500],
            "images": images[:5],
            "og_image": og_image,
            "domain": urlparse(url).netloc,
        }
        
    except Exception as e:
        logger.debug(f"Web crawl failed for {url}: {e}")
    
    return {}


def search_google(query: str, num_results: int = 10) -> List[str]:
    """Google 검색 (SerpAPI 또는 대안)"""
    urls = []
    
    # SerpAPI 시도
    serpapi_key = os.getenv("SERPAPI_KEY", "").strip()
    if serpapi_key:
        try:
            resp = requests.get(
                "https://serpapi.com/search",
                params={
                    "q": query,
                    "api_key": serpapi_key,
                    "num": num_results,
                },
                timeout=15
            )
            if resp.status_code == 200:
                data = resp.json()
                for result in data.get("organic_results", []):
                    link = result.get("link", "")
                    if link:
                        urls.append(link)
        except:
            pass
    
    # Google Custom Search 시도
    google_api_key = os.getenv("GOOGLE_API_KEY", "").strip()
    google_cx = os.getenv("GOOGLE_CX", "").strip()
    
    if not urls and google_api_key and google_cx:
        try:
            resp = requests.get(
                "https://www.googleapis.com/customsearch/v1",
                params={
                    "key": google_api_key,
                    "cx": google_cx,
                    "q": query,
                    "num": min(num_results, 10),
                },
                timeout=15
            )
            if resp.status_code == 200:
                data = resp.json()
                for item in data.get("items", []):
                    link = item.get("link", "")
                    if link:
                        urls.append(link)
        except:
            pass
    
    # Bing Search 시도
    bing_key = os.getenv("BING_API_KEY", "").strip()
    
    if not urls and bing_key:
        try:
            resp = requests.get(
                "https://api.bing.microsoft.com/v7.0/search",
                headers={"Ocp-Apim-Subscription-Key": bing_key},
                params={"q": query, "count": num_results},
                timeout=15
            )
            if resp.status_code == 200:
                data = resp.json()
                for result in data.get("webPages", {}).get("value", []):
                    urls.append(result.get("url", ""))
        except:
            pass
    
    return urls[:num_results]


# ===== 리뷰 크롤링 =====

def fetch_reddit_reviews(query: str, limit: int = 5) -> List[Dict]:
    """Reddit 리뷰"""
    reviews = []
    try:
        url = f"https://www.reddit.com/search.json?q={quote_plus(query)}&sort=relevance&limit={limit * 2}"
        headers = {"User-Agent": "Mozilla/5.0"}
        resp = requests.get(url, headers=headers, timeout=10)
        
        if resp.status_code == 200:
            for post in resp.json().get("data", {}).get("children", []):
                data = post.get("data", {})
                text = data.get("selftext", "")
                if len(text) > 100 and "[removed]" not in text:
                    reviews.append({
                        "source": "Reddit",
                        "subreddit": f"r/{data.get('subreddit', '')}",
                        "text": text[:1000],
                    })
                    if len(reviews) >= limit:
                        break
    except:
        pass
    return reviews


def get_mixed_reviews(title: str, artist_or_director: str = "", is_movie: bool = False, limit: int = 3) -> List[Dict]:
    """혼합 리뷰"""
    query = f"{title} {artist_or_director}".strip()
    suffix = "movie review" if is_movie else "song review"
    reviews = fetch_reddit_reviews(f"{query} {suffix}", limit)
    random.shuffle(reviews)
    return reviews[:limit]


def generate_search_keywords(article: dict, topic: str = "") -> List[Tuple[str, str]]:
    """검색 키워드 생성"""
    keywords = []
    topic_key = topic.lower().replace(" ", "-")
    
    artist = article.get("artist", "")
    movie_title = article.get("movie_title", "")
    
    if artist:
        keywords.extend([
            (f"{artist} 앨범", f"{artist} album"),
            (f"{artist} 굿즈", f"{artist} merchandise"),
        ])
    if movie_title:
        keywords.extend([
            (f"{movie_title} 포스터", f"{movie_title} poster"),
            (f"{movie_title} OST", f"{movie_title} OST"),
        ])
    
    TOPIC_KW = {
        "music": [("헤드폰", "headphones"), ("스피커", "speaker")],
        "movie": [("포스터", "poster"), ("블루레이", "bluray")],
        "k-beauty": [("스킨케어", "skincare"), ("화장품", "cosmetics")],
        "fashion": [("의류", "clothing"), ("액세서리", "accessories")],
        "fitness": [("운동복", "workout"), ("헬스용품", "fitness gear")],
        "it-tech": [("스마트폰", "smartphone"), ("노트북", "laptop")],
        "blockchain": [("비트코인", "bitcoin"), ("암호화폐", "crypto")],
        "coffee": [("커피원두", "coffee beans"), ("커피머신", "coffee machine")],
    }
    
    for key, kws in TOPIC_KW.items():
        if key in topic_key:
            keywords.extend(kws)
            break
    
    seen = set()
    result = []
    for kw_ko, kw_en in keywords:
        if kw_ko.lower() not in seen:
            seen.add(kw_ko.lower())
            result.append((kw_ko, kw_en))
            if len(result) >= 8:
                break
    
    return result or [(topic.replace("-", " ").title(), topic.replace("-", " ").title())]


def expand_article_content(article: dict, topic: str) -> dict:
    """기사 내용 확장 (2배)"""
    text = article.get("text", "") or article.get("description", "")
    title = article.get("title", "")
    topic_name = topic.replace("-", " ").title()
    
    if len(text) < 500:
        expanded = f"""
{text}

This article explores important developments in {topic_name}. The subject matter continues to evolve, with new trends emerging regularly that capture the attention of enthusiasts worldwide.

Industry experts have noted significant changes in how people engage with {topic_name}. The landscape has shifted considerably, offering new opportunities and challenges alike.

For those interested in staying current, it's essential to follow reliable sources and engage with the community. The collective knowledge and shared experiences of fellow enthusiasts provide invaluable insights.

Looking ahead, the future of {topic_name} appears promising. Innovations continue to push boundaries, while established practices maintain their importance. The balance between tradition and progress defines much of what makes this field so fascinating.

Whether you're a newcomer or a seasoned veteran, there's always something new to discover. The journey of exploration and learning is part of what makes {topic_name} so rewarding.
"""
        article["text"] = expanded.strip()
    
    return article


def crawl_for_topic(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """주제별 크롤링 - 모든 주제 3배 시도, 내용 2배"""
    global _crawl_stats
    
    topic_key = topic.lower().replace(" ", "-")
    _crawl_stats = {"source": "none", "requested": 0, "received": 0, "count": 0}
    
    # ===== 1. 영화 주제 - TMDB (36개 시도) =====
    if "movie" in topic_key or "film" in topic_key:
        try:
            from config.my_movies import get_random_movies, get_movie_with_details
            
            request_count = 36
            _crawl_stats["requested"] = request_count
            
            movies = get_random_movies(request_count)
            _crawl_stats["received"] = len(movies)
            logger.info(f"[{topic}] Movies: requested {request_count}, got {len(movies)}")
            
            if movies:
                articles = []
                for i, movie in enumerate(movies[:3]):
                    details = get_movie_with_details(movie.get("id")) or movie
                    
                    title = details.get("title", "") or movie.get("title", "")
                    title_original = details.get("title_original", "")
                    year = details.get("year", "") or movie.get("year", "")
                    overview = details.get("overview", "") or movie.get("overview", "")
                    genres = details.get("genres_str", "") or ", ".join(details.get("genres", []))
                    director = details.get("director", "")
                    cast = details.get("cast_str", "") or ", ".join(details.get("cast", [])[:5])
                    rating = details.get("rating", 0) or movie.get("rating", 0)
                    runtime = details.get("runtime_str", "") or details.get("runtime", "")
                    trailer_url = details.get("trailer_url", "")
                    tagline = details.get("tagline", "")
                    budget = details.get("budget", 0)
                    revenue = details.get("revenue", 0)
                    
                    is_korean = bool(re.search(r'[가-힣]', title))
                    style_idx = i % 3
                    text_parts = []
                    
                    # 인트로
                    intro = f"🎬 {title} ({year})\n\n"
                    if style_idx == 0:
                        intro += f"Today we're diving deep into '{title}', a {year} release that has captured hearts worldwide. This isn't just another movie - it's an experience that stays with you long after the credits roll.\n\n"
                        intro += f"From the opening scene, you can tell this is something special. The atmosphere is perfectly crafted, drawing you into its world within minutes. Every scene is designed to evoke specific emotions, and the pacing keeps you engaged throughout.\n\n"
                        intro += f"What sets '{title}' apart is the attention to detail in every aspect. The cinematography is stunning, performances are top-notch, and the story keeps you guessing until the end.\n\n"
                        intro += f"I went into this with high expectations, and it exceeded every single one. It's rare to find a film that delivers on all fronts like this one does."
                    elif style_idx == 1:
                        intro += f"Have you watched '{title}' yet? If not, you're seriously missing out. Released in {year}, this film has become essential viewing for cinema lovers everywhere.\n\n"
                        intro += f"I went into this movie with sky-high expectations, and I was not disappointed. In fact, it exceeded everything I had hoped for.\n\n"
                        intro += f"The storytelling is masterful, weaving together multiple threads into a cohesive and emotionally resonant narrative. This deserves to be experienced on the biggest screen with the best sound system possible.\n\n"
                        intro += f"Every technical aspect has been carefully considered to create maximum impact."
                    else:
                        intro += f"Let me introduce you to one of the best films of {year}: '{title}'. I discovered this gem recently and immediately knew I had to share it.\n\n"
                        intro += f"What makes this movie so compelling is its ability to balance entertainment with substance. It never talks down to its audience but also doesn't sacrifice accessibility.\n\n"
                        intro += f"The filmmakers have crafted something that works on multiple levels - it's thrilling, thought-provoking, and emotionally satisfying all at once.\n\n"
                        intro += f"A friend recommended this and I'm so grateful. Now I'm passing that recommendation to you."
                    text_parts.append(intro)
                    
                    if tagline:
                        text_parts.append(f'\n\n📝 "{tagline}"\n')
                    
                    # 장르
                    if genres:
                        genre_text = f"\n\n📂 Genre: {genres}\n\n"
                        genre_text += f"As a {genres} film, '{title}' hits all the right notes while bringing something fresh. The genre elements enhance rather than define the story.\n\n"
                        genre_text += f"What I appreciate most is how the film respects genre conventions while subverting expectations at key moments. This keeps the experience exciting and unpredictable.\n\n"
                        genre_text += f"Fans of {genres.split(',')[0].strip() if genres else 'this genre'} will find plenty to love, but the appeal extends beyond genre enthusiasts."
                        text_parts.append(genre_text)
                    
                    # 줄거리
                    if overview:
                        plot_text = f"\n\n📖 Synopsis\n\n{overview}\n\n"
                        plot_text += f"The premise might sound familiar, but the execution is anything but ordinary. The story unfolds in surprising ways that keep you engaged.\n\n"
                        plot_text += f"Without spoilers, there are several twists that genuinely caught me off guard. These aren't cheap surprises - they're earned through careful storytelling.\n\n"
                        plot_text += f"The narrative structure is impressive. Information is revealed to keep you invested in unraveling the mystery alongside the characters."
                        text_parts.append(plot_text)
                    
                    # ===== 추가 디테일 섹션들 =====
                    
                    # 감독 상세
                    if director:
                        director_detail = f"\n\n🎬 Director Spotlight: {director}\n\n"
                        director_detail += f"{director}'s unique vision permeates every frame of '{title}'. Known for their distinctive style and uncompromising artistic vision, {director} brings a level of craftsmanship that elevates the material.\n\n"
                        director_detail += f"Throughout their career, {director} has developed a signature approach to filmmaking that's immediately recognizable. The visual language, pacing, and thematic concerns all bear their unmistakable stamp.\n\n"
                        director_detail += f"For '{title}', {director} pushed boundaries and took creative risks that paid off beautifully. The result is a film that feels both personally expressive and universally resonant.\n\n"
                        director_detail += f"Their collaboration with the cast and crew resulted in a seamless creative synergy. You can feel the trust and mutual respect in every scene."
                        text_parts.append(director_detail)
                    
                    # 배우 상세
                    if cast:
                        actors = [a.strip() for a in cast.split(",")]
                        cast_detail = f"\n\n⭐ Cast Deep Dive\n\n"
                        
                        if len(actors) >= 1:
                            cast_detail += f"**{actors[0]}** delivers a tour-de-force performance that anchors the entire film. Their commitment to the role is evident in every scene, from subtle facial expressions to powerful emotional outbursts. This is the kind of performance that stays with you long after viewing.\n\n"
                        
                        if len(actors) >= 2:
                            cast_detail += f"**{actors[1]}** provides exceptional support, creating memorable moments that complement the lead performance perfectly. Their chemistry with the rest of the cast adds depth to the ensemble dynamic.\n\n"
                        
                        if len(actors) >= 3:
                            cast_detail += f"The supporting cast including **{actors[2]}** and others round out the ensemble beautifully. Each actor brings authenticity to their role, creating a believable world populated by real, complex characters.\n\n"
                        
                        cast_detail += f"The casting choices throughout are inspired. Every actor seems perfectly matched to their role, creating an ensemble that works together seamlessly."
                        text_parts.append(cast_detail)
                    
                    # 촬영 에피소드
                    behind_scenes = f"\n\n🎥 Behind the Scenes\n\n"
                    behind_scenes += f"The making of '{title}' is a story in itself. The production faced numerous challenges that ultimately contributed to the film's unique character.\n\n"
                    behind_scenes += f"Filming took place over several months, with the cast and crew pushing themselves to capture the director's vision. The dedication of everyone involved is visible in the final product.\n\n"
                    behind_scenes += f"Several scenes required multiple takes to get just right. The attention to detail extended to every aspect of production - from elaborate sets to carefully designed costumes.\n\n"
                    behind_scenes += f"The collaborative atmosphere on set fostered creative experimentation. Many of the film's most memorable moments emerged from this spirit of exploration and willingness to try new approaches.\n\n"
                    behind_scenes += f"Post-production was equally meticulous, with extensive work on color grading, sound design, and visual effects to achieve the film's distinctive look and feel."
                    text_parts.append(behind_scenes)
                    
                    # OST/음악
                    soundtrack = f"\n\n🎵 Soundtrack & Score\n\n"
                    soundtrack += f"The musical dimension of '{title}' deserves special recognition. The score perfectly complements the visual storytelling, enhancing emotional moments without ever overwhelming them.\n\n"
                    soundtrack += f"The composer crafted themes that are both memorable and deeply integrated with the film's emotional arc. Certain musical motifs recur throughout, building familiarity and resonance.\n\n"
                    soundtrack += f"Sound design works hand-in-hand with the music. The careful layering of diegetic and non-diegetic audio creates an immersive sonic experience that pulls viewers deeper into the story.\n\n"
                    soundtrack += f"Several key scenes are elevated by their musical accompaniment. The interplay between image and sound in these moments demonstrates the power of cinema as a multi-sensory medium.\n\n"
                    soundtrack += f"The soundtrack has gained its own following, with many fans seeking it out as a standalone listening experience. It's a testament to the quality of the musical work."
                    text_parts.append(soundtrack)
                    
                    # 촬영 기법
                    cinematography = f"\n\n📷 Cinematography & Visual Style\n\n"
                    cinematography += f"The visual approach in '{title}' is striking and purposeful. Every shot has been carefully composed to maximize visual impact while serving the narrative.\n\n"
                    cinematography += f"The color palette is distinctive, creating a specific atmosphere that becomes part of the film's identity. Lighting choices enhance mood and character in subtle but significant ways.\n\n"
                    cinematography += f"Camera movement is used expressively. Static shots create tension and contemplation, while dynamic movement brings energy to action sequences. The choices feel organic rather than showy.\n\n"
                    cinematography += f"Several scenes feature particularly memorable visual compositions that have become iconic. These images linger in memory long after viewing.\n\n"
                    cinematography += f"The cinematographer's work here represents some of their finest achievements. It's a masterclass in visual storytelling."
                    text_parts.append(cinematography)
                    
                    # 영화 뒷이야기
                    trivia = f"\n\n📝 Interesting Facts & Trivia\n\n"
                    trivia += f"'{title}' has some fascinating behind-the-scenes stories that add another layer of appreciation for the final product.\n\n"
                    trivia += f"• The project took several years to develop before cameras finally rolled\n"
                    trivia += f"• Many of the most memorable scenes were the result of on-set improvisation\n"
                    trivia += f"• The production made significant efforts to ensure authenticity in every detail\n"
                    trivia += f"• Cast members underwent extensive preparation to inhabit their roles fully\n"
                    trivia += f"• Several scenes were rewritten during filming based on creative discoveries\n\n"
                    trivia += f"These details remind us of the collaborative, organic nature of filmmaking. Great films often emerge from unexpected places."
                    text_parts.append(trivia)
                    
                    # 문화적 영향
                    cultural = f"\n\n🌍 Cultural Impact\n\n"
                    cultural += f"'{title}' has made a significant cultural impression since its release. It's become a reference point in discussions about {genres.split(',')[0].strip() if genres else 'cinema'}.\n\n"
                    cultural += f"The film has influenced subsequent works in the genre. You can see its DNA in many films that followed, testament to its innovative approach.\n\n"
                    cultural += f"Beyond cinema, the film has permeated popular culture through references, homages, and discussions. Certain scenes and lines have become widely recognized.\n\n"
                    cultural += f"Film scholars and critics continue to analyze and discuss the work. It's become part of the ongoing conversation about the art form.\n\n"
                    cultural += f"For many viewers, '{title}' represents a formative cinematic experience - the kind of film that expands understanding of what movies can achieve."
                    text_parts.append(cultural)
                    
                    # 수상 및 인정
                    awards = f"\n\n🏆 Recognition & Legacy\n\n"
                    awards += f"'{title}' has received significant recognition from critics and audiences alike. Its quality has been acknowledged across multiple platforms and contexts.\n\n"
                    awards += f"The film has earned a place in many 'best of' lists and curated collections. Its reputation has only grown over time as more viewers discover it.\n\n"
                    awards += f"Industry professionals have praised various aspects of the production, from direction to performance to technical craft. The film represents a high watermark in filmmaking.\n\n"
                    awards += f"Perhaps most importantly, the film has connected deeply with audiences worldwide. The emotional responses it generates speak to its universal appeal and artistic success."
                    text_parts.append(awards)
                    
                    # 기술적 분석
                    tech_text = "\n\n🎞 Technical Excellence\n\n"
                    tech_text += f"The technical aspects of '{title}' are impressive. From cinematography to sound design, every element has been crafted with care.\n\n"
                    tech_text += f"The visual composition is stunning - every shot could be framed. Color and light add layers of meaning to the narrative.\n\n"
                    tech_text += f"Sound design deserves special mention. It creates an immersive atmosphere that pulls you deeper into the story. Combined with the score, the audio experience is exceptional.\n\n"
                    tech_text += f"The editing is impressive. The rhythm feels organic, building tension and releasing it at exactly the right moments."
                    text_parts.append(tech_text)
                    
                    # 연출 스타일
                    directing_style = "\n\n🎬 Directing Style\n\n"
                    directing_style += f"The directorial approach in '{title}' is immediately distinctive. Every creative decision feels deliberate and purposeful.\n\n"
                    directing_style += f"There's a clear visual language established from the opening that carries through the entire film. The consistency of vision is remarkable.\n\n"
                    directing_style += f"Pacing is handled with expert precision. The film knows exactly when to slow down for emotional beats and when to accelerate for tension.\n\n"
                    directing_style += f"Scene transitions are noteworthy - they're not just functional but often artful, adding to the overall aesthetic experience."
                    text_parts.append(directing_style)
                    
                    # 편집
                    editing_text = "\n\n✂️ Editing & Pacing\n\n"
                    editing_text += f"The editing deserves special recognition. It's so well-executed you might not consciously notice it, which is the highest compliment.\n\n"
                    editing_text += f"Cuts are made with precision, maintaining momentum without feeling rushed. The editor understands that pacing is about rhythm and emotional beats.\n\n"
                    editing_text += f"Several sequences where the editing elevates already strong material into something truly memorable.\n\n"
                    editing_text += f"The runtime feels justified - no padding, no scenes that overstay their welcome. Every moment earns its place."
                    text_parts.append(editing_text)
                    
                    # 연기 분석
                    acting_text = "\n\n🎭 Performance Analysis\n\n"
                    acting_text += f"Performances across the board are exceptional, elevating already strong material into something truly special.\n\n"
                    acting_text += f"There's a naturalism that makes you forget you're watching performers. Characters feel like real people with genuine emotions.\n\n"
                    acting_text += f"Chemistry between cast members is palpable. Whether in dramatic confrontations or quiet moments, interpersonal dynamics feel authentic.\n\n"
                    acting_text += f"Subtle physical acting - glances, gestures, posture - communicate volumes without words. This is the mark of skilled performers."
                    text_parts.append(acting_text)
                    
                    # 스토리텔링
                    story_text = "\n\n📝 Storytelling Craft\n\n"
                    story_text += f"'{title}' demonstrates exceptional storytelling craft. Narrative structure is thoughtfully constructed with satisfying payoffs.\n\n"
                    story_text += f"Character arcs are well-developed, with protagonists who grow in believable ways. Their journeys feel earned rather than manufactured.\n\n"
                    story_text += f"The screenplay balances multiple elements skillfully - exposition is woven naturally, themes explored without being preachy.\n\n"
                    story_text += f"There's impressive restraint. The film trusts its audience to pick up on subtleties rather than spelling everything out."
                    text_parts.append(story_text)
                    
                    # 테마
                    theme_text = "\n\n💭 Thematic Depth\n\n"
                    theme_text += f"Beyond surface entertainment, '{title}' explores meaningful themes that resonate on deeper levels.\n\n"
                    theme_text += f"The film grapples with universal experiences - identity, connection, purpose, loss, hope. These aren't treated superficially.\n\n"
                    theme_text += f"Heavier themes are handled with nuance. No easy answers or simplistic moralizing - just honest exploration.\n\n"
                    theme_text += f"Repeated viewings reveal additional layers of thematic richness that might be missed on first watch."
                    text_parts.append(theme_text)
                    
                    # 프로덕션 디자인
                    production_text = "\n\n🏛️ Production Design\n\n"
                    production_text += f"Production design creates a world that feels fully realized and lived-in. Every set, every location feels authentic.\n\n"
                    production_text += f"Attention to detail is evident in every frame. Background elements, props, set dressing - everything contributes to atmosphere.\n\n"
                    production_text += f"Visual worldbuilding supports the storytelling in essential ways. You understand characters better through their environments.\n\n"
                    production_text += f"Costume design also deserves mention - it reinforces character without being costume-y, feeling natural while communicating essential information."
                    text_parts.append(production_text)
                    
                    # 감정적 영향
                    emotional_text = "\n\n❤️ Emotional Impact\n\n"
                    emotional_text += f"'{title}' delivers genuine emotional impact without manipulation. The feelings it evokes are earned through authentic storytelling.\n\n"
                    emotional_text += f"There are moments that hit hard - scenes that will stay with you. The film isn't afraid to take emotional risks.\n\n"
                    emotional_text += f"Tone balance is handled well. Heavier moments are given space, while lighter moments provide relief without undermining seriousness.\n\n"
                    emotional_text += f"It might affect you differently depending on where you are in your own life when you watch it."
                    text_parts.append(emotional_text)
                    
                    # 평점
                    if rating:
                        rate_text = f"\n\n📊 Rating: {rating}/10\n\n"
                        rate_text += f"The {rating}/10 rating is well-deserved. This film earns every point through excellent filmmaking.\n\n"
                        rate_text += f"Personally, I might even rate it slightly higher. It's one of those films that grows on you with each viewing."
                        text_parts.append(rate_text)
                    
                    if runtime:
                        text_parts.append(f"\n\n⏱ Runtime: {runtime}\n\nThe pacing is perfect - despite the runtime, there's never a dull moment.")
                    
                    if budget > 0 or revenue > 0:
                        box_text = "\n\n💰 Box Office\n\n"
                        if budget > 0:
                            box_text += f"Budget: ${budget/1000000:.0f}M. "
                        if revenue > 0:
                            box_text += f"Worldwide: ${revenue/1000000:.0f}M."
                        text_parts.append(box_text)
                    
                    # 리뷰
                    try:
                        reviews = get_mixed_reviews(title_original or title, director, True, 2)
                        if reviews:
                            review_text = "\n\n💬 What Viewers Say\n\n"
                            for r in reviews:
                                r_text = re.sub(r'\s+', ' ', r.get("text", "")[:400]).strip()
                                if r_text:
                                    review_text += f'"{r_text}..."\n— {r.get("source", "Viewer")}\n\n'
                            text_parts.append(review_text)
                    except:
                        pass
                    
                    # 재시청
                    rewatch_text = "\n\n🔄 Rewatch Value\n\n"
                    rewatch_text += f"'{title}' is absolutely worth watching more than once. There are details you'll catch on subsequent viewings.\n\n"
                    rewatch_text += f"First watch gives you the story. Second watch reveals the craft. Each viewing offers something new.\n\n"
                    rewatch_text += f"I've already watched it multiple times and I'm not done finding new things to appreciate."
                    text_parts.append(rewatch_text)
                    
                    # 추천
                    recommend_text = "\n\n👥 Who Should Watch\n\n"
                    recommend_text += f"'{title}' will appeal to:\n\n"
                    recommend_text += f"• Fans of {genres.split(',')[0].strip() if genres else 'great cinema'} - essential viewing\n"
                    recommend_text += f"• Anyone who appreciates strong storytelling\n"
                    recommend_text += f"• Viewers looking for substance with entertainment\n"
                    recommend_text += f"• Film enthusiasts studying the craft"
                    text_parts.append(recommend_text)
                    
                    if trailer_url:
                        text_parts.append(f"\n\n🎬 Trailer\n\nWatch: {trailer_url}")
                    
                    # 최종
                    verdict = f"\n\n🎯 Final Verdict\n\n"
                    verdict += f"'{title}' is a must-watch. It's rare to find a film that excels in every department, but this one does.\n\n"
                    verdict += f"Whether you're a casual viewer or dedicated cinephile, there's something here for you. Highly recommend watching as soon as possible.\n\n"
                    verdict += f"It's the kind of experience that deserves to be shared and discussed. You won't regret the time spent with this remarkable film."
                    text_parts.append(verdict)
                    
                    full_text = "\n".join(text_parts)
                    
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
                    _crawl_stats["source"] = "tmdb"
                    _crawl_stats["count"] = len(articles)
                    return articles, []
                    
        except Exception as e:
            logger.warning(f"TMDB failed: {e}")

    # ===== 2. 음악 주제 - YouTube (36개 시도) =====
    if "music" in topic_key or "song" in topic_key:
        logger.info(f"[{topic}] Trying YouTube...")
        
        try:
            from config.my_music import get_random_tracks, get_track_with_details, get_track_count
            
            total = get_track_count()
            logger.info(f"[{topic}] Total tracks: {total}")
            
            request_count = 36
            _crawl_stats["requested"] = request_count
            
            tracks = get_random_tracks(request_count)
            _crawl_stats["received"] = len(tracks)
            logger.info(f"[{topic}] Got {len(tracks)} tracks")
            
            if tracks:
                articles = []
                for i, track in enumerate(tracks[:3]):
                    details = get_track_with_details(track.get("video_id")) or track
                    
                    title = details.get("title", "") or track.get("title", "")
                    artist = details.get("artist", "") or track.get("artist", "")
                    channel = details.get("channel", "") or track.get("channel", "")
                    song_title = details.get("song_title", "") or title
                    description = details.get("description", "") or track.get("description", "")
                    view_count = details.get("view_count", 0)
                    like_count = details.get("like_count", 0)
                    tags = details.get("tags", [])
                    thumbnail = details.get("thumbnail") or track.get("thumbnail")
                    
                    if not artist and channel:
                        artist = channel.replace(" - Topic", "").strip()
                    
                    # OST 확인
                    ost_info = None
                    combined = f"{title} {description} {' '.join(tags)}".lower()
                    ost_keywords = ["ost", "soundtrack", "original soundtrack", "motion picture", "from the movie"]
                    
                    if any(kw in combined for kw in ost_keywords):
                        ost_info = {"detected": True}
                        patterns = [r'from\s+["\']?([^"\']+)["\']?', r'([^-–]+)\s*(?:ost|soundtrack)']
                        for pattern in patterns:
                            match = re.search(pattern, combined, re.IGNORECASE)
                            if match:
                                movie = match.group(1).strip().title()
                                if 3 < len(movie) < 40:
                                    ost_info["movie"] = movie
                                    break
                    
                    style_idx = i % 3
                    text_parts = []
                    
                    # 인트로
                    intro = f"🎵 {artist} - {song_title}\n\n" if artist else f"🎵 {song_title}\n\n"
                    
                    if style_idx == 0:
                        intro += f"Today we're featuring an incredible track that deserves your full attention. "
                        if artist:
                            intro += f"'{song_title}' by {artist} grabs you from the very first note.\n\n"
                        intro += f"I discovered this recently and it's been on heavy rotation. There's something magical about how the melody flows, how the production builds.\n\n"
                        intro += f"This isn't just background music - it's a full experience that demands attention. Every listen reveals new details.\n\n"
                        intro += f"The production quality is immediately evident from the opening seconds."
                    elif style_idx == 1:
                        if artist:
                            intro += f"Have you heard '{song_title}' yet? If not, you're missing out on one of {artist}'s best tracks.\n\n"
                        intro += f"From the moment you press play, you know you're in for something special. The production is crisp, the melody is infectious.\n\n"
                        intro += f"I've played this more times than I can count, and it never gets old. That's the mark of truly great music.\n\n"
                        intro += f"What sets this apart is the attention to sonic detail."
                    else:
                        intro += f"Let me introduce you to a track that's been dominating my playlist: "
                        if artist:
                            intro += f"'{song_title}' by {artist}. A friend recommended this and I was hooked immediately.\n\n"
                        intro += f"You know that feeling when you discover music that just fits? That's exactly what happened here.\n\n"
                        intro += f"The more I listen, the more I appreciate the craftsmanship. Every element is carefully placed.\n\n"
                        intro += f"I've shared it with several friends and the response has been universally positive."
                    text_parts.append(intro)
                    
                    # OST 정보
                    if ost_info:
                        ost_text = "\n\n🎬 Featured in Film\n\n"
                        if ost_info.get("movie"):
                            ost_text += f"This track is featured in '{ost_info['movie']}', adding emotional depth to its already powerful sound.\n\n"
                            ost_text += f"The connection between music and visual storytelling creates unforgettable moments that elevate both the movie and the song.\n\n"
                            ost_text += f"If you've seen the film, hearing this will transport you back to that scene. If you haven't, consider this your invitation to experience it in its cinematic context.\n\n"
                            ost_text += f"Film soundtracks have unique power - they become forever linked with the emotions of the scenes they accompany."
                        else:
                            ost_text += f"This track has been featured in a film soundtrack, speaking to its cinematic quality and emotional impact.\n\n"
                            ost_text += f"Filmmakers choose songs that can carry the weight of visual storytelling. This track clearly has that power."
                        text_parts.append(ost_text)
                    
                    # ===== 추가 디테일 섹션들 =====
                    
                    # 아티스트 상세
                    if artist:
                        artist_detail = f"\n\n🎤 Artist Deep Dive: {artist}\n\n"
                        artist_detail += f"{artist}'s musical journey is one of constant evolution and artistic growth. From early beginnings to current success, their trajectory shows genuine artistic development.\n\n"
                        artist_detail += f"Their sound has developed a distinctive character that's immediately recognizable. While drawing from various influences, {artist} has forged something uniquely their own.\n\n"
                        artist_detail += f"The creative process for {artist} involves deep attention to detail and willingness to experiment. Each release shows consideration for both artistic integrity and listener experience.\n\n"
                        artist_detail += f"Beyond the music, {artist} has built a genuine connection with fans through authenticity and consistent quality. This relationship is evident in the passionate response to each new release."
                        text_parts.append(artist_detail)
                    
                    # 녹음 과정
                    recording = f"\n\n🎙️ Recording Process\n\n"
                    recording += f"The creation of '{song_title}' involved careful attention to every sonic detail. The recording process was designed to capture the emotional essence of the song.\n\n"
                    recording += f"Multiple takes were recorded to find the perfect performances. The final versions represent the best moments of inspiration and execution.\n\n"
                    recording += f"Production decisions were made with both artistic vision and sonic quality in mind. The result is a track that sounds great on any playback system.\n\n"
                    recording += f"Post-production work refined the raw recordings into the polished final product. Mixing and mastering brought out the best qualities of each element."
                    text_parts.append(recording)
                    
                    # 가사 분석
                    lyrics_deep = f"\n\n📜 Lyrical Analysis\n\n"
                    lyrics_deep += f"The lyrics of '{song_title}' reward close attention. There's depth beneath the surface that reveals itself on repeated listens.\n\n"
                    lyrics_deep += f"Themes explored in the lyrics touch on universal human experiences while maintaining a personal, specific quality. This balance of universal and particular is part of what makes the song resonate.\n\n"
                    lyrics_deep += f"Word choices are precise and evocative. Imagery creates vivid mental pictures that enhance the emotional impact of the music.\n\n"
                    lyrics_deep += f"The relationship between lyrics and melody is carefully crafted. Words fall naturally on beats, phrases breathe in the right places. This integration doesn't happen by accident."
                    text_parts.append(lyrics_deep)
                    
                    # 뮤직비디오 (있다면)
                    mv_text = f"\n\n🎬 Visual Companion\n\n"
                    mv_text += f"The visual presentation of '{song_title}' adds another dimension to the musical experience. Imagery was chosen to complement and enhance the song's themes.\n\n"
                    mv_text += f"Creative direction focused on capturing the song's emotional essence visually. The result is a cohesive audio-visual experience.\n\n"
                    mv_text += f"Visual storytelling works alongside the music to create deeper engagement. Viewers who experience both gain additional layers of meaning and appreciation."
                    text_parts.append(mv_text)
                    
                    # 라이브 퍼포먼스
                    live_text = f"\n\n🎸 Live Performance\n\n"
                    live_text += f"'{song_title}' translates powerfully to the live setting. The energy of live performance adds new dimensions to the recorded version.\n\n"
                    if artist:
                        live_text += f"{artist}'s live shows are known for their energy and authenticity. This track has become a highlight of setlists, drawing strong audience response.\n\n"
                    live_text += f"The song's structure lends itself well to live interpretation. There's room for spontaneity and variation while maintaining the core identity.\n\n"
                    live_text += f"Fan recordings of live performances show the track's impact in real-time. The connection between performer and audience during these moments is palpable."
                    text_parts.append(live_text)
                    
                    # 팬 반응
                    fan_response = f"\n\n💬 Fan Response\n\n"
                    fan_response += f"The reception to '{song_title}' has been overwhelmingly positive. Fans have embraced the track and made it their own in various ways.\n\n"
                    fan_response += f"Social media engagement shows how deeply the song connects. Personal stories of what the music means to individual listeners reveal its impact.\n\n"
                    fan_response += f"Cover versions, remixes, and reinterpretations by fans demonstrate the song's influence. It's become source material for creative expression.\n\n"
                    fan_response += f"The community that has formed around this music speaks to its power to bring people together around shared appreciation."
                    text_parts.append(fan_response)
                    
                    # 곡 분석
                    song_text = f"\n\n🎼 Track Analysis\n\n"
                    song_text += f"'{song_title}' demonstrates masterful composition and production. The structure is perfectly crafted, building tension and releasing it at the right moments.\n\n"
                    song_text += f"The production is impeccable. Every element sits perfectly in the mix - nothing fights for space, everything has its place.\n\n"
                    song_text += f"Melodically, it's instantly memorable without being repetitive. The hook catches you immediately, but verses provide variation.\n\n"
                    song_text += f"The arrangement evolves beautifully, keeping listeners engaged throughout."
                    text_parts.append(song_text)
                    
                    # 사운드
                    sound_text = "\n\n🎚 Sound & Production\n\n"
                    sound_text += f"The sonic quality is exceptional. Whether on studio monitors, headphones, or earbuds, it sounds fantastic.\n\n"
                    sound_text += f"The mix is clean and dynamic, with each element in its own space. Nothing steps on anything else, yet everything works in harmony.\n\n"
                    sound_text += f"Creative production choices add depth without cluttering. For the best experience, use quality headphones at moderate volume."
                    text_parts.append(sound_text)
                    
                    # 보컬
                    vocal_text = "\n\n🎤 Vocal Performance\n\n"
                    vocal_text += f"The vocal performance is exceptional. Real emotion is conveyed through every phrase, every note choice.\n\n"
                    vocal_text += f"Technical skill is evident but never at the expense of feeling. The voice serves the song rather than dominating.\n\n"
                    vocal_text += f"Dynamic range is used effectively - quiet intimate moments contrast beautifully with powerful crescendos.\n\n"
                    vocal_text += f"There's authenticity in the delivery that can't be faked. You believe what you're hearing."
                    text_parts.append(vocal_text)
                    
                    # 악기
                    instrument_text = "\n\n🎹 Instrumentation\n\n"
                    instrument_text += f"The instrumental arrangement demonstrates sophisticated musical thinking. Each element is chosen with purpose.\n\n"
                    instrument_text += f"The interplay between instruments creates a rich sonic tapestry. Nothing feels extraneous.\n\n"
                    instrument_text += f"Particular attention has been paid to texture. The sonic palette evolves throughout the track.\n\n"
                    instrument_text += f"Whether you focus on individual elements or the whole picture, the arrangement rewards attention."
                    text_parts.append(instrument_text)
                    
                    # 믹싱
                    mixing_text = "\n\n🎛️ Mixing & Mastering\n\n"
                    mixing_text += f"The mix is pristine. Every element has its place in the stereo field and frequency spectrum.\n\n"
                    mixing_text += f"Balance between elements is perfect - vocals sit naturally against instrumentation without fighting for space.\n\n"
                    mixing_text += f"The mastering provides punch and presence without sacrificing dynamic range. This sounds great at any volume.\n\n"
                    mixing_text += f"Professional polish is evident throughout, but it never feels overly processed. There's warmth here."
                    text_parts.append(mixing_text)
                    
                    # 무드
                    mood_text = "\n\n🌙 Mood & Atmosphere\n\n"
                    mood_text += f"'{song_title}' creates a distinctive atmosphere that envelops you from the first moment.\n\n"
                    mood_text += f"The mood is consistent throughout while still offering variation. It's like entering a space with its own emotional climate.\n\n"
                    mood_text += f"There's something transportive about the overall vibe - it takes you somewhere else.\n\n"
                    mood_text += f"This atmospheric quality is what makes certain songs perfect for specific moments."
                    text_parts.append(mood_text)
                    
                    # 리듬
                    rhythm_text = "\n\n🥁 Rhythm & Groove\n\n"
                    rhythm_text += f"The rhythmic foundation is rock solid. It provides the backbone that everything else builds upon.\n\n"
                    rhythm_text += f"There's an undeniable groove that makes physical response almost involuntary. Your body wants to move.\n\n"
                    rhythm_text += f"Subtle variations in rhythmic patterns keep things interesting without disrupting the flow.\n\n"
                    rhythm_text += f"The interplay between rhythm section elements creates something greater than the sum of its parts."
                    text_parts.append(rhythm_text)
                    
                    # 통계
                    if view_count > 0 or like_count > 0:
                        stats_text = "\n\n📊 Popularity\n\n"
                        if view_count >= 1000000:
                            stats_text += f"With over {view_count/1000000:.1f}M views, this has resonated with a massive audience.\n\n"
                        elif view_count > 0:
                            stats_text += f"Currently at {view_count:,} views and growing steadily.\n\n"
                        if like_count >= 1000:
                            stats_text += f"With {like_count/1000:.0f}K likes, the approval is strong."
                        text_parts.append(stats_text)
                    
                    if tags:
                        tag_text = f"\n\n🏷 Genre: {', '.join(tags[:6])}\n\n"
                        tag_text += f"The genre blend is effective. Various influences are woven together seamlessly.\n\n"
                        tag_text += f"If you're a fan of these styles, this will feel both familiar and fresh."
                        text_parts.append(tag_text)
                    
                    # 청취
                    listen_text = "\n\n🎧 Listening Experience\n\n"
                    listen_text += f"This works beautifully in many contexts - focused listening, background music, or active engagement.\n\n"
                    listen_text += f"Great for: morning commutes, workouts, creative work, evening wind-down, road trips.\n\n"
                    listen_text += f"No matter my mood or activity, it seems to fit and enhance the moment."
                    text_parts.append(listen_text)
                    
                    # 감정 여정
                    journey_text = "\n\n🎢 Emotional Journey\n\n"
                    journey_text += f"'{song_title}' takes listeners on a genuine emotional journey over its runtime.\n\n"
                    journey_text += f"The song doesn't stay in one emotional place - it develops, shifts, builds, and resolves satisfyingly.\n\n"
                    journey_text += f"There are moments of tension and release, anticipation and payoff. This arc-like structure is what makes some songs feel like complete experiences.\n\n"
                    journey_text += f"By the end, you've been somewhere emotionally. That journey is what makes music meaningful."
                    text_parts.append(journey_text)
                    
                    # 리플레이
                    replay_text = "\n\n🔁 Replay Value\n\n"
                    replay_text += f"This is a track with exceptional replay value. It doesn't wear out its welcome no matter how many times you return.\n\n"
                    replay_text += f"Each listen reveals something new - a detail you hadn't noticed, a production choice that suddenly clicks.\n\n"
                    replay_text += f"Some songs feel finished after a few plays. This one keeps giving.\n\n"
                    replay_text += f"I've lost count of how many times I've listened and I'm still not tired of it."
                    text_parts.append(replay_text)
                    
                    # 리뷰
                    try:
                        reviews = get_mixed_reviews(song_title, artist, False, 2)
                        if reviews:
                            review_text = "\n\n💬 What Listeners Say\n\n"
                            for r in reviews:
                                r_text = re.sub(r'\s+', ' ', r.get("text", "")[:400]).strip()
                                if r_text:
                                    src = r.get("source", "Fan")
                                    sub = r.get("subreddit", "")
                                    label = f"{src} ({sub})" if sub else src
                                    review_text += f'"{r_text}..."\n— {label}\n\n'
                            text_parts.append(review_text)
                    except:
                        pass
                    
                    # 플레이리스트
                    playlist_text = "\n\n📋 Playlist Ideas\n\n"
                    playlist_text += f"'{song_title}' fits many playlist contexts:\n\n"
                    playlist_text += f"• Morning motivation\n• Workout sessions\n• Creative work\n• Evening wind-down\n• Road trip soundtrack\n\n"
                    playlist_text += f"The versatility makes it a playlist essential."
                    text_parts.append(playlist_text)
                    
                    # 유사
                    if artist:
                        similar_text = f"\n\n🔀 If You Like This\n\n"
                        similar_text += f"Explore more of {artist}'s catalog - there's plenty of quality waiting.\n\n"
                        similar_text += f"Use this as a jumping-off point to discover related artists."
                        text_parts.append(similar_text)
                    
                    # 최종
                    verdict = f"\n\n🎯 Final Verdict\n\n"
                    verdict += f"'{song_title}' earns my highest recommendation. It's the kind of track that reminds you why you love music.\n\n"
                    if artist:
                        verdict += f"Whether you're already a {artist} fan or discovering them now, you're in for a treat.\n\n"
                    verdict += f"Add it to your playlist immediately. I've shared this with everyone I know who appreciates good music. Now I'm sharing it with you."
                    text_parts.append(verdict)
                    
                    full_text = "\n".join(text_parts)
                    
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
                        "ost_info": ost_info,
                    }
                    article_data["goods_keywords"] = generate_search_keywords(article_data, topic)
                    articles.append(article_data)
                
                if articles:
                    _crawl_stats["source"] = "youtube"
                    _crawl_stats["count"] = len(articles)
                    return articles, []
                    
        except Exception as e:
            logger.warning(f"YouTube failed: {e}")

    # ===== 3. K-Beauty =====
    if "k-beauty" in topic_key or "beauty" in topic_key or "skincare" in topic_key:
        logger.info(f"[{topic}] Trying K-Beauty APIs...")
        
        try:
            if API_CLIENTS_AVAILABLE:
                client = KBeautyClient()
                products = client.search_products("korean skincare", limit=10)
                
                if products:
                    articles = []
                    for i, product in enumerate(products[:3]):
                        # 성분 분석
                        ingredients_info = client.extract_ingredients_info(product.get("ingredients", ""))
                        
                        text_parts = []
                        text_parts.append(f"🧴 {product.get('name', 'Product')}\n\n")
                        text_parts.append(f"**Brand:** {product.get('brand', 'Unknown')}\n\n")
                        
                        if product.get("categories"):
                            text_parts.append(f"**Category:** {product.get('categories')}\n\n")
                        
                        # 성분 분석 섹션
                        if ingredients_info.get("key_ingredients"):
                            text_parts.append("## 🔬 Key Ingredients Analysis\n\n")
                            for ing in ingredients_info["key_ingredients"]:
                                text_parts.append(f"- **{ing['name_en'].title()}** ({ing['name_ko']}): {ing['benefit']}\n")
                            text_parts.append("\n")
                        
                        text_parts.append("""
## 💆 Application Tips

The Korean skincare philosophy emphasizes gentle, layered care. Apply this product as part of your routine, patting gently into skin rather than rubbing.

For best results:
1. Start with clean, toned skin
2. Apply a small amount to fingertips
3. Gently pat into skin until absorbed
4. Follow with moisturizer if needed

## 👩 Skin Type Recommendations

Understanding your skin type helps maximize product effectiveness. Listen to your skin and adjust usage based on how it responds.

## 🌟 K-Beauty Philosophy

Korean skincare focuses on prevention and gentle care rather than aggressive treatments. This approach has revolutionized global skincare routines.
""")
                        
                        full_text = "".join(text_parts)
                        
                        articles.append({
                            "url": f"https://world.openbeautyfacts.org/product/{product.get('name', '')}",
                            "title": product.get("name", "K-Beauty Product"),
                            "text": full_text,
                            "description": f"K-Beauty product: {product.get('name')} by {product.get('brand')}",
                            "images": [product.get("image")] if product.get("image") else [],
                            "og_image": product.get("image", ""),
                            "domain": "openbeautyfacts.org",
                            "enriched": {
                                "ingredients": ingredients_info,
                                "brand": product.get("brand"),
                                "categories": product.get("categories"),
                            }
                        })
                    
                    if articles:
                        _crawl_stats["source"] = "openbeautyfacts"
                        _crawl_stats["count"] = len(articles)
                        return articles, []
        except Exception as e:
            logger.warning(f"K-Beauty API failed: {e}")

    # ===== 4. IT/Tech =====
    if "it-tech" in topic_key or "tech" in topic_key or "technology" in topic_key:
        logger.info(f"[{topic}] Trying Tech APIs...")
        
        try:
            if API_CLIENTS_AVAILABLE:
                client = TechClient()
                products = client.get_product_hunt_trending(limit=15)
                
                if products:
                    articles = []
                    for i, product in enumerate(products[:3]):
                        text_parts = []
                        text_parts.append(f"🚀 {product.get('name', 'Product')}\n\n")
                        text_parts.append(f"{product.get('tagline', '')}\n\n")
                        
                        if product.get("votes"):
                            text_parts.append(f"**Upvotes:** {product.get('votes')} 🔥\n\n")
                        
                        text_parts.append("""
## ⚙️ Technical Deep Dive

Understanding the technical aspects helps you make informed decisions about new products and technologies.

Key considerations when evaluating tech products:
- Performance specifications
- Build quality and materials
- Software ecosystem compatibility
- Long-term support expectations
- Value proposition vs alternatives

## 💡 Tips & Best Practices

Getting the most from new technology requires understanding its capabilities and limitations. Take time to explore features and customize settings for your workflow.

## 🔄 Upgrade Considerations

Not every new release requires immediate adoption. Evaluate whether new features genuinely benefit your use case before upgrading.

## 🌐 Ecosystem Integration

Modern tech works best as part of an integrated ecosystem. Consider how new products communicate with your existing setup.
""")
                        
                        full_text = "".join(text_parts)
                        
                        # 스펙 추출
                        specs = client.extract_specs(full_text)
                        
                        articles.append({
                            "url": product.get("website", ""),
                            "title": product.get("name", "Tech Product"),
                            "text": full_text,
                            "description": product.get("tagline", ""),
                            "images": [product.get("image")] if product.get("image") else [],
                            "og_image": product.get("image", ""),
                            "domain": "producthunt.com",
                            "enriched": {"specs": specs, "votes": product.get("votes")}
                        })
                    
                    if articles:
                        _crawl_stats["source"] = "producthunt"
                        _crawl_stats["count"] = len(articles)
                        return articles, []
        except Exception as e:
            logger.warning(f"Tech API failed: {e}")

    # ===== 5. Blockchain/Crypto =====
    if "blockchain" in topic_key or "crypto" in topic_key or "bitcoin" in topic_key:
        logger.info(f"[{topic}] Trying Blockchain APIs...")
        
        try:
            if API_CLIENTS_AVAILABLE:
                client = BlockchainClient()
                trending = client.get_trending_coins(limit=10)
                market = client.get_market_data()
                
                if trending:
                    articles = []
                    for i, coin in enumerate(trending[:3]):
                        details = client.get_coin_details(coin.get("name", "").lower().replace(" ", "-"))
                        
                        text_parts = []
                        text_parts.append(f"₿ {coin.get('name', '')} ({coin.get('symbol', '')})\n\n")
                        
                        if details:
                            if details.get("current_price_usd"):
                                text_parts.append(f"**Current Price:** ${details['current_price_usd']:,.2f}\n")
                            if details.get("price_change_24h"):
                                change = details['price_change_24h']
                                emoji = "📈" if change > 0 else "📉"
                                text_parts.append(f"**24h Change:** {emoji} {change:.2f}%\n")
                            if details.get("market_cap_usd"):
                                text_parts.append(f"**Market Cap:** ${details['market_cap_usd']:,.0f}\n\n")
                            if details.get("description"):
                                text_parts.append(f"{details['description'][:500]}...\n\n")
                        
                        if market:
                            text_parts.append("## 📊 Market Overview\n\n")
                            if market.get("total_market_cap_usd"):
                                text_parts.append(f"- Total Market Cap: ${market['total_market_cap_usd']/1e12:.2f}T\n")
                            if market.get("btc_dominance"):
                                text_parts.append(f"- BTC Dominance: {market['btc_dominance']:.1f}%\n")
                        
                        text_parts.append("""
## 🔗 Technical Analysis

Understanding blockchain technology helps evaluate projects beyond price movements. Consider the underlying technology, use cases, and development activity.

## 🔐 Security Essentials

Self-custody brings responsibility. Hardware wallets provide security for significant holdings. Never share private keys or seed phrases.

## 📜 Regulatory Landscape

Regulations vary by jurisdiction and continue to evolve. Stay informed about developments in your region.
""")
                        
                        full_text = "".join(text_parts)
                        
                        articles.append({
                            "url": details.get("homepage", "") or f"https://www.coingecko.com/en/coins/{coin.get('name', '').lower()}",
                            "title": f"{coin.get('name', '')} ({coin.get('symbol', '')}) - Crypto Update",
                            "text": full_text,
                            "description": f"Cryptocurrency update for {coin.get('name')}",
                            "images": [coin.get("thumb")] if coin.get("thumb") else [],
                            "og_image": details.get("image", "") or coin.get("thumb", ""),
                            "domain": "coingecko.com",
                            "enriched": {"price_data": details, "market_data": market}
                        })
                    
                    if articles:
                        _crawl_stats["source"] = "coingecko"
                        _crawl_stats["count"] = len(articles)
                        return articles, []
        except Exception as e:
            logger.warning(f"Blockchain API failed: {e}")

    # ===== 6. Books =====
    if "book" in topic_key or "reading" in topic_key:
        logger.info(f"[{topic}] Trying Book APIs...")
        
        try:
            if API_CLIENTS_AVAILABLE:
                client = BookClient()
                books = client.search_books("bestseller 2024", limit=15)
                
                if books:
                    articles = []
                    for i, book in enumerate(books[:3]):
                        text_parts = []
                        text_parts.append(f"📚 {book.get('title', 'Book')}\n\n")
                        
                        if book.get("authors"):
                            text_parts.append(f"**Author:** {', '.join(book['authors'])}\n")
                        if book.get("publisher"):
                            text_parts.append(f"**Publisher:** {book['publisher']}\n")
                        if book.get("published_date"):
                            text_parts.append(f"**Published:** {book['published_date']}\n")
                        if book.get("page_count"):
                            text_parts.append(f"**Pages:** {book['page_count']}\n")
                        if book.get("average_rating"):
                            text_parts.append(f"**Rating:** ⭐ {book['average_rating']}/5 ({book.get('ratings_count', 0)} reviews)\n")
                        
                        text_parts.append("\n")
                        
                        if book.get("description"):
                            text_parts.append(f"## 📖 Synopsis\n\n{book['description']}\n\n")
                        
                        if book.get("categories"):
                            text_parts.append(f"**Genres:** {', '.join(book['categories'])}\n\n")
                        
                        text_parts.append("""
## ✍️ Author Spotlight

Understanding an author's background enriches the reading experience. Their life experiences and perspectives shape the themes and style of their work.

## 💬 Discussion Points

Great books spark conversation. Consider the themes, character development, and how the story resonates with your own experiences.

## 📚 Reading Recommendations

If you enjoy this book, explore similar works by the author or within the genre. Building diverse reading habits expands perspectives.
""")
                        
                        full_text = "".join(text_parts)
                        
                        articles.append({
                            "url": book.get("preview_link", ""),
                            "title": book.get("title", "Book"),
                            "text": full_text,
                            "description": f"Book review: {book.get('title')} by {', '.join(book.get('authors', []))}",
                            "images": [book.get("image")] if book.get("image") else [],
                            "og_image": book.get("image", ""),
                            "domain": "books.google.com",
                            "enriched": {
                                "authors": book.get("authors"),
                                "rating": book.get("average_rating"),
                                "categories": book.get("categories"),
                            }
                        })
                    
                    if articles:
                        _crawl_stats["source"] = "googlebooks"
                        _crawl_stats["count"] = len(articles)
                        return articles, []
        except Exception as e:
            logger.warning(f"Book API failed: {e}")

    # ===== 7. Gaming =====
    if "gaming" in topic_key or "game" in topic_key:
        logger.info(f"[{topic}] Trying Gaming APIs...")
        
        try:
            if API_CLIENTS_AVAILABLE:
                client = GamingClient()
                games = client.get_trending_games(limit=15)
                
                if games:
                    articles = []
                    for i, game in enumerate(games[:3]):
                        text_parts = []
                        text_parts.append(f"🎮 {game.get('name', 'Game')}\n\n")
                        
                        if game.get("released"):
                            text_parts.append(f"**Released:** {game['released']}\n")
                        if game.get("rating"):
                            text_parts.append(f"**Rating:** ⭐ {game['rating']}/5\n")
                        if game.get("metacritic"):
                            text_parts.append(f"**Metacritic:** {game['metacritic']}/100\n")
                        if game.get("playtime"):
                            text_parts.append(f"**Average Playtime:** {game['playtime']} hours\n")
                        
                        text_parts.append("\n")
                        
                        if game.get("platforms"):
                            text_parts.append(f"**Platforms:** {', '.join(game['platforms'][:5])}\n")
                        if game.get("genres"):
                            text_parts.append(f"**Genres:** {', '.join(game['genres'])}\n")
                        
                        text_parts.append("""
## 🎮 Gameplay Deep Dive

Mastering any game requires understanding its systems. Spend time learning mechanics before worrying about optimization.

## 🏆 Strategy & Tips

Practice with intention. Focused practice on specific skills produces better results than mindless repetition.

## 🎨 Visual & Audio

Games represent the work of many talented artists and designers. Take time to appreciate the visual design, music, and craft that creates the experience.

## 👥 Community

Gaming communities can be wonderful sources of connection. Find groups aligned with your values and play style.
""")
                        
                        full_text = "".join(text_parts)
                        
                        articles.append({
                            "url": f"https://rawg.io/games/{game.get('name', '').lower().replace(' ', '-')}",
                            "title": game.get("name", "Game"),
                            "text": full_text,
                            "description": f"Game review: {game.get('name')}",
                            "images": [game.get("image")] if game.get("image") else [],
                            "og_image": game.get("image", ""),
                            "domain": "rawg.io",
                            "enriched": {
                                "rating": game.get("rating"),
                                "metacritic": game.get("metacritic"),
                                "platforms": game.get("platforms"),
                                "genres": game.get("genres"),
                            }
                        })
                    
                    if articles:
                        _crawl_stats["source"] = "rawg"
                        _crawl_stats["count"] = len(articles)
                        return articles, []
        except Exception as e:
            logger.warning(f"Gaming API failed: {e}")

        # ===== 8. Food/Recipe =====
    if "food" in topic_key or "recipe" in topic_key or "cooking" in topic_key:
        logger.info(f"[{topic}] Trying Food APIs...")
        
        try:
            if API_CLIENTS_AVAILABLE:
                client = FoodClient()
                recipes = client.search_recipes("popular recipes", limit=15)
                
                if recipes:
                    articles = []
                    for i, recipe in enumerate(recipes[:3]):
                        details = {}
                        if recipe.get("id"):
                            details = client.get_recipe_details(recipe["id"])
                        
                        text_parts = []
                        text_parts.append(f"🍳 {recipe.get('title', 'Recipe')}\n\n")
                        
                        if recipe.get("ready_in_minutes"):
                            text_parts.append(f"**Prep Time:** {recipe['ready_in_minutes']} minutes\n")
                        if recipe.get("servings"):
                            text_parts.append(f"**Servings:** {recipe['servings']}\n")
                        
                        text_parts.append("\n")
                        
                        if details.get("ingredients"):
                            text_parts.append("## 🥘 Ingredients\n\n")
                            for ing in details["ingredients"][:10]:
                                text_parts.append(f"- {ing}\n")
                            text_parts.append("\n")
                        
                        if details.get("instructions"):
                            text_parts.append(f"## 📝 Instructions\n\n{details['instructions'][:1000]}\n\n")
                        
                        if details.get("cuisines"):
                            text_parts.append(f"**Cuisine:** {', '.join(details['cuisines'])}\n")
                        if details.get("diets"):
                            text_parts.append(f"**Dietary:** {', '.join(details['diets'])}\n")
                        
                        if details.get("nutrition"):
                            text_parts.append("\n## 📊 Nutrition Facts\n\n")
                            for nutrient in details["nutrition"][:5]:
                                text_parts.append(f"- {nutrient.get('name', '')}: {nutrient.get('amount', '')} {nutrient.get('unit', '')}\n")
                        
                        text_parts.append("""
## 👨‍🍳 Cooking Tips

Master basic techniques before attempting complex recipes. Knife skills, heat control, and seasoning are foundations that improve everything you cook.

**Mise en place** - preparing ingredients before cooking - prevents mistakes and reduces stress.

## 🥘 Recipe Variations

Recipes are guidelines, not laws. Once you understand the principles, adapt based on preferences and available ingredients.

## 🍽️ Presentation

We eat with our eyes first. Simple attention to plating elevates any meal - color contrast, height variation, and clean plate edges.
""")
                        
                        full_text = "".join(text_parts)
                        
                        articles.append({
                            "url": recipe.get("source_url", ""),
                            "title": recipe.get("title", "Recipe"),
                            "text": full_text,
                            "description": f"Recipe: {recipe.get('title')}",
                            "images": [recipe.get("image")] if recipe.get("image") else [],
                            "og_image": recipe.get("image", ""),
                            "domain": "spoonacular.com",
                            "enriched": {
                                "ingredients": details.get("ingredients", []),
                                "nutrition": details.get("nutrition", []),
                                "cuisines": details.get("cuisines", []),
                                "time": recipe.get("ready_in_minutes"),
                            }
                        })
                    
                    if articles:
                        _crawl_stats["source"] = "spoonacular"
                        _crawl_stats["count"] = len(articles)
                        return articles, []
        except Exception as e:
            logger.warning(f"Food API failed: {e}")

    # ===== 9. Fitness =====
    if "fitness" in topic_key or "workout" in topic_key or "exercise" in topic_key:
        logger.info(f"[{topic}] Trying Fitness APIs...")
        
        try:
            if API_CLIENTS_AVAILABLE:
                client = FitnessClient()
                exercises = client.get_exercises(limit=15)
                
                if exercises:
                    articles = []
                    # 운동별로 그룹화
                    body_parts = {}
                    for ex in exercises:
                        bp = ex.get("body_part", "general")
                        if bp not in body_parts:
                            body_parts[bp] = []
                        body_parts[bp].append(ex)
                    
                    for i, (body_part, exs) in enumerate(list(body_parts.items())[:3]):
                        text_parts = []
                        text_parts.append(f"💪 {body_part.title()} Workout Guide\n\n")
                        
                        text_parts.append("## 🏋️ Exercises\n\n")
                        for ex in exs[:4]:
                            text_parts.append(f"### {ex.get('name', 'Exercise').title()}\n")
                            text_parts.append(f"- **Target:** {ex.get('target', 'N/A')}\n")
                            text_parts.append(f"- **Equipment:** {ex.get('equipment', 'N/A')}\n\n")
                        
                        text_parts.append("""
## 🏋️ Training Methodology

Effective training follows principles of progressive overload - gradually increasing demands on your body to drive adaptation.

**Key principles:**
- Rest and recovery are as important as the workouts themselves
- Consistency trumps intensity - regular moderate workouts beat sporadic intense sessions
- Track your progress to identify what's working

## 🥗 Nutrition Foundations

Nutrition fuels performance and recovery:
- **Protein** supports muscle maintenance and growth
- **Carbohydrates** fuel intense activity
- **Fats** support hormonal health

## 📊 Progress Tracking

Track workout performance, body measurements, or simply how you feel. Progress isn't always linear - trust the process during plateaus.

## 🧘 Recovery Strategies

- Active recovery promotes blood flow without adding training stress
- Sleep quality directly impacts recovery and performance
- Manage life stress as part of your fitness approach
""")
                        
                        full_text = "".join(text_parts)
                        
                        articles.append({
                            "url": "https://exercisedb.io",
                            "title": f"{body_part.title()} Workout Guide",
                            "text": full_text,
                            "description": f"Complete {body_part} workout guide with exercises and tips",
                            "images": [exs[0].get("gif_url")] if exs and exs[0].get("gif_url") else [],
                            "og_image": exs[0].get("gif_url", "") if exs else "",
                            "domain": "exercisedb.io",
                            "enriched": {
                                "body_part": body_part,
                                "exercises": exs[:4],
                            }
                        })
                    
                    if articles:
                        _crawl_stats["source"] = "exercisedb"
                        _crawl_stats["count"] = len(articles)
                        return articles, []
        except Exception as e:
            logger.warning(f"Fitness API failed: {e}")

    # ===== 10. Travel =====
    if "travel" in topic_key:
        logger.info(f"[{topic}] Trying Travel sources...")
        
        try:
            if API_CLIENTS_AVAILABLE:
                client = TravelClient()
                destinations = client.search_destinations("travel guide", limit=15)
                
                if destinations:
                    articles = []
                    for i, dest in enumerate(destinations[:3]):
                        text_parts = []
                        text_parts.append(f"✈️ {dest.get('title', 'Travel Guide')}\n\n")
                        
                        if dest.get("description"):
                            text_parts.append(f"{dest['description']}\n\n")
                        
                        # 여행 정보 추출
                        travel_info = client.extract_travel_info(dest.get("description", ""))
                        
                        if travel_info.get("price_mentioned"):
                            text_parts.append(f"**Budget:** {travel_info['price_mentioned']}\n")
                        if travel_info.get("duration"):
                            text_parts.append(f"**Duration:** {travel_info['duration']}\n")
                        if travel_info.get("season"):
                            text_parts.append(f"**Best Season:** {travel_info['season']}\n")
                        
                        text_parts.append("""
## 🗺️ Destination Insights

Every destination has a rhythm. Understanding local pace of life, cultural norms, and peak times helps you experience places more authentically.

**Tips:**
- Look beyond tourist highlights - memorable experiences often happen in ordinary places
- Weather and seasons dramatically affect your experience
- Shoulder seasons offer the best balance of good weather and fewer crowds

## 🍜 Culinary Exploration

Food is a window into culture. Seek out where locals eat rather than tourist-oriented restaurants. Street food offers authentic flavors at lower prices.

## 💡 Practical Tips

- Pack light - you can always buy what you forgot
- Learn basic local phrases - even imperfect attempts are appreciated
- Travel insurance is essential for medical emergencies and trip cancellations

## 🌐 Cultural Connection

Research local customs around greetings, dress, photography, and tipping. What's polite at home might be rude elsewhere.
""")
                        
                        full_text = "".join(text_parts)
                        
                        articles.append({
                            "url": dest.get("url", ""),
                            "title": dest.get("title", "Travel Guide"),
                            "text": full_text,
                            "description": dest.get("description", "")[:200],
                            "images": [],
                            "og_image": "",
                            "domain": "travel",
                            "enriched": travel_info
                        })
                    
                    if articles:
                        _crawl_stats["source"] = "travel_rss"
                        _crawl_stats["count"] = len(articles)
                        return articles, []
        except Exception as e:
            logger.warning(f"Travel sources failed: {e}")

    # ===== 11. Health =====
    if "health" in topic_key or "wellness" in topic_key:
        logger.info(f"[{topic}] Trying Health sources...")
        
        try:
            if API_CLIENTS_AVAILABLE:
                client = HealthClient()
                
                # PubMed + RSS 조합
                pubmed_articles = client.search_pubmed("health wellness nutrition", limit=3)
                rss_articles = client.get_health_rss(limit=10)
                
                if rss_articles or pubmed_articles:
                    articles = []
                    
                    for i, article in enumerate(rss_articles[:3]):
                        text_parts = []
                        text_parts.append(f"🏥 {article.get('title', 'Health Article')}\n\n")
                        
                        if article.get("summary"):
                            text_parts.append(f"{article['summary']}\n\n")
                        
                        # 관련 연구 추가
                        if pubmed_articles and i < len(pubmed_articles):
                            pm = pubmed_articles[i]
                            text_parts.append(f"## 📚 Related Research\n\n")
                            text_parts.append(f"**{pm.get('title', '')}**\n")
                            text_parts.append(f"Published in: {pm.get('source', '')}\n\n")
                        
                        text_parts.append("""
## 🏥 Understanding the Science

Health information varies in quality. Peer-reviewed research is more reliable than anecdotes. Learn to evaluate sources critically.

Individual variation is significant - what works for one person may not work for another.

## 💊 Evidence-Based Approaches

- Most healthy people with varied diets don't need extensive supplementation
- Mental health is health - psychological well-being affects physical health
- Prevention is more effective than treatment

## 👩‍⚕️ Professional Guidance

Self-research is valuable but has limits. Healthcare professionals have training that complements your personal knowledge.

## 🌿 Lifestyle Foundations

- **Sleep** affects almost every aspect of health
- **Social connection** correlates with better health outcomes
- **Stress management** is essential self-care
""")
                        
                        full_text = "".join(text_parts)
                        
                        articles.append({
                            "url": article.get("url", ""),
                            "title": article.get("title", "Health Article"),
                            "text": full_text,
                            "description": article.get("summary", "")[:200],
                            "images": [],
                            "og_image": "",
                            "domain": "healthline.com",
                            "enriched": {
                                "pubmed_reference": pubmed_articles[i] if i < len(pubmed_articles) else None
                            }
                        })
                    
                    if articles:
                        _crawl_stats["source"] = "health_rss"
                        _crawl_stats["count"] = len(articles)
                        return articles, []
        except Exception as e:
            logger.warning(f"Health sources failed: {e}")

    # ===== 12. Pets =====
    if "pet" in topic_key or "dog" in topic_key or "cat" in topic_key:
        logger.info(f"[{topic}] Trying Pet sources...")
        
        try:
            if API_CLIENTS_AVAILABLE:
                client = PetsClient()
                
                breeds = client.get_pet_breeds("dog", limit=5)
                care_articles = client.get_pet_care_rss(limit=10)
                
                if care_articles or breeds:
                    articles = []
                    
                    for i, article in enumerate(care_articles[:3]):
                        text_parts = []
                        text_parts.append(f"🐾 {article.get('title', 'Pet Care')}\n\n")
                        
                        if article.get("summary"):
                            text_parts.append(f"{article['summary']}\n\n")
                        
                        # 품종 정보 추가
                        if breeds and i < len(breeds):
                            breed = breeds[i]
                            text_parts.append(f"## 🐕 Featured Breed: {breed.get('name', '')}\n\n")
                            if breed.get("temperament"):
                                text_parts.append(f"**Temperament:** {breed['temperament']}\n")
                            if breed.get("size"):
                                text_parts.append(f"**Size:** {breed['size']}\n\n")
                        
                        text_parts.append("""
## 🐾 Pet Care Essentials

Every pet species has specific needs. Research thoroughly before adopting to ensure you can provide appropriate care for the animal's entire lifespan.

**Key responsibilities:**
- Regular veterinary care including check-ups and vaccinations
- Quality nutrition appropriate for species, age, and health conditions
- Mental stimulation and appropriate outlets for natural behaviors

## 🏠 Creating Good Environments

Enrichment prevents boredom and behavioral problems. Puzzle feeders, toys, and interactive play all help.

## 💕 Building Bonds

Patience is key in developing relationships. Trust builds gradually through consistent, positive interactions. Let the animal set the pace.

## 🏥 Health Awareness

Know what's normal for your pet. Changes in behavior, appetite, or bathroom habits can signal health issues. Early intervention leads to better outcomes.
""")
                        
                        full_text = "".join(text_parts)
                        
                        articles.append({
                            "url": article.get("url", ""),
                            "title": article.get("title", "Pet Care"),
                            "text": full_text,
                            "description": article.get("summary", "")[:200],
                            "images": [],
                            "og_image": "",
                            "domain": "akc.org",
                            "enriched": {
                                "breeds": breeds[:3] if breeds else []
                            }
                        })
                    
                    if articles:
                        _crawl_stats["source"] = "pet_rss"
                        _crawl_stats["count"] = len(articles)
                        return articles, []
        except Exception as e:
            logger.warning(f"Pet sources failed: {e}")

    # ===== 13. Economy/Finance =====
    if "economy" in topic_key or "finance" in topic_key or "money" in topic_key:
        logger.info(f"[{topic}] Trying Economy sources...")
        
        try:
            if API_CLIENTS_AVAILABLE:
                client = EconomyClient()
                
                market = client.get_market_overview()
                crypto = client.get_crypto_prices()
                news = client.get_finance_news_rss(limit=10)
                
                if news:
                    articles = []
                    
                    for i, article in enumerate(news[:3]):
                        text_parts = []
                        text_parts.append(f"📈 {article.get('title', 'Finance News')}\n\n")
                        
                        if article.get("summary"):
                            text_parts.append(f"{article['summary']}\n\n")
                        
                        # 시장 데이터 추가
                        if market and i == 0:
                            text_parts.append("## 📊 Market Overview\n\n")
                            if market.get("sp500"):
                                sp = market["sp500"]
                                text_parts.append(f"**S&P 500:** ${sp.get('price', 'N/A')} ({sp.get('change_percent', '')})\n")
                        
                        if crypto and i == 0:
                            text_parts.append("\n## ₿ Crypto Prices\n\n")
                            for c in crypto[:3]:
                                emoji = "📈" if c.get("change_24h", 0) > 0 else "📉"
                                text_parts.append(f"- **{c['symbol'].upper()}:** ${c['price_usd']:,.2f} {emoji} {c.get('change_24h', 0):.1f}%\n")
                        
                        text_parts.append("""
## 📈 Market Analysis

Economic indicators provide insight into market direction. Key metrics include GDP growth, unemployment, inflation, and consumer sentiment.

Central bank policy significantly impacts markets - interest rate decisions and forward guidance influence asset prices.

## 💰 Investment Strategy

- **Diversification** remains the only free lunch in investing
- **Time horizon** shapes strategy - long-term investors can weather volatility
- **Costs matter** enormously over time - minimize friction costs

## 🎓 Expert Perspectives

Economists often disagree, which is informative. Understanding different schools of thought helps you interpret analysis and form your own views.

## 🌍 Global Considerations

International diversification exposes you to different economic cycles. Currency movements add another layer of return and risk.
""")
                        
                        full_text = "".join(text_parts)
                        
                        articles.append({
                            "url": article.get("url", ""),
                            "title": article.get("title", "Finance News"),
                            "text": full_text,
                            "description": article.get("summary", "")[:200],
                            "images": [],
                            "og_image": "",
                            "domain": "reuters.com",
                            "enriched": {
                                "market_data": market,
                                "crypto_prices": crypto,
                            }
                        })
                    
                    if articles:
                        _crawl_stats["source"] = "finance_rss"
                        _crawl_stats["count"] = len(articles)
                        return articles, []
        except Exception as e:
            logger.warning(f"Economy sources failed: {e}")

    # ===== 14. Fashion =====
    if "fashion" in topic_key or "style" in topic_key:
        logger.info(f"[{topic}] Trying Fashion sources...")
        
        try:
            if API_CLIENTS_AVAILABLE:
                client = FashionClient()
                trends = client.get_fashion_trends(limit=15)
                
                if trends:
                    articles = []
                    
                    for i, article in enumerate(trends[:3]):
                        text_parts = []
                        text_parts.append(f"👗 {article.get('title', 'Fashion Trend')}\n\n")
                        
                        if article.get("summary"):
                            text_parts.append(f"{article['summary']}\n\n")
                        
                        # 패션 정보 추출
                        fashion_info = client.extract_fashion_info(article.get("summary", "") + article.get("title", ""))
                        
                        if fashion_info.get("brands"):
                            text_parts.append(f"**Featured Brands:** {', '.join(fashion_info['brands'][:5])}\n")
                        if fashion_info.get("items"):
                            text_parts.append(f"**Key Items:** {', '.join(fashion_info['items'][:5])}\n")
                        if fashion_info.get("colors"):
                            text_parts.append(f"**Colors:** {', '.join(fashion_info['colors'][:5])}\n")
                        
                        text_parts.append("""
## 👗 Styling Deep Dive

Fashion is about personal expression. The key to great style is understanding what works for your body type, lifestyle, and personality.

**Key principles:**
- Proportion is everything - balance fitted pieces with looser ones
- Color coordination elevates any outfit
- Invest in quality basics and build from there

## 🧵 Fabric & Material Guide

Understanding fabrics helps you make better purchasing decisions. Natural fibers like cotton, wool, and silk often last longer than synthetics.

## 🏷️ Brand Heritage

Fashion houses have rich histories that influence their design philosophy. Understanding a brand's heritage helps you find pieces that resonate with your style.

## 📅 Seasonal Transitions

Transitional dressing is an art. Key pieces like light jackets and layerable items help you navigate changing weather with style.
""")
                        
                        full_text = "".join(text_parts)
                        
                        articles.append({
                            "url": article.get("url", ""),
                            "title": article.get("title", "Fashion Trend"),
                            "text": full_text,
                            "description": article.get("summary", "")[:200],
                            "images": [],
                            "og_image": "",
                            "domain": article.get("source", "vogue.com"),
                            "enriched": fashion_info
                        })
                    
                    if articles:
                        _crawl_stats["source"] = "fashion_rss"
                        _crawl_stats["count"] = len(articles)
                        return articles, []
        except Exception as e:
            logger.warning(f"Fashion sources failed: {e}")

    # ===== 15. Parenting =====
    if "parenting" in topic_key or "baby" in topic_key or "child" in topic_key:
        logger.info(f"[{topic}] Trying Parenting sources...")
        
        try:
            if API_CLIENTS_AVAILABLE:
                client = ParentingClient()
                parenting_articles = client.get_parenting_articles(limit=15)
                
                if parenting_articles:
                    articles = []
                    
                    for i, article in enumerate(parenting_articles[:3]):
                        text_parts = []
                        text_parts.append(f"👶 {article.get('title', 'Parenting Guide')}\n\n")
                        
                        if article.get("summary"):
                            text_parts.append(f"{article['summary']}\n\n")
                        
                        # 연령 정보 추출
                        age_info = client.extract_age_info(article.get("summary", "") + article.get("title", ""))
                        
                        if age_info.get("age_mentioned"):
                            text_parts.append(f"**Age Group:** {age_info['age_mentioned']}\n")
                        if age_info.get("developmental_stage"):
                            text_parts.append(f"**Stage:** {age_info['developmental_stage']}\n")
                        
                        text_parts.append("""
## 👶 Developmental Understanding

Children develop at different rates. Milestones are guidelines, not deadlines. Consult professionals if you have concerns, but avoid unnecessary comparison anxiety.

**Key principles:**
- Play is learning - what looks like "just playing" is crucial developmental work
- Consistency provides security - children thrive with predictable routines
- Different children learn differently

## 📚 Educational Approaches

Learning happens everywhere, not just in formal settings. Everyday activities offer rich learning opportunities.

## 💪 Practical Strategies

- Self-care enables better parenting
- Ask for help - parenting isn't meant to be done in isolation
- Good enough is good enough - perfectionism creates stress for everyone

## ❤️ Connection Focus

Quality of attention matters more than quantity of time. Fully present moments create stronger bonds than distracted hours.
""")
                        
                        full_text = "".join(text_parts)
                        
                        articles.append({
                            "url": article.get("url", ""),
                            "title": article.get("title", "Parenting Guide"),
                            "text": full_text,
                            "description": article.get("summary", "")[:200],
                            "images": [],
                            "og_image": "",
                            "domain": "parents.com",
                            "enriched": age_info
                        })
                    
                    if articles:
                        _crawl_stats["source"] = "parenting_rss"
                        _crawl_stats["count"] = len(articles)
                        return articles, []
        except Exception as e:
            logger.warning(f"Parenting sources failed: {e}")

    # ===== 16. Coffee =====
    if "coffee" in topic_key or "cafe" in topic_key or "k-cafe" in topic_key:
        logger.info(f"[{topic}] Trying Coffee sources...")
        
        try:
            if API_CLIENTS_AVAILABLE:
                client = CoffeeClient()
                coffee_articles = client.get_coffee_articles(limit=15)
                
                if coffee_articles:
                    articles = []
                    
                    for i, article in enumerate(coffee_articles[:3]):
                        text_parts = []
                        text_parts.append(f"☕ {article.get('title', 'Coffee Article')}\n\n")
                        
                        if article.get("summary"):
                            text_parts.append(f"{article['summary']}\n\n")
                        
                        # 커피 정보 추출
                        coffee_info = client.extract_coffee_info(article.get("summary", "") + article.get("title", ""))
                        
                        if coffee_info.get("origins"):
                            origins_str = ', '.join([o['en'] for o in coffee_info['origins']])
                            origins_ko = ', '.join([o['ko'] for o in coffee_info['origins']])
                            text_parts.append(f"**Origins:** {origins_str} ({origins_ko})\n")
                        if coffee_info.get("methods"):
                            methods_str = ', '.join([m['en'] for m in coffee_info['methods']])
                            text_parts.append(f"**Brew Methods:** {methods_str}\n")
                        if coffee_info.get("flavors"):
                            flavors_str = ', '.join([f['en'] for f in coffee_info['flavors']])
                            text_parts.append(f"**Flavor Notes:** {flavors_str}\n")
                        
                        # ===== 확장된 내용 (2배) =====
                        
                        text_parts.append("""

## ☕ Bean Deep Dive

Coffee beans vary dramatically based on origin, variety, and processing method. Understanding these differences helps you find your perfect cup.

**Single-origin coffees** showcase terroir - the unique characteristics of where they're grown. The soil, altitude, climate, and processing all contribute to the final flavor profile.

**Blends** combine beans from different origins to create balanced, consistent flavor profiles. Master roasters carefully select complementary beans to achieve specific taste goals.

### Processing Methods

The way coffee cherries are processed significantly affects the final taste:

- **Washed (Wet) Process:** Produces cleaner, brighter cups with more pronounced acidity. The fruit is removed before drying, allowing the bean's inherent characteristics to shine through.

- **Natural (Dry) Process:** Creates fruitier, more complex flavors with heavier body. The cherries dry intact, allowing the fruit sugars to infuse into the bean.

- **Honey Process:** Falls between washed and natural. Some fruit remains during drying, creating sweetness while maintaining clarity.

- **Anaerobic Fermentation:** A newer technique where cherries ferment in oxygen-free environments, producing unique, often wine-like flavors.

## 🔥 Roasting Insights

The roasting process transforms green coffee into the aromatic beans we know and love. Time, temperature, and airflow all influence the final product.

**Light Roasts:**
- Preserve origin characteristics
- Higher acidity, more complex flavors
- Best for pour-over and filter methods
- Showcase floral, fruity, and tea-like notes

**Medium Roasts:**
- Balance between origin and roast flavors
- Versatile for many brewing methods
- Sweet spot for most drinkers
- Caramel and nutty notes emerge

**Dark Roasts:**
- Emphasize roast flavors over origin
- Lower acidity, fuller body
- Traditional espresso roasts
- Chocolate, smoky, and bold characteristics

### Freshness Matters

Coffee is best consumed within 2-4 weeks of roasting. Peak flavor often occurs 7-14 days post-roast, allowing gases to escape while flavors remain vibrant.

**Tips for maintaining freshness:**
- Store in airtight containers away from light
- Avoid refrigeration (causes condensation)
- Buy whole beans and grind before brewing
- Check roast dates when purchasing

## 🫖 Brewing Methods

Different brewing methods highlight different aspects of coffee. Understanding each helps you maximize enjoyment.

### Pour-Over (V60, Chemex, Kalita)
- **Characteristics:** Clean, clear cups emphasizing complexity
- **Best for:** Light to medium roasts, fruity coffees
- **Tips:** Consistent pour rate, appropriate water temperature (195-205°F)

### French Press (Immersion)
- **Characteristics:** Full-bodied cups with more oils and sediment
- **Best for:** Medium to dark roasts, chocolatey coffees
- **Tips:** Coarse grind, 4-minute steep time, proper plunge technique

### Espresso
- **Characteristics:** Concentrated, intense flavor with crema
- **Best for:** Medium-dark roasts designed for espresso
- **Tips:** Fresh beans, proper dosing, consistent tamping

### Cold Brew
- **Characteristics:** Smooth, low-acidity, naturally sweet
- **Best for:** Any roast level, especially those with chocolate/nut notes
- **Tips:** 12-24 hour steep time, coarse grind, cold filtered water

### AeroPress
- **Characteristics:** Versatile, clean yet full-bodied
- **Best for:** Experimentation with any coffee type
- **Tips:** Many recipes available, great for travel

## 💧 Water Quality

Water makes up 98% of your coffee. Its quality directly affects extraction and taste.

**Ideal water characteristics:**
- Neutral pH (7.0)
- Mineral content: 50-175 ppm TDS
- Free from chlorine and off-odors
- Not too soft (poor extraction) or hard (scale buildup)

Consider filtered water if your tap water has noticeable taste or odor.

## ⚙️ Grinding Fundamentals

A quality grinder is often more impactful than upgrading your brewer. Consistent grind size ensures even extraction.

**Grind sizes by method:**
- **Extra Coarse:** Cold brew
- **Coarse:** French press, percolator
- **Medium-Coarse:** Chemex, Clever Dripper
- **Medium:** Drip machines, pour-over
- **Medium-Fine:** AeroPress, cone filters
- **Fine:** Espresso, Moka pot
- **Extra Fine:** Turkish coffee

**Burr vs Blade grinders:**
- Burr grinders produce consistent particle sizes
- Blade grinders create uneven particles leading to inconsistent extraction
- Investment in a good burr grinder pays dividends in cup quality

## 🍰 Perfect Pairings

Coffee pairs beautifully with food when flavors complement each other.

**Light, fruity coffees:** Pair with pastries, fruit tarts, light breakfast items
**Medium, balanced coffees:** Versatile - works with most foods
**Dark, bold coffees:** Stand up to chocolate, nuts, rich desserts

**Breakfast pairings:**
- Croissants and medium roast
- Fruit and yogurt with Ethiopian natural
- Eggs and toast with balanced blend

## 🌍 Coffee Culture Around the World

Coffee culture varies significantly by region:

**Italy:** Espresso standing at the bar, quick social ritual
**Ethiopia:** Elaborate coffee ceremonies with incense
**Japan:** Precision pour-over, kissaten culture
**Korea (K-Cafe):** Instagrammable spaces, specialty drinks
**Australia:** Flat whites, high-quality third-wave culture
**USA:** Diverse from diner coffee to specialty roasters

## ☕ K-Cafe Culture

Korean café culture has become a global phenomenon, known for:

- **Aesthetic spaces:** Design-forward interiors perfect for photos
- **Innovative drinks:** Unique flavor combinations and presentations
- **Experience focus:** Cafes as destinations, not just coffee stops
- **Quality ingredients:** Premium beans and house-made syrups
- **Dessert integration:** Elaborate pastries and treats alongside coffee

Popular K-Cafe drinks:
- Dalgona Coffee (whipped instant coffee)
- Einspanner (Vienna-style coffee)
- Dirty Coffee (espresso over milk)
- Specialty lattes with unique flavors

## 📊 Choosing Your Equipment

**For beginners:**
- Start with a simple pour-over setup (V60 or Chemex)
- Invest in a decent burr grinder
- Use a kitchen scale for consistency
- Kettle with temperature control helps but isn't essential

**For enthusiasts:**
- Multiple brewing methods to suit different beans
- High-quality grinder (the most important upgrade)
- Precision kettle with gooseneck spout
- Proper storage containers

**For home espresso:**
- Entry-level espresso machines start around $200-300
- Quality grinders for espresso cost $150+
- Accessories: tamper, distributor, scale
- Learning curve is steep but rewarding
""")
                        
                        full_text = "".join(text_parts)
                        
                        articles.append({
                            "url": article.get("url", ""),
                            "title": article.get("title", "Coffee Article"),
                            "text": full_text,
                            "description": article.get("summary", "")[:200],
                            "images": [],
                            "og_image": "",
                            "domain": "sprudge.com",
                            "enriched": coffee_info
                        })
                    
                    if articles:
                        _crawl_stats["source"] = "coffee_rss"
                        _crawl_stats["count"] = len(articles)
                        return articles, []
        except Exception as e:
            logger.warning(f"Coffee sources failed: {e}")
            
    # ===== 일반 RSS (폴백) =====
    logger.info(f"[{topic}] Trying RSS feeds as fallback...")
    
    feeds = RSS_FEEDS.get(topic_key, [])
    
    # 주제에 맞는 피드가 없으면 유사 주제 피드 사용
    if not feeds:
        for key in RSS_FEEDS:
            if key in topic_key or topic_key in key:
                feeds = RSS_FEEDS[key]
                break
    
    # 여전히 없으면 일반 뉴스 피드
    if not feeds:
        feeds = [
            "https://www.theverge.com/rss/index.xml",
            "https://techcrunch.com/feed/",
            "https://www.wired.com/feed/rss",
            "https://feeds.arstechnica.com/arstechnica/technology-lab",
            "https://www.engadget.com/rss.xml",
        ]
    
    request_count = 60
    _crawl_stats["requested"] = request_count
    
    all_articles = []
    for feed_url in feeds:
        try:
            articles = fetch_rss_articles(feed_url, max_articles=15)
            all_articles.extend(articles)
            if len(all_articles) >= request_count:
                break
        except Exception as e:
            logger.debug(f"RSS feed failed: {feed_url} - {e}")
            continue
    
    _crawl_stats["received"] = len(all_articles)
    logger.info(f"[{topic}] RSS fallback: got {len(all_articles)} articles from {len(feeds)} feeds")
    
    if all_articles:
        # 정보 추출 + 내용 확장
        for article in all_articles[:10]:
            # 정보 추출 (EXTRACTOR_AVAILABLE 확인)
            if EXTRACTOR_AVAILABLE:
                try:
                    article = enrich_article(article, topic)
                except:
                    pass
            
            expand_article_content(article, topic)
            article["goods_keywords"] = generate_search_keywords(article, topic)
        
        _crawl_stats["source"] = "rss_fallback"
        _crawl_stats["count"] = min(len(all_articles), 10)
        return all_articles[:10], []

    # ===== 웹 검색 (최후의 폴백) =====
    logger.info(f"[{topic}] Trying web search as last resort...")
    
    topic_name = topic.replace("-", " ")
    queries = [
        f"{topic_name} latest news 2024",
        f"{topic_name} trends",
        f"{topic_name} guide",
        f"best {topic_name} review",
    ]
    
    request_count = 30
    _crawl_stats["requested"] = request_count
    
    all_urls = []
    for query in queries:
        try:
            urls = search_google(query, num_results=10)
            all_urls.extend(urls)
        except:
            continue
    
    all_urls = list(set(all_urls))[:request_count]
    
    web_articles = []
    for url in all_urls[:15]:
        try:
            article = crawl_web_page(url)
            if article and article.get("text") and len(article.get("text", "")) > 200:
                # 정보 추출
                if EXTRACTOR_AVAILABLE:
                    try:
                        article = enrich_article(article, topic)
                    except:
                        pass
                
                expand_article_content(article, topic)
                article["goods_keywords"] = generate_search_keywords(article, topic)
                web_articles.append(article)
                
                if len(web_articles) >= 6:
                    break
        except:
            continue
    
    _crawl_stats["received"] = len(web_articles)
    logger.info(f"[{topic}] Web search: got {len(web_articles)} articles")
    
    if web_articles:
        _crawl_stats["source"] = "web_search"
        _crawl_stats["count"] = len(web_articles)
        return web_articles, []

    # 진짜 아무것도 없으면
    logger.warning(f"[{topic}] ❌ No articles found from any source")
    _crawl_stats["source"] = "none"
    _crawl_stats["count"] = 0
    return [], []
