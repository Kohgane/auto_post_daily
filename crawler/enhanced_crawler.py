# -*- coding: utf-8 -*-
"""Enhanced crawler with multiple sources - 크롤링 3배, 내용 2배"""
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
    return _crawl_stats.copy()


# ===== 개인 리뷰 크롤링 =====

def fetch_reddit_reviews(query: str, limit: int = 5) -> List[Dict]:
    """Reddit에서 리뷰 가져오기"""
    reviews = []
    try:
        search_url = f"https://www.reddit.com/search.json?q={quote_plus(query)}&sort=relevance&limit={limit * 2}"
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        resp = requests.get(search_url, headers=headers, timeout=10)
        
        if resp.status_code == 200:
            data = resp.json()
            for post in data.get("data", {}).get("children", []):
                post_data = post.get("data", {})
                selftext = post_data.get("selftext", "")
                if len(selftext) > 100 and "[removed]" not in selftext:
                    reviews.append({
                        "source": "Reddit",
                        "subreddit": f"r/{post_data.get('subreddit', '')}",
                        "text": selftext[:1000],
                    })
                    if len(reviews) >= limit:
                        break
    except Exception as e:
        logger.debug(f"Reddit fetch failed: {e}")
    return reviews


def fetch_letterboxd_reviews(movie_title: str, limit: int = 3) -> List[Dict]:
    """Letterboxd에서 영화 리뷰 가져오기"""
    reviews = []
    try:
        search_query = re.sub(r'[^a-z0-9\-]', '', movie_title.lower().replace(" ", "-"))
        url = f"https://letterboxd.com/film/{search_query}/reviews/by/activity/"
        headers = {"User-Agent": "Mozilla/5.0"}
        resp = requests.get(url, headers=headers, timeout=10)
        
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, "html.parser")
            for item in soup.select(".film-detail-content .body-text")[:limit * 2]:
                text = item.get_text(strip=True)
                if len(text) > 50:
                    reviews.append({"source": "Letterboxd", "text": text[:800]})
                    if len(reviews) >= limit:
                        break
    except Exception as e:
        logger.debug(f"Letterboxd fetch failed: {e}")
    return reviews


def get_mixed_reviews(title: str, artist_or_director: str = "", is_movie: bool = False, limit: int = 3) -> List[Dict]:
    """여러 소스에서 리뷰 믹스"""
    all_reviews = []
    query = f"{title} {artist_or_director}".strip()
    
    if is_movie:
        all_reviews = fetch_letterboxd_reviews(title, 2) + fetch_reddit_reviews(f"{query} movie review", 2)
    else:
        all_reviews = fetch_reddit_reviews(f"{query} song review", 3)
    
    random.shuffle(all_reviews)
    return all_reviews[:limit]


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
    
    TOPIC_KEYWORDS = {
        "music": [("헤드폰", "headphones"), ("블루투스 스피커", "bluetooth speaker")],
        "movie": [("영화 포스터", "movie poster"), ("블루레이", "blu-ray")],
        "fitness": [("운동복", "workout clothes"), ("요가매트", "yoga mat")],
        "parenting": [("육아용품", "baby products"), ("유아도서", "children books")],
        "pets": [("강아지사료", "dog food"), ("고양이장난감", "cat toys")],
        "coffee": [("커피원두", "coffee beans"), ("에스프레소머신", "espresso machine")],
        "it-tech": [("스마트폰", "smartphone"), ("노트북", "laptop")],
        "blockchain": [("비트코인", "bitcoin"), ("하드웨어월렛", "hardware wallet")],
        "economy": [("재테크도서", "finance book"), ("주식투자", "stock trading")],
    }
    
    for key, kws in TOPIC_KEYWORDS.items():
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
                    tagline = details.get("tagline", "")
                    budget = details.get("budget", 0)
                    revenue = details.get("revenue", 0)
                    
                    is_korean = bool(re.search(r'[가-힣]', title))
                    style_idx = i % 3
                    
                    text_parts = []
                    
                    # 인트로 (확장)
                    intro = f"🎬 {title} ({year})\n\n"
                    if style_idx == 0:
                        intro += f"Today we're diving deep into '{title}', a {year} release that has captured hearts worldwide. This isn't just another movie - it's an experience that stays with you long after the credits roll.\n\n"
                        intro += f"From the opening scene, you can tell this is something special. The atmosphere is perfectly crafted, drawing you into its world within minutes. Every scene is designed to evoke specific emotions, and the pacing keeps you engaged throughout.\n\n"
                        intro += f"What sets '{title}' apart is the attention to detail in every aspect. The cinematography is stunning, performances are top-notch, and the story keeps you guessing until the end. This is filmmaking at its finest.\n\n"
                        intro += f"I went into this with high expectations, and it exceeded every single one of them. It's rare to find a film that delivers on all fronts like this one does."
                    elif style_idx == 1:
                        intro += f"Have you watched '{title}' yet? If not, you're seriously missing out. Released in {year}, this film has become essential viewing for cinema lovers everywhere.\n\n"
                        intro += f"I went into this movie with sky-high expectations, and I was absolutely not disappointed. In fact, it exceeded everything I had hoped for and then some.\n\n"
                        intro += f"The storytelling is masterful, weaving together multiple threads into a cohesive and emotionally resonant narrative that stays with you for days. This deserves to be experienced on the biggest screen with the best sound system possible.\n\n"
                        intro += f"Every technical aspect has been carefully considered to create maximum impact. This is clearly the work of filmmakers who deeply care about their craft."
                    else:
                        intro += f"Let me introduce you to one of the best films of {year}: '{title}'. I discovered this gem recently and immediately knew I had to share it with everyone.\n\n"
                        intro += f"What makes this movie so compelling is its ability to balance entertainment with substance. It never talks down to its audience but also doesn't sacrifice accessibility.\n\n"
                        intro += f"The filmmakers have crafted something that works on multiple levels - it's thrilling, thought-provoking, and emotionally satisfying all at once. That's incredibly difficult to achieve.\n\n"
                        intro += f"A friend recommended this to me and I'm so grateful they did. Now I'm passing that recommendation along to you."
                    text_parts.append(intro)
                    
                    if tagline:
                        text_parts.append(f'\n\n📝 "{tagline}"\n')
                    
                    # 장르 (확장)
                    if genres:
                        genre_text = f"\n\n📂 Genre: {genres}\n\n"
                        genre_text += f"As a {genres} film, '{title}' hits all the right notes while bringing something fresh to the table. The genre elements are used skillfully to enhance rather than define the story.\n\n"
                        genre_text += f"What I appreciate most is how the film respects genre conventions while also subverting expectations at key moments. This keeps the viewing experience exciting and unpredictable.\n\n"
                        genre_text += f"Fans of {genres.split(',')[0].strip() if genres else 'this genre'} will find plenty to love here, but the appeal extends far beyond genre enthusiasts. It's accessible to anyone who appreciates good storytelling."
                        text_parts.append(genre_text)
                    
                    # 줄거리 (확장)
                    if overview:
                        plot_text = f"\n\n📖 Synopsis\n\n{overview}\n\n"
                        plot_text += f"The premise might sound familiar on paper, but the execution is anything but ordinary. The story unfolds in surprising ways that keep you engaged from start to finish.\n\n"
                        plot_text += f"Without giving away too much, I can say there are several twists that genuinely caught me off guard. But these aren't cheap surprises - they're earned through careful storytelling and character development.\n\n"
                        plot_text += f"The narrative structure is particularly impressive. The way information is revealed keeps you invested in unraveling the mystery alongside the characters."
                        text_parts.append(plot_text)
                    
                    # 감독 (확장)
                    if director:
                        dir_text = f"\n\n🎥 Director: {director}\n\n"
                        dir_text += f"Under {director}'s direction, every frame feels intentional and meaningful. This is a director who understands visual storytelling at its deepest level.\n\n"
                        dir_text += f"The directorial choices throughout are consistently excellent. From camera angles to editing rhythm, everything contributes to the overall impact.\n\n"
                        dir_text += f"{director} has created something that will be studied and discussed for years. If you've enjoyed their previous work, this will not disappoint. If you're new to their filmography, this is an excellent starting point."
                        text_parts.append(dir_text)
                    
                    # 출연진 (확장)
                    if cast:
                        actors = [a.strip() for a in cast.split(",")]
                        first_actor = actors[0] if actors else ""
                        
                        cast_text = f"\n\n⭐ Cast: {cast}\n\n"
                        cast_text += f"The ensemble delivers performances that elevate the material to new heights. Every actor seems perfectly suited to their role.\n\n"
                        if first_actor:
                            cast_text += f"{first_actor} is absolutely phenomenal in the lead role. This is a career-defining performance showcasing incredible range and emotional depth.\n\n"
                        cast_text += f"Even the smaller roles are filled with talented performers who make every scene count. There's not a weak link in the entire cast. The chemistry between performers is electric."
                        text_parts.append(cast_text)
                    
                    # 기술적 분석 (확장)
                    tech_text = "\n\n🎞 Technical Excellence\n\n"
                    tech_text += f"The technical aspects of '{title}' are nothing short of impressive. From cinematography to sound design, every element has been crafted with care and expertise.\n\n"
                    tech_text += f"The visual composition is stunning - every shot could be framed and hung on a wall. The use of color and light adds layers of meaning to the narrative.\n\n"
                    tech_text += f"The sound design deserves special mention. It creates an immersive atmosphere that pulls you deeper into the story. Combined with the score, the audio experience is exceptional.\n\n"
                    tech_text += f"The editing is particularly impressive. The rhythm of the film feels organic, building tension and releasing it at exactly the right moments."
                    text_parts.append(tech_text)
                    
                    # 평점
                    if rating:
                        rate_text = f"\n\n📊 Rating: {rating}/10\n\n"
                        rate_text += f"The {rating}/10 rating is well-deserved. This film earns every point through excellent filmmaking across the board.\n\n"
                        rate_text += f"Personally, I might even rate it slightly higher. It's one of those films that grows on you with each viewing."
                        text_parts.append(rate_text)
                    
                    # 런타임
                    if runtime:
                        text_parts.append(f"\n\n⏱ Runtime: {runtime}\n\nThe pacing is perfect - despite the runtime, there's never a dull moment. Time flies when you're this engaged.")
                    
                    # 흥행
                    if budget > 0 or revenue > 0:
                        box_text = "\n\n💰 Box Office\n\n"
                        if budget > 0:
                            box_text += f"With a budget of ${budget/1000000:.0f}M, "
                        if revenue > 0:
                            box_text += f"the film earned ${revenue/1000000:.0f}M worldwide. "
                            if budget > 0 and revenue > budget * 2:
                                box_text += f"That's an impressive return proving quality filmmaking can be commercially successful."
                        text_parts.append(box_text)
                    
                    # 개인 리뷰
                    try:
                        personal_reviews = get_mixed_reviews(title_original or title, director, True, 2)
                        if personal_reviews:
                            review_text = "\n\n💬 What Viewers Are Saying\n\n"
                            for review in personal_reviews:
                                r_text = re.sub(r'\s+', ' ', review.get("text", "")[:400]).strip()
                                if r_text:
                                    review_text += f'"{r_text}..."\n— {review.get("source", "Viewer")}\n\n'
                            text_parts.append(review_text)
                    except:
                        pass
                    
                    # 영화적 영향력
                    influence_text = "\n\n🌟 Cinematic Impact\n\n"
                    influence_text += f"'{title}' represents a significant moment in cinema. The storytelling techniques used here have influenced many filmmakers since.\n\n"
                    influence_text += f"You can see echoes of this film's influence in many recent releases. That's the mark of truly groundbreaking cinema - it shapes the art form itself.\n\n"
                    influence_text += f"Film students will study this as an example of exceptional filmmaking for years to come."
                    text_parts.append(influence_text)
                    
                    # 개인적 연결
                    personal_text = "\n\n💭 Personal Connection\n\n"
                    personal_text += f"There's something deeply personal about how '{title}' connects with viewers. The themes are universal yet feel intimate.\n\n"
                    personal_text += f"I've found myself thinking about this film long after the credits rolled. Certain scenes stay with you - that's the power of great filmmaking.\n\n"
                    personal_text += f"Whether you're looking for entertainment, emotional catharsis, or food for thought, this film delivers."
                    text_parts.append(personal_text)
                    
                    # 시네마토그래피
                    cinema_text = "\n\n📸 Cinematography\n\n"
                    cinema_text += f"The cinematography deserves special attention. Every frame is composed with purpose and beauty.\n\n"
                    cinema_text += f"The use of light and shadow creates atmosphere that enhances every scene. The camera movements are deliberate, drawing your eye exactly where it needs to be.\n\n"
                    cinema_text += f"There are shots that will stay with you. The visual storytelling is masterful."
                    text_parts.append(cinema_text)
                    
                    # 사운드트랙
                    score_text = "\n\n🎵 Soundtrack\n\n"
                    score_text += f"The musical score perfectly complements the visuals. It enhances emotional moments without being overbearing.\n\n"
                    score_text += f"There are themes that recur throughout, building familiarity and emotional resonance. The composer understands exactly when to be present and when to step back.\n\n"
                    score_text += f"I've found myself seeking out the soundtrack separately - it's that good."
                    text_parts.append(score_text)
                    
                    # 재시청 가치
                    rewatch_text = "\n\n🔄 Rewatch Value\n\n"
                    rewatch_text += f"'{title}' is absolutely worth watching more than once. There are details you'll catch on subsequent viewings.\n\n"
                    rewatch_text += f"First watch gives you the story. Second watch reveals the craft. Each viewing offers something new.\n\n"
                    rewatch_text += f"I've already watched it multiple times and I'm not done finding new things to appreciate."
                    text_parts.append(rewatch_text)
                    
                    # 추천 대상
                    recommend_text = "\n\n👥 Who Should Watch\n\n"
                    recommend_text += f"'{title}' will appeal to:\n\n"
                    recommend_text += f"• Fans of {genres.split(',')[0].strip() if genres else 'great cinema'} - essential viewing\n"
                    recommend_text += f"• Anyone who appreciates strong storytelling\n"
                    recommend_text += f"• Viewers looking for substance with entertainment\n"
                    recommend_text += f"• Film enthusiasts studying the craft\n\n"
                    recommend_text += f"Basically, if you love movies, this one's for you."
                    text_parts.append(recommend_text)
                    
                    # 트레일러
                    if trailer_url:
                        text_parts.append(f"\n\n🎬 Trailer\n\nWatch: {trailer_url}")
                    
                    # 최종 평가
                    verdict = f"\n\n🎯 Final Verdict\n\n"
                    verdict += f"'{title}' is a must-watch. It's rare to find a film that excels in every department, but this one does.\n\n"
                    verdict += f"Whether you're a casual viewer or dedicated cinephile, there's something here for you. I highly recommend watching as soon as possible.\n\n"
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
            logger.warning(f"TMDB fetch failed: {e}")
            import traceback
            traceback.print_exc()

    # ===== 2. 음악 주제 - YouTube (36개 시도) =====
    if "music" in topic_key or "song" in topic_key:
        logger.info(f"[{topic}] Trying YouTube music fetch...")
        
        try:
            from config.my_music import get_random_tracks, get_track_with_details, get_track_count
            
            total_tracks = get_track_count()
            logger.info(f"[{topic}] Total tracks: {total_tracks}")
            
            request_count = 36
            _crawl_stats["requested"] = request_count
            
            tracks = get_random_tracks(request_count)
            _crawl_stats["received"] = len(tracks)
            logger.info(f"[{topic}] Requested {request_count}, got {len(tracks)} tracks")
            
            if tracks:
                articles = []
                for i, track in enumerate(tracks[:3]):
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
                    
                    # OST 정보 확인
                    ost_info = None
                    combined_text = f"{title} {description_text} {' '.join(tags)}".lower()
                    ost_keywords = ["ost", "soundtrack", "original soundtrack", "motion picture", "from the movie", "from the film"]
                    
                    if any(kw in combined_text for kw in ost_keywords):
                        ost_info = {"detected": True}
                        # 영화 제목 추출 시도
                        patterns = [
                            r'from\s+["\']?([^"\']+)["\']?',
                            r'([^-–]+)\s*(?:ost|soundtrack)',
                            r'\(([^)]+)\s*(?:ost|soundtrack)\)',
                        ]
                        for pattern in patterns:
                            match = re.search(pattern, combined_text, re.IGNORECASE)
                            if match:
                                movie_name = match.group(1).strip().title()
                                if 3 < len(movie_name) < 40:
                                    ost_info["movie"] = movie_name
                                    break
                    
                    style_idx = i % 3
                    text_parts = []
                    
                    # 인트로 (확장)
                    intro = f"🎵 {artist} - {song_title}\n\n" if artist else f"🎵 {song_title}\n\n"
                    
                    if style_idx == 0:
                        intro += f"Today we're featuring an incredible track that absolutely deserves your full attention. "
                        if artist:
                            intro += f"'{song_title}' by {artist} is the kind of song that grabs you from the very first note and doesn't let go.\n\n"
                        intro += f"I discovered this track recently and it's been on heavy rotation ever since. There's something truly magical about how the melody flows, how the production builds layer by layer, and the emotional resonance it creates.\n\n"
                        intro += f"This isn't just background music - it's a full experience that demands your attention. Every listen reveals new details and subtle touches you might have missed before. It's the kind of song that becomes the soundtrack to important moments in your life.\n\n"
                        intro += f"The production quality is immediately evident from the opening seconds. Every element serves a purpose in the overall sonic landscape."
                    elif style_idx == 1:
                        if artist:
                            intro += f"Have you heard '{song_title}' yet? If not, you're missing out on one of {artist}'s absolute best tracks. This has been generating massive buzz, and it's completely justified.\n\n"
                        intro += f"From the moment you press play, you know you're in for something special. The production is crisp, the melody is infectious, and the overall vibe is just... perfect.\n\n"
                        intro += f"I've played this more times than I can count, and it never gets old. That's the mark of truly great music - it stays fresh no matter how many times you've heard it.\n\n"
                        intro += f"What really sets this apart is the attention to sonic detail. The layering, the dynamics, the way elements come and go - it's masterfully executed."
                    else:
                        intro += f"Let me introduce you to a track that's been absolutely dominating my playlist: "
                        if artist:
                            intro += f"'{song_title}' by {artist}. A friend recommended this and I was completely hooked from the first listen.\n\n"
                        intro += f"You know that feeling when you discover music that just fits perfectly into your life? That's exactly what happened here. It immediately became part of my daily routine.\n\n"
                        intro += f"The more I listen, the more I appreciate the craftsmanship. Every element is carefully placed, every sound serves a purpose. This is music made with intention.\n\n"
                        intro += f"I've shared it with several friends and the response has been universally positive."
                    text_parts.append(intro)
                    
                    # OST 정보 (자연스럽게)
                    if ost_info:
                        ost_text = "\n\n🎬 Featured in Film\n\n"
                        if ost_info.get("movie"):
                            ost_text += f"This track is also featured in '{ost_info['movie']}', adding another layer of emotional depth to its already powerful sound.\n\n"
                            ost_text += f"There's something special about songs that find their way into film soundtracks. The connection between music and visual storytelling creates unforgettable moments that elevate both the movie and the song.\n\n"
                            ost_text += f"If you've seen the film, hearing this track will instantly transport you back to that scene. If you haven't, consider this your invitation to experience it in its full cinematic context.\n\n"
                            ost_text += f"Film soundtracks have a unique power - they become forever linked with the emotions and memories of the scenes they accompany. This is a perfect example."
                        else:
                            ost_text += f"This track has been featured as part of a film soundtrack, which speaks to its cinematic quality and emotional impact.\n\n"
                            ost_text += f"There's a reason filmmakers choose certain songs - they need music that can carry the weight of visual storytelling. This track clearly has that power.\n\n"
                            ost_text += f"Whether you're watching the film or listening independently, the emotional resonance is undeniable."
                        text_parts.append(ost_text)
                    
                    # 아티스트 (확장)
                    if artist:
                        artist_text = f"\n\n🎤 Artist: {artist}\n\n"
                        artist_text += f"{artist} has established themselves as a significant force in contemporary music. Their unique sound and artistic vision have earned them a dedicated global following.\n\n"
                        artist_text += f"What sets {artist} apart is their ability to blend different influences into something cohesive and fresh. You can hear various elements, but the result is unmistakably their signature sound.\n\n"
                        artist_text += f"Their discography is consistently excellent, with each release showing growth while maintaining what fans love. If you enjoy this track, definitely explore their other work.\n\n"
                        artist_text += f"Beyond the music, {artist} brings authenticity that resonates with listeners. In an era of manufactured pop, their genuine creative vision is refreshing."
                        text_parts.append(artist_text)
                    
                    # 곡 분석 (확장)
                    song_text = f"\n\n🎼 Track Analysis\n\n"
                    song_text += f"Let's break down what makes '{song_title}' exceptional. The structure is perfectly crafted, building tension and releasing it at exactly the right moments.\n\n"
                    song_text += f"The production is impeccable. Every element sits perfectly in the mix - nothing fights for space, everything has its place. The low end is punchy, mids are warm, highs sparkle without harshness.\n\n"
                    song_text += f"Melodically, it's instantly memorable without being repetitive. The hook catches you immediately, but verses provide enough variation to keep things interesting.\n\n"
                    song_text += f"The arrangement evolves beautifully, keeping listeners engaged throughout. Subtle details reward repeated listens."
                    text_parts.append(song_text)
                    
                    # 사운드 (확장)
                    sound_text = "\n\n🎚 Sound & Production\n\n"
                    sound_text += f"The sonic quality is exceptional. Whether on studio monitors, headphones, or earbuds, it sounds fantastic.\n\n"
                    sound_text += f"The mix is clean and dynamic, with each element occupying its own carefully carved space. Nothing steps on anything else, yet everything works in harmony.\n\n"
                    sound_text += f"Creative production choices add depth without cluttering the sound. For the best experience, use quality headphones at moderate volume."
                    text_parts.append(sound_text)
                    
                    # 통계
                    if view_count > 0 or like_count > 0:
                        stats_text = "\n\n📊 Popularity\n\n"
                        if view_count >= 1000000:
                            stats_text += f"With over {view_count/1000000:.1f}M views, this has resonated with a massive audience. Numbers like these reflect genuine quality and appeal.\n\n"
                        elif view_count > 0:
                            stats_text += f"Currently at {view_count:,} views and growing steadily. This might still be a hidden gem waiting for wider discovery.\n\n"
                        if like_count >= 1000:
                            stats_text += f"With {like_count/1000:.0f}K likes, the approval is strong. That ratio indicates genuine appreciation."
                        text_parts.append(stats_text)
                    
                    # 태그/장르
                    if tags:
                        tag_text = f"\n\n🏷 Genre: {', '.join(tags[:6])}\n\n"
                        tag_text += f"The genre blend is effective. Various influences are woven together seamlessly into a cohesive whole.\n\n"
                        tag_text += f"If you're a fan of these styles, this will feel both familiar and fresh. It respects conventions while pushing boundaries."
                        text_parts.append(tag_text)
                    
                    # 청취 경험 (확장)
                    listen_text = "\n\n🎧 Listening Experience\n\n"
                    listen_text += f"This works beautifully in many contexts - focused listening, background music, or active engagement.\n\n"
                    listen_text += f"Great for: morning commutes, workouts, creative work, evening wind-down, road trips. The versatility is a strength.\n\n"
                    listen_text += f"No matter my mood or activity, it seems to fit and enhance the moment."
                    text_parts.append(listen_text)
                    
                    # 개인 리뷰
                    try:
                        personal_reviews = get_mixed_reviews(song_title, artist, False, 2)
                        if personal_reviews:
                            review_text = "\n\n💬 What Listeners Say\n\n"
                            for review in personal_reviews:
                                r_text = re.sub(r'\s+', ' ', review.get("text", "")[:400]).strip()
                                if r_text:
                                    source = review.get("source", "Fan")
                                    sub = review.get("subreddit", "")
                                    label = f"{source} ({sub})" if sub else source
                                    review_text += f'"{r_text}..."\n— {label}\n\n'
                            text_parts.append(review_text)
                    except:
                        pass
                    
                    # 음악적 영향력
                    influence_text = "\n\n🌟 Musical Impact\n\n"
                    influence_text += f"'{song_title}' represents more than just a great song - it's a statement about where music is heading.\n\n"
                    influence_text += f"The production techniques here are influencing other artists. Years from now, we'll look back at tracks like this as defining moments."
                    text_parts.append(influence_text)
                    
                    # 개인적 연결
                    personal_text = "\n\n💭 Personal Connection\n\n"
                    personal_text += f"There's something personal about how this connects with listeners. The themes are universal yet intimate.\n\n"
                    personal_text += f"I return to this during different moments, and it hits differently each time. That's the beauty of great music - it grows with you."
                    text_parts.append(personal_text)
                    
                    # 플레이리스트
                    playlist_text = "\n\n📋 Playlist Ideas\n\n"
                    playlist_text += f"'{song_title}' fits many playlist contexts:\n\n"
                    playlist_text += f"• Morning motivation\n• Workout sessions\n• Creative work\n• Evening wind-down\n• Road trip soundtrack\n\n"
                    playlist_text += f"The versatility makes it a playlist essential."
                    text_parts.append(playlist_text)
                    
                    # 유사 추천
                    similar_text = "\n\n🔀 If You Like This\n\n"
                    if artist:
                        similar_text += f"Explore more of {artist}'s catalog - there's plenty of quality waiting.\n\n"
                    similar_text += f"Use this as a jumping-off point to discover related artists. Music discovery is one of life's great pleasures."
                    text_parts.append(similar_text)
                    
                    # 최종 평가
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
            logger.warning(f"YouTube fetch failed: {e}")
            import traceback
            traceback.print_exc()

    # ===== 3. 일반 주제 - RSS (60개 시도) =====
    logger.info(f"[{topic}] Trying RSS feeds...")
    
    try:
        from crawler.rss_crawler import crawl_rss_for_topic
        
        request_count = 60
        _crawl_stats["requested"] = request_count
        
        articles = crawl_rss_for_topic(topic, max_articles=request_count)
        _crawl_stats["received"] = len(articles)
        
        if articles:
            articles = articles[:10]
            _crawl_stats["source"] = "rss"
            _crawl_stats["count"] = len(articles)
            return articles, []
    except Exception as e:
        logger.warning(f"RSS crawl failed: {e}")

    # ===== 4. 폴백 - 웹 검색 (30개 시도) =====
    logger.info(f"[{topic}] Trying web search fallback...")
    
    try:
        from crawler.web_crawler import search_and_crawl
        
        request_count = 30
        _crawl_stats["requested"] = request_count
        
        articles = search_and_crawl(topic, max_results=request_count)
        _crawl_stats["received"] = len(articles)
        
        if articles:
            articles = articles[:6]
            _crawl_stats["source"] = "web"
            _crawl_stats["count"] = len(articles)
            return articles, []
    except Exception as e:
        logger.warning(f"Web search failed: {e}")

    logger.warning(f"[{topic}] No articles found")
    return [], []
