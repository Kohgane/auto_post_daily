# -*- coding: utf-8 -*-
"""
deploy_all.py — V11.0 (Safety & Stability)
- TOKEN OPTIMIZATION: Sends only Headlines to LLM to prevent 429 Errors.
- FALLBACK: If LLM fails, generates a template article instead of crashing.
- CONTENT: Python forcibly formats text into HTML paragraphs.
- IMAGES: Simple, robust Pollinations URLs.
- WP: Sets date to 10 mins ago (UTC) for immediate visibility.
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
from slugify import slugify

# ---------------------------------------------------------------------------
# 1. LIBRARIES
# ---------------------------------------------------------------------------
try:
    import openai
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

MAX_FEED_ENTRIES = 30
AD_PLACEHOLDER = """
<div style="margin: 60px 0; padding: 20px; background: #fdfdfd; border: 1px solid #eee; text-align: center; border-radius: 8px;">
    <span style="font-size: 0.8em; color: #ccc;">SPONSORED</span>
    <br>[AD_SLOT]
</div>
"""

# ---------------------------------------------------------------------------
# 3. UTILITIES
# ---------------------------------------------------------------------------
def log(msg):
    try: print(f"[DBG] {msg}")
    except: pass

def clean_title(t):
    if not t: return "Insight Update"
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
# 4. IMAGE GENERATION
# ---------------------------------------------------------------------------
def generate_ai_image_url(prompt):
    # Ultra simple prompt
    clean_prompt = re.sub(r'[^a-zA-Z\s]', '', prompt).split()[:3]
    safe_prompt = quote_plus(" ".join(clean_prompt) + " aesthetic")
    seed = random.randint(1, 999999)
    # Add dummy .jpg param
    return f"https://image.pollinations.ai/prompt/{safe_prompt}?nologo=true&seed={seed}&width=1024&height=600&f=.jpg"

# ---------------------------------------------------------------------------
# 5. CONTENT ENGINE (Optimized)
# ---------------------------------------------------------------------------
def crawl_feeds(topic):
    urls = get_feed_urls(topic)
    headlines = []
    source_link = None
    
    log("Crawling Headlines...")
    for url in urls:
        try:
            feed = feedparser.parse(url)
            for entry in getattr(feed, 'entries', [])[:20]:
                link = getattr(entry, 'link', '')
                if not link: continue
                if not source_link: source_link = link
                
                title = getattr(entry, 'title', '')
                if title: headlines.append(f"- {title}")
        except: continue
        
    # Only return headlines to save massive tokens
    return "\n".join(headlines[:15]), source_link

def format_text_with_html(text):
    """
    Python-forced formatting.
    """
    if not text: return ""
    # 1. Replace newlines with <br>
    text = text.replace("\n", "<br>")
    # 2. Wrap roughly in paragraphs if there are double breaks
    parts = text.split("<br><br>")
    html = ""
    for p in parts:
        if len(p.strip()) > 5:
            html += f"<p style='margin-bottom:20px;'>{p.strip()}</p>"
    
    if not html: html = f"<p>{text}</p>"
    return html

def generate_blog_content(client, topic, headlines):
    log("Generating Content...")
    
    # Backup content in case of API failure
    fallback_en = f"Exploring {topic} is crucial for modern life. Here are the latest trends and insights."
    fallback_ko = f"{topic}에 대한 탐구는 현대 생활에 중요합니다. 최신 트렌드와 인사이트를 확인하세요."
    fallback_meta = {"title_en": f"{topic} Guide", "title_ko": "가이드"}

    # Input Optimization: Headlines only
    sys_prompt = "You are a professional blog editor."
    user_prompt = (
        f"TOPIC: {topic}\nHEADLINES:\n{headlines[:2000]}\n\n" # Limit input
        "INSTRUCTIONS:\n"
        "1. Write a 1500-word blog post (Intro, 3 Sections, Conclusion).\n"
        "2. Use <h2> tags for sections.\n"
        "3. Insert [IMAGE_1], [IMAGE_2], [IMAGE_3].\n"
        "4. End with JSON: `{\"title_en\":\"...\", \"title_ko\":\"...\", \"keywords\":[\"k1\"], \"products\":[\"p1\"]}`."
    )
    
    try:
        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role":"system","content":sys_prompt}, {"role":"user","content":user_prompt}],
            max_tokens=3000 # Reduced max tokens
        )
        en_text = resp.choices[0].message.content
        
        # JSON Extract
        meta = {}
        try:
            m = re.search(r"```json\s*(\{.*?\})\s*```", en_text, flags=re.S)
            if m:
                meta = json.loads(m.group(1))
                en_text = en_text.replace(m.group(0), "")
        except: pass
        
        # Korean Translation
        ko_prompt = (
            "Translate to **Natural Korean** (~해요).\n"
            "Keep the <h2> tags.\n"
            "Use <br><br> for line breaks.\n"
            f"TEXT:\n{en_text[:10000]}"
        )
        resp_ko = client.chat.completions.create(
            model="gpt-4o-mini", messages=[{"role":"user","content":ko_prompt}], max_tokens=3000
        )
        ko_text = resp_ko.choices[0].message.content
        
        # Format
        en_html = format_text_with_html(en_text)
        ko_html = format_text_with_html(ko_text)
        
        return en_html, ko_html, meta

    except Exception as e:
        log(f"LLM Error (Using Fallback): {e}")
        return format_text_with_html(fallback_en), format_text_with_html(fallback_ko), fallback_meta

# ---------------------------------------------------------------------------
# 6. INJECTION
# ---------------------------------------------------------------------------
def inject_assets(html, topic, meta, source_url):
    for i in range(1, 4):
        if f"[IMAGE_{i}]" in html:
            kw = meta.get("keywords", [topic])[i-1] if meta.get("keywords") else topic
            img_src = generate_ai_image_url(kw)
            
            block = f"""
            <div style="margin: 40px 0; text-align: center; position: relative; z-index: 1;">
                <a href="{source_url}" target="_blank" style="display:block; cursor:pointer; text-decoration:none;">
                    <img src="{img_src}" alt="{kw}" width="100%" referrerpolicy="no-referrer" style="width:100%; max-width:800px; border-radius:12px; display:block; margin:0 auto; box-shadow: 0 4px 15px rgba(0,0,0,0.1);">
                </a>
            </div>
            """
            html = html.replace(f"[IMAGE_{i}]", block)
            
    prods = meta.get("products", []) or [f"{topic} Item"]
    if prods:
        p_html = "<div style='margin-top:50px; padding:25px; border:1px solid #eee; border-radius:12px; background:#fff;'>"
        p_html += "<h3 style='text-align:center; margin-bottom:20px;'>🛍️ Recommended</h3>"
        for p in prods[:5]:
            safe_p = quote_plus(p)
            img_c = generate_ai_image_url(f"{p} red")
            img_a = generate_ai_image_url(f"{p} orange")
            link_c = f"https://www.coupang.com/np/search?q={safe_p}"
            link_a = f"https://www.amazon.com/s?k={safe_p}"
            
            row = f"""
            <div style="display:flex; align-items:center; gap:15px; margin-bottom:15px; border-bottom:1px dashed #eee; padding-bottom:15px;">
                <div style="flex:1; font-weight:bold;">{p}</div>
                <a href="{link_c}" target="_blank"><img src="{img_c}" style="width:60px; height:60px; border-radius:8px;"></a>
                <a href="{link_a}" target="_blank"><img src="{img_a}" style="width:60px; height:60px; border-radius:8px;"></a>
            </div>
            """
            p_html += row
        p_html += "</div>"
        html += p_html
        
    return html.replace("[AD]", AD_PLACEHOLDER)

# ---------------------------------------------------------------------------
# 7. WP PUBLISH
# ---------------------------------------------------------------------------
def direct_wp_publish(site, user, pw, title, content, slug, hero_url):
    # Upload Hero
    mid = 0
    try:
        img_data = requests.get(hero_url, timeout=10).content
        auth = base64.b64encode(f"{user}:{pw}".encode()).decode()
        headers = {"Authorization": f"Basic {auth}", "Content-Type": "image/jpeg"}
        headers["Content-Disposition"] = f'attachment; filename="hero_{int(time.time())}.jpg"'
        m = requests.post(f"{site.rstrip('/')}/wp-json/wp/v2/media", headers=headers, data=img_data, timeout=30)
        if m.status_code == 201: mid = m.json().get("id")
    except: pass

    # Date: 10 mins ago (UTC) - Safe zone for "Just Published"
    past_date = (datetime.utcnow() - timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%M:%S")
    
    payload = {
        "title": title,
        "content": content,
        "status": "publish",
        "date_gmt": past_date,
        "slug": slug,
        "categories": [1],
        "featured_media": mid
    }
    
    headers = {"Authorization": f"Basic {base64.b64encode(f'{user}:{pw}'.encode()).decode()}", "Content-Type": "application/json"}
    resp = requests.post(f"{site.rstrip('/')}/wp-json/wp/v2/posts", headers=headers, json=payload, timeout=30)
    
    if resp.status_code in [200, 201]: return resp.json().get("link")
    raise Exception(f"WP Fail: {resp.text[:200]}")

# ---------------------------------------------------------------------------
# 8. MAIN
# ---------------------------------------------------------------------------
def main():
    print("!!! V11.0 STARTED !!!")
    logs = []
    success = False
    
    try:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key: raise Exception("No OpenAI Key")
        client = openai.OpenAI(api_key=api_key)
        
        topic = today_topic()
        logs.append(f"Topic: {topic}")
        
        # Crawl Headlines Only (Save Tokens)
        headlines, src = crawl_feeds(topic)
        if not src: src = "https://news.google.com"
        
        # Generate
        en, ko, meta = generate_blog_content(client, topic, headlines)
        
        t_en = meta.get("title_en", f"{topic} Insights")
        t_ko = meta.get("title_ko", "인사이트")
        final_title = f"{clean_title(t_en)} — {clean_title(t_ko)}"
        logs.append(f"Title: {final_title}")
        
        # Assemble
        css = "font-family: sans-serif; font-size: 18px; line-height: 1.8; color: #333;"
        html = f"""
        <div style="{css}">
            <div class='en'>{en}</div>
            <hr style="margin:60px 0;">
            <div class='ko'>{ko}</div>
        </div>
        """
        html = inject_assets(html, topic, meta, src)
        
        # Hero
        hero_url = generate_ai_image_url(f"{topic} wallpaper")
        hero_block = f"""
        <div style="margin-bottom:50px; text-align:center;">
            <a href="{src}" target="_blank" style="display:block; cursor:pointer;">
                <img src="{hero_url}" width="100%" referrerpolicy="no-referrer" style="width:100%; border-radius:15px; display:block; box-shadow:0 8px 20px rgba(0,0,0,0.1);">
            </a>
        </div>
        """
        html = hero_block + html
        
        # Save
        slug = slugify(final_title)[:60]
        os.makedirs("out", exist_ok=True)
        with open(f"out/{slug}.html", "w", encoding="utf-8") as f: f.write(html)
        
        # Publish
        if os.getenv("APPLY", "false").lower() == "true":
            wp_site = os.getenv("WP_SITE_URL")
            wp_user = os.getenv("WP_USERNAME")
            wp_pass = os.getenv("WP_APP_PASSWORD")
            if wp_site:
                link = direct_wp_publish(wp_site, wp_user, wp_pass, final_title, html, slug, hero_url)
                logs.append(f"WP: {link}")
            
            bid = os.getenv("BLOGGER_BLOG_ID")
            if bid:
                try:
                    from publishers.blogger_v3 import publish as bl_publish
                    b = bl_publish(bid, final_title, html, is_draft=False, labels=[topic])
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
            requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json={"chat_id": chat, "text": f"[{'SUCCESS' if success else 'FAIL'}] V11.0\n\n{msg}"}, timeout=10)
        sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
