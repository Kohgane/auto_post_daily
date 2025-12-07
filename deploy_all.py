# -*- coding: utf-8 -*-
"""
deploy_all.py — V10.4 (Final Corrective Action)
- LINK: Text is NO LONGER clickable. Only images link to source.
- WP: Uploads Hero Image to WP Media Library to ensure Thumbnail visibility in lists.
- WP: Sets date to 'NOW' (not past) to appear at the top of the list.
- CONTENT: Forced HTML structure (H2, UL, BR) for distinct paragraphs.
- IMAGES: Simplified Pollinations prompts for stability.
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
<div style="margin: 60px 0; padding: 20px; background: #fdfdfd; border: 1px solid #eee; border-radius: 8px; text-align: center;">
    <span style="font-size: 0.8em; color: #ccc;">SPONSORED</span>
    <br>[AD_SLOT]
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
    # Remove common prefixes
    t = re.sub(r'^(Title:|Subject:|Breaking:|Daily News|Update:)\s*', '', t, flags=re.I)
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
        queries = ["personal development", "life hacks", "mindfulness", "productivity"]
    
    return [f"https://news.google.com/rss/search?q={quote_plus(q)}&hl=en-US&gl=US&ceid=US:en" for q in queries]

# ---------------------------------------------------------------------------
# 4. TELEGRAM
# ---------------------------------------------------------------------------
def notify_telegram(title, message, success=True):
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat = os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat: return
    
    icon = "✅" if success else "❌"
    if len(message) > 3000: message = message[:3000] + "\n...(Log Truncated)"
    
    try:
        requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat, "text": f"{icon} {title}\n\n{message}"},
            timeout=10
        )
    except: pass

# ---------------------------------------------------------------------------
# 5. IMAGE GENERATION
# ---------------------------------------------------------------------------
def generate_ai_image_url(prompt):
    """
    Generates a Pollinations URL.
    """
    seed = random.randint(1, 999999)
    # Simplify prompt to avoid URL breaking characters
    clean_prompt = re.sub(r'[^\w\s]', '', prompt)[:80] 
    safe_prompt = quote_plus(f"{clean_prompt} 4k aesthetic")
    return f"https://image.pollinations.ai/prompt/{safe_prompt}?nologo=true&seed={seed}&width=1024&height=600"

# ---------------------------------------------------------------------------
# 6. CONTENT GENERATION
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
                
                text = ""
                try:
                    if trafilatura:
                        raw = trafilatura.fetch_url(link)
                        if raw: text = trafilatura.extract(raw)
                except: pass
                
                if not text:
                    text = getattr(entry, 'summary', '') or getattr(entry, 'title', '')
                    text = BS(text, "html.parser").get_text()
                
                if len(text) > 150:
                    full_text += f"\nTITLE: {getattr(entry,'title','')}\nTEXT: {text[:2000]}\n"
            
            if len(full_text) > 4000: break
        except: continue
        
    return full_text, source_link

def generate_blog_content(client, topic, raw_text):
    log("Generating Structured Content...")
    
    context = ""
    if topic == "self_improvement":
        context = "Focus on mental clarity, success habits, and practical life advice."

    # English Structure
    sys_prompt = "You are a professional blog editor."
    user_prompt = (
        f"TOPIC: {topic}\n{context}\nSOURCE:\n{raw_text[:45000]}\n\n"
        "INSTRUCTIONS:\n"
        "1. **Title**: Specific and Catchy (English — Korean). No 'Daily News'.\n"
        "2. **Length**: 2000+ words.\n"
        "3. **Structure**: \n"
        "   - **Introduction**: Engaging hook.\n"
        "   - **Section 1**: [IMAGE_1] Heading (<h2>). Content.\n"
        "   - **Section 2**: [IMAGE_2] Heading (<h2>). Content.\n"
        "   - **Section 3**: [IMAGE_3] Heading (<h2>). Content.\n"
        "   - **Conclusion**: Final thoughts.\n"
        "4. **Formatting**: Use **<ul>** for lists. Use **<b>** for emphasis.\n"
        "5. **JSON**: End with `{\"title_en\":\"...\", \"title_ko\":\"...\", \"keywords\":[\"k1\",\"k2\"], \"products\":[\"p1\",\"p2\"]}`."
    )
    
    resp = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role":"system","content":sys_prompt}, {"role":"user","content":user_prompt}],
        max_tokens=4500
    )
    en_text = resp.choices[0].message.content
    
    meta = {}
    try:
        m = re.search(r"```json\s*(\{.*?\})\s*```", en_text, flags=re.S)
        if m:
            meta = json.loads(m.group(1))
            en_text = en_text.replace(m.group(0), "")
    except: pass
    
    # Korean Rewrite
    ko_prompt = (
        "Rewrite the following text into **Fluent, Natural Korean**.\n"
        "Style: Professional Essay / Column.\n"
        "Requirements:\n"
        "- Use **<h2>** tags for section headers.\n"
        "- Use **<p>** for paragraphs. **Add <br><br>** between paragraphs to ensure spacing.\n"
        "- Do not use headers like 'Summary'. Write it as a full article.\n"
        "- Use polite tone (~해요).\n"
        f"TEXT:\n{en_text[:25000]}"
    )
    
    resp_ko = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role":"user","content":ko_prompt}],
        max_tokens=4500
    )
    ko_text = resp_ko.choices[0].message.content
    
    return en_text, ko_text, meta

# ---------------------------------------------------------------------------
# 7. INJECTIONS
# ---------------------------------------------------------------------------
def inject_assets(html, topic, meta, source_url):
    # 1. Body Images
    for i in range(1, 4):
        if f"[IMAGE_{i}]" in html:
            kw = meta.get("keywords", [topic])[i-1] if meta.get("keywords") else topic
            img_src = generate_ai_image_url(f"{kw} aesthetic")
            
            # Clickable Image -> Source
            block = f"""
            <div style="margin: 40px 0; text-align: center;">
                <a href="{source_url}" target="_blank" style="display:block; cursor:pointer;">
                    <img src="{img_src}" alt="{kw}" width="100%" style="width:100%; max-width:800px; border-radius:15px; display:block; margin:0 auto; box-shadow: 0 8px 20px rgba(0,0,0,0.1);" referrerpolicy="no-referrer">
                </a>
            </div>
            """
            html = html.replace(f"[IMAGE_{i}]", block)
            
    # 2. Products (Coupang/Amazon Split)
    prods = meta.get("products", [])
    if not prods: prods = [f"{topic} Essential", "Best Seller"]
    
    if prods:
        p_html = """
        <div style="margin-top:60px; padding:30px; background:#fff; border:1px solid #e0e0e0; border-radius:12px;">
            <h3 style="text-align:center; margin-bottom:30px; color:#333;">🛍️ Recommended Picks</h3>
        """
        
        for p in prods[:5]:
            img_c = generate_ai_image_url(f"{p} product red")
            img_a = generate_ai_image_url(f"{p} product orange")
            
            safe_p = quote_plus(p)
            link_c = f"https://www.coupang.com/np/search?q={safe_p}"
            link_a = f"https://www.amazon.com/s?k={safe_p}"
            
            row = f"""
            <div style="display:flex; flex-wrap:wrap; gap:20px; margin-bottom:25px; padding-bottom:25px; border-bottom:1px dashed #eee; align-items:center;">
                <div style="flex:1; min-width:200px;">
                    <div style="font-weight:bold; font-size:1.1em; margin-bottom:5px;">{p}</div>
                    <div style="font-size:0.9em; color:#666;">Compare prices below:</div>
                </div>
                <div style="display:flex; gap:15px;">
                    <a href="{link_c}" target="_blank" style="text-align:center; text-decoration:none;">
                        <img src="{img_c}" referrerpolicy="no-referrer" style="width:80px; height:80px; object-fit:cover; border-radius:10px; border:2px solid #eee;">
                        <div style="color:#d11; font-size:0.8em; font-weight:bold; margin-top:5px;">COUPANG</div>
                    </a>
                    <a href="{link_a}" target="_blank" style="text-align:center; text-decoration:none;">
                        <img src="{img_a}" referrerpolicy="no-referrer" style="width:80px; height:80px; object-fit:cover; border-radius:10px; border:2px solid #eee;">
                        <div style="color:#f90; font-size:0.8em; font-weight:bold; margin-top:5px;">AMAZON</div>
                    </a>
                </div>
            </div>
            """
            p_html += row
        p_html += "</div>"
        html += p_html
        
    return html.replace("[AD]", AD_PLACEHOLDER)

# ---------------------------------------------------------------------------
# 8. WP DIRECT PUBLISH (WITH MEDIA UPLOAD)
# ---------------------------------------------------------------------------
def direct_wp_publish(site, user, pw, title, content, slug, hero_url):
    """
    Uploads Hero Image -> Gets ID -> Creates Post with 'featured_media'.
    Sets date to NOW (UTC) to appear at top of list.
    """
    # 1. Upload Hero Image
    featured_id = 0
    try:
        log("Uploading Hero Image to WP...")
        media_ep = f"{site.rstrip('/')}/wp-json/wp/v2/media"
        
        # Download image data first
        img_data = requests.get(hero_url, timeout=15).content
        
        headers = {
            "Content-Disposition": f'attachment; filename="hero_{int(time.time())}.jpg"',
            "Authorization": "Basic " + base64.b64encode(f"{user}:{pw}".encode()).decode(),
            "Content-Type": "image/jpeg"
        }
        m_res = requests.post(media_ep, headers=headers, data=img_data, timeout=30)
        
        if m_res.status_code == 201:
            featured_id = m_res.json().get("id")
            log(f"Hero Image Uploaded. ID: {featured_id}")
        else:
            log(f"Hero Upload Failed: {m_res.status_code} {m_res.text[:100]}")
    except Exception as e:
        log(f"Hero Upload Error: {e}")

    # 2. Create Post
    # Set date to NOW (UTC) to be "fresh". 
    # If WP settings are correct, this puts it at the top.
    now_date = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%S")
    
    endpoint = f"{site.rstrip('/')}/wp-json/wp/v2/posts"
    payload = {
        "title": title,
        "content": content,
        "status": "publish",
        "date_gmt": now_date, # Use GMT now
        "slug": slug,
        "categories": [1]
    }
    if featured_id > 0:
        payload["featured_media"] = featured_id
    
    headers = {
        "Authorization": "Basic " + base64.b64encode(f"{user}:{pw}".encode()).decode(),
        "Content-Type": "application/json"
    }
    
    log("Creating WP Post...")
    resp = requests.post(endpoint, headers=headers, json=payload, timeout=30)
    
    if resp.status_code in [200, 201]:
        return resp.json().get("link")
    else:
        raise Exception(f"WP Publish Failed: {resp.text[:300]}")

# ---------------------------------------------------------------------------
# 9. MAIN
# ---------------------------------------------------------------------------
def main():
    print("!!! V10.4 STARTED !!!")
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
        
        # 1. Crawl
        raw, src = crawl_feeds(topic)
        if not src: src = "https://news.google.com"
        if len(raw) < 500: raw = f"Latest insights on {topic}"
        
        # 2. Generate
        en, ko, meta = generate_blog_content(client, topic, raw)
        
        t_en = meta.get("title_en", f"{topic} Update")
        t_ko = meta.get("title_ko", "인사이트")
        final_title = f"{clean_title(t_en)} — {clean_title(t_ko)}"
        logs.append(f"Title: {final_title}")
        
        # 3. Assemble
        # Note: NO text clickability here. Only Images will be links.
        style = "font-family: 'Helvetica Neue', sans-serif; font-size: 18px; line-height: 1.8; color: #333; word-break: keep-all;"
        
        full_html = f"""
        <div style="{style}">
            <div class='en'>{en}</div>
            <hr style="margin: 60px 0; border-top: 1px solid #ddd;">
            <div class='ko' style="padding: 30px; background: #f4f8fb; border-radius: 15px;">
                <h2 style="margin-top:0; color:#2c3e50;">🇰🇷 한국어 인사이트</h2>
                {ko}
            </div>
        </div>
        """
        
        # 4. Inject Images & Products
        full_html = inject_assets(full_html, topic, meta, src)
        
        # Hero
        hero_url = generate_ai_image_url(f"{topic} wallpaper")
        # Hero is Clickable -> Source
        hero_block = f"""
        <div style="margin-bottom:50px; text-align:center;">
            <a href="{src}" target="_blank" style="display:block; cursor:pointer;">
                <img src="{hero_url}" width="100%" style="width:100%; border-radius:15px; display:block; box-shadow:0 10px 30px rgba(0,0,0,0.15);" alt="Hero" referrerpolicy="no-referrer">
            </a>
        </div>
        """
        full_html = hero_block + full_html
        
        # 5. Save
        slug = slugify(final_title)[:60]
        os.makedirs("out", exist_ok=True)
        with open(f"out/{slug}.html", "w", encoding="utf-8") as f: f.write(full_html)
        logs.append(f"Saved: out/{slug}.html")
        
        # 6. Publish
        if os.getenv("APPLY", "false").lower() == "true":
            # WP
            wp_site = os.getenv("WP_SITE_URL")
            wp_user = os.getenv("WP_USERNAME")
            wp_pass = os.getenv("WP_APP_PASSWORD")
            
            if wp_site:
                try:
                    wp_link = direct_wp_publish(wp_site, wp_user, wp_pass, final_title, full_html, slug, hero_url)
                    logs.append(f"WP: {wp_link}")
                except Exception as e:
                    logs.append(f"WP Err: {e}")
            
            # Blogger
            bid = os.getenv("BLOGGER_BLOG_ID")
            if bid:
                try:
                    from publishers.blogger_v3 import publish as bl_publish
                    bres = bl_publish(bid, final_title, full_html, is_draft=False, labels=[topic])
                    blog_link = bres.get("url", "-")
                    logs.append(f"Blog: {blog_link}")
                except Exception as e: logs.append(f"Blog Err: {e}")
                
            success = True
        else:
            logs.append("Dry-Run.")
            success = True
            
    except Exception as e:
        logs.append(f"CRASH: {traceback.format_exc()}")
        success = False
        
    finally:
        msg = "\n".join(logs[-12:])
        notify_telegram(f"[{'SUCCESS' if success else 'FAIL'}] Deploy V10.4", msg, success)
        sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
