# -*- coding: utf-8 -*-
"""
deploy_all.py — V10.6 (Redemption Edition)
- CONTENT: Python-level string replacement (\n -> <br>) to force paragraph breaks.
- WP: Post date set to -30 minutes (Golden zone for visibility).
- IMAGES: Prompts simplified to single keywords to ensure URL stability.
- CLICK: Inline CSS z-index fixes to ensure thumbnail clickability.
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
<div style="margin: 50px 0; padding: 15px; background: #f5f5f5; text-align: center; border-radius: 8px; border: 1px solid #eee;">
    <div style="font-size: 0.7rem; color: #999;">SPONSORED</div>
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
    # Remove generic fluff
    t = re.sub(r'^(Title:|Subject:|Breaking:|Update:|Daily)\s*', '', t, flags=re.I)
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
        queries = ["personal growth tips", "productivity habits", "mindfulness", "success psychology"]
    return [f"https://news.google.com/rss/search?q={quote_plus(q)}&hl=en-US&gl=US&ceid=US:en" for q in queries]

# ---------------------------------------------------------------------------
# 4. TELEGRAM
# ---------------------------------------------------------------------------
def notify_telegram(title, message, success=True):
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat = os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat: return
    
    icon = "✅" if success else "❌"
    if len(message) > 3000: message = message[:3000] + "\n..."
    
    try:
        requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat, "text": f"{icon} {title}\n\n{message}"},
            timeout=10
        )
    except: pass

# ---------------------------------------------------------------------------
# 5. IMAGE GENERATION (Ultra Safe)
# ---------------------------------------------------------------------------
def generate_ai_image_url(prompt):
    """
    Uses ultra-simplified prompts to prevent URL breakage.
    """
    # Extract just the first 3 words for the URL to be safe
    words = re.sub(r'[^\w\s]', '', prompt).split()[:3]
    safe_prompt = quote_plus(" ".join(words) + " aesthetic")
    seed = random.randint(1, 999999)
    return f"https://image.pollinations.ai/prompt/{safe_prompt}?nologo=true&seed={seed}&width=1024&height=600"

# ---------------------------------------------------------------------------
# 6. CONTENT GENERATION
# ---------------------------------------------------------------------------
def crawl_feeds(topic):
    urls = get_feed_urls(topic)
    full_text = ""
    source_link = None
    
    log("Crawling feeds...")
    for url in urls:
        try:
            feed = feedparser.parse(url)
            for entry in getattr(feed, 'entries', [])[:15]:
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
                    full_text += f"\nTITLE: {getattr(entry,'title','')}\nTEXT: {text[:2000]}\n"
            
            if len(full_text) > 4000: break
        except: continue
        
    return full_text, source_link

def generate_blog_content(client, topic, raw_text):
    log("Generating Content...")
    
    context = ""
    if topic == "self_improvement":
        context = "Focus on specific habits (e.g., 5am club, journaling) and psychological tricks."

    # English Prompt (Structure)
    sys_prompt = "You are a professional blog editor."
    user_prompt = (
        f"TOPIC: {topic}\n{context}\nSOURCE:\n{raw_text[:45000]}\n\n"
        "INSTRUCTIONS:\n"
        "1. **TITLE**: Must be a 'Listicle' or 'How-to' title. (e.g., '5 Ways to...', 'How to...'). English — Korean.\n"
        "2. **CONTENT**: Write 2500+ words. \n"
        "   - Use <h2> tags for EVERY section.\n"
        "   - Use <ul><li> for lists.\n"
        "3. **PLACEHOLDERS**: [IMAGE_1], [IMAGE_2], [IMAGE_3].\n"
        "4. **JSON**: End with `{\"title_en\":\"...\", \"title_ko\":\"...\", \"keywords\":[\"k1\",\"k2\"], \"products\":[\"p1\",\"p2\"]}`."
    )
    
    resp = client.chat.completions.create(
        model="gpt-4o-mini", messages=[{"role":"system","content":sys_prompt}, {"role":"user","content":user_prompt}]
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
    
    # Korean Rewrite (Force Paragraphs)
    ko_prompt = (
        "Rewrite into **Natural Korean**.\n"
        "- Use **<h2>** for subtitles.\n"
        "- Write in a friendly, professional tone (~해요).\n"
        "- Ensure content is detailed and not summarized.\n"
        f"TEXT:\n{en_text[:25000]}"
    )
    resp_ko = client.chat.completions.create(
        model="gpt-4o-mini", messages=[{"role":"user","content":ko_prompt}]
    )
    ko_text = resp_ko.choices[0].message.content
    
    # *** FORCE LINE BREAKS (Python Level Fix) ***
    # Replace newlines with actual HTML breaks to prevent "Wall of Text"
    ko_text = ko_text.replace("\n", "<br>")
    ko_text = ko_text.replace("<br><br>", "<br>") # Clean up doubles
    ko_text = ko_text.replace("<br>", "<br><br>") # Ensure double spacing for readability
    
    return en_text, ko_text, meta

# ---------------------------------------------------------------------------
# 7. INJECTIONS
# ---------------------------------------------------------------------------
def inject_assets(html, topic, meta, source_url):
    # 1. Images
    for i in range(1, 4):
        if f"[IMAGE_{i}]" in html:
            kw = meta.get("keywords", [topic])[i-1] if meta.get("keywords") else topic
            img_src = generate_ai_image_url(kw)
            
            # Clickable Image (Z-index fix)
            block = f"""
            <div style="margin: 40px 0; text-align: center; position: relative; z-index: 1;">
                <a href="{source_url}" target="_blank" style="display:block; cursor:pointer;">
                    <img src="{img_src}" alt="{kw}" width="100%" referrerpolicy="no-referrer" style="width:100%; max-width:800px; border-radius:12px; display:block; margin:0 auto; box-shadow: 0 4px 12px rgba(0,0,0,0.1);">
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
            <h3 style="text-align:center; margin-bottom:20px;">🛍️ Picked for You</h3>
        """
        for p in prods[:5]:
            img_c = generate_ai_image_url(f"{p} red")
            img_a = generate_ai_image_url(f"{p} orange")
            safe_p = quote_plus(p)
            link_c = f"https://www.coupang.com/np/search?q={safe_p}"
            link_a = f"https://www.amazon.com/s?k={safe_p}"
            
            row = f"""
            <div style="display:flex; gap:15px; margin-bottom:20px; border-bottom:1px dashed #eee; padding-bottom:15px;">
                <div style="flex:1; font-weight:bold; font-size:1.1em;">{p}</div>
                <a href="{link_c}" target="_blank"><img src="{img_c}" style="width:60px;height:60px;border-radius:8px;border:2px solid #eee;"></a>
                <a href="{link_a}" target="_blank"><img src="{img_a}" style="width:60px;height:60px;border-radius:8px;border:2px solid #eee;"></a>
            </div>
            """
            p_html += row
        p_html += "</div>"
        html += p_html
        
    return html.replace("[AD]", AD_PLACEHOLDER)

# ---------------------------------------------------------------------------
# 8. DIRECT PUBLISH
# ---------------------------------------------------------------------------
def direct_wp_publish(site, user, pw, title, content, slug, hero_url):
    # 1. Upload Hero
    mid = 0
    try:
        log("Uploading Hero...")
        img_data = requests.get(hero_url).content
        auth = base64.b64encode(f"{user}:{pw}".encode()).decode()
        headers = {
            "Authorization": f"Basic {auth}",
            "Content-Disposition": f'attachment; filename="hero_{int(time.time())}.jpg"',
            "Content-Type": "image/jpeg"
        }
        m_res = requests.post(f"{site.rstrip('/')}/wp-json/wp/v2/media", headers=headers, data=img_data, timeout=30)
        if m_res.status_code == 201: mid = m_res.json().get("id")
    except: pass

    # 2. Create Post (Date = -30 mins)
    # This is the GOLDEN ZONE. Past enough to publish, recent enough to be top.
    past_date = (datetime.utcnow() - timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M:%S")
    
    payload = {
        "title": title,
        "content": content,
        "status": "publish",
        "date": past_date,
        "date_gmt": past_date,
        "slug": slug,
        "categories": [1],
        "featured_media": mid
    }
    
    headers = {"Authorization": f"Basic {auth}", "Content-Type": "application/json"}
    
    resp = requests.post(f"{site.rstrip('/')}/wp-json/wp/v2/posts", headers=headers, json=payload, timeout=30)
    
    if resp.status_code in [200, 201]:
        return resp.json().get("link")
    raise Exception(f"WP Error {resp.status_code}: {resp.text[:200]}")

# ---------------------------------------------------------------------------
# 9. MAIN
# ---------------------------------------------------------------------------
def main():
    print("!!! V10.6 STARTED !!!")
    logs = []
    success = False
    wp_link = "-"
    blog_link = "-"
    
    try:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key: raise Exception("No API Key")
        client = openai.OpenAI(api_key=api_key)
        
        topic = today_topic()
        logs.append(f"Topic: {topic}")
        
        raw, src = crawl_feeds(topic)
        if not src: src = "https://news.google.com"
        if len(raw) < 200: raw = f"Trends in {topic}"
        
        en, ko, meta = generate_blog_content(client, topic, raw)
        
        t_en = meta.get("title_en", f"{topic} Guide")
        t_ko = meta.get("title_ko", "가이드")
        final_title = f"{clean_title(t_en)} — {clean_title(t_ko)}"
        logs.append(f"Title: {final_title}")
        
        # Assemble HTML
        css = "font-family: sans-serif; font-size: 18px; line-height: 1.8; color: #222;"
        full_html = f"""
        <div style="{css}">
            <div class='en-section'>{en}</div>
            <hr style="margin: 60px 0;">
            <div class='ko-section' style="background:#f9f9f9; padding:30px; border-radius:15px;">
                <h2 style="margin-top:0;">🇰🇷 핵심 가이드</h2>
                {ko}
            </div>
        </div>
        """
        
        full_html = inject_assets(full_html, topic, meta, src)
        
        # Hero
        hero_url = generate_ai_image_url(topic)
        # Thumbnail Click Fix: Display block + Cursor pointer
        hero_block = f"""
        <div style="margin-bottom:50px; text-align:center;">
            <a href="{src}" target="_blank" style="display:block; cursor:pointer;">
                <img src="{hero_url}" width="100%" referrerpolicy="no-referrer" style="width:100%; border-radius:15px; display:block; margin:0 auto;">
            </a>
        </div>
        """
        full_html = hero_block + full_html
        
        slug = slugify(final_title)[:60]
        os.makedirs("out", exist_ok=True)
        with open(f"out/{slug}.html", "w", encoding="utf-8") as f: f.write(full_html)
        
        if os.getenv("APPLY", "false").lower() == "true":
            if os.getenv("WP_SITE_URL"):
                try:
                    wp_link = direct_wp_publish(os.getenv("WP_SITE_URL"), os.getenv("WP_USERNAME"), os.getenv("WP_APP_PASSWORD"), final_title, full_html, slug, hero_url)
                    logs.append(f"WP: {wp_link}")
                except Exception as e: logs.append(f"WP Err: {e}")
            
            if os.getenv("BLOGGER_BLOG_ID"):
                try:
                    from publishers.blogger_v3 import publish as bl_publish
                    bres = bl_publish(os.getenv("BLOGGER_BLOG_ID"), final_title, full_html, is_draft=False, labels=[topic])
                    blog_link = bres.get("url", "-")
                    logs.append(f"Blog: {blog_link}")
                except Exception as e: logs.append(f"Blog Err: {e}")
            success = True
        else:
            logs.append("Dry-Run.")
            success = True
            
    except Exception as e:
        logs.append(f"Error: {traceback.format_exc()}")
        success = False
        
    finally:
        msg = "\n".join(logs[-10:])
        notify_telegram(f"[{'SUCCESS' if success else 'FAIL'}] Deploy V10.6", msg, success)
        sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
