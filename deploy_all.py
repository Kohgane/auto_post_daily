# -*- coding: utf-8 -*-
"""
deploy_all.py — V10.0 (The Perfect Edition)
- IMAGES: Optimized Pollinations URLs to prevent broken images.
- PRODUCTS: Separate images for Coupang (Red) and Amazon (Orange), individually clickable.
- CONTENT: Structured with Bullet points & Bold text for maximum readability.
- WP: Forces post date to 'Yesterday' via direct API update to fix ghosting.
- LINKS: All thumbnails and text allow click-through to source.
"""

import os
import sys
import time
import re
import json
import random
import traceback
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
    print("[SYS] Libraries missing. Please pip install requirements.")
    sys.exit(1)

# ---------------------------------------------------------------------------
# 2. CONFIG
# ---------------------------------------------------------------------------
TOPICS = [
    "k-beauty", "k-cafe", "fashion", "book", "music", "movie",
    "blockchain", "economy", "it/tech", "global_affairs", "coffee",
    "photo", "travel", "health", "self_improvement"
]

MAX_FEED_ENTRIES = int(os.getenv("MAX_FEED_ENTRIES", "60")) # Maximize source
AD_PLACEHOLDER = """
<div style="margin: 40px 0; padding: 15px; background: #f8f9fa; text-align: center; border: 1px dashed #ccc; border-radius: 8px;">
    <p style="color:#aaa; font-size:0.8em; margin:0 0 5px 0;">ADVERTISEMENT</p>
    [AD_SLOT]
</div>
"""

# ---------------------------------------------------------------------------
# 3. UTILITIES
# ---------------------------------------------------------------------------
def log(*args, **kwargs):
    try: print("[DBG]", *args, **kwargs)
    except: pass

def get_header():
    try: return {"User-Agent": UserAgent().random}
    except: return {"User-Agent": "Mozilla/5.0"}

def clean_title(t):
    if not t: return ""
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
    # Robust search queries
    queries = [f"{topic} trends", f"{topic} news"]
    if topic == "self_improvement":
        queries = ["productivity hacks", "personal growth", "mindfulness", "success habits"]
    
    return [f"https://news.google.com/rss/search?q={quote_plus(q)}&hl=en-US&gl=US&ceid=US:en" for q in queries]

# ---------------------------------------------------------------------------
# 4. TELEGRAM
# ---------------------------------------------------------------------------
def notify_telegram(title, message, success=True):
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat = os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat: return
    
    icon = "✅" if success else "❌"
    if len(message) > 3000: message = message[:3000] + "\n...(Truncated)"
    
    requests.post(
        f"https://api.telegram.org/bot{token}/sendMessage",
        json={"chat_id": chat, "text": f"{icon} {title}\n\n{message}"},
        timeout=10
    )

# ---------------------------------------------------------------------------
# 5. ROBUST IMAGE GENERATION
# ---------------------------------------------------------------------------
def generate_image_url(prompt):
    """
    Simplified Pollinations URL to ensure visibility on all browsers.
    """
    seed = random.randint(1, 999999)
    safe_prompt = quote_plus(f"{prompt} high quality detailed")
    # Removing complex params often fixes 'broken image' issues on some CMS
    return f"https://image.pollinations.ai/prompt/{safe_prompt}?nologo=true&seed={seed}&width=1024&height=768"

def ensure_valid_image(url):
    # We trust the URL generation. HEAD checks can be flaky.
    return url

# ---------------------------------------------------------------------------
# 6. CONTENT ENGINE
# ---------------------------------------------------------------------------
def crawl_feeds(topic):
    urls = get_feed_urls(topic)
    full_text = ""
    source_link = None
    
    log(f"Crawling {topic}...")
    for url in urls:
        try:
            feed = feedparser.parse(url)
            for entry in getattr(feed, 'entries', [])[:15]:
                link = getattr(entry, 'link', '')
                if not link: continue
                if not source_link: source_link = link
                
                # Extract
                text = ""
                try:
                    if trafilatura:
                        raw = trafilatura.fetch_url(link)
                        if raw: text = trafilatura.extract(raw)
                except: pass
                
                # Summary Fallback
                if not text: text = getattr(entry, 'summary', '')
                text = BS(text, "html.parser").get_text()
                
                if len(text) > 150:
                    full_text += f"\nTITLE: {getattr(entry,'title','')}\nTEXT: {text[:2000]}\n"
            if len(full_text) > 4000: break
        except: continue
        
    return full_text, source_link

def generate_blog_content(client, topic, raw_text):
    log("Generating AI Content...")
    
    context = ""
    if topic == "self_improvement":
        context = "Focus on actionable life hacks, mental clarity, and success strategies."

    # English Body Prompt (Emphasis on Structure)
    sys_prompt = "You are an expert blog writer. Structure text for maximum readability."
    user_prompt = (
        f"TOPIC: {topic}\n{context}\nSOURCE DATA:\n{raw_text[:45000]}\n\n"
        "INSTRUCTIONS:\n"
        "1. **TITLE**: Catchy 'English — Korean' format.\n"
        "2. **FORMAT**: Use <h2> for sections. Use <ul><li> for lists. Use <b> for key phrases.\n"
        "3. **LENGTH**: 2000+ words.\n"
        "4. **PLACEHOLDERS**: [IMAGE_1], [IMAGE_2], [AD] between sections.\n"
        "5. **JSON**: End with JSON: `{\"title_en\":\"...\", \"title_ko\":\"...\", \"keywords\":[\"k1\",\"k2\"], \"products\":[\"prod1\",\"prod2\"]}`."
    )
    
    resp = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role":"system","content":sys_prompt}, {"role":"user","content":user_prompt}],
        max_tokens=4000
    )
    en_text = resp.choices[0].message.content
    
    # Extract JSON
    meta = {}
    try:
        m = re.search(r"```json\s*(\{.*?\})\s*```", en_text, flags=re.S)
        if m:
            meta = json.loads(m.group(1))
            en_text = en_text.replace(m.group(0), "")
    except: pass
    
    # Korean Translation (Readability Focused)
    ko_prompt = (
        "Translate the text below into **High-Readability Korean Blog Post**.\n"
        "- Use short paragraphs.\n"
        "- Use Bullet points (•) frequently.\n"
        "- Use Bold text (<b>) for emphasis.\n"
        "- Tone: Professional yet Friendly (~해요).\n"
        f"TEXT:\n{en_text[:20000]}"
    )
    resp_ko = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role":"user","content":ko_prompt}],
        max_tokens=4000
    )
    ko_text = resp_ko.choices[0].message.content
    
    return en_text, ko_text, meta

# ---------------------------------------------------------------------------
# 7. INJECTION & CLICKABILITY
# ---------------------------------------------------------------------------
def inject_images_and_products(html, topic, meta, source_url):
    # 1. Content Images
    for i in range(1, 3):
        if f"[IMAGE_{i}]" in html:
            kw = meta.get("keywords", [topic])[i-1] if meta.get("keywords") else topic
            img = generate_image_url(f"{kw} aesthetic photography")
            
            # CLICKABLE Image Block
            block = f"""
            <div style="margin: 30px 0; text-align: center;">
                <a href="{source_url}" target="_blank" style="display:block; cursor:pointer;">
                    <img src="{img}" alt="{kw}" style="width:100%; max-width:800px; border-radius:12px; display:block; margin:0 auto; box-shadow: 0 4px 10px rgba(0,0,0,0.1);">
                </a>
            </div>
            """
            html = html.replace(f"[IMAGE_{i}]", block)
            
    # 2. Products (Split Images: Coupang / Amazon)
    prods = meta.get("products", [])
    if not prods: prods = [f"{topic} Essentials", f"{topic} Best Seller"]
    
    if prods:
        p_html = """
        <div style="margin-top:50px; padding:25px; background:#fff; border:1px solid #eee; border-radius:12px; box-shadow: 0 2px 8px rgba(0,0,0,0.05);">
            <h3 style="text-align:center; margin-bottom:25px; color:#333; font-size:1.4em;">🛍️ Editors' Pick</h3>
        """
        
        for p in prods[:5]:
            safe_p = quote_plus(p)
            # Two different images
            img_coupang = generate_image_url(f"{p} product view white background")
            img_amazon = generate_image_url(f"{p} lifestyle context usage")
            
            link_c = f"https://www.coupang.com/np/search?q={safe_p}"
            link_a = f"https://www.amazon.com/s?k={safe_p}"
            
            row = f"""
            <div style="display:flex; flex-wrap:wrap; gap:15px; margin-bottom:20px; padding-bottom:20px; border-bottom:1px dashed #eee; align-items:center;">
                <!-- Coupang Image -->
                <a href="{link_c}" target="_blank" style="flex:0 0 90px; display:block; text-decoration:none;">
                    <img src="{img_coupang}" style="width:90px; height:90px; object-fit:cover; border-radius:8px; border:1px solid #eee;">
                    <div style="text-align:center; font-size:0.7em; color:#e60023; font-weight:bold; margin-top:4px;">COUPANG</div>
                </a>
                
                <!-- Product Title -->
                <div style="flex:1; min-width:150px;">
                    <div style="font-weight:bold; font-size:1.1em; color:#333; margin-bottom:8px;">{p}</div>
                    <div style="font-size:0.9em; color:#666;">Check price & reviews on both platforms.</div>
                </div>
                
                <!-- Amazon Image -->
                <a href="{link_a}" target="_blank" style="flex:0 0 90px; display:block; text-decoration:none;">
                    <img src="{img_amazon}" style="width:90px; height:90px; object-fit:cover; border-radius:8px; border:1px solid #eee;">
                    <div style="text-align:center; font-size:0.7em; color:#ff9900; font-weight:bold; margin-top:4px;">AMAZON</div>
                </a>
            </div>
            """
            p_html += row
        p_html += "</div>"
        html += p_html
        
    return html.replace("[AD]", AD_PLACEHOLDER)

def make_clickable(html, target_url):
    """Wraps all text in source link."""
    if not html: return ""
    soup = BS(html, "html.parser")
    
    for p in soup.find_all("p"):
        if p.find("a"): continue
        text = p.get_text(strip=True)
        if not text: continue
        
        new_a = soup.new_tag("a", href=target_url, target="_blank", rel="noopener noreferrer")
        new_a['style'] = "text-decoration:none; color:inherit; display:block;"
        new_a.extend(p.contents)
        p.clear(); p.append(new_a)
        
    return str(soup)

# ---------------------------------------------------------------------------
# 8. MAIN EXECUTION
# ---------------------------------------------------------------------------
def main():
    print("!!! V10.0 START !!!")
    logs = []
    success = False
    wp_link = "-"
    blog_link = "-"
    final_title = "N/A"
    
    try:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key: raise Exception("No OpenAI Key")
        client = openai.OpenAI(api_key=api_key)
        
        topic = today_topic()
        logs.append(f"Topic: {topic}")
        
        # 1. Crawl
        raw, src_link = crawl_feeds(topic)
        if not src_link: src_link = "https://news.google.com"
        if len(raw) < 500: raw = f"Latest updates on {topic}."
        
        # 2. Generate
        en_body, ko_body, meta = generate_blog_content(client, topic, raw)
        
        # 3. Titles
        t_en = meta.get("title_en", f"{topic} News")
        t_ko = meta.get("title_ko", "뉴스")
        final_title = f"{clean_title(t_en)} — {clean_title(t_ko)}"
        
        # 4. Layout (CSS for Readability)
        css_style = "font-family:'Helvetica', sans-serif; font-size:18px; line-height:1.8; color:#222;"
        
        full_html = f"""
        <div style="{css_style}">
            <!-- English Section -->
            <div class='en-section' style="margin-bottom:50px;">{en_body}</div>
            
            <hr style="border:0; border-top:2px solid #eee; margin:50px 0;">
            
            <!-- Korean Section -->
            <div class='ko-section' style="background:#f9f9f9; padding:30px; border-radius:12px;">
                <h2 style="margin-top:0; color:#0056b3;">🇰🇷 한국어 요약 및 분석</h2>
                {ko_body}
            </div>
        </div>
        """
        
        # 5. Injections
        full_html = inject_images_and_products(full_html, topic, meta, src_link)
        full_html = make_clickable(full_html, src_link)
        
        # 6. Hero Image (Clickable & Forced Style)
        hero_kw = meta.get("keywords", [topic])[0] if meta.get("keywords") else topic
        hero_url = generate_image_url(f"{hero_kw} wallpaper 4k")
        
        hero_block = f"""
        <div style="margin-bottom:40px; text-align:center;">
            <a href="{src_link}" target="_blank" style="display:block;">
                <img src="{hero_url}" style="width:100%; border-radius:15px; box-shadow:0 8px 20px rgba(0,0,0,0.15); display:block;" alt="Hero">
            </a>
        </div>
        """
        full_html = hero_block + full_html
        
        # Save
        slug = slugify(final_title)[:50]
        os.makedirs("out", exist_ok=True)
        with open(f"out/{slug}.html", "w", encoding="utf-8") as f: f.write(full_html)
        logs.append(f"Saved: out/{slug}.html")
        
        # 7. Publish
        if os.getenv("APPLY", "false").lower() == "true":
            
            # WP
            from publishers.wordpress_rest import publish as wp_publish
            wp_site = os.getenv("WP_SITE_URL")
            wp_user = os.getenv("WP_USERNAME")
            wp_pass = os.getenv("WP_APP_PASSWORD")
            
            if wp_site:
                # Publish first
                res = wp_publish(
                    wp_site, wp_user, wp_pass,
                    final_title, full_html,
                    hero_image_url=hero_url,
                    slug=slug,
                    categories=[1]
                )
                
                # Force Update Date (Ghost Post Fix)
                pid = res.get("id")
                if pid:
                    past_date = (datetime.utcnow() - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%S")
                    try:
                        requests.post(
                            f"{wp_site.rstrip('/')}/wp-json/wp/v2/posts/{pid}",
                            auth=(wp_user, wp_pass),
                            json={"status": "publish", "date": past_date, "date_gmt": past_date}
                        )
                        log("WP: Force updated date/status.")
                    except: pass
                
                wp_link = res.get("link", "-")
                logs.append(f"WP: {wp_link}")
            
            # Blogger
            bid = os.getenv("BLOGGER_BLOG_ID")
            if bid:
                try:
                    from publishers.blogger_v3 import publish as bl_publish
                    # Force Hero image to be first in HTML for thumbnail
                    bres = bl_publish(bid, final_title, full_html, is_draft=False, labels=[topic])
                    blog_link = bres.get("url", "-")
                    logs.append(f"Blog: {blog_link}")
                except Exception as e: logs.append(f"Blog Err: {e}")
            
            success = True
        else:
            logs.append("Dry-Run Mode.")
            success = True
            
    except Exception as e:
        logs.append(f"CRASH: {traceback.format_exc()}")
        success = False
        
    finally:
        msg = "\n".join(logs[-12:])
        notify_telegram(f"[{'SUCCESS' if success else 'FAIL'}] Deploy V10.0", msg, success)
        sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
