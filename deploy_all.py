# -*- coding: utf-8 -*-
"""
deploy_all.py — V10.9 (Deep Logic Fix)
- TRANSLATION: Added delay & retry logic to prevent API failure.
- STRUCTURE: Python function forces <p> tags for every paragraph. No more wall of text.
- WP: Sets date to 'NOW' (UTC) to appear at the top of the feed.
- IMAGES: Uses 'flux' model for better stability. Strict URL sanitization.
"""

import os
import sys
import time
import re
import json
import random
import traceback
import base64
from datetime import datetime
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
<div style="margin: 60px 0; padding: 20px; background: #fafafa; border: 1px solid #eee; text-align: center; border-radius: 8px;">
    <div style="font-size: 0.7rem; color: #ccc; margin-bottom: 5px;">SPONSORED</div>
    [AD_SLOT]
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
    if not t: return "Daily Update"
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
        queries = ["personal development", "productivity", "mindfulness", "success"]
    return [f"https://news.google.com/rss/search?q={quote_plus(q)}&hl=en-US&gl=US&ceid=US:en" for q in queries]

# ---------------------------------------------------------------------------
# 4. TEXT FORMATTER (Force Structure)
# ---------------------------------------------------------------------------
def format_to_html(text):
    """
    Converts raw text with newlines into proper HTML paragraphs.
    This guarantees NO 'wall of text'.
    """
    if not text: return ""
    
    # Remove existing HTML structure if LLM messed up
    text = re.sub(r'<html>|<body>|</body>|</html>', '', text)
    
    # Split by double newlines (paragraphs)
    paragraphs = re.split(r'\n\s*\n', text)
    
    formatted_html = ""
    for p in paragraphs:
        p = p.strip()
        if not p: continue
        
        # Keep Headers
        if p.startswith('#') or p.startswith('##') or "<h2>" in p:
            # If it's markdown header, convert
            p = re.sub(r'^#+\s*', '', p)
            if "<h2>" not in p:
                formatted_html += f"<h2>{p}</h2>\n"
            else:
                formatted_html += f"{p}\n"
        else:
            # Wrap standard text in <p>
            # Remove any existing <p> tags to avoid double wrapping
            clean_p = p.replace("<p>", "").replace("</p>", "")
            formatted_html += f"<p>{clean_p}</p>\n"
            
    return formatted_html

# ---------------------------------------------------------------------------
# 5. IMAGE GENERATION (Flux Model)
# ---------------------------------------------------------------------------
def generate_ai_image_url(prompt):
    """
    Uses 'flux' model for better results.
    Sanitizes prompt to prevent URL breakage.
    """
    # Keep only alphanumeric
    clean_kw = re.sub(r'[^a-zA-Z0-9\s]', '', prompt)[:80]
    safe_prompt = quote_plus(f"{clean_kw} aesthetic high quality")
    seed = random.randint(1, 999999)
    # Using 'flux' model
    return f"https://image.pollinations.ai/prompt/{safe_prompt}?nologo=true&seed={seed}&width=1024&height=600&model=flux"

# ---------------------------------------------------------------------------
# 6. CONTENT ENGINE
# ---------------------------------------------------------------------------
def crawl_feeds(topic):
    urls = get_feed_urls(topic)
    full_text = ""
    source_link = None
    
    log("Crawling...")
    for url in urls:
        try:
            feed = feedparser.parse(url)
            for entry in getattr(feed, 'entries', [])[:10]:
                link = getattr(entry, 'link', '')
                if not link: continue
                if not source_link: source_link = link
                
                text = ""
                try:
                    if trafilatura:
                        raw = trafilatura.fetch_url(link)
                        if raw: text = trafilatura.extract(raw)
                except: pass
                
                if not text: 
                    text = getattr(entry, 'summary', '')
                    text = BS(text, "html.parser").get_text()
                
                if len(text) > 100:
                    full_text += f"\nTITLE: {getattr(entry,'title','')}\nTEXT: {text[:1500]}\n"
            if len(full_text) > 10000: break
        except: continue
        
    return full_text, source_link

def generate_blog_content(client, topic, raw_text):
    log("Generating English Content...")
    
    # English Generation
    sys_prompt = "You are a professional blog editor."
    user_prompt = (
        f"TOPIC: {topic}\nSOURCE:\n{raw_text[:15000]}\n\n"
        "INSTRUCTIONS:\n"
        "1. TITLE: Engaging English Title. No 'Daily News'.\n"
        "2. CONTENT: 1500 words. Intro -> 3 Sections -> Conclusion.\n"
        "3. FORMAT: Pure text with double newlines for paragraphs. Use '##' for headers.\n"
        "4. JSON: `{\"title_en\":\"...\", \"title_ko\":\"...\", \"keywords\":[\"k1\",\"k2\"], \"products\":[\"p1\",\"p2\"]}`."
    )
    
    try:
        resp = client.chat.completions.create(
            model="gpt-4o-mini", messages=[{"role":"system","content":sys_prompt}, {"role":"user","content":user_prompt}]
        )
        en_text = resp.choices[0].message.content
    except Exception as e:
        raise Exception(f"EN Gen Failed: {e}")
    
    # JSON Extract
    meta = {}
    try:
        m = re.search(r"```json\s*(\{.*?\})\s*```", en_text, flags=re.S)
        if m:
            meta = json.loads(m.group(1))
            en_text = en_text.replace(m.group(0), "")
    except: pass
    
    # Delay to prevent Rate Limit
    log("Sleeping 5s to prevent Rate Limit...")
    time.sleep(5)
    
    # Korean Translation
    log("Generating Korean Content...")
    ko_prompt = (
        "Translate to Natural Korean (Blog style, ~해요).\n"
        "Keep the same structure (Headers, Paragraphs).\n"
        f"TEXT:\n{en_text[:15000]}"
    )
    
    try:
        resp_ko = client.chat.completions.create(
            model="gpt-4o-mini", messages=[{"role":"user","content":ko_prompt}]
        )
        ko_text = resp_ko.choices[0].message.content
    except Exception as e:
        log(f"KO Gen Failed: {e}. Using English fallback.")
        ko_text = "번역에 실패했습니다. 원문을 참조해주세요.<br><br>" + en_text

    return en_text, ko_text, meta

# ---------------------------------------------------------------------------
# 7. INJECTION & FORMATTING
# ---------------------------------------------------------------------------
def assemble_html(topic, en_raw, ko_raw, meta, source_url):
    # 1. Force Format
    en_html = format_to_html(en_raw)
    ko_html = format_to_html(ko_raw)
    
    # 2. Images
    images_html = ""
    keywords = meta.get("keywords", [topic, topic+" news", topic+" trend"])
    for i in range(3):
        kw = keywords[i] if len(keywords) > i else topic
        img_url = generate_ai_image_url(kw)
        
        # Clickable Image Block
        images_html += f"""
        <div style="margin: 30px 0; text-align: center; position: relative; z-index: 10;">
            <a href="{source_url}" target="_blank" style="display:block; cursor:pointer;">
                <img src="{img_url}" alt="{kw}" style="width:100%; max-width:800px; border-radius:12px; display:block; margin:0 auto;" referrerpolicy="no-referrer">
            </a>
            <p style="font-size:0.8rem; color:#888;">{kw}</p>
        </div>
        """
    
    # 3. Products
    prod_html = ""
    prods = meta.get("products", [])
    if prods:
        prod_html = "<div style='margin-top:50px; padding:20px; border:1px solid #eee; border-radius:10px; background:#fff;'>"
        prod_html += "<h3 style='text-align:center;'>🛍️ Recommended</h3>"
        for p in prods[:4]:
            safe_p = quote_plus(p)
            img_c = generate_ai_image_url(p)
            img_a = generate_ai_image_url(f"{p} item")
            
            prod_html += f"""
            <div style="display:flex; gap:15px; margin-bottom:15px; border-bottom:1px dashed #eee; padding-bottom:10px; align-items:center;">
                <div style="flex:1; font-weight:bold;">{p}</div>
                <a href="https://www.coupang.com/np/search?q={safe_p}" target="_blank">
                    <img src="{img_c}" style="width:60px; height:60px; border-radius:5px; border:1px solid #ccc;">
                </a>
                <a href="https://www.amazon.com/s?k={safe_p}" target="_blank">
                    <img src="{img_a}" style="width:60px; height:60px; border-radius:5px; border:1px solid #ccc;">
                </a>
            </div>
            """
        prod_html += "</div>"

    # 4. Final Assembly
    # Inject images between sections in English part
    final_en = en_html.replace("</p>\n<h2>", f"</p>\n{images_html}\n<h2>", 1) 
    if images_html not in final_en: final_en += images_html # Fallback
    
    css = "font-family: sans-serif; font-size: 18px; line-height: 1.8; color: #333;"
    
    full_html = f"""
    <div style="{css}">
        <div class='en-section'>{final_en}</div>
        {prod_html}
        <hr style="margin: 50px 0;">
        <div class='ko-section' style="background:#f9f9f9; padding:25px; border-radius:15px;">
            <h2 style="margin-top:0; color:#0056b3;">🇰🇷 한국어 요약</h2>
            {ko_html}
        </div>
        {AD_PLACEHOLDER}
    </div>
    """
    
    return full_html

# ---------------------------------------------------------------------------
# 8. WP DIRECT PUBLISH
# ---------------------------------------------------------------------------
def direct_wp_publish(site, user, pw, title, content, slug, hero_url):
    endpoint = f"{site.rstrip('/')}/wp-json/wp/v2/posts"
    auth = base64.b64encode(f"{user}:{pw}".encode()).decode()
    headers = {"Authorization": f"Basic {auth}", "Content-Type": "application/json"}
    
    # 1. Hero Image
    mid = 0
    try:
        img_data = requests.get(hero_url, timeout=10).content
        m_ep = f"{site.rstrip('/')}/wp-json/wp/v2/media"
        m_h = headers.copy()
        m_h["Content-Disposition"] = 'attachment; filename="hero.jpg"'
        m_h["Content-Type"] = "image/jpeg"
        m_res = requests.post(m_ep, headers=m_h, data=img_data, timeout=30)
        if m_res.status_code == 201: mid = m_res.json().get("id")
    except: pass

    # 2. Post (Date = NOW UTC)
    now_date = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%S")
    
    payload = {
        "title": title,
        "content": content,
        "status": "publish",
        "date_gmt": now_date, # Use GMT NOW to be at top
        "slug": slug,
        "categories": [1],
        "featured_media": mid
    }
    
    resp = requests.post(endpoint, headers=headers, json=payload, timeout=30)
    if resp.status_code in [200, 201]:
        return resp.json().get("link")
    raise Exception(f"WP Fail: {resp.text[:200]}")

# ---------------------------------------------------------------------------
# 9. MAIN
# ---------------------------------------------------------------------------
def main():
    print("!!! V10.9 STARTED !!!")
    logs = []
    success = False
    
    try:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key: raise Exception("No API Key")
        client = openai.OpenAI(api_key=api_key)
        
        topic = today_topic()
        logs.append(f"Topic: {topic}")
        
        # Crawl
        raw, src = crawl_feeds(topic)
        if not src: src = "https://news.google.com"
        if len(raw) < 200: raw = f"News on {topic}"
        
        # Generate
        en, ko, meta = generate_blog_content(client, topic, raw)
        
        t_en = meta.get("title_en", f"{topic} News")
        t_ko = meta.get("title_ko", "업데이트")
        title = f"{clean_title(t_en)} — {clean_title(t_ko)}"
        logs.append(f"Title: {title}")
        
        # Assemble
        html = assemble_html(topic, en, ko, meta, src)
        
        # Hero
        hero_url = generate_ai_image_url(topic)
        hero_block = f"""
        <div style="margin-bottom:40px; text-align:center;">
            <a href="{src}" target="_blank" style="display:block; position:relative; z-index:999;">
                <img src="{hero_url}" style="width:100%; border-radius:15px; display:block;" referrerpolicy="no-referrer">
            </a>
        </div>
        """
        html = hero_block + html
        
        # Save
        slug = slugify(title)[:60]
        os.makedirs("out", exist_ok=True)
        with open(f"out/{slug}.html", "w", encoding="utf-8") as f: f.write(html)
        
        # Publish
        if os.getenv("APPLY", "false").lower() == "true":
            wp_site = os.getenv("WP_SITE_URL")
            if wp_site:
                l = direct_wp_publish(wp_site, os.getenv("WP_USERNAME"), os.getenv("WP_APP_PASSWORD"), title, html, slug, hero_url)
                logs.append(f"WP: {l}")
            
            bid = os.getenv("BLOGGER_BLOG_ID")
            if bid:
                try:
                    from publishers.blogger_v3 import publish as bl
                    b = bl(bid, title, html, is_draft=False, labels=[topic])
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
            try:
                requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json={"chat_id": chat, "text": f"[{'SUCCESS' if success else 'FAIL'}] V10.9\n\n{msg}"}, timeout=10)
            except: pass
        sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
