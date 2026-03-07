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
        prompt = f"""You are creating a YouTube Shorts CINEMATIC PRODUCT SHOWCASE video for an affiliate product.

Category: {category}
Product: {safe_name}
Product Description: {description[:300] if description else 'N/A'}

YOUR TASK:
Create a 3-act CINEMATIC product showcase (NO people, NO hands, NO faces):

- Act 1 (INTRIGUE): The product emerges from darkness or shadow. Dramatic lighting reveals it slowly. Think luxury commercial - mysterious, elegant. Describe the setting, lighting mood, and atmosphere.

- Act 2 (REVEAL): Orbital or slow-motion view showing the product's beautiful details. Golden rim lighting, bokeh, reflections on surfaces. Premium textures visible. Think Apple commercial quality.

- Act 3 (ASPIRATION): The product in a beautiful, aspirational lifestyle setting. Warm golden hour lighting, lens flare, wide shot that makes viewer want to own it. Emotional, beautiful composition.

STYLE RULES:
- NO people, NO hands, NO faces, NO human figures
- Describe LIGHTING specifically (golden, neon, volumetric, rim, etc.)
- Describe ATMOSPHERE (steam, particles, reflections, bokeh, etc.)
- Describe CAMERA MOVEMENT (slow orbit, push-in, dolly, reveal)
- Each act must feel DIFFERENT — build visual tension
- Think luxury brand commercial, not product catalog photo

RESPOND ONLY WITH JSON (no markdown, no explanation):
{{"product_name": "{safe_name}", "act1": "A sleek {safe_name} sits on a dark marble surface. A single beam of warm light cuts through darkness, illuminating it from the side. Volumetric dust particles float in the light beam. Slow push-in camera movement.", "act2": "Slow orbital shot around the {safe_name}. Golden rim lighting highlights every curve and texture. Shallow depth of field with creamy bokeh. Premium materials catch and reflect light beautifully.", "act3": "Wide shot: the {safe_name} in a stunning minimalist room. Golden hour sunlight streams through large windows, creating long warm shadows. Lens flare. Aspirational, magazine-quality composition.", "style": "luxury commercial, cinematic lighting, atmospheric", "search": "exact product search terms for shopping"}}"""
    else:
        prompt = f"""You are creating a YouTube Shorts CINEMATIC PRODUCT SHOWCASE video for affiliate marketing.

Category: {category}
Topic/Context: {product_name}
Additional Info: {description[:200] if description else 'N/A'}

YOUR TASK:
1. Think of a SPECIFIC, PURCHASABLE product that fits this category
   - NOT abstract concepts like "Style Essentials" or "Tech Experience"
   - REAL products like "Wireless Noise-Cancelling Headphones" or "Leather Tote Bag"

2. Create a 3-act CINEMATIC product showcase (NO people, NO hands, NO faces):

- Act 1 (INTRIGUE): The product emerges from darkness or shadow. Dramatic lighting reveals it slowly. Think luxury commercial - mysterious, elegant. Describe the setting, lighting mood, and atmosphere.

- Act 2 (REVEAL): Orbital or slow-motion view showing the product's beautiful details. Golden rim lighting, bokeh, reflections on surfaces. Premium textures visible. Think Apple commercial quality.

- Act 3 (ASPIRATION): The product in a beautiful, aspirational lifestyle setting. Warm golden hour lighting, lens flare, wide shot that makes viewer want to own it. Emotional, beautiful composition.

STYLE RULES:
- NO people, NO hands, NO faces, NO human figures
- Describe LIGHTING specifically (golden, neon, volumetric, rim, etc.)
- Describe ATMOSPHERE (steam, particles, reflections, bokeh, etc.)
- Describe CAMERA MOVEMENT (slow orbit, push-in, dolly, reveal)
- Each act must feel DIFFERENT — build visual tension
- Think luxury brand commercial, not product catalog photo

RESPOND ONLY WITH JSON (no markdown, no explanation):
{{"product_name": "Exact Purchasable Product Name", "act1": "A sleek [product] sits on a dark marble surface. A single beam of warm light cuts through darkness, illuminating it from the side. Volumetric dust particles float in the light beam. Slow push-in camera movement.", "act2": "Slow orbital shot around the [product]. Golden rim lighting highlights every curve and texture. Shallow depth of field with creamy bokeh. Premium materials catch and reflect light beautifully.", "act3": "Wide shot: the [product] in a stunning minimalist room. Golden hour sunlight streams through large windows, creating long warm shadows. Lens flare. Aspirational, magazine-quality composition.", "style": "luxury commercial, cinematic lighting, atmospheric", "search": "exact product search terms for Amazon/shopping"}}"""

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
            "act1": "A premium tech device emerging from darkness, RGB light creating a colorful dramatic halo, slow push-in camera movement, mysterious and exciting atmosphere",
            "act2": "Slow orbital shot around the device, golden rim lighting and RGB reflections catching premium surfaces and textures, shallow depth of field, bokeh background",
            "act3": "Wide shot of a complete premium desk setup, warm and cool lighting in harmony, long dramatic shadows, lens flare, aspirational battlestation composition",
            "style": "premium tech editorial, RGB cinematic lighting, atmospheric",
        },
        "tech": {
            "product_name": "Smart Device",
            "search": "smart home gadget",
            "act1": "A smart device emerging from darkness on a clean shelf, a single warm spotlight illuminating it from above, volumetric light, mysterious and elegant reveal",
            "act2": "Slow orbital close-up of the smart device, golden rim lighting catching its interface and premium edges, bokeh background, sleek modern design detail",
            "act3": "Wide shot of the smart device in a beautifully lit minimalist living room, golden hour light streaming through large windows, lens flare, aspirational lifestyle",
            "style": "modern premium editorial, warm cinematic light, atmospheric",
        },
        "economy": {
            "product_name": "Financial Insight",
            "search": "financial news analysis",
            "act1": "A premium notebook and pen on a dark desk, warm spotlight illuminating them from above, volumetric light, elegant and purposeful atmosphere, slow push-in",
            "act2": "Slow close-up of the notebook's pages and premium pen, golden rim lighting catching quality materials, shallow depth of field, purposeful and accomplished detail",
            "act3": "Wide shot of an organized desk with notebook, laptop, and morning coffee, golden hour light through office window, long warm shadows, aspirational professional lifestyle",
            "style": "professional lifestyle editorial, warm cinematic light, atmospheric",
        },
        "book": {
            "product_name": "Reading Moment",
            "search": "book reading lamp",
            "act1": "A hardcover book resting on a dark wooden table, a single warm lamp beam illuminating it from the side, long dramatic shadows, dust motes floating in light, mysterious and inviting",
            "act2": "Slow close-up push-in on the book's cover and spine, warm rim lighting catching texture of pages, shallow depth of field with soft bokeh, premium tactile detail",
            "act3": "Wide shot of the book on a cozy reading chair beside a lamp, golden evening light, warm shadows, a cup of tea steaming nearby, aspirational intellectual atmosphere",
            "style": "cozy literary editorial, warm lamp light, cinematic atmosphere",
        },
        "movie": {
            "product_name": "Cinema Experience",
            "search": "home theater projector",
            "act1": "A projector emerging from darkness, a dramatic beam of light cutting through the room, volumetric light rays visible, cinematic and mysterious atmosphere",
            "act2": "Slow orbital close-up of the projector lens and premium controls, golden rim lighting catching every detail, bokeh of screen glow behind, premium build quality",
            "act3": "Wide shot of a complete home theater setup, screen glowing warmly in a dark room, atmospheric light beams, aspirational luxury cinema lifestyle",
            "style": "luxury home theater editorial, dramatic cinematic light, atmospheric",
        },
        "music": {
            "product_name": "Audio Escape",
            "search": "headphones wireless premium",
            "act1": "Premium wireless headphones emerging from shadow on a dark surface, a single dramatic warm spotlight illuminating them from above, volumetric light, dust particles floating, mysterious reveal",
            "act2": "Slow orbit around the headphones, golden rim lighting catching every curve of the premium ear cups, shallow depth of field, every texture visible, luxurious close-up",
            "act3": "Wide shot of headphones resting beside a turntable, golden hour sunlight streaming through a window, long warm shadows on a clean desk, lens flare, aspirational audio lifestyle",
            "style": "luxury audio editorial, cinematic lighting, atmospheric",
        },
        "coffee": {
            "product_name": "Coffee Ritual",
            "search": "pour over coffee maker",
            "act1": "A sleek pour-over coffee setup emerging from morning shadow, warm golden light cutting through steam rising from the kettle, volumetric atmosphere, mysterious and inviting",
            "act2": "Slow orbiting close-up of coffee dripping through the filter, golden rim lighting catching each drop, steam particles in soft focus, rich textural detail",
            "act3": "Wide shot of a complete coffee setup on a wooden counter, golden hour morning light streaming through kitchen window, long warm shadows, lens flare, beautiful lifestyle moment",
            "style": "luxury lifestyle editorial, warm cinematic light, atmospheric",
        },
        "k-beauty": {
            "product_name": "Skincare Routine",
            "search": "korean skincare set",
            "act1": "Skincare bottles emerging from soft morning mist on a marble surface, warm backlight creating a halo effect, volumetric light through frosted glass, elegant and mysterious",
            "act2": "Slow orbital close-up of skincare packaging, golden rim lighting revealing premium textures and translucent liquid, bokeh background, luxurious product detail",
            "act3": "Wide shot of skincare collection arranged on a marble vanity, golden hour light streaming through sheer curtains, long soft shadows, aspirational beauty setting",
            "style": "luxury beauty editorial, soft cinematic light, atmospheric",
        },
        "fashion": {
            "product_name": "Style Moment",
            "search": "fashion accessories",
            "act1": "An elegant fashion accessory resting on dark velvet, a single warm spotlight illuminating it from above, volumetric light, dramatic shadows, mysterious luxurious reveal",
            "act2": "Slow orbit around the fashion item, golden rim lighting catching premium textures and materials, shallow depth of field, every stitch and detail visible, luxury close-up",
            "act3": "Wide shot of the fashion piece displayed against large windows with golden hour sunlight streaming in, long warm shadows, lens flare, aspirational magazine-quality composition",
            "style": "luxury fashion editorial, cinematic lighting, atmospheric",
        },
        "travel": {
            "product_name": "Adventure Calling",
            "search": "travel backpack gear",
            "act1": "A premium travel bag sitting on dark polished floor, dramatic terminal light creating long shadows, slow push-in camera, mysterious and exciting travel anticipation",
            "act2": "Slow orbit around the travel bag, golden rim lighting catching quality zippers and stitching, bokeh of airport lights behind, premium craftsmanship detail",
            "act3": "Wide shot of the travel bag by large airport windows, golden afternoon light streaming through, silhouette of planes outside, lens flare, aspirational adventure lifestyle",
            "style": "luxury travel editorial, cinematic airport lighting, atmospheric",
        },
        "fitness": {
            "product_name": "Training Mode",
            "search": "fitness tracker gym",
            "act1": "A fitness tracker on a dark surface, its display glowing with vivid neon light, dramatic shadows around it, slow push-in camera movement, dynamic and energetic atmosphere",
            "act2": "Slow orbital shot around the fitness tracker, LED display revealing glowing stats, rim lighting catching premium materials, bokeh background, sleek premium design",
            "act3": "Wide shot of the fitness tracker on a gym mat beside minimalist weights, warm morning light streaming through large windows, long dramatic shadows, motivational and aspirational",
            "style": "athletic premium editorial, dramatic lighting, cinematic",
        },
        "health": {
            "product_name": "Wellness Journey",
            "search": "health wellness tracker",
            "act1": "A health tracker on a white bedside table, soft dawn light illuminating it gently, bokeh of morning light in background, calm and peaceful awakening atmosphere",
            "act2": "Slow close-up push-in on the health tracker's display, soft golden light catching the screen metrics, shallow depth of field, premium and trustworthy feel",
            "act3": "Wide shot of the health tracker on a sunlit windowsill beside a glass of water, warm golden morning light, lens flare, aspirational wellness lifestyle",
            "style": "wellness lifestyle, soft cinematic light, serene atmosphere",
        },
        "blockchain": {
            "product_name": "Crypto Setup",
            "search": "hardware wallet crypto",
            "act1": "A hardware wallet emerging from darkness on a desk, blue neon monitor glow illuminating it dramatically, cyberpunk atmosphere, slow push-in camera, mysterious and powerful",
            "act2": "Slow orbital close-up of the hardware wallet, cool blue rim lighting revealing every button and detail, bokeh of screen glow behind, premium tech design",
            "act3": "Wide shot of hardware wallet and laptop setup, monitors displaying green glowing charts, dramatic blue ambient lighting, lens flare, aspirational tech success atmosphere",
            "style": "cyberpunk tech editorial, neon cinematic lighting, atmospheric",
        },
    }

    return fallbacks.get(cat, {
        "product_name": "Daily Essential",
        "search": "lifestyle product",
        "act1": "A product sitting on a dark surface, a single dramatic beam of warm light cuts through shadow revealing it slowly, volumetric dust particles float in light, mysterious cinematic atmosphere",
        "act2": "Slow orbital shot around the product, golden rim lighting highlights every curve and texture, shallow depth of field with creamy bokeh, premium materials catch and reflect light beautifully",
        "act3": "Wide shot of the product in a stunning minimalist setting, golden hour sunlight streams through large windows creating long warm shadows, lens flare, aspirational magazine-quality composition",
        "style": "luxury commercial, cinematic lighting, atmospheric",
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
