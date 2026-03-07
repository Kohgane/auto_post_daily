#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Daily Topic - GPT 동적 생성 + 최소 폴백
"""

import base64
import json
import os
import random
from datetime import datetime
from pathlib import Path
from typing import Optional

import requests

from shared.percenty_products import find_percenty_product

_log_buffer = []


def log(msg: str) -> None:
    print(msg)
    _log_buffer.append(msg)


def get_log_buffer() -> list:
    return _log_buffer.copy()


# ============================================================
# 중복 방지 시스템
# ============================================================

HISTORY_FILE = Path("/tmp/shorts_history.json")


def load_history() -> list:
    try:
        if HISTORY_FILE.exists():
            with open(HISTORY_FILE) as f:
                data = json.load(f)
                return data.get("history", [])[-50:]
    except:
        pass
    return []


def save_history(history: list) -> None:
    try:
        HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(HISTORY_FILE, "w") as f:
            json.dump({"history": history[-50:]}, f)
    except Exception as e:
        log(f"[HISTORY] Save error: {e}")


def is_duplicate(product_name: str, category: str) -> bool:
    history = load_history()
    normalized = product_name.lower().strip()
    recent = [h for h in history[-14:] if h.get("category") == category][-5:]

    for item in recent:
        old_product = item.get("product", "").lower()
        if old_product == normalized:
            return True
        old_words = set(old_product.split())
        new_words = set(normalized.split())
        if old_words and new_words:
            overlap = len(old_words & new_words) / \
                max(len(old_words), len(new_words))
            if overlap > 0.5:
                return True
    return False


def add_to_history(product_name: str, category: str) -> None:
    history = load_history()
    history.append({
        "product": product_name,
        "category": category,
        "date": datetime.now().strftime("%Y-%m-%d %H:%M")
    })
    save_history(history)
    log(f"[HISTORY] Added: {product_name} ({category})")


# ============================================================
# GPT 동적 스토리 생성 (핵심!)
# ============================================================

def generate_story_with_gpt(product_name: str, category: str, description: str = "", source: str = "") -> Optional[dict]:
    """GPT-4o-mini로 동적 시네마틱 스토리 생성 - 제품 중심!"""

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        log("[GPT] No API key")
        return None

    if source == "percenty":
        safe_name = product_name.replace('"', "'").replace('{', '(').replace('}', ')')
        prompt = f"""You are creating a YouTube Shorts PRODUCT SHOWCASE video for an affiliate product.

Category: {category}
Product: {safe_name}
Product Description: {description[:300] if description else 'N/A'}

YOUR TASK:
Create a 3-act product showcase with NO people, NO hands, NO faces:
- Act 1: The product appears in an appealing setting (e.g., on a clean desk, shelf, or beautiful background)
- Act 2: Close-up details of the product - textures, features, design elements
- Act 3: The product in its ideal environment, showing lifestyle context WITHOUT any people

IMPORTANT RULES:
- NO people, NO hands, NO faces, NO human figures
- Focus purely on the PRODUCT itself
- Show the product from different angles and in different settings
- Use simple, concrete descriptions (not cinematic jargon)

RESPOND ONLY WITH JSON (no markdown, no explanation):
{{"product_name": "{safe_name}", "act1": "The {safe_name} resting on a clean marble surface, soft warm lighting, shallow depth of field", "act2": "Close-up of {safe_name} details and textures, premium materials visible, rotating slowly", "act3": "The {safe_name} in a cozy room setting, ambient lighting, lifestyle context", "style": "product photography aesthetic", "search": "exact product search terms for shopping"}}"""
    else:
        prompt = f"""You are creating a YouTube Shorts PRODUCT SHOWCASE video for affiliate marketing.

Category: {category}
Topic/Context: {product_name}
Additional Info: {description[:200] if description else 'N/A'}

YOUR TASK:
1. Think of a SPECIFIC, PURCHASABLE product that fits this category
   - NOT abstract concepts like "Style Essentials" or "Tech Experience"
   - REAL products like "Wireless Noise-Cancelling Headphones" or "Leather Tote Bag"
   
2. Create a 3-act product showcase:
   - Act 1: The product appears in an appealing setting (e.g., on a clean desk, shelf, or beautiful background)
   - Act 2: Close-up details of the product - textures, features, design elements
   - Act 3: The product in its ideal environment, showing lifestyle context WITHOUT any people

IMPORTANT RULES:
- NO people, NO hands, NO faces, NO human figures
- Focus purely on the PRODUCT itself
- Show the product from different angles and in different settings
- Use simple, concrete descriptions (not cinematic jargon)

RESPOND ONLY WITH JSON (no markdown, no explanation):
{{"product_name": "Exact Purchasable Product Name", "act1": "The [product] resting on a clean surface, soft warm lighting, shallow depth of field", "act2": "Close-up of [product] details and textures, premium materials visible, rotating slowly", "act3": "The [product] in a cozy room setting, ambient lighting, lifestyle context", "style": "product photography aesthetic", "search": "exact product search terms for Amazon/shopping"}}"""

    try:
        r = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            },
            json={
                "model": "gpt-4o-mini",
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.85,
                "max_tokens": 500
            },
            timeout=30
        )

        if r.status_code == 200:
            content = r.json()["choices"][0]["message"]["content"].strip()

            # JSON 파싱
            if "```" in content:
                parts = content.split("```")
                for part in parts:
                    if "{" in part and "}" in part:
                        content = part
                        break
                if content.startswith("json"):
                    content = content[4:]
                content = content.strip()

            start = content.find("{")
            end = content.rfind("}") + 1
            if start != -1 and end > start:
                content = content[start:end]

            story = json.loads(content)
            story["source"] = "gpt_generated"

            log(f"[GPT] ✅ Product: {story.get('product_name', 'Unknown')}")
            log(f"[GPT] Search: {story.get('search', '')[:50]}")
            return story
        else:
            log(f"[GPT] API error: {r.status_code}")

    except json.JSONDecodeError as e:
        log(f"[GPT] JSON parse error: {e}")
    except Exception as e:
        log(f"[GPT] Failed: {e}")

    return None


# ============================================================
# API 기반 콘텐츠 가져오기 (유지)
# ============================================================

def get_nyt_bestseller() -> Optional[dict]:
    """NYT 베스트셀러 책 가져오기"""
    api_key = os.getenv("NYT_API_KEY")
    if not api_key:
        return None

    try:
        lists = ["hardcover-fiction",
                 "hardcover-nonfiction", "young-adult-hardcover"]
        chosen = random.choice(lists)

        r = requests.get(
            f"https://api.nytimes.com/svc/books/v3/lists/current/{chosen}.json",
            params={"api-key": api_key},
            timeout=15
        )

        if r.status_code == 200:
            books = r.json().get("results", {}).get("books", [])
            if books:
                book = random.choice(books[:10])
                return {
                    "title": book.get("title", ""),
                    "author": book.get("author", ""),
                    "description": book.get("description", ""),
                    "genre": chosen.replace("-", " "),
                }
    except Exception as e:
        log(f"[NYT] Error: {e}")
    return None


def get_tmdb_movie() -> Optional[dict]:
    """TMDB에서 인기 영화 가져오기"""
    api_key = os.getenv("TMDB_API_KEY")
    if not api_key:
        return None

    try:
        endpoints = ["movie/popular", "movie/now_playing", "movie/top_rated"]
        endpoint = random.choice(endpoints)

        r = requests.get(
            f"https://api.themoviedb.org/3/{endpoint}",
            params={"api_key": api_key, "language": "en-US"},
            timeout=15
        )

        if r.status_code == 200:
            movies = r.json().get("results", [])
            if movies:
                movie = random.choice(movies[:10])
                return {
                    "title": movie.get("title", ""),
                    "overview": movie.get("overview", ""),
                }
    except Exception as e:
        log(f"[TMDB] Error: {e}")
    return None


def get_spotify_track() -> Optional[dict]:
    """Spotify에서 인기 트랙 가져오기"""
    client_id = os.getenv("SPOTIFY_CLIENT_ID")
    client_secret = os.getenv("SPOTIFY_CLIENT_SECRET")

    if not client_id or not client_secret:
        return None

    try:
        auth = base64.b64encode(
            f"{client_id}:{client_secret}".encode()).decode()
        token_r = requests.post(
            "https://accounts.spotify.com/api/token",
            headers={"Authorization": f"Basic {auth}"},
            data={"grant_type": "client_credentials"},
            timeout=10
        )

        if token_r.status_code != 200:
            return None

        token = token_r.json().get("access_token")

        playlists = [
            "37i9dQZF1DXcBWIGoYBM5M",  # Today's Top Hits
            "37i9dQZF1DX4JAvHpjipBk",  # New Music Friday
        ]

        r = requests.get(
            f"https://api.spotify.com/v1/playlists/{random.choice(playlists)}/tracks",
            headers={"Authorization": f"Bearer {token}"},
            params={"limit": 20},
            timeout=10
        )

        if r.status_code == 200:
            tracks = r.json().get("items", [])
            if tracks:
                track = random.choice(tracks).get("track", {})
                artists = track.get("artists", [])
                return {
                    "title": track.get("name", ""),
                    "artist": artists[0].get("name", "") if artists else "",
                }
    except Exception as e:
        log(f"[Spotify] Error: {e}")
    return None


# ============================================================
# 블로그 연동
# ============================================================

def load_blog_shared_topic() -> Optional[dict]:
    """블로그에서 저장한 공유 주제 로드"""

    shared_file = Path("artifacts/shared_topic.json")

    if not shared_file.exists():
        log("[SHARED] No shared_topic.json found")
        return None

    try:
        with open(shared_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        log(f"[SHARED] Loaded from blog: {data.get('product_name', 'Unknown')}")
        return data
    except Exception as e:
        log(f"[SHARED] Failed to load: {e}")
        return None


def parse_tuple_string(value: str) -> str:
    """튜플/리스트 문자열 파싱"""
    if not isinstance(value, str):
        if isinstance(value, (list, tuple)):
            return str(value[1]) if len(value) >= 2 else str(value[0]) if value else ""
        return str(value) if value else ""

    if value.startswith("(") or value.startswith("["):
        import ast
        try:
            parsed = ast.literal_eval(value)
            if isinstance(parsed, (list, tuple)):
                return str(parsed[1]) if len(parsed) >= 2 else str(parsed[0]) if parsed else ""
        except:
            pass

    return value


def generate_story_from_blog(shared_data: dict, category: str) -> dict:
    """블로그 크롤링 결과로 영상 스토리 생성"""

    product_name = parse_tuple_string(shared_data.get("product_name", ""))
    description = shared_data.get("description", "")
    text_preview = shared_data.get("text_preview", "")
    search = parse_tuple_string(shared_data.get("search", ""))

    if not search:
        search = product_name

    # GPT 동적 생성!
    gpt_story = generate_story_with_gpt(
        product_name=product_name,
        category=category,
        description=description or text_preview
    )

    if gpt_story:
        if not gpt_story.get("search") or gpt_story["search"] == "product keywords":
            gpt_story["search"] = search if search else product_name
        return gpt_story

    # 폴백
    log(f"[STORY] GPT failed, using fallback")
    fallback = get_minimal_fallback(category)
    fallback["product_name"] = product_name[:50] if product_name else fallback["product_name"]
    fallback["search"] = search if search else fallback.get("search", "")
    fallback["source"] = "minimal_fallback"

    return fallback


# ============================================================
# 최소 폴백 (GPT 실패 시에만)
# ============================================================

def get_minimal_fallback(category: str) -> dict:
    """최소한의 폴백 - GPT 실패 시에만 사용"""

    cat = category.lower().replace("_", "-").replace(" ", "-")

    fallbacks = {
        "it-tech": {
            "product_name": "Tech Innovation",
            "search": "tech gadget innovation",
            "act1": "A tech device with LED lights glowing on a clean desk, soft ambient light",
            "act2": "Close-up of the gadget's display and buttons, premium materials visible",
            "act3": "A full desk setup with tech devices, organized and complete, warm lighting",
            "style": "clean modern desk, soft ambient light",
        },
        "tech": {
            "product_name": "Smart Device",
            "search": "smart home gadget",
            "act1": "A smart home device sitting on a shelf, LED indicators glowing softly",
            "act2": "Close-up of the smart device's interface and design details, modern styling",
            "act3": "The smart device in a tidy living room, ambient lighting, lifestyle setting",
            "style": "modern home interior, soft lighting",
        },
        "economy": {
            "product_name": "Financial Insight",
            "search": "financial news analysis",
            "act1": "A laptop on a desk showing financial charts, clean workspace, soft light",
            "act2": "Close-up of the laptop screen with charts and graphs, shallow depth of field",
            "act3": "A notebook and pen beside a laptop on a tidy desk, organized setting",
            "style": "organized desk, neutral tones",
        },
        "book": {
            "product_name": "Reading Moment",
            "search": "book reading lamp",
            "act1": "A book resting on an armchair, warm lamp light, cozy room atmosphere",
            "act2": "Close-up of open book pages, texture of paper, warm lighting",
            "act3": "A closed book on a side table beside a lamp, cozy interior",
            "style": "cozy room, warm lamp light",
        },
        "movie": {
            "product_name": "Cinema Experience",
            "search": "home theater projector",
            "act1": "A projector beam lighting up a wall screen in a dark room, cinematic glow",
            "act2": "Close-up of the projector lens and controls, premium build quality",
            "act3": "A home theater setup with screen glowing, comfortable seating visible",
            "style": "dim home theater, screen glow",
        },
        "music": {
            "product_name": "Audio Escape",
            "search": "headphones wireless premium",
            "act1": "Premium wireless headphones resting on a wooden surface, soft studio light",
            "act2": "Close-up of the headphone ear cups and controls, premium materials",
            "act3": "Headphones on a stand beside a turntable, warm ambient lighting",
            "style": "studio aesthetic, warm soft light",
        },
        "coffee": {
            "product_name": "Coffee Ritual",
            "search": "pour over coffee maker",
            "act1": "A pour-over coffee maker on a kitchen counter, morning light streaming in",
            "act2": "Hot water being poured over coffee grounds in the dripper, steam rising",
            "act3": "A warm mug of coffee beside the coffee maker, soft morning light",
            "style": "morning kitchen, soft daylight",
        },
        "k-beauty": {
            "product_name": "Skincare Routine",
            "search": "korean skincare set",
            "act1": "Skincare products arranged on a clean bathroom counter, soft light",
            "act2": "Close-up of skincare bottle textures and labels, premium packaging",
            "act3": "A skincare collection displayed elegantly on a marble surface",
            "style": "bathroom morning light, clean counter",
        },
        "fashion": {
            "product_name": "Style Moment",
            "search": "fashion accessories",
            "act1": "Fashion accessories arranged on a clean surface, soft natural light",
            "act2": "Close-up of accessory details and textures, premium materials visible",
            "act3": "A curated fashion item displayed against a minimal background",
            "style": "natural indoor light, simple background",
        },
        "travel": {
            "product_name": "Adventure Calling",
            "search": "travel backpack gear",
            "act1": "A travel backpack on a bed with passport and travel items arranged neatly",
            "act2": "Close-up of the backpack's pockets, zippers, and durable materials",
            "act3": "The travel bag by an airport window, sunlight streaming through",
            "style": "bright indoor and airport setting",
        },
        "fitness": {
            "product_name": "Training Mode",
            "search": "fitness tracker gym",
            "act1": "A fitness tracker on a clean surface, LED display glowing, modern design",
            "act2": "Close-up of the fitness tracker screen showing stats and metrics",
            "act3": "The fitness tracker beside gym equipment, motivational setting",
            "style": "home gym or living room, natural light",
        },
        "health": {
            "product_name": "Wellness Journey",
            "search": "health wellness tracker",
            "act1": "A health tracker on a nightstand, display glowing softly in morning light",
            "act2": "Close-up of the health tracker's display showing wellness metrics",
            "act3": "The health tracker beside a glass of water and healthy food, bright setting",
            "style": "bright morning bedroom, warm tones",
        },
        "blockchain": {
            "product_name": "Crypto Setup",
            "search": "hardware wallet crypto",
            "act1": "A hardware wallet on a desk beside a laptop showing crypto charts",
            "act2": "Close-up of the hardware wallet device, screen and buttons visible",
            "act3": "The hardware wallet and laptop setup, monitors showing green graphs",
            "style": "home office, monitor glow",
        },
    }

    return fallbacks.get(cat, {
        "product_name": "Daily Essential",
        "search": "lifestyle product",
        "act1": "A product placed on a clean surface, soft warm lighting, shallow depth of field",
        "act2": "Close-up of the product's details and design, premium materials visible",
        "act3": "The product displayed in a cozy lifestyle setting, ambient lighting",
        "style": "product photography aesthetic, soft natural light",
    })


# ============================================================
# API 기반 스토리 빌더 (API 성공 시)
# ============================================================

def build_api_story(api_data: dict, category: str) -> Optional[dict]:
    """API 데이터로 GPT 스토리 생성"""

    if not api_data:
        return None

    # 카테고리별 product_name 추출
    if category == "book":
        product_name = api_data.get("title", "")
        description = f"Book by {api_data.get('author', 'Unknown')}. {api_data.get('description', '')}"
    elif category == "movie":
        product_name = api_data.get("title", "")
        description = api_data.get("overview", "")
    elif category == "music":
        product_name = f"{api_data.get('title', '')} by {api_data.get('artist', '')}"
        description = f"Hit song by {api_data.get('artist', '')}"
    else:
        product_name = api_data.get("title", "") or api_data.get("name", "")
        description = api_data.get(
            "description", "") or api_data.get("overview", "")

    if not product_name:
        return None

    # GPT로 스토리 생성
    return generate_story_with_gpt(product_name, category, description)


# ============================================================
# 메인 함수
# ============================================================

def load_shared_topic() -> dict:
    """공유 주제 로드 - GPT 동적 생성 중심!"""

    log("[TOPIC] === Starting ===")

    category = os.getenv("CATEGORY", "").strip().lower()
    log(f"[TOPIC] CATEGORY = '{category}'")

    if not category or category == "auto":
        category = "fashion"
        log(f"[TOPIC] Using default: {category}")

    category = category.replace("_", "-").replace(" ", "-")

    # ============================================================
    # 1순위: 블로그 크롤링 결과
    # ============================================================
    blog_data = load_blog_shared_topic()

    if blog_data:
        product_name = parse_tuple_string(blog_data.get("product_name", ""))

        if product_name and product_name not in ["", "Product", "Daily Essential", "Unknown"]:
            log(f"[TOPIC] ✅ Blog data valid: {product_name}")
            story = generate_story_from_blog(blog_data, category)

            add_to_history(story["product_name"], category)

            return {
                "blog_topic": category,
                "product_name": story["product_name"],
                "shorts_visual": story.get("style", ""),
                "story_override": story,
                "search": story.get("search", ""),
            }
        else:
            log(f"[TOPIC] ⚠️ Blog product_name invalid: '{product_name}'")

    # ============================================================
    # 2순위: Percenty 제품 카탈로그 (실제 판매 제품 리뷰 영상)
    # ============================================================
    percenty_product = find_percenty_product(category)
    if percenty_product:
        p_name = percenty_product.get("name", "")
        p_desc = percenty_product.get("description", "")
        p_cat = percenty_product.get("category", "")
        log(f"[PERCENTY] Using product: {p_name} ({p_cat})")

        story = generate_story_with_gpt(
            product_name=p_name,
            category=category,
            description=p_desc,
            source="percenty",
        )

        if story:
            if not story.get("search"):
                story["search"] = percenty_product.get("purchase_url", p_name)
            add_to_history(story["product_name"], category)

            return {
                "blog_topic": category,
                "product_name": story["product_name"],
                "shorts_visual": story.get("style", ""),
                "story_override": story,
                "search": story.get("search", ""),
            }

    # ============================================================
    # 3순위: API 기반 콘텐츠 (GPT로 스토리 생성)
    # ============================================================
    api_data = None

    if category == "book":
        api_data = get_nyt_bestseller()
        if api_data:
            log(f"[TOPIC] NYT Book: {api_data.get('title', '')}")
    elif category == "movie":
        api_data = get_tmdb_movie()
        if api_data:
            log(f"[TOPIC] TMDB Movie: {api_data.get('title', '')}")
    elif category == "music":
        api_data = get_spotify_track()
        if api_data:
            log(f"[TOPIC] Spotify: {api_data.get('title', '')} by {api_data.get('artist', '')}")

    if api_data:
        story = build_api_story(api_data, category)
        if story:
            add_to_history(story["product_name"], category)

            return {
                "blog_topic": category,
                "product_name": story["product_name"],
                "shorts_visual": story.get("style", ""),
                "story_override": story,
                "search": story.get("search", ""),
            }

    # ============================================================
    # 4순위: 카테고리 기반 GPT 생성
    # ============================================================
    log(f"[TOPIC] Trying GPT for category: {category}")

    # 카테고리별 기본 제품명
    category_products = {
        "it-tech": "Latest Tech Gadget",
        "tech": "Smart Home Device",
        "economy": "Financial Market Update",
        "finance": "Investment Insight",
        "blockchain": "Crypto Hardware Wallet",
        "crypto": "DeFi Trading Setup",
        "book": "Bestselling Novel",
        "movie": "Trending Film",
        "music": "Hit Song Experience",
        "coffee": "Artisan Coffee Brewing",
        "k-beauty": "Korean Skincare Routine",
        "fashion": "Style Essentials",
        "travel": "Adventure Destination",
        "fitness": "Workout Gear",
        "health": "Wellness Routine",
    }

    product_name = category_products.get(category, "Daily Essential")

    story = generate_story_with_gpt(product_name, category, "")

    if story:
        add_to_history(story["product_name"], category)

        return {
            "blog_topic": category,
            "product_name": story["product_name"],
            "shorts_visual": story.get("style", ""),
            "story_override": story,
            "search": story.get("search", ""),
        }

    # ============================================================
    # 5순위: 최소 폴백 (GPT 완전 실패 시에만)
    # ============================================================
    log(f"[TOPIC] All failed, using minimal fallback")
    fallback = get_minimal_fallback(category)

    add_to_history(fallback["product_name"], category)

    return {
        "blog_topic": category,
        "product_name": fallback["product_name"],
        "shorts_visual": fallback.get("style", ""),
        "story_override": fallback,
        "search": fallback.get("search", ""),
    }
