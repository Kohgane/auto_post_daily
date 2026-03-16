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
        safe_name = product_name.replace(
            '"', "'").replace('{', '(').replace('}', ')')
        prompt = f"""You are creating a YouTube Shorts CINEMATIC PRODUCT SHOWCASE video for an affiliate product.

Category: {category}
Product: {safe_name}
Product Description: {description[:300] if description else 'N/A'}

YOUR TASK:
Create a 5-act CINEMATIC MASTERPIECE product showcase (NO people, NO hands, NO faces).
Think of this as directing a luxury commercial with the visual styles of legendary filmmakers.

- Act 1 (WES ANDERSON INTRO): Perfectly symmetrical, pastel-toned setting. The product centered with geometric precision. Whimsical elegance. Slow push-in. Volumetric light cutting through shadow.

- Act 2 (SPIELBERG/CAMERON SPECTACLE): Epic, awe-inspiring view of the product. God rays, volumetric light. Slow-motion orbital sweep showing every detail. Golden rim lighting on every surface. Scale and wonder.

- Act 3 (DEL TORO/TARSEM SINGH ARTISTRY): Painterly, baroque composition. Rich jewel tones. The product as a precious artifact. Mystical fog, particles in light. Extreme shallow depth of field. Every frame a painting.

- Act 4 (TARANTINO/GUY RITCHIE DRAMA): Bold, dramatic angle. Low perspective looking up at the product. Saturated colors, sharp contrasts. Paul Thomas Anderson fluid tracking movement. Dynamic energy.

- Act 5 (MIYAZAKI/JAMES GUNN FINALE): Dreamlike, magical, breathtaking wide shot. The product in an impossibly beautiful setting. Golden hour, floating particles, Spielberg emotional backlighting. The aspirational finale.

RULES:
- NO people, NO hands, NO faces, NO human figures in ANY act
- Each act must describe SPECIFIC lighting (volumetric, rim, neon, golden hour, etc.)
- Each act must describe SPECIFIC atmosphere (fog, particles, reflections, bokeh, etc.)
- Each act must describe SPECIFIC camera angle/movement
- Every frame should feel like a MASTERPIECE painting
- Think luxury brand + art film + blockbuster combined

RESPOND ONLY WITH JSON (no markdown, no explanation):
{json.dumps({
    "product_name": safe_name,
    "act1": f"Wes Anderson symmetrical frame: {safe_name} perfectly centered, pastel accent light, geometric precision, slow push-in, volumetric light cutting through shadow",
    "act2": f"Spielberg god-ray spectacle: dramatic light beams illuminate {safe_name} from above, slow orbital camera sweep, golden rim lighting on every surface, hyper-detailed textures",
    "act3": f"Del Toro baroque artistry: {safe_name} as precious artifact on dark velvet, rich jewel-tone color grading, mystical atmospheric fog, anamorphic lens flare, painterly masterpiece",
    "act4": f"Tarantino low-angle drama: {safe_name} from below, bold saturated colors, sharp contrasts, Paul Thomas Anderson fluid tracking movement, dynamic energy",
    "act5": f"Miyazaki dreamscape finale: {safe_name} in impossibly beautiful aspirational setting, ethereal golden particles, Spielberg emotional backlighting, breathtaking wide composition",
    "style": "legendary director cinematic masterpiece",
    "search": "exact product search terms for shopping",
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
   Think of this as directing a luxury commercial with the visual styles of legendary filmmakers.

- Act 1 (WES ANDERSON INTRO): Perfectly symmetrical, pastel-toned setting. The product centered with geometric precision. Whimsical elegance. Slow push-in. Volumetric light cutting through shadow.

- Act 2 (SPIELBERG/CAMERON SPECTACLE): Epic, awe-inspiring view of the product. God rays, volumetric light. Slow-motion orbital sweep showing every detail. Golden rim lighting on every surface. Scale and wonder.

- Act 3 (DEL TORO/TARSEM SINGH ARTISTRY): Painterly, baroque composition. Rich jewel tones. The product as a precious artifact. Mystical fog, particles in light. Extreme shallow depth of field. Every frame a painting.

- Act 4 (TARANTINO/GUY RITCHIE DRAMA): Bold, dramatic angle. Low perspective looking up at the product. Saturated colors, sharp contrasts. Paul Thomas Anderson fluid tracking movement. Dynamic energy.

- Act 5 (MIYAZAKI/JAMES GUNN FINALE): Dreamlike, magical, breathtaking wide shot. The product in an impossibly beautiful setting. Golden hour, floating particles, Spielberg emotional backlighting. The aspirational finale.

RULES:
- NO people, NO hands, NO faces, NO human figures in ANY act
- Each act must describe SPECIFIC lighting (volumetric, rim, neon, golden hour, etc.)
- Each act must describe SPECIFIC atmosphere (fog, particles, reflections, bokeh, etc.)
- Each act must describe SPECIFIC camera angle/movement
- Every frame should feel like a MASTERPIECE painting
- Think luxury brand + art film + blockbuster combined

RESPOND ONLY WITH JSON (no markdown, no explanation):
{json.dumps({
    "product_name": product_name,
    "act1": f"Wes Anderson symmetrical frame: {product_name} perfectly centered, pastel accent light, geometric precision, slow push-in, volumetric light cutting through shadow",
    "act2": f"Spielberg god-ray spectacle: dramatic light beams illuminate {product_name} from above, slow orbital camera sweep, golden rim lighting on every surface, hyper-detailed textures",
    "act3": f"Del Toro baroque artistry: {product_name} as precious artifact on dark velvet, rich jewel-tone color grading, mystical atmospheric fog, anamorphic lens flare, painterly masterpiece",
    "act4": f"Tarantino low-angle drama: {product_name} from below, bold saturated colors, sharp contrasts, Paul Thomas Anderson fluid tracking movement, dynamic energy",
    "act5": f"Miyazaki dreamscape finale: {product_name} in impossibly beautiful aspirational setting, ethereal golden particles, Spielberg emotional backlighting, breathtaking wide composition",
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
            "act1": "Wes Anderson symmetrical frame: premium tech device perfectly centered on clean desk, RGB accent lighting in geometric pattern, bold whimsical precision, slow revealing push-in",
            "act2": "James Cameron epic scale: slow orbital sweep around tech device, golden rim lighting and RGB reflections on premium surfaces, hyper-detailed textures catching spectacular light",
            "act3": "Tarsem Singh painterly drama: tech device as precious high-tech artifact, rich RGB jewel tones, dramatic atmospheric particles, every frame a masterpiece of innovation",
            "act4": "Tarantino low-angle intensity: tech device from below against RGB-lit ceiling, bold saturated colors, sharp contrasts, dynamic powerful energy",
            "act5": "James Gunn cosmic finale: complete premium battlestation in spectacular RGB light, vibrant neon tones, Spielberg depth and wonder, breathtaking aspirational setup composition",
            "style": "legendary director cinematic masterpiece",
        },
        "tech": {
            "product_name": "Smart Device",
            "search": "smart home gadget",
            "act1": "Wes Anderson symmetrical frame: smart device perfectly centered on clean shelf, warm pastel spotlight, geometric precision, whimsical elegant reveal, slow push-in",
            "act2": "Spielberg wonder-lighting: god rays illuminate smart device from above, slow orbital sweep showing every premium detail, golden rim lighting, bokeh background",
            "act3": "Del Toro baroque artistry: smart device as precious artifact, rich jewel-tone color grading, mystical fog and particles, painterly masterpiece composition",
            "act4": "Tarantino low-angle drama: smart device from below against bright window light, bold saturated colors, sharp dramatic shadows, intense dynamic energy",
            "act5": "Miyazaki dreamscape finale: smart device in magical minimalist living room, golden hour light streaming through large windows, ethereal particles, aspirational lifestyle perfection",
            "style": "legendary director cinematic masterpiece",
        },
        "economy": {
            "product_name": "Financial Insight",
            "search": "financial news analysis",
            "act1": "Wes Anderson symmetrical frame: premium notebook and pen perfectly centered on dark desk, warm spotlight, geometric precision, whimsical purposeful atmosphere, slow push-in",
            "act2": "Spielberg wonder-lighting: dramatic warm god rays illuminate notebook pages from above, golden rim lighting on premium pen, slow orbital sweep showing purposeful detail",
            "act3": "Del Toro baroque artistry: notebook as precious professional artifact, rich warm jewel tones, mystical atmospheric particles, candle-like golden light, painterly masterpiece",
            "act4": "Tarantino low-angle power: notebook from below against office window light, bold saturated warm tones, sharp dramatic shadows, intense professional energy",
            "act5": "Paul Thomas Anderson epic finale: complete desk setup in golden morning office light, fluid camera movement, warm depth layers, breathtakingly aspirational professional composition",
            "style": "legendary director cinematic masterpiece",
        },
        "book": {
            "product_name": "Reading Moment",
            "search": "book reading lamp",
            "act1": "Wes Anderson symmetrical frame: hardcover book perfectly centered on dark wooden table, warm lamp light, geometric shadows, whimsical literary atmosphere, slow deliberate push-in",
            "act2": "Spielberg wonder-lighting: golden lamp beam illuminates book pages in slow push-in, volumetric dust motes floating in light, every texture of paper and binding revealed",
            "act3": "Del Toro baroque artistry: book as precious literary artifact, rich warm jewel tones, mystical atmospheric dust particles, candle-like golden light, painterly masterpiece",
            "act4": "Paul Thomas Anderson fluid drama: book on reading chair, warm tracking camera movement, golden evening light, shallow depth of field, intimate intellectual energy",
            "act5": "Miyazaki cozy finale: book in a magical reading nook, ethereal dust particles like memories, warm nostalgic lamp light, steaming tea nearby, breathtakingly beautiful composition",
            "style": "legendary director cinematic masterpiece",
        },
        "movie": {
            "product_name": "Cinema Experience",
            "search": "home theater projector",
            "act1": "Wes Anderson symmetrical frame: projector perfectly centered in dark room, pastel accent glow, geometric precision, dramatic light beam emerging, slow push-in",
            "act2": "James Cameron epic scale: slow orbital sweep around projector, dramatic light beam cutting through darkness, golden rim lighting catching every premium detail, spectacular scale",
            "act3": "Del Toro baroque luxury: projector as precious cinematic artifact, rich deep jewel tones, mystical light beam particles, atmospheric fog, every frame a masterpiece",
            "act4": "Tarantino low-angle power: projector from below against glowing screen, bold saturated tones, sharp dramatic shadows, intense cinematic energy",
            "act5": "Spielberg emotional finale: complete home theater in warm cinematic glow, screen luminous in darkness, Miyazaki-like particles in light beams, breathtakingly aspirational atmosphere",
            "style": "legendary director cinematic masterpiece",
        },
        "music": {
            "product_name": "Audio Escape",
            "search": "headphones wireless premium",
            "act1": "Wes Anderson symmetrical frame: premium headphones perfectly centered on a pastel-toned shelf, geometric props on each side, soft diffused light, whimsical elegance, slow push-in",
            "act2": "Spielberg god-ray moment: single dramatic beam of warm light illuminating the headphones from above, volumetric dust particles, slow orbital camera, every texture gleaming",
            "act3": "Del Toro baroque luxury: headphones resting on dark velvet, rich jewel-tone background, ornate frame visible, mystical fog, golden candlelight reflections on premium surfaces",
            "act4": "Tarantino low-angle drama: headphones shot from below against dramatic ceiling, bold color contrast, saturated warm tones, sharp shadows, intense dramatic energy",
            "act5": "Miyazaki dreamscape finale: headphones floating in a magical golden sunset scene, ethereal particles, warm nostalgic light streaming through clouds, breathtaking wide composition",
            "style": "legendary director cinematic masterpiece",
        },
        "coffee": {
            "product_name": "Coffee Ritual",
            "search": "pour over coffee maker",
            "act1": "Wes Anderson symmetrical frame: pour-over coffee setup perfectly centered on wooden counter, pastel morning light, geometric symmetry, whimsical meditative atmosphere, slow push-in",
            "act2": "Spielberg wonder-lighting: god rays through kitchen window illuminate coffee stream in slow motion, golden particles in steam, orbital camera sweep, breathtaking detail",
            "act3": "Del Toro baroque artistry: coffee setup as precious still life, rich amber jewel tones, mystical steam fog swirling, every surface gleaming, painterly masterpiece composition",
            "act4": "Tarantino low-angle drama: coffee dripper from below against bright window, bold saturated warm tones, sharp dramatic shadows, dynamic energy in a single frame",
            "act5": "Miyazaki golden finale: complete coffee setup in magical morning light, ethereal steam particles floating like spirits, warm nostalgic golden rays, aspirational lifestyle perfection",
            "style": "legendary director cinematic masterpiece",
        },
        "k-beauty": {
            "product_name": "Skincare Routine",
            "search": "korean skincare set",
            "act1": "Wes Anderson symmetrical frame: skincare bottles perfectly centered on marble, pastel morning mist, warm backlight halo, geometric arrangement, slow elegant push-in",
            "act2": "Spielberg wonder-lighting: dramatic god rays illuminate skincare packaging from above, golden rim lighting on translucent liquids, slow orbital sweep showing every premium texture",
            "act3": "Del Toro baroque luxury: skincare as precious jewels on dark velvet, rich jewel-tone color grading, mystical atmospheric particles, extreme shallow depth of field",
            "act4": "Tarantino low-angle drama: skincare bottles from below against bright window, bold color contrasts, sharp dynamic shadows, saturated vibrant tones",
            "act5": "Miyazaki dreamscape finale: skincare collection in a magical golden vanity setting, ethereal particles floating, warm nostalgic light through sheer curtains, breathtaking wide composition",
            "style": "legendary director cinematic masterpiece",
        },
        "fashion": {
            "product_name": "Style Moment",
            "search": "fashion accessories",
            "act1": "Wes Anderson symmetrical frame: fashion accessory perfectly centered on dark velvet, pastel color palette, geometric props, whimsical elegant atmosphere, slow deliberate push-in",
            "act2": "James Cameron epic scale: slow-motion orbital sweep around the fashion item, golden rim lighting on every texture and stitch, hyper-detailed materials catching spectacular light",
            "act3": "Tarsem Singh painterly artistry: fashion piece as precious artifact, rich jewel-tone background, baroque luxury composition, mystical fog, every frame a masterpiece painting",
            "act4": "Tarantino low-angle drama: fashion item shot from below against dramatic window light, bold saturated colors, sharp contrasts, intense dynamic energy",
            "act5": "James Gunn cosmic finale: fashion accessory in an impossibly beautiful aspirational setting, vibrant neon and warm tones, Spielberg emotional golden hour backlighting, magazine-cover perfection",
            "style": "legendary director cinematic masterpiece",
        },
        "travel": {
            "product_name": "Adventure Calling",
            "search": "travel backpack gear",
            "act1": "Wes Anderson symmetrical frame: premium travel bag perfectly centered on dark terminal floor, geometric light patterns, pastel accent hues, whimsical adventure anticipation, slow push-in",
            "act2": "James Cameron epic scale: slow orbital sweep around travel bag, golden rim lighting on premium zippers and stitching, hyper-detailed craftsmanship catching spectacular light",
            "act3": "Tarsem Singh painterly grandeur: travel bag as precious artifact before massive airport windows, rich jewel-tone light, planes silhouetted outside, every frame a masterpiece",
            "act4": "Tarantino low-angle drama: travel bag from below against terminal ceiling lights, bold color contrast, saturated warm and cool tones, intense adventure energy",
            "act5": "Spielberg emotional finale: travel bag by window in golden afternoon light, emotional lens flare, depth layers of airport life, breathtaking aspirational adventure composition",
            "style": "legendary director cinematic masterpiece",
        },
        "fitness": {
            "product_name": "Training Mode",
            "search": "fitness tracker gym",
            "act1": "Wes Anderson symmetrical frame: fitness tracker perfectly centered on dark gym surface, neon accent lighting in geometric pattern, bold whimsical precision, slow push-in",
            "act2": "James Cameron epic scale: slow-motion orbital sweep around fitness tracker, glowing LED stats, golden rim lighting on premium materials, hyper-detailed textures, spectacular light",
            "act3": "Tarsem Singh painterly drama: fitness tracker as powerful artifact, rich vivid jewel tones, dramatic atmospheric particles, every frame a masterpiece of athletic ambition",
            "act4": "Tarantino low-angle intensity: fitness tracker from below against dramatic gym windows, bold saturated neon colors, sharp contrasts, dynamic powerful energy",
            "act5": "Miyazaki motivational finale: fitness tracker in golden morning gym light, ethereal dust particles, warm aspirational rays through large windows, breathtaking motivational composition",
            "style": "legendary director cinematic masterpiece",
        },
        "health": {
            "product_name": "Wellness Journey",
            "search": "health wellness tracker",
            "act1": "Wes Anderson symmetrical frame: health tracker perfectly centered on white bedside table, soft pastel dawn light, geometric calm, slow gentle push-in",
            "act2": "Spielberg wonder-lighting: soft golden dawn rays illuminate health tracker screen metrics, volumetric morning light, slow push-in revealing every premium detail",
            "act3": "Del Toro serene artistry: health tracker as precious wellness artifact, rich warm jewel tones, soft mystical morning fog, every surface beautifully lit, painterly composition",
            "act4": "Paul Thomas Anderson fluid drama: health tracker on sunlit windowsill, warm golden tracking shot, shallow depth of field, calm purposeful energy",
            "act5": "Miyazaki wellness finale: health tracker in golden morning setting, ethereal light particles, warm nostalgic rays through sheer curtains, aspirational wellness lifestyle perfection",
            "style": "legendary director cinematic masterpiece",
        },
        "blockchain": {
            "product_name": "Crypto Setup",
            "search": "hardware wallet crypto",
            "act1": "Wes Anderson symmetrical frame: hardware wallet perfectly centered on dark desk, cool blue neon accent, geometric precision, cyberpunk whimsy, slow dramatic push-in",
            "act2": "James Cameron epic scale: slow orbital sweep around hardware wallet, cool blue rim lighting revealing every premium button and surface, hyper-detailed crypto tech detail",
            "act3": "Guillermo del Toro dark artistry: hardware wallet as powerful arcane artifact, rich cool jewel tones, mystical blue atmospheric particles, every frame a cyberpunk masterpiece",
            "act4": "Tarantino low-angle power: hardware wallet from below against glowing monitor screens, bold saturated cool tones, sharp contrasts, intense financial power energy",
            "act5": "James Gunn cosmic finale: hardware wallet in spectacular multi-monitor setup, glowing charts, vibrant neon and deep blue tones, Spielberg dramatic backlighting, aspirational crypto success",
            "style": "legendary director cinematic masterpiece",
        },
    }

    return fallbacks.get(cat, {
        "product_name": "Daily Essential",
        "search": "lifestyle product",
        "act1": "Wes Anderson symmetrical frame: product perfectly centered on dark surface, single warm spotlight, geometric precision, pastel accent hues, whimsical elegant reveal, slow push-in",
        "act2": "Spielberg god-ray spectacle: dramatic volumetric light beams illuminate the product, golden rim lighting on every surface, slow orbital camera sweep, hyper-detailed textures gleaming",
        "act3": "Del Toro baroque artistry: product as precious artifact on dark velvet, rich jewel-tone color grading, mystical atmospheric fog and particles, anamorphic lens flare, painterly masterpiece",
        "act4": "Tarantino low-angle drama: product from below against dramatic light, bold saturated colors, sharp contrasts, dynamic energy frozen in a spectacular frame",
        "act5": "Miyazaki dreamscape finale: product in an impossibly beautiful aspirational setting, ethereal golden particles, warm nostalgic light, breathtaking wide composition, magazine-cover perfection",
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
