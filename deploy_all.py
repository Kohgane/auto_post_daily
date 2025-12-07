# -*- coding: utf-8 -*-
"""
deploy_all.py — V9.6 (Final Fix: NameError & TypeError Resolved)
- FIXED: 'clean_title' defined at top level to prevent NameError.
- FIXED: Removed unsupported 'date_gmt' from wp_publish.
- FIXED: Added 'Force Publish' step (direct API call) to ensure post is visible immediately.
- FEATURE: Rich content, Clickable links, Robust Image Fallback.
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
AD_PLACEHOLDER = "<div class='ad-placeholder' style='text-align:center;margin:30px 0;padding:10px;background:#f8f9fa;'>[AD_SLOT]</div>"

# ---------------------------------------------------------------------------
# 3. UTILITIES (Defined at TOP to avoid NameError)
# ---------------------------------------------------------------------------
def log(*args, **kwargs):
    try: print("[DBG]", *args, **kwargs)
    except: pass

def get_random_header():
    try: return {"User-Agent": UserAgent().random, "Referer": "https://www.google.com/"}
    except: return {"User-Agent": "Mozilla/5.0"}

def clean_title(t):
    """Cleans title string."""
    if not t: return "Daily Insights"
    t = re.sub(r'^(Title:|Subject:)\s*', '', t, flags=re.I)
    return t.split("\n")[0].strip('"\' ')

def sanitize_title_year(title):
    if not title: return title
    cur = datetime.utcnow().year
    return re.sub(r'\b(19\d{2}|20\d{2})\b', lambda m: str(cur) if int(m.group(0)) < cur else m.group(0), title).strip()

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
    day_index = int((time.time() + offset * 86400) / 86400)
    idx = day_index % len(TOPICS)
    t = TOPICS[idx]
    log(f"Topic: {t} (idx={idx})")
    return t

def get_feed_urls(topic):
    queries = [f"{topic} news", f"{topic} trends"]
    if topic == "self_improvement":
        queries = ["personal growth", "wellness tips", "mindfulness", "yoga"]
    
    urls = []
    for q in queries:
        urls.append(f"https://news.google.com/rss/search?q={quote_plus(q)}&hl=en-US&gl=US&ceid=US:en")
    return urls

# ---------------------------------------------------------------------------
# 4. TELEGRAM NOTIFIER
# ---------------------------------------------------------------------------
def send_telegram_notification(title, body_text, success=True):
    bot = os.getenv("TELEGRAM_BOT_TOKEN")
    chat = os.getenv("TELEGRAM_CHAT_ID")
    if not bot or not chat: return False
    
    try:
        icon = "✅" if success else "❌"
        if len(body_text) > 3000: body_text = body_text[:3000] + "\n...[Log Truncated]"
        final_msg = f"{icon} {title}\n\n{body_text}"
        requests.post(f"https://api.telegram.org/bot{bot}/sendMessage", json={"chat_id": chat, "text": final_msg}, timeout=10)
        return True
    except: return False

# ---------------------------------------------------------------------------
# 5. SAFE HELPERS
# ---------------------------------------------------------------------------
def check_wp_preflight_or_abort():
    if os.getenv("APPLY", "false").lower() != "true": return True
    site = os.getenv("WP_SITE_URL")
    user = os.getenv("WP_USERNAME")
    pw = os.getenv("WP_APP_PASSWORD")
    if not (site and user and pw): raise Exception("WP Credentials missing")
    try:
        r = requests.get(site.rstrip("/") + "/wp-json/wp/v2/users/me", auth=(user, pw), timeout=10)
        if r.status_code != 200: raise Exception(f"WP Auth Failed: {r.status_code}")
    except Exception as e: raise Exception(f"WP Connect Error: {e}")
    return True

def safe_openai_chat(create_fn, model, messages, max_tokens=2000):
    for i in range(3):
        try:
            return create_fn(model=model, messages=messages, max_tokens=max_tokens)
        except Exception as e:
            if "429" in str(e): time.sleep(2 * (i + 1)); continue
            return None
    return None

def safe_trafilatura_fetch(url):
    try:
        return trafilatura.fetch_url(url)
    except:
        try:
            r = requests.get(url, headers=get_random_header(), timeout=10)
            return r.text if r.status_code == 200 else None
        except: return None

# ---------------------------------------------------------------------------
# 6. IMAGE & LINK LOGIC
# ---------------------------------------------------------------------------
def generate_image_url(prompt):
    # Pollinations with seed for variety
    safe = quote_plus(f"{prompt} high quality")
    return f"https://image.pollinations.ai/prompt/{safe}?nologo=true&seed={random.randint(0,99999)}"

def get_fallback_image(keyword):
    return f"https://picsum.photos/seed/{keyword}/800/600"

def ensure_valid_image(url, keyword="general"):
    """Checks if image URL is accessible. Fallback to Picsum if not."""
    if not url: return get_fallback_image(keyword)
    try:
        r = requests.head(url, timeout=5, headers=get_random_header())
        if r.status_code == 200: return url
    except: pass
    return get_fallback_image(keyword)

def ensure_uploaded_image_url(url):
    """Tries Cloudinary, returns Original URL if fails (Graceful degradation)."""
    if not url: return None
    try:
        from publishers.wordpress_rest import cloudinary_upload_if_configured
        cloud = cloudinary_upload_if_configured(url)
        if cloud: return cloud
    except: pass
    return url # Return original if upload fails

def ensure_uploaded_image_data_from_generated(prompt):
    gen = generate_image_url(prompt)
    return ensure_uploaded_image_url(gen)

def make_content_clickable(html, source_url):
    """Wraps all text paragraphs and images in anchors pointing to source."""
    if not html or not source_url: return html
    try:
        soup = BS(html, "html.parser")
        # Text
        for p in soup.find_all("p"):
            if p.find("a"): continue
            if not p.get_text(strip=True): continue
            new_a = soup.new_tag("a", href=source_url, target="_blank", rel="noopener noreferrer")
            new_a['style'] = "text-decoration:none; color:inherit; display:block;"
            new_a.extend(p.contents)
            p.clear(); p.append(new_a)
        # Images
        for img in soup.find_all("img"):
            if img.parent.name == 'a': continue
            new_a = soup.new_tag("a", href=source_url, target="_blank", rel="noopener noreferrer")
            new_a['style'] = "display:block; text-align:center;"
            img.replace_with(new_a)
            new_a.append(img)
        return str(soup)
    except: return html

# ---------------------------------------------------------------------------
# 7. CONTENT GENERATION
# ---------------------------------------------------------------------------
def crawl_feeds(topic):
    urls = get_feed_urls(topic)
    full_text = ""
    source_link = None
    
    for url in urls:
        try:
            feed = feedparser.parse(url)
            for entry in getattr(feed, 'entries', [])[:15]:
                link = getattr(entry, 'link', '')
                if not link: continue
                if not source_link: source_link = link
                
                text = ""
                # 1. Try Trafilatura
                try:
                    raw = trafilatura.fetch_url(link)
                    if raw: text = trafilatura.extract(raw)
                except: pass
                
                # 2. Fallback RSS Summary
                if not text or len(text) < 200:
                    text = getattr(entry, 'summary', '') or getattr(entry, 'title', '')
                    text = BS(text, "html.parser").get_text()
                
                if len(text) > 100:
                    full_text += f"\nSOURCE: {getattr(entry,'title','')}\n{text[:2000]}\n"
            
            if len(full_text) > 2000: break
        except: continue
        
    return full_text, source_link

def generate_content(client, topic, raw_text):
    # English
    sys_prompt = "You are a professional blog editor. Write a rich, detailed article."
    user_prompt = (
        f"TOPIC: {topic}\nSOURCE:\n{raw_text[:40000]}\n\n"
        "Write a 2000+ word blog post in English. Structure: Intro -> Deep Dive -> Conclusion.\n"
        "Include [IMAGE_1], [IMAGE_2], [IMAGE_3], [AD].\n"
        "End with JSON: {'title_en':..., 'title_ko':..., 'products':['item1', 'item2']}"
    )
    resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"system","content":sys_prompt}, {"role":"user","content":user_prompt}], max_tokens=4000)
    en_text = resp.choices[0].message.content
    
    # JSON
    meta = {}
    try:
        m = re.search(r"```json\s*(\{.*?\})\s*```", en_text, flags=re.S)
        if m:
            meta = json.loads(m.group(1))
            en_text = en_text.replace(m.group(0), "")
    except: pass
    
    # Korean
    ko_prompt = f"Translate this to a Friendly Korean Blog Style (~해요). Add emojis.\n\n{en_text[:20000]}"
    resp_ko = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":ko_prompt}], max_tokens=4000)
    ko_text = resp_ko.choices[0].message.content
    
    return en_text, ko_text, meta

# ---------------------------------------------------------------------------
# 8. MAIN
# ---------------------------------------------------------------------------
def main():
    print("!!! V9.6 START !!!")
    logs = []
    success = False
    wp_link = "-"
    blog_link = "-"
    final_title = "N/A"
    
    try:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key: raise Exception("Missing OPENAI_API_KEY")
        client = openai.OpenAI(api_key=api_key)
        
        topic = today_topic()
        logs.append(f"Topic: {topic}")
        
        # Crawl
        raw_text, source_link = crawl_feeds(topic)
        if not source_link: source_link = "https://news.google.com"
        if len(raw_text) < 500: raw_text = f"Write about {topic} trends."
        
        # Generate
        en_body, ko_body, meta = generate_content(client, topic, raw_text)
        
        t_en = meta.get("title_en", "Global News")
        t_ko = meta.get("title_ko", "뉴스 요약")
        final_title = dedupe_combined_title(sanitize_title_year(f"{t_en} — {t_ko}"))
        
        # Assembly
        full_html = f"""
        <div style="font-family:sans-serif;line-height:1.8;color:#333;">
            <div class='en'>{en_body}</div>
            <hr style="margin:40px 0;">
            <div class='ko' style="background:#f4faff;padding:20px;border-radius:10px;">{ko_body}</div>
        </div>
        """
        
        # Inject Images
        for i in range(1, 4):
            if f"[IMAGE_{i}]" in full_html:
                kw = topic
                if "products" in meta and len(meta["products"]) >= i: kw = meta["products"][i-1]
                img = ensure_valid_image(generate_image_url(kw), kw)
                block = f"<div style='margin:30px 0;text-align:center;'><a href='{source_link}' target='_blank'><img src='{img}' style='width:100%;max-width:800px;border-radius:10px;'></a></div>"
                full_html = full_html.replace(f"[IMAGE_{i}]", block)
        
        # Products
        products = meta.get("products", [f"{topic} book", f"{topic} item"])
        prod_html = "<div style='margin-top:50px;padding:20px;border:1px solid #ddd;border-radius:8px;'><h3>🛒 Recommended</h3>"
        for p in products[:5]:
            p_safe = quote_plus(p)
            img = ensure_valid_image(generate_image_url(f"{p} product"), p)
            lnk_c = f"https://www.coupang.com/np/search?q={p_safe}"
            lnk_a = f"https://www.amazon.com/s?k={p_safe}"
            prod_html += f"<div style='display:flex;gap:10px;margin-bottom:15px;align-items:center;'><a href='{lnk_c}' target='_blank'><img src='{img}' style='width:80px;height:80px;border-radius:5px;object-fit:cover;'></a><div style='flex:1;'><b>{p}</b><br><a href='{lnk_c}' style='color:red;margin-right:10px;'>Coupang</a> <a href='{lnk_a}' style='color:orange;'>Amazon</a></div></div>"
        prod_html += "</div>"
        
        full_html += prod_html
        full_html = full_html.replace("[AD]", AD_PLACEHOLDER)
        full_html = make_content_clickable(full_html, source_link)
        
        # Hero
        hero_url = ensure_valid_image(generate_image_url(f"{topic} wallpaper"), topic)
        hero_block = f"<div style='margin-bottom:30px;'><a href='{source_link}' target='_blank'><img src='{hero_url}' style='width:100%;border-radius:10px;'></a></div>"
        full_html = hero_block + full_html
        
        # Save
        slug = slugify(final_title)[:50]
        os.makedirs("out", exist_ok=True)
        with open(f"out/{slug}.html", "w", encoding="utf-8") as f: f.write(full_html)
        logs.append(f"Artifact: out/{slug}.html")
        
        # Publish
        if os.getenv("APPLY", "false").lower() == "true":
            check_wp_preflight_or_abort()
            
            # WP Publish
            from publishers.wordpress_rest import publish as wp_publish
            wp_site = os.getenv("WP_SITE_URL")
            wp_user = os.getenv("WP_USERNAME")
            wp_pass = os.getenv("WP_APP_PASSWORD")
            
            # 1. Post normally (without date_gmt to avoid TypeError)
            res = wp_publish(
                wp_site, wp_user, wp_pass,
                final_title, full_html,
                hero_image_url=hero_url,
                slug=slug,
                categories=[1],
                status='publish' # Try to publish immediately
            )
            
            # 2. FORCE UPDATE date to past (Fix Ghost Post)
            post_id = res.get("id")
            if post_id:
                past_date = (datetime.utcnow() - timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%M:%S")
                update_url = f"{wp_site.rstrip('/')}/wp-json/wp/v2/posts/{post_id}"
                requests.post(update_url, auth=(wp_user, wp_pass), json={"date_gmt": past_date, "status": "publish"})
                logs.append(f"WP Force-Update ID: {post_id}")
            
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
        msg = "\n".join(logs[-10:])
        send_telegram_notification(f"[{'SUCCESS' if success else 'FAIL'}] Deploy V9.6", msg, success)
        sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
