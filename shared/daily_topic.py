#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Daily Topic - 모든 카테고리 동적화 + 중복 방지 + 영화 감독 스타일
"""

import os
import json
import random
import requests
import base64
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
            overlap = len(old_words & new_words) / max(len(old_words), len(new_words))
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


def get_non_duplicate(products: list, category: str) -> dict:
    random.shuffle(products)
    for p in products:
        if not is_duplicate(p["product_name"], category):
            return p
    return random.choice(products)


# ============================================================
# BOOK 카테고리
# ============================================================

def get_nyt_bestseller() -> Optional[dict]:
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


def build_book_story(book: dict) -> dict:
    """책 정보로 진짜 영화 촬영 스타일 스토리 생성"""
    
    title = book.get("title", "")
    author = book.get("author", "")
    genre = book.get("genre", "fiction").lower()
    title_lower = title.lower()
    
    # ========== 유명 책 영화 스타일 ==========
    famous_books = {
        "alice": {
            "act1": "WIDE SHOT: girl in blue dress tumbling through endless dark void, playing cards and pocket watches floating past in slow motion, hair flowing upward",
            "act2": "TRACKING SHOT: walking through oversized garden, mushrooms towering like trees, Cheshire cat grin fading in and out of frame",
            "act3": "CHAOTIC HANDHELD: mad tea party table spinning, teacups flying, Hatter laughing maniacally, pure visual chaos",
            "style": "Tim Burton, fisheye lens distortion, saturated colors",
        },
        "harry potter": {
            "act1": "STEADICAM: boy pushing cart through crowded station, disappearing through brick wall, magical platform revealed",
            "act2": "CRANE SHOT: great hall ceiling dissolving into night sky, thousands of floating candles, wonder on young faces",
            "act3": "CLOSE-UP to WIDE: wand duel, spells colliding mid-air, golden sparks exploding outward",
            "style": "Alfonso Cuaron, long takes, natural lighting with magic",
        },
        "lord of the rings": {
            "act1": "AERIAL DRONE: green rolling hills of the Shire, round hobbit doors, smoke rising from chimneys, peaceful morning",
            "act2": "HELICOPTER SHOT: tiny fellowship crossing massive snowy mountain ridge, epic scale",
            "act3": "EXTREME CLOSE-UP: ring glowing on chain, volcanic fire reflected, sweat on skin, fate of world in one moment",
            "style": "Peter Jackson, epic New Zealand landscape, MASSIVE scale",
        },
        "pride and prejudice": {
            "act1": "STEADICAM BALLROOM: weaving through dancing couples, finding her face in the crowd, time slowing",
            "act2": "TWO-SHOT TENSION: facing each other in grand library, afternoon light through windows, words unspoken",
            "act3": "GOLDEN HOUR WIDE: couple walking through misty morning field, finally together, soft sunrise",
            "style": "Joe Wright, British countryside, long flowing takes",
        },
        "great gatsby": {
            "act1": "CRANE DOWN: into extravagant 1920s party, champagne fountains, confetti, jazz band, pure excess",
            "act2": "DOLLY IN: lonely man on dock at night, green light across dark water, longing in eyes",
            "act3": "STATIC WIDE: empty mansion morning after, confetti on floor, American dream dying",
            "style": "Baz Luhrmann, maximalist glamour, tragic beauty",
        },
        "1984": {
            "act1": "SURVEILLANCE POV: grey workers marching through industrial corridor, Big Brother watching",
            "act2": "INTIMATE HANDHELD: hidden room, man writing forbidden diary, fear and hope in eyes",
            "act3": "HARSH OVERHEAD LIGHT: interrogation room, spirit breaking, dystopia winning",
            "style": "cold brutalism, Orwellian nightmare, desaturated",
        },
        "sherlock holmes": {
            "act1": "FOGGY STEADICAM: Victorian London street, gas lamps glowing, detective silhouette in mist",
            "act2": "WHIP PANS: cluttered 221B study, magnifying glass examining clue, rapid deduction montage",
            "act3": "SLOW-MO CONFRONTATION: warehouse showdown, solution revealed, criminal cornered",
            "style": "Guy Ritchie, kinetic editing, Victorian action",
        },
        "dracula": {
            "act1": "WIDE ESTABLISHING: carriage arriving at gothic castle on cliff, full moon, wolves howling",
            "act2": "LOW ANGLE: Count descending staircase, cape flowing, hypnotic eyes, candles flickering",
            "act3": "DUTCH ANGLE: vampire rising from coffin, fangs visible, gothic horror climax",
            "style": "Francis Ford Coppola gothic, operatic horror, red and black",
        },
        "frankenstein": {
            "act1": "EXPRESSIONIST LIGHTING: dark laboratory, electrical equipment sparking, lightning outside",
            "act2": "CLOSE-UP: creature's eyes opening for first time, confusion, tragedy beginning",
            "act3": "WIDE DESOLATE: creature alone in snowy wilderness, misunderstood monster",
            "style": "James Whale expressionism, gothic tragedy, chiaroscuro",
        },
        "little prince": {
            "act1": "EXTREME WIDE: pilot crashed in vast Sahara desert at night, millions of stars above",
            "act2": "WHIMSICAL FLOATING: tiny prince on small asteroid with rose under glass dome",
            "act3": "GOLDEN HOUR: prince meeting fox in wheat field, sunset colors, watercolor feeling",
            "style": "Hayao Miyazaki gentle wonder, Studio Ghibli heart, soft pastels",
        },
        "wizard of oz": {
            "act1": "BLACK AND WHITE CHAOS: farmhouse spinning in tornado, girl clutching dog",
            "act2": "COLOR EXPLOSION: stepping into technicolor Munchkinland, magical transformation",
            "act3": "GLEAMING WIDE: emerald city on horizon, yellow brick road stretching forward",
            "style": "classic Hollywood technicolor, over the rainbow magic",
        },
        "romeo and juliet": {
            "act1": "SLOW-MO THROUGH CROWD: masquerade ball, eyes meeting, instant recognition, forbidden",
            "act2": "MOONLIT CLOSE-UP: balcony scene, faces inches apart, whispered love",
            "act3": "TRAGIC TABLEAU: tomb scene, lovers together in death, devastating beauty",
            "style": "Baz Luhrmann modern passion, operatic tragedy",
        },
        "dune": {
            "act1": "IMAX WIDE: endless sand dunes stretching to horizon, tiny human figure",
            "act2": "TERRIFYING SCALE: sandworm erupting from desert, spice glowing blue",
            "act3": "EPIC LOW ANGLE: messiah figure before desert army, destiny fulfilled",
            "style": "Denis Villeneuve, Hans Zimmer BWAAAH, IMAX grandeur",
        },
        "moby dick": {
            "act1": "SHIP BOW POV: vessel heading into vast grey ocean, obsession beginning",
            "act2": "UNDERWATER GLIMPSE: white whale shadow in deep, terror and awe",
            "act3": "CHAOTIC HANDHELD: final confrontation, whale breaching, ship destroyed, obsession's price",
            "style": "maritime epic, stormy seas, man vs nature",
        },
        "jane eyre": {
            "act1": "COLD INSTITUTIONAL: lonely orphan at harsh school, resilience forming",
            "act2": "CANDLELIT MYSTERY: dark manor corridors, secrets in shadows, forbidden attraction",
            "act3": "MOORS WIDE: independent woman, finding love on own terms",
            "style": "gothic romance, moody Yorkshire, candlelight",
        },
        "wuthering heights": {
            "act1": "STORMY MOORS: wild landscape, wind howling, untamed passion",
            "act2": "INTENSE TWO-SHOT: Heathcliff and Catherine, forbidden love, destroying each other",
            "act3": "GHOSTLY WIDE: spirit on the moors, love beyond death",
            "style": "gothic wild, stormy passion, haunting",
        },
        "count of monte cristo": {
            "act1": "DARK PRISON: innocent man in chains, years passing in single shot, revenge brewing",
            "act2": "TRANSFORMATION MONTAGE: emerging wealthy, planning elaborate revenge, becoming the Count",
            "act3": "CONFRONTATION: facing betrayers one by one, justice or vengeance, moral reckoning",
            "style": "Alexandre Dumas epic, revenge thriller, period grandeur",
        },
        "crime and punishment": {
            "act1": "CLAUSTROPHOBIC POV: walking through cramped St. Petersburg streets, guilt building",
            "act2": "PSYCHOLOGICAL CLOSE-UP: paranoia visible in eyes, confession urge growing",
            "act3": "REDEMPTION WIDE: accepting punishment, soul finding peace",
            "style": "Dostoevsky psychological depth, Russian grimness, moral weight",
        },
        "to kill a mockingbird": {
            "act1": "NOSTALGIC SUMMER: Southern town through child's eyes, innocence still intact",
            "act2": "COURTROOM DRAMA: father defending innocent man, justice on trial",
            "act3": "LOSS OF INNOCENCE: children understanding evil exists, growing up",
            "style": "American classic, 1930s South, moral courage",
        },
        "the shining": {
            "act1": "STEADICAM FOLLOWING: family arriving at isolated hotel, snow coming, dread building",
            "act2": "SYMMETRICAL HORROR: twin girls in hallway, blood elevator, madness spreading",
            "act3": "MAZE CHASE: frozen terror, hedge maze pursuit, horror climax",
            "style": "Stanley Kubrick, Steadicam horror, symmetrical dread",
        },
        "hunger games": {
            "act1": "SHAKY DOCUMENTARY: poverty district, reaping day fear, sister volunteered for",
            "act2": "ARENA WIDE: brutal survival game beginning, teen warriors, kill or die",
            "act3": "DEFIANT CLOSE-UP: refusing to play by rules, sparking revolution",
            "style": "dystopian YA, shaky realism, revolution aesthetic",
        },
        "gone girl": {
            "act1": "UNRELIABLE NARRATOR: perfect marriage surface, cracks underneath, wife missing",
            "act2": "TWIST REVEAL: everything you believed is wrong, perspective shattering",
            "act3": "DARK RESOLUTION: trapped in toxic love, no escape, chilling ending",
            "style": "David Fincher, cold precision, twist thriller",
        },
    }
    
    # 유명 책 체크
    for key, story_data in famous_books.items():
        if key in title_lower:
            log(f"[BOOK] Famous: {key}")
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
    if any(w in title_lower for w in ["told", "regret", "sorry", "forgive", "only", "wish", "miss", "never"]):
        mood_type = "regret-romance"
    elif any(w in title_lower for w in ["love", "heart", "romance", "kiss", "wedding", "lover"]):
        mood_type = "romance"
    elif any(w in title_lower for w in ["anxious", "anxiety", "stress", "worry", "fear", "generation"]):
        mood_type = "modern-anxiety"
    elif any(w in title_lower for w in ["kill", "murder", "death", "crime", "dark", "girl", "gone", "silent"]):
        mood_type = "thriller"
    elif any(w in title_lower for w in ["magic", "wizard", "dragon", "kingdom", "throne", "witch"]):
        mood_type = "fantasy"
    elif any(w in title_lower for w in ["space", "future", "robot", "alien", "star", "mars"]):
        mood_type = "scifi"
    elif any(w in title_lower for w in ["family", "mother", "father", "child", "home", "parent"]):
        mood_type = "family-drama"
    elif any(w in title_lower for w in ["friend", "youth", "school", "teen", "coming", "summer"]):
        mood_type = "coming-of-age"
    elif any(w in title_lower for w in ["memory", "time", "past", "remember", "lost", "years"]):
        mood_type = "nostalgia"
    elif any(w in title_lower for w in ["war", "battle", "soldier", "army", "empire"]):
        mood_type = "war-epic"
    elif any(w in title_lower for w in ["funny", "humor", "comedy", "laugh", "absurd"]):
        mood_type = "dark-comedy"
    elif any(w in title_lower for w in ["revenge", "justice", "betray"]):
        mood_type = "revenge"
    elif any(w in title_lower for w in ["success", "habit", "think", "grow", "power", "win"]):
        mood_type = "self-improvement"
    elif any(w in title_lower for w in ["cook", "recipe", "food", "chef", "kitchen"]):
        mood_type = "food"
    else:
        mood_type = "general-drama"
    
    # ========== 진짜 영화 촬영 스타일 ==========
    cinema_shots = {
        "regret-romance": {
            "act1": "CLOSE-UP: eyes staring at old photograph, single tear forming, natural window light, shallow depth of field",
            "act2": "FLASHBACK MONTAGE: happy memories in warm golden tones, laughing together, hands touching, moments gone forever",
            "act3": "LONG TAKE: standing alone at train station platform, train departing, frozen in frame, rain starting",
            "style": "Wong Kar-wai, step-printed slow motion, melancholic beauty",
        },
        "romance": {
            "act1": "TWO-SHOT: strangers in crowded subway, eyes meeting, world blurring around them, only they are in focus",
            "act2": "TRACKING SHOT: walking together through rainy city night, sharing umbrella, neon reflecting in puddles",
            "act3": "CLOSE-UP INTERCUT: faces inches apart, breathing visible, moment before kiss stretching forever",
            "style": "Wong Kar-wai, In the Mood for Love, slow motion longing",
        },
        "modern-anxiety": {
            "act1": "OVERHEAD SHOT: teenager in dark room, only phone screen illuminating face, blue light glow, isolation",
            "act2": "SPLIT SCREEN: multiple kids scrolling alone, same pose, same emptiness, systemic problem",
            "act3": "DOLLY IN: phone put down, looking up at window, real world waiting, hope beginning",
            "style": "Bong Joon-ho social realism, cold digital palette",
        },
        "thriller": {
            "act1": "STEADICAM: walking through empty house at night, shadows moving in periphery, tension building",
            "act2": "HANDHELD CHASE: running through dark corridors, heavy breathing, pursuer unseen but felt",
            "act3": "STATIC WIDE: confrontation in isolated location, truth revealed, no escape",
            "style": "David Fincher, desaturated palette, Se7en darkness",
        },
        "fantasy": {
            "act1": "REVEAL SHOT: ordinary wardrobe opens to impossible winter forest, wonder on face, stepping through",
            "act2": "SWEEPING CRANE: magical kingdom revealed, impossible architecture, creatures flying",
            "act3": "EPIC WIDE: final stand against darkness, magic erupting, destiny fulfilled",
            "style": "Guillermo del Toro, Pan's Labyrinth wonder, tangible fantasy",
        },
        "scifi": {
            "act1": "EXTREME WIDE: tiny spacecraft against infinite starfield, existential scale, silence of space",
            "act2": "POV HELMET CAM: exploring alien structure, lights activating, incomprehensible",
            "act3": "ABSTRACT: transcendence sequence, beyond human comprehension, 2001 stargate",
            "style": "Denis Villeneuve atmosphere, James Cameron scale, Kubrick mystery",
        },
        "family-drama": {
            "act1": "CENTERED WIDE: family at dinner table, uncomfortable silence, tension underneath, Wes Anderson symmetry",
            "act2": "WHIP PANS: argument escalating, cutting between faces, old resentments exploding",
            "act3": "SLOW ZOOM OUT: family in frame together, imperfect but united, bittersweet",
            "style": "Wes Anderson symmetry, pastel palette, deadpan emotion",
        },
        "coming-of-age": {
            "act1": "GOLDEN HOUR: teenager biking through suburban streets, summer light, fleeting youth",
            "act2": "INTIMATE HANDHELD: first love moment, nervous energy, authentic awkwardness",
            "act3": "MAGIC HOUR WIDE: looking back at childhood home, leaving forever, becoming adult",
            "style": "Shinkai Makoto hyperreal beauty, Greta Gerwig authenticity",
        },
        "nostalgia": {
            "act1": "MACRO TO WIDE: old photo discovered in box, dust particles in light, memory triggering",
            "act2": "DREAM SEQUENCE: past in warm sepia, faces of people now gone, beautiful and painful",
            "act3": "RETURN TO PRESENT: same location now, years later, what remains, Cinema Paradiso tears",
            "style": "Giuseppe Tornatore memory cinema, Woody Allen Manhattan",
        },
        "war-epic": {
            "act1": "BEACH LANDING POV: soldiers running into chaos, explosions, sand and blood, Saving Private Ryan",
            "act2": "BROTHERHOOD MOMENT: quiet before battle, soldiers as humans, fear and courage",
            "act3": "AFTERMATH WIDE: battlefield silence, cost of war visible, questioning everything",
            "style": "Christopher Nolan Dunkirk intensity, desaturated, visceral",
        },
        "dark-comedy": {
            "act1": "DEADPAN WIDE: absurd situation played completely straight, characters unaware of ridiculousness",
            "act2": "UNCOMFORTABLE CLOSE-UP: escalating absurdity, dark truths revealed through comedy",
            "act3": "SURREAL RESOLUTION: bizarre ending that somehow makes sense, weird satisfaction",
            "style": "Yorgos Lanthimos uncomfortable absurdity, The Lobster weirdness",
        },
        "revenge": {
            "act1": "SLOW BURN: injustice witnessed, anger building in eyes, transformation beginning",
            "act2": "STYLIZED VIOLENCE: confronting enemies one by one, cool and brutal, Tarantino energy",
            "act3": "AMBIGUOUS END: revenge complete, but at what cost, hollow victory",
            "style": "Park Chan-wook Oldboy poetry, Quentin Tarantino style",
        },
        "self-improvement": {
            "act1": "BEFORE STATE: person struggling, chaos around them, rock bottom visible",
            "act2": "TRANSFORMATION MONTAGE: small wins accumulating, discipline building, progress",
            "act3": "ACHIEVEMENT MOMENT: standing at summit, goal reached, journey complete",
            "style": "inspirational documentary, sunrise aesthetic, triumphant",
        },
        "food": {
            "act1": "KITCHEN PREP: chef alone with ingredients, ritual beginning, passion visible",
            "act2": "COOKING ACTION: flames dancing, knife skills, beautiful chaos, sensory overload",
            "act3": "FIRST BITE: perfect dish presented, eyes closing in pleasure, food is love",
            "style": "Brad Bird Ratatouille, Chef's Table cinematography",
        },
        "general-drama": {
            "act1": "PORTRAIT CLOSE-UP: face telling entire story without words, natural light, intimate",
            "act2": "OBSERVATIONAL: life unfolding naturally, documentary feel, authentic moments",
            "act3": "FINAL FRAME: character in environment, changed by journey, open ending",
            "style": "Jim Jarmusch quiet observation, A24 intimacy",
        },
    }
    
    story = cinema_shots.get(mood_type, cinema_shots["general-drama"])
    
    log(f"[BOOK] '{title}' -> cinema style: {mood_type}")
    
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


def get_book_products() -> list:
    return [
        {
            "product_name": "LED Reading Lamp",
            "search": "led reading lamp adjustable brightness",
            "act1": "CLOSE-UP: hand reaching for lamp switch in dark room, anticipation",
            "act2": "WARM GLOW: light illuminating book pages, perfect reading ambiance",
            "act3": "WIDE COZY: person lost in book, lamp casting soft circle of light",
            "style": "intimate evening, warm tones, cozy comfort",
        },
        {
            "product_name": "Wooden Book Stand",
            "search": "wooden book stand holder adjustable",
            "act1": "PROBLEM SHOT: hands tired from holding heavy book, frustration",
            "act2": "SOLUTION: elegant wooden stand holding book perfectly, hands free",
            "act3": "ENJOYMENT: comfortable reading with tea, stand doing the work",
            "style": "natural wood aesthetic, ergonomic satisfaction",
        },
        {
            "product_name": "Reading Armchair",
            "search": "comfortable reading chair armchair",
            "act1": "SEARCHING: trying different spots to read, none comfortable",
            "act2": "DISCOVERY: sinking into perfect armchair, blanket nearby",
            "act3": "BLISS: hours later still reading, haven't moved, perfect spot found",
            "style": "cozy nook, ultimate comfort, reading paradise",
        },
        {
            "product_name": "Leather Bookmark Set",
            "search": "leather bookmark handmade vintage",
            "act1": "CLOSE-UP: finger about to dog-ear page, hesitation",
            "act2": "BETTER WAY: sliding beautiful leather bookmark between pages",
            "act3": "SATISFACTION: closing book with elegant bookmark visible, proper reader",
            "style": "book lover aesthetic, leather texture, ritual",
        },
        {
            "product_name": "Book Sleeve Protector",
            "search": "padded book sleeve protector bag",
            "act1": "WORRY: putting book in bag, imagining damage, corners bending",
            "act2": "PROTECTION: sliding book into padded sleeve, secure",
            "act3": "RELIEF: pulling out pristine book later, protection worked",
            "style": "practical care, book preservation",
        },
    ]


# ============================================================
# MOVIE 카테고리
# ============================================================

def get_tmdb_movie() -> Optional[dict]:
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
                            878: "sci-fi", 53: "thriller", 18: "drama", 14: "fantasy", 16: "animation"}
                genre_ids = movie.get("genre_ids", [])
                genre = next((genre_map[g] for g in genre_ids if g in genre_map), "drama")
                
                return {
                    "title": movie.get("title", ""),
                    "genre": genre,
                }
    except:
        pass
    return None


def build_movie_story(movie: dict) -> dict:
    title = movie.get("title", "")
    genre = movie.get("genre", "drama")
    
    genre_scenes = {
        "action": {
            "act1": "LIVING ROOM: person settling on couch, popcorn ready, action movie starting",
            "act2": "SCREEN REFLECTION: explosions and chases reflecting in viewer's wide eyes, on edge of seat",
            "act3": "REACTION SHOT: viewer pumping fist at climax, adrenaline rush, amazing movie",
            "style": "home theater energy, action spectacle reflected",
        },
        "comedy": {
            "act1": "COZY SETUP: person getting comfortable, comedy night, snacks ready",
            "act2": "GENUINE LAUGH: viewer bursting into uncontrollable laughter, pure joy",
            "act3": "WIPING TEARS: laughing so hard crying, best comedy ever, stomach hurting",
            "style": "warm bright energy, genuine laughter captured",
        },
        "horror": {
            "act1": "DARK ROOM: only TV light, blanket ready for hiding, horror movie starting",
            "act2": "PEEK THROUGH FINGERS: viewer barely watching, tension unbearable",
            "act3": "JUMP SCARE REACTION: screaming and laughing, thrilling horror experience",
            "style": "dark atmosphere, TV glow only, tension",
        },
        "romance": {
            "act1": "EVENING SETUP: wine poured, tissues nearby, romantic movie beginning",
            "act2": "EMOTIONAL: viewer moved by love story, hand on heart",
            "act3": "HAPPY TEARS: crying at beautiful ending, love wins, perfect movie",
            "style": "soft warm lighting, emotional viewing",
        },
        "sci-fi": {
            "act1": "HOME THEATER: sound system on, sci-fi epic loading, ready for journey",
            "act2": "AWE: viewer's face lit by stunning space visuals, mouth open",
            "act3": "MIND BLOWN: sitting in silence after, processing what just happened",
            "style": "blue sci-fi glow, immersive viewing",
        },
        "thriller": {
            "act1": "TENSE SETUP: late night, thriller starting, can't look away",
            "act2": "EDGE OF SEAT: leaning forward, gripping armrest, tension unbearable",
            "act3": "TWIST REACTION: gasping at reveal, didn't see it coming, brilliant",
            "style": "dramatic lighting, thriller tension",
        },
        "drama": {
            "act1": "QUIET EVENING: settling in for serious film, focused attention",
            "act2": "MOVED: viewer deeply affected by powerful scene, emotional",
            "act3": "PROCESSING: credits rolling, sitting in silence, impactful film",
            "style": "intimate viewing, emotional depth",
        },
        "fantasy": {
            "act1": "ADVENTURE READY: fantasy epic starting, world about to unfold",
            "act2": "WONDER: viewer transported to magical world, childlike joy",
            "act3": "EPIC SATISFACTION: journey complete, amazing adventure experienced",
            "style": "magical atmosphere, wonder",
        },
        "animation": {
            "act1": "FAMILY SETUP: everyone on couch, animated movie starting, all ages",
            "act2": "COLORFUL JOY: faces lit by vibrant animation, smiles all around",
            "act3": "HEARTWARMED: family touched by story, beautiful animation magic",
            "style": "colorful vibrant, family joy",
        },
    }
    
    scene = genre_scenes.get(genre, genre_scenes["drama"])
    
    return {
        "product_name": f"Stream '{title[:25]}'",
        "search": f'"{title}" movie streaming',  # ← 영화 제목으로!
        "act1": scene["act1"],
        "act2": scene["act2"],
        "act3": scene["act3"],
        "emotion": genre,
        "style": scene["style"],
    }


def get_movie_products() -> list:
    return [
        {
            "product_name": "4K Streaming Stick",
            "search": "4k streaming stick fire tv roku",
            "act1": "WIDE: dark living room, TV off, person reaching for remote, anticipation",
            "act2": "GLOW: 4K content playing, crisp details visible, viewer absorbed",
            "act3": "REACTION: genuine enjoyment, occasional smile, movie night success",
            "style": "home cinema, TV glow, intimate viewing",
        },
        {
            "product_name": "Surround Sound Bar",
            "search": "surround sound bar dolby atmos home theater",
            "act1": "CLOSE-UP: sleek sound bar under TV, subtle LED indicator, room quiet",
            "act2": "AUDIO VISUAL: sound waves subtly rippling through air like heat shimmer, viewer's hair slightly moving from bass, goosebumps forming on arm, immersive audio felt not just heard",
            "act3": "WIDE: person leaning back eyes closed, feeling the music/movie wash over them, transcendent audio experience, slight smile of pure satisfaction",
            "style": "audio visualization, subtle sound waves in air, synesthesia aesthetic, Denis Villeneuve Dune audio experience",
        },
        {
            "product_name": "Mini Projector",
            "search": "mini projector 4k portable home theater",
            "act1": "SETUP: compact projector on coffee table, light beam cutting through dark room",
            "act2": "MASSIVE: huge image on wall, way bigger than any TV, viewer tiny against giant screen",
            "act3": "OUTDOOR: projector under stars, blankets on grass, magical outdoor cinema",
            "style": "projection magic, big screen dreams, versatile cinema",
        },
        {
            "product_name": "Wireless Subwoofer",
            "search": "wireless subwoofer home theater deep bass",
            "act1": "DETAIL: subwoofer in corner, subtle design, power indicator glowing",
            "act2": "BASS DROP: visible vibration in water glass on table, person feeling bass in chest, expression of awe, air itself seems to pulse",
            "act3": "IMPACT: action scene moment, bass hits, viewer physically reacts, visceral audio experience",
            "style": "bass visualization, vibration aesthetic, feel the sound",
        },
        {
            "product_name": "Noise Cancelling Headphones",
            "search": "noise cancelling headphones wireless premium",
            "act1": "CHAOS: busy noisy environment, person overwhelmed, reaching for headphones",
            "act2": "SILENCE: headphones on, world goes muted, visual noise fades to soft blur, only person in focus, bubble of peace",
            "act3": "BLISS: eyes closed, slight movement to unheard music, personal concert, world doesn't exist",
            "style": "noise cancellation visualized, world fading out, personal sanctuary",
        },
    ]


# ============================================================
# MUSIC 카테고리
# ============================================================

def get_spotify_track() -> Optional[dict]:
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
            "37i9dQZF1DXcBWIGoYBM5M",
            "37i9dQZF1DX4JAvHpjipBk",
            "37i9dQZF1DWXRqgorJj26U",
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


def get_music_stories() -> list:
    return [
        {
            "product_name": "Wireless Over-Ear Headphones",
            "search": "wireless over ear headphones noise cancelling",
            "act1": "EXHAUSTED: person after hard day, world too loud, reaching for headphones",
            "act2": "ESCAPE: music starting, eyes closing, shoulders dropping, stress leaving",
            "act3": "PEACE: slight smile forming, transported somewhere better, healing happening",
            "style": "Wong Kar-wai intimate, warm lighting, personal escape",
        },
        {
            "product_name": "True Wireless Earbuds",
            "search": "true wireless earbuds bluetooth anc",
            "act1": "MORNING RUSH: getting ready, grabbing compact earbuds case",
            "act2": "COMMUTE: crowded subway, but in own world, personal soundtrack playing",
            "act3": "ARRIVAL: stepping out energized, music made the journey",
            "style": "urban energy, personal bubble in chaos",
        },
        {
            "product_name": "Portable Bluetooth Speaker",
            "search": "portable bluetooth speaker waterproof",
            "act1": "SETUP: beach or park, placing speaker, friends gathering",
            "act2": "PARTY: music filling outdoor space, everyone dancing, vibes perfect",
            "act3": "SUNSET: golden hour, music continuing, perfect day with friends",
            "style": "outdoor joy, social energy, summer vibes",
        },
        {
            "product_name": "Vinyl Record Player",
            "search": "vinyl record player turntable vintage",
            "act1": "DISCOVERY: finding old record, memories flooding back",
            "act2": "RITUAL: needle dropping, crackle starting, warm analog sound filling room",
            "act3": "NOSTALGIA: eyes closed, transported to another time, music is time machine",
            "style": "Giuseppe Tornatore nostalgia, warm vintage, Cinema Paradiso feeling",
        },
        {
            "product_name": "Smart Speaker",
            "search": "smart speaker voice assistant",
            "act1": "GROGGY MORNING: barely awake, voice command to play music",
            "act2": "ENERGY: upbeat song filling room, starting to move, waking up",
            "act3": "DANCING: fully awake now, dancing while getting ready, great morning",
            "style": "bright morning energy, smart home convenience",
        },
        {
            "product_name": "Studio Monitor Headphones",
            "search": "studio monitor headphones professional",
            "act1": "CREATIVE BLOCK: artist staring at blank screen, frustrated, stuck",
            "act2": "INSPIRATION: putting on headphones, music flowing, creativity unlocking",
            "act3": "FLOW STATE: completely lost in creation, music enabling art",
            "style": "Paul Thomas Anderson artistic intensity, creative process",
        },
        {
            "product_name": "Noise Cancelling Earbuds",
            "search": "noise cancelling earbuds anc",
            "act1": "CHAOS: trying to focus, noise everywhere, impossible to concentrate",
            "act2": "SILENCE: ANC activating, world going quiet, focus music starting",
            "act3": "PRODUCTIVITY: deep work achieved, hours passing, noise cancelled completely",
            "style": "clean focus, productivity zen",
        },
        {
            "product_name": "Party Speaker",
            "search": "bluetooth speaker loud bass party",
            "act1": "AWKWARD: party not started, people standing around, needs music",
            "act2": "IGNITION: beat dropping, first person starting to move, energy building",
            "act3": "FULL PARTY: everyone dancing, speaker was the catalyst, legendary night",
            "style": "party energy, colorful lights, celebration",
        },
    ]


def build_music_story(track: dict) -> dict:
    title = track.get("title", "")
    artist = track.get("artist", "")
    
    stories = get_music_stories()
    story = random.choice(stories).copy()
    
    if title and artist:
        story["act2"] = story["act2"].replace("music starting", f"'{title}' by {artist} starting")
        story["act2"] = story["act2"].replace("music flowing", f"'{title}' flowing")
        story["act2"] = story["act2"].replace("beat dropping", f"'{title}' dropping")
    
    return story


def get_music_products() -> list:
    return get_music_stories()


# ============================================================
# COFFEE 카테고리
# ============================================================

def get_coffee_products() -> list:
    return [
        {
            "product_name": "Pour Over Coffee Maker",
            "search": "pour over coffee maker dripper",
            "act1": "MORNING RITUAL: kitchen quiet, kettle heating, beans waiting",
            "act2": "PROCESS: slow pour in circles, coffee blooming, steam rising, meditation",
            "act3": "REWARD: first sip, eyes closing, perfect cup achieved",
            "style": "slow living aesthetic, morning ritual, craft coffee",
        },
        {
            "product_name": "French Press",
            "search": "french press coffee maker glass",
            "act1": "PREP: coarse grounds measured, kettle ready, anticipation",
            "act2": "PATIENCE: waiting the perfect four minutes, watching coffee steep",
            "act3": "PRESS: slow plunge, rich coffee pouring, bold flavor reward",
            "style": "classic brewing, rich bold aesthetic",
        },
        {
            "product_name": "Espresso Machine",
            "search": "espresso machine home barista",
            "act1": "BARISTA MODE: grinding beans, tamping portafilter, serious about coffee",
            "act2": "EXTRACTION: espresso flowing like honey, perfect crema forming",
            "act3": "CAFE QUALITY: sipping perfect shot, cafe not needed anymore",
            "style": "home barista, espresso art, professional vibes",
        },
        {
            "product_name": "Gooseneck Kettle",
            "search": "gooseneck kettle electric temperature",
            "act1": "PRECISION: setting exact temperature, pour over requires control",
            "act2": "CONTROL: thin stream hitting grounds perfectly, spiral pour",
            "act3": "DIFFERENCE: tasting the improvement, kettle was worth it",
            "style": "precision brewing, control aesthetic",
        },
        {
            "product_name": "Coffee Grinder",
            "search": "burr coffee grinder electric",
            "act1": "UPGRADE: whole beans ready, fresh grind makes difference",
            "act2": "GRINDING: burr grinder working, even grounds, aroma exploding",
            "act3": "FRESHNESS: brewing with just-ground coffee, next level flavor",
            "style": "fresh grinding, aroma focus",
        },
        {
            "product_name": "Cold Brew Maker",
            "search": "cold brew coffee maker pitcher",
            "act1": "SUMMER PREP: hot day coming, setting up overnight cold brew",
            "act2": "PATIENCE: coffee steeping in fridge, 12 hours of anticipation",
            "act3": "REFRESH: pouring smooth cold brew over ice, summer perfect",
            "style": "cold refreshing, smooth summer vibes",
        },
        {
            "product_name": "Travel Coffee Mug",
            "search": "travel coffee mug insulated",
            "act1": "RUSH: morning chaos, coffee needs to travel, grabbing mug",
            "act2": "SECURE: pouring coffee, lid locked, ready to go",
            "act3": "HOT STILL: hours later, coffee still hot, mug delivered",
            "style": "on-the-go life, practical essential",
        },
        {
            "product_name": "Milk Frother",
            "search": "milk frother electric handheld",
            "act1": "CAFE CRAVING: wanting latte art at home, frother ready",
            "act2": "FROTHING: milk transforming into silky microfoam, magic happening",
            "act3": "LATTE ART: pouring heart into coffee, cafe achieved at home",
            "style": "latte art dreams, creamy perfection",
        },
    ]


# ============================================================
# K-BEAUTY 카테고리
# ============================================================

def get_kbeauty_products() -> list:
    return [
        {
            "product_name": "Vitamin C Serum",
            "search": "vitamin c serum korean skincare",
            "act1": "MORNING: bathroom mirror, starting glow routine, serum ready",
            "act2": "APPLICATION: golden drops on fingertips, patting into skin, absorbing",
            "act3": "GLOW: skin looking radiant, vitamin C working, glass skin closer",
            "style": "K-beauty aesthetic, glass skin journey, morning ritual",
        },
        {
            "product_name": "Hydrating Toner",
            "search": "hydrating toner korean essence",
            "act1": "CLEANSED: fresh face, skin feeling tight, hydration needed",
            "act2": "LAYERS: patting toner with hands, 7-skin method, drinking it in",
            "act3": "PLUMP: skin bouncy and hydrated, toner did the job",
            "style": "hydration focus, dewy aesthetic",
        },
        {
            "product_name": "Sheet Mask Set",
            "search": "korean sheet mask variety pack",
            "act1": "SELF-CARE: evening free, choosing mask flavor, treating yourself",
            "act2": "RELAXATION: mask on, lying back, essence working, peaceful",
            "act3": "REVEAL: removing mask, glowing skin underneath, spa at home",
            "style": "self-care ritual, mask time, spa vibes",
        },
        {
            "product_name": "Snail Mucin Essence",
            "search": "snail mucin essence korean",
            "act1": "NIGHT ROUTINE: time for repair, snail essence ready",
            "act2": "TEXTURE: gel texture spreading, slight tackiness, working in",
            "act3": "MORNING AFTER: wake up to plump repaired skin, snail magic",
            "style": "overnight repair, K-beauty secret ingredient",
        },
        {
            "product_name": "Sunscreen SPF50",
            "search": "korean sunscreen spf50 lightweight",
            "act1": "LAST STEP: skincare done, protection needed, sunscreen time",
            "act2": "APPLICATION: lightweight formula, no white cast, disappears into skin",
            "act3": "PROTECTED: ready for day, skin safe from sun, glow preserved",
            "style": "protection essential, lightweight finish",
        },
        {
            "product_name": "Double Cleansing Set",
            "search": "oil cleanser foam cleanser korean",
            "act1": "END OF DAY: makeup and sunscreen layered, deep cleanse needed",
            "act2": "MELT: oil cleanser dissolving everything, then foam purifying",
            "act3": "SQUEAKY: perfectly clean base, ready for skincare, satisfying",
            "style": "thorough cleansing, clean slate",
        },
        {
            "product_name": "Retinol Night Cream",
            "search": "retinol cream korean anti aging",
            "act1": "NIGHT MODE: anti-aging step, retinol ready, skin renewal",
            "act2": "APPLICATION: thin layer, slight tingle, working overnight",
            "act3": "RESULTS: smoother skin over time, retinol consistency paying off",
            "style": "anti-aging dedication, night repair",
        },
        {
            "product_name": "Lip Sleeping Mask",
            "search": "lip sleeping mask korean",
            "act1": "BEDTIME: dry lips issue, overnight treatment ready",
            "act2": "THICK LAYER: applying generous mask, berry scent, sealing moisture",
            "act3": "SOFT MORNING: waking to perfectly soft lips, mask worked",
            "style": "overnight lip care, soft results",
        },
    ]


# ============================================================
# FASHION 카테고리
# ============================================================

def get_fashion_products() -> list:
    return [
        {
            "product_name": "Leather Crossbody Bag",
            "search": "leather crossbody bag genuine",
            "act1": "GETTING READY: outfit almost complete, bag choice matters",
            "act2": "SELECTION: leather bag catching light, perfect size and style",
            "act3": "OUT THE DOOR: bag adding polish to look, confidence boost",
            "style": "fashion editorial, street style, confident exit",
        },
        {
            "product_name": "Minimalist Watch",
            "search": "minimalist watch leather strap",
            "act1": "WRIST BARE: outfit needs finishing, watch display calling",
            "act2": "CLASPING: elegant watch securing, wrist elevated",
            "act3": "TIME CHECK: glancing at beautiful watch, style and function",
            "style": "minimal elegance, timeless accessory",
        },
        {
            "product_name": "Canvas Tote Bag",
            "search": "canvas tote bag large quality",
            "act1": "DAILY CARRY: need spacious bag, tote perfect solution",
            "act2": "PACKING: laptop, book, water bottle, all fitting perfectly",
            "act3": "STREET STYLE: walking with loaded tote, casual chic achieved",
            "style": "everyday carry, casual functionality",
        },
        {
            "product_name": "Silk Scarf",
            "search": "silk scarf designer print square",
            "act1": "PLAIN OUTFIT: needs something, scarf drawer opens",
            "act2": "STYLING: tying scarf multiple ways, finding perfect look",
            "act3": "TRANSFORMED: simple outfit now elevated, scarf magic",
            "style": "French chic, accessory power, elegant detail",
        },
        {
            "product_name": "Sunglasses",
            "search": "sunglasses uv protection stylish",
            "act1": "BRIGHT DAY: squinting, need shades, reaching for case",
            "act2": "PUTTING ON: frames sliding on, instant cool factor",
            "act3": "STREET WALK: confidently striding, sunglasses completing look",
            "style": "cool factor, sun protection with style",
        },
        {
            "product_name": "Quality Leather Belt",
            "search": "leather belt genuine quality",
            "act1": "PANTS LOOSE: outfit needs structure, belt required",
            "act2": "THREADING: quality leather belt through loops, satisfying click",
            "act3": "POLISHED: outfit now complete, belt tying everything together",
            "style": "polished essential, wardrobe foundation",
        },
        {
            "product_name": "Cashmere Sweater",
            "search": "cashmere sweater soft luxury",
            "act1": "COLD WEATHER: reaching for layers, cashmere calling",
            "act2": "SOFTNESS: pulling on incredibly soft sweater, luxury feeling",
            "act3": "COZY CHIC: warm and stylish, cashmere worth every penny",
            "style": "luxury comfort, quality investment",
        },
        {
            "product_name": "White Sneakers",
            "search": "white sneakers minimal clean leather",
            "act1": "SHOE CHOICE: outfit laid out, clean sneakers perfect",
            "act2": "LACING UP: pristine white sneakers, fresh and ready",
            "act3": "WALKING: comfortable style, white sneakers go with everything",
            "style": "clean minimal, versatile essential",
        },
    ]


# ============================================================
# TRAVEL 카테고리
# ============================================================

def get_travel_destination() -> Optional[dict]:
    destinations = [
        {"name": "Tokyo", "country": "Japan", "vibe": "neon nights, temples, anime culture"},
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


def build_travel_story(destination: dict) -> dict:
    name = destination.get("name", "")
    country = destination.get("country", "")
    vibe = destination.get("vibe", "")
    
    product = random.choice(get_travel_products())
    
    return {
        "product_name": product["product_name"],
        "search": product["search"],
        "act1": f"PLANNING: looking at photos of {name}, {country}, wanderlust growing",
        "act2": f"JOURNEY: arriving in {name}, first steps, {vibe}",
        "act3": f"EXPERIENCE: lost in {name}, adventure unfolding, unforgettable trip",
        "emotion": "wanderlust",
        "style": f"travel cinematography, {name} vibes, adventure aesthetic",
    }


def get_travel_products() -> list:
    return [
        {
            "product_name": "Carry-On Luggage",
            "search": "carry on luggage spinner lightweight",
            "act1": "PACKING: choosing what's essential, carry-on challenge",
            "act2": "AIRPORT: rolling through smoothly, no checked bag wait",
            "act3": "ARRIVED: straight out of airport, travel smart",
            "style": "efficient travel, airport flow",
        },
        {
            "product_name": "Travel Backpack",
            "search": "travel backpack carry on approved",
            "act1": "ADVENTURE PREP: backpack only, maximum freedom",
            "act2": "EXPLORING: hands free, everything on back, going anywhere",
            "act3": "FREEDOM: backpack life, no baggage weighing down",
            "style": "backpacker freedom, adventure ready",
        },
        {
            "product_name": "Packing Cubes Set",
            "search": "packing cubes travel organizer",
            "act1": "CHAOS: clothes everywhere, can't find anything",
            "act2": "ORGANIZED: everything in cubes, categories clear",
            "act3": "FINDING: instantly locating what needed, cubes are genius",
            "style": "organization satisfaction, efficient packing",
        },
        {
            "product_name": "Neck Pillow",
            "search": "travel neck pillow memory foam",
            "act1": "LONG FLIGHT: hours ahead, neck support crucial",
            "act2": "COMFORTABLE: pillow supporting head, actually able to sleep",
            "act3": "ARRIVAL: landing refreshed, pillow made the difference",
            "style": "travel comfort, long haul essential",
        },
        {
            "product_name": "Universal Adapter",
            "search": "universal travel adapter worldwide",
            "act1": "DIFFERENT OUTLETS: plugs don't fit, need solution",
            "act2": "UNIVERSAL: one adapter for everywhere, all devices charging",
            "act3": "CONNECTED: staying powered worldwide, essential travel gear",
            "style": "practical essential, worldwide ready",
        },
        {
            "product_name": "Toiletry Bag",
            "search": "toiletry bag travel hanging",
            "act1": "BATHROOM STUFF: need organized travel toiletries",
            "act2": "PACKED: everything in designated spots, no leaks",
            "act3": "HOTEL SETUP: hanging bag, home bathroom away from home",
            "style": "organized travel, practical essential",
        },
        {
            "product_name": "Travel Camera",
            "search": "compact travel camera 4k",
            "act1": "MEMORY CAPTURE: phone not enough, real camera needed",
            "act2": "SHOOTING: capturing stunning travel moments, quality difference",
            "act3": "MEMORIES: looking at photos later, camera was worth it",
            "style": "photography travel, memory preservation",
        },
    ]


# ============================================================
# FITNESS 카테고리
# ============================================================

def get_fitness_products() -> list:
    return [
        {
            "product_name": "Fitness Tracker Band",
            "search": "fitness tracker band heart rate",
            "act1": "STARTING: beginning fitness journey, tracker as accountability",
            "act2": "TRACKING: checking heart rate mid-workout, pushing harder",
            "act3": "PROGRESS: reviewing weekly stats, visible improvement, motivated",
            "style": "fitness motivation, data-driven gains",
        },
        {
            "product_name": "Yoga Mat",
            "search": "yoga mat non slip thick",
            "act1": "MORNING: unrolling mat, yoga practice beginning, calm",
            "act2": "FLOW: moving through poses, mat supporting, focused",
            "act3": "SAVASANA: final relaxation, mat as sanctuary, peace achieved",
            "style": "yoga serenity, mindful movement",
        },
        {
            "product_name": "Resistance Bands Set",
            "search": "resistance bands workout set",
            "act1": "HOME GYM: no heavy equipment, bands are enough",
            "act2": "BURNING: resistance training anywhere, muscles working",
            "act3": "RESULTS: portable gym delivered results, bands effective",
            "style": "home workout, portable fitness",
        },
        {
            "product_name": "Foam Roller",
            "search": "foam roller muscle recovery",
            "act1": "SORE: post-workout muscles tight, recovery needed",
            "act2": "ROLLING: working out knots, uncomfortable but necessary",
            "act3": "RELIEF: tension released, muscles recovering faster",
            "style": "recovery essential, muscle care",
        },
        {
            "product_name": "Workout Earbuds",
            "search": "wireless earbuds workout sweatproof",
            "act1": "GYM READY: about to workout, music motivation ready",
            "act2": "PUSHING: beat driving harder effort, earbuds secure",
            "act3": "CRUSHED IT: workout complete, music was the boost",
            "style": "workout motivation, audio energy",
        },
        {
            "product_name": "Protein Shaker",
            "search": "protein shaker bottle gym",
            "act1": "POST-WORKOUT: muscles need fuel, protein time",
            "act2": "SHAKING: protein blending smooth, no clumps",
            "act3": "RECOVERY: drinking shake, muscles being fed",
            "style": "gym nutrition, recovery fuel",
        },
        {
            "product_name": "Adjustable Dumbbells",
            "search": "adjustable dumbbells home gym",
            "act1": "HOME GYM: need weights but no space, adjustable solution",
            "act2": "CHANGING: quick weight adjustment, no waiting",
            "act3": "STRENGTH: full workout at home, dumbbells delivered",
            "style": "home gym efficiency, space saving",
        },
        {
            "product_name": "Smart Scale",
            "search": "smart scale body composition",
            "act1": "TRACKING: more than just weight, body composition matters",
            "act2": "STEPPING: data syncing, full picture emerging",
            "act3": "PROGRESS: trends visible over weeks, scale told the story",
            "style": "data-driven fitness, progress tracking",
        },
    ]


# ============================================================
# HEALTH 카테고리
# ============================================================

def get_health_products() -> list:
    return [
        {
            "product_name": "Smart Health Watch",
            "search": "smart health watch sleep tracker",
            "act1": "WAKING: checking sleep score, health insights starting day",
            "act2": "MONITORING: heart rate, steps, stress, all tracking",
            "act3": "IMPROVING: health decisions based on data, watch guiding",
            "style": "health awareness, wellness data",
        },
        {
            "product_name": "Air Purifier",
            "search": "air purifier hepa home bedroom",
            "act1": "STUFFY: room air feeling stale, purifier needed",
            "act2": "RUNNING: purifier working, air cleaning quietly",
            "act3": "BREATHING: noticeably better air, easier breathing",
            "style": "clean home, fresh air, wellness",
        },
        {
            "product_name": "Humidifier",
            "search": "humidifier bedroom ultrasonic",
            "act1": "DRY: skin cracking, throat dry, humidity needed",
            "act2": "MISTING: cool mist flowing, moisture returning to room",
            "act3": "COMFORT: sleeping better, skin happier, humidifier helping",
            "style": "moisture comfort, better sleep",
        },
        {
            "product_name": "Massage Gun",
            "search": "massage gun percussion deep tissue",
            "act1": "TIGHT: muscles knotted, tension accumulated, need relief",
            "act2": "PERCUSSION: massage gun working deep tissue, intense",
            "act3": "RELEASED: tension gone, muscles loose, instant therapy",
            "style": "muscle recovery, deep relief",
        },
        {
            "product_name": "Blue Light Glasses",
            "search": "blue light blocking glasses computer",
            "act1": "SCREEN TIME: hours at computer, eyes strained",
            "act2": "PROTECTION: blue light glasses on, softer screen",
            "act3": "RELIEF: less eye strain, headaches reduced, working better",
            "style": "digital wellness, eye protection",
        },
        {
            "product_name": "Water Bottle Tracker",
            "search": "water bottle reminder hydration",
            "act1": "DEHYDRATED: forgetting to drink water, need reminder",
            "act2": "GLOWING: bottle reminding to drink, taking sip",
            "act3": "HYDRATED: daily water goal met, feeling better",
            "style": "hydration habit, health reminder",
        },
        {
            "product_name": "Posture Corrector",
            "search": "posture corrector back support",
            "act1": "SLOUCHING: back pain from bad posture, need fix",
            "act2": "WEARING: posture corrector gently pulling shoulders back",
            "act3": "STANDING TALL: posture improving, less back pain",
            "style": "posture health, back care",
        },
        {
            "product_name": "Meditation Cushion",
            "search": "meditation cushion zafu buckwheat",
            "act1": "MEDITATION: wanting deeper practice, proper support needed",
            "act2": "SITTING: cushion enabling proper posture, comfort",
            "act3": "STILLNESS: longer meditation achieved, cushion helped",
            "style": "meditation practice, mindfulness",
        },
    ]


# ============================================================
# K-CAFE 카테고리
# ============================================================

def get_kcafe_products() -> list:
    return [
        {
            "product_name": "Ceramic Coffee Dripper",
            "search": "ceramic coffee dripper korean style",
            "act1": "WEEKEND: slow morning, no rush, artisan coffee time",
            "act2": "POURING: careful spiral pour, watching coffee bloom",
            "act3": "SAVORING: cafe-quality at home, weekend ritual complete",
            "style": "Korean cafe aesthetic, slow living, artisan",
        },
        {
            "product_name": "Korean Tea Set",
            "search": "korean tea set ceramic traditional",
            "act1": "TEA TIME: afternoon pause, traditional tea calling",
            "act2": "CEREMONY: careful preparation, respect for tradition",
            "act3": "PEACE: quiet tea moment, tradition honored, calm achieved",
            "style": "traditional Korean, tea ceremony, peaceful",
        },
        {
            "product_name": "Aesthetic Coffee Mug",
            "search": "aesthetic coffee mug korean minimal",
            "act1": "MUG COLLECTION: choosing perfect vessel for coffee",
            "act2": "POURING: coffee into beautiful ceramic, aesthetics matter",
            "act3": "MOMENT: simple pleasure elevated by beautiful mug",
            "style": "Korean minimal aesthetic, Instagram-worthy",
        },
        {
            "product_name": "Hand Drip Coffee Set",
            "search": "hand drip coffee set scale timer",
            "act1": "PRECISION SETUP: scale, timer, kettle, beans, all ready",
            "act2": "CRAFTING: exact measurements, timed pour, science meets art",
            "act3": "PERFECT CUP: barista-level result at home, satisfying",
            "style": "precision brewing, barista at home",
        },
        {
            "product_name": "Cafe Dessert Plates",
            "search": "cafe dessert plates aesthetic ceramic",
            "act1": "PRESENTATION: homemade dessert needs proper stage",
            "act2": "PLATING: arranging on beautiful plate, cafe style",
            "act3": "COMPLETE: dessert looks professional, plates elevated everything",
            "style": "cafe presentation, aesthetic plating",
        },
    ]

# ============================================================
# BLOCKCHAIN / CRYPTO 카테고리
# ============================================================

def get_blockchain_products() -> list:
    return [
        {
            "product_name": "Hardware Wallet",
            "search": "hardware wallet crypto ledger trezor",
            "act1": "CLOSE-UP: sleek hardware wallet in hand, small screen displaying crypto balance, secure feeling",
            "act2": "TRANSACTION: connecting to laptop, confirming transaction on device screen, physical button press for security",
            "act3": "SECURE: wallet back in safe place, peace of mind expression, assets protected",
            "style": "tech noir, secure vibes, cyberpunk subtle, blue accent lighting",
        },
        {
            "product_name": "Crypto Trading Monitor",
            "search": "ultrawide monitor trading setup curved",
            "act1": "WIDE: multiple screens showing charts, candles moving, professional trading setup",
            "act2": "FOCUS: eyes scanning charts, quick decision moment, mouse click, trade executed",
            "act3": "REACTION: slight nod of satisfaction, green numbers, successful trade",
            "style": "trading floor aesthetic, green and red glow, Matrix vibes subtle",
        },
        {
            "product_name": "Mining Rig Frame",
            "search": "gpu mining rig frame aluminum",
            "act1": "DETAIL: GPU fans spinning, LED lights pulsing, organized cable management",
            "act2": "HEAT SHIMMER: warm air rising from rig, hash rate display, productive machine",
            "act3": "WIDE: rig in room context, passive income vibes, technology working for you",
            "style": "tech industrial, RGB glow, cyberpunk mining",
        },
        {
            "product_name": "Cold Storage Steel Plate",
            "search": "crypto seed phrase backup steel plate",
            "act1": "MACRO: steel plate with engraved words, fireproof and waterproof, permanent backup",
            "act2": "PROCESS: carefully stamping letters, creating permanent record, focused precision",
            "act3": "SECURE: plate stored in fireproof safe, ultimate security, peace of mind",
            "style": "industrial detail, permanent record, security aesthetic",
        },
        {
            "product_name": "Blockchain Developer Setup",
            "search": "mechanical keyboard developer coding rgb",
            "act1": "CODE: screen with smart contract code, syntax highlighting, blockchain development",
            "act2": "TYPING: fingers on mechanical keyboard, code flowing, building the future",
            "act3": "DEPLOY: transaction confirmed, contract deployed, creation satisfaction",
            "style": "developer aesthetic, code on screen, hacker vibes positive",
        },
    ]


# ============================================================
# IT-TECH 카테고리
# ============================================================

def get_tech_products() -> list:
    return [
        {
            "product_name": "Mechanical Keyboard",
            "search": "mechanical keyboard rgb gaming wireless",
            "act1": "SAME PERSON, SAME ROOM: dark room, face lit by single monitor, looking down at old membrane keyboard, frustrated typing, keys mushy and unsatisfying",
            "act2": "SAME PERSON: unboxing new mechanical keyboard, RGB lights awakening, first keypress - eyes widen at satisfying click, smile forming",
            "act3": "SAME PERSON, SAME DESK: now typing rapidly on new keyboard, RGB reflecting on face, completely in flow state, night coding session, satisfaction visible",
            "style": "continuous story, same character throughout, tech upgrade journey, neon lighting",
        },
        {
            "product_name": "Ultrawide Monitor",
            "search": "ultrawide curved monitor 34 inch 4k",
            "act1": "SAME PERSON: working on small laptop screen, squinting, multiple windows overlapping, cramped and frustrated, needs more space",
            "act2": "SAME PERSON: new ultrawide monitor powering on for first time, massive curved screen filling view, jaw dropping, amazement",
            "act3": "SAME PERSON, LATER: three windows perfectly tiled, workflow smooth, leaning back satisfied, productivity paradise achieved",
            "style": "before/after transformation, same person journey, ultrawide revelation",
        },
        {
            "product_name": "Wireless Gaming Mouse",
            "search": "wireless gaming mouse ergonomic lightweight",
            "act1": "SAME GAMER: intense gaming moment, wired mouse cord catching on desk edge, missing crucial shot, frustration, cord tangled",
            "act2": "SAME GAMER: new wireless mouse in hand, feeling the lightweight, no cord freedom, placing on mousepad, ready for revenge",
            "act3": "SAME GAMER: same game, perfect tracking, winning the match, celebrating, wireless freedom delivered victory",
            "style": "gaming narrative, same player arc, problem to solution",
        },
        {
            "product_name": "USB-C Docking Station",
            "search": "usb c docking station thunderbolt hub",
            "act1": "SAME PERSON at messy desk: cables everywhere - HDMI, USB, power, ethernet - tangled nightmare, plugging in laptop takes forever, frustrated sigh",
            "act2": "SAME PERSON: holding sleek docking station, placing it on now-clean desk, one USB-C cable ready, moment of hope",
            "act3": "SAME PERSON: single cable click into laptop, ALL monitors wake up, all peripherals connect instantly, magic moment, clean desk, satisfied smile",
            "style": "cable chaos to zen, same person transformation, one cable solution",
        },
        {
            "product_name": "4K Webcam",
            "search": "4k webcam streaming video conference",
            "act1": "SAME PERSON on video call: grainy laptop webcam footage visible on screen, bad lighting, looks unprofessional, embarrassed expression",
            "act2": "SAME PERSON: mounting new 4K webcam on monitor, adjusting angle, ring light turning on, checking preview - surprised at quality difference",
            "act3": "SAME PERSON on next video call: crystal clear 4K image, professional lighting, confident smile, colleagues impressed, level up complete",
            "style": "video quality transformation, same person before/after, professional upgrade",
        },
        {
            "product_name": "Standing Desk Converter",
            "search": "standing desk converter adjustable height",
            "act1": "SAME OFFICE WORKER: slouched in chair, rubbing lower back, hours of sitting pain visible, looking at standing desk wishfully",
            "act2": "SAME PERSON: pressing button, desk smoothly rising, standing up with it, first time at standing height, trying it out",
            "act3": "SAME PERSON hours later: energetically working while standing, no back pain, occasional movement, healthier and happier",
            "style": "health transformation, same person journey, sitting to standing",
        },
        {
            "product_name": "Smart LED Desk Lamp",
            "search": "led desk lamp smart adjustable temperature",
            "act1": "SAME PERSON: working in harsh overhead light, squinting at screen, eye strain visible, rubbing eyes, uncomfortable",
            "act2": "SAME PERSON: new desk lamp turning on, adjusting color temperature to warm, perfect pool of light on workspace, relief on face",
            "act3": "SAME PERSON at night: working comfortably in warm lamp glow, eyes relaxed, focused and comfortable, perfect lighting achieved",
            "style": "lighting transformation, same person comfort journey",
        },
        {
            "product_name": "Portable SSD",
            "search": "portable ssd external drive fast usb c",
            "act1": "SAME PERSON: staring at progress bar on old hard drive transfer, 2 hours remaining, impatient, tapping fingers, wasted time",
            "act2": "SAME PERSON: plugging in new portable SSD, starting same transfer, watching progress bar FLY across screen, shocked expression",
            "act3": "SAME PERSON: transfer complete in seconds, holding tiny SSD in palm, amazed at speed, pocketing it, life changed",
            "style": "speed transformation, same person time-saving, before/after transfer",
        },
    ]


# ============================================================
# ECONOMY / FINANCE 카테고리
# ============================================================

def get_economy_products() -> list:
    return [
        {
            "product_name": "Budget Planner Notebook",
            "search": "budget planner notebook financial organizer",
            "act1": "OPENING: fresh planner, blank pages, new financial chapter beginning",
            "act2": "WRITING: filling income and expenses, numbers adding up, clarity forming",
            "act3": "CLOSING: satisfied with plan, financial control achieved, stress lifted",
            "style": "organized finances, clean desk, adulting aesthetic",
        },
        {
            "product_name": "Investment Guide Book",
            "search": "investing book stocks beginner guide",
            "act1": "READING: person absorbed in investment book, highlighter ready",
            "act2": "LEARNING: underlining key concepts, taking margin notes, knowledge building",
            "act3": "APPLYING: checking stock app with new understanding, theory to practice",
            "style": "financial literacy, self-education, wealth building",
        },
        {
            "product_name": "Financial Calculator",
            "search": "financial calculator hp professional",
            "act1": "SETUP: calculator on desk with documents, serious calculation ahead",
            "act2": "COMPUTING: fingers on keys, complex formula, result appearing",
            "act3": "DECISION: nodding at result, investment decision made, data-driven",
            "style": "professional finance, number crunching, analytical",
        },
        {
            "product_name": "Dual Monitor Trading Setup",
            "search": "dual monitor arm desk mount trading",
            "act1": "MARKETS OPEN: multiple screens lighting up, charts loading, game time",
            "act2": "ANALYSIS: scanning charts, indicators flashing, pattern recognition",
            "act3": "EXECUTION: clicking trade button, order filled, calculated move",
            "style": "trading floor home edition, market intensity, focused wealth",
        },
    ]

# ============================================================
# 메인 함수
# CATEGORY_HANDLERS 완전판
# ============================================================

CATEGORY_HANDLERS = {
    # 기존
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
    
    # IT/Tech
    "it-tech": (None, None, get_tech_products, None),
    "tech": (None, None, get_tech_products, None),
    "it": (None, None, get_tech_products, None),
    "gadget": (None, None, get_tech_products, None),
    "gadgets": (None, None, get_tech_products, None),
    
    # Economy/Finance
    "economy": (None, None, get_economy_products, None),
    "finance": (None, None, get_economy_products, None),
    "money": (None, None, get_economy_products, None),
    "investing": (None, None, get_economy_products, None),
    
    # Blockchain/Crypto
    "blockchain": (None, None, get_blockchain_products, None),
    "crypto": (None, None, get_blockchain_products, None),
}

def load_blog_shared_topic() -> Optional[dict]:
    """블로그에서 저장한 공유 주제 로드"""
    from pathlib import Path
    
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


def generate_story_from_blog(shared_data: dict, category: str) -> dict:
    """블로그 크롤링 결과로 영상 스토리 생성 - 카테고리별 상세 처리!"""
    
    product_name = shared_data.get("product_name", "")
    description = shared_data.get("description", "")
    text_preview = shared_data.get("text_preview", "")
    search = shared_data.get("search", "")
    
    # product_name 튜플 문자열 파싱
    if isinstance(product_name, str) and (product_name.startswith("(") or product_name.startswith("[")):
        import ast
        try:
            parsed = ast.literal_eval(product_name)
            if isinstance(parsed, (list, tuple)) and len(parsed) >= 2:
                product_name = str(parsed[1])
            elif isinstance(parsed, (list, tuple)) and len(parsed) == 1:
                product_name = str(parsed[0])
        except:
            pass
    
    # search 처리
    if isinstance(search, str) and (search.startswith("(") or search.startswith("[")):
        import ast
        try:
            parsed = ast.literal_eval(search)
            if isinstance(parsed, (list, tuple)) and len(parsed) >= 2:
                search = str(parsed[1])
            elif isinstance(parsed, (list, tuple)) and len(parsed) == 1:
                search = str(parsed[0])
        except:
            pass
    
    if isinstance(search, (list, tuple)):
        search = search[1] if len(search) > 1 else (search[0] if search else "")
    
    if not search:
        search = product_name
    
    name_lower = product_name.lower()
    cat_lower = category.lower().replace("_", "-").replace(" ", "-")
    content = (description or text_preview or "").lower()
    
    # ============================================================
    # IT-TECH 카테고리: 전부 하이테크/사이버펑크 스타일!
    # ============================================================
    
    if any(w in cat_lower for w in ["it-tech", "tech", "technology", "gadget"]):
        
        # 제품 타입 감지
        if any(kw in name_lower for kw in ["keyboard", "키보드"]):
            return {
                "product_name": product_name[:50],
                "search": search if search else "mechanical keyboard rgb",
                "act1": "BLADE RUNNER AESTHETIC: Dark room, single RGB keyboard glowing in darkness, neon reflections on desk, fingers hovering like hacker about to breach mainframe",
                "act2": "MATRIX TYPING: Rapid keystrokes, RGB waves rippling across keys, code reflecting in glasses, each keystroke with satisfying click, digital warrior at work",
                "act3": "TRON COMMAND CENTER: Pull back revealing full battlestation glowing, multiple monitors, keyboard centerpiece, RGB pulsing like heartbeat, tech mastery",
                "style": "Blade Runner 2049 meets Tron Legacy, neon noir, cyberpunk battlestation, Roger Deakins lighting",
                "source": "blog_tech_keyboard",
            }
        
        elif any(kw in name_lower for kw in ["mouse", "마우스"]):
            return {
                "product_name": product_name[:50],
                "search": search if search else "gaming mouse wireless rgb",
                "act1": "ESPORTS ARENA: Dark competitive arena aesthetic, gaming mouse on RGB pad, LEDs pulsing in rhythm, weapon of precision ready",
                "act2": "JOHN WICK PRECISION: Micro-movements in slow motion, DPI switching visualized with HUD overlay, surgical accuracy, every millisecond counts",
                "act3": "VICTORY MOMENT: Leaning back in RGB gaming throne, victory screen reflecting, mouse delivered the clutch, esports glory achieved",
                "style": "Esports arena noir, competitive precision, RGB weapon aesthetic, slow-mo action",
                "source": "blog_tech_mouse",
            }
        
        elif any(kw in name_lower for kw in ["monitor", "모니터", "display", "screen"]):
            return {
                "product_name": product_name[:50],
                "search": search if search else "ultrawide curved monitor 4k",
                "act1": "2001 MONOLITH: Ultrawide curved screen in total darkness, blue light illuminating awestruck face, first power-on moment, alien technology",
                "act2": "MINORITY REPORT: Hands gesturing near screen, multiple windows arranging perfectly, data visualization, productivity transcendence",
                "act3": "COMMAND CENTER REVEAL: Dolly back showing full setup, ultrawide as centerpiece, ambient RGB perfect, mission control achieved",
                "style": "Kubrick 2001 monolith, Minority Report UI, ultrawide cinematic ratio, workspace of the future",
                "source": "blog_tech_monitor",
            }
        
        elif any(kw in name_lower for kw in ["headphone", "earbuds", "이어폰", "헤드폰", "audio", "speaker", "sound"]):
            return {
                "product_name": product_name[:50],
                "search": search if search else "noise cancelling headphones wireless",
                "act1": "CHAOS TO SILENCE: Overwhelming city noise visualized as static, headphones descending onto head, ANC activating like force field",
                "act2": "AUDIO DIMENSION: Sound waves visible in air, bass pulsing through environment, person floating in pure audio space, Her movie intimacy",
                "act3": "PERSONAL CONCERT: Eyes closed, world completely dissolved, slight movement to unheard music, transcendent audio sanctuary",
                "style": "Audio visualization, Blade Runner 2049 hologram aesthetic, noise cancellation as superpower, ASMR cinematic",
                "source": "blog_tech_audio",
            }
        
        elif any(kw in name_lower for kw in ["laptop", "macbook", "노트북", "computer", "pc"]):
            return {
                "product_name": product_name[:50],
                "search": search if search else "laptop thin powerful",
                "act1": "MONOLITH UNBOXING: Premium laptop emerging from darkness like 2001 monolith, aluminum catching light, technological artifact revealed",
                "act2": "POWER UNLEASHED: Lid opening, screen illuminating face with possibilities, instant wake, raw computational power visible in speed",
                "act3": "ANYWHERE COMMAND: Coffee shop transforms into command center, digital nomad empire, portability meets unlimited power, future of work",
                "style": "Premium product reveal, Apple aesthetic meets cyberpunk, portable power, anywhere productivity",
                "source": "blog_tech_laptop",
            }
        
        elif any(kw in name_lower for kw in ["phone", "iphone", "galaxy", "smartphone", "mobile"]):
            return {
                "product_name": product_name[:50],
                "search": search if search else "smartphone flagship camera",
                "act1": "FLAGSHIP REVEAL: Phone emerging from minimal packaging, glass and metal catching light, camera array like spaceship sensors",
                "act2": "COMPUTATIONAL MAGIC: Night mode activating, impossible low-light shot captured, AI processing visualized, pocket supercomputer",
                "act3": "CONTENT EMPIRE: Shooting, editing, publishing all on phone, social media numbers rising, pocket production studio",
                "style": "Flagship reveal, computational photography magic, pocket powerhouse, creator aesthetic",
                "source": "blog_tech_phone",
            }
        
        elif any(kw in name_lower for kw in ["camera", "카메라", "lens", "photo"]):
            return {
                "product_name": product_name[:50],
                "search": search if search else "mirrorless camera professional",
                "act1": "PHOTOGRAPHER'S RITUAL: Camera body in dramatic side light, lens mounting with satisfying click, tool of visual storytelling ready",
                "act2": "DECISIVE MOMENT: POV through viewfinder, focus pulling in slow motion, perfect composition found, Henri Cartier-Bresson moment",
                "act3": "MASTERPIECE REVIEW: Stunning image appearing on screen, photographer's satisfied nod, art created, visual poetry captured",
                "style": "Photography art, decisive moment aesthetic, Roger Deakins cinematography, visual storytelling",
                "source": "blog_tech_camera",
            }
        
        elif any(kw in name_lower for kw in ["watch", "시계", "smartwatch", "wearable"]):
            return {
                "product_name": product_name[:50],
                "search": search if search else "smartwatch fitness tracker",
                "act1": "WRIST COMPUTER: Smartwatch glowing in darkness, health metrics pulsing like vital signs, wearable future activated",
                "act2": "GLANCEABLE LIFE: Wrist turn, notifications flowing, fitness rings closing, entire digital life on wrist, phone obsolete",
                "act3": "BIONIC HUMAN: Running with data overlay, heart rate visualized, performance optimized, human-tech fusion achieved",
                "style": "Wearable tech, biometric visualization, Iron Man HUD aesthetic, quantified self",
                "source": "blog_tech_watch",
            }
        
        elif any(kw in name_lower for kw in ["gpu", "graphics", "rtx", "gaming", "rig"]):
            return {
                "product_name": product_name[:50],
                "search": search if search else "graphics card gaming rtx",
                "act1": "POWER CORE: GPU in dramatic lighting, fans starting to spin, RGB awakening, raw graphical power about to unleash",
                "act2": "FRAMES UNLEASHED: Game loading in 4K, ray tracing visible, impossible graphics rendered in real-time, visual transcendence",
                "act3": "BATTLESTATION COMPLETE: Full gaming rig glowing, GPU as heart of beast, ready for any challenge, ultimate gaming shrine",
                "style": "PC master race aesthetic, RGB shrine, ray tracing beauty, gaming paradise",
                "source": "blog_tech_gpu",
            }
        
        elif any(kw in name_lower for kw in ["vr", "virtual", "headset", "meta", "quest"]):
            return {
                "product_name": product_name[:50],
                "search": search if search else "vr headset virtual reality",
                "act1": "READY PLAYER ONE: VR headset in hands, gateway to another dimension, real world about to dissolve",
                "act2": "DIGITAL REALM: Headset on, hands reaching into virtual space, environment materializing, Matrix entry sequence",
                "act3": "TRANSCENDENCE: Fully immersed, physical body forgotten, exploring impossible worlds, future is now",
                "style": "Ready Player One, Matrix digital realm, VR transcendence, metaverse aesthetic",
                "source": "blog_tech_vr",
            }
        
        elif any(kw in name_lower for kw in ["drone", "dji", "aerial"]):
            return {
                "product_name": product_name[:50],
                "search": search if search else "drone camera 4k",
                "act1": "FLIGHT CHECK: Drone unfolding like mechanical bird, propellers testing, ready for sky conquest",
                "act2": "AERIAL PERSPECTIVE: Drone rising, POV shifting to aerial, world shrinking below, god-view achieved",
                "act3": "IMPOSSIBLE SHOT: Epic landscape captured, cinematic movement through air, perspectives never seen before",
                "style": "Aerial cinematography, god-view aesthetic, impossible angles, drone photography",
                "source": "blog_tech_drone",
            }
        
        elif any(kw in name_lower for kw in ["robot", "ai", "smart home", "automation"]):
            return {
                "product_name": product_name[:50],
                "search": search if search else "smart home automation",
                "act1": "HER AWAKENING: Smart home activating, lights adjusting, AI assistant greeting, living with artificial intelligence",
                "act2": "AUTOMATION SYMPHONY: Devices responding to voice, robot vacuum navigating, home running itself, Ex Machina domestic",
                "act3": "FUTURE LIVING: Relaxing while technology handles everything, seamless integration, living in tomorrow today",
                "style": "Her movie aesthetic, smart home symphony, AI domestic, seamless future",
                "source": "blog_tech_smarthome",
            }
        
        elif any(kw in name_lower for kw in ["charger", "cable", "usb", "dock", "hub"]):
            return {
                "product_name": product_name[:50],
                "search": search if search else "usb c hub dock",
                "act1": "CABLE CHAOS: Desk with tangled cables, nightmare of modern life, solution in hand",
                "act2": "ONE CABLE DREAM: Single cable connecting, everything working instantly, cable management porn, satisfying click",
                "act3": "CLEAN DESK ACHIEVED: Minimal setup, hidden cables, zen workspace, organization victory",
                "style": "Cable management satisfaction, minimal desk, organization porn, clean tech aesthetic",
                "source": "blog_tech_accessories",
            }
        
        else:
            # IT-Tech 기본 폴백 (하이테크 스타일!)
            return {
                "product_name": product_name[:50],
                "search": search if search else "tech gadget innovation",
                "act1": "TECH REVEAL: Product emerging from darkness, LED indicators awakening, innovation in physical form, future unboxing",
                "act2": "FIRST CONTACT: Hands interacting with new technology, interface responding, possibilities expanding, tech adoption moment",
                "act3": "LIFE UPGRADED: Technology integrated seamlessly, problems solved elegantly, living in the future, tech enhancement complete",
                "style": "Premium tech reveal, innovation aesthetic, Blade Runner meets Apple, future now",
                "source": "blog_tech_generic",
            }
    
    # ============================================================
    # 1. 카테고리별 스토리 생성 (우선!)
    # ============================================================
    
    # ----- BOOK -----
    if "book" in cat_lower or "reading" in cat_lower:
        title_short = product_name[:35]
        author_name = author[:20] if author else ""
        
        # 분위기 감지
        if any(w in content for w in ["love", "romance", "heart", "relationship", "passion"]):
            mood = "romance"
        elif any(w in content for w in ["thriller", "murder", "crime", "mystery", "detective", "killer"]):
            mood = "thriller"
        elif any(w in content for w in ["fantasy", "magic", "dragon", "wizard", "kingdom"]):
            mood = "fantasy"
        elif any(w in content for w in ["sci-fi", "space", "future", "robot", "alien"]):
            mood = "scifi"
        elif any(w in content for w in ["self-help", "success", "habit", "productivity", "mindset"]):
            mood = "selfhelp"
        elif any(w in content for w in ["history", "war", "historical", "century", "empire"]):
            mood = "history"
        elif any(w in content for w in ["psychedelic", "drug", "consciousness", "mind", "trip"]):
            mood = "psychedelic"
        elif any(w in content for w in ["horror", "scary", "ghost", "demon", "fear"]):
            mood = "horror"
        elif any(w in content for w in ["comedy", "funny", "humor", "laugh"]):
            mood = "comedy"
        elif any(w in name_lower for w in ["ceo", "business", "startup", "company", "leader"]):
            mood = "business"
        else:
            mood = "general"
        
        book_stories = {
            "romance": {
                "act1": f"SAME PERSON: cozy evening setup, picking up '{title_short}', anticipation visible",
                "act2": f"SAME PERSON: deep in emotional scene, hand on heart, feeling the love story",
                "act3": f"SAME PERSON: closing book with satisfied sigh, beautiful romance, dreamy smile",
                "style": "warm lighting, romantic reading, emotional journey",
                "search": f'"{product_name[:40]}" romance novel book',
            },
            "thriller": {
                "act1": f"SAME PERSON: dark room, single lamp, opening '{title_short}', tension starting",
                "act2": f"SAME PERSON: gripping book tightly, can't look away, heart racing visibly",
                "act3": f"SAME PERSON: gasp at twist ending, mind blown expression, brilliant thriller",
                "style": "noir lighting, suspenseful reading, edge of seat",
                "search": f'"{product_name[:40]}" thriller mystery book',
            },
            "fantasy": {
                "act1": f"SAME PERSON: escaping into '{title_short}', leaving mundane world behind",
                "act2": f"SAME PERSON: lost in magical world, eyes wide with wonder, imagination alive",
                "act3": f"SAME PERSON: reluctantly closing book, wishing to stay in that world longer",
                "style": "dreamy atmosphere, fantasy escape, wonder",
                "search": f'"{product_name[:40]}" fantasy novel book',
            },
            "scifi": {
                "act1": f"SAME PERSON: futuristic curiosity, opening '{title_short}', ready for journey",
                "act2": f"SAME PERSON: mind expanding with concepts, contemplating future possibilities",
                "act3": f"SAME PERSON: looking up from book at sky, perspective forever changed",
                "style": "contemplative, sci-fi wonder, mind expansion",
                "search": f'"{product_name[:40]}" science fiction book',
            },
            "selfhelp": {
                "act1": f"SAME PERSON: ready for change, opening '{title_short}' with notebook ready",
                "act2": f"SAME PERSON: underlining key insights, nodding along, taking notes",
                "act3": f"SAME PERSON: closing book with determination, ready to apply lessons",
                "style": "motivational, growth mindset, actionable reading",
                "search": f'"{product_name[:40]}" self help book',
            },
            "history": {
                "act1": f"SAME PERSON: curious about the past, opening '{title_short}'",
                "act2": f"SAME PERSON: absorbed in historical narrative, learning from history",
                "act3": f"SAME PERSON: thoughtful expression, history teaches us, wisdom gained",
                "style": "contemplative, historical journey, wisdom",
                "search": f'"{product_name[:40]}" history book',
            },
            "psychedelic": {
                "act1": f"SAME PERSON: open-minded expression, starting unconventional '{title_short}'",
                "act2": f"SAME PERSON: absorbed in mind-expanding content, perspective shifting",
                "act3": f"SAME PERSON: contemplative look, consciousness expanded, new understanding",
                "style": "trippy vibes subtle, mind expansion, alternative thinking",
                "search": f'"{product_name[:40]}" consciousness book',
            },
            "horror": {
                "act1": f"SAME PERSON: dark room, late night, bravely opening '{title_short}'",
                "act2": f"SAME PERSON: reading with blanket pulled up, scared but can't stop",
                "act3": f"SAME PERSON: finishing chapter, checking over shoulder, deliciously scared",
                "style": "horror atmosphere, scared reading, thrilling fear",
                "search": f'"{product_name[:40]}" horror book',
            },
            "comedy": {
                "act1": f"SAME PERSON: needing a laugh, picking up '{title_short}'",
                "act2": f"SAME PERSON: trying not to laugh out loud, failing, genuine joy",
                "act3": f"SAME PERSON: wiping tears of laughter, best comedy read, mood lifted",
                "style": "bright mood, genuine laughter, joy",
                "search": f'"{product_name[:40]}" comedy humor book',
            },
            "business": {
                "act1": f"SAME PERSON: professional setting, opening '{title_short}' for insights",
                "act2": f"SAME PERSON: highlighting key strategies, business mind at work",
                "act3": f"SAME PERSON: closing book with new ideas, ready to implement",
                "style": "professional reading, business insights, strategic thinking",
                "search": f'"{product_name[:40]}" business book',
            },
            "general": {
                "act1": f"SAME PERSON: quiet moment, settling in with '{title_short}'",
                "act2": f"SAME PERSON: immersed in story, turning pages, engaged reader",
                "act3": f"SAME PERSON: satisfied with read, good book experience, contemplative",
                "style": "cozy reading, book lover moment, peaceful",
                "search": f'"{product_name[:40]}" book',
            },
        }
        
        story = book_stories.get(mood, book_stories["general"])
        return {
            "product_name": product_name[:50],
            "search": story["search"],
            "act1": story["act1"],
            "act2": story["act2"],
            "act3": story["act3"],
            "style": story["style"],
            "source": f"blog_book_{mood}",
        }
    
    # ----- MOVIE -----
    elif "movie" in cat_lower or "film" in cat_lower:
        title_short = product_name[:35]
        director_name = director[:20] if director else ""
        
        # 장르 감지
        if any(w in content for w in ["action", "explosion", "fight", "chase"]):
            mood = "action"
        elif any(w in content for w in ["comedy", "funny", "laugh", "humor"]):
            mood = "comedy"
        elif any(w in content for w in ["horror", "scary", "terror", "fear"]):
            mood = "horror"
        elif any(w in content for w in ["romance", "love", "relationship"]):
            mood = "romance"
        elif any(w in content for w in ["drama", "emotional", "powerful"]):
            mood = "drama"
        elif any(w in content for w in ["sci-fi", "space", "future", "alien"]):
            mood = "scifi"
        else:
            mood = "general"
        
        movie_stories = {
            "action": {
                "act1": f"SAME PERSON: home theater ready, starting '{title_short}', popcorn ready",
                "act2": f"SAME PERSON: on edge of seat, action scene reflecting in eyes, adrenaline",
                "act3": f"SAME PERSON: pumping fist at climax, amazing action movie, satisfied",
                "style": "action movie night, adrenaline viewing, excitement",
            },
            "comedy": {
                "act1": f"SAME PERSON: cozy setup, starting '{title_short}', ready to laugh",
                "act2": f"SAME PERSON: laughing uncontrollably, wiping tears, comedy gold",
                "act3": f"SAME PERSON: still chuckling, best comedy, mood lifted",
                "style": "comedy night, genuine laughter, joy",
            },
            "horror": {
                "act1": f"SAME PERSON: dark room, starting '{title_short}', blanket ready",
                "act2": f"SAME PERSON: peeking through fingers, scared but loving it",
                "act3": f"SAME PERSON: credits rolling, heart still racing, great horror",
                "style": "horror viewing, scared watching, thrilling",
            },
            "romance": {
                "act1": f"SAME PERSON: wine poured, starting '{title_short}', romantic mood",
                "act2": f"SAME PERSON: hand on heart, emotional scene, feeling the love",
                "act3": f"SAME PERSON: happy tears, beautiful love story, satisfied",
                "style": "romantic movie night, emotional viewing",
            },
            "drama": {
                "act1": f"SAME PERSON: serious mood, starting '{title_short}', focused",
                "act2": f"SAME PERSON: deeply moved by powerful scene, emotional impact",
                "act3": f"SAME PERSON: contemplative as credits roll, powerful film",
                "style": "drama viewing, emotional depth, powerful cinema",
            },
            "scifi": {
                "act1": f"SAME PERSON: excited for '{title_short}', sci-fi fan ready",
                "act2": f"SAME PERSON: amazed by visuals, immersed in future world",
                "act3": f"SAME PERSON: mind blown, incredible sci-fi, wanting more",
                "style": "sci-fi viewing, visual amazement, wonder",
            },
            "general": {
                "act1": f"SAME PERSON: movie night setup, starting '{title_short}'",
                "act2": f"SAME PERSON: absorbed in the film, good storytelling",
                "act3": f"SAME PERSON: satisfied viewer, great movie experience",
                "style": "movie night, cinematic experience",
            },
        }
        
        story = movie_stories.get(mood, movie_stories["general"])
        return {
            "product_name": product_name[:50],
            "search": f'"{product_name[:40]}" movie streaming',
            "act1": story["act1"],
            "act2": story["act2"],
            "act3": story["act3"],
            "style": story["style"],
            "source": f"blog_movie_{mood}",
        }
    
    # ----- MUSIC -----
    elif "music" in cat_lower or "song" in cat_lower:
        title_short = product_name[:35]
        
        return {
            "product_name": product_name[:50],
            "search": f'"{product_name[:40]}" music album',
            "act1": f"SAME PERSON: putting on headphones, starting '{title_short}', anticipation",
            "act2": f"SAME PERSON: lost in the music, eyes closed, feeling every beat",
            "act3": f"SAME PERSON: song ends, peaceful smile, music heals everything",
            "style": "music listening, emotional escape, audio bliss",
            "source": "blog_music",
        }
    
    # ----- ECONOMY/FINANCE/BLOCKCHAIN -----
    elif any(w in cat_lower for w in ["economy", "finance", "blockchain", "crypto"]):
        title_short = product_name[:35]
        
        # 뉴스/분석 기사
        return {
            "product_name": product_name[:50],
            "search": "financial news app subscription",
            "act1": f"SAME PERSON: morning coffee, checking financial news about '{title_short[:25]}'",
            "act2": f"SAME PERSON: analyzing the implications, thoughtful expression, taking notes",
            "act3": f"SAME PERSON: informed decision made, staying ahead of market, confident",
            "style": "financial awareness, informed investor, market analysis",
            "source": "blog_finance",
        }
    
    # ----- INTERNATIONAL/WORLD NEWS -----
    elif any(w in cat_lower for w in ["international", "world", "global", "news"]):
        title_short = product_name[:35]
        
        return {
            "product_name": product_name[:50],
            "search": "world news app subscription",
            "act1": f"SAME PERSON: morning routine, catching up on '{title_short[:25]}'",
            "act2": f"SAME PERSON: reading in-depth analysis, understanding global events",
            "act3": f"SAME PERSON: informed citizen, knowledge is power, ready for the day",
            "style": "informed citizen, global awareness, news consumption",
            "source": "blog_world_news",
        }
    
    # ----- TRAVEL -----
    elif "travel" in cat_lower:
        title_short = product_name[:35]
        
        return {
            "product_name": product_name[:50],
            "search": "travel gear luggage accessories",
            "act1": f"SAME PERSON: wanderlust hitting, reading about '{title_short[:25]}'",
            "act2": f"SAME PERSON: daydreaming about the destination, planning begins",
            "act3": f"SAME PERSON: booking confirmed, adventure awaits, excited traveler",
            "style": "wanderlust, travel dreams, adventure planning",
            "source": "blog_travel",
        }
    
    # ----- HEALTH/FITNESS -----
    elif any(w in cat_lower for w in ["health", "fitness", "workout"]):
        title_short = product_name[:35]
        
        return {
            "product_name": product_name[:50],
            "search": "fitness tracker health app",
            "act1": f"SAME PERSON: health conscious, learning about '{title_short[:25]}'",
            "act2": f"SAME PERSON: inspired to improve, taking action",
            "act3": f"SAME PERSON: healthier lifestyle, progress visible, feeling good",
            "style": "health journey, fitness motivation, wellness",
            "source": "blog_health",
        }
    
    # ----- BEAUTY/K-BEAUTY -----
    elif any(w in cat_lower for w in ["beauty", "k-beauty", "skincare"]):
        title_short = product_name[:35]
        
        return {
            "product_name": product_name[:50],
            "search": "korean skincare routine products",
            "act1": f"SAME PERSON: skincare routine, discovering '{title_short[:25]}'",
            "act2": f"SAME PERSON: applying product, self-care moment, ritual",
            "act3": f"SAME PERSON: glowing skin result, beauty routine success",
            "style": "skincare ritual, K-beauty glow, self-care",
            "source": "blog_beauty",
        }
    
    # ----- FASHION -----
    elif "fashion" in cat_lower:
        title_short = product_name[:35]
        
        return {
            "product_name": product_name[:50],
            "search": "fashion accessories style",
            "act1": f"SAME PERSON: outfit planning, inspired by '{title_short[:25]}'",
            "act2": f"SAME PERSON: trying on pieces, mirror check, style forming",
            "act3": f"SAME PERSON: confident exit, outfit on point, style achieved",
            "style": "fashion forward, style confidence, outfit goals",
            "source": "blog_fashion",
        }
    
    # ----- COFFEE/CAFE -----
    elif any(w in cat_lower for w in ["coffee", "cafe", "k-cafe"]):
        title_short = product_name[:35]
        
        return {
            "product_name": product_name[:50],
            "search": "coffee brewing equipment",
            "act1": f"SAME PERSON: coffee ritual, inspired by '{title_short[:25]}'",
            "act2": f"SAME PERSON: brewing process, aroma rising, anticipation",
            "act3": f"SAME PERSON: first sip, perfect cup achieved, coffee bliss",
            "style": "coffee ritual, brewing art, morning bliss",
            "source": "blog_coffee",
        }
    
    # ============================================================
    # 2. 제품 타입 감지 (카테고리 매칭 안 되면)
    # ============================================================
    
    if any(kw in name_lower for kw in ["keyboard", "키보드"]):
        story_type = "keyboard"
    elif any(kw in name_lower for kw in ["mouse", "마우스"]):
        story_type = "mouse"
    elif any(kw in name_lower for kw in ["monitor", "모니터", "display"]):
        story_type = "monitor"
    elif any(kw in name_lower for kw in ["headphone", "earbuds", "이어폰", "헤드폰", "speaker"]):
        story_type = "audio"
    elif any(kw in name_lower for kw in ["laptop", "macbook", "노트북"]):
        story_type = "laptop"
    elif any(kw in name_lower for kw in ["phone", "iphone", "galaxy", "폰"]):
        story_type = "phone"
    elif any(kw in name_lower for kw in ["camera", "카메라", "lens"]):
        story_type = "camera"
    elif any(kw in name_lower for kw in ["watch", "시계", "band"]):
        story_type = "watch"
    else:
        story_type = "generic"
    
    templates = {
        "keyboard": {
            "act1": f"SAME PERSON: frustrated typing on old keyboard, considering {product_name[:30]}",
            "act2": f"SAME PERSON: trying {product_name[:30]}, first keypress, satisfying click",
            "act3": f"SAME PERSON: productivity flow with {product_name[:30]}, satisfied",
            "style": "typing satisfaction, productivity upgrade",
        },
        "mouse": {
            "act1": f"SAME PERSON: wrist pain from old mouse, looking at {product_name[:30]}",
            "act2": f"SAME PERSON: {product_name[:30]} in hand, ergonomic fit, smooth glide",
            "act3": f"SAME PERSON: working comfortably, precision clicks, no pain",
            "style": "ergonomic comfort, precision control",
        },
        "monitor": {
            "act1": f"SAME PERSON: cramped on small screen, needs more space",
            "act2": f"SAME PERSON: {product_name[:30]} powering on, massive screen, amazed",
            "act3": f"SAME PERSON: windows arranged perfectly, productivity paradise",
            "style": "screen upgrade, workspace transformation",
        },
        "audio": {
            "act1": f"SAME PERSON: noisy environment, can't focus, reaching for {product_name[:30]}",
            "act2": f"SAME PERSON: putting on {product_name[:30]}, world goes quiet, relief",
            "act3": f"SAME PERSON: lost in music, personal sanctuary achieved",
            "style": "audio escape, noise cancellation",
        },
        "laptop": {
            "act1": f"SAME PERSON: slow old laptop, frustration mounting",
            "act2": f"SAME PERSON: opening {product_name[:30]}, speed impressive",
            "act3": f"SAME PERSON: working smoothly, portability and power",
            "style": "performance upgrade, mobility",
        },
        "phone": {
            "act1": f"SAME PERSON: old phone lagging, battery dying",
            "act2": f"SAME PERSON: unboxing {product_name[:30]}, premium feel",
            "act3": f"SAME PERSON: capturing perfect photo, sharing moment",
            "style": "mobile upgrade, camera quality",
        },
        "camera": {
            "act1": f"SAME PERSON: blurry phone photos, needs real camera",
            "act2": f"SAME PERSON: {product_name[:30]} in hands, first shot, quality visible",
            "act3": f"SAME PERSON: reviewing stunning photos, camera worth it",
            "style": "photography upgrade, visual quality",
        },
        "watch": {
            "act1": f"SAME PERSON: checking phone constantly for time/notifications",
            "act2": f"SAME PERSON: {product_name[:30]} on wrist, glancing at watch instead",
            "act3": f"SAME PERSON: phone stays in pocket, wrist check, efficient",
            "style": "wearable convenience, smart lifestyle",
        },
        "generic": {
            "act1": f"SAME PERSON: curious about '{product_name[:30]}', exploring",
            "act2": f"SAME PERSON: experiencing '{product_name[:30]}', impressed",
            "act3": f"SAME PERSON: life enhanced by '{product_name[:30]}', satisfied",
            "style": "discovery journey, life improvement",
        },
    }
    
    template = templates.get(story_type, templates["generic"])
    
    return {
        "product_name": product_name[:50],
        "search": search if search else product_name,
        "act1": template["act1"],
        "act2": template["act2"],
        "act3": template["act3"],
        "style": template["style"],
        "source": f"blog_product_{story_type}",
    }


def get_category_cinematic_fallback(category: str) -> dict:
    """카테고리별 시네마틱 폴백 - 영화 스타일!"""
    
    cat = category.lower().replace("_", "-").replace(" ", "-")
    
    fallbacks = {
        # IT-TECH: Ready Player One / Tron / Matrix 스타일
        "it-tech": {
            "product_name": "Future Tech Experience",
            "search": "vr headset gaming setup",
            "act1": "WIDE SHOT: Neon-lit room, holographic displays floating, person putting on VR headset, Ready Player One vibes",
            "act2": "POV SHOT: Digital world materializing, data streams flowing, entering the virtual realm, Matrix aesthetic",
            "act3": "EPIC REVEAL: Person in center of holographic workspace, multiple screens, Tron-style glow, tech mastery achieved",
            "style": "Ready Player One meets Tron, neon cyberpunk, holographic UI, Denis Villeneuve Blade Runner 2049",
        },
        "tech": {
            "product_name": "Future Tech Experience",
            "search": "smart home gadget tech",
            "act1": "TRACKING SHOT: Morning, smart home activating, lights adjusting, AI assistant greeting, Her movie vibes",
            "act2": "CLOSE-UP: Hands interacting with transparent display, gestures controlling devices, Minority Report style",
            "act3": "WIDE: Seamless tech ecosystem, everything connected, person living in the future, Ex Machina clean aesthetic",
            "style": "Her meets Ex Machina, clean futurism, smart home paradise",
        },
        
        # ECONOMY/FINANCE: The Big Short / Wall Street 스타일
        "economy": {
            "product_name": "Market Analysis Pro",
            "search": "trading monitor financial setup",
            "act1": "DRAMATIC DOLLY: Trading floor aesthetic, multiple monitors lighting up, The Big Short energy",
            "act2": "CLOSE-UP: Eyes scanning charts, numbers reflecting in glasses, intense focus, Margin Call tension",
            "act3": "PULL BACK: Confident lean back, green candles rising, Wall Street power move, victory achieved",
            "style": "The Big Short meets Wall Street, trading floor drama, financial thriller",
        },
        "finance": {
            "product_name": "Investment Dashboard",
            "search": "financial planning app",
            "act1": "INTIMATE: Morning coffee, checking portfolio, calm before market opens, Billions sophistication",
            "act2": "SPLIT SCREEN: Multiple data streams, quick decisions, money moves, Market tension",
            "act3": "SATISFIED: Portfolio growth visible, smart investor energy, wealth building, quiet confidence",
            "style": "Billions meets Succession, wealth management, sophisticated finance",
        },
        
        # BLOCKCHAIN/CRYPTO: Mr. Robot / Blade Runner 스타일
        "blockchain": {
            "product_name": "Crypto Command Center",
            "search": "hardware wallet crypto setup",
            "act1": "HACKER AESTHETIC: Dark room, green terminal glow, crypto wallet connecting, Mr. Robot vibes",
            "act2": "MACRO: Blockchain transaction confirming, decentralized network visualized, code running",
            "act3": "WIDE: Multiple screens showing DeFi dashboard, digital asset management, cyberpunk future achieved",
            "style": "Mr. Robot meets Blade Runner, hacker aesthetic, crypto noir",
        },
        "crypto": {
            "product_name": "DeFi Trading Setup",
            "search": "mining rig crypto hardware",
            "act1": "INDUSTRIAL: GPU rigs humming, LED indicators pulsing, mining operation, tech industrial",
            "act2": "CLOSE-UP: Wallet balance updating, passive income flowing, the machine works",
            "act3": "PULL BACK: Person monitoring from comfort, decentralized wealth, future of finance",
            "style": "Silicon Valley meets cyberpunk, tech industrial, crypto empire",
        },
        
        # BOOK: Dead Poets Society / The Bookshop 스타일
        "book": {
            "product_name": "Literary Escape",
            "search": "reading lamp book stand",
            "act1": "WARM WIDE: Cozy library corner, golden hour light through window, Dead Poets Society warmth",
            "act2": "INTIMATE: Turning pages, completely absorbed, cup of tea nearby, Paris bookshop vibes",
            "act3": "DREAMY: Lost in another world, slight smile, books transport us, Cinema Paradiso nostalgia",
            "style": "Dead Poets Society meets The Bookshop, warm literary, nostalgic reading",
        },
        
        # MOVIE: Cinema Paradiso 스타일
        "movie": {
            "product_name": "Home Cinema Experience",
            "search": "projector home theater",
            "act1": "NOSTALGIC: Film reel spinning, projector light cutting through dark, Cinema Paradiso love letter",
            "act2": "REVERSE SHOT: Face illuminated by screen glow, movie magic in eyes, pure cinema love",
            "act3": "WIDE: Perfect home theater setup, movie beginning, escaping into story, magic of cinema",
            "style": "Cinema Paradiso, love letter to movies, nostalgic film aesthetic",
        },
        
        # MUSIC: Whiplash / La La Land 스타일
        "music": {
            "product_name": "Sound Experience",
            "search": "headphones vinyl record player",
            "act1": "DRAMATIC: Vinyl dropping onto turntable, needle touching groove, La La Land anticipation",
            "act2": "INTIMATE: Eyes closed, music taking over, feeling every note, Whiplash intensity",
            "act3": "BLISSFUL: Lost in sound, slight movement to rhythm, music is everything, pure audio joy",
            "style": "Whiplash meets La La Land, music passion, audiophile paradise",
        },
        
        # TRAVEL: Walter Mitty / Into the Wild 스타일
        "travel": {
            "product_name": "Adventure Awaits",
            "search": "travel backpack camera gear",
            "act1": "EPIC WIDE: Map spread out, pins marking destinations, Walter Mitty wanderlust beginning",
            "act2": "PACKING MONTAGE: Gear being packed, passport ready, adventure calling, Into the Wild spirit",
            "act3": "DEPARTURE: Looking at horizon, world awaiting, the journey begins, epic adventure ahead",
            "style": "Walter Mitty meets Into the Wild, wanderlust, epic travel cinematography",
        },
        
        # FASHION: Devil Wears Prada 스타일
        "fashion": {
            "product_name": "Style Statement",
            "search": "designer accessories fashion",
            "act1": "RUNWAY ENERGY: Getting ready, outfit laid out, Devil Wears Prada transformation beginning",
            "act2": "MIRROR CHECK: Adjusting details, confidence building, fashion is armor",
            "act3": "EXIT SHOT: Confident walk out, owning the look, street style perfection, fashion victory",
            "style": "Devil Wears Prada, runway confidence, street style editorial",
        },
        
        # K-BEAUTY: Korean drama aesthetic
        "k-beauty": {
            "product_name": "Glass Skin Routine",
            "search": "korean skincare set",
            "act1": "SOFT MORNING: Bathroom light, K-drama morning routine beginning, self-care ritual",
            "act2": "CLOSE-UP: Product application, patting motion, glass skin forming, satisfying skincare",
            "act3": "GLOW: Mirror check, dewy perfect skin, K-beauty achieved, confident and radiant",
            "style": "K-drama aesthetic, soft glow, glass skin journey",
        },
        
        # COFFEE: Coffee culture aesthetic
        "coffee": {
            "product_name": "Perfect Brew",
            "search": "pour over coffee maker",
            "act1": "ARTISAN: Beans being ground, aroma rising, coffee ritual beginning, third wave coffee",
            "act2": "PROCESS: Slow pour, blooming grounds, patience rewarded, barista precision",
            "act3": "FIRST SIP: Eyes closing, perfect cup achieved, coffee mastery, morning complete",
            "style": "Artisan coffee culture, slow living, barista aesthetic",
        },
        
        # HEALTH/FITNESS: Rocky / Warrior 스타일
        "health": {
            "product_name": "Peak Performance",
            "search": "fitness tracker smart watch",
            "act1": "DAWN: Early morning, fitness tracker beeping, the grind begins, Rocky training montage energy",
            "act2": "INTENSITY: Workout in progress, sweat visible, pushing limits, Warrior determination",
            "act3": "VICTORY: Finishing strong, checking stats, personal best achieved, champion mindset",
            "style": "Rocky meets Warrior, training montage, personal victory",
        },
        "fitness": {
            "product_name": "Training Mode",
            "search": "workout equipment home gym",
            "act1": "MOTIVATION: Putting on training gear, game face on, about to transform, Creed energy",
            "act2": "ACTION: Full workout mode, muscles working, no shortcuts, the work is the way",
            "act3": "TRIUMPH: Post-workout satisfaction, progress visible, stronger today, champion becoming",
            "style": "Creed meets motivational, training aesthetic, transformation journey",
        },
        
        # INTERNATIONAL/WORLD NEWS: The Newsroom 스타일
        "international-affairs": {
            "product_name": "Global Perspective",
            "search": "news subscription tablet",
            "act1": "NEWSROOM: Multiple screens showing world events, The Newsroom intensity, staying informed",
            "act2": "ANALYSIS: Reading in-depth coverage, understanding complexity, global citizen mindset",
            "act3": "PERSPECTIVE: Closing tablet, informed decision made, knowledge is power, world aware",
            "style": "The Newsroom, global awareness, informed citizen aesthetic",
        },
        "world-news": {
            "product_name": "World Update",
            "search": "smart display news",
            "act1": "MORNING: Coffee and news, world waking up, global pulse check, sophisticated start",
            "act2": "ENGAGED: Swiping through stories, understanding connections, big picture thinking",
            "act3": "READY: Informed for the day, global perspective, ready to engage with world",
            "style": "Sophisticated news consumption, global awareness",
        },
        
        # DEFAULT: Cinematic general
        "default": {
            "product_name": "Daily Essential",
            "search": "lifestyle product",
            "act1": "CINEMATIC: Beautiful morning light, day beginning, life in motion",
            "act2": "INTIMATE: Moment of focus, doing what matters, authentic living",
            "act3": "SATISFIED: Day well spent, simple pleasures, life enhanced",
            "style": "A24 authenticity, slice of life, beautiful ordinary",
        },
    }
    
    return fallbacks.get(cat, fallbacks["default"])


def load_shared_topic() -> dict:
    """공유 주제 로드"""
    
    log("[TOPIC] === Starting ===")
    
    category = os.getenv("CATEGORY", "").strip().lower()
    log(f"[TOPIC] CATEGORY = '{category}'")
    
    if not category or category == "auto":
        category = "fashion"
        log(f"[TOPIC] Using default: {category}")
    
    category = category.replace("_", "-").replace(" ", "-")
    
    # 1순위: 블로그 크롤링 결과
    blog_data = load_blog_shared_topic()
    
    if blog_data:
        product_name = blog_data.get("product_name", "")
        
        # 🆕 product_name이 유효한지 확인!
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
    
    # 🆕 2순위: 카테고리 기반 시네마틱 폴백!
    log(f"[TOPIC] Using cinematic fallback for: {category}")
    fallback = get_category_cinematic_fallback(category)
    
    add_to_history(fallback["product_name"], category)
    
    return {
        "blog_topic": category,
        "product_name": fallback["product_name"],
        "shorts_visual": fallback.get("style", ""),
        "story_override": fallback,
        "search": fallback.get("search", ""),
    }
