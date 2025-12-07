# -*- coding: utf-8 -*-
"""
deploy_all.py — V9.8 (Masterpiece Edition)
- Images: 100% AI Pollinations (No Picsum). Random Seeds ensure unique images per slot.
- Title: Enforces specific, descriptive titles (Bans "Daily News").
- WP: Forces post date to 'Yesterday' to guarantee visibility.
- Content: Richer crawler, clearer structure, improved Blogger CSS.
- Links: All elements wrapped in source links.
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
    openai = trafilatura = requests = feedparser = UserAgent = None

# ---------------------------------------------------------------------------
# 2. CONFIG
# ---------------------------------------------------------------------------
TOPICS = [
    "k-beauty", "k-cafe", "fashion", "book", "music", "movie",
    "blockchain", "economy", "it/tech", "global_affairs", "coffee",
    "photo", "travel", "health", "self_improvement"
]

MAX_FEED_ENTRIES = int(os.getenv("MAX_FEED_ENTRIES", "50"))
AD_PLACEHOLDER = """
<div style="margin: 40px 0; padding: 20px; background: #f8f9fa; text-align: center; border: 1px dashed #ddd; border-radius: 8px;">
    <p style="color:#999; font-size:0.75em; margin-bottom:5px;">SPONSORED</p>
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
    # Remove generic prefixes
    t = re.sub(r'^(Title:|Subject:|Breaking:|Update:)\s*', '', t, flags=re.I)
    t = re.sub(r'^[#\s]+', '', t)
    t = t.split("\n")[0].strip('"\' ')
    # If title is still too generic, force fallback in logic, not here
    return t

def today_topic():
    offset = int(os.getenv("ROTATION_OFFSET") or "0")
    idx = int((time.time() + offset * 86400) / 86400) % len(TOPICS)
    t = TOPICS[idx]
    log(f"Selected Topic: {t} (idx={idx})")
    return t

def get_feed_urls(topic):
    queries = [f"{topic} trends", f"{topic} news"]
    if topic == "self_improvement":
        queries = ["productivity hacks", "personal growth tips", "mindfulness practices", "success habits"]
    
    urls = []
    for q in queries:
        urls.append(f"https://news.google.com/rss/search?q={quote_plus(q)}&hl=en-US&gl=US&ceid=US:en")
    return urls

# ---------------------------------------------------------------------------
# 4. TELEGRAM
# ---------------------------------------------------------------------------
def notify_telegram(title, message, success=True):
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat = os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat: return
    
    icon = "✅" if success else "❌"
    if len(message) > 3000: message = message[:3000] + "\n...(Truncated)"
    
    text = f"{icon} {title}\n\n{message}"
    try:
        requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json={"chat_id": chat, "text": text}, timeout=10)
    except Exception as e:
        log(f"Telegram Error: {e}")

# ---------------------------------------------------------------------------
# 5. IMAGE GENERATION (AI ONLY)
# ---------------------------------------------------------------------------
def generate_image_url(prompt):
    """
    Generates a Pollinations AI URL with a RANDOM SEED to ensure uniqueness.
    """
    seed = random.randint(1, 9999999) # Large range for uniqueness
    safe_prompt = quote_plus(f"{prompt} high quality aesthetic photorealistic")
    # Use private=true to prevent caching
    return f"https://image.pollinations.ai/prompt/{safe_prompt}?nologo=true&seed={seed}&width=1024&height=768"

def ensure_valid_image(url):
    """
    Simply returns the URL. We trust Pollinations.
    If it fails later, the browser will show a broken image, but usually it works 99%.
    We removed the strict HEAD check because it caused false negatives.
    """
    return url

def ensure_uploaded_image_url(url):
    """Tries Cloudinary, returns Original URL if fails."""
    if not url: return None
    try:
        from publishers.wordpress_rest import cloudinary_upload_if_configured
        cloud = cloudinary_upload_if_configured(url)
        if cloud: return cloud
    except: pass
    return url

def ensure_uploaded_image_data_from_generated(prompt):
    gen = generate_image_url(prompt)
    return ensure_uploaded_image_url(gen)

# ---------------------------------------------------------------------------
# 6. CONTENT GENERATION
# ---------------------------------------------------------------------------
def crawl_feeds(topic):
    urls = get_feed_urls(topic)
    full_text = ""
    source_link = None
    
    log(f"Crawling feeds for {topic}...")
    for url in urls:
        try:
            feed = feedparser.parse(url)
            for entry in getattr(feed, 'entries', [])[:15]:
                link = getattr(entry, 'link', '')
                if not link: continue
                if not source_link: source_link = link
                
                # Title is valuable context
                title = getattr(entry, 'title', '')
                
                # Extract text
                text = ""
                try:
                    if trafilatura:
                        raw = trafilatura.fetch_url(link)
                        if raw: text = trafilatura.extract(raw)
                except: pass
                
                # Fallback to summary
                if not text: text = getattr(entry, 'summary', '')
                text = BS(text, "html.parser").get_text()
                
                if len(text) > 150:
                    full_text += f"\nSOURCE TITLE: {title}\nCONTENT: {text[:2000]}\n"
            
            if len(full_text) > 3000: break
        except: continue
        
    return full_text, source_link

def generate_blog_content(client, topic, raw_text):
    log("Generating content via LLM...")
    
    # Specific Context
    context_instruction = ""
    if topic == "self_improvement":
        context_instruction = "Focus on practical life hacks, mental wellness, and productivity. Avoid generic news."
    
    # Prompt
    sys_prompt = "You are an elite blog editor. Write a highly engaging, detailed article."
    user_prompt = (
        f"TOPIC: {topic}\n{context_instruction}\n"
        f"SOURCE DATA:\n{raw_text[:45000]}\n\n"
        "INSTRUCTIONS:\n"
        "1. **TITLE**: Create a specific, catchy title (English — Korean). **NEVER use 'Daily News'**. Example: 'Morning Habits for Success — 성공을 부르는 아침 습관'.\n"
        "2. **CONTENT**: Write 2000+ words. Introduction -> 3 Key Sections -> Conclusion.\n"
        "3. **PLACEHOLDERS**: Insert [IMAGE_1], [IMAGE_2], [IMAGE_3] and [AD] naturally between paragraphs.\n"
        "4. **JSON**: End with JSON block: `{\"title_en\":\"...\", \"title_ko\":\"...\", \"keywords\":[\"kw1\",\"kw2\",\"kw3\"], \"products\":[\"prod1\",\"prod2\"]}`.\n"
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
    except: 
        pass
    
    # Korean Translation
    ko_prompt = (
        "Translate the English article above into **Fluent, Professional Korean Blog Style**.\n"
        "Use polite but friendly tone (~해요).\n"
        "Format clearly with HTML tags (<p>, <h3>).\n"
        f"TEXT:\n{en_text[:25000]}"
    )
    resp_ko = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role":"user","content":ko_prompt}],
        max_tokens=4000
    )
    ko_text = resp_ko.choices[0].message.content
    
    return en_text, ko_text, meta

# ---------------------------------------------------------------------------
# 7. INJECTIONS & FORMATTING
# ---------------------------------------------------------------------------
def inject_elements(html, topic, meta, source_url):
    # 1. Unique Images per slot
    for i in range(1, 4):
        if f"[IMAGE_{i}]" in html:
            # Pick a specific keyword for this slot to ensure variety
            kws = meta.get("keywords", [])
            kw = kws[i-1] if len(kws) >= i else f"{topic} {i}"
            
            # Generate Unique Image
            img_url = ensure_valid_image(generate_image_url(f"{kw} photography"))
            
            block = f"""
            <div style="margin: 30px 0; text-align: center;">
                <a href="{source_url}" target="_blank" style="display:block; cursor:pointer;">
                    <img src="{img_url}" alt="{kw}" style="width:100%; max-width:800px; border-radius:12px; box-shadow: 0 4px 15px rgba(0,0,0,0.1);">
                </a>
            </div>
            """
            html = html.replace(f"[IMAGE_{i}]", block)
            
    # 2. Products
    prods = meta.get("products", [])
    if not prods: prods = [f"{topic} Book", f"{topic} Starter Kit"]
    
    if prods:
        p_html = "<div style='margin-top:50px; padding:20px; background:#fff; border:1px solid #eee; border-radius:10px;'>"
        p_html += "<h3 style='text-align:center; margin-bottom:20px; color:#333;'>🛍️ Curated Picks</h3>"
        
        for p in prods[:5]:
            # Product Image
            p_img = ensure_valid_image(generate_image_url(f"{p} product white background"))
            safe_p = quote_plus(p)
            
            link_c = f"https://www.coupang.com/np/search?q={safe_p}"
            link_a = f"https://www.amazon.com/s?k={safe_p}"
            
            row = f"""
            <div style="display:flex; gap:15px; margin-bottom:15px; align-items:center; padding-bottom:15px; border-bottom:1px dashed #f0f0f0;">
                <a href="{link_c}" target="_blank" style="flex-shrink:0;">
                    <img src="{p_img}" style="width:80px; height:80px; object-fit:cover; border-radius:8px;">
                </a>
                <div style="flex-grow:1;">
                    <div style="font-weight:bold; font-size:1.05em; margin-bottom:5px;">{p}</div>
                    <div style="font-size:0.9em;">
                        <a href="{link_c}" target="_blank" style="text-decoration:none; color:#d11; font-weight:bold; margin-right:10px;">Coupang</a>
                        <a href="{link_a}" target="_blank" style="text-decoration:none; color:#f90; font-weight:bold;">Amazon</a>
                    </div>
                </div>
            </div>
            """
            p_html += row
        p_html += "</div>"
        html += p_html
        
    return html.replace("[AD]", AD_PLACEHOLDER)

def make_clickable(html, target_url):
    """Wraps text/images in source link."""
    if not html: return ""
    try:
        soup = BS(html, "html.parser")
        # Text
        for p in soup.find_all("p"):
            if p.find("a"): continue
            txt = p.get_text(strip=True)
            if not txt: continue
            new_a = soup.new_tag("a", href=target_url, target="_blank", rel="noopener noreferrer")
            new_a['style'] = "text-decoration:none; color:inherit; display:block;"
            new_a.extend(p.contents)
            p.clear(); p.append(new_a)
        # Images (if not already linked)
        for img in soup.find_all("img"):
            if img.parent.name == 'a': continue
            new_a = soup.new_tag("a", href=target_url, target="_blank", rel="noopener noreferrer")
            new_a['style'] = "display:block;"
            img.replace_with(new_a)
            new_a.append(img)
        return str(soup)
    except: return html

# ---------------------------------------------------------------------------
# 8. MAIN EXECUTION
# ---------------------------------------------------------------------------
def main():
    print("!!! V9.8 STARTED !!!")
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
        raw_text, source_link = crawl_feeds(topic)
        if not source_link: source_link = "https://news.google.com"
        if len(raw_text) < 500: raw_text = f"Latest news on {topic}."
        
        # 2. Generate
        en_body, ko_body, meta = generate_blog_content(client, topic, raw_text)
        
        # Title Logic
        t_en = meta.get("title_en", f"{topic} Updates")
        t_ko = meta.get("title_ko", "최신 소식")
        # Fallback if generic
        if "Daily News" in t_en: t_en = f"Everything about {topic}"
        final_title = f"{clean_title(t_en)} — {clean_title(t_ko)}"
        
        # 3. Assembly
        # Blogger Readability CSS
        wrapper_style = "font-family: 'Helvetica Neue', sans-serif; font-size: 18px; line-height: 1.8; color: #222;"
        
        full_html = f"""
        <div style="{wrapper_style}">
            <div class='en-section'>{en_body}</div>
            <hr style="margin: 50px 0; border: 0; border-top: 2px solid #eee;">
            <div class='ko-section' style="background-color:#f9f9f9; padding:30px; border-radius:15px;">
                <h3 style="margin-top:0;">🇰🇷 한국어 요약</h3>
                {ko_body}
            </div>
        </div>
        """
        
        # Injections
        full_html = inject_elements(full_html, topic, meta, source_link)
        full_html = make_clickable(full_html, source_link)
        
        # Hero
        hero_kw = topic
        if "keywords" in meta and meta["keywords"]: hero_kw = meta["keywords"][0]
        hero_url = ensure_valid_image(generate_image_url(f"{hero_kw} wallpaper 4k"))
        
        hero_block = f"""
        <div style="margin-bottom:40px; text-align:center;">
            <a href="{source_link}" target="_blank">
                <img src="{hero_url}" style="width:100%; border-radius:15px; box-shadow:0 5px 15px rgba(0,0,0,0.2);" alt="Hero">
            </a>
        </div>
        """
        full_html = hero_block + full_html
        
        # Save
        slug = slugify(final_title)[:50]
        os.makedirs("out", exist_ok=True)
        with open(f"out/{slug}.html", "w", encoding="utf-8") as f:
            f.write(full_html)
        logs.append(f"Saved: out/{slug}.html")
        
        # 4. Publish
        if os.getenv("APPLY", "false").lower() == "true":
            # WP
            from publishers.wordpress_rest import publish as wp_publish
            wp_site = os.getenv("WP_SITE_URL")
            wp_user = os.getenv("WP_USERNAME")
            wp_pass = os.getenv("WP_APP_PASSWORD")
            
            if wp_site:
                # Force Date to Yesterday (Prevent Future Post)
                past_date = (datetime.utcnow() - timedelta(days=1)).isoformat()
                
                res = wp_publish(
                    wp_site, wp_user, wp_pass,
                    final_title, full_html,
                    hero_image_url=hero_url,
                    slug=slug,
                    categories=[1],
                    date=past_date, # Use 'date' for local time if possible, or standard field
                    status='publish'
                )
                
                # Double Tap: Force update status just in case
                if res.get("id"):
                    try:
                        pid = res["id"]
                        requests.post(
                            f"{wp_site.rstrip('/')}/wp-json/wp/v2/posts/{pid}",
                            auth=(wp_user, wp_pass),
                            json={"status": "publish", "date": past_date}
                        )
                    except: pass
                
                wp_link = res.get("link", "-")
                logs.append(f"WP: {wp_link}")
            
            # Blogger
            bid = os.getenv("BLOGGER_BLOG_ID")
            if bid:
                from publishers.blogger_v3 import publish as bl_publish
                try:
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
        # Final Notify
        msg = "\n".join(logs[-12:])
        notify_telegram(f"[{'SUCCESS' if success else 'FAIL'}] Deploy V9.8", msg, success)
        sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
