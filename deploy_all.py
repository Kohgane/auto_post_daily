# -*- coding: utf-8 -*-
"""
deploy_all.py — V10.7 (Optimization & Stability)
- RATE LIMIT: Reduced input text size (15k chars) to prevent 429 errors.
- IMAGES: Ultra-simplified prompts to ensure Pollinations works.
- WP: Strict ISO8601 Date format (-24h) to fix ghost posts.
- CLICK: Forced pointer events on images.
"""

import os
import sys
import time
import re
import json
import random
import traceback
import base64
from datetime import datetime, timedelta
from urllib.parse import quote_plus
from bs4 import BeautifulSoup as BS
from slugify import slugify

# ---------------------------------------------------------------------------
# 1. LIBRARIES
# ---------------------------------------------------------------------------
try:
    import openai
    import trafilatura
    import requests
    import feedparser
    from fake_useragent import UserAgent
except ImportError:
    print("[SYS] Libraries missing.")
    sys.exit(1)

# ---------------------------------------------------------------------------
# 2. CONFIG
# ---------------------------------------------------------------------------
TOPICS = [
    "k-beauty", "k-cafe", "fashion", "book", "music", "movie",
    "blockchain", "economy", "it/tech", "global_affairs", "coffee",
    "photo", "travel", "health", "self_improvement"
]

MAX_FEED_ENTRIES = 60
AD_PLACEHOLDER = """
<div style="margin: 50px 0; padding: 20px; background: #fcfcfc; border: 1px solid #f0f0f0; text-align: center; border-radius: 8px;">
    <span style="font-size: 0.75rem; color: #ccc;">SPONSORED</span>
    <br>[AD_SLOT]
</div>
"""

# ---------------------------------------------------------------------------
# 3. UTILITIES
# ---------------------------------------------------------------------------
def log(msg):
    try: print(f"[DBG] {msg}")
    except: pass

def get_header():
    try: return {"User-Agent": UserAgent().random}
    except: return {"User-Agent": "Mozilla/5.0"}

def clean_title(t):
    if not t: return "News Update"
    t = re.sub(r'^(Title:|Subject:|Breaking:|Update:)\s*', '', t, flags=re.I)
    t = re.sub(r'^[#\s]+', '', t)
    return t.split("\n")[0].strip('"\' ')

def today_topic():
    offset = int(os.getenv("ROTATION_OFFSET") or "0")
    idx = int((time.time() + offset * 86400) / 86400) % len(TOPICS)
    t = TOPICS[idx]
    log(f"Topic: {t}")
    return t

def get_feed_urls(topic):
    queries = [f"{topic} news", f"{topic} trends"]
    if topic == "self_improvement":
        queries = ["personal growth", "productivity", "mindfulness"]
    return [f"https://news.google.com/rss/search?q={quote_plus(q)}&hl=en-US&gl=US&ceid=US:en" for q in queries]

# ---------------------------------------------------------------------------
# 4. IMAGE GENERATION (Ultra Simple)
# ---------------------------------------------------------------------------
def generate_ai_image_url(prompt):
    """
    Keep prompt super simple to avoid URL breakages.
    """
    # Extract just the core alphanumeric chars
    core_prompt = re.sub(r'[^a-zA-Z0-9\s]', '', prompt)[:50]
    seed = random.randint(1, 999999)
    safe_prompt = quote_plus(f"{core_prompt} wallpaper")
    
    # Add fake extension .jpg to trick browsers
    return f"https://image.pollinations.ai/prompt/{safe_prompt}?nologo=true&seed={seed}&width=1024&height=600&f=.jpg"

# ---------------------------------------------------------------------------
# 5. CONTENT ENGINE (Optimized for Rate Limits)
# ---------------------------------------------------------------------------
def crawl_feeds(topic):
    urls = get_feed_urls(topic)
    full_text = ""
    source_link = None
    
    log("Crawling...")
    for url in urls:
        try:
            feed = feedparser.parse(url)
            for entry in getattr(feed, 'entries', [])[:10]: # Reduced count
                link = getattr(entry, 'link', '')
                if not link: continue
                if not source_link: source_link = link
                
                text = ""
                try:
                    if trafilatura:
                        # Timeout faster to save time
                        raw = trafilatura.fetch_url(link)
                        if raw: text = trafilatura.extract(raw)
                except: pass
                
                if not text: 
                    text = getattr(entry, 'summary', '')
                    text = BS(text, "html.parser").get_text()
                
                if len(text) > 100:
                    full_text += f"\nTITLE: {getattr(entry,'title','')}\nTEXT: {text[:1500]}\n"
            
            if len(full_text) > 15000: break # STOP at 15k chars to prevent 429
        except: continue
        
    return full_text, source_link

def safe_openai_call(client, model, messages):
    """Wrapper to handle 429 errors with backoff."""
    for i in range(3):
        try:
            return client.chat.completions.create(model=model, messages=messages)
        except Exception as e:
            if "429" in str(e):
                log(f"Rate limit hit. Sleeping {5*(i+1)}s...")
                time.sleep(5 * (i + 1))
            else:
                raise e
    return None

def generate_blog_content(client, topic, raw_text):
    log("Generating Content...")
    
    # Truncate input to safe limit
    safe_input = raw_text[:15000]

    # English Prompt
    sys_prompt = "You are a blog editor."
    user_prompt = (
        f"TOPIC: {topic}\nSOURCE:\n{safe_input}\n\n"
        "INSTRUCTIONS:\n"
        "1. TITLE: Catchy (English — Korean). NO 'Daily News'.\n"
        "2. CONTENT: 1500 words. Intro -> 3 Sections -> Conclusion.\n"
        "3. FORMAT: Use <h2>, <p>, <ul>.\n"
        "4. IMAGES: [IMAGE_1], [IMAGE_2], [IMAGE_3].\n"
        "5. JSON: `{\"title_en\":\"...\", \"title_ko\":\"...\", \"keywords\":[\"k1\",\"k2\"], \"products\":[\"p1\",\"p2\"]}`."
    )
    
    resp = safe_openai_call(client, "gpt-4o-mini", [{"role":"system","content":sys_prompt}, {"role":"user","content":user_prompt}])
    if not resp: raise Exception("OpenAI Rate Limit Exceeded.")
    
    en_text = resp.choices[0].message.content
    
    # JSON
    meta = {}
    try:
        m = re.search(r"```json\s*(\{.*?\})\s*```", en_text, flags=re.S)
        if m:
            meta = json.loads(m.group(1))
            en_text = en_text.replace(m.group(0), "")
    except: pass
    
    # Korean Rewrite
    ko_prompt = (
        "Rewrite in **Natural Korean** (Blog style).\n"
        "- Wrap every paragraph in <p>...</p>.\n"
        "- Add <br><br> between paragraphs.\n"
        "- Use <h2> for headers.\n"
        f"TEXT:\n{en_text[:15000]}"
    )
    
    resp_ko = safe_openai_call(client, "gpt-4o-mini", [{"role":"user","content":ko_prompt}])
    if not resp_ko: raise Exception("OpenAI Rate Limit Exceeded (KO).")
    
    ko_text = resp_ko.choices[0].message.content
    
    return en_text, ko_text, meta

# ---------------------------------------------------------------------------
# 6. INJECTION
# ---------------------------------------------------------------------------
def inject_visuals(html, topic, meta, source_url):
    for i in range(1, 4):
        if f"[IMAGE_{i}]" in html:
            kw = meta.get("keywords", [topic])[i-1] if meta.get("keywords") else topic
            img_src = generate_ai_image_url(kw)
            
            # Clickable Image
            block = f"""
            <div style="margin: 40px 0; text-align: center;">
                <a href="{source_url}" target="_blank" style="display:block; cursor:pointer; border:none;">
                    <img src="{img_src}" alt="{kw}" referrerpolicy="no-referrer" style="width:100%; max-width:800px; border-radius:12px; display:block; margin:0 auto; pointer-events:auto;">
                </a>
            </div>
            """
            html = html.replace(f"[IMAGE_{i}]", block)
            
    prods = meta.get("products", []) or [f"{topic} Item", "Book"]
    if prods:
        p_html = "<div style='margin-top:50px; padding:20px; border:1px solid #eee; border-radius:12px; background:#fff;'>"
        p_html += "<h3 style='text-align:center; margin-bottom:20px;'>🛍️ Picks</h3>"
        for p in prods[:5]:
            safe_p = quote_plus(p)
            img_c = generate_ai_image_url(f"{p}")
            img_a = generate_ai_image_url(f"{p} item")
            link_c = f"https://www.coupang.com/np/search?q={safe_p}"
            link_a = f"https://www.amazon.com/s?k={safe_p}"
            
            row = f"""
            <div style="display:flex; align-items:center; gap:15px; margin-bottom:15px; border-bottom:1px dashed #eee; padding-bottom:10px;">
                <div style="flex:1; font-weight:bold;">{p}</div>
                <a href="{link_c}" target="_blank"><img src="{img_c}" style="width:50px; height:50px; border-radius:5px;"></a>
                <a href="{link_a}" target="_blank"><img src="{img_a}" style="width:50px; height:50px; border-radius:5px;"></a>
            </div>
            """
            p_html += row
        p_html += "</div>"
        html += p_html
        
    return html.replace("[AD]", AD_PLACEHOLDER)

# ---------------------------------------------------------------------------
# 7. WP DIRECT
# ---------------------------------------------------------------------------
def publish_to_wp(site, user, pw, title, content, slug, hero_url):
    endpoint = f"{site.rstrip('/')}/wp-json/wp/v2/posts"
    auth = base64.b64encode(f"{user}:{pw}".encode()).decode()
    headers = {"Authorization": f"Basic {auth}", "Content-Type": "application/json"}
    
    media_id = 0
    try:
        img_data = requests.get(hero_url, timeout=10).content
        media_ep = f"{site.rstrip('/')}/wp-json/wp/v2/media"
        media_h = headers.copy()
        media_h["Content-Disposition"] = f'attachment; filename="hero.jpg"'
        media_h["Content-Type"] = "image/jpeg"
        m = requests.post(media_ep, headers=media_h, data=img_data, timeout=30)
        if m.status_code == 201: media_id = m.json().get("id")
    except: pass

    # Date: 24 hours ago to ensure it's "published"
    past_date = (datetime.utcnow() - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%S")
    
    payload = {
        "title": title,
        "content": content,
        "status": "publish",
        "date": past_date,
        "date_gmt": past_date,
        "slug": slug,
        "categories": [1],
        "featured_media": media_id
    }
    
    resp = requests.post(endpoint, headers=headers, json=payload, timeout=30)
    if resp.status_code in [200, 201]:
        return resp.json().get("link")
    raise Exception(f"WP Error {resp.status_code}: {resp.text[:200]}")

# ---------------------------------------------------------------------------
# 8. MAIN
# ---------------------------------------------------------------------------
def main():
    print("!!! V10.7 STARTED !!!")
    logs = []
    success = False
    
    try:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key: raise Exception("No OpenAI Key")
        client = openai.OpenAI(api_key=api_key)
        
        topic = today_topic()
        logs.append(f"Topic: {topic}")
        
        # Crawl
        raw, src = crawl_feeds(topic)
        if not src: src = "https://news.google.com"
        if len(raw) < 200: raw = f"News about {topic}"
        
        # Generate
        en, ko, meta = generate_blog_content(client, topic, raw)
        
        title = f"{clean_title(meta.get('title_en', topic))} — {clean_title(meta.get('title_ko', '뉴스'))}"
        logs.append(f"Title: {title}")
        
        # HTML
        css = "font-family: sans-serif; font-size: 18px; line-height: 1.8; color: #333;"
        html = f"""
        <div style="{css}">
            <div class='en'>{en}</div>
            <hr style="margin:50px 0;">
            <div class='ko'>{ko}</div>
        </div>
        """
        html = inject_visuals(html, topic, meta, src)
        
        # Hero
        hero_url = generate_ai_image_url(f"{topic}")
        html = f"<div style='margin-bottom:40px;'><a href='{src}' target='_blank'><img src='{hero_url}' style='width:100%; border-radius:15px;'></a></div>" + html
        
        # Save
        slug = slugify(title)[:50]
        os.makedirs("out", exist_ok=True)
        with open(f"out/{slug}.html", "w", encoding="utf-8") as f: f.write(html)
        
        # Publish
        if os.getenv("APPLY", "false").lower() == "true":
            wp_site = os.getenv("WP_SITE_URL")
            wp_user = os.getenv("WP_USERNAME")
            wp_pass = os.getenv("WP_APP_PASSWORD")
            
            if wp_site:
                link = publish_to_wp(wp_site, wp_user, wp_pass, title, html, slug, hero_url)
                logs.append(f"WP: {link}")
            
            bid = os.getenv("BLOGGER_BLOG_ID")
            if bid:
                try:
                    from publishers.blogger_v3 import publish as bl_publish
                    b = bl_publish(bid, title, html, is_draft=False, labels=[topic])
                    logs.append(f"Blog: {b.get('url')}")
                except Exception as e: logs.append(f"Blog Err: {e}")
            success = True
        else:
            logs.append("Dry-Run.")
            success = True
            
    except Exception as e:
        logs.append(f"Error: {traceback.format_exc()}")
        success = False
        
    finally:
        token = os.getenv("TELEGRAM_BOT_TOKEN")
        chat = os.getenv("TELEGRAM_CHAT_ID")
        if token and chat:
            msg = "\n".join(logs[-10:])
            requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json={"chat_id": chat, "text": f"[{'SUCCESS' if success else 'FAIL'}] V10.7\n\n{msg}"}, timeout=10)
        sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
