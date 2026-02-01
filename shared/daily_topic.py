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
from pathlib import Path
from datetime import datetime
from typing import Optional

_log_buffer = []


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
    """Open Library에서 인기 책 가져오기 (API 키 불필요)"""
    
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
            params={"limit": 20},
            timeout=15
        )
        
        if r.status_code == 200:
            works = r.json().get("works", [])
            if works:
                book = random.choice(works)
                authors = book.get("authors", [])
                author_name = authors[0].get("name", "Unknown") if authors else "Unknown"
                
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
    """책 정보로 스토리 템플릿 동적 생성"""
    
    title = book.get("title", "mysterious book")
    author = book.get("author", "")
    genre = book.get("genre", "fiction").lower()
    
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
        "search": f"{title} {author} book".strip(),
        "product_name": display_title,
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
