# -*- coding: utf-8 -*-
"""
deploy_all.py — V9.5 (Crash Fixed & WP Visibility Boost)
- FIX: Defined missing 'clean_title' function to prevent NameError.
- FIX: WP Date set to 60 mins ago to ensure instant visibility (avoids 'Scheduled' status).
- FIX: Added cache-buster to WP links in logs to help verifying in Chrome.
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
# 1. IMPORTS & SETUP
# ---------------------------------------------------------------------------
try:
    import openai
    import trafilatura
    import requests
    import feedparser
    from fake_useragent import UserAgent
except ImportError:
    print("[SYS] Libraries missing. Please pip install requirements.")
    openai = trafilatura = requests = feedparser = UserAgent = None

# Topics & Config
TOPICS = [
    "k-beauty", "k-cafe", "fashion", "book", "music", "movie",
    "blockchain", "economy", "it/tech", "global_affairs", "coffee",
    "photo", "travel", "health", "self_improvement"
]

MAX_FEED_ENTRIES = int(os.getenv("MAX_FEED_ENTRIES", "50"))
# 광고 슬롯 (본문 중간 삽입용)
AD_PLACEHOLDER = """
<div style="margin: 40px 0; padding: 20px; background: #f4f4f4; text-align: center; border: 1px dashed #ccc;">
    <p style="color:#888; font-size:0.8em;">ADVERTISEMENT</p>
    [AD_SLOT]
</div>
"""

# ---------------------------------------------------------------------------
# 2. CORE UTILITIES
# ---------------------------------------------------------------------------
def log(*args, **kwargs):
    try: print("[DBG]", *args, **kwargs)
    except: pass

def get_header():
    try: return {"User-Agent": UserAgent().random}
    except: return {"User-Agent": "Mozilla/5.0"}

def clean_title(t):
    """Cleans up title string from LLM artifacts."""
    if not t: return "Daily News Update"
    # Remove "Title:" prefixes often output by LLMs
    t = re.sub(r'^(Title:|Subject:)\s*', '', t, flags=re.I)
    # Remove hashtags
    t = re.sub(r'^[#\s]+', '', t)
    # Take first line only
    t = t.split("\n")[0]
    # Strip quotes
    return t.strip('"\' ')

def today_topic():
    offset = int(os.getenv("ROTATION_OFFSET") or "0")
    # Time-based rotation
    idx = int((time.time() + offset * 86400) / 86400) % len(TOPICS)
    t = TOPICS[idx]
    log(f"Today's Topic: {t}")
    return t

def get_feed_urls(topic):
    # Enhanced search queries
    queries = [f"{topic} news", f"{topic} trends"]
    if topic == "self_improvement":
        queries = ["personal growth", "wellness tips", "mindfulness", "yoga meditation"]
    
    urls = []
    for q in queries:
        encoded = quote_plus(q)
        urls.append(f"https://news.google.com/rss/search?q={encoded}&hl=en-US&gl=US&ceid=US:en")
    return urls

# ---------------------------------------------------------------------------
# 3. TELEGRAM NOTIFIER
# ---------------------------------------------------------------------------
def notify_telegram(title, message, success=True):
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat_id: return
    
    icon = "✅" if success else "❌"
    if len(message) > 3500: message = message[:3500] + "\n...[Truncated]"
    text = f"{icon} {title}\n\n{message}"
    
    try:
        requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": text},
            timeout=10
        )
    except Exception as e:
        log(f"Telegram Fail: {e}")

# ---------------------------------------------------------------------------
# 4. ROBUST IMAGE HANDLING
# ---------------------------------------------------------------------------
def generate_image_url(prompt):
    # Pollinations
    seed = random.randint(0, 999999)
    safe_prompt = quote_plus(prompt)
    return f"https://image.pollinations.ai/prompt/{safe_prompt}?nologo=true&seed={seed}"

def get_fallback_image(keyword):
    # Picsum fallback if Pollinations fails
    seed = random.randint(0, 1000)
    return f"https://picsum.photos/seed/{seed}_{keyword}/800/600"

def ensure_valid_image(url, keyword="general"):
    """Check if URL is alive. If not, return fallback."""
    if not url: return get_fallback_image(keyword)
    try:
        r = requests.head(url, timeout=5, headers=get_header())
        if r.status_code == 200:
            return url
    except:
        pass
    log(f"[IMG] Original failed, using fallback for {keyword}")
    return get_fallback_image(keyword)

# ---------------------------------------------------------------------------
# 5. CONTENT CRAWLING & LLM
# ---------------------------------------------------------------------------
def crawl_feeds(topic):
    urls = get_feed_urls(topic)
    full_text = ""
    source_link = None
    
    for url in urls:
        log(f"Fetching RSS: {url}")
        try:
            feed = feedparser.parse(url)
            for entry in getattr(feed, 'entries', [])[:15]: # Check top 15 per feed
                link = getattr(entry, 'link', '')
                if not link: continue
                
                # Keep the first valid link as the "Source URL"
                if not source_link: source_link = link
                
                # Try Extract
                text = ""
                try:
                    # 1. Trafilatura
                    downloaded = trafilatura.fetch_url(link)
                    if downloaded:
                        text = trafilatura.extract(downloaded)
                except: pass
                
                # 2. Fallback to RSS Summary if extraction failed
                if not text or len(text) < 200:
                    text = getattr(entry, 'summary', '') or getattr(entry, 'title', '')
                    # Strip HTML from summary
                    text = BS(text, "html.parser").get_text()

                if len(text) > 100:
                    full_text += f"\nSOURCE: {getattr(entry, 'title', 'News')}\nCONTENT: {text[:3000]}\n"
            
            if len(full_text) > 2000: break # Enough content
        except: continue
        
    return full_text, source_link

def generate_blog_content(client, topic, raw_text):
    # System Prompt
    sys_prompt = (
        "You are a professional blog editor. "
        "Write a **Very Long, Detailed, and Rich** blog post."
    )
    
    # User Prompt
    context = ""
    if topic == "self_improvement":
        context = "Focus on mindfulness, yoga, and daily productivity habits."
    
    user_prompt = (
        f"TOPIC: {topic}\n{context}\n"
        f"SOURCE MATERIAL:\n{raw_text[:45000]}\n\n"
        "INSTRUCTIONS:\n"
        "1. Title: Write a catchy title in 'English — Korean' format.\n"
        "2. Structure: Intro -> 3~4 Deep Dive Sections -> Conclusion.\n"
        "3. Length: At least 2000 words.\n"
        "4. Formatting: Use <h3> for headers. Use <p> for paragraphs.\n"
        "5. Insert placeholders: [IMAGE_1], [IMAGE_2], [IMAGE_3], [AD].\n"
        "6. At the very end, output a JSON block: {\"products\": [\"item1\", \"item2\"...], \"keywords\": [\"tag1\", \"tag2\"]}.\n"
    )
    
    # 1. Generate English Body
    resp = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role":"system", "content":sys_prompt}, {"role":"user", "content":user_prompt}],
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
    
    # 2. Generate Korean Translation (Rich Version)
    ko_prompt = (
        "Translate the following article into **Fluent, Engaging Korean Blog Style**.\n"
        "Do NOT just translate literally. Add explanations and friendly tone (~해요).\n"
        "Make it look like a Power Blogger's post with emojis.\n"
        "Output HTML <p> and <h3> tags only.\n"
        f"TEXT:\n{en_text[:20000]}"
    )
    resp_ko = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role":"user", "content":ko_prompt}],
        max_tokens=4000
    )
    ko_text = resp_ko.choices[0].message.content
    
    return en_text, ko_text, meta

# ---------------------------------------------------------------------------
# 6. HTML INJECTION & POST-PROCESSING
# ---------------------------------------------------------------------------
def inject_elements(html, topic, meta, source_url):
    # 1. Images
    for i in range(1, 4):
        ph = f"[IMAGE_{i}]"
        if ph in html:
            # Create prompt
            kw = topic
            if "keywords" in meta and len(meta["keywords"]) >= i:
                kw = meta["keywords"][i-1]
            
            img_url = ensure_valid_image(generate_image_url(f"{kw} aesthetic high quality"), kw)
            
            # Image Block with Link
            img_block = f"""
            <div style="margin: 30px 0; text-align: center;">
                <a href="{source_url}" target="_blank" style="display:block;">
                    <img src="{img_url}" alt="{kw}" style="width:100%; max-width:800px; border-radius:12px; box-shadow: 0 4px 12px rgba(0,0,0,0.15); display:block; margin:0 auto;">
                </a>
            </div>
            """
            html = html.replace(ph, img_block)
            
    # 2. Products (Coupang/Amazon)
    products = meta.get("products", [])
    if not products and topic == "self_improvement":
        products = ["Yoga Mat", "Journal", "Aromatherapy", "Tea Set"]
    
    if products:
        prod_html = "<div style='margin-top:50px; padding:20px; border:1px solid #eee; border-radius:10px; background:#fdfdfd;'>"
        prod_html += "<h3 style='text-align:center; margin-bottom:20px;'>🛍️ Recommended Items</h3>"
        
        for p in products[:5]:
            p_safe = quote_plus(p)
            img = ensure_valid_image(generate_image_url(f"{p} product white background"), p)
            
            link_c = f"https://www.coupang.com/np/search?q={p_safe}"
            link_a = f"https://www.amazon.com/s?k={p_safe}"
            
            row = f"""
            <div style="display:flex; align-items:center; margin-bottom:15px; background:#fff; padding:10px; border-radius:8px; box-shadow:0 2px 5px rgba(0,0,0,0.05);">
                <a href="{link_c}" target="_blank" style="flex-shrink:0; margin-right:15px;">
                    <img src="{img}" style="width:80px; height:80px; object-fit:cover; border-radius:8px;">
                </a>
                <div style="flex-grow:1;">
                    <div style="font-weight:bold; font-size:1.1em; margin-bottom:5px;">{p}</div>
                    <div>
                        <a href="{link_c}" target="_blank" style="color:#E60023; font-weight:bold; margin-right:10px; text-decoration:none;">🚀 Coupang</a>
                        <a href="{link_a}" target="_blank" style="color:#FF9900; font-weight:bold; text-decoration:none;">🛒 Amazon</a>
                    </div>
                </div>
            </div>
            """
            prod_html += row
        prod_html += "</div>"
        html += prod_html

    # 3. Ads
    html = html.replace("[AD]", AD_PLACEHOLDER)
    
    return html

def make_text_clickable(html, target_url):
    """Wraps ALL text paragraphs in anchor tags."""
    if not target_url: return html
    soup = BS(html, "html.parser")
    
    for p in soup.find_all("p"):
        # Skip if already linked
        if p.find("a"): continue
        
        text = p.get_text(strip=True)
        if not text: continue
        
        # Create wrapper link
        new_a = soup.new_tag("a", href=target_url, target="_blank", rel="noopener noreferrer")
        new_a['style'] = "color: inherit; text-decoration: none; cursor: pointer; display: block;"
        
        # Move content
        new_a.extend(p.contents)
        p.clear()
        p.append(new_a)
        
    return str(soup)

# ---------------------------------------------------------------------------
# 7. MAIN LOGIC
# ---------------------------------------------------------------------------
def main():
    print("!!! V9.5 START !!!")
    logs = []
    success = False
    wp_link = "-"
    blog_link = "-"
    final_title = "N/A"
    
    try:
        # 1. Env Check
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key: raise Exception("Missing OPENAI_API_KEY")
        client = openai.OpenAI(api_key=api_key)
        
        topic = today_topic()
        logs.append(f"Topic: {topic}")
        
        # 2. Crawl
        raw_text, source_link = crawl_feeds(topic)
        if not source_link: source_link = "https://news.google.com"
        if len(raw_text) < 500:
            logs.append("Content scarce. Using fallback generation.")
            raw_text = f"Generate news about {topic}."
            
        # 3. Generate
        en_body, ko_body, meta = generate_blog_content(client, topic, raw_text)
        
        # 4. Combine & Style
        # Extract Title from LLM output or first line
        title_line = en_body.split("\n")[0].replace("<h1>","").replace("</h1>","")
        if "—" in title_line: final_title = clean_title(title_line)
        else: final_title = f"{clean_title(title_line)} — {topic} Insights"
        
        # Assemble HTML
        full_html = f"""
        <div style="font-family:sans-serif; line-height:1.8; color:#333;">
            <div class='en-section'>{en_body}</div>
            <hr style="margin:40px 0; border-top:2px solid #eee;">
            <div class='ko-section' style="background:#f9fbff; padding:20px; border-radius:10px;">
                <h3>🇰🇷 한국어 요약 및 번역</h3>
                {ko_body}
            </div>
        </div>
        """
        
        # 5. Inject Assets
        full_html = inject_elements(full_html, topic, meta, source_link)
        full_html = make_text_clickable(full_html, source_link)
        
        # Hero Image (Always uploaded or valid url)
        hero_kw = topic
        if topic == "self_improvement": hero_kw = "peaceful yoga meditation"
        hero_url = ensure_valid_image(generate_image_url(f"{hero_kw} wallpaper 4k"))
        
        # Prepend Hero
        full_html = f"""
        <div style="margin-bottom:30px;">
            <a href="{source_link}" target="_blank">
                <img src="{hero_url}" style="width:100%; border-radius:15px; display:block;" alt="Hero">
            </a>
        </div>
        """ + full_html
        
        # 6. Save
        slug = slugify(final_title)[:60]
        os.makedirs("out", exist_ok=True)
        with open(f"out/{slug}.html", "w", encoding="utf-8") as f:
            f.write(full_html)
        logs.append(f"Artifact: out/{slug}.html")
        
        # 7. Publish
        if os.getenv("APPLY", "false").lower() == "true":
            # WP
            from publishers.wordpress_rest import publish as wp_publish
            wp_site = os.getenv("WP_SITE_URL")
            wp_user = os.getenv("WP_USERNAME")
            wp_pass = os.getenv("WP_APP_PASSWORD")
            
            if wp_site and wp_user:
                # FIX: Set date to 60 mins ago to ensure it's not "Scheduled" (Ghost Post Fix)
                past_date = (datetime.utcnow() - timedelta(minutes=60)).isoformat()
                
                res = wp_publish(
                    wp_site, wp_user, wp_pass,
                    final_title, full_html,
                    hero_image_url=hero_url,
                    slug=slug,
                    categories=[1],
                    date_gmt=past_date,  # Force Past Date
                    status='publish'
                )
                # Add cache buster to link for logs so user sees fresh content
                base_link = res.get("link", "-")
                wp_link = f"{base_link}?t={int(time.time())}" 
                logs.append(f"WP: {wp_link}")
            
            # Blogger
            bid = os.getenv("BLOGGER_BLOG_ID")
            if bid:
                try:
                    from publishers.blogger_v3 import publish as bl_publish
                    bres = bl_publish(bid, final_title, full_html, is_draft=False, labels=[topic])
                    blog_link = bres.get("url", "-")
                    logs.append(f"Blog: {blog_link}")
                except Exception as be:
                    logs.append(f"Blog Err: {be}")
            
            success = True
        else:
            logs.append("Dry-Run Complete.")
            success = True

    except Exception as e:
        logs.append(f"CRASH: {traceback.format_exc()}")
        success = False
        
    finally:
        msg_body = "\n".join(logs[-10:]) # Last 10 lines
        notify_telegram(f"[{'SUCCESS' if success else 'FAIL'}] Deploy V9.5", msg_body, success)
        sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
