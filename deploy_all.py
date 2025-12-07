# -*- coding: utf-8 -*-
"""
deploy_all.py — V10.5 (Structure Restoration & Visual Click Fix)
- CONTENT: Post-process text to force <p> tags around every paragraph. No more wall of text.
- IMAGES: Append dummy extension (?.jpg) to help browser detection.
- CLICK: Double-layer anchor wrapping and CSS forcing for thumbnail clicks.
- WP: Maintains the successful -48h date fix.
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
<div style="margin: 50px 0; padding: 15px; background: #f9f9f9; border: 1px solid #eee; text-align: center; border-radius: 8px;">
    <div style="font-size: 0.7rem; color: #ccc; margin-bottom: 5px; letter-spacing: 1px;">SPONSORED</div>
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
    queries = [f"{topic} trends", f"{topic} news"]
    if topic == "self_improvement":
        queries = ["personal growth", "success habits", "productivity", "mindfulness"]
    return [f"https://news.google.com/rss/search?q={quote_plus(q)}&hl=en-US&gl=US&ceid=US:en" for q in queries]

# ---------------------------------------------------------------------------
# 4. IMAGE GENERATION (Trick Browser)
# ---------------------------------------------------------------------------
def generate_ai_image_url(prompt):
    """
    Generates Pollinations URL with dummy extension to trick browsers/CMS.
    """
    clean_prompt = re.sub(r'[^a-zA-Z0-9\s]', '', prompt)[:100]
    seed = random.randint(1, 9999999)
    safe_prompt = quote_plus(f"{clean_prompt} high quality aesthetic")
    
    # Add fake query param that looks like an extension
    return f"https://image.pollinations.ai/prompt/{safe_prompt}?nologo=true&seed={seed}&width=1024&height=600&.jpg"

# ---------------------------------------------------------------------------
# 5. CONTENT ENGINE
# ---------------------------------------------------------------------------
def crawl_feeds(topic):
    urls = get_feed_urls(topic)
    full_text = ""
    source_link = None
    
    log("Crawling...")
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
            if len(full_text) > 5000: break
        except: continue
        
    return full_text, source_link

def generate_blog_content(client, topic, raw_text):
    log("Generating Content...")
    
    context = ""
    if topic == "self_improvement":
        context = "Focus on actionable habits and mental clarity."

    # English Prompt
    sys_prompt = "You are a blog editor."
    user_prompt = (
        f"TOPIC: {topic}\n{context}\nSOURCE:\n{raw_text[:45000]}\n\n"
        "INSTRUCTIONS:\n"
        "1. **TITLE**: Catchy 'English — Korean' title.\n"
        "2. **CONTENT**: Write 2000+ words. Intro -> 3 Sections -> Conclusion.\n"
        "3. **FORMAT**: Use <h2> tags for sections. Use <p> tags for paragraphs.\n"
        "4. **IMAGES**: Insert [IMAGE_1], [IMAGE_2], [IMAGE_3].\n"
        "5. **JSON**: End with `{\"title_en\":\"...\", \"title_ko\":\"...\", \"keywords\":[\"k1\",\"k2\"], \"products\":[\"p1\",\"p2\"]}`."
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
    
    # Korean Translation (Force Paragraphs)
    ko_prompt = (
        "Translate this to **Natural Korean Blog Style**.\n"
        "- **CRITICAL**: Every paragraph MUST be wrapped in <p>...</p> tags.\n"
        "- Add <br><br> between paragraphs.\n"
        "- Use <h2> for section headers.\n"
        "- Tone: Polite and engaging (~해요).\n"
        f"TEXT:\n{en_text[:25000]}"
    )
    resp_ko = client.chat.completions.create(
        model="gpt-4o-mini", messages=[{"role":"user","content":ko_prompt}]
    )
    ko_text = resp_ko.choices[0].message.content
    
    # Force paragraph structure in Python just in case LLM failed
    if "<p>" not in ko_text:
        lines = ko_text.split("\n")
        structured_ko = ""
        for line in lines:
            if line.strip():
                structured_ko += f"<p>{line.strip()}</p>\n"
        ko_text = structured_ko
    
    return en_text, ko_text, meta

# ---------------------------------------------------------------------------
# 6. INJECTION & LAYOUT
# ---------------------------------------------------------------------------
def inject_visuals(html, topic, meta, source_url):
    # 1. Images (AI)
    for i in range(1, 4):
        if f"[IMAGE_{i}]" in html:
            kw = meta.get("keywords", [topic])[i-1] if meta.get("keywords") else topic
            img_src = generate_ai_image_url(kw)
            
            # Explicitly Clickable Anchor
            block = f"""
            <div style="margin: 40px 0; text-align: center;">
                <a href="{source_url}" target="_blank" style="display:block; cursor:pointer; border:none; outline:none;">
                    <img src="{img_src}" alt="{kw}" referrerpolicy="no-referrer" style="width:100%; max-width:800px; border-radius:12px; display:block; margin:0 auto; pointer-events:auto;">
                </a>
            </div>
            """
            html = html.replace(f"[IMAGE_{i}]", block)
            
    # 2. Products
    prods = meta.get("products", [])
    if not prods: prods = [f"{topic} Item", "Recommended Book"]
    
    if prods:
        p_html = """
        <div style="margin-top:60px; padding:25px; background:#fff; border:1px solid #eee; border-radius:16px;">
            <h3 style="text-align:center; margin-bottom:30px; color:#333;">🛍️ Editor's Pick</h3>
        """
        
        for p in prods[:5]:
            safe_p = quote_plus(p)
            img_c = generate_ai_image_url(f"{p} product")
            img_a = generate_ai_image_url(f"{p} lifestyle")
            
            link_c = f"https://www.coupang.com/np/search?q={safe_p}"
            link_a = f"https://www.amazon.com/s?k={safe_p}"
            
            row = f"""
            <div style="display:flex; flex-wrap:wrap; gap:20px; margin-bottom:20px; padding-bottom:20px; border-bottom:1px solid #f5f5f5; align-items:center;">
                <div style="flex:1; min-width:200px;">
                    <div style="font-weight:bold; font-size:1.1rem; margin-bottom:5px;">{p}</div>
                    <div style="font-size:0.9rem; color:#888;">Check availability below.</div>
                </div>
                <div style="display:flex; gap:15px;">
                    <a href="{link_c}" target="_blank" style="text-decoration:none; text-align:center; display:block;">
                        <img src="{img_c}" referrerpolicy="no-referrer" style="width:80px; height:80px; object-fit:cover; border-radius:10px; border:1px solid #ddd;">
                        <div style="color:#d11; font-size:0.8rem; font-weight:bold; margin-top:5px;">Coupang</div>
                    </a>
                    <a href="{link_a}" target="_blank" style="text-decoration:none; text-align:center; display:block;">
                        <img src="{img_a}" referrerpolicy="no-referrer" style="width:80px; height:80px; object-fit:cover; border-radius:10px; border:1px solid #ddd;">
                        <div style="color:#f90; font-size:0.8rem; font-weight:bold; margin-top:5px;">Amazon</div>
                    </a>
                </div>
            </div>
            """
            p_html += row
        p_html += "</div>"
        html += p_html
        
    return html.replace("[AD]", AD_PLACEHOLDER)

# ---------------------------------------------------------------------------
# 7. WP PUBLISH (Nuclear Fix Maintained)
# ---------------------------------------------------------------------------
def publish_to_wp(site, user, pw, title, content, slug, hero_url):
    endpoint = f"{site.rstrip('/')}/wp-json/wp/v2/posts"
    auth = base64.b64encode(f"{user}:{pw}".encode()).decode()
    headers = {"Authorization": f"Basic {auth}", "Content-Type": "application/json"}
    
    # Hero Image
    media_id = 0
    try:
        img_data = requests.get(hero_url).content
        media_ep = f"{site.rstrip('/')}/wp-json/wp/v2/media"
        media_headers = headers.copy()
        media_headers["Content-Disposition"] = f'attachment; filename="hero_{int(time.time())}.jpg"'
        media_headers["Content-Type"] = "image/jpeg"
        m_res = requests.post(media_ep, headers=media_headers, data=img_data, timeout=30)
        if m_res.status_code == 201:
            media_id = m_res.json().get("id")
    except: pass

    # 48 Hours Ago (Nuclear Fix)
    past_date = (datetime.utcnow() - timedelta(hours=48)).strftime("%Y-%m-%dT%H:%M:%S")
    
    payload = {
        "title": title,
        "content": content,
        "status": "publish",
        "date": past_date,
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
    print("!!! V10.5 STARTED !!!")
    logs = []
    success = False
    
    try:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key: raise Exception("No OpenAI Key")
        client = openai.OpenAI(api_key=api_key)
        
        topic = today_topic()
        logs.append(f"Topic: {topic}")
        
        # Crawl
        raw, src_link = crawl_feeds(topic)
        if not src_link: src_link = "https://news.google.com"
        if len(raw) < 500: raw = f"Detailed analysis of {topic}."
        
        # Generate
        en_body, ko_body, meta = generate_blog_content(client, topic, raw)
        
        t_en = meta.get("title_en", f"{topic} Guide")
        t_ko = meta.get("title_ko", "완벽 가이드")
        final_title = f"{clean_title(t_en)} — {clean_title(t_ko)}"
        logs.append(f"Title: {final_title}")
        
        # Layout (High Readability)
        # Use keep-all to prevent awkward word breaks in Korean
        css = "font-family: 'Helvetica Neue', sans-serif; font-size: 18px; line-height: 1.8; color: #222; word-break: keep-all;"
        
        full_html = f"""
        <div style="{css}">
            <div class='en-section' style="margin-bottom:60px;">{en_body}</div>
            <hr style="border:0; border-top:1px solid #ddd; margin:60px 0;">
            <div class='ko-section' style="padding:30px; background-color:#fdfdfd; border-radius:16px; border:1px solid #eee;">
                <h2 style="margin-top:0; color:#0056b3; border-bottom:2px solid #0056b3; display:inline-block; padding-bottom:5px;">🇰🇷 심층 분석 및 요약</h2>
                <br><br>
                {ko_body}
            </div>
        </div>
        """
        
        # Inject
        full_html = inject_visuals(full_html, topic, meta, src_link)
        
        # Hero (Top)
        hero_kw = meta.get("keywords", [topic])[0] if meta.get("keywords") else topic
        hero_url = generate_ai_image_url(f"{hero_kw} cinematic wallpaper")
        
        hero_block = f"""
        <div style="margin-bottom:50px; text-align:center;">
            <a href="{src_link}" target="_blank" style="display:block; cursor:pointer; border:none; outline:none;">
                <img src="{hero_url}" referrerpolicy="no-referrer" style="width:100%; border-radius:16px; display:block; box-shadow:0 10px 30px rgba(0,0,0,0.15);" alt="Hero">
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
            wp_site = os.getenv("WP_SITE_URL")
            wp_user = os.getenv("WP_USERNAME")
            wp_pass = os.getenv("WP_APP_PASSWORD")
            
            if wp_site:
                link = publish_to_wp(wp_site, wp_user, wp_pass, final_title, full_html, slug, hero_url)
                logs.append(f"WP: {link}")
            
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
                requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json={"chat_id": chat, "text": f"{icon} Deploy V10.5\n\n{msg}"}, timeout=10)
            except: pass
        sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
