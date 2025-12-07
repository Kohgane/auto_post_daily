# -*- coding: utf-8 -*-
"""
deploy_all.py — V9.9 (Visuals & Visibility Fix)
- IMAGES: Removed strict validation to prevent false negatives. Forces Pollinations AI.
- WP: Sets date to -24 hours to guarantee immediate visibility (Nuclear fix for Ghost Posts).
- CLICK: Explicitly wraps Hero & Body images in Anchor tags.
- BLOGGER: Improved CSS for readability.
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
# 2. CONFIGURATION
# ---------------------------------------------------------------------------
TOPICS = [
    "k-beauty", "k-cafe", "fashion", "book", "music", "movie",
    "blockchain", "economy", "it/tech", "global_affairs", "coffee",
    "photo", "travel", "health", "self_improvement"
]

MAX_FEED_ENTRIES = int(os.getenv("MAX_FEED_ENTRIES", "50"))
AD_PLACEHOLDER = """
<div style="margin: 40px 0; padding: 15px; background: #f0f0f0; text-align: center; border: 1px dashed #ccc; font-size: 0.85em; color: #666;">
    ADVERTISEMENT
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
    if not t: return "Daily Update"
    # Clean artifacts like "Title:", "Subject:", quotes
    t = re.sub(r'^(Title:|Subject:)\s*', '', t, flags=re.I)
    t = re.sub(r'^[#\s]+', '', t)
    return t.split("\n")[0].strip('"\' ')

def dedupe_combined_title(title):
    if not title: return ""
    parts = [p.strip() for p in re.split(r'\s+—\s+|\s+-\s+', title) if p.strip()]
    seen = set(); out = []
    for p in parts:
        if p.lower() not in seen:
            out.append(p); seen.add(p.lower())
    return ' — '.join(out)

def today_topic():
    offset = int(os.getenv("ROTATION_OFFSET") or "0")
    idx = int((time.time() + offset * 86400) / 86400) % len(TOPICS)
    t = TOPICS[idx]
    log(f"Selected Topic: {t}")
    return t

def get_feed_urls(topic):
    queries = [f"{topic} news", f"{topic} trends"]
    if topic == "self_improvement":
        queries = ["personal growth", "productivity hacks", "mindfulness", "success habits"]
    
    urls = []
    for q in queries:
        urls.append(f"https://news.google.com/rss/search?q={quote_plus(q)}&hl=en-US&gl=US&ceid=US:en")
    return urls

# ---------------------------------------------------------------------------
# 4. TELEGRAM NOTIFIER
# ---------------------------------------------------------------------------
def notify_telegram(title, message, success=True):
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat = os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat: return
    
    icon = "✅" if success else "❌"
    if len(message) > 3500: message = message[:3500] + "\n...[Log Truncated]"
    text = f"{icon} {title}\n\n{message}"
    
    try:
        requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json={"chat_id": chat, "text": text}, timeout=10)
    except: pass

# ---------------------------------------------------------------------------
# 5. IMAGE GENERATION (No Validation - Force AI)
# ---------------------------------------------------------------------------
def generate_ai_image_url(prompt):
    """
    Generates a Pollinations AI URL.
    Does NOT validate via request to prevent timeouts/false negatives.
    Adds random seed to ensure unique images every time.
    """
    # Random seed ensures every image is different
    seed = random.randint(1, 9999999)
    safe_prompt = quote_plus(f"{prompt} high quality detailed 4k")
    # Using specific width/height for better compatibility
    return f"https://image.pollinations.ai/prompt/{safe_prompt}?nologo=true&seed={seed}&width=1024&height=600"

# ---------------------------------------------------------------------------
# 6. CONTENT GENERATION
# ---------------------------------------------------------------------------
def crawl_feeds(topic):
    urls = get_feed_urls(topic)
    full_text = ""
    source_link = None
    
    for url in urls:
        try:
            feed = feedparser.parse(url)
            for entry in getattr(feed, 'entries', [])[:12]:
                link = getattr(entry, 'link', '')
                if not link: continue
                if not source_link: source_link = link
                
                text = ""
                try:
                    raw = trafilatura.fetch_url(link)
                    if raw: text = trafilatura.extract(raw)
                except: pass
                
                # Fallback to description if extraction fails
                if not text or len(text) < 200:
                    text = getattr(entry, 'summary', '') or getattr(entry, 'title', '')
                    text = BS(text, "html.parser").get_text()
                
                if len(text) > 100:
                    full_text += f"\nSOURCE: {getattr(entry,'title','')}\n{text[:2500]}\n"
            
            if len(full_text) > 2500: break
        except: continue
        
    return full_text, source_link

def generate_blog_content(client, topic, raw_text):
    # English Generation
    sys_prompt = "You are a top-tier blog editor. Create a highly engaging, detailed article."
    user_prompt = (
        f"TOPIC: {topic}\nSOURCE DATA:\n{raw_text[:40000]}\n\n"
        "INSTRUCTIONS:\n"
        "1. Title: Create a catchy title in 'English Title — Korean Title' format.\n"
        "2. Content: Write 2000+ words. Structure: Introduction -> 3 Deep Dive Sections -> Conclusion.\n"
        "3. Images: Insert [IMAGE_1], [IMAGE_2], [IMAGE_3] at relevant points.\n"
        "4. Ads: Insert [AD] placeholder twice.\n"
        "5. JSON: End with a JSON block: {\"products\": [\"item1\", \"item2\"...], \"keywords\": [\"kw1\", \"kw2\"...]}\n"
    )
    
    resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"system","content":sys_prompt}, {"role":"user","content":user_prompt}])
    en_text = resp.choices[0].message.content
    
    # Extract Metadata
    meta = {}
    try:
        m = re.search(r"```json\s*(\{.*?\})\s*```", en_text, flags=re.S)
        if m:
            meta = json.loads(m.group(1))
            en_text = en_text.replace(m.group(0), "")
    except: pass
    
    # Korean Translation (Rich)
    ko_prompt = (
        "Translate the following article into a **rich, friendly Korean blog post** (~해요 style).\n"
        "Do not summarize. Translate the full depth of the article.\n"
        "Add emojis to make it engaging.\n"
        f"TEXT:\n{en_text[:20000]}"
    )
    resp_ko = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":ko_prompt}])
    ko_text = resp_ko.choices[0].message.content
    
    return en_text, ko_text, meta

# ---------------------------------------------------------------------------
# 7. HTML PROCESSING & INJECTION
# ---------------------------------------------------------------------------
def inject_visuals(html, topic, meta, source_url):
    # 1. Images
    for i in range(1, 4):
        ph = f"[IMAGE_{i}]"
        if ph in html:
            kw = topic
            if "keywords" in meta and len(meta["keywords"]) >= i:
                kw = meta["keywords"][i-1]
            
            # Generate AI URL (No validation needed, just trust the URL)
            img_src = generate_ai_image_url(f"{kw} aesthetic wallpaper")
            
            # Clickable Image Block
            block = f"""
            <div style="margin: 30px 0; text-align: center;">
                <a href="{source_url}" target="_blank" style="display:block; cursor:pointer;">
                    <img src="{img_src}" alt="{kw}" style="width:100%; max-width:800px; border-radius:12px; display:block; margin:0 auto; box-shadow: 0 4px 10px rgba(0,0,0,0.1);">
                </a>
            </div>
            """
            html = html.replace(ph, block)
            
    # 2. Products
    products = meta.get("products", [])
    if not products and topic == "self_improvement":
        products = ["Mindfulness Journal", "Yoga Mat", "Aromatherapy Diffuser", "Smart Planner"]
    
    if products:
        prod_html = "<div style='margin-top:50px; padding:20px; border:1px solid #ddd; border-radius:10px; background:#fdfdfd;'>"
        prod_html += "<h3 style='text-align:center; margin-bottom:20px;'>🛍️ Recommended for You</h3>"
        
        for p in products[:5]:
            # Use generic keywords for products to ensure good AI images
            img_src = generate_ai_image_url(f"{p} product white background")
            p_safe = quote_plus(p)
            link_c = f"https://www.coupang.com/np/search?q={p_safe}"
            link_a = f"https://www.amazon.com/s?k={p_safe}"
            
            prod_html += f"""
            <div style='display:flex; gap:15px; margin-bottom:15px; align-items:center; background:#fff; padding:10px; border-radius:8px; box-shadow:0 2px 5px rgba(0,0,0,0.05);'>
                <a href='{link_c}' target='_blank' style="flex-shrink:0;">
                    <img src='{img_src}' style='width:80px; height:80px; object-fit:cover; border-radius:8px;'>
                </a>
                <div style='flex:1;'>
                    <div style="font-weight:bold; font-size:1.1em; margin-bottom:5px;">{p}</div>
                    <div style="font-size:0.9em;">
                        <a href='{link_c}' target='_blank' style='color:#d11; font-weight:bold; text-decoration:none; margin-right:10px;'>🚀 Coupang</a>
                        <a href='{link_a}' target='_blank' style='color:#f90; font-weight:bold; text-decoration:none;'>🛒 Amazon</a>
                    </div>
                </div>
            </div>"""
        prod_html += "</div>"
        html += prod_html
        
    # 3. Ads
    html = html.replace("[AD]", AD_PLACEHOLDER)
    
    return html

def make_all_clickable(html, source_url):
    """Wraps text paragraphs in anchors."""
    if not html or not source_url: return html
    try:
        soup = BS(html, "html.parser")
        for p in soup.find_all("p"):
            if p.find("a"): continue # Don't double link
            text = p.get_text(strip=True)
            if not text: continue
            
            new_a = soup.new_tag("a", href=source_url, target="_blank", rel="noopener noreferrer")
            new_a['style'] = "text-decoration:none; color:inherit; display:block; cursor:pointer;"
            new_a.extend(p.contents)
            p.clear()
            p.append(new_a)
        return str(soup)
    except: return html

# ---------------------------------------------------------------------------
# 8. MAIN PIPELINE
# ---------------------------------------------------------------------------
def main():
    print("!!! V9.9 START !!!")
    logs = []
    success = False
    wp_link = "-"
    blog_link = "-"
    
    try:
        # 1. Env & Setup
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key: raise Exception("Missing OPENAI_API_KEY")
        client = openai.OpenAI(api_key=api_key)
        
        topic = today_topic()
        logs.append(f"Topic: {topic}")
        
        # 2. Crawl
        raw_text, src_link = crawl_feeds(topic)
        if not src_link: src_link = "https://news.google.com"
        if len(raw_text) < 500: raw_text = f"Write about {topic} trends and news."
        
        # 3. Generate
        en_body, ko_body, meta = generate_blog_content(client, topic, raw_text)
        
        # 4. Title Parsing
        first_line = en_body.strip().split("\n")[0]
        # Clean up header tags if LLM included them
        first_line = re.sub(r'<[^>]+>', '', first_line)
        
        if "—" in first_line: 
            final_title = clean_title(first_line)
        else:
            t_en = meta.get("title_en", first_line)
            t_ko = meta.get("title_ko", "뉴스 업데이트")
            final_title = f"{clean_title(t_en)} — {clean_title(t_ko)}"
            
        logs.append(f"Title: {final_title}")
        
        # 5. HTML Assembly (CSS for Readability)
        # Line-height 1.8, Font-size 18px for readability on Blogger/Mobile
        full_html = f"""
        <div style="font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif; line-height: 1.8; font-size: 18px; color: #333; word-break: keep-all;">
            <div class='en-content'>{en_body}</div>
            <hr style="margin: 50px 0; border-top: 2px solid #eee;">
            <div class='ko-content' style="background: #f9fbff; padding: 25px; border-radius: 15px;">
                <h3 style="margin-top:0;">🇰🇷 한국어 번역 및 요약</h3>
                {ko_body}
            </div>
        </div>
        """
        
        # 6. Inject Assets
        full_html = inject_visuals(full_html, topic, meta, src_link)
        full_html = make_all_clickable(full_html, src_link)
        
        # Hero Image (Force AI)
        hero_url = generate_ai_image_url(f"{topic} aesthetic wallpaper")
        hero_block = f"""
        <div style="margin-bottom:40px;">
            <a href="{src_link}" target="_blank" style="display:block; cursor:pointer;">
                <img src="{hero_url}" style="width:100%; border-radius:15px; display:block; box-shadow: 0 4px 15px rgba(0,0,0,0.1);" alt="Hero Image">
            </a>
        </div>
        """
        full_html = hero_block + full_html
        
        # 7. Save
        slug = slugify(final_title)[:60]
        os.makedirs("out", exist_ok=True)
        with open(f"out/{slug}.html", "w", encoding="utf-8") as f: f.write(full_html)
        logs.append(f"Saved: out/{slug}.html")
        
        # 8. Publish
        if os.getenv("APPLY", "false").lower() == "true":
            from publishers.wordpress_rest import publish as wp_publish
            wp_site = os.getenv("WP_SITE_URL")
            wp_user = os.getenv("WP_USERNAME")
            wp_pass = os.getenv("WP_APP_PASSWORD")
            
            if wp_site:
                # WP Ghost Post Fix: Date set to YESTERDAY (-24 hours)
                past_date = (datetime.utcnow() - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%S")
                
                res = wp_publish(
                    wp_site, wp_user, wp_pass,
                    final_title, full_html,
                    hero_image_url=hero_url, # Pass to set Featured Image
                    slug=slug,
                    categories=[1],
                    date_gmt=past_date, # Nuclear option for visibility
                    status='publish'
                )
                wp_link = res.get("link", "-")
                logs.append(f"WP: {wp_link}")
            
            # Blogger
            bid = os.getenv("BLOGGER_BLOG_ID")
            if bid:
                try:
                    from publishers.blogger_v3 import publish as bl_publish
                    bres = bl_publish(bid, final_title, full_html, is_draft=False, labels=[topic])
                    blog_link = bres.get("url", "-")
                    logs.append(f"Blog: {blog_link}")
                except Exception as be: logs.append(f"Blog Err: {be}")
                
            success = True
        else:
            logs.append("Dry-Run Mode")
            success = True
            
    except Exception as e:
        logs.append(f"CRASH: {traceback.format_exc()}")
        success = False
        
    finally:
        notify_telegram(f"[{'SUCCESS' if success else 'FAIL'}] Deploy V9.9", "\n".join(logs[-10:]), success)
        sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
