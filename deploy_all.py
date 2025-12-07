# -*- coding: utf-8 -*-
"""
deploy_all.py — V10.1 (The Revolution)
- KO: "Power Blogger" Persona for natural, fluent Korean writing.
- WP: Direct API implementation (Bypassing helper files) to force immediate visibility.
- IMG: No-Referrer policy to fix Blogger broken images.
- SHOP: Dual-image layout (Coupang/Amazon) for products.
- LINK: Strong anchor wrapping for all elements.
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

MAX_FEED_ENTRIES = int(os.getenv("MAX_FEED_ENTRIES", "50"))
AD_PLACEHOLDER = """
<div style="margin: 50px 0; padding: 20px; background: #f9f9f9; text-align: center; border: 1px solid #eee; border-radius: 8px;">
    <span style="font-size: 12px; color: #aaa;">SPONSORED</span><br>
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
    if not t: return "Daily Update"
    t = re.sub(r'^(Title:|Subject:|Breaking:)\s*', '', t, flags=re.I)
    t = re.sub(r'^[#\s]+', '', t)
    return t.split("\n")[0].strip('"\' ')

def today_topic():
    offset = int(os.getenv("ROTATION_OFFSET") or "0")
    idx = int((time.time() + offset * 86400) / 86400) % len(TOPICS)
    t = TOPICS[idx]
    log(f"Selected Topic: {t}")
    return t

def get_feed_urls(topic):
    queries = [f"{topic} trends", f"{topic} news"]
    if topic == "self_improvement":
        queries = ["personal growth", "mindfulness", "productivity hacks"]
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
    
    text = f"{icon} {title}\n\n{message}"
    try:
        requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json={"chat_id": chat, "text": text}, timeout=10)
    except: pass

# ---------------------------------------------------------------------------
# 5. IMAGES (Direct AI Generation)
# ---------------------------------------------------------------------------
def generate_ai_image_url(prompt):
    seed = random.randint(1, 9999999)
    safe_prompt = quote_plus(f"{prompt} high quality realistic")
    # Pollinations URL
    return f"https://image.pollinations.ai/prompt/{safe_prompt}?nologo=true&seed={seed}&width=1024&height=600"

# ---------------------------------------------------------------------------
# 6. CONTENT GENERATION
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
                
                title = getattr(entry, 'title', '')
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
                    full_text += f"\nSOURCE: {title}\nCONTENT: {text[:2000]}\n"
            if len(full_text) > 3000: break
        except: continue
        
    return full_text, source_link

def generate_blog_content(client, topic, raw_text):
    log("Generating LLM Content...")
    
    # 1. English Structure
    sys_prompt = "You are a world-class blog editor."
    user_prompt = (
        f"TOPIC: {topic}\nSOURCE:\n{raw_text[:45000]}\n\n"
        "INSTRUCTIONS:\n"
        "1. Write a structured blog post (Intro -> 3 Body Sections -> Conclusion).\n"
        "2. Length: 2000+ words.\n"
        "3. Insert [IMAGE_1], [IMAGE_2], [IMAGE_3], [AD] placeholders.\n"
        "4. End with JSON: {\"title_en\":\"...\", \"title_ko\":\"...\", \"products\":[\"prod1\",\"prod2\"], \"keywords\":[\"kw1\",\"kw2\"]}\n"
    )
    
    resp = client.chat.completions.create(
        model="gpt-4o-mini", 
        messages=[{"role":"system","content":sys_prompt}, {"role":"user","content":user_prompt}]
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
    
    # 2. Korean Rewrite (Natural Persona)
    ko_prompt = (
        "Rewrite the following article as a **Native Korean Power Blogger**.\n"
        "DO NOT translate literally. Use natural, fluent Korean (Example: ~했어요, ~인 것 같아요).\n"
        "Add emotion, empathy, and professional insights.\n"
        "Make paragraphs short and readable.\n"
        f"TEXT:\n{en_text[:25000]}"
    )
    
    resp_ko = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role":"user","content":ko_prompt}]
    )
    ko_text = resp_ko.choices[0].message.content
    
    return en_text, ko_text, meta

# ---------------------------------------------------------------------------
# 7. HTML FORMATTING & INJECTION
# ---------------------------------------------------------------------------
def inject_visuals(html, topic, meta, source_url):
    # 1. Images (AI)
    for i in range(1, 4):
        if f"[IMAGE_{i}]" in html:
            kw = topic
            if "keywords" in meta and len(meta["keywords"]) >= i:
                kw = meta["keywords"][i-1]
            
            img_src = generate_ai_image_url(f"{kw} aesthetic wallpaper")
            
            # Clickable Image Block (No-Referrer for Blogger)
            block = f"""
            <div style="margin: 40px 0; text-align: center;">
                <a href="{source_url}" target="_blank" style="display:block; cursor:pointer;">
                    <img src="{img_src}" alt="{kw}" referrerpolicy="no-referrer" style="width:100%; max-width:800px; border-radius:15px; box-shadow: 0 4px 20px rgba(0,0,0,0.1); display:block; margin:0 auto;">
                </a>
            </div>
            """
            html = html.replace(f"[IMAGE_{i}]", block)
            
    # 2. Products (Dual Image: Coupang & Amazon)
    prods = meta.get("products", [])
    if not prods and topic == "self_improvement": prods = ["Mindfulness Journal", "Yoga Mat"]
    
    if prods:
        p_html = "<div style='margin-top:60px; padding:30px; background:#fff; border:1px solid #eee; border-radius:12px;'>"
        p_html += "<h3 style='text-align:center; margin-bottom:30px; font-weight:bold; color:#333;'>🛍️ Editor's Pick</h3>"
        
        for p in prods[:5]:
            # Separate images for visual distinction
            img_c = generate_ai_image_url(f"{p} product shot red background")
            img_a = generate_ai_image_url(f"{p} product shot orange background")
            
            safe_p = quote_plus(p)
            link_c = f"https://www.coupang.com/np/search?q={safe_p}"
            link_a = f"https://www.amazon.com/s?k={safe_p}"
            
            row = f"""
            <div style="display:flex; flex-wrap:wrap; gap:20px; margin-bottom:25px; padding-bottom:20px; border-bottom:1px dashed #eee; align-items:center;">
                <div style="flex:1; min-width:200px;">
                    <div style="font-size:1.2em; font-weight:bold; margin-bottom:10px;">{p}</div>
                    <p style="font-size:0.9em; color:#666;">Find the best deals for {p} on your favorite platforms below.</p>
                </div>
                <div style="display:flex; gap:15px;">
                    <a href="{link_c}" target="_blank" style="text-align:center; text-decoration:none;">
                        <img src="{img_c}" referrerpolicy="no-referrer" style="width:80px; height:80px; object-fit:cover; border-radius:10px; border:2px solid #eee;">
                        <div style="color:#d11; font-weight:bold; font-size:0.8em; margin-top:5px;">Coupang</div>
                    </a>
                    <a href="{link_a}" target="_blank" style="text-align:center; text-decoration:none;">
                        <img src="{img_a}" referrerpolicy="no-referrer" style="width:80px; height:80px; object-fit:cover; border-radius:10px; border:2px solid #eee;">
                        <div style="color:#f90; font-weight:bold; font-size:0.8em; margin-top:5px;">Amazon</div>
                    </a>
                </div>
            </div>
            """
            p_html += row
        p_html += "</div>"
        html += p_html
        
    return html.replace("[AD]", AD_PLACEHOLDER)

def make_text_clickable(html, source_url):
    if not html: return ""
    try:
        soup = BS(html, "html.parser")
        for p in soup.find_all("p"):
            if p.find("a"): continue
            if not p.get_text(strip=True): continue
            
            new_a = soup.new_tag("a", href=source_url, target="_blank", rel="noopener noreferrer")
            new_a['style'] = "text-decoration:none; color:inherit; display:block;"
            new_a.extend(p.contents)
            p.clear(); p.append(new_a)
        return str(soup)
    except: return html

# ---------------------------------------------------------------------------
# 8. DIRECT WP PUBLISHER (Bypass Helper File)
# ---------------------------------------------------------------------------
def direct_wp_publish(site, user, pw, title, content, slug, hero_url):
    """
    Directly calls WP API to ensure correct status and date settings.
    """
    endpoint = f"{site.rstrip('/')}/wp-json/wp/v2/posts"
    
    # 1. Upload Hero Image (Direct)
    featured_id = 0
    try:
        img_data = requests.get(hero_url).content
        media_ep = f"{site.rstrip('/')}/wp-json/wp/v2/media"
        headers = {
            "Content-Disposition": f'attachment; filename="hero_{int(time.time())}.jpg"',
            "Authorization": "Basic " + base64.b64encode(f"{user}:{pw}".encode()).decode(),
            "Content-Type": "image/jpeg"
        }
        m_res = requests.post(media_ep, headers=headers, data=img_data, timeout=30)
        if m_res.status_code == 201:
            featured_id = m_res.json().get("id")
    except: pass # Fallback: Post without featured image, but inline image is there
    
    # 2. Create Post (Past Date -> Immediate Publish)
    past_date = (datetime.utcnow() - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%S")
    
    payload = {
        "title": title,
        "content": content,
        "status": "publish",
        "date": past_date,  # Local time override
        "date_gmt": past_date,
        "slug": slug,
        "categories": [1],
        "featured_media": featured_id
    }
    
    headers = {
        "Authorization": "Basic " + base64.b64encode(f"{user}:{pw}".encode()).decode(),
        "Content-Type": "application/json"
    }
    
    resp = requests.post(endpoint, headers=headers, json=payload, timeout=30)
    
    if resp.status_code in [200, 201]:
        return resp.json().get("link")
    else:
        raise Exception(f"WP Publish Failed: {resp.text[:200]}")

# ---------------------------------------------------------------------------
# 9. MAIN
# ---------------------------------------------------------------------------
def main():
    print("!!! V10.1 STARTED !!!")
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
        if len(raw) < 500: raw = f"Latest trends in {topic}"
        
        # 2. Generate
        en, ko, meta = generate_blog_content(client, topic, raw)
        
        t_en = meta.get("title_en", f"{topic} News")
        t_ko = meta.get("title_ko", "최신 업데이트")
        final_title = f"{clean_title(t_en)} — {clean_title(t_ko)}"
        
        # 3. Assemble
        wrapper_style = "font-family: 'Helvetica Neue', Helvetica, sans-serif; font-size: 18px; line-height: 1.8; color: #333; word-break: keep-all;"
        full_html = f"""
        <div style="{wrapper_style}">
            <div class='en'>{en}</div>
            <hr style="margin: 50px 0; border-top: 2px solid #eee;">
            <div class='ko' style="background: #f4faff; padding: 30px; border-radius: 15px;">
                <h3 style="margin-top:0;">🇰🇷 파워블로거 요약</h3>
                {ko}
            </div>
        </div>
        """
        
        # 4. Inject & Link
        full_html = inject_visuals(full_html, topic, meta, src)
        full_html = make_text_clickable(full_html, src)
        
        # Hero
        hero_url = generate_ai_image_url(f"{topic} wallpaper")
        full_html = f"""
        <div style="margin-bottom:40px; text-align:center;">
            <a href="{src}" target="_blank">
                <img src="{hero_url}" referrerpolicy="no-referrer" style="width:100%; border-radius:15px; box-shadow:0 5px 15px rgba(0,0,0,0.2);">
            </a>
        </div>
        """ + full_html
        
        # 5. Save
        slug = slugify(final_title)[:60]
        os.makedirs("out", exist_ok=True)
        with open(f"out/{slug}.html", "w", encoding="utf-8") as f: f.write(full_html)
        logs.append(f"Saved: out/{slug}.html")
        
        # 6. Publish
        if os.getenv("APPLY", "false").lower() == "true":
            # WP Direct
            wp_site = os.getenv("WP_SITE_URL")
            wp_user = os.getenv("WP_USERNAME")
            wp_pass = os.getenv("WP_APP_PASSWORD")
            
            if wp_site:
                log("Publishing to WP (Direct)...")
                wp_link = direct_wp_publish(wp_site, wp_user, wp_pass, final_title, full_html, slug, hero_url)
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
            logs.append("Dry-Run.")
            success = True
            
    except Exception as e:
        logs.append(f"CRASH: {traceback.format_exc()}")
        success = False
        
    finally:
        msg = "\n".join(logs[-12:])
        notify_telegram(f"[{'SUCCESS' if success else 'FAIL'}] Deploy V10.1", msg, success)
        sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
