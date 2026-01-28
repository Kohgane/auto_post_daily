"""Enhanced crawler with multiple sources"""
import os
import re
import json
import random
import logging
import requests
from typing import List, Dict, Tuple, Optional
from datetime import datetime
from bs4 import BeautifulSoup
from urllib.parse import quote_plus, urlparse

logger = logging.getLogger(__name__)

_crawl_stats = {}

def get_crawl_stats() -> dict:
    return _crawl_stats


# ===== 개인 리뷰 크롤링 함수들 =====

def fetch_reddit_reviews(query: str, limit: int = 5) -> List[Dict]:
    """Reddit에서 리뷰/의견 가져오기"""
    reviews = []
    
    try:
        search_url = f"https://www.reddit.com/search.json?q={quote_plus(query)}&sort=relevance&limit={limit * 2}"
        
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
        search_query = movie_title.lower().replace(" ", "-").replace(":", "")
        search_query = re.sub(r'[^a-z0-9\-]', '', search_query)
        
        url = f"https://letterboxd.com/film/{search_query}/reviews/by/activity/"
        
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        
        resp = requests.get(url, headers=headers, timeout=10)
        
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, "html.parser")
            review_items = soup.select(".film-detail-content .body-text")
            
            for item in review_items[:limit * 2]:
                text = item.get_text(strip=True)
                
                if len(text) > 50:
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
        artist_slug = artist.lower().replace(" ", "-").replace("'", "")
        artist_slug = re.sub(r'[^a-z0-9\-]', '', artist_slug)
        
        url = f"https://rateyourmusic.com/artist/{artist_slug}"
        
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept-Language": "en-US,en;q=0.9",
        }
        
        resp = requests.get(url, headers=headers, timeout=10)
        
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, "html.parser")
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
        
        if not reviews:
            reddit_reviews = fetch_reddit_reviews(f"{artist} review music", limit)
            for r in reddit_reviews:
                r["source"] = "Reddit Music"
            reviews = reddit_reviews
        
        logger.info(f"RYM: got {len(reviews)} reviews for '{artist}'")
        
    except Exception as e:
        logger.warning(f"RYM fetch failed: {e}")
        reviews = fetch_reddit_reviews(f"{artist} album review", limit)
    
    return reviews


def get_mixed_reviews(title: str, artist_or_director: str = "", is_movie: bool = False, limit: int = 3) -> List[Dict]:
    """여러 소스에서 리뷰 믹스"""
    all_reviews = []
    
    query = f"{title} {artist_or_director}".strip()
    
    if is_movie:
        letterboxd = fetch_letterboxd_reviews(title, limit=2)
        reddit = fetch_reddit_reviews(f"{query} movie review", limit=2)
        all_reviews = letterboxd + reddit
    else:
        rym = fetch_rateyourmusic_reviews(artist_or_director, title, limit=2)
        reddit = fetch_reddit_reviews(f"{query} song review", limit=2)
        all_reviews = rym + reddit
    
    random.shuffle(all_reviews)
    
    return all_reviews[:limit]


def generate_search_keywords(article: dict, topic: str = "") -> List[Tuple[str, str]]:
    """기사 데이터에서 검색어 자동 생성 - (한글, 영어) 튜플 리스트"""
    keywords = []
    
    topic_key = topic.lower().replace(" ", "-").replace("_", "-")
    
    artist = article.get("artist", "")
    song_title = article.get("song_title", "")
    movie_title = article.get("movie_title", "")
    director = article.get("director", "")
    cast = article.get("cast", "")
    genres = article.get("genres", "")
    
    # 음악
    if artist:
        keywords.extend([
            (f"{artist} 앨범", f"{artist} album"),
            (f"{artist} 굿즈", f"{artist} merchandise"),
            (f"{artist} 콘서트", f"{artist} concert"),
            (f"{artist} LP", f"{artist} vinyl"),
        ])
    if song_title and len(song_title) > 3:
        keywords.append((song_title, song_title))
    
    # 영화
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
    
    # 주제별 기본 검색어
    TOPIC_KEYWORDS = {
        "music": [("헤드폰", "headphones"), ("블루투스 스피커", "bluetooth speaker"), ("LP 턴테이블", "vinyl turntable")],
        "movie": [("영화 포스터", "movie poster"), ("블루레이", "blu-ray"), ("홈시어터", "home theater")],
        "fitness": [("운동복", "workout clothes"), ("요가매트", "yoga mat"), ("덤벨", "dumbbells")],
        "parenting": [("육아용품", "baby products"), ("유아도서", "children books"), ("유모차", "stroller")],
        "gaming": [("게이밍 마우스", "gaming mouse"), ("게이밍 키보드", "gaming keyboard"), ("게이밍 헤드셋", "gaming headset")],
        "coffee": [("커피 원두", "coffee beans"), ("에스프레소 머신", "espresso machine"), ("핸드드립", "pour over")],
        "travel": [("캐리어", "luggage"), ("여행가방", "travel bag"), ("여권케이스", "passport holder")],
        "health": [("비타민", "vitamins"), ("건강보조제", "supplements"), ("마사지건", "massage gun")],
        "pets": [("강아지사료", "dog food"), ("고양이장난감", "cat toys"), ("펫용품", "pet supplies")],
        "food": [("요리책", "cookbook"), ("주방용품", "kitchen tools"), ("에어프라이어", "air fryer")],
        "blockchain": [("비트코인", "bitcoin"), ("하드웨어 월렛", "hardware wallet"), ("블록체인 책", "blockchain book")],
        "economy": [("재테크 도서", "finance book"), ("주식 투자", "stock trading"), ("ETF 가이드", "ETF guide")],
        "it-tech": [("스마트폰", "smartphone"), ("노트북", "laptop"), ("스마트워치", "smart watch")],
        "fashion": [("명품 가방", "designer bag"), ("스니커즈", "sneakers"), ("향수", "perfume")],
    }
    
    for key, kws in TOPIC_KEYWORDS.items():
        if key in topic_key:
            keywords.extend(kws[:3])
            break
    
    # 중복 제거
    seen = set()
    result = []
    for item in keywords:
        if isinstance(item, tuple) and len(item) == 2:
            kw_ko, kw_en = item
        else:
            kw_ko = str(item)
            kw_en = str(item)
        
        kw_lower = kw_ko.lower().strip()
        if kw_lower not in seen and len(kw_ko.strip()) >= 2:
            seen.add(kw_lower)
            result.append((kw_ko.strip(), kw_en.strip()))
            if len(result) >= 8:
                break
    
    if not result:
        topic_name = topic.replace("-", " ").title()
        result = [(topic_name, topic_name)]
    
    return result

_crawl_stats = {}

def get_crawl_stats() -> dict:
    """크롤링 통계 반환"""
    return _crawl_stats.copy()


def crawl_for_topic(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """주제별 크롤링"""
    global _crawl_stats
    
    topic_key = topic.lower().replace(" ", "-")
    
    # 통계 초기화
    _crawl_stats = {
        "source": "none",
        "requested": 0,
        "received": 0,
        "count": 0,
    }
    
    # ===== 1. 영화 주제 =====
    if "movie" in topic_key or "film" in topic_key:
        try:
            from config.my_movies import get_random_movies, get_movie_with_details
            
            request_count = 12
            _crawl_stats["requested"] = request_count
            
            movies = get_random_movies(request_count)
            _crawl_stats["received"] = len(movies)
            
            logger.info(f"[{topic}] Requested {request_count}, got {len(movies)} movies")
            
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
                    
                    # 인트로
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
                    
                    if tagline:
                        text_parts.append(f'\n\n📝 "{tagline}"\n')
                    
                    # 장르
                    if genres:
                        genre_text = f"\n\n📂 Genre: {genres}\n\n"
                        genre_text += f"As a {genres} film, '{title}' hits all the right notes while bringing something fresh to the table. "
                        genre_text += f"The genre elements are used skillfully to enhance the story rather than define it."
                        text_parts.append(genre_text)
                    
                    # 줄거리
                    if overview:
                        plot_text = f"\n\n📖 Synopsis\n\n{overview}\n\n"
                        plot_text += f"The premise might sound familiar on paper, but the execution is anything but ordinary. "
                        plot_text += f"The story unfolds in surprising ways, keeping you engaged from start to finish."
                        text_parts.append(plot_text)
                    
                    # 감독
                    if director:
                        dir_text = f"\n\n🎥 Director: {director}\n\n"
                        dir_text += f"Under {director}'s direction, every frame feels intentional and meaningful. "
                        dir_text += f"This is a director who understands visual storytelling at its deepest level.\n\n"
                        dir_text += f"The directorial choices throughout the film are consistently excellent."
                        text_parts.append(dir_text)
                    
                    # 출연진
                    if cast:
                        actors = [a.strip() for a in cast.split(",")]
                        first_actor = actors[0] if actors else ""
                        
                        cast_text = f"\n\n⭐ Cast: {cast}\n\n"
                        cast_text += f"The ensemble cast delivers performances that elevate the material to new heights. "
                        if first_actor:
                            cast_text += f"{first_actor} is absolutely phenomenal in the lead role."
                        text_parts.append(cast_text)
                    
                    # 기술적 분석
                    tech_text = "\n\n🎞 Technical Excellence\n\n"
                    tech_text += f"The technical aspects of '{title}' are nothing short of impressive. "
                    tech_text += f"From cinematography to sound design, every element has been crafted with care.\n\n"
                    tech_text += f"The visual composition is stunning. The use of color and light adds layers of meaning to the narrative."
                    text_parts.append(tech_text)
                    
                    # 평점
                    if rating:
                        rate_text = f"\n\n📊 Rating: {rating}/10\n\n"
                        rate_text += f"The {rating}/10 rating is well-deserved. This film earns every point through excellent filmmaking."
                        text_parts.append(rate_text)
                    
                    # 런타임
                    if runtime:
                        text_parts.append(f"\n\n⏱ Runtime: {runtime}\n\nThe pacing is perfect - never a dull moment.")
                    
                    # 흥행
                    if budget > 0 or revenue > 0:
                        box_text = "\n\n💰 Box Office\n\n"
                        if budget > 0:
                            box_text += f"Budget: ${budget/1000000:.0f}M. "
                        if revenue > 0:
                            box_text += f"Worldwide: ${revenue/1000000:.0f}M."
                        text_parts.append(box_text)
                    
                    # 개인 리뷰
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
                    except:
                        pass
                    
                    # 추가 섹션들
                    influence_text = "\n\n🌟 Cinematic Impact\n\n"
                    influence_text += f"'{title}' represents a significant moment in cinema. "
                    influence_text += f"The storytelling techniques used here have influenced many filmmakers."
                    text_parts.append(influence_text)
                    
                    personal_text = "\n\n💭 Personal Connection\n\n"
                    personal_text += f"There's something deeply personal about how '{title}' connects with viewers. "
                    personal_text += f"The themes it explores are universal yet feel intimate."
                    text_parts.append(personal_text)
                    
                    cinema_text = "\n\n📸 Cinematography\n\n"
                    cinema_text += f"The cinematography in '{title}' deserves special attention. "
                    cinema_text += f"Every frame is composed with purpose and beauty."
                    text_parts.append(cinema_text)
                    
                    score_text = "\n\n🎵 Soundtrack\n\n"
                    score_text += f"The musical score perfectly complements the visuals. "
                    score_text += f"It enhances emotional moments without being overbearing."
                    text_parts.append(score_text)
                    
                    rewatch_text = "\n\n🔄 Rewatch Value\n\n"
                    rewatch_text += f"'{title}' is absolutely worth watching more than once. "
                    rewatch_text += f"There are details you'll catch on subsequent viewings."
                    text_parts.append(rewatch_text)
                    
                    recommend_text = "\n\n👥 Who Should Watch\n\n"
                    recommend_text += f"'{title}' will appeal to fans of {genres.split(',')[0].strip() if genres else 'great cinema'}. "
                    recommend_text += f"Anyone who appreciates strong storytelling will enjoy this."
                    text_parts.append(recommend_text)
                    
                    # 트레일러
                    if trailer_url:
                        text_parts.append(f"\n\n🎬 Trailer\n\nWatch: {trailer_url}")
                    
                    # 최종 평가
                    verdict = f"\n\n🎯 Final Verdict\n\n"
                    verdict += f"'{title}' is a must-watch. It's rare to find a film that excels in every department. "
                    verdict += f"Highly recommended for anyone seeking a memorable cinematic experience."
                    text_parts.append(verdict)
                    
                    full_text = "\n".join(text_parts)
                    
                    # 이미지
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

    # ===== 2. 음악 주제 =====
    if "music" in topic_key or "song" in topic_key:
        logger.info(f"[{topic}] Trying YouTube music fetch...")
        
        try:
            from config.my_music import get_random_tracks, get_track_with_details, get_track_count
            
            total_tracks = get_track_count()
            logger.info(f"[{topic}] Total tracks in playlist: {total_tracks}")
            
            request_count = 12
            _crawl_stats["requested"] = request_count
            
            tracks = get_random_tracks(request_count)
            _crawl_stats["received"] = len(tracks)
            
            logger.info(f"[{topic}] Requested {request_count}, got {len(tracks)} tracks")
            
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
                    
                    if not artist and channel:
                        artist = channel.replace(" - Topic", "").strip()
                    
                    style_idx = i % 3
                    text_parts = []
                    
                    # 인트로
                    if artist:
                        intro = f"🎵 {artist} - {song_title}\n\n"
                    else:
                        intro = f"🎵 {song_title}\n\n"
                    
                    if style_idx == 0:
                        intro += f"Today we're featuring an incredible track that deserves your attention. "
                        if artist:
                            intro += f"'{song_title}' by {artist} is the kind of song that grabs you from the first note.\n\n"
                        intro += f"I discovered this track recently and it's been on repeat ever since. "
                        intro += f"There's something magical about the way the melody flows and the emotional resonance it creates."
                    elif style_idx == 1:
                        if artist:
                            intro += f"Have you heard '{song_title}' yet? If not, you're missing out on one of {artist}'s best tracks.\n\n"
                        intro += f"From the opening seconds, you know you're in for something special. "
                        intro += f"The production is crisp, the melody is infectious, and the vibe is perfect."
                    else:
                        intro += f"Let me introduce you to a track that's been dominating my playlist: "
                        if artist:
                            intro += f"'{song_title}' by {artist}.\n\n"
                        intro += f"A friend recommended this and I was hooked immediately. "
                        intro += f"The more I listen, the more I appreciate its craftsmanship."
                    text_parts.append(intro)
                    
                    # 아티스트
                    if artist:
                        artist_text = f"\n\n🎤 Artist: {artist}\n\n"
                        artist_text += f"{artist} has established themselves as a significant force in contemporary music. "
                        artist_text += f"Their unique sound and artistic vision have earned them a dedicated following worldwide."
                        text_parts.append(artist_text)
                    
                    # 곡 분석
                    song_text = f"\n\n🎼 Track Analysis\n\n"
                    song_text += f"'{song_title}' demonstrates masterful composition and production quality. "
                    song_text += f"The arrangement balances various musical elements to create a cohesive listening experience.\n\n"
                    song_text += f"From a technical standpoint, the production is impeccable. "
                    song_text += f"Every element sits perfectly in the mix."
                    text_parts.append(song_text)
                    
                    # 사운드
                    sound_text = "\n\n🎚 Sound & Production\n\n"
                    sound_text += f"The sonic quality of this track is exceptional. "
                    sound_text += f"Whether you're listening on high-end speakers or earbuds, it sounds great.\n\n"
                    sound_text += f"The mix is clean and balanced, with each element occupying its own space."
                    text_parts.append(sound_text)
                    
                    # 통계
                    if view_count > 0 or like_count > 0:
                        stats_text = "\n\n📊 Popularity\n\n"
                        if view_count >= 1000000:
                            stats_text += f"With over {view_count/1000000:.1f}M views, this track has resonated with a massive audience."
                        elif view_count > 0:
                            stats_text += f"Currently at {view_count:,} views and growing steadily."
                        if like_count >= 1000:
                            stats_text += f" The track has {like_count/1000:.0f}K likes."
                        text_parts.append(stats_text)
                    
                    # 태그
                    if tags:
                        tag_text = f"\n\n🏷 Genre: {', '.join(tags[:6])}\n\n"
                        tag_text += f"The genre blend here is effective. You can hear various influences woven together seamlessly."
                        text_parts.append(tag_text)
                    
                    # 청취 경험
                    listen_text = "\n\n🎧 Listening Experience\n\n"
                    listen_text += f"This track works in many contexts - commuting, working out, creative work, or relaxing. "
                    listen_text += f"The versatility is one of its strengths."
                    text_parts.append(listen_text)
                    
                    # 개인 리뷰
                    try:
                        personal_reviews = get_mixed_reviews(
                            title=song_title,
                            artist_or_director=artist,
                            is_movie=False,
                            limit=2
                        )
                        
                        if personal_reviews:
                            review_text = "\n\n💬 What Listeners Say\n\n"
                            for review in personal_reviews:
                                source = review.get("source", "")
                                subreddit = review.get("subreddit", "")
                                text = review.get("text", "")[:400]
                                text = re.sub(r'\s+', ' ', text).strip()
                                source_label = f"{source} ({subreddit})" if subreddit else source
                                if text:
                                    review_text += f'"{text}..."\n— {source_label}\n\n'
                            text_parts.append(review_text)
                    except:
                        pass
                    
                    # 추가 섹션들
                    influence_text = "\n\n🌟 Musical Impact\n\n"
                    influence_text += f"'{song_title}' represents more than just a great song. "
                    influence_text += f"The production techniques used here are influencing other artists."
                    text_parts.append(influence_text)
                    
                    personal_text = "\n\n💭 Personal Connection\n\n"
                    personal_text += f"There's something personal about how this track connects with listeners. "
                    personal_text += f"The themes are universal yet feel intimate."
                    text_parts.append(personal_text)
                    
                    visual_text = "\n\n🎥 Visuals\n\n"
                    visual_text += f"The visual presentation complements the music perfectly. "
                    visual_text += f"The aesthetic choices enhance the listening experience."
                    text_parts.append(visual_text)
                    
                    live_text = "\n\n🎤 Live Potential\n\n"
                    live_text += f"This song would be incredible in a live setting. "
                    live_text += f"The energy translates perfectly to concert environments."
                    text_parts.append(live_text)
                    
                    playlist_text = "\n\n📋 Playlist Ideas\n\n"
                    playlist_text += f"'{song_title}' fits into many playlist contexts:\n"
                    playlist_text += f"• Morning motivation\n• Workout sessions\n• Creative work\n• Evening wind-down"
                    text_parts.append(playlist_text)
                    
                    similar_text = "\n\n🔀 Similar Tracks\n\n"
                    if artist:
                        similar_text += f"If you enjoy this, explore more of {artist}'s catalog. "
                    similar_text += f"The genre opens up a world of great music to discover."
                    text_parts.append(similar_text)
                    
                    # 최종 평가
                    verdict = f"\n\n🎯 Final Verdict\n\n"
                    verdict += f"'{song_title}' earns my highest recommendation. "
                    verdict += f"It's the kind of track that makes you fall in love with music all over again. "
                    verdict += f"Add it to your playlist - you won't regret it."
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
                    }
                    
                    article_data["goods_keywords"] = generate_search_keywords(article_data, topic)
                    articles.append(article_data)
                
                if articles:
                    logger.info(f"[{topic}] Successfully created {len(articles)} music articles")
                    _crawl_stats = {"source": "youtube", "count": len(articles)}
                    return articles, []
                    
        except Exception as e:
            logger.warning(f"[{topic}] YouTube fetch failed: {e}")
            import traceback
            traceback.print_exc()

    # ===== 3. 일반 주제 - RSS =====
    logger.info(f"[{topic}] Trying RSS feeds...")
    
    try:
        from crawler.rss_crawler import crawl_rss_for_topic
        
        request_count = 20
        _crawl_stats["requested"] = request_count
        
        articles = crawl_rss_for_topic(topic, max_articles=request_count)
        _crawl_stats["received"] = len(articles)
        
        if articles:
            articles = articles[:8]
            _crawl_stats["source"] = "rss"
            _crawl_stats["count"] = len(articles)
            return articles, []
    except Exception as e:
        logger.warning(f"RSS crawl failed: {e}")

    # ===== 4. 폴백 - 웹 검색 =====
    logger.info(f"[{topic}] Trying web search fallback...")
    
    try:
        from crawler.web_crawler import search_and_crawl
        
        request_count = 10
        _crawl_stats["requested"] = request_count
        
        articles = search_and_crawl(topic, max_results=request_count)
        _crawl_stats["received"] = len(articles)
        
        if articles:
            articles = articles[:5]
            _crawl_stats["source"] = "web"
            _crawl_stats["count"] = len(articles)
            return articles, []
    except Exception as e:
        logger.warning(f"Web search failed: {e}")

    logger.warning(f"[{topic}] No articles found from any source")
    return [], []
