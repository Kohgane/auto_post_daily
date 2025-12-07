# -*- coding: utf-8 -*-
"""
deploy_all.py — V10.4 (Visuals & Content Ultimate Fix)
- IMAGES: Sanitize prompts to fix broken links. 5 Images total.
- LINKS: Text clicking REMOVED. Only Images are clickable.
- WP: Force date to -48 hours to fix ghosting definitively.
- CONTENT: Long-form, specific titles, structured paragraphs.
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
<div style="margin: 60px 0; padding: 20px; background: #fcfcfc; border: 1px solid #eee; text-align: center; border-radius: 8px;">
    <div style="font-size: 0.75rem; color: #bbb; margin-bottom: 10px;">SPONSORED</div>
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
    # Remove generic headers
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
        queries = ["personal growth", "success habits", "productivity tips", "mindfulness"]
    return [f"https://news.google.com/rss/search?q={quote_plus(q)}&hl=en-US&gl=US&ceid=US:en" for q in queries]

# ---------------------------------------------------------------------------
# 4. IMAGE GENERATION (Sanitized & Robust)
# ---------------------------------------------------------------------------
def generate_ai_image_url(prompt):
    """
    Generates a Pollinations URL.
    CRITICAL FIX: Removes special characters from prompt to prevent broken URLs.
    """
    # Keep only letters, numbers, and spaces
    clean_prompt = re.sub(r'[^a-zA-Z0-9\s]', '', prompt)
    # Limit length
    clean_prompt = clean_prompt[:150]
    
    seed = random.randint(1, 9999999)
    safe_prompt = quote_plus(f"{clean_prompt} high quality aesthetic photorealistic")
    
    return f"https://image.pollinations.ai/prompt/{safe_prompt}?nologo=true&seed={seed}&width=1024&height=600"

# ---------------------------------------------------------------------------
# 5. CONTENT GENERATION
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
            if len(full_text) > 5000: break
        except: continue
        
    return full_text, source_link

def generate_blog_content(client, topic, raw_text):
    log("Generating Content via LLM...")
    
    context = ""
    if topic == "self_improvement":
        context = "Focus on specific habits, mental models, and actionable advice."

    # English Prompt (Structure)
    sys_prompt = "You are a professional magazine editor."
    user_prompt = (
        f"TOPIC: {topic}\n{context}\nSOURCE:\n{raw_text[:45000]}\n\n"
        "INSTRUCTIONS:\n"
        "1. **TITLE**: Write a specific, catchy title (English — Korean). NO generic titles like 'Daily News'.\n"
        "   - Bad: 'Self Improvement Insights'\n"
        "   - Good: '5 Morning Habits That Changed My Life — 인생을 바꾸는 5가지 아침 습관'\n"
        "2. **CONTENT**: Write a long, essay-style post (2500+ words).\n"
        "   - Structure: Introduction -> 3~4 Detailed Sections -> Conclusion.\n"
        "   - Use <h2> and <h3> tags.\n"
        "3. **IMAGES**: Insert [IMAGE_1], [IMAGE_2], [IMAGE_3], [IMAGE_4] placeholders.\n"
        "4. **ADS**: Insert [AD] twice.\n"
        "5. **JSON**: End with `{\"title_en\":\"...\", \"title_ko\":\"...\", \"keywords\":[\"k1\",\"k2\",\"k3\",\"k4\"], \"products\":[\"p1\",\"p2\"]}`."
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
    
    # Korean Translation (Natural)
    ko_prompt = (
        "Translate this into **Natural, Fluent Korean** (Essay/Blog style).\n"
        "- Do NOT use headers like 'Summary' or 'Translation'.\n"
        "- Use a warm, engaging tone (~해요).\n"
        "- Keep the formatting (<h2>, <p>).\n"
        f"TEXT:\n{en_text[:25000]}"
    )
    resp_ko = client.chat.completions.create(
        model="gpt-4o-mini", messages=[{"role":"user","content":ko_prompt}]
    )
    ko_text = resp_ko.choices[0].message.content
    
    return en_text, ko_text, meta

# ---------------------------------------------------------------------------
# 6. INJECTION & LAYOUT
# ---------------------------------------------------------------------------
def inject_visuals(html, topic, meta, source_url):
    # 1. Images (Increased to 4)
    for i in range(1, 5):
        ph = f"[IMAGE_{i}]"
        if ph in html:
            kws = meta.get("keywords", [])
            kw = kws[i-1] if len(kws) >= i else f"{topic} photo {i}"
            
            img_src = generate_ai_image_url(kw)
            
            # Image with Anchor (Only image is clickable)
            block = f"""
            <div style="margin: 40px 0; text-align: center;">
                <a href="{source_url}" target="_blank" style="display:block; cursor:pointer; border:none;">
                    <img src="{img_src}" alt="{kw}" referrerpolicy="no-referrer" style="width:100%; max-width:800px; border-radius:12px; display:block; margin:0 auto; box-shadow: 0 4px 15px rgba(0,0,0,0.1);">
                </a>
                <p style="font-size:0.8rem; color:#888; margin-top:10px;">{kw}</p>
            </div>
            """
            html = html.replace(ph, block)
            
    # 2. Products (Dual Image)
    prods = meta.get("products", [])
    if not prods: prods = [f"{topic} Book", "Wellness Journal"]
    
    if prods:
        p_html = """
        <div style="margin-top:60px; padding:30px; background:#fff; border:1px solid #eee; border-radius:16px;">
            <h3 style="text-align:center; margin-bottom:30px; color:#333;">🛍️ Recommended Items</h3>
        """
        
        for p in prods[:5]:
            safe_p = quote_plus(p)
            # Sanitize prompts for products too
            img_c = generate_ai_image_url(f"{p} product")
            img_a = generate_ai_image_url(f"{p} lifestyle")
            
            link_c = f"https://www.coupang.com/np/search?q={safe_p}"
            link_a = f"https://www.amazon.com/s?k={safe_p}"
            
            row = f"""
            <div style="display:flex; flex-wrap:wrap; gap:20px; margin-bottom:25px; padding-bottom:25px; border-bottom:1px dashed #eee; align-items:center;">
                <div style="flex:1; min-width:200px;">
                    <div style="font-size:1.2rem; font-weight:bold; color:#333; margin-bottom:5px;">{p}</div>
                    <p style="font-size:0.9rem; color:#666;">Check details below.</p>
                </div>
                <div style="display:flex; gap:15px;">
                    <a href="{link_c}" target="_blank" style="text-decoration:none; text-align:center;">
                        <img src="{img_c}" referrerpolicy="no-referrer" style="width:90px; height:90px; object-fit:cover; border-radius:10px; border:1px solid #ddd;">
                        <div style="color:#E60023; font-weight:bold; font-size:0.8rem; margin-top:5px;">Coupang</div>
                    </a>
                    <a href="{link_a}" target="_blank" style="text-decoration:none; text-align:center;">
                        <img src="{img_a}" referrerpolicy="no-referrer" style="width:90px; height:90px; object-fit:cover; border-radius:10px; border:1px solid #ddd;">
                        <div style="color:#FF9900; font-weight:bold; font-size:0.8rem; margin-top:5px;">Amazon</div>
                    </a>
                </div>
            </div>
            """
            p_html += row
        p_html += "</div>"
        html += p_html
        
    return html.replace("[AD]", AD_PLACEHOLDER)

# ---------------------------------------------------------------------------
# 7. DIRECT WP PUBLISH (No Helper File)
# ---------------------------------------------------------------------------
def publish_to_wp(site, user, pw, title, content, slug, hero_url):
    endpoint = f"{site.rstrip('/')}/wp-json/wp/v2/posts"
    auth = base64.b64encode(f"{user}:{pw}".encode()).decode()
    headers = {"Authorization": f"Basic {auth}", "Content-Type": "application/json"}
    
    # Upload Hero (Optional but good for thumbnail)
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

    # Nuclear option: 48 hours ago (Safe from all timezones)
    past_date = (datetime.utcnow() - timedelta(hours=48)).strftime("%Y-%m-%dT%H:%M:%S")
    
    payload = {
        "title": title,
        "content": content,
        "status": "publish",
        "date": past_date,
        "date_gmt": past_date,
        "slug": slug,
        "categories": [1], # Default category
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
    print("!!! V10.4 START !!!")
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
        if len(raw) < 500: raw = f"Detailed guide on {topic}."
        
        # Generate
        en_body, ko_body, meta = generate_blog_content(client, topic, raw)
        
        t_en = meta.get("title_en", f"Guide to {topic}")
        t_ko = meta.get("title_ko", "가이드")
        final_title = f"{clean_title(t_en)} — {clean_title(t_ko)}"
        logs.append(f"Title: {final_title}")
        
        # Assemble
        css = "font-family: 'Helvetica Neue', Arial, sans-serif; font-size: 18px; line-height: 1.8; color: #333; word-break: keep-all;"
        
        full_html = f"""
        <div style="{css}">
            <div class='en-section' style="margin-bottom:60px;">{en_body}</div>
            <hr style="margin: 50px 0; border: 0; border-top: 1px solid #ccc;">
            <div class='ko-section' style="background: #fdfdfd; padding: 30px; border-radius: 15px; border: 1px solid #eee;">
                <h2 style="margin-top:0; color:#2c3e50;">🇰🇷 인사이트 (Korean)</h2>
                {ko_body}
            </div>
        </div>
        """
        
        # Inject Images (Clickable) & Products
        full_html = inject_visuals(full_html, topic, meta, src_link)
        
        # Hero Image (Clickable)
        hero_kw = meta.get("keywords", [topic])[0] if meta.get("keywords") else topic
        hero_url = generate_ai_image_url(hero_kw)
        
        hero_block = f"""
        <div style="margin-bottom:50px; text-align:center;">
            <a href="{src_link}" target="_blank" style="display:block; border:none;">
                <img src="{hero_url}" referrerpolicy="no-referrer" style="width:100%; border-radius:16px; box-shadow:0 10px 30px rgba(0,0,0,0.15);" alt="Hero">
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
                requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json={"chat_id": chat, "text": f"{icon} Deploy V10.4\n\n{msg}"}, timeout=10)
            except: pass
        sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
