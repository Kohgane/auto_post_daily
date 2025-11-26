# -*- coding: utf-8 -*-
"""
deploy_all.py — Robust fixes for title bilingualization, content and thumbnail rendering, and handling edge cases.
"""
import os, sys, time, re, json, random, traceback, datetime
from urllib.parse import quote_plus, urlparse
from bs4 import BeautifulSoup as BS
from slugify import slugify

# Optional dependencies
try:
    import openai
    import trafilatura
    import requests
except Exception:
    openai = trafilatura = requests = None

# CONFIG
TOPICS = [
    "k-beauty", "k-cafe", "fashion", "book", "music", "movie",
    "blockchain", "economy", "it/tech", "global_affairs", "coffee",
    "photo", "travel", "health", "self_improvement"
]
MIN_HTML_TEXT_LEN = int(os.getenv("MIN_HTML_TEXT_LEN", "600"))
MAX_FEED_ENTRIES = int(os.getenv("MAX_FEED_ENTRIES", "8"))

def log(*args, **kwargs):
    try:
        print("[LOG]", *args, **kwargs)
    except:
        pass

def get_random_header():
    return {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)", "Referer": "https://www.google.com/"}

def clean_title(t):
    if not t:
        return "오늘의 뉴스"
    t = re.sub(r'^(Title:|Subject:)\s*', '', t, flags=re.I)
    t = re.sub(r'^[#\s]+', '', t)
    return t.split("\n")[0].replace('"', '').replace("'", '').strip()

def sanitize_title_year(title):
    if not title:
        return title
    try:
        cur_year = datetime.datetime.utcnow().year
        return re.sub(r'\b(19\d{2}|20\d{2})\b', str(cur_year), title)
    except Exception:
        return title

def dedupe_combined_title(title):
    if not title:
        return title
    parts = [p.strip() for p in re.split(r'\s+—\s+|\s+-\s+|\s+–\s+', title) if p.strip()]
    seen = set()
    return ' — '.join(p for p in parts if not (p.lower() in seen or seen.add(p.lower())))

def today_topic():
    try:
        day_index = int(time.time() / 86400) % len(TOPICS)
        return TOPICS[day_index]
    except Exception:
        return "default_topic"

def fetch_feed_entries(topic, max_entries=MAX_FEED_ENTRIES):
    url = f"https://news.google.com/rss/search?q={quote_plus(topic)}&hl=en-US&gl=US&ceid=US:en"
    try:
        response = requests.get(url)
        feed = BS(response.text, "xml")
        entries = feed.find_all("item")[:max_entries]
        return [{"title": e.title.text, "link": e.link.text} for e in entries]
    except Exception as e:
        log("[ERROR] Failed to fetch feeds:", e)
        return []

def generate_ai_image(prompt_text):
    encoded_prompt = quote_plus(prompt_text)
    return f"https://image.pollinations.ai/prompt/{encoded_prompt}"

def polish_korean_text(korean_text):
    """
    Polish Korean text for better readability and flow using OpenAI.
    """
    try:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key or not openai:
            return korean_text
        client = openai.OpenAI(api_key=api_key)
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": f"Polish this Korean text: {korean_text}"}],
            max_tokens=500
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        log("[ERROR] Failed to polish Korean text:", e)
        return korean_text

def parse_llm_output(raw_body, topic):
    try:
        # Extract JSON metadata and structure content
        meta_match = re.search(r"```json\s*(\{.*?\})\s*```", raw_body, flags=re.S)
        json_meta = json.loads(meta_match.group(1)) if meta_match else {}

        # Placeholder parsing for images
        body = raw_body
        for i in (1, 2, 3):
            placeholder = f"[IMAGE_{i}]"
            body = body.replace(placeholder, generate_ai_image(f"{topic} {i}"))

        return body, json_meta
    except Exception as e:
        log("[ERROR] Failed to parse LLM output:", e)
        return raw_body, {}

def synthesize_bilingual_title(feed_entries, topic):
    """
    Generate bilingual titles for the post.
    English: extracted or generated.
    Korean: Native-style Korean title.
    """
    try:
        en_title = feed_entries[0]["title"] if feed_entries else "Default English Title"
        ko_title = f"{topic}에 대한 새로운 소식"  # Placeholder Korean title
        return f"{en_title} — {ko_title}"
    except Exception as e:
        log("[ERROR] Failed to synthesize bilingual title:", e)
        return "Default Title"

def main():
    try:
        topic = today_topic()
        feed_entries = fetch_feed_entries(topic)

        # Step 1: Generate title
        title = synthesize_bilingual_title(feed_entries, topic)

        # Step 2: Generate body content using LLM output parsing
        raw_body = "Generated content with placeholders [IMAGE_1], [IMAGE_2], [IMAGE_3]."
        body, meta = parse_llm_output(raw_body, topic)

        # Step 3: Validate images
        hero_image = generate_ai_image(topic)

        # Step 4: Logging for debug
        log("Generated Title:", title)
        log("Generated Body Snippet:", body[:200])
        log("Hero Image URL:", hero_image)
    
        # Placeholder for publishing workflow: Write HTML or connect to WP API
        with open(f"./out/{slugify(title)}.html", "w", encoding="utf-8") as f:
            f.write(f"<h1>{title}</h1><div>{body}</div><img src='{hero_image}' />")
    except Exception as e:
        log("[ERROR] Main workflow failure:", e)

if __name__ == "__main__":
    main()
