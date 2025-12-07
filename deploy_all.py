# -*- coding: utf-8 -*-
"""
deploy_all.py — V9.7 (Fix Logs & WP Visibility)
- TELEGRAM: 이제 로그(Logs)가 텔레그램 메시지에 포함됩니다.
- WP: 게시 후 'date_gmt'를 과거로 강제 수정하여 'Scheduled' 상태를 방지합니다.
- CONTENT: 크롤링 실패 시 대체 콘텐츠 생성 로직 강화.
- IMAGES: 스타일 강제 주입으로 노출 보장.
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
    print("[SYS] Libraries missing.")
    openai = trafilatura = requests = feedparser = UserAgent = None

# Global Logs Container
EXECUTION_LOGS = []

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
# 3. UTILITIES
# ---------------------------------------------------------------------------
def log(msg):
    """Logs to console and global list for Telegram."""
    try:
        print(f"[DBG] {msg}")
        EXECUTION_LOGS.append(msg)
    except: pass

def get_random_header():
    try: return {"User-Agent": UserAgent().random, "Referer": "https://www.google.com/"}
    except: return {"User-Agent": "Mozilla/5.0"}

def clean_title(t):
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
    log(f"Selected Topic: {t} (idx={idx})")
    return t

def get_feed_urls(topic):
    queries = [f"{topic} news", f"{topic} trends"]
    if topic == "self_improvement":
        queries = ["personal growth", "wellness", "mindfulness", "productivity"]
    
    urls = []
    for q in queries:
        urls.append(f"https://news.google.com/rss/search?q={quote_plus(q)}&hl=en-US&gl=US&ceid=US:en")
    return urls

# ---------------------------------------------------------------------------
# 4. TELEGRAM NOTIFIER
# ---------------------------------------------------------------------------
def send_telegram_notification(title, success=True):
    bot = os.getenv("TELEGRAM_BOT_TOKEN")
    chat = os.getenv("TELEGRAM_CHAT_ID")
    if not bot or not chat: return False
    
    try:
        icon = "✅" if success else "❌"
        # Combine accumulated logs
        log_str = "\n".join(EXECUTION_LOGS[-15:]) # Last 15 lines
        body_text = f"{icon} {title}\n\n--- LOGS ---\n{log_str}"
        
        if len(body_text) > 3500: body_text = body_text[:3500] + "\n...[Truncated]"
        
        requests.post(
            f"https://api.telegram.org/bot{bot}/sendMessage",
            json={"chat_id": chat, "text": body_text},
            timeout=10
        )
        return True
    except Exception as e:
        print(f"Telegram Fail: {e}")
        return False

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
    safe = quote_plus(f"{prompt} high quality")
    return f"https://image.pollinations.ai/prompt/{safe}?nologo=true&seed={random.randint(0,99999)}"

def get_fallback_image(keyword):
    return f"https://picsum.photos/seed/{keyword}/800/600"

def ensure_valid_image(url, keyword="general"):
    """Checks if image is alive. Fallback if not."""
    if not url: return get_fallback_image(keyword)
    try:
        r = requests.head(url, timeout=5, headers=get_random_header())
        if r.status_code == 200: return url
    except: pass
    log(f"Image check failed for {url}, using fallback.")
    return get_fallback_image(keyword)

def ensure_uploaded_image_url(url):
    """Attempts Cloudinary upload. Returns ORIGINAL URL on failure (Graceful)."""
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

def make_content_clickable(html, source_url):
    """Wraps text and images in anchors."""
    if not html or not source_url: return html
    try:
        soup = BS(html, "html.parser")
        for p in soup.find_all("p"):
            if p.find("a"): continue
            if not p.get_text(strip=True): continue
            new_a = soup.new_tag("a", href=source_url, target="_blank", rel="noopener noreferrer")
            new_a['style'] = "text-decoration:none; color:inherit; display:block;"
            new_a.extend(p.contents)
            p.clear(); p.append(new_a)
        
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
    
    log(f"Crawling feeds for {topic}...")
    for url in urls:
        try:
            feed = feedparser.parse(url)
            for entry in getattr(feed, 'entries', [])[:10]:
                link = getattr(entry, 'link', '')
                if not link: continue
                if not source_link: source_link = link
                
                text = ""
                try:
                    raw = trafilatura.fetch_url(link)
                    if raw: text = trafilatura.extract(raw)
                except: pass
                
                if not text or len(text) < 200:
                    text = getattr(entry, 'summary', '') or getattr(entry, 'title', '')
                    text = BS(text, "html.parser").get_text()
                
                if len(text) > 100:
                    full_text += f"\nSOURCE: {getattr(entry,'title','')}\n{text[:2000]}\n"
            
            if len(full_text) > 2000: break
        except: continue
        
    return full_text, source_link

def generate_content(client, topic, raw_text):
    log("Generating content via LLM...")
    
    context = ""
    if topic == "self_improvement":
        context = "Focus on mindfulness, yoga, daily habits, and wellness gear."

    # English Generation
    sys_prompt = "You are a professional blog editor."
    user_prompt = (
        f"TOPIC: {topic}\n{context}\nSOURCE:\n{raw_text[:40000]}\n\n"
        "Write a 2000+ word rich blog post in English. Use <h3> headers.\n"
        "Include [IMAGE_1], [IMAGE_2], [IMAGE_3], [AD] placeholders.\n"
        "End with JSON: {'title_en':..., 'title_ko':..., 'products':['item1', 'item2']}"
    )
    resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"system","content":sys_prompt}, {"role":"user","content":user_prompt}], max_tokens=4000)
    en_text = resp.choices[0].message.content
    
    # JSON Extraction
    meta = {}
    try:
        m = re.search(r"```json\s*(\{.*?\})\s*```", en_text, flags=re.S)
        if m:
            meta = json.loads(m.group(1))
            en_text = en_text.replace(m.group(0), "")
    except: pass
    
    # Korean Translation
    ko_prompt = f"Translate this to friendly Korean Blog style (~해요). Add emojis.\n\n{en_text[:20000]}"
    resp_ko = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":ko_prompt}], max_tokens=4000)
    ko_text = resp_ko.choices[0].message.content
    
    return en_text, ko_text, meta

# ---------------------------------------------------------------------------
# 8. MAIN
# ---------------------------------------------------------------------------
def main():
    log("!!! V9.7 START !!!")
    success = False
    final_title = "N/A"
    
    try:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key: raise Exception("Missing OPENAI_API_KEY")
        client = openai.OpenAI(api_key=api_key)
        
        topic = today_topic()
        
        # Crawl
        raw_text, source_link = crawl_feeds(topic)
        if not source_link: source_link = "https://news.google.com"
        if len(raw_text) < 500: 
            log("Content scarce, using fallback.")
            raw_text = f"Write about {topic} trends."
        
        # Generate
        en_body, ko_body, meta = generate_content(client, topic, raw_text)
        
        t_en = meta.get("title_en", "Daily News")
        t_ko = meta.get("title_ko", "뉴스 브리핑")
        final_title = dedupe_combined_title(sanitize_title_year(f"{t_en} — {t_ko}"))
        log(f"Title: {final_title}")
        
        # HTML Assembly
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
                # Style forced to ensure visibility
                block = f"<div style='margin:30px 0;text-align:center;'><a href='{source_link}' target='_blank'><img src='{img}' style='width:100%;max-width:800px;border-radius:10px;display:block;margin:0 auto;'></a></div>"
                full_html = full_html.replace(f"[IMAGE_{i}]", block)
        
        # Products
        products = meta.get("products", [f"{topic} item", "Best Seller"])
        prod_html = "<div style='margin-top:50px;padding:20px;border:1px solid #ddd;border-radius:8px;'><h3>🛒 Recommended</h3>"
        for p in products[:6]:
            p_safe = quote_plus(p)
            img = ensure_valid_image(generate_image_url(f"{p} product"), p)
            lnk_c = f"https://www.coupang.com/np/search?q={p_safe}"
            lnk_a = f"https://www.amazon.com/s?k={p_safe}"
            prod_html += f"""
            <div style='display:flex;gap:10px;margin-bottom:15px;align-items:center;'>
                <a href='{lnk_c}' target='_blank'><img src='{img}' style='width:80px;height:80px;border-radius:5px;object-fit:cover;'></a>
                <div style='flex:1;'>
                    <b>{p}</b><br>
                    <a href='{lnk_c}' style='color:red;margin-right:10px;font-weight:bold;'>Coupang</a>
                    <a href='{lnk_a}' style='color:orange;font-weight:bold;'>Amazon</a>
                </div>
            </div>"""
        prod_html += "</div>"
        
        full_html += prod_html
        full_html = full_html.replace("[AD]", AD_PLACEHOLDER)
        full_html = make_content_clickable(full_html, source_link)
        
        # Hero
        hero_url = ensure_valid_image(generate_image_url(f"{topic} wallpaper"), topic)
        hero_block = f"<div style='margin-bottom:30px;'><a href='{source_link}' target='_blank'><img src='{hero_url}' style='width:100%;border-radius:10px;display:block;'></a></div>"
        full_html = hero_block + full_html
        
        # Save
        slug = slugify(final_title)[:50]
        os.makedirs("out", exist_ok=True)
        with open(f"out/{slug}.html", "w", encoding="utf-8") as f: f.write(full_html)
        log(f"Artifact saved: out/{slug}.html")
        
        # Publish
        if os.getenv("APPLY", "false").lower() == "true":
            check_wp_preflight_or_abort()
            
            # WP
            from publishers.wordpress_rest import publish as wp_publish
            wp_site = os.getenv("WP_SITE_URL")
            wp_user = os.getenv("WP_USERNAME")
            wp_pass = os.getenv("WP_APP_PASSWORD")
            
            # 1. Publish (without date arg first)
            res = wp_publish(
                wp_site, wp_user, wp_pass,
                final_title, full_html,
                hero_image_url=hero_url,
                slug=slug,
                categories=[1]
            )
            
            # 2. FORCE UPDATE (Fix Ghost Posts)
            post_id = res.get("id")
            if post_id:
                log(f"WP Posted ID: {post_id}. Forcing date update...")
                past_date = (datetime.utcnow() - timedelta(minutes=60)).strftime("%Y-%m-%dT%H:%M:%S")
                update_url = f"{wp_site.rstrip('/')}/wp-json/wp/v2/posts/{post_id}"
                # Force status='publish' and date_gmt=past
                up_res = requests.post(update_url, auth=(wp_user, wp_pass), json={"date_gmt": past_date, "status": "publish"})
                log(f"WP Update Status: {up_res.status_code}")
            
            wp_link = res.get("link", "-")
            log(f"WP Link: {wp_link}")
            
            # Blogger
            bid = os.getenv("BLOGGER_BLOG_ID")
            if bid:
                try:
                    from publishers.blogger_v3 import publish as bl_publish
                    bres = bl_publish(bid, final_title, full_html, is_draft=False, labels=[topic])
                    log(f"Blog Link: {bres.get('url')}")
                except Exception as be: log(f"Blog Err: {be}")
            
            success = True
        else:
            log("Dry-Run Mode Completed.")
            success = True
            
    except Exception as e:
        log(f"CRASH: {traceback.format_exc()}")
        success = False
        
    finally:
        send_telegram_notification(f"[{'SUCCESS' if success else 'FAIL'}] Deploy V9.7", success)
        sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
