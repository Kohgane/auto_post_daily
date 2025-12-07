# -*- coding: utf-8 -*-
"""
deploy_all.py — V10.8 (Hard-Code Fix Edition)
- CONTENT: Python explicitly replaces newlines with <br> tags. No more text walls.
- WP: Nuclear option -> Updates post date to 3 days ago immediately after publishing.
- IMAGES: Prompts sanitized to a-z only. Added no-referrer policy.
- LINKS: Forced CSS pointer-events to ensure clickability.
- TOKEN: Optimized context length to prevent 429 errors.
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

MAX_FEED_ENTRIES = 40 # Reduced to save processing time
AD_PLACEHOLDER = """
<div style="margin: 50px 0; padding: 15px; background: #f8f9fa; border: 1px solid #e9ecef; text-align: center; border-radius: 8px;">
    <p style="font-size: 0.75rem; color: #adb5bd; margin: 0 0 5px 0;">SPONSORED</p>
    [AD_SLOT]
</div>
"""

# ---------------------------------------------------------------------------
# 3. UTILITIES
# ---------------------------------------------------------------------------
def log(msg):
    try: print(f"[DBG] {msg}")
    except: pass

def clean_title(t):
    if not t: return ""
    # Remove generic prefixes
    t = re.sub(r'^(Title:|Subject:|Breaking:|Daily|Update:)\s*', '', t, flags=re.I)
    t = re.sub(r'^[#\s]+', '', t)
    return t.split("\n")[0].strip('"\' ')

def today_topic():
    offset = int(os.getenv("ROTATION_OFFSET") or "0")
    idx = int((time.time() + offset * 86400) / 86400) % len(TOPICS)
    t = TOPICS[idx]
    log(f"Topic: {t}")
    return t

def get_feed_urls(topic):
    queries = [f"{topic} trends", f"{topic} news"]
    if topic == "self_improvement":
        queries = ["personal growth", "productivity habits", "success mindset"]
    
    return [f"https://news.google.com/rss/search?q={quote_plus(q)}&hl=en-US&gl=US&ceid=US:en" for q in queries]

# ---------------------------------------------------------------------------
# 4. IMAGE GENERATION (Sanitized & Forced)
# ---------------------------------------------------------------------------
def generate_ai_image_url(prompt):
    """
    Generates Pollinations URL.
    Sanitizes prompt to ONLY allow letters to prevent URL breakage.
    """
    # Remove everything except letters and spaces
    clean = re.sub(r'[^a-zA-Z\s]', '', prompt).strip()
    # Limit to 5 words for URL stability
    short_prompt = " ".join(clean.split()[:5])
    
    seed = random.randint(1, 999999)
    safe_prompt = quote_plus(f"{short_prompt} high quality aesthetic")
    
    # Simple URL structure
    return f"https://image.pollinations.ai/prompt/{safe_prompt}?nologo=true&seed={seed}&width=1024&height=600"

# ---------------------------------------------------------------------------
# 5. CONTENT GENERATION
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
                    full_text += f"\nTITLE: {getattr(entry,'title','')}\nTEXT: {text[:1000]}\n" # Reduced length
            if len(full_text) > 10000: break # STRICT limit for tokens
        except: continue
        
    return full_text, source_link

def format_text_to_html(text):
    """
    FORCE converts newlines to HTML breaks.
    LLMs are bad at formatting; Python is good.
    """
    if not text: return ""
    # 1. Normalize line breaks
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    # 2. Split by double newlines (paragraphs)
    paragraphs = text.split('\n\n')
    
    html_parts = []
    for p in paragraphs:
        clean_p = p.strip()
        if not clean_p: continue
        
        # If it looks like a header (short, no punctuation at end)
        if len(clean_p) < 60 and not clean_p.endswith(('.', '!', '?')) and ":" not in clean_p:
             html_parts.append(f"<h2>{clean_p}</h2>")
        else:
             html_parts.append(f"<p>{clean_p}</p>")
             
    return "".join(html_parts)

def generate_blog_content(client, topic, raw_text):
    log("Generating LLM Content...")
    
    # 1. English
    sys_prompt = "You are a blog editor."
    user_prompt = (
        f"TOPIC: {topic}\nSOURCE (Summarized):\n{raw_text[:15000]}\n\n"
        "INSTRUCTIONS:\n"
        "1. **TITLE**: Specific, catchy (English — Korean).\n"
        "2. **CONTENT**: Write a blog post (Intro, 3 Sections, Conclusion).\n"
        "3. **MARKERS**: Put `\n\n` between every paragraph. DO NOT USE HTML tags yet.\n"
        "4. **PLACEHOLDERS**: [IMAGE_1], [IMAGE_2], [IMAGE_3].\n"
        "5. **JSON**: End with `{\"title_en\":\"...\", \"title_ko\":\"...\", \"keywords\":[\"k1\",\"k2\"], \"products\":[\"p1\",\"p2\"]}`."
    )
    
    try:
        resp = client.chat.completions.create(
            model="gpt-4o-mini", messages=[{"role":"system","content":sys_prompt}, {"role":"user","content":user_prompt}]
        )
        en_text = resp.choices[0].message.content
    except Exception as e:
        log(f"LLM Error: {e}")
        return "<p>Content Generation Failed.</p>", "<p>생성 실패.</p>", {}
    
    # Extract JSON
    meta = {}
    try:
        m = re.search(r"```json\s*(\{.*?\})\s*```", en_text, flags=re.S)
        if m:
            meta = json.loads(m.group(1))
            en_text = en_text.replace(m.group(0), "")
    except: pass
    
    # 2. Korean
    ko_prompt = (
        "Translate to **Natural Korean** (~해요 tone).\n"
        "Keep `\n\n` for paragraph breaks.\n"
        f"TEXT:\n{en_text[:10000]}"
    )
    try:
        resp_ko = client.chat.completions.create(
            model="gpt-4o-mini", messages=[{"role":"user","content":ko_prompt}]
        )
        ko_text = resp_ko.choices[0].message.content
    except:
        ko_text = "번역 실패."
    
    # FORCE FORMATTING
    en_html = format_text_to_html(en_text)
    ko_html = format_text_to_html(ko_text)
    
    return en_html, ko_html, meta

# ---------------------------------------------------------------------------
# 6. INJECTION & LAYOUT
# ---------------------------------------------------------------------------
def inject_visuals(html, topic, meta, source_url):
    # 1. Images (Safe Prompts)
    for i in range(1, 4):
        if f"[IMAGE_{i}]" in html:
            kw = meta.get("keywords", [topic])[i-1] if meta.get("keywords") else topic
            img_src = generate_ai_image_url(kw)
            
            # Clickable Block
            block = f"""
            <div style="margin: 40px 0; text-align: center; position:relative; z-index:10;">
                <a href="{source_url}" target="_blank" style="display:block; cursor:pointer; text-decoration:none;">
                    <img src="{img_src}" alt="{kw}" width="100%" referrerpolicy="no-referrer" style="width:100%; max-width:800px; border-radius:12px; display:block; margin:0 auto; box-shadow:0 4px 10px rgba(0,0,0,0.1);">
                </a>
            </div>
            """
            html = html.replace(f"[IMAGE_{i}]", block)
            
    # 2. Products
    prods = meta.get("products", [])
    if not prods: prods = [f"{topic} Item", "Best Seller"]
    
    if prods:
        p_html = """
        <div style="margin-top:60px; padding:25px; background:#fff; border:1px solid #eee; border-radius:12px;">
            <h3 style="text-align:center; margin-bottom:20px; color:#333;">🛍️ Recommended</h3>
        """
        for p in prods[:5]:
            safe_p = quote_plus(p)
            img_c = generate_ai_image_url(f"{p} product")
            img_a = generate_ai_image_url(f"{p} lifestyle")
            
            link_c = f"https://www.coupang.com/np/search?q={safe_p}"
            link_a = f"https://www.amazon.com/s?k={safe_p}"
            
            row = f"""
            <div style="display:flex; flex-wrap:wrap; gap:15px; margin-bottom:20px; padding-bottom:15px; border-bottom:1px dashed #eee; align-items:center;">
                <div style="flex:1; min-width:200px; font-weight:bold;">{p}</div>
                <div style="display:flex; gap:10px;">
                    <a href="{link_c}" target="_blank" style="text-decoration:none; display:block;">
                        <img src="{img_c}" referrerpolicy="no-referrer" style="width:70px; height:70px; object-fit:cover; border-radius:8px; border:1px solid #ddd;">
                        <div style="color:#d11; font-size:0.7em; text-align:center; font-weight:bold;">Coupang</div>
                    </a>
                    <a href="{link_a}" target="_blank" style="text-decoration:none; display:block;">
                        <img src="{img_a}" referrerpolicy="no-referrer" style="width:70px; height:70px; object-fit:cover; border-radius:8px; border:1px solid #ddd;">
                        <div style="color:#f90; font-size:0.7em; text-align:center; font-weight:bold;">Amazon</div>
                    </a>
                </div>
            </div>
            """
            p_html += row
        p_html += "</div>"
        html += p_html
        
    return html.replace("[AD]", AD_PLACEHOLDER)

# ---------------------------------------------------------------------------
# 7. DIRECT WP PUBLISH (Nuclear Fix)
# ---------------------------------------------------------------------------
def direct_wp_publish(site, user, pw, title, content, slug, hero_url):
    endpoint = f"{site.rstrip('/')}/wp-json/wp/v2/posts"
    auth = base64.b64encode(f"{user}:{pw}".encode()).decode()
    headers = {"Authorization": f"Basic {auth}", "Content-Type": "application/json"}
    
    # 1. Upload Hero (Optional)
    media_id = 0
    try:
        img_data = requests.get(hero_url, timeout=10).content
        media_ep = f"{site.rstrip('/')}/wp-json/wp/v2/media"
        m_headers = headers.copy()
        m_headers["Content-Disposition"] = f'attachment; filename="hero_{int(time.time())}.jpg"'
        m_headers["Content-Type"] = "image/jpeg"
        m_res = requests.post(media_ep, headers=m_headers, data=img_data, timeout=30)
        if m_res.status_code == 201: media_id = m_res.json().get("id")
    except: pass
    
    # 2. CREATE POST
    # Initial status: Publish
    # Date: NOW
    now_date = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%S")
    
    payload = {
        "title": title,
        "content": content,
        "status": "publish",
        "date_gmt": now_date, 
        "slug": slug,
        "categories": [1],
        "featured_media": media_id
    }
    
    log("Creating WP Post...")
    resp = requests.post(endpoint, headers=headers, json=payload, timeout=30)
    
    if resp.status_code not in [200, 201]:
        raise Exception(f"WP Create Failed: {resp.text[:200]}")
    
    post_data = resp.json()
    post_id = post_data.get("id")
    post_link = post_data.get("link")
    
    # 3. NUCLEAR UPDATE (Force Date to -3 Days)
    # This guarantees it's seen as a "Past Post" and appears in lists.
    log(f"Forcing Post {post_id} date to past...")
    past_date = (datetime.utcnow() - timedelta(days=3)).strftime("%Y-%m-%dT%H:%M:%S")
    
    update_url = f"{endpoint}/{post_id}"
    update_payload = {
        "date": past_date,
        "date_gmt": past_date,
        "status": "publish"
    }
    requests.post(update_url, headers=headers, json=update_payload, timeout=10)
    
    return post_link

# ---------------------------------------------------------------------------
# 8. MAIN
# ---------------------------------------------------------------------------
def main():
    print("!!! V10.8 STARTED !!!")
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
        
        t_en = meta.get("title_en", f"{topic} News")
        t_ko = meta.get("title_ko", "뉴스")
        final_title = f"{clean_title(t_en)} — {clean_title(t_ko)}"
        logs.append(f"Title: {final_title}")
        
        # Assemble
        # Force styles for readability
        css = "font-family: sans-serif; font-size: 18px; line-height: 1.8; color: #222;"
        
        full_html = f"""
        <div style="{css}">
            <div class='en-section'>{en}</div>
            <hr style="margin: 60px 0; border: 0; border-top: 1px solid #ddd;">
            <div class='ko-section' style="background: #f8fbff; padding: 25px; border-radius: 12px; border: 1px solid #eef;">
                <h2 style="margin-top:0; color:#0056b3;">🇰🇷 핵심 요약</h2>
                {ko}
            </div>
        </div>
        """
        
        full_html = inject_visuals(full_html, topic, meta, src)
        
        # Hero Image
        hero_kw = meta.get("keywords", [topic])[0] if meta.get("keywords") else topic
        hero_url = generate_ai_image_url(hero_kw)
        
        # Clickable Hero
        hero_block = f"""
        <div style="margin-bottom:50px; text-align:center; position:relative; z-index:999;">
            <a href="{src}" target="_blank" style="display:block; cursor:pointer;">
                <img src="{hero_url}" width="100%" referrerpolicy="no-referrer" style="width:100%; border-radius:15px; display:block; box-shadow:0 8px 25px rgba(0,0,0,0.1);">
            </a>
        </div>
        """
        full_html = hero_block + full_html
        
        # Save
        slug = slugify(final_title)[:60]
        os.makedirs("out", exist_ok=True)
        with open(f"out/{slug}.html", "w", encoding="utf-8") as f: f.write(full_html)
        logs.append(f"Saved: out/{slug}.html")
        
        # Publish
        if os.getenv("APPLY", "false").lower() == "true":
            # WP
            wp_site = os.getenv("WP_SITE_URL")
            wp_user = os.getenv("WP_USERNAME")
            wp_pass = os.getenv("WP_APP_PASSWORD")
            
            if wp_site:
                try:
                    link = direct_wp_publish(wp_site, wp_user, wp_pass, final_title, full_html, slug, hero_url)
                    logs.append(f"WP: {link}")
                except Exception as e:
                    logs.append(f"WP Err: {e}")
            
            # Blogger
            bid = os.getenv("BLOGGER_BLOG_ID")
            if bid:
                try:
                    from publishers.blogger_v3 import publish as bl_publish
                    bres = bl_publish(bid, final_title, full_html, is_draft=False, labels=[topic])
                    logs.append(f"Blog: {bres.get('url')}")
                except Exception as e: logs.append(f"Blog Err: {e}")
            success = True
        else:
            logs.append("Dry-Run.")
            success = True
            
    except Exception as e:
        logs.append(f"Error: {traceback.format_exc()}")
        success = False
        
    finally:
        # Notify
        token = os.getenv("TELEGRAM_BOT_TOKEN")
        chat = os.getenv("TELEGRAM_CHAT_ID")
        if token and chat:
            msg = "\n".join(logs[-10:])
            icon = "✅" if success else "❌"
            try:
                requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json={"chat_id": chat, "text": f"{icon} Deploy V10.8\n\n{msg}"}, timeout=10)
            except: pass
        sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
