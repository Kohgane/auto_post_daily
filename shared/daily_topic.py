#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Daily Topic - 모든 카테고리 동적화 + 중복 방지
"""

import os
import json
import random
import requests
import base64
from pathlib import Path
from datetime import datetime
from typing import Optional, Tuple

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
    """최근 사용한 제품/주제 기록 로드"""
    try:
        if HISTORY_FILE.exists():
            with open(HISTORY_FILE) as f:
                data = json.load(f)
                return data.get("history", [])[-50:]
    except:
        pass
    return []


def save_history(history: list) -> None:
    """기록 저장"""
    try:
        HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(HISTORY_FILE, "w") as f:
            json.dump({"history": history[-50:]}, f)
    except Exception as e:
        log(f"[HISTORY] Save error: {e}")


def is_duplicate(product_name: str, category: str) -> bool:
    """최근에 사용한 제품인지 확인"""
    history = load_history()
    normalized = product_name.lower().strip()
    
    # 최근 7개에서 같은 카테고리 중복 확인
    recent = [h for h in history[-14:] if h.get("category") == category][-5:]
    
    for item in recent:
        old_product = item.get("product", "").lower()
        if old_product == normalized:
            return True
        # 50% 이상 단어 겹치면 중복
        old_words = set(old_product.split())
        new_words = set(normalized.split())
        if old_words and new_words:
            overlap = len(old_words & new_words) / max(len(old_words), len(new_words))
            if overlap > 0.5:
                return True
    return False


def add_to_history(product_name: str, category: str) -> None:
    """기록에 추가"""
    history = load_history()
    history.append({
        "product": product_name,
        "category": category,
        "date": datetime.now().strftime("%Y-%m-%d %H:%M")
    })
    save_history(history)
    log(f"[HISTORY] ✓ Added: {product_name} ({category})")


def get_non_duplicate(products: list, category: str) -> dict:
    """중복 아닌 제품 선택"""
    random.shuffle(products)
    for p in products:
        if not is_duplicate(p["product_name"], category):
            return p
    # 다 중복이면 랜덤
    return random.choice(products)


# ============================================================
# BOOK 카테고리
# ============================================================

def get_nyt_bestseller() -> Optional[dict]:
    """NYT 베스트셀러"""
    api_key = os.getenv("NYT_API_KEY")
    if not api_key:
        return None
    
    try:
        lists = ["hardcover-fiction", "hardcover-nonfiction", "young-adult-hardcover"]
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
                    "genre": chosen.replace("-", " "),
                }
    except Exception as e:
        log(f"[BOOK] NYT error: {e}")
    return None


def get_open_library_book() -> Optional[dict]:
    """Open Library에서 책"""
    subjects = ["classic_literature", "fantasy", "mystery", "science_fiction", "romance", "thriller"]
    subject = random.choice(subjects)
    
    try:
        r = requests.get(
            f"https://openlibrary.org/subjects/{subject}.json",
            params={"limit": 50},
            timeout=15
        )
        
        if r.status_code == 200:
            works = r.json().get("works", [])
            valid = [w for w in works if len(w.get("title", "")) > 5 
                     and w.get("authors") 
                     and w.get("title", "")[0].isupper()]
            if valid:
                book = random.choice(valid[:15])
                return {
                    "title": book.get("title", ""),
                    "author": book.get("authors", [{}])[0].get("name", ""),
                    "genre": subject.replace("_", " "),
                }
    except:
        pass
    return None


def get_book_products() -> list:
    """책 관련 제품들"""
    return [
        {
            "product_name": "LED Reading Lamp",
            "search": "led reading lamp adjustable brightness",
            "act1": "dark room, person reaching for lamp, ready to read",
            "act2": "warm light illuminating book, perfect ambiance",
            "act3": "cozy reading moment, peaceful evening",
            "style": "warm lamp light, cozy corner",
        },
        {
            "product_name": "Wooden Book Stand",
            "search": "wooden book stand holder adjustable",
            "act1": "struggling to hold heavy book",
            "act2": "setting up elegant book stand, hands free",
            "act3": "comfortable reading with tea in hand",
            "style": "desk setup, natural wood",
        },
        {
            "product_name": "Reading Armchair",
            "search": "comfortable reading chair armchair",
            "act1": "trying to read on uncomfortable spot",
            "act2": "sinking into plush reading chair",
            "act3": "hours later still reading, perfect spot",
            "style": "cozy armchair, reading nook",
        },
        {
            "product_name": "Leather Bookmark Set",
            "search": "leather bookmark handmade vintage",
            "act1": "about to dog-ear book page",
            "act2": "using beautiful leather bookmark instead",
            "act3": "closing book with elegant bookmark visible",
            "style": "book details, leather texture",
        },
        {
            "product_name": "Book Sleeve Protector",
            "search": "padded book sleeve protector bag",
            "act1": "worried about book damage in bag",
            "act2": "sliding book into protective sleeve",
            "act3": "book stays pristine, protection working",
            "style": "book lover essentials",
        },
    ]


def build_book_story(book: dict) -> dict:
    """책 정보로 영화감독 스타일 스토리 생성"""
    
    title = book.get("title", "")
    author = book.get("author", "")
    genre = book.get("genre", "fiction").lower()
    title_lower = title.lower()
    
    # ========== 유명 책 영화 스타일 ==========
    famous_books = {
        "alice": {
            "act1": "young girl in blue dress falling through dark tunnel, playing cards and clocks floating around her, dreamy slow motion",
            "act2": "girl standing in colorful garden with giant mushrooms and flowers, talking caterpillar on mushroom smoking hookah",
            "act3": "chaotic tea party scene, mad hatter with crazy hat, march hare, teacups flying, whimsical madness",
            "style": "Tim Burton surreal wonderland, vibrant colors, gothic whimsy",
        },
        "harry potter": {
            "act1": "young wizard on platform 9 3/4, steam train emerging through magical barrier, owl on shoulder, trunk ready",
            "act2": "grand dining hall with floating candles, enchanted ceiling showing night sky, students in robes at long tables",
            "act3": "intense duel scene, wands raised, golden and green spell lights clashing, sparks flying everywhere",
            "style": "Chris Columbus magical realism, dark academia, Alfonso Cuaron atmosphere",
        },
        "lord of the rings": {
            "act1": "small hobbit walking through lush green shire, round door houses in hills, peaceful morning",
            "act2": "fellowship walking across epic mountain ridge, snow peaks, dramatic wide shot, tiny figures against massive landscape",
            "act3": "dark volcanic mountain, glowing ring held over fire pit, dramatic shadows, fate of world at stake",
            "style": "Peter Jackson epic scale, New Zealand landscapes, Howard Shore grandeur",
        },
        "pride and prejudice": {
            "act1": "elegant ballroom full of couples dancing, chandeliers glittering, regency era costumes, first eye contact across room",
            "act2": "tense conversation in grand library, man and woman facing each other, unspoken tension, afternoon light through windows",
            "act3": "couple walking through misty morning field, finally holding hands, soft golden sunrise, love prevails",
            "style": "Joe Wright romantic naturalism, British countryside, Keira Knightley elegance",
        },
        "great gatsby": {
            "act1": "extravagant 1920s party, champagne fountains, flapper dresses, jazz band, fireworks over mansion",
            "act2": "lonely man in suit standing on dock at night, staring at green light across dark water, longing expression",
            "act3": "empty mansion morning after, confetti on floor, melancholy silence, American dream faded",
            "style": "Baz Luhrmann maximalist glamour, roaring twenties excess, tragic beauty",
        },
        "1984": {
            "act1": "grey uniformed workers walking through industrial corridor, giant screen with Big Brother face watching",
            "act2": "hidden room above antique shop, man secretly writing in diary, fear and rebellion in eyes",
            "act3": "dark interrogation room, bright light on face, broken spirit, chilling dystopia",
            "style": "Michael Radford cold dystopia, grey brutalism, Orwellian nightmare",
        },
        "sherlock holmes": {
            "act1": "foggy Victorian London street, gas lamps glowing, detective in deerstalker hat walking through mist",
            "act2": "cluttered study at 221B Baker Street, detective examining clue with magnifying glass, pipe smoke curling",
            "act3": "dramatic confrontation in dark warehouse, detective revealing solution, criminal cornered, brilliant deduction",
            "style": "Guy Ritchie kinetic energy, slow-mo deduction, Victorian action",
        },
        "dracula": {
            "act1": "horse carriage arriving at dark gothic castle on mountain, full moon, wolves howling in distance",
            "act2": "pale count descending grand staircase, cape flowing, hypnotic eyes, candles flickering",
            "act3": "vampire rising from coffin, fangs visible, victim in trance, gothic horror climax",
            "style": "Francis Ford Coppola gothic romance, Bram Stoker sensuality, operatic horror",
        },
        "frankenstein": {
            "act1": "dark laboratory filled with electrical equipment, lightning storm outside, mad scientist working",
            "act2": "creature opening eyes for first time on operating table, tragic confusion, rejection beginning",
            "act3": "creature standing alone in snowy wilderness, tragic figure against white landscape, misunderstood monster",
            "style": "James Whale expressionism, Boris Karloff tragedy, gothic science",
        },
        "little prince": {
            "act1": "pilot crashed in vast Sahara desert at night, millions of stars above, complete solitude",
            "act2": "tiny prince standing on small asteroid with single rose under glass dome, infinite space around",
            "act3": "prince meeting fox in golden wheat field, sunset colors, learning about love and loss",
            "style": "Hayao Miyazaki gentle wonder, watercolor dreamscape, Studio Ghibli heart",
        },
        "wizard of oz": {
            "act1": "farmhouse spinning inside tornado, black and white chaos, girl holding small dog",
            "act2": "stepping out into technicolor Munchkinland, everything suddenly vibrant, magical transformation",
            "act3": "emerald city glowing green in distance, yellow brick road leading forward, adventure awaits",
            "style": "Victor Fleming technicolor magic, classic Hollywood wonder, over the rainbow",
        },
        "romeo and juliet": {
            "act1": "masquerade ball, eyes meeting through crowd, instant connection, forbidden families",
            "act2": "balcony scene at night, moonlight on young lovers, whispered declarations, dangerous love",
            "act3": "tragic tomb scene, star-crossed lovers together in death, heartbreaking beauty",
            "style": "Baz Luhrmann modern passion, Wong Kar-wai slow motion romance, operatic tragedy",
        },
        "dune": {
            "act1": "vast desert planet surface, massive sand dunes stretching to horizon, tiny human figure",
            "act2": "giant sandworm erupting from desert, terrifying scale, spice glowing blue",
            "act3": "messiah figure standing before desert army, destiny fulfilled, epic conclusion",
            "style": "Denis Villeneuve epic scope, Hans Zimmer BWAAAH, IMAX grandeur",
        },
        "spirited away": {
            "act1": "abandoned theme park entrance, mysterious tunnel, family walking into unknown",
            "act2": "magical bathhouse full of spirits and gods, flying scenes over water at night",
            "act3": "girl running across water with dragon, freedom achieved, coming of age complete",
            "style": "Hayao Miyazaki magical realism, Studio Ghibli wonder, Japanese folklore beauty",
        },
    }
    
    # 유명 책 체크
    for key, story_data in famous_books.items():
        if key in title_lower:
            log(f"[BOOK] 🎬 Famous: {key}")
            display_title = title if len(title) < 30 else title[:27] + "..."
            return {
                "product_name": display_title,
                "search": f'"{title}" {author} book',
                "act1": story_data["act1"],
                "act2": story_data["act2"],
                "act3": story_data["act3"],
                "emotion": key,
                "style": story_data["style"],
            }
    
    # ========== 키워드 기반 분위기 감지 ==========
    if any(w in title_lower for w in ["anxious", "anxiety", "stress", "worry", "fear", "generation", "phone", "social"]):
        mood_type = "modern-anxiety"
    elif any(w in title_lower for w in ["happy", "joy", "happiness", "positive", "atomic", "habit", "power"]):
        mood_type = "self-improvement"
    elif any(w in title_lower for w in ["love", "heart", "romance", "kiss", "wedding", "lover"]):
        mood_type = "romance"
    elif any(w in title_lower for w in ["kill", "murder", "death", "crime", "dark", "girl", "gone", "silent", "blood"]):
        mood_type = "thriller"
    elif any(w in title_lower for w in ["magic", "wizard", "dragon", "kingdom", "throne", "witch", "sword"]):
        mood_type = "fantasy"
    elif any(w in title_lower for w in ["space", "future", "robot", "alien", "star", "mars", "machine"]):
        mood_type = "scifi"
    elif any(w in title_lower for w in ["business", "success", "money", "rich", "think", "grow", "lead", "ceo"]):
        mood_type = "business"
    elif any(w in title_lower for w in ["history", "war", "empire", "ancient", "world", "rise", "fall", "battle"]):
        mood_type = "history"
    elif any(w in title_lower for w in ["cook", "recipe", "food", "kitchen", "eat", "chef"]):
        mood_type = "cooking"
    elif any(w in title_lower for w in ["health", "body", "mind", "meditat", "sleep", "brain", "heal"]):
        mood_type = "wellness"
    elif any(w in title_lower for w in ["family", "mother", "father", "child", "parent", "home"]):
        mood_type = "family-drama"
    elif any(w in title_lower for w in ["friend", "youth", "school", "college", "teen", "coming"]):
        mood_type = "coming-of-age"
    elif any(w in title_lower for w in ["funny", "humor", "comedy", "laugh", "absurd", "weird"]):
        mood_type = "dark-comedy"
    elif any(w in title_lower for w in ["art", "music", "artist", "paint", "creat", "genius"]):
        mood_type = "artistic"
    elif any(w in title_lower for w in ["revenge", "justice", "crime", "gang", "mafia", "cartel"]):
        mood_type = "crime-revenge"
    elif any(w in title_lower for w in ["memory", "time", "past", "nostalg", "remember", "lost"]):
        mood_type = "nostalgia"
    elif any(w in title_lower for w in ["japan", "korea", "tokyo", "seoul", "asia"]):
        mood_type = "asian-cinema"
    elif any(w in title_lower for w in ["nature", "animal", "wild", "ocean", "forest", "earth"]):
        mood_type = "nature"
    else:
        mood_type = "general-fiction"
    
    # ========== 감독 스타일별 영화 장면 ==========
    director_styles = {
        "modern-anxiety": {
            "act1": "teenager alone in dark bedroom, face lit only by phone screen, endless scrolling, isolated feeling",
            "act2": "montage of kids on phones ignoring each other at lunch table, playground empty, disconnection visible",
            "act3": "phone put down, looking up at real world, friends actually talking face to face, hope returning",
            "style": "Bong Joon-ho social commentary, The Social Dilemma documentary realism",
        },
        "self-improvement": {
            "act1": "person waking up at 5am, determined expression, starting morning routine, discipline beginning",
            "act2": "montage of small wins accumulating, habits stacking, transformation happening day by day",
            "act3": "standing on mountain top or finishing marathon, achievement reached, journey complete",
            "style": "David Fincher precision, Brad Bird determination, underdog triumph",
        },
        "romance": {
            "act1": "two strangers in neon-lit Hong Kong street, rain falling, time slowing to a crawl, instant connection",
            "act2": "lovers in cramped apartment, smoking by window, city lights outside, passionate and melancholic",
            "act3": "separation at train station, beautiful sadness, love that couldn't last, poetry in motion",
            "style": "Wong Kar-wai slow motion romance, In the Mood for Love longing, neon and rain",
        },
        "thriller": {
            "act1": "quiet suburban house at night, something wrong, shadow moving past window, tension building slowly",
            "act2": "discovery of dark secret, everything is connected, paranoia setting in, trust no one",
            "act3": "final revelation in unexpected location, truth is horrifying, world will never be same",
            "style": "Bong Joon-ho thriller twist, Christopher Nolan mind-bending, David Fincher darkness",
        },
        "fantasy": {
            "act1": "young person discovering portal to magical world, wonder and fear mixing, journey beginning",
            "act2": "flying over impossible landscapes, creatures both beautiful and terrifying, epic scale",
            "act3": "final confrontation with ancient evil, magic unleashed, sacrifice and triumph",
            "style": "Hayao Miyazaki wonder and ecology, Studio Ghibli handcrafted beauty, emotional depth",
        },
        "scifi": {
            "act1": "astronaut floating in vast space, tiny against infinite stars, profound loneliness and beauty",
            "act2": "entering alien structure or future city, scale beyond human comprehension, visual awe",
            "act3": "transcendence moment, understanding universe, humanity's place revealed, tears and wonder",
            "style": "James Cameron spectacle, Denis Villeneuve atmosphere, Christopher Nolan IMAX scale",
        },
        "business": {
            "act1": "charismatic figure entering room, everyone watching, power radiating, deal about to happen",
            "act2": "rapid-fire dialogue, money moving, backstabbing and alliance, empire building",
            "act3": "standing alone at top, looking at city below, was it worth it, ambiguous victory",
            "style": "Guy Ritchie fast editing, Quentin Tarantino dialogue, The Social Network sharpness",
        },
        "history": {
            "act1": "epic wide shot of historical battle preparation, thousands of soldiers, tension before storm",
            "act2": "chaos of battle or revolution, intimate moments in massive event, humanity in history",
            "act3": "aftermath silence, changed world, survivors looking at what remains, time moves on",
            "style": "Christopher Nolan epic scale, Dunkirk intensity, historical grandeur",
        },
        "cooking": {
            "act1": "chef alone in kitchen before service, ingredients laid out like art, calm before storm",
            "act2": "kitchen in full chaos, flames dancing, knives flying, orchestra of cooking, passion visible",
            "act3": "perfect dish presented, first bite reaction, eyes closing in pleasure, food is love",
            "style": "Brad Bird Ratatouille passion, Jiro Dreams of Sushi dedication, food cinematography",
        },
        "wellness": {
            "act1": "overwhelmed person in chaotic city, anxiety visible, breaking point approaching",
            "act2": "escape to nature, meditation on mountain or beach, mind slowly clearing, peace finding",
            "act3": "return to same city, but seeing it differently, inner peace achieved, different person",
            "style": "Terrence Malick nature transcendence, Tarsem Singh visual poetry, spiritual journey",
        },
        "family-drama": {
            "act1": "dysfunctional family gathering, tension under polite surface, old wounds present",
            "act2": "secrets exploding, confrontations in beautifully composed symmetric shots, chaos in order",
            "act3": "unexpected reconciliation, family portrait moment, love despite everything, bittersweet",
            "style": "Wes Anderson symmetrical composition, pastel colors, deadpan emotion, quirky family",
        },
        "coming-of-age": {
            "act1": "teenager feeling out of place, school hallway loneliness, yearning for something more",
            "act2": "summer of discovery, first love, first heartbreak, friendship that changes everything",
            "act3": "leaving childhood behind, bittersweet growth, looking back at who they were, becoming adult",
            "style": "Greta Gerwig authenticity, Richard Linklater time passage, Shinkai Makoto yearning beauty",
        },
        "dark-comedy": {
            "act1": "absurd situation played completely straight, characters unaware of ridiculousness, dry humor",
            "act2": "escalating absurdity, uncomfortable laughter, dark truths revealed through comedy",
            "act3": "bizarre resolution that somehow makes sense, cathartic laughter, weird satisfaction",
            "style": "Yorgos Lanthimos uncomfortable absurdity, The Lobster weirdness, deadpan surreal",
        },
        "artistic": {
            "act1": "artist struggling with blank canvas or instrument, creative block, tortured genius",
            "act2": "breakthrough moment, art flowing, montage of creation, passion overwhelming",
            "act3": "completed masterpiece, emotional performance, art justifying all suffering",
            "style": "Paul Thomas Anderson character depth, Whiplash intensity, artistic obsession",
        },
        "crime-revenge": {
            "act1": "injustice committed, victim planning revenge, dark transformation beginning",
            "act2": "stylized violence, confronting enemies one by one, moral descent, cool and brutal",
            "act3": "final confrontation, revenge complete or abandoned, what has it cost, ambiguous ending",
            "style": "Quentin Tarantino stylized violence, Park Chan-wook revenge poetry, Guy Ritchie cool crime",
        },
        "nostalgia": {
            "act1": "old photograph discovered, memories flooding back, past calling present",
            "act2": "flashback to golden days, first love, childhood summers, time frozen in beauty",
            "act3": "return to present, tears and smiles, past can't return but lives in heart, Cinema Paradiso ending",
            "style": "Giuseppe Tornatore memory cinema, Cinema Paradiso nostalgia, Woody Allen Manhattan romance",
        },
        "asian-cinema": {
            "act1": "rain-soaked Seoul or Tokyo street at night, neon reflecting in puddles, lonely figure walking",
            "act2": "intimate drama in small apartment, generations clashing, tradition vs modern",
            "act3": "quiet resolution, acceptance or change, beauty in ordinary moments, emotionally devastating",
            "style": "Bong Joon-ho social drama, Park Chan-wook beauty, Wong Kar-wai melancholy",
        },
        "nature": {
            "act1": "breathtaking natural landscape, human small against nature, wonder and humility",
            "act2": "survival or discovery in wilderness, nature both beautiful and dangerous, respect earned",
            "act3": "harmony achieved with nature, lesson learned, conservation message, hope for Earth",
            "style": "James Cameron environmental epic, Avatar bioluminescence, nature documentary wonder",
        },
        "general-fiction": {
            "act1": "compelling character in beautifully composed frame, life about to change, story beginning",
            "act2": "emotional journey unfolding, visual storytelling, moments of silence that speak",
            "act3": "resolution that satisfies, character transformed, meaning found, cinema magic",
            "style": "Jim Jarmusch quiet moments, Paul Thomas Anderson character study, auteur vision",
        },
    }
    
    story = director_styles.get(mood_type, director_styles["general-fiction"])
    
    log(f"[BOOK] 🎬 '{title}' → director style: {mood_type}")
    
    display_title = title if len(title) < 30 else title[:27] + "..."
    
    return {
        "product_name": display_title,
        "search": f'"{title}" {author} book',
        "act1": story["act1"],
        "act2": story["act2"],
        "act3": story["act3"],
        "emotion": mood_type,
        "style": story["style"],
    }

# ============================================================
# MOVIE 카테고리
# ============================================================

def get_tmdb_movie() -> Optional[dict]:
    """TMDB에서 인기 영화"""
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
                genre_map = {28: "action", 35: "comedy", 27: "horror", 10749: "romance", 
                            878: "sci-fi", 53: "thriller", 18: "drama", 14: "fantasy"}
                genre_ids = movie.get("genre_ids", [])
                genre = next((genre_map[g] for g in genre_ids if g in genre_map), "drama")
                
                return {
                    "title": movie.get("title", ""),
                    "genre": genre,
                }
    except:
        pass
    return None


def get_movie_products() -> list:
    """영화 관련 제품들"""
    return [
        {
            "product_name": "4K Streaming Stick",
            "search": "4k streaming stick fire tv roku",
            "act1": "person setting up streaming device",
            "act2": "4K content loading, crisp image appearing",
            "act3": "watching stunning movie, cinema at home",
            "style": "living room, TV glow, home theater",
        },
        {
            "product_name": "Surround Sound Bar",
            "search": "surround sound bar home theater",
            "act1": "watching movie with weak TV speakers",
            "act2": "setting up sound bar, rich audio filling room",
            "act3": "immersed in movie with theater sound",
            "style": "home theater, cinematic audio",
        },
        {
            "product_name": "Mini Projector",
            "search": "mini projector 4k portable home",
            "act1": "wanting bigger screen experience",
            "act2": "projector creating huge image on wall",
            "act3": "watching epic movie on massive screen",
            "style": "dark room, big projection",
        },
        {
            "product_name": "Popcorn Maker",
            "search": "popcorn maker machine home movie",
            "act1": "preparing for movie night",
            "act2": "popcorn popping, buttery smell",
            "act3": "enjoying movie with fresh popcorn",
            "style": "cozy setup, movie night vibes",
        },
        {
            "product_name": "Cozy Throw Blanket",
            "search": "soft throw blanket cozy fleece",
            "act1": "getting ready for long movie",
            "act2": "wrapped in soft blanket, ultimate comfort",
            "act3": "cozy movie watching, perfect evening",
            "style": "soft textures, comfort",
        },
    ]


def build_movie_story(movie: dict) -> dict:
    """영화 정보로 스토리 생성"""
    title = movie.get("title", "")
    genre = movie.get("genre", "drama")
    
    scenes = {
        "action": ("intense, explosive", "person watching intense action scene, on edge of seat"),
        "comedy": ("fun, joyful", "person laughing at hilarious scene"),
        "horror": ("suspenseful, thrilling", "person peeking through fingers at scary scene"),
        "romance": ("emotional, heartwarming", "person moved by romantic scene"),
        "sci-fi": ("epic, mind-blowing", "person in awe at stunning space visuals"),
        "thriller": ("tense, gripping", "person gasping at plot twist"),
        "drama": ("emotional, powerful", "person deeply moved by dramatic scene"),
        "fantasy": ("magical, wondrous", "person amazed by magical world on screen"),
    }
    
    mood, scene = scenes.get(genre, scenes["drama"])
    
    return {
        "product_name": f"Stream '{title[:30]}'",
        "search": "4k streaming device smart tv stick",
        "act1": "person settling on couch, movie night beginning",
        "act2": f"screen showing scene from '{title}', {scene}",
        "act3": "credits rolling, amazing movie experience",
        "emotion": mood,
        "style": f"{genre} movie atmosphere, TV glow",
    }


# ============================================================
# MUSIC 카테고리
# ============================================================

def get_spotify_track() -> Optional[dict]:
    """Spotify에서 인기곡"""
    client_id = os.getenv("SPOTIFY_CLIENT_ID")
    client_secret = os.getenv("SPOTIFY_CLIENT_SECRET")
    
    if not client_id or not client_secret:
        return None
    
    try:
        auth = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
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
            "37i9dQZF1DWXRqgorJj26U",  # Rock Classics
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
    except:
        pass
    return None


def get_music_products() -> list:
    """음악 관련 제품들 - 스토리 포함"""
    return get_music_stories()
    
def get_music_stories() -> list:
    """감정 스토리가 있는 음악 시나리오"""
    return [
        # 힐링/위로 스토리
        {
            "product_name": "Wireless Over-Ear Headphones",
            "search": "wireless over ear headphones noise cancelling",
            "act1": "person sitting alone after hard day, exhausted expression, reaching for headphones",
            "act2": "music starting, eyes closing, tension leaving shoulders, peaceful expression forming",
            "act3": "slight smile appearing, music healing the soul, world feels okay again",
            "emotion": "healing, comfort, escape",
            "style": "emotional, warm lighting, intimate",
            "story_type": "healing",
        },
        # 아침 에너지 스토리
        {
            "product_name": "Smart Speaker",
            "search": "smart speaker voice assistant alexa",
            "act1": "groggy morning, alarm going off, person barely awake in bed",
            "act2": "voice command, upbeat music filling room, energy starting to flow",
            "act3": "dancing while getting ready, fully awake, day starting right",
            "emotion": "energizing, morning, motivation",
            "style": "bright morning light, energy, movement",
            "story_type": "morning",
        },
        # 운동 극복 스토리
        {
            "product_name": "Wireless Workout Earbuds",
            "search": "wireless earbuds workout sweatproof",
            "act1": "person struggling during workout, about to give up, exhausted",
            "act2": "putting in earbuds, perfect song starting, second wind coming",
            "act3": "pushing through, finishing strong, music made the difference",
            "emotion": "motivation, strength, triumph",
            "style": "workout intensity, sweat, determination",
            "story_type": "workout",
        },
        # 로맨틱 스토리
        {
            "product_name": "Portable Bluetooth Speaker",
            "search": "portable bluetooth speaker premium",
            "act1": "setting up rooftop date, fairy lights, nervous anticipation",
            "act2": "music playing from speaker, dancing together under stars",
            "act3": "perfect romantic moment, music bringing them closer",
            "emotion": "romantic, intimate, magical",
            "style": "rooftop, fairy lights, night sky",
            "story_type": "romance",
        },
        # 창작/영감 스토리
        {
            "product_name": "Studio Monitor Headphones",
            "search": "studio monitor headphones professional",
            "act1": "artist staring at blank canvas/screen, creative block, frustrated",
            "act2": "putting on headphones, inspiration striking, creativity flowing",
            "act3": "completely lost in creation, masterpiece emerging, music unlocked it",
            "emotion": "creative, inspired, flow state",
            "style": "artistic studio, creative energy, focus",
            "story_type": "creative",
        },
        # 추억/향수 스토리
        {
            "product_name": "Vinyl Record Player",
            "search": "vinyl record player turntable vintage",
            "act1": "finding old record in box, memories flooding back, nostalgic smile",
            "act2": "needle dropping, familiar song playing, transported to past",
            "act3": "eyes closed, reliving beautiful memories, music is time machine",
            "emotion": "nostalgic, memories, bittersweet",
            "style": "warm vintage, golden hour, emotional",
            "story_type": "nostalgia",
        },
        # 친구들과 파티 스토리
        {
            "product_name": "Party Bluetooth Speaker",
            "search": "bluetooth speaker loud bass party",
            "act1": "friends arriving at gathering, awkward silence, party not started",
            "act2": "speaker turning on, beat dropping, everyone starting to move",
            "act3": "full party mode, everyone dancing and laughing, music brought everyone together",
            "emotion": "fun, celebration, connection",
            "style": "party vibes, colorful lights, energy",
            "story_type": "party",
        },
        # 집중/공부 스토리
        {
            "product_name": "Noise Cancelling Earbuds",
            "search": "noise cancelling earbuds anc study",
            "act1": "trying to focus in noisy environment, distracted, frustrated",
            "act2": "putting in earbuds, ANC activating, noise disappearing, focus music starting",
            "act3": "deep focus achieved, work flowing, noise cancelled, productivity unlocked",
            "emotion": "focus, productivity, calm",
            "style": "clean workspace, concentration, peace",
            "story_type": "focus",
        },
        # 이별 극복 스토리
        {
            "product_name": "Premium Headphones",
            "search": "premium headphones high quality audio",
            "act1": "person looking at old photos, heartbreak visible, tears forming",
            "act2": "putting on headphones, sad song playing, letting emotions out",
            "act3": "tears drying, strength returning, music helped process the pain",
            "emotion": "cathartic, healing, strength",
            "style": "emotional, rain outside, intimate",
            "story_type": "heartbreak",
        },
        # 여행 모험 스토리
        {
            "product_name": "Waterproof Portable Speaker",
            "search": "waterproof bluetooth speaker outdoor",
            "act1": "packing for road trip, adventure awaiting, excitement building",
            "act2": "music playing at scenic stop, dancing on mountain/beach, freedom",
            "act3": "sunset with friends and music, perfect travel moment captured",
            "emotion": "adventure, freedom, joy",
            "style": "outdoor adventure, scenic, travel",
            "story_type": "adventure",
        },
        # 자기 발견 스토리
        {
            "product_name": "High-Fidelity Earbuds",
            "search": "high fidelity earbuds audiophile",
            "act1": "person in crowded city, feeling lost in the noise, overwhelmed",
            "act2": "earbuds in, personal soundtrack starting, finding inner peace",
            "act3": "walking confidently through crowd, in own world, music is sanctuary",
            "emotion": "self-discovery, confidence, peace",
            "style": "urban, personal moment, contrast",
            "story_type": "self",
        },
        # 아이와 함께 스토리
        {
            "product_name": "Family Smart Speaker",
            "search": "smart speaker family home",
            "act1": "parent and child in living room, bonding time needed",
            "act2": "favorite song playing, silly dancing together, pure joy",
            "act3": "laughter and hugs, music creating precious family memory",
            "emotion": "family, joy, bonding",
            "style": "warm home, family moment, genuine joy",
            "story_type": "family",
        },
    ]


def build_music_story(track: dict) -> dict:
    """음악 정보로 감정 스토리 생성"""
    
    title = track.get("title", "")
    artist = track.get("artist", "")
    
    stories = get_music_stories()
    story = random.choice(stories)
    
    # 트랙 정보가 있으면 act2에 포함
    if title and artist:
        story = story.copy()
        story["act2"] = story["act2"].replace(
            "music starting", 
            f"'{title}' by {artist} starting"
        ).replace(
            "song playing",
            f"'{title}' playing"
        ).replace(
            "beat dropping",
            f"'{title}' beat dropping"
        )
    
    return story

# ============================================================
# COFFEE 카테고리
# ============================================================

def get_coffee_products() -> list:
    """커피 관련 제품들"""
    return [
        {
            "product_name": "Pour Over Coffee Maker",
            "search": "pour over coffee maker dripper",
            "act1": "morning kitchen, reaching for coffee gear",
            "act2": "hot water swirling over grounds, aroma rising",
            "act3": "first sip, perfect brew, day starting right",
            "style": "morning light, steam, ritual",
        },
        {
            "product_name": "French Press",
            "search": "french press coffee maker stainless",
            "act1": "coarse grounds ready, kettle boiling",
            "act2": "pressing down slowly, rich coffee emerging",
            "act3": "bold cup of coffee, French press perfection",
            "style": "rich, bold, classic brewing",
        },
        {
            "product_name": "Espresso Machine",
            "search": "espresso machine home barista",
            "act1": "grinding fresh beans, tamping portafilter",
            "act2": "espresso extracting, crema forming",
            "act3": "cafe-quality shot at home, barista life",
            "style": "espresso art, cafe vibes",
        },
        {
            "product_name": "Gooseneck Kettle",
            "search": "gooseneck kettle electric temperature",
            "act1": "precision brewing, temperature matters",
            "act2": "perfect pour control, water flow just right",
            "act3": "optimal extraction, kettle made the difference",
            "style": "precision, control, craft",
        },
        {
            "product_name": "Coffee Grinder",
            "search": "burr coffee grinder electric",
            "act1": "whole beans ready, fresh grind needed",
            "act2": "beans grinding to perfect consistency",
            "act3": "freshly ground coffee, aroma explosion",
            "style": "fresh, aromatic, essential",
        },
        {
            "product_name": "Cold Brew Maker",
            "search": "cold brew coffee maker pitcher",
            "act1": "hot day, cold coffee craving",
            "act2": "smooth cold brew steeping overnight",
            "act3": "refreshing cold brew ready, summer perfect",
            "style": "cold, refreshing, smooth",
        },
        {
            "product_name": "Travel Coffee Mug",
            "search": "travel coffee mug insulated leak proof",
            "act1": "morning rush, coffee needs to travel",
            "act2": "pouring coffee into insulated mug",
            "act3": "hot coffee hours later, perfect commute",
            "style": "on the go, practical, essential",
        },
        {
            "product_name": "Milk Frother",
            "search": "milk frother electric handheld",
            "act1": "wanting cafe-style latte at home",
            "act2": "frothing milk to creamy perfection",
            "act3": "beautiful latte art, cafe quality achieved",
            "style": "latte art, creamy, cafe",
        },
    ]


# ============================================================
# K-BEAUTY 카테고리
# ============================================================

def get_kbeauty_products() -> list:
    """K-뷰티 관련 제품들"""
    return [
        {
            "product_name": "Vitamin C Serum",
            "search": "vitamin c serum korean skincare",
            "act1": "morning skincare routine, serum time",
            "act2": "applying golden serum, absorbing into skin",
            "act3": "glowing skin, vitamin C working",
            "style": "glass skin, morning glow",
        },
        {
            "product_name": "Hydrating Toner",
            "search": "hydrating toner korean essence",
            "act1": "cleansed face, hydration needed",
            "act2": "patting toner, skin drinking it in",
            "act3": "plump hydrated skin, dewy finish",
            "style": "hydration, dewy, fresh",
        },
        {
            "product_name": "Sheet Mask Set",
            "search": "korean sheet mask variety pack",
            "act1": "self-care night, mask time",
            "act2": "relaxing with sheet mask on",
            "act3": "removing mask, glowing refreshed skin",
            "style": "self-care, relaxation, glow",
        },
        {
            "product_name": "Snail Mucin Essence",
            "search": "snail mucin essence korean",
            "act1": "evening routine, repair time",
            "act2": "applying snail essence, silky texture",
            "act3": "skin repair overnight, wake up glowing",
            "style": "repair, overnight, magic",
        },
        {
            "product_name": "Sunscreen SPF50",
            "search": "korean sunscreen spf50 lightweight",
            "act1": "morning routine, sun protection needed",
            "act2": "applying lightweight sunscreen, no white cast",
            "act3": "protected and glowing, ready for day",
            "style": "protection, lightweight, daily",
        },
        {
            "product_name": "Double Cleansing Set",
            "search": "oil cleanser foam cleanser korean",
            "act1": "end of day, makeup and sunscreen to remove",
            "act2": "oil cleanser melting everything, foam following",
            "act3": "perfectly clean skin, double cleanse complete",
            "style": "cleansing, pure, evening ritual",
        },
        {
            "product_name": "Retinol Night Cream",
            "search": "retinol cream korean anti aging",
            "act1": "night routine, anti-aging step",
            "act2": "applying retinol cream, skin renewal starting",
            "act3": "wake up to smoother skin, retinol magic",
            "style": "night repair, anti-aging, renewal",
        },
        {
            "product_name": "Lip Sleeping Mask",
            "search": "lip sleeping mask korean",
            "act1": "dry lips, overnight treatment needed",
            "act2": "applying thick layer of lip mask",
            "act3": "wake up to soft plump lips, mask worked",
            "style": "overnight, lips, soft",
        },
    ]


# ============================================================
# FASHION 카테고리
# ============================================================

def get_fashion_products() -> list:
    """패션 관련 제품들"""
    return [
        {
            "product_name": "Leather Crossbody Bag",
            "search": "leather crossbody bag genuine",
            "act1": "getting ready, outfit needs finishing touch",
            "act2": "grabbing leather bag, outfit complete",
            "act3": "heading out confident, bag swinging",
            "style": "fashion, confidence, street style",
        },
        {
            "product_name": "Minimalist Watch",
            "search": "minimalist watch leather strap",
            "act1": "checking time, reaching for watch",
            "act2": "putting on elegant watch, wrist elevated",
            "act3": "timeless style, watch completes look",
            "style": "minimal, elegant, timeless",
        },
        {
            "product_name": "Canvas Tote Bag",
            "search": "canvas tote bag large",
            "act1": "heading out, need spacious bag",
            "act2": "packing essentials into canvas tote",
            "act3": "casual chic, tote perfect for day",
            "style": "casual, spacious, everyday",
        },
        {
            "product_name": "Silk Scarf",
            "search": "silk scarf designer print",
            "act1": "outfit looking plain, accessory needed",
            "act2": "tying silk scarf, instant elevation",
            "act3": "sophisticated touch, scarf made the look",
            "style": "elegant, sophisticated, accent",
        },
        {
            "product_name": "Sunglasses",
            "search": "sunglasses uv protection stylish",
            "act1": "sunny day, eyes need protection",
            "act2": "putting on stylish sunglasses",
            "act3": "cool and protected, sunglass style",
            "style": "cool, protective, statement",
        },
        {
            "product_name": "Leather Belt",
            "search": "leather belt genuine quality",
            "act1": "outfit needs structure, belt time",
            "act2": "threading quality leather belt",
            "act3": "polished look, belt ties it together",
            "style": "polished, structured, essential",
        },
        {
            "product_name": "Cashmere Sweater",
            "search": "cashmere sweater soft luxury",
            "act1": "cold weather, cozy layer needed",
            "act2": "putting on soft cashmere sweater",
            "act3": "warm and stylish, cashmere comfort",
            "style": "cozy, luxury, soft",
        },
        {
            "product_name": "White Sneakers",
            "search": "white sneakers minimal clean",
            "act1": "casual day, comfy shoes needed",
            "act2": "lacing up clean white sneakers",
            "act3": "walking in style, sneakers go with everything",
            "style": "casual, clean, versatile",
        },
    ]


# ============================================================
# TRAVEL 카테고리
# ============================================================

def get_travel_destination() -> Optional[dict]:
    """Google Places에서 여행지 (또는 하드코딩)"""
    # Google Places API는 복잡하므로 인기 여행지 리스트 사용
    destinations = [
        {"name": "Tokyo", "country": "Japan", "vibe": "neon lights, temples, anime culture"},
        {"name": "Paris", "country": "France", "vibe": "Eiffel Tower, cafes, romance"},
        {"name": "New York", "country": "USA", "vibe": "skyscrapers, Broadway, energy"},
        {"name": "Bali", "country": "Indonesia", "vibe": "beaches, temples, relaxation"},
        {"name": "Barcelona", "country": "Spain", "vibe": "Gaudi, beaches, tapas"},
        {"name": "Seoul", "country": "Korea", "vibe": "K-pop, palaces, street food"},
        {"name": "London", "country": "UK", "vibe": "Big Ben, pubs, history"},
        {"name": "Rome", "country": "Italy", "vibe": "Colosseum, pasta, ancient"},
        {"name": "Sydney", "country": "Australia", "vibe": "Opera House, beaches, nature"},
        {"name": "Dubai", "country": "UAE", "vibe": "luxury, skyscrapers, desert"},
    ]
    return random.choice(destinations)


def get_travel_products() -> list:
    """여행 관련 제품들"""
    return [
        {
            "product_name": "Carry-On Luggage",
            "search": "carry on luggage spinner lightweight",
            "act1": "packing for trip, perfect luggage needed",
            "act2": "rolling through airport, smooth spinner wheels",
            "act3": "boarding with carry-on, travel smart",
            "style": "airport, travel, adventure",
        },
        {
            "product_name": "Travel Backpack",
            "search": "travel backpack carry on approved",
            "act1": "backpacking adventure starting",
            "act2": "organized pockets, everything accessible",
            "act3": "exploring freely, backpack perfect companion",
            "style": "adventure, exploration, freedom",
        },
        {
            "product_name": "Packing Cubes Set",
            "search": "packing cubes travel organizer",
            "act1": "messy suitcase problem",
            "act2": "organizing with packing cubes, everything neat",
            "act3": "finding things instantly, cubes are genius",
            "style": "organization, neat, efficient",
        },
        {
            "product_name": "Neck Pillow",
            "search": "travel neck pillow memory foam",
            "act1": "long flight ahead, comfort needed",
            "act2": "neck pillow supporting head, relaxing",
            "act3": "arriving refreshed, pillow saved the flight",
            "style": "comfort, long haul, rest",
        },
        {
            "product_name": "Universal Adapter",
            "search": "universal travel adapter worldwide",
            "act1": "different country, different outlets",
            "act2": "universal adapter plugging in, all devices charging",
            "act3": "fully charged, ready to explore",
            "style": "practical, essential, worldwide",
        },
        {
            "product_name": "Toiletry Bag",
            "search": "toiletry bag travel hanging",
            "act1": "packing bathroom essentials",
            "act2": "organized toiletry bag, everything in place",
            "act3": "hotel bathroom setup, home comfort away",
            "style": "organized, practical, travel ready",
        },
        {
            "product_name": "Travel Camera",
            "search": "compact travel camera 4k",
            "act1": "amazing view, need to capture it",
            "act2": "compact camera taking stunning shot",
            "act3": "memories preserved, camera was worth it",
            "style": "capture, memories, adventure",
        },
    ]


def build_travel_story(destination: dict) -> dict:
    """여행지 정보로 스토리 생성"""
    name = destination.get("name", "")
    country = destination.get("country", "")
    vibe = destination.get("vibe", "")
    
    product = random.choice(get_travel_products())
    
    return {
        "product_name": product["product_name"],
        "search": product["search"],
        "act1": f"dreaming of {name}, {country}, planning the trip",
        "act2": f"traveling to {name}, {vibe}",
        "act3": f"exploring {name}, adventure of a lifetime",
        "emotion": "wanderlust, adventure",
        "style": f"travel, {vibe}",
        "destination": name,
    }


# ============================================================
# FITNESS 카테고리
# ============================================================

def get_fitness_products() -> list:
    """피트니스 관련 제품들"""
    return [
        {
            "product_name": "Fitness Tracker Band",
            "search": "fitness tracker band heart rate",
            "act1": "starting workout, checking heart rate",
            "act2": "tracking every step, every calorie",
            "act3": "workout complete, stats reviewed, progress made",
            "style": "fitness, tracking, progress",
        },
        {
            "product_name": "Yoga Mat",
            "search": "yoga mat non slip thick",
            "act1": "morning yoga, mat ready",
            "act2": "flowing through poses, mat supporting",
            "act3": "namaste, yoga session complete, centered",
            "style": "yoga, calm, flexibility",
        },
        {
            "product_name": "Resistance Bands Set",
            "search": "resistance bands workout set",
            "act1": "home workout, equipment ready",
            "act2": "resistance training, muscles burning",
            "act3": "effective workout, bands are versatile",
            "style": "home workout, strength, compact",
        },
        {
            "product_name": "Foam Roller",
            "search": "foam roller muscle recovery",
            "act1": "post-workout, muscles tight",
            "act2": "rolling out tension, releasing knots",
            "act3": "muscles recovered, ready for tomorrow",
            "style": "recovery, relief, essential",
        },
        {
            "product_name": "Wireless Workout Earbuds",
            "search": "wireless earbuds workout sweatproof",
            "act1": "gym time, music motivation needed",
            "act2": "wireless earbuds pumping beats, energy high",
            "act3": "beast mode workout, music made it happen",
            "style": "workout, music, motivation",
        },
        {
            "product_name": "Protein Shaker Bottle",
            "search": "protein shaker bottle gym",
            "act1": "post-workout, protein time",
            "act2": "shaking up smooth protein shake",
            "act3": "muscles fed, recovery starting",
            "style": "nutrition, recovery, gym",
        },
        {
            "product_name": "Adjustable Dumbbells",
            "search": "adjustable dumbbells home gym",
            "act1": "home gym setup, weights needed",
            "act2": "adjusting weight, perfect for exercise",
            "act3": "strength training at home, gym not needed",
            "style": "home gym, strength, compact",
        },
        {
            "product_name": "Smart Scale",
            "search": "smart scale body composition",
            "act1": "tracking fitness progress",
            "act2": "stepping on smart scale, data syncing",
            "act3": "progress visible, motivation boosted",
            "style": "tracking, progress, data",
        },
    ]


# ============================================================
# HEALTH 카테고리
# ============================================================

def get_health_products() -> list:
    """건강 관련 제품들"""
    return [
        {
            "product_name": "Smart Health Watch",
            "search": "smart health watch sleep tracker",
            "act1": "waking up, checking sleep score",
            "act2": "reviewing health metrics, staying informed",
            "act3": "healthy day starting, data-driven wellness",
            "style": "health, tracking, wellness",
        },
        {
            "product_name": "Air Purifier",
            "search": "air purifier hepa home",
            "act1": "stuffy room, fresh air needed",
            "act2": "air purifier running, clean air flowing",
            "act3": "breathing easy, air quality improved",
            "style": "clean air, home, wellness",
        },
        {
            "product_name": "Humidifier",
            "search": "humidifier bedroom ultrasonic",
            "act1": "dry air, skin and throat suffering",
            "act2": "humidifier misting, moisture returning",
            "act3": "comfortable sleep, humidity balanced",
            "style": "moisture, sleep, comfort",
        },
        {
            "product_name": "Massage Gun",
            "search": "massage gun percussion deep tissue",
            "act1": "sore muscles, relief needed",
            "act2": "massage gun working out tension",
            "act3": "muscles relaxed, pain gone",
            "style": "recovery, relief, muscle care",
        },
        {
            "product_name": "Blue Light Glasses",
            "search": "blue light blocking glasses computer",
            "act1": "long screen time, eyes strained",
            "act2": "putting on blue light glasses",
            "act3": "eyes relaxed, no more strain",
            "style": "eye care, screen time, modern",
        },
        {
            "product_name": "Water Bottle with Tracker",
            "search": "water bottle reminder hydration tracker",
            "act1": "forgetting to drink water",
            "act2": "smart bottle reminding, tracking intake",
            "act3": "hydration goals met, feeling great",
            "style": "hydration, reminder, health",
        },
        {
            "product_name": "Posture Corrector",
            "search": "posture corrector back support",
            "act1": "slouching at desk, back aching",
            "act2": "wearing posture corrector, spine aligned",
            "act3": "standing tall, no more back pain",
            "style": "posture, desk work, relief",
        },
        {
            "product_name": "Meditation Cushion",
            "search": "meditation cushion zafu",
            "act1": "meditation time, comfort needed",
            "act2": "sitting on cushion, proper posture",
            "act3": "deep meditation achieved, cushion helped",
            "style": "meditation, zen, mindfulness",
        },
    ]


# ============================================================
# K-CAFE 카테고리
# ============================================================

def get_kcafe_products() -> list:
    """K-카페 관련 제품들"""
    return [
        {
            "product_name": "Artisan Coffee Dripper",
            "search": "ceramic coffee dripper korean style",
            "act1": "weekend morning, slow coffee time",
            "act2": "careful pour over, watching coffee bloom",
            "act3": "savoring handcrafted cup, cafe at home",
            "style": "artisan, slow living, craft",
        },
        {
            "product_name": "Korean Tea Set",
            "search": "korean tea set ceramic traditional",
            "act1": "afternoon tea time, traditional style",
            "act2": "steeping tea, aroma filling room",
            "act3": "peaceful tea moment, tradition honored",
            "style": "traditional, peaceful, ceremony",
        },
        {
            "product_name": "Aesthetic Coffee Mug",
            "search": "aesthetic coffee mug korean style",
            "act1": "coffee ready, perfect mug needed",
            "act2": "pouring into beautiful ceramic mug",
            "act3": "Instagram-worthy coffee moment",
            "style": "aesthetic, minimalist, korean",
        },
        {
            "product_name": "Hand Drip Coffee Set",
            "search": "hand drip coffee set with scale",
            "act1": "precision coffee brewing setup",
            "act2": "weighing beans, timing pour, craft brewing",
            "act3": "barista-level coffee at home",
            "style": "precision, barista, home cafe",
        },
        {
            "product_name": "Cafe Style Dessert Plates",
            "search": "cafe dessert plates aesthetic",
            "act1": "baking complete, presentation time",
            "act2": "plating dessert on beautiful plate",
            "act3": "cafe-worthy presentation achieved",
            "style": "presentation, cafe, aesthetic",
        },
    ]


# ============================================================
# 메인 함수
# ============================================================

CATEGORY_HANDLERS = {
    "book": (get_nyt_bestseller, get_open_library_book, get_book_products, build_book_story),
    "movie": (get_tmdb_movie, None, get_movie_products, build_movie_story),
    "music": (get_spotify_track, None, get_music_products, build_music_story),
    "coffee": (None, None, get_coffee_products, None),
    "k-cafe": (None, None, get_kcafe_products, None),
    "k-beauty": (None, None, get_kbeauty_products, None),
    "fashion": (None, None, get_fashion_products, None),
    "travel": (get_travel_destination, None, get_travel_products, build_travel_story),
    "fitness": (None, None, get_fitness_products, None),
    "health": (None, None, get_health_products, None),
}


def load_shared_topic() -> dict:
    """공유 주제 로드 - Shorts용"""
    
    log("[TOPIC] === 주제 생성 시작 ===")
    
    # 환경변수에서 카테고리 확인
    category = os.getenv("CATEGORY", "").strip().lower()
    log(f"[TOPIC] CATEGORY env = '{category}'")
    
    if not category or category == "auto":
        category = "fashion"  # 기본값
        log(f"[TOPIC] Using default: {category}")
    
    # 카테고리 정규화
    category = category.replace("_", "-").replace(" ", "-")
    
    # 핸들러 찾기
    handler = CATEGORY_HANDLERS.get(category)
    
    if handler:
        api_func1, api_func2, products_func, story_builder = handler
        
        max_attempts = 5
        for attempt in range(max_attempts):
            # API 시도 (50% 확률)
            if random.random() < 0.5 and api_func1:
                result = api_func1()
                if result and story_builder:
                    story = story_builder(result)
                    if not is_duplicate(story["product_name"], category):
                        add_to_history(story["product_name"], category)
                        log(f"[TOPIC] ✓ API: {story['product_name']}")
                        return {
                            "blog_topic": category,
                            "product_name": story["product_name"],
                            "shorts_visual": story.get("style", ""),
                            "story_override": story,
                        }
            
            # 2차 API 시도
            if api_func2:
                result = api_func2()
                if result and story_builder:
                    story = story_builder(result)
                    if not is_duplicate(story["product_name"], category):
                        add_to_history(story["product_name"], category)
                        log(f"[TOPIC] ✓ API2: {story['product_name']}")
                        return {
                            "blog_topic": category,
                            "product_name": story["product_name"],
                            "shorts_visual": story.get("style", ""),
                            "story_override": story,
                        }
            
            # 제품 목록에서 선택
            if products_func:
                products = products_func()
                product = get_non_duplicate(products, category)
                if not is_duplicate(product["product_name"], category):
                    add_to_history(product["product_name"], category)
                    log(f"[TOPIC] ✓ Product: {product['product_name']}")
                    return {
                        "blog_topic": category,
                        "product_name": product["product_name"],
                        "shorts_visual": product.get("style", ""),
                        "story_override": product,
                    }
            
            log(f"[TOPIC] Attempt {attempt + 1}: duplicate, retrying...")
        
        # 최대 시도 후 강제 선택
        if products_func:
            products = products_func()
            product = random.choice(products)
            add_to_history(product["product_name"], category)
            log(f"[TOPIC] ✓ Forced: {product['product_name']}")
            return {
                "blog_topic": category,
                "product_name": product["product_name"],
                "shorts_visual": product.get("style", ""),
                "story_override": product,
            }
    
    # 핸들러 없으면 기본값
    log(f"[TOPIC] No handler for {category}, using default")
    return {
        "blog_topic": category,
        "product_name": "Daily Essential",
        "shorts_visual": "minimal, clean",
    }
