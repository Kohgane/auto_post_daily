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

# Categories where concept visualisation is more appropriate than a product showcase.
# Normalised to lowercase with spaces (hyphens/underscores replaced) for comparison.
_CONTENT_CATEGORIES_NORM = {
    "book", "science", "self improvement", "philosophy",
    "history", "psychology", "education",
}

# Keywords in a product name that signal it is a book/content product.
_BOOK_PRODUCT_KEYWORDS = {"book", "bestseller", "novel", "reading"}


def generate_story_with_gpt(product_name: str, category: str, description: str = "", source: str = "") -> Optional[dict]:
    """GPT-4o-mini로 동적 시네마틱 스토리 생성 - 제품 중심!"""

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        log("[GPT] No API key")
        return None

    # Detect content categories where concept visualisation is more appropriate
    # than a product showcase (books, science, self-improvement, etc.)
    cat_norm = category.lower().replace("-", " ").replace("_", " ")
    is_content_category = cat_norm in _CONTENT_CATEGORIES_NORM
    is_book_product = any(kw in product_name.lower() for kw in _BOOK_PRODUCT_KEYWORDS)
    use_content_mode = is_content_category or is_book_product

    if source == "percenty":
        safe_name = product_name.replace(
            '"', "'").replace('{', '(').replace('}', ')')
        if use_content_mode:
            prompt = f"""You are creating a YouTube Shorts CINEMATIC CONCEPT VISUALIZATION video for a book/content product.

Category: {category}
Product: {safe_name}
Product Description: {description[:300] if description else 'N/A'}

YOUR TASK:
Create a 5-act CINEMATIC STORY that brings the CONTENT of this book/topic to life visually.
Do NOT just show a book sitting on a table — instead, VISUALIZE the key concepts, ideas, and themes.

APPROACH: Think of this as a "book trailer" or "concept visualization video."
- Acts 1-4: Visualize the core ideas, themes, or concepts of the topic
  - If it's a science book: show stunning visuals of the science concepts (galaxies, neurons, DNA, lab experiments, etc.)
  - If it's a self-improvement book: show transformation scenes (dark to light, chaos to order, stagnation to growth)
  - If it's a history book: show dramatic historical scenes or artifacts
  - If it's a philosophy book: show abstract philosophical imagery (mirrors, labyrinths, light/shadow)
- Act 5 (FINALE): The book itself as the elegant conclusion — placed naturally in a beautiful setting,
  making the viewer want to pick it up. This is the only act where the book-as-object should appear.

CRITICAL RULES:
- Acts 1-4 must show VISUAL CONCEPTS related to the book's topic, NOT the physical book itself
- Each act must be in a COMPLETELY DIFFERENT visual environment
- Act 5 is the only act featuring the book as a physical product
- NO people, NO hands, NO faces
- Each act must describe SPECIFIC lighting, atmosphere, and camera movement

RESPOND ONLY WITH JSON (no markdown, no explanation):
{json.dumps({
    "product_name": safe_name,
    "act1": f"Breathtaking macro shot of a neural network or DNA helix — glowing bio-luminescent connections in deep space darkness, visualizing the core science concept of {safe_name}, volumetric light, slow push-in",
    "act2": f"Epic aerial view of a vast natural landscape representing the scope of ideas in {safe_name} — sweeping mountain range at golden hour with dramatic god rays, symbolizing the grand scale of discovery, orbital camera sweep",
    "act3": f"Intimate laboratory still-life: glass beakers, molecular models, and ancient instruments bathed in warm focused spotlight, representing the empirical heart of {safe_name}, Del Toro jewel-tone color grading, mystical fog",
    "act4": f"Abstract conceptual art: swirling particles and light forming geometric patterns, visualizing the transformative ideas of {safe_name}, Tarantino bold saturated colors against deep black, dramatic low angle",
    "act5": f"The book {safe_name} itself — a beautiful hardcover naturally placed in a cozy reading nook, warm lamp light, the reader's reward after the visual journey, cover title gently highlighted, Miyazaki golden atmosphere",
    "style": "concept visualization cinematic masterpiece",
    "search": "bestseller novel hardcover book",
})}"""
        else:
            prompt = f"""You are creating a YouTube Shorts CINEMATIC PRODUCT SHOWCASE video for an affiliate product.

Category: {category}
Product: {safe_name}
Product Description: {description[:300] if description else 'N/A'}

YOUR TASK:
Create a 5-act CINEMATIC MASTERPIECE product showcase (NO people, NO hands, NO faces).
Think of this as directing a luxury magazine editorial or premium product shoot — the product is the elegant hero, naturally present in each beautifully composed scene.

- Act 1 (WES ANDERSON INTRO): Clean minimal bright room. Perfectly symmetrical, pastel-toned setting. Product naturally centered as the quiet focal point with geometric precision. Subtle warm accent light drawing the eye to it. Whimsical elegance. Slow push-in.

- Act 2 (SPIELBERG/CAMERON SPECTACLE): Outdoor golden-hour setting. Epic warm god rays illuminating the product from behind. Product featured mid-frame with a soft golden spotlight. Slow-motion orbital sweep. Product label catching reflected light.

- Act 3 (DEL TORO/TARSEM SINGH ARTISTRY): Dark moody still-life studio. Painterly, baroque composition. Rich jewel tones. Single focused spotlight on the product as a precious artifact — details and label naturally visible. Mystical fog. Extreme shallow depth of field. Every frame a painting.

- Act 4 (TARANTINO/GUY RITCHIE DRAMA): Low-angle urban or industrial environment. Cool blue ambient with strong orange rim backlight silhouetting the product. Product silhouette and brand elegantly backlit. Bold saturated colors. Dynamic camera at ground level.

- Act 5 (MIYAZAKI/JAMES GUNN FINALE): Dreamy open-sky sunset landscape. Product settled naturally in the scene with soft warm highlight. Ethereal golden particles. Spielberg emotional backlighting. Brand identity leaving a lasting but understated impression. Breathtaking wide composition.

RULES:
- NO people, NO hands, NO faces, NO human figures in ANY act
- The product should be naturally visible as a focal point — the viewer's eye should be drawn to it through lighting and composition, not by making it unnaturally large
- Think luxury magazine editorial or premium brand photography: the product is clearly there, elegantly placed, but the overall scene and atmosphere matter too
- The product's physical form should be recognizable and its label or brand identity clear, but integrated naturally into a beautiful environment
- Each act must describe SPECIFIC lighting (volumetric, rim, neon, golden hour, etc.)
- Each act must describe SPECIFIC atmosphere (fog, particles, reflections, bokeh, etc.)
- Each act must describe SPECIFIC camera angle/movement
- Every frame should feel like a MASTERPIECE painting
- Each act should take place in a DIFFERENT setting/environment for visual variety

RESPOND ONLY WITH JSON (no markdown, no explanation):
{json.dumps({
    "product_name": safe_name,
    "act1": f"Wes Anderson symmetrical frame: {safe_name} naturally centered as the quiet focal point on a clean white surface, subtle warm accent light drawing the eye, pastel accent light, product details gently visible, geometric precision, slow push-in",
    "act2": f"Spielberg god-ray spectacle: {safe_name} featured mid-frame in an outdoor golden-hour setting, soft golden spotlight creating a gentle glow, product label catching reflected light, slow orbital camera sweep",
    "act3": f"Del Toro baroque artistry: intimate close shot of {safe_name} with fine textures and label naturally visible in a dark moody studio, product as the quiet centerpiece, rich jewel-tone color grading, mystical atmospheric fog, painterly masterpiece",
    "act4": f"Tarantino low-angle drama: {safe_name} placed at a low camera angle with cool blue ambient and strong orange rim backlight, product silhouette elegantly backlit, bold saturated colors, dynamic energy",
    "act5": f"Miyazaki dreamscape finale: {safe_name} settled naturally in a dreamy sunset landscape with soft warm highlight, brand identity leaving a lasting but understated impression, ethereal golden particles, breathtaking wide composition",
    "style": "legendary director cinematic masterpiece",
    "search": "exact product search terms for shopping",
})}"""
    else:
        if use_content_mode:
            prompt = f"""You are creating a YouTube Shorts CINEMATIC CONCEPT VISUALIZATION video for a book/content product.

Category: {category}
Product: {product_name}
Additional Info: {description[:200] if description else 'N/A'}

IMPORTANT: The product name is "{product_name}". You MUST use this exact product name in your response.

YOUR TASK:
Create a 5-act CINEMATIC STORY that brings the CONTENT of this book/topic to life visually.
Do NOT just show a book sitting on a table — instead, VISUALIZE the key concepts, ideas, and themes.

APPROACH: Think of this as a "book trailer" or "concept visualization video."
- Acts 1-4: Visualize the core ideas, themes, or concepts of the topic
  - If it's a science book: show stunning visuals of the science concepts (galaxies, neurons, DNA, lab experiments, etc.)
  - If it's a self-improvement book: show transformation scenes (dark to light, chaos to order, stagnation to growth)
  - If it's a history book: show dramatic historical scenes or artifacts
  - If it's a philosophy book: show abstract philosophical imagery (mirrors, labyrinths, light/shadow)
- Act 5 (FINALE): The book itself as the elegant conclusion — placed naturally in a beautiful setting,
  making the viewer want to pick it up. This is the only act where the book-as-object should appear.

CRITICAL RULES:
- Acts 1-4 must show VISUAL CONCEPTS related to the book's topic, NOT the physical book itself
- Each act must be in a COMPLETELY DIFFERENT visual environment
- Act 5 is the only act featuring the book as a physical product
- The product_name field in your response MUST be "{product_name}"
- NO people, NO hands, NO faces
- Each act must describe SPECIFIC lighting, atmosphere, and camera movement

RESPOND ONLY WITH JSON (no markdown, no explanation):
{json.dumps({
    "product_name": product_name,
    "act1": f"Breathtaking macro shot of a neural network or DNA helix — glowing bio-luminescent connections in deep space darkness, visualizing the core concept of {product_name}, volumetric light, slow push-in",
    "act2": f"Epic aerial view of a vast natural landscape representing the scope of ideas in {product_name} — sweeping mountain range at golden hour with dramatic god rays, symbolizing the grand scale of discovery, orbital camera sweep",
    "act3": f"Intimate still-life of objects representing themes of {product_name} — antique instruments, glass elements, natural specimens under focused warm spotlight, Del Toro jewel-tone color grading, mystical fog",
    "act4": f"Abstract art installation visualizing the transformative message of {product_name} — bold geometric light patterns, flowing particles forming meaningful shapes, Tarantino saturated colors against dramatic shadows, low angle",
    "act5": f"The book {product_name} itself as the elegant finale — hardcover naturally placed in a cozy reading nook under warm lamp light, cover title clearly visible, the reward after the visual journey, Miyazaki golden atmosphere",
    "style": "concept visualization cinematic masterpiece",
    "search": product_name,
})}"""
        else:
            prompt = f"""You are creating a YouTube Shorts CINEMATIC PRODUCT SHOWCASE video for affiliate marketing.

Category: {category}
Product: {product_name}
Additional Info: {description[:200] if description else 'N/A'}

IMPORTANT: The product name is "{product_name}". You MUST use this exact product. Do NOT change or replace it with a different product.

YOUR TASK:
1. Use EXACTLY the product provided above — do NOT invent a different product name
   - The product_name field in your response MUST be "{product_name}"

2. Create a 5-act CINEMATIC MASTERPIECE product showcase (NO people, NO hands, NO faces).
   Think of this as directing a luxury magazine editorial or premium product shoot — the product is the elegant hero, naturally present in each beautifully composed scene.

- Act 1 (WES ANDERSON INTRO): Clean minimal bright room. Perfectly symmetrical, pastel-toned setting. Product naturally centered as the quiet focal point. Subtle warm accent light drawing the eye to it. Whimsical elegance. Slow push-in.

- Act 2 (SPIELBERG/CAMERON SPECTACLE): Outdoor golden-hour setting. Epic warm god rays illuminating the product from behind. Product featured mid-frame with a soft golden spotlight. Slow-motion orbital sweep. Product label catching reflected light.

- Act 3 (DEL TORO/TARSEM SINGH ARTISTRY): Dark moody still-life studio. Painterly, baroque composition. Rich jewel tones. Single focused spotlight on the product as a precious artifact — details naturally visible. Mystical fog. Extreme shallow depth of field. Every frame a painting.

- Act 4 (TARANTINO/GUY RITCHIE DRAMA): Low-angle urban or industrial environment. Cool blue ambient with strong orange rim backlight silhouetting the product. Product silhouette and brand elegantly backlit. Bold saturated colors. Dynamic camera at ground level.

- Act 5 (MIYAZAKI/JAMES GUNN FINALE): Dreamy open-sky sunset landscape. Product settled naturally in the scene with soft warm highlight. Ethereal golden particles. Spielberg emotional backlighting. Brand identity leaving a lasting but understated impression. Breathtaking wide composition.

RULES:
- NO people, NO hands, NO faces, NO human figures in ANY act
- The product should be naturally visible as a focal point — the viewer's eye should be drawn to it through lighting and composition, not by making it unnaturally large
- Think luxury magazine editorial or premium brand photography: the product is clearly there, elegantly placed, but the overall scene and atmosphere matter too
- The product's physical form should be recognizable and its label or brand identity clear, but integrated naturally into a beautiful environment
- Each act must describe SPECIFIC lighting (volumetric, rim, neon, golden hour, etc.)
- Each act must describe SPECIFIC atmosphere (fog, particles, reflections, bokeh, etc.)
- Each act must describe SPECIFIC camera angle/movement
- Every frame should feel like a MASTERPIECE painting
- Each act should take place in a DIFFERENT setting/environment for visual variety

RESPOND ONLY WITH JSON (no markdown, no explanation):
{json.dumps({
    "product_name": product_name,
    "act1": f"Wes Anderson symmetrical frame: {product_name} naturally centered as the quiet focal point on a clean white surface, subtle warm accent light drawing the eye, pastel accent light, product details gently visible, geometric precision, slow push-in",
    "act2": f"Spielberg god-ray spectacle: {product_name} featured mid-frame in an outdoor golden-hour setting, soft golden spotlight creating a gentle glow, product label catching reflected light, slow orbital camera sweep",
    "act3": f"Del Toro baroque artistry: intimate close shot of {product_name} with fine textures and label naturally visible in a dark moody studio, product as the quiet centerpiece, rich jewel-tone color grading, mystical atmospheric fog, painterly masterpiece",
    "act4": f"Tarantino low-angle drama: {product_name} placed at a low camera angle with cool blue ambient and strong orange rim backlight, product silhouette elegantly backlit, bold saturated colors, dynamic energy",
    "act5": f"Miyazaki dreamscape finale: {product_name} settled naturally in a dreamy sunset landscape with soft warm highlight, brand identity leaving a lasting but understated impression, ethereal golden particles, breathtaking wide composition",
    "style": "legendary director cinematic masterpiece",
    "search": product_name,
})}"""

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
                "max_tokens": 800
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
        # ALWAYS use the blog's actual search keyword and product name, not GPT's invention
        original_search = search if search else product_name
        original_name = product_name if product_name else gpt_story.get(
            "product_name", "")

        gpt_story["search"] = original_search
        if original_name:
            gpt_story["product_name"] = original_name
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
            "act1": "Wes Anderson symmetrical frame: premium tech device perfectly centered on clean desk with brand logo and model clearly visible, RGB accent lighting in geometric pattern, bold whimsical precision, slow revealing push-in",
            "act2": "James Cameron epic scale: slow orbital sweep around tech device, brand logo and product design sharply illuminated by golden rim lighting and RGB reflections, hyper-detailed textures catching spectacular light",
            "act3": "Tarsem Singh painterly drama: tech device as precious high-tech artifact with brand/logo clearly present, rich RGB jewel tones, dramatic atmospheric particles, product identity unmistakably in every frame",
            "act4": "Tarantino low-angle intensity: tech device from below with brand logo prominently facing camera against RGB-lit ceiling, bold saturated colors, sharp contrasts, product powerfully present",
            "act5": "James Gunn cosmic finale: complete premium battlestation with brand/logo naturally highlighted, product leaving lasting impression, spectacular RGB light, vibrant neon tones, Spielberg depth and wonder",
            "style": "legendary director cinematic masterpiece",
        },
        "tech": {
            "product_name": "Smart Device",
            "search": "smart home gadget",
            "act1": "Wes Anderson symmetrical frame: smart device perfectly centered on clean shelf with brand logo clearly visible, warm pastel spotlight on product identity, geometric precision, slow elegant push-in",
            "act2": "Spielberg wonder-lighting: god rays illuminate smart device from above, brand name and product label sharply revealed, slow orbital sweep showing every premium detail, golden rim lighting",
            "act3": "Del Toro baroque artistry: smart device packaging as precious artifact with brand/logo clearly present, rich jewel-tone color grading, mystical fog and particles, product name legible, painterly masterpiece",
            "act4": "Tarantino low-angle drama: smart device from below with brand logo prominently facing camera, bold saturated colors, sharp dramatic shadows, product identity unmistakably present",
            "act5": "Miyazaki dreamscape finale: smart device naturally placed in magical minimalist living room with brand gently highlighted, product leaving lasting impression, golden hour light, ethereal particles",
            "style": "legendary director cinematic masterpiece",
        },
        "economy": {
            "product_name": "Financial Insight",
            "search": "financial news analysis",
            "act1": "Wes Anderson symmetrical frame: premium notebook perfectly centered on dark desk with brand name/logo clearly visible on cover, warm spotlight, geometric precision, slow push-in",
            "act2": "Spielberg wonder-lighting: dramatic warm god rays illuminate notebook with brand name and cover design sharply in focus, golden rim lighting on premium pen, slow orbital sweep",
            "act3": "Del Toro baroque artistry: notebook as precious professional artifact with brand/logo clearly present, rich warm jewel tones, mystical atmospheric particles, candle-like golden light, painterly masterpiece",
            "act4": "Tarantino low-angle power: notebook from below with brand logo prominently facing camera against office window light, bold saturated warm tones, product identity powerfully present",
            "act5": "Paul Thomas Anderson epic finale: complete desk setup with brand/product naturally highlighted, product leaving lasting impression, golden morning office light, fluid camera movement, aspirational composition",
            "style": "legendary director cinematic masterpiece",
        },
        "book": {
            "product_name": "Reading Moment",
            "search": "book reading lamp",
            "act1": "Wes Anderson symmetrical frame: hardcover book perfectly centered on dark wooden table with cover title and author name clearly visible, warm lamp light, geometric shadows, slow deliberate push-in",
            "act2": "Spielberg wonder-lighting: golden lamp beam illuminates book cover with title and design sharply in focus, volumetric dust motes floating in light, every texture of cover art and binding revealed",
            "act3": "Del Toro baroque artistry: book as precious literary artifact with cover design and title clearly legible, rich warm jewel tones, mystical atmospheric dust particles, candle-like golden light, painterly masterpiece",
            "act4": "Paul Thomas Anderson fluid drama: book on reading chair with cover facing camera, title and design prominently visible, warm tracking camera movement, golden evening light, intimate intellectual energy",
            "act5": "Miyazaki cozy finale: book naturally placed in magical reading nook with cover gently highlighted, title leaving lasting impression, ethereal dust particles like memories, warm nostalgic lamp light",
            "style": "legendary director cinematic masterpiece",
        },
        "movie": {
            "product_name": "Cinema Experience",
            "search": "home theater projector",
            "act1": "Wes Anderson symmetrical frame: projector perfectly centered in dark room with brand logo clearly visible on body, pastel accent glow, geometric precision, dramatic light beam emerging, slow push-in",
            "act2": "James Cameron epic scale: slow orbital sweep around projector, brand logo and model name sharply illuminated, dramatic light beam cutting through darkness, golden rim lighting catching every premium detail",
            "act3": "Del Toro baroque luxury: projector as precious cinematic artifact with brand/logo clearly present, rich deep jewel tones, mystical light beam particles, atmospheric fog, product name visible",
            "act4": "Tarantino low-angle power: projector from below with brand logo prominently facing camera against glowing screen, bold saturated tones, sharp dramatic shadows, product identity unmistakably present",
            "act5": "Spielberg emotional finale: complete home theater with product naturally highlighted, brand leaving lasting impression, warm cinematic glow, screen luminous in darkness, Miyazaki-like particles in light beams",
            "style": "legendary director cinematic masterpiece",
        },
        "music": {
            "product_name": "Audio Escape",
            "search": "headphones wireless premium",
            "act1": "Wes Anderson symmetrical frame: premium headphones perfectly centered on a pastel-toned shelf with brand logo clearly visible, geometric props on each side, soft spotlight on product identity, slow push-in",
            "act2": "Spielberg god-ray moment: single dramatic beam of warm light illuminating the headphones from above, brand logo and product details sharply revealed, volumetric dust particles, slow orbital camera",
            "act3": "Del Toro baroque luxury: headphones as precious artifact on dark velvet with brand/logo clearly present, rich jewel-tone background, ornate frame visible, mystical fog, golden candlelight on surfaces",
            "act4": "Tarantino low-angle drama: headphones shot from below with brand logo prominently facing camera, bold color contrast, saturated warm tones, product identity unmistakably present in dramatic frame",
            "act5": "Miyazaki dreamscape finale: headphones naturally placed in magical golden sunset scene with brand gently highlighted, product leaving lasting impression, ethereal particles, warm nostalgic light",
            "style": "legendary director cinematic masterpiece",
        },
        "coffee": {
            "product_name": "Coffee Ritual",
            "search": "pour over coffee maker",
            "act1": "Wes Anderson symmetrical frame: pour-over coffee setup perfectly centered on wooden counter with brand label clearly visible on packaging, pastel morning light, geometric symmetry, slow push-in",
            "act2": "Spielberg wonder-lighting: god rays through kitchen window illuminate coffee product packaging, brand name and label sharply illuminated in golden light, orbital camera sweep, breathtaking detail",
            "act3": "Del Toro baroque artistry: coffee packaging and brand logo as precious still life artifact, product name clearly legible, rich amber jewel tones, mystical steam fog swirling, painterly masterpiece",
            "act4": "Tarantino low-angle drama: coffee product shot from below with brand/logo prominently facing camera, bold saturated warm tones, sharp dramatic shadows, product identity unmistakably present",
            "act5": "Miyazaki golden finale: complete coffee setup in magical morning light with brand naturally highlighted, product clearly visible leaving lasting impression, ethereal steam, warm nostalgic golden rays",
            "style": "legendary director cinematic masterpiece",
        },
        "k-beauty": {
            "product_name": "Skincare Routine",
            "search": "korean skincare set",
            "act1": "Wes Anderson symmetrical frame: skincare bottles perfectly centered on marble with brand labels and product names clearly visible, pastel morning mist, warm backlight halo, geometric arrangement, slow elegant push-in",
            "act2": "Spielberg wonder-lighting: dramatic god rays illuminate skincare packaging from above, brand names and product labels sharply in focus, golden rim lighting on translucent bottles, slow orbital sweep",
            "act3": "Del Toro baroque luxury: skincare packaging and brand logos as precious jewels on dark velvet, product names clearly legible, rich jewel-tone color grading, mystical atmospheric particles, extreme shallow depth of field",
            "act4": "Tarantino low-angle drama: skincare bottles from below with brand labels prominently facing camera, bold color contrasts, sharp dynamic shadows, product identity unmistakably present",
            "act5": "Miyazaki dreamscape finale: skincare collection naturally placed in magical golden vanity setting, brand/logos gently highlighted, product clearly visible leaving lasting impression, warm nostalgic light",
            "style": "legendary director cinematic masterpiece",
        },
        "fashion": {
            "product_name": "Style Moment",
            "search": "fashion accessories",
            "act1": "Wes Anderson symmetrical frame: fashion accessory perfectly centered on dark velvet with brand tag/label clearly visible, pastel color palette, geometric props, whimsical elegant atmosphere, slow push-in",
            "act2": "James Cameron epic scale: slow-motion orbital sweep around the fashion item, golden rim lighting revealing brand label and design details on every texture and stitch, product identity clearly present",
            "act3": "Tarsem Singh painterly artistry: fashion piece as precious artifact with brand logo/tag naturally visible, rich jewel-tone background, baroque luxury composition, mystical fog, painterly masterpiece",
            "act4": "Tarantino low-angle drama: fashion item shot from below with brand/logo facing camera, bold saturated colors, sharp contrasts, product design unmistakably present in intense dynamic frame",
            "act5": "James Gunn cosmic finale: fashion accessory naturally placed in impossibly beautiful aspirational setting, brand identity gently highlighted, vibrant neon and warm tones, Spielberg golden hour backlighting",
            "style": "legendary director cinematic masterpiece",
        },
        "travel": {
            "product_name": "Adventure Calling",
            "search": "travel backpack gear",
            "act1": "Wes Anderson symmetrical frame: premium travel bag perfectly centered on dark terminal floor with brand logo and label clearly visible, geometric light patterns, pastel accent hues, slow push-in",
            "act2": "James Cameron epic scale: slow orbital sweep around travel bag with brand logo sharply illuminated, golden rim lighting on premium zippers and stitching, product identity clearly revealed",
            "act3": "Tarsem Singh painterly grandeur: travel bag as precious artifact with brand/logo clearly present before massive airport windows, rich jewel-tone light, product name unmistakably visible",
            "act4": "Tarantino low-angle drama: travel bag from below with brand logo prominently facing camera, bold color contrast, saturated warm and cool tones, product identity powerfully present",
            "act5": "Spielberg emotional finale: travel bag naturally placed by window in golden afternoon light with brand gently highlighted, product leaving lasting impression, emotional lens flare, aspirational composition",
            "style": "legendary director cinematic masterpiece",
        },
        "fitness": {
            "product_name": "Training Mode",
            "search": "fitness tracker gym",
            "act1": "Wes Anderson symmetrical frame: fitness tracker perfectly centered on dark gym surface with brand logo and product display clearly visible, neon accent lighting in geometric pattern, bold whimsical precision, slow push-in",
            "act2": "James Cameron epic scale: slow-motion orbital sweep around fitness tracker, brand logo and product display sharply in focus, golden rim lighting on premium materials, hyper-detailed textures",
            "act3": "Tarsem Singh painterly drama: fitness tracker as powerful artifact with brand/logo clearly present, rich vivid jewel tones, dramatic atmospheric particles, product identity unmistakably in every frame",
            "act4": "Tarantino low-angle intensity: fitness tracker from below with brand logo prominently facing camera, bold saturated neon colors, sharp contrasts, product design dynamic and powerful",
            "act5": "Miyazaki motivational finale: fitness tracker naturally placed in golden morning gym light with brand gently highlighted, product leaving lasting impression, ethereal dust particles, warm aspirational rays",
            "style": "legendary director cinematic masterpiece",
        },
        "health": {
            "product_name": "Wellness Journey",
            "search": "health wellness tracker",
            "act1": "Wes Anderson symmetrical frame: health tracker perfectly centered on white bedside table with brand logo clearly visible, soft pastel dawn light, geometric calm, product identity present, slow gentle push-in",
            "act2": "Spielberg wonder-lighting: soft golden dawn rays illuminate health tracker with brand name and screen metrics clearly in focus, volumetric morning light, slow push-in revealing every premium detail",
            "act3": "Del Toro serene artistry: health tracker packaging as precious wellness artifact with brand/logo clearly present, rich warm jewel tones, soft mystical morning fog, painterly composition",
            "act4": "Paul Thomas Anderson fluid drama: health tracker on sunlit windowsill with brand label naturally visible, warm golden tracking shot, shallow depth of field, product unmistakably present",
            "act5": "Miyazaki wellness finale: health tracker naturally placed in golden morning setting with brand gently highlighted, product leaving lasting impression, ethereal light particles, warm nostalgic rays",
            "style": "legendary director cinematic masterpiece",
        },
        "blockchain": {
            "product_name": "Crypto Setup",
            "search": "hardware wallet crypto",
            "act1": "Wes Anderson symmetrical frame: hardware wallet perfectly centered on dark desk with brand logo and model name clearly visible, cool blue neon accent, geometric precision, cyberpunk whimsy, slow dramatic push-in",
            "act2": "James Cameron epic scale: slow orbital sweep around hardware wallet, brand logo and product name sharply illuminated by cool blue rim lighting, every premium button and surface revealed",
            "act3": "Guillermo del Toro dark artistry: hardware wallet as powerful arcane artifact with brand/logo clearly present, rich cool jewel tones, mystical blue atmospheric particles, product identity unmistakably present",
            "act4": "Tarantino low-angle power: hardware wallet from below with brand logo prominently facing camera, bold saturated cool tones, sharp contrasts, product identity powerfully present",
            "act5": "James Gunn cosmic finale: hardware wallet naturally placed in spectacular multi-monitor setup with brand gently highlighted, product leaving lasting impression, glowing charts, vibrant neon and deep blue tones",
            "style": "legendary director cinematic masterpiece",
        },
        "science": {
            "product_name": "Science Discovery",
            "search": "science bestseller book",
            "act1": "Breathtaking macro of glowing cellular structures in deep darkness, bioluminescent connections representing scientific discovery, volumetric light beams, slow push-in",
            "act2": "Epic cosmic vista — nebulae and star formations at golden hour, the vast scale of scientific understanding, Spielberg god rays and orbital camera sweep",
            "act3": "Laboratory still-life: glass beakers, molecular models, microscope under warm spotlight, rich jewel tones, atmospheric fog, Del Toro baroque composition",
            "act4": "Abstract particle visualization: swirling data and light forming scientific patterns, bold saturated colors against deep black, Tarantino dramatic low angle",
            "act5": "Science book placed in sophisticated reading space, warm lamp light on cover, title clearly visible, Miyazaki golden atmosphere, the reader's reward",
            "style": "concept visualization cinematic masterpiece",
        },
        "self-improvement": {
            "product_name": "Growth Journey",
            "search": "self improvement bestseller book",
            "act1": "Dark room gradually filling with warm golden light through opening doorway, visual metaphor for personal awakening, slow dramatic push-in",
            "act2": "Chaotic tangled threads transforming into perfect geometric order, symbolizing personal transformation, golden hour warmth, Spielberg wonder-lighting",
            "act3": "Plant growing through concrete, roots forming beautiful patterns, representing perseverance and growth, Del Toro rich jewel tones and atmospheric fog",
            "act4": "Mountain peak above clouds at dramatic sunrise, golden light breaking through, bold Tarantino colors, aspirational summit achievement, low angle",
            "act5": "Self-improvement book on clean desk beside journal and pen, warm morning light, title visible, Miyazaki soft atmosphere, inviting the journey",
            "style": "concept visualization cinematic masterpiece",
        },
    }

    return fallbacks.get(cat, {
        "product_name": "Daily Essential",
        "search": "lifestyle product",
        "act1": "Wes Anderson symmetrical frame: product perfectly centered on dark surface with brand logo softly spotlit and clearly visible, single warm spotlight, geometric precision, pastel accent hues, slow push-in",
        "act2": "Spielberg god-ray spectacle: dramatic volumetric light beams illuminate the product, brand name and packaging details sharply in focus, golden rim lighting on every surface, slow orbital camera sweep",
        "act3": "Del Toro baroque artistry: product packaging and brand logo as precious artifact on dark velvet, product name clearly legible, rich jewel-tone color grading, mystical atmospheric fog and particles",
        "act4": "Tarantino low-angle drama: product from below with brand/logo prominently facing camera against dramatic light, bold saturated colors, sharp contrasts, product identity unmistakably present",
        "act5": "Miyazaki dreamscape finale: product naturally placed in impossibly beautiful aspirational setting, brand/logo gently highlighted leaving lasting impression, ethereal golden particles, breathtaking wide composition",
        "style": "legendary director cinematic masterpiece",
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
        # Use a real audio product, not the song title
        music_products = [
            "wireless noise cancelling headphones bluetooth over ear",
            "vinyl record player turntable bluetooth",
            "portable bluetooth speaker waterproof",
            "in-ear wireless earbuds active noise cancellation",
        ]
        product_name = random.choice(music_products)
        song_info = api_data.get('title', '')
        artist_info = api_data.get('artist', '')
        description = f"Inspired by '{song_info}' by {artist_info}" if song_info else ""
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
                "source_url": blog_data.get("source_url", ""),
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
        "music": "wireless noise cancelling headphones bluetooth",
        "coffee": "Artisan Coffee Brewing",
        "k-beauty": "Korean Skincare Routine",
        "fashion": "Style Essentials",
        "travel": "Adventure Destination",
        "fitness": "Workout Gear",
        "health": "Wellness Routine",
        "science": "Science Bestseller",
        "self-improvement": "Self-Improvement Guide",
        "philosophy": "Philosophy Classic",
        "history": "History Bestseller",
        "psychology": "Psychology Insight",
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
