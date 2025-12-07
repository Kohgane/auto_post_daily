# -*- coding: utf-8 -*-
"""
deploy_all.py — V9.7 (Crash Fix & WP Visibility)
- FIX: `clean_title` Defined correctly.
- FIX: `wp_publish` call now works with updated publishers module.
- FEATURE: Sets WP post date to 60 mins ago -> Solves "Scheduled" post issue.
"""

import os
import sys
import time
import re
import json
import random
import traceback
from datetime import datetime, timedelta
from urllib.parse import quote_plus, urlparse
from bs4 import BeautifulSoup as BS
from slugify import slugify

try:
    import openai
    import trafilatura
    import requests
    import feedparser
    from fake_useragent import UserAgent
except ImportError:
    openai = trafilatura = requests = feedparser = UserAgent = None

TOPICS = [
    "k-beauty", "k-cafe", "fashion", "book", "music", "movie",
    "blockchain", "economy", "it/tech", "global_affairs", "coffee",
    "photo", "travel", "health", "self_improvement"
]

MAX_FEED_ENTRIES = int(os.getenv("MAX_FEED_ENTRIES", "50"))
AD_PLACEHOLDER = "<div class='ad-placeholder' style='text-align:center;margin:30px 0;'>[AD_SLOT]</div>"

# ---------------------------------------------------------------------------
# UTILITIES
# ---------------------------------------------------------------------------
def log(*args, **kwargs):
    try: print("[DBG]", *args, **kwargs)
    except: pass

def get_header():
    try: return {"User-Agent": UserAgent().random}
    except: return {"User-Agent": "Mozilla/5.0"}

def clean_title(t):
    """Cleans title from LLM artifacts."""
    if not t: return "Daily News"
    t = re.sub(r'^(Title:|Subject:)\s*', '', t, flags=re.I)
    t = re.sub(r'^[#\s]+', '', t)
    return t.split("\n")[0].strip('"\' ')

def today_topic():
    offset = int(os.getenv("ROTATION_OFFSET") or "0")
    idx = int((time.time() + offset * 86400) / 86400) % len(TOPICS)
    return TOPICS[idx]

def get_feed_urls(topic):
    queries = [f"{topic} news", f"{topic} trends"]
    if topic == "self_improvement":
        queries = ["personal growth", "wellness tips", "mindfulness", "yoga"]
    return [f"https://news.google.com/rss/search?q={quote_plus(q)}&hl=en-US&gl=US&ceid=US:en" for q in queries]

# ---------------------------------------------------------------------------
# TELEGRAM
# ---------------------------------------------------------------------------
def notify_telegram(title, message, success=True):
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat = os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat: return
    
    icon = "✅" if success else "❌"
    if len(message) > 3000: message = message[:3000] + "\n...[Log Truncated]"
    text = f"{icon} {title}\n\n{message}"
    
    try:
        requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json={"chat_id": chat, "text": text}, timeout=10)
    except: pass

# ---------------------------------------------------------------------------
# IMAGE
# ---------------------------------------------------------------------------
def generate_image_url(prompt):
    s = quote_plus(prompt)
    seed = random.randint(0, 99999)
    return f"https://image.pollinations.ai/prompt/{s}?nologo=true&seed={seed}"

def ensure_valid_image(url):
    if not url: return generate_image_url("abstract wallpaper")
    try:
        if requests.head(url, timeout=5).status_code == 200: return url
    except: pass
    return generate_image_url("abstract wallpaper") # Fallback

# ---------------------------------------------------------------------------
# CONTENT
# ---------------------------------------------------------------------------
def crawl_feeds(topic):
    urls = get_feed_urls(topic)
    full_text = ""
    source_link = None
    
    for url in urls:
        try:
            feed = feedparser.parse(url)
            for entry in getattr(feed, 'entries', [])[:10]:
                link = getattr(entry, 'link', '')
                if not link: continue
                if not source_link: source_link = link
                
                text = ""
                try:
                    # Basic extraction
                    if trafilatura: text = trafilatura.extract(trafilatura.fetch_url(link))
                except: pass
                
                if not text: text = getattr(entry, 'summary', '')
                
                if len(text) > 100:
                    full_text += f"\nSOURCE: {getattr(entry,'title','')}\n{text[:2000]}\n"
            if len(full_text) > 2000: break
        except: continue
        
    return full_text, source_link

def generate_blog_content(client, topic, raw_text):
    sys_prompt = "You are a professional blog editor. Write a very detailed blog post."
    user_prompt = (
        f"TOPIC: {topic}\nSOURCE:\n{raw_text[:45000]}\n\n"
        "INSTRUCTIONS:\n"
        "1. Title: 'English — Korean' format.\n"
        "2. Content: Intro -> Deep Dive -> Conclusion. 2000+ words.\n"
        "3. Placeholders: [IMAGE_1], [IMAGE_2], [AD].\n"
        "4. JSON at end: {\"products\":[\"item1\"...], \"keywords\":[\"tag1\"...], \"title_en\":\"...\", \"title_ko\":\"...\"}"
    )
    
    resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"system","content":sys_prompt}, {"role":"user","content":user_prompt}])
    en_text = resp.choices[0].message.content
    
    meta = {}
    try:
        m = re.search(r"```json\s*(\{.*?\})\s*```", en_text, flags=re.S)
        if m:
            meta = json.loads(m.group(1))
            en_text = en_text.replace(m.group(0), "")
    except: pass
    
    ko_prompt = f"Translate to Korean (Power Blogger Tone, ~해요): \n{en_text[:15000]}"
    resp_ko = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":ko_prompt}])
    ko_text = resp_ko.choices[0].message.content
    
    return en_text, ko_text, meta

# ---------------------------------------------------------------------------
# PROCESSING
# ---------------------------------------------------------------------------
def inject_elements(html, topic, meta, source_url):
    # Images
    for i in range(1, 3):
        if f"[IMAGE_{i}]" in html:
            kw = meta.get("keywords", [topic])[i-1] if meta.get("keywords") else topic
            img = ensure_valid_image(generate_image_url(f"{kw} aesthetic"))
            block = f"<div style='margin:30px 0;text-align:center;'><a href='{source_url}' target='_blank'><img src='{img}' style='width:100%;border-radius:10px;'></a></div>"
            html = html.replace(f"[IMAGE_{i}]", block)
            
    # Products
    prods = meta.get("products", [])
    if not prods and topic == "self_improvement": prods = ["Yoga Mat", "Journal"]
    
    if prods:
        p_html = "<div style='margin-top:40px;padding:20px;border:1px solid #eee;background:#fdfdfd;'><h3>🛍️ Recommended</h3>"
        for p in prods[:5]:
            img = ensure_valid_image(generate_image_url(f"{p} product"))
            safe_p = quote_plus(p)
            p_html += f"""
            <div style='display:flex;gap:15px;margin-bottom:15px;align-items:center;'>
                <img src='{img}' style='width:60px;height:60px;border-radius:5px;'>
                <div>
                    <b>{p}</b><br>
                    <a href='https://www.coupang.com/np/search?q={safe_p}' target='_blank' style='color:red;'>Coupang</a> | 
                    <a href='https://www.amazon.com/s?k={safe_p}' target='_blank' style='color:orange;'>Amazon</a>
                </div>
            </div>"""
        p_html += "</div>"
        html += p_html
        
    return html.replace("[AD]", AD_PLACEHOLDER)

# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------
def main():
    print("!!! V9.7 START !!!")
    logs = []
    success = False
    
    try:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key: raise Exception("No API Key")
        client = openai.OpenAI(api_key=api_key)
        
        topic = today_topic()
        logs.append(f"Topic: {topic}")
        
        raw, src_link = crawl_feeds(topic)
        if not src_link: src_link = "https://news.google.com"
        if len(raw) < 200: raw = f"News about {topic}"
        
        en, ko, meta = generate_blog_content(client, topic, raw)
        
        title = f"{meta.get('title_en', 'News')} — {meta.get('title_ko', '뉴스')}"
        title = clean_title(title)
        
        html = f"""
        <div style='font-family:sans-serif;line-height:1.8;'>
            {en}
            <hr style='margin:40px 0;'>
            <div style='background:#f9f9f9;padding:20px;border-radius:10px;'>{ko}</div>
        </div>
        """
        
        html = inject_elements(html, topic, meta, src_link)
        
        # Hero
        hero_url = ensure_valid_image(generate_image_url(f"{topic} wallpaper"))
        html = f"<div style='margin-bottom:30px;'><a href='{src_link}' target='_blank'><img src='{hero_url}' style='width:100%;border-radius:15px;'></a></div>" + html
        
        slug = slugify(title)[:50]
        os.makedirs("out", exist_ok=True)
        with open(f"out/{slug}.html", "w", encoding="utf-8") as f: f.write(html)
        
        # Publish
        if os.getenv("APPLY") == "true":
            from publishers.wordpress_rest import publish as wp_publish
            wp_site = os.getenv("WP_SITE_URL")
            wp_user = os.getenv("WP_USERNAME")
            wp_pass = os.getenv("WP_APP_PASSWORD")
            
            if wp_site:
                # Past date to fix Ghost Posts
                past = (datetime.utcnow() - timedelta(minutes=60)).isoformat()
                res = wp_publish(wp_site, wp_user, wp_pass, title, html, hero_image_url=hero_url, slug=slug, categories=[1], date_gmt=past, status='publish')
                logs.append(f"WP: {res.get('link')}")
            
            bid = os.getenv("BLOGGER_BLOG_ID")
            if bid:
                from publishers.blogger_v3 import publish as bl_publish
                bres = bl_publish(bid, title, html, is_draft=False, labels=[topic])
                logs.append(f"Blog: {bres.get('url')}")
                
        success = True
        
    except Exception as e:
        logs.append(f"Error: {traceback.format_exc()}")
        
    finally:
        notify_telegram(f"[{'SUCCESS' if success else 'FAIL'}] Deploy", "\n".join(logs[-10:]), success)
        sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
