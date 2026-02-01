#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Daily Topic - 주제 생성 및 공유
Book 카테고리: 실시간 베스트셀러 + 독서 제품
"""

import os
import json
import random
import requests
import hashlib
from pathlib import Path
from datetime import datetime
from typing import Optional

_log_buffer = []

# ============================================================
# 중복 방지 시스템
# ============================================================

HISTORY_FILE = Path("/tmp/shorts_history.json")


def load_history() -> list:
    """최근 사용한 제품/주제 기록 로드"""
    try:
        if HISTORY_FILE.exists():
            with open(HISTORY_FILE) as f:
                data = json.load(f)
                # 최근 30개만 유지
                return data.get("history", [])[-30:]
    except:
        pass
    return []


def save_history(history: list) -> None:
    """기록 저장"""
    try:
        HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(HISTORY_FILE, "w") as f:
            json.dump({"history": history[-30:]}, f)
    except Exception as e:
        log(f"[HISTORY] Save error: {e}")


def is_duplicate(product_name: str, category: str) -> bool:
    """최근에 사용한 제품인지 확인"""
    history = load_history()
    
    # 제품명 정규화
    normalized = product_name.lower().strip()
    
    # 최근 7개 항목에서 중복 확인
    recent = history[-7:]
    for item in recent:
        if item.get("product", "").lower() == normalized:
            log(f"[HISTORY] ⚠️ Duplicate found: {product_name}")
            return True
        # 같은 카테고리에서 비슷한 제품
        if item.get("category") == category:
            old_product = item.get("product", "").lower()
            # 50% 이상 단어 겹치면 중복으로 처리
            old_words = set(old_product.split())
            new_words = set(normalized.split())
            if old_words and new_words:
                overlap = len(old_words & new_words) / max(len(old_words), len(new_words))
                if overlap > 0.5:
                    log(f"[HISTORY] ⚠️ Similar found: {product_name} ~ {item.get('product')}")
                    return True
    
    return False


def add_to_history(product_name: str, category: str) -> None:
    """기록에 추가"""
    history = load_history()
    history.append({
        "product": product_name,
        "category": category,
        "date": datetime.now().strftime("%Y-%m-%d")
    })
    save_history(history)
    log(f"[HISTORY] ✓ Added: {product_name}")


# ============================================================
# Music 카테고리 동적화
# ============================================================

def get_spotify_track() -> Optional[dict]:
    """Spotify에서 인기곡 가져오기"""
    
    client_id = os.getenv("SPOTIFY_CLIENT_ID")
    client_secret = os.getenv("SPOTIFY_CLIENT_SECRET")
    
    if not client_id or not client_secret:
        log("[MUSIC] Spotify credentials not found")
        return None
    
    try:
        # 토큰 얻기
        import base64
        auth = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
        
        token_r = requests.post(
            "https://accounts.spotify.com/api/token",
            headers={"Authorization": f"Basic {auth}"},
            data={"grant_type": "client_credentials"},
            timeout=10
        )
        
        if token_r.status_code != 200:
            log(f"[MUSIC] Spotify token error: {token_r.status_code}")
            return None
        
        token = token_r.json().get("access_token")
        
        # 인기 플레이리스트에서 트랙 가져오기
        # Global Top 50
        playlist_ids = [
            "37i9dQZF1DXcBWIGoYBM5M",  # Today's Top Hits
            "37i9dQZF1DX0XUsuxWHRQd",  # RapCaviar
            "37i9dQZF1DX4JAvHpjipBk",  # New Music Friday
            "37i9dQZF1DWXRqgorJj26U",  # Rock Classics
            "37i9dQZF1DX4sWSpwq3LiO",  # Peaceful Piano
        ]
        playlist_id = random.choice(playlist_ids)
        
        r = requests.get(
            f"https://api.spotify.com/v1/playlists/{playlist_id}/tracks",
            headers={"Authorization": f"Bearer {token}"},
            params={"limit": 20},
            timeout=10
        )
        
        if r.status_code == 200:
            tracks = r.json().get("items", [])
            if tracks:
                track = random.choice(tracks).get("track", {})
                artists = track.get("artists", [])
                artist_name = artists[0].get("name", "Unknown") if artists else "Unknown"
                
                result = {
                    "title": track.get("name", "Unknown"),
                    "artist": artist_name,
                    "genre": "pop",  # Spotify API에서 장르 직접 안 줌
                    "source": "spotify"
                }
                log(f"[MUSIC] Spotify ✓ '{result['title']}' by {result['artist']}")
                return result
                
    except Exception as e:
        log(f"[MUSIC] Spotify error: {str(e)[:50]}")
    
    return None


def build_music_story(track: dict) -> dict:
    """음악 정보로 스토리 동적 생성"""
    
    title = track.get("title", "great song")
    artist = track.get("artist", "")
    
    # 랜덤 시나리오
    scenarios = [
        {
            "scene1": f"person putting on headphones, about to listen to '{title}'",
            "scene2": f"music playing, eyes closed, feeling the beat of '{title}' by {artist}",
            "scene3": "lost in music, slight head movement, pure audio bliss",
            "style": "intimate listening moment, headphones focus",
        },
        {
            "scene1": "morning commute, crowded train, reaching for earbuds",
            "scene2": f"'{title}' playing, world fading away, personal concert",
            "scene3": "arriving at destination, music made the journey perfect",
            "style": "urban commute, personal escape",
        },
        {
            "scene1": "workout starting, putting in wireless earbuds",
            "scene2": f"'{title}' pumping, energy rising, pushing harder",
            "scene3": "workout complete, music made it easier, victory moment",
            "style": "fitness energy, motivation",
        },
        {
            "scene1": "late night, can't sleep, reaching for headphones",
            "scene2": f"'{title}' playing softly, relaxation washing over",
            "scene3": "peaceful state, music therapy working, calm achieved",
            "style": "night time calm, relaxation",
        },
        {
            "scene1": "cooking dinner, putting on speaker",
            "scene2": f"'{title}' filling kitchen, dancing while cooking",
            "scene3": "perfect dinner, perfect music, life is good",
            "style": "home vibes, casual joy",
        },
    ]
    
    scenario = random.choice(scenarios)
    
    # 제품 다양화
    products = [
        ("Wireless Over-Ear Headphones", "wireless over ear headphones noise cancelling"),
        ("True Wireless Earbuds", "true wireless earbuds bluetooth"),
        ("Portable Bluetooth Speaker", "portable bluetooth speaker waterproof"),
        ("Noise Cancelling Earbuds", "noise cancelling earbuds anc"),
        ("Studio Monitor Headphones", "studio monitor headphones professional"),
    ]
    
    product_name, search = random.choice(products)
    
    return {
        "act1": scenario["scene1"],
        "act2": scenario["scene2"],
        "act3": scenario["scene3"],
        "emotion": "music, escape, personal moment",
        "style": scenario["style"],
        "search": search,
        "product_name": product_name,
        "song_title": title,
        "artist": artist,
    }


def get_music_product() -> dict:
    """음악 관련 제품 (다양화)"""
    
    products = [
        {
            "product_name": "Wireless Over-Ear Headphones",
            "search": "wireless over ear headphones bluetooth noise cancelling",
            "act1": "person in noisy environment, craving quiet",
            "act2": "putting on premium headphones, noise cancelling activating",
            "act3": "pure silence, then music, perfect isolation",
            "style": "premium audio, peace",
        },
        {
            "product_name": "True Wireless Earbuds",
            "search": "true wireless earbuds bluetooth anc",
            "act1": "compact case opening, earbuds ready",
            "act2": "wireless freedom, no cables, clean look",
            "act3": "enjoying music anywhere, truly wireless life",
            "style": "minimal, modern, freedom",
        },
        {
            "product_name": "Portable Bluetooth Speaker",
            "search": "portable bluetooth speaker waterproof outdoor",
            "act1": "outdoor gathering, music needed",
            "act2": "compact speaker producing big sound, everyone impressed",
            "act3": "party vibes, music bringing people together",
            "style": "outdoor, social, fun",
        },
        {
            "product_name": "Vinyl Record Player",
            "search": "vinyl record player turntable bluetooth",
            "act1": "browsing vinyl collection, choosing album",
            "act2": "needle dropping, warm analog sound filling room",
            "act3": "sitting back, appreciating music properly, ritual",
            "style": "retro, warm, audiophile",
        },
        {
            "product_name": "Smart Speaker",
            "search": "smart speaker voice assistant alexa google",
            "act1": "voice command, music starting instantly",
            "act2": "hands-free control, smart home vibes",
            "act3": "music throughout the day, seamless integration",
            "style": "smart home, convenience",
        },
        {
            "product_name": "DAC Headphone Amp",
            "search": "dac headphone amplifier portable hifi",
            "act1": "audiophile plugging in DAC to phone",
            "act2": "immediate sound upgrade, details emerging",
            "act3": "hearing things never heard before, worth it",
            "style": "audiophile, upgrade, detail",
        },
    ]
    
    # 중복 체크
    history = load_history()
    recent_products = [h.get("product", "").lower() for h in history[-7:]]
    
    available = [p for p in products if p["product_name"].lower() not in recent_products]
    
    if not available:
        available = products  # 다 썼으면 리셋
    
    return random.choice(available)

def log(msg: str) -> None:
    print(msg)
    _log_buffer.append(msg)


def get_log_buffer() -> list:
    return _log_buffer.copy()


# ============================================================
# Book 관련 함수들
# ============================================================

def get_nyt_bestseller() -> Optional[dict]:
    """NYT 베스트셀러에서 랜덤 책 가져오기"""
    api_key = os.getenv("NYT_API_KEY")
    
    if not api_key:
        log("[BOOK] NYT API key not found")
        return None
    
    try:
        # 베스트셀러 리스트 종류
        lists = [
            "hardcover-fiction",
            "hardcover-nonfiction", 
            "young-adult-hardcover",
            "paperback-nonfiction",
        ]
        chosen_list = random.choice(lists)
        
        log(f"[BOOK] Fetching NYT {chosen_list}...")
        
        r = requests.get(
            f"https://api.nytimes.com/svc/books/v3/lists/current/{chosen_list}.json",
            params={"api-key": api_key},
            timeout=15
        )
        
        if r.status_code == 200:
            books = r.json().get("results", {}).get("books", [])
            if books:
                # 상위 10개 중 랜덤
                book = random.choice(books[:10])
                result = {
                    "title": book.get("title", "Unknown"),
                    "author": book.get("author", "Unknown"),
                    "description": book.get("description", ""),
                    "genre": chosen_list.replace("-", " "),
                    "source": "nyt"
                }
                log(f"[BOOK] NYT ✓ {result['title']} by {result['author']}")
                return result
        else:
            log(f"[BOOK] NYT API error: {r.status_code}")
            
    except Exception as e:
        log(f"[BOOK] NYT error: {str(e)[:50]}")
    
    return None


def get_open_library_book() -> Optional[dict]:
    """Open Library에서 인기 책 가져오기 - 필터링 강화"""
    
    subjects = [
        "bestseller", "classic_literature", "fantasy", 
        "mystery", "science_fiction", "romance", 
        "thriller", "adventure", "historical_fiction"
    ]
    subject = random.choice(subjects)
    
    try:
        log(f"[BOOK] Fetching Open Library {subject}...")
        
        r = requests.get(
            f"https://openlibrary.org/subjects/{subject}.json",
            params={"limit": 50},  # 더 많이 가져와서 필터링
            timeout=15
        )
        
        if r.status_code == 200:
            works = r.json().get("works", [])
            
            # 필터링: 제목 길이, 저자 있는지
            valid_books = []
            for book in works:
                title = book.get("title", "")
                authors = book.get("authors", [])
                
                # 필터 조건
                if len(title) < 5:  # 제목 너무 짧음
                    continue
                if title.upper() == title:  # 전부 대문자
                    continue
                if not authors:  # 저자 없음
                    continue
                if any(x in title.lower() for x in ["volume", "issue", "part"]):  # 시리즈물 제외
                    continue
                
                valid_books.append(book)
            
            if valid_books:
                book = random.choice(valid_books[:20])
                author_name = book.get("authors", [{}])[0].get("name", "Unknown")
                
                result = {
                    "title": book.get("title", "Unknown"),
                    "author": author_name,
                    "description": "",
                    "genre": subject.replace("_", " "),
                    "source": "openlibrary"
                }
                log(f"[BOOK] OpenLibrary ✓ {result['title']} by {result['author']}")
                return result
                
    except Exception as e:
        log(f"[BOOK] OpenLibrary error: {str(e)[:50]}")
    
    return None


def get_trending_book() -> Optional[dict]:
    """트렌딩 책 가져오기 (NYT 우선, 실패시 Open Library)"""
    
    # NYT 먼저 시도
    book = get_nyt_bestseller()
    if book:
        return book
    
    # Open Library 시도
    book = get_open_library_book()
    if book:
        return book
    
    log("[BOOK] All APIs failed, using fallback")
    return None


def build_book_story(book: dict) -> dict:
    """책 정보로 스토리 템플릿 동적 생성 - 개선"""
    
    title = book.get("title", "mysterious book")
    author = book.get("author", "")
    genre = book.get("genre", "fiction").lower()
    source = book.get("source", "")
    
    # 제목이 너무 짧거나 이상하면 스킵
    if len(title) < 3 or title.upper() == title:  # 전부 대문자면 의심
        log(f"[BOOK] Skipping weird title: {title}")
        return None
        
    # 장르별 분위기 매핑
    genre_moods = {
        "fiction": {
            "mood": "immersive, emotional, captivating",
            "style": "warm reading light, cozy atmosphere, emotional journey",
            "scene1": "person discovering book, intrigued expression, opening first page",
            "scene2": "deep in reading, emotional reaction, completely absorbed in story",
            "scene3": "finishing chapter, moved expression, reluctant to put down",
        },
        "nonfiction": {
            "mood": "enlightening, inspiring, thought-provoking",
            "style": "focused lighting, intellectual atmosphere, learning moment",
            "scene1": "person picking up book with curiosity, ready to learn",
            "scene2": "reading with concentration, occasional nodding, taking mental notes",
            "scene3": "closing book with enlightened expression, mind expanded",
        },
        "fantasy": {
            "mood": "magical, epic, otherworldly",
            "style": "mystical lighting, enchanted atmosphere, dreamy",
            "scene1": "person opening book, magical glow emanating from pages",
            "scene2": "transported into fantasy world, epic landscapes in imagination",
            "scene3": "emerging from story, wonder in eyes, magic lingering",
        },
        "mystery": {
            "mood": "suspenseful, intriguing, gripping",
            "style": "noir lighting, shadows, detective atmosphere",
            "scene1": "person reading under dim lamp, tension building",
            "scene2": "eyes widening at plot twist, can't look away",
            "scene3": "gasping at revelation, mystery solved, satisfied expression",
        },
        "romance": {
            "mood": "warm, emotional, heartfelt",
            "style": "soft lighting, warm tones, dreamy atmosphere",
            "scene1": "person curled up reading, anticipation building",
            "scene2": "emotional reaction, hand on heart, feeling the love story",
            "scene3": "happy sigh, hugging book, moved by the romance",
        },
        "science fiction": {
            "mood": "futuristic, mind-bending, visionary",
            "style": "cool blue tones, tech elements, futuristic feel",
            "scene1": "person reading with wonder, imagining future worlds",
            "scene2": "mind blown expression, contemplating possibilities",
            "scene3": "staring into distance, inspired by the vision",
        },
        "thriller": {
            "mood": "tense, heart-pounding, gripping",
            "style": "high contrast, dramatic shadows, edge of seat",
            "scene1": "person reading intensely, gripping book tightly",
            "scene2": "pulse-pounding moment, can't turn pages fast enough",
            "scene3": "breathless finish, releasing tension, what a ride",
        },
        "classic": {
            "mood": "timeless, elegant, literary",
            "style": "vintage aesthetic, warm library, sophisticated",
            "scene1": "person in cozy reading spot, appreciating classic literature",
            "scene2": "savoring beautiful prose, thoughtful expression",
            "scene3": "closing book reverently, timeless wisdom absorbed",
        },
        "adventure": {
            "mood": "exciting, bold, journey",
            "style": "vibrant energy, dynamic, wanderlust",
            "scene1": "person reading with excitement, adventure calling",
            "scene2": "imagining epic journey, heart racing with protagonist",
            "scene3": "inspired expression, ready for own adventure",
        },
        "young adult": {
            "mood": "coming of age, emotional, relatable",
            "style": "youthful energy, emotional depth, authentic",
            "scene1": "person connecting with young protagonist, recognition",
            "scene2": "emotional journey, tears or laughter, feeling deeply",
            "scene3": "closing book changed, growth experienced through story",
        },
        "historical": {
            "mood": "immersive, educational, transporting",
            "style": "period atmosphere, rich detail, time travel feel",
            "scene1": "person opening book, stepping into another era",
            "scene2": "transported to historical moment, vivid imagination",
            "scene3": "returning to present, enriched by the journey",
        },
    }
    
    # 장르 매칭
    mood_data = genre_moods.get("fiction")  # 기본값
    for key, data in genre_moods.items():
        if key in genre:
            mood_data = data
            break
    
    # 제목 길이 제한
    display_title = title if len(title) < 40 else title[:37] + "..."
    
    return {
        "act1": f"{mood_data['scene1']}. The book is '{title}'" + (f" by {author}" if author else ""),
        "act2": mood_data["scene2"],
        "act3": mood_data["scene3"],
        "emotion": mood_data["mood"],
        "style": mood_data["style"],
        # 검색어에 책 제목 + 저자 포함!
        "search": f'"{title}" {author} book hardcover'.strip(),
        "product_name": f"{title}" + (f" by {author}" if author and len(author) < 20 else ""),
    }


def get_reading_product() -> dict:
    """독서 관련 제품 랜덤 선택"""
    
    products = [
        {
            "product_name": "LED Reading Lamp",
            "search": "led reading lamp adjustable brightness book light",
            "act1": "dark room, person reaching for lamp switch, about to start reading",
            "act2": "warm light illuminating open book, perfect reading ambiance created",
            "act3": "cozy reading moment, lamp casting soft glow, peaceful evening",
            "emotion": "comfort, focus, cozy",
            "style": "warm lamp light, cozy corner, intimate reading",
        },
        {
            "product_name": "Wooden Book Stand",
            "search": "wooden book stand holder adjustable reading stand",
            "act1": "person struggling to hold heavy book, uncomfortable reading position",
            "act2": "setting up elegant wooden book stand, placing book on it, hands free",
            "act3": "comfortable reading with tea in hand, book perfectly angled on stand",
            "emotion": "convenience, comfort, ergonomic",
            "style": "desk setup, natural wood, organized reading space",
        },
        {
            "product_name": "Reading Armchair",
            "search": "comfortable reading chair armchair with ottoman",
            "act1": "person trying to read on uncomfortable spot, shifting positions",
            "act2": "sinking into plush reading chair, blanket nearby, perfect comfort",
            "act3": "hours later still reading, completely absorbed, ideal reading paradise",
            "emotion": "ultimate comfort, relaxation",
            "style": "cozy armchair, soft lighting, reading nook heaven",
        },
        {
            "product_name": "Leather Bookmark",
            "search": "leather bookmark handmade vintage style set",
            "act1": "person about to dog-ear book page, hesitating",
            "act2": "discovering beautiful leather bookmark, placing it carefully in book",
            "act3": "closing book with elegant bookmark visible, proper reader satisfaction",
            "emotion": "care, aesthetics, book love",
            "style": "book details, leather texture, reader's ritual",
        },
        {
            "product_name": "Book Sleeve",
            "search": "padded book sleeve protector bag cover",
            "act1": "person putting book in bag, worried about damage and bent pages",
            "act2": "sliding book into protective padded sleeve, safe and secure",
            "act3": "pulling out pristine book from bag later, protection working perfectly",
            "emotion": "care, protection, peace of mind",
            "style": "book lover's essentials, on the go reading",
        },
        {
            "product_name": "Reading Glasses",
            "search": "blue light reading glasses stylish comfortable",
            "act1": "person squinting at book, eye strain visible, struggling to read",
            "act2": "putting on stylish reading glasses, text becoming clear",
            "act3": "comfortable reading for hours, no eye strain, perfect vision",
            "emotion": "clarity, comfort, style",
            "style": "smart reader aesthetic, comfortable reading",
        },
        {
            "product_name": "Book Cart",
            "search": "rolling book cart organizer home library",
            "act1": "books scattered everywhere, no organization, searching for book",
            "act2": "arranging books on stylish rolling cart, organized library",
            "act3": "easily finding and grabbing book from cart, reading corner complete",
            "emotion": "organization, home library dream",
            "style": "organized space, home library aesthetic",
        },
        {
            "product_name": "Reading Pillow",
            "search": "reading pillow backrest bed support cushion",
            "act1": "person trying to read in bed, uncomfortable position, pillows falling",
            "act2": "setting up reading pillow, perfect back support, arms free",
            "act3": "comfortably reading in bed for hours, perfect bedtime reading setup",
            "emotion": "bed reading comfort, support",
            "style": "bedroom reading, cozy night routine",
        },
    ]
    
    product = random.choice(products)
    log(f"[BOOK] Product: {product['product_name']}")
    return product

# ============================================================
# Movie 관련 함수들
# ============================================================

def get_trending_movie() -> Optional[dict]:
    """TMDB에서 인기 영화 가져오기"""
    
    api_key = os.getenv("TMDB_API_KEY")
    
    if not api_key:
        log("[MOVIE] TMDB API key not found")
        return None
    
    try:
        # 인기 영화 또는 현재 상영작
        endpoints = [
            "movie/popular",
            "movie/now_playing",
            "movie/top_rated",
        ]
        endpoint = random.choice(endpoints)
        
        log(f"[MOVIE] Fetching TMDB {endpoint}...")
        
        r = requests.get(
            f"https://api.themoviedb.org/3/{endpoint}",
            params={"api_key": api_key, "language": "en-US", "page": 1},
            timeout=15
        )
        
        if r.status_code == 200:
            movies = r.json().get("results", [])
            if movies:
                movie = random.choice(movies[:10])
                
                # 장르 가져오기
                genre_ids = movie.get("genre_ids", [])
                genre = get_movie_genre(genre_ids)
                
                result = {
                    "title": movie.get("title", "Unknown"),
                    "overview": movie.get("overview", "")[:200],
                    "genre": genre,
                    "backdrop": movie.get("backdrop_path", ""),
                    "source": "tmdb"
                }
                log(f"[MOVIE] TMDB ✓ {result['title']} ({genre})")
                return result
        else:
            log(f"[MOVIE] TMDB error: {r.status_code}")
            
    except Exception as e:
        log(f"[MOVIE] TMDB error: {str(e)[:50]}")
    
    return None


def get_movie_genre(genre_ids: list) -> str:
    """장르 ID를 이름으로 변환"""
    genre_map = {
        28: "action",
        12: "adventure",
        16: "animation",
        35: "comedy",
        80: "crime",
        99: "documentary",
        18: "drama",
        10751: "family",
        14: "fantasy",
        36: "history",
        27: "horror",
        10402: "music",
        9648: "mystery",
        10749: "romance",
        878: "sci-fi",
        10770: "tv-movie",
        53: "thriller",
        10752: "war",
        37: "western",
    }
    
    for gid in genre_ids:
        if gid in genre_map:
            return genre_map[gid]
    return "drama"


def build_movie_story(movie: dict) -> dict:
    """영화 정보로 스토리 템플릿 동적 생성"""
    
    title = movie.get("title", "epic movie")
    genre = movie.get("genre", "drama").lower()
    overview = movie.get("overview", "")
    
    # 장르별 영화 장면 스타일
    genre_scenes = {
        "action": {
            "mood": "intense, explosive, adrenaline",
            "style": "high contrast, dynamic lighting, cinematic action",
            "scene1": "person sitting in dark living room, TV glowing, about to start movie night",
            "scene2": f"screen showing epic action scene from '{title}', explosions and chase, viewer captivated",
            "scene3": "viewer on edge of seat, popcorn forgotten, completely immersed in action",
        },
        "comedy": {
            "mood": "fun, joyful, laugh out loud",
            "style": "bright and warm, cheerful atmosphere",
            "scene1": "person getting comfortable on couch, snacks ready, comedy night beginning",
            "scene2": f"screen playing hilarious scene from '{title}', viewer bursting into laughter",
            "scene3": "genuine uncontrollable laughter, holding stomach, best movie night ever",
        },
        "horror": {
            "mood": "suspenseful, terrifying, thrilling",
            "style": "dark atmosphere, dramatic shadows, tension",
            "scene1": "person in dark room, only TV light, blanket ready for hiding",
            "scene2": f"scary scene from '{title}' on screen, viewer peeking through fingers",
            "scene3": "jumping at scare, heart racing, thrilling horror experience",
        },
        "romance": {
            "mood": "emotional, heartwarming, touching",
            "style": "soft warm lighting, dreamy atmosphere",
            "scene1": "cozy evening setup, warm drinks, romantic movie starting",
            "scene2": f"emotional scene from '{title}', viewer deeply moved",
            "scene3": "tears of joy, touched by love story, beautiful ending",
        },
        "sci-fi": {
            "mood": "epic, mind-blowing, futuristic",
            "style": "blue and purple tones, futuristic glow",
            "scene1": "home theater setup, surround sound, sci-fi epic beginning",
            "scene2": f"stunning space scene from '{title}', epic visuals on screen",
            "scene3": "viewer in awe, mind blown by the scale, cinematic experience",
        },
        "thriller": {
            "mood": "tense, gripping, suspenseful",
            "style": "moody lighting, psychological tension",
            "scene1": "quiet room, tension building, thriller starting",
            "scene2": f"intense scene from '{title}', plot twist moment",
            "scene3": "viewer gasping, didn't see that coming, edge of seat thriller",
        },
        "drama": {
            "mood": "emotional, powerful, moving",
            "style": "cinematic depth, emotional lighting",
            "scene1": "settling in for serious movie, focused attention",
            "scene2": f"powerful dramatic scene from '{title}', emotional performance",
            "scene3": "deeply moved, processing the story, impactful cinema",
        },
        "fantasy": {
            "mood": "magical, epic, wondrous",
            "style": "enchanted atmosphere, magical lighting",
            "scene1": "movie night beginning, fantasy world awaiting",
            "scene2": f"magical scene from '{title}', fantastical world on screen",
            "scene3": "wonder in eyes, transported to another world, magical experience",
        },
        "animation": {
            "mood": "colorful, imaginative, delightful",
            "style": "vibrant colors, animated joy",
            "scene1": "family movie night setup, everyone getting comfortable",
            "scene2": f"beautiful animated scene from '{title}', colorful and captivating",
            "scene3": "smiles all around, animated magic, perfect entertainment",
        },
    }
    
    # 장르 매칭
    scene_data = genre_scenes.get(genre, genre_scenes["drama"])
    
    # 제목 제한
    display_title = title if len(title) < 40 else title[:37] + "..."
    
    return {
        "act1": scene_data["scene1"],
        "act2": scene_data["scene2"],
        "act3": scene_data["scene3"],
        "emotion": scene_data["mood"],
        "style": scene_data["style"],
        "search": "4k streaming device smart tv stick fire tv",
        "product_name": f"Stream '{display_title}'",
    }


def get_movie_product() -> dict:
    """영화 관련 제품 랜덤 선택"""
    
    products = [
        {
            "product_name": "4K Streaming Stick",
            "search": "4k streaming stick fire tv roku",
            "act1": "person looking at old TV, wanting upgrade, streaming device in hand",
            "act2": "plugging in sleek streaming stick, 4K content loading, crisp image appearing",
            "act3": "watching stunning 4K movie, incredible detail, cinema at home achieved",
            "emotion": "upgrade, quality, cinema",
            "style": "living room, TV glow, home theater",
        },
        {
            "product_name": "Surround Sound System",
            "search": "surround sound bar home theater system",
            "act1": "watching movie with weak TV speakers, missing impact",
            "act2": "setting up sound bar, rich audio filling room",
            "act3": "immersed in movie with theater sound, feeling every explosion",
            "emotion": "immersion, audio, theater",
            "style": "home theater, sound waves, cinematic",
        },
        {
            "product_name": "Projector",
            "search": "home projector 4k portable mini",
            "act1": "wanting bigger screen experience, setting up projector",
            "act2": "huge image appearing on wall, movie theater at home",
            "act3": "watching epic movie on massive screen, cinema experience",
            "emotion": "epic, big screen, theater",
            "style": "dark room, big projection, movie night",
        },
        {
            "product_name": "Movie Night Snack Set",
            "search": "popcorn maker machine home movie snack",
            "act1": "preparing for movie night, getting snacks ready",
            "act2": "popcorn popping, buttery smell, perfect movie companion",
            "act3": "enjoying movie with fresh popcorn, complete experience",
            "emotion": "cozy, snacks, experience",
            "style": "cozy setup, popcorn, movie night vibes",
        },
        {
            "product_name": "Cozy Movie Blanket",
            "search": "soft throw blanket cozy fleece movie",
            "act1": "getting ready for long movie, grabbing blanket",
            "act2": "wrapped in soft blanket, ultimate comfort",
            "act3": "cozy movie watching, warm and comfortable, perfect evening",
            "emotion": "comfort, cozy, warmth",
            "style": "soft textures, warm lighting, comfort",
        },
    ]
    
    product = random.choice(products)
    log(f"[MOVIE] Product: {product['product_name']}")
    return product


# ============================================================
# Fallback 제품들 (기존)
# ============================================================

FALLBACK_PRODUCTS = {
    "k-beauty": {
        "name": "Glow Serum",
        "visual": "glass serum bottle with golden liquid, dropper, morning bathroom light"
    },
    "music": {
        "name": "Wireless Over-Ear Headphones",
        "visual": "premium wireless headphones on wooden desk, soft lighting"
    },
    "movie": {
        "name": "4K Streaming Device",
        "visual": "small black streaming stick plugged into TV HDMI port"
    },
    "coffee": {
        "name": "Pour Over Coffee Maker",
        "visual": "glass pour over dripper with fresh coffee dripping, steam rising"
    },
    "k-cafe": {
        "name": "Artisan Coffee Dripper",
        "visual": "ceramic dripper with wooden stand, coffee beans nearby"
    },
    "fitness": {
        "name": "Fitness Tracker Band",
        "visual": "sleek fitness band on wrist showing heart rate"
    },
    "health": {
        "name": "Smart Health Watch",
        "visual": "health watch displaying sleep score and steps"
    },
    "travel": {
        "name": "Carry-On Spinner Luggage",
        "visual": "compact carry-on suitcase in airport setting"
    },
    "book": {
        "name": "Bestseller Novel",
        "visual": "hardcover book on cozy reading chair with warm lamp"
    },
    "fashion": {
        "name": "Leather Crossbody Bag",
        "visual": "small leather crossbody bag on shoulder, brown leather texture"
    },
    "default": {
        "name": "Daily Essential",
        "visual": "minimal product on clean white background"
    }
}


def get_fallback_product(topic: str) -> tuple:
    """Fallback 제품 가져오기"""
    topic_key = topic.lower().replace(" ", "-").replace("_", "-")
    
    # 정확한 매칭
    if topic_key in FALLBACK_PRODUCTS:
        log(f"[FALLBACK] ✓ Exact: {topic_key}")
        p = FALLBACK_PRODUCTS[topic_key]
        return p["name"], p["visual"]
    
    # 부분 매칭
    for key, val in FALLBACK_PRODUCTS.items():
        if key in topic_key or topic_key in key:
            log(f"[FALLBACK] ✓ Partial: {key}")
            return val["name"], val["visual"]
    
    # 기본값
    log(f"[FALLBACK] Using default")
    p = FALLBACK_PRODUCTS["default"]
    return p["name"], p["visual"]


# ============================================================
# 메인 함수
# ============================================================

def load_shared_topic() -> dict:
    """공유 주제 로드 - Shorts용"""
    
    log("[TOPIC] === 주제 생성 시작 ===")
    
    # 환경변수에서 카테고리 확인
    category = os.getenv("CATEGORY", "").strip()
    log(f"[TOPIC] CATEGORY env = '{category}'")
    
    # 카테고리 결정
    if category and category.lower() != "auto":
        topic = category
        log(f"[TOPIC] ✓ Using CATEGORY: {topic}")
    else:
        # artifact에서 읽기 시도
        topic = None
        paths = [
            Path("artifacts/daily_topic.json"),
            Path("../artifacts/daily_topic.json"),
            Path("/tmp/daily_topic.json"),
        ]
        
        for path in paths:
            if path.exists():
                try:
                    with open(path) as f:
                        data = json.load(f)
                        topic = data.get("topic", data.get("category"))
                        log(f"[TOPIC] ✓ From file: {topic}")
                        break
                except:
                    continue
        
        if not topic:
            topic = "default"
            log("[TOPIC] Using default")
    
    # ============================================================
    # BOOK 카테고리 특별 처리
    # ============================================================
    if topic.lower() == "book":
        log("[TOPIC] 📚 Book category detected!")
        
        # 70% 확률로 실제 책, 30% 확률로 독서 제품
        if random.random() < 0.7:
            book = get_trending_book()
            if book:
                story = build_book_story(book)
                log(f"[TOPIC] 📖 Book: {story['product_name']}")
                return {
                    "blog_topic": "book",
                    "product_name": story["product_name"],
                    "shorts_visual": story["style"],
                    "story_override": story,
                }
        
        # 독서 제품
        product = get_reading_product()
        return {
            "blog_topic": "book",
            "product_name": product["product_name"],
            "shorts_visual": product["style"],
            "story_override": product,
        }

    # ============================================================
    # MOVIE 카테고리 특별 처리
    # ============================================================
    if topic.lower() == "movie":
        log("[TOPIC] 🎬 Movie category detected!")
        
        # 60% 확률로 실제 영화, 40% 확률로 영화 제품
        if random.random() < 0.6:
            movie = get_trending_movie()
            if movie:
                story = build_movie_story(movie)
                log(f"[TOPIC] 🎥 Movie: {story['product_name']}")
                return {
                    "blog_topic": "movie",
                    "product_name": story["product_name"],
                    "shorts_visual": story["style"],
                    "story_override": story,
                }
        
        # 영화 제품
        product = get_movie_product()
        return {
            "blog_topic": "movie",
            "product_name": product["product_name"],
            "shorts_visual": product["style"],
            "story_override": product,
        }

    # ============================================================
    # MUSIC 카테고리 특별 처리
    # ============================================================
    if topic.lower() == "music":
        log("[TOPIC] 🎵 Music category detected!")
        
        max_attempts = 5
        for attempt in range(max_attempts):
            # 60% 확률로 Spotify 트랙, 40% 확률로 제품
            if random.random() < 0.6:
                track = get_spotify_track()
                if track:
                    story = build_music_story(track)
                    
                    # 중복 체크
                    if not is_duplicate(story["product_name"], "music"):
                        add_to_history(story["product_name"], "music")
                        log(f"[TOPIC] 🎧 Music: {story['product_name']} ({story.get('song_title', '')})")
                        return {
                            "blog_topic": "music",
                            "product_name": story["product_name"],
                            "shorts_visual": story["style"],
                            "story_override": story,
                        }
            
            # 제품
            product = get_music_product()
            if not is_duplicate(product["product_name"], "music"):
                add_to_history(product["product_name"], "music")
                log(f"[TOPIC] 🎧 Music product: {product['product_name']}")
                return {
                    "blog_topic": "music",
                    "product_name": product["product_name"],
                    "shorts_visual": product["style"],
                    "story_override": product,
                }
            
            log(f"[TOPIC] Attempt {attempt + 1}: duplicate, retrying...")
        
        # 최대 시도 후에도 중복이면 강제 사용
        product = get_music_product()
        add_to_history(product["product_name"], "music")
        return {
            "blog_topic": "music",
            "product_name": product["product_name"],
            "shorts_visual": product["style"],
            "story_override": product,
        }
    
    # ============================================================
    # 다른 카테고리 (기존 로직)
    # ============================================================
    log("[TOPIC] 크롤링 데이터 없음")
    
    log(f"[FALLBACK] topic_key: '{topic}'")
    product_name, visual = get_fallback_product(topic)
    log(f"[FALLBACK] Result: {product_name}")
    
    log(f"[TOPIC] 최종: {topic} → {product_name} (fallback)")
    log(f"[TOPIC] Visual: {visual[:50]}...")
    
    return {
        "blog_topic": topic,
        "product_name": product_name,
        "shorts_visual": visual,
    }
