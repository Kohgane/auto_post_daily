# -*- coding: utf-8 -*-
"""
deploy_all.py — V10.2 (Natural Flow & Visual Fix)
- CONTENT: Removed "Summary" headers. Enforces natural, essay-style writing.
- IMAGES: Added 'referrerpolicy' and simplified URLs to force display.
- LINKS: Hero image and text heavily wrapped in source links.
- WP: Sends both 'date' and 'date_gmt' as yesterday to fix ghosting.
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
<div style="margin: 50px 0; padding: 20px; background: #fafafa; text-align: center; border-top: 1px solid #eee; border-bottom: 1px solid #eee; font-size: 0.8rem; color: #aaa;">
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
        queries = ["productivity habits", "psychology of success", "mindfulness", "personal growth"]
    
    return [f"https://news.google.com/rss/search?q={quote_plus(q)}&hl=en-US&gl=US&ceid=US:en" for q in queries]

# ---------------------------------------------------------------------------
# 4. TELEGRAM
# ---------------------------------------------------------------------------
def notify_telegram(title, message, success=True):
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat = os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat: return
    
    icon = "✅" if success else "❌"
    if len(message) > 3000: message = message[:3000] + "\n...(Truncated)"
    
    requests.post(
        f"https://api.telegram.org/bot{token}/sendMessage",
        json={"chat_id": chat, "text": f"{icon} {title}\n\n{message}"},
        timeout=10
    )

# ---------------------------------------------------------------------------
# 5. IMAGE GENERATION (Maximum Compatibility)
# ---------------------------------------------------------------------------
def generate_image_url(prompt):
    # Remove special chars that might break URLs
    clean_prompt = re.sub(r'[^\w\s]', '', prompt)[:100]
    seed = random.randint(1, 999999)
    safe_prompt = quote_plus(f"{clean_prompt} high quality aesthetic")
    # Fixed dimensions, simple params
    return f"https://image.pollinations.ai/prompt/{safe_prompt}?nologo=true&seed={seed}&width=1024&height=600"

# ---------------------------------------------------------------------------
# 6. CONTENT ENGINE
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
                
                if not text: text = getattr(entry, 'summary', '')
                text = BS(text, "html.parser").get_text()
                
                if len(text) > 100:
                    full_text += f"\nTITLE: {getattr(entry,'title','')}\nTEXT: {text[:2500]}\n"
            if len(full_text) > 5000: break
        except: continue
        
    return full_text, source_link

def generate_blog_content(client, topic, raw_text):
    log("Generating Content...")
    
    # English Generation
    sys_prompt = "You are a sophisticated lifestyle columnist. Write with depth, nuance, and flow."
    user_prompt = (
        f"TOPIC: {topic}\nSOURCE DATA:\n{raw_text[:45000]}\n\n"
        "INSTRUCTIONS:\n"
        "1. **TITLE**: Elegant 'English — Korean' title. Avoid 'Daily News'.\n"
        "2. **TONE**: Insightful, reflective, and practical. Not robotic.\n"
        "3. **STRUCTURE**: Narrative flow. Use <h3> for subheadings.\n"
        "4. **LENGTH**: 2000+ words.\n"
        "5. **PLACEHOLDERS**: Insert [IMAGE_1], [IMAGE_2] naturally.\n"
        "6. **JSON**: End with `{\"title_en\":\"...\", \"title_ko\":\"...\", \"keywords\":[\"k1\"...], \"products\":[\"p1\"...]}`."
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
    except: pass
    
    # Korean Translation (Natural Flow)
    ko_prompt = (
        "Translate the text below into **Natural, Sophisticated Korean**.\n"
        "- **DO NOT** use headers like 'Summary' or 'Conclusion' or 'Power Blogger Review'.\n"
        "- Write it as a continuous, flowing essay or column.\n"
        "- Use a polite, engaging tone (~해요).\n"
        "- Translate the full meaning, not just a summary.\n"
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
# 7. INJECTION & FORMATTING
# ---------------------------------------------------------------------------
def inject_visuals(html, topic, meta, source_url):
    # 1. Images (Unique per slot)
    for i in range(1, 3):
        if f"[IMAGE_{i}]" in html:
            kw = meta.get("keywords", [topic])[i-1] if meta.get("keywords") else topic
            img = generate_image_url(f"{kw} photography")
            
            # Clickable Block with referrerpolicy
            block = f"""
            <div style="margin: 40px 0; text-align: center;">
                <a href="{source_url}" target="_blank" style="display:block; cursor:pointer;">
                    <img src="{img}" alt="{kw}" style="width:100%; max-width:800px; border-radius:10px; display:block; margin:0 auto; box-shadow: 0 8px 20px rgba(0,0,0,0.1);" referrerpolicy="no-referrer">
                </a>
            </div>
            """
            html = html.replace(f"[IMAGE_{i}]", block)
            
    # 2. Products (Separate Images)
    prods = meta.get("products", [])
    if not prods: prods = [f"{topic} Essentials"]
    
    if prods:
        p_html = """
        <div style="margin-top:60px; padding:30px; background:#fff; border:1px solid #eee; border-radius:15px; box-shadow: 0 4px 15px rgba(0,0,0,0.03);">
            <h3 style="text-align:center; margin-bottom:30px; color:#222; font-weight:700;">✨ Recommended Picks</h3>
        """
        
        for p in prods[:5]:
            safe_p = quote_plus(p)
            # Distinct images for variety
            img_c = generate_image_url(f"{p} product view")
            img_a = generate_image_url(f"{p} lifestyle context")
            
            link_c = f"https://www.coupang.com/np/search?q={safe_p}"
            link_a = f"https://www.amazon.com/s?k={safe_p}"
            
            row = f"""
            <div style="display:flex; flex-wrap:wrap; gap:20px; margin-bottom:25px; padding-bottom:25px; border-bottom:1px solid #f5f5f5; align-items:center;">
                
                <!-- Coupang -->
                <a href="{link_c}" target="_blank" style="text-decoration:none; flex:0 0 auto;">
                    <div style="width:100px; height:100px; border-radius:10px; overflow:hidden; border:1px solid #eee; position:relative;">
                        <img src="{img_c}" style="width:100%; height:100%; object-fit:cover;" referrerpolicy="no-referrer">
                        <div style="position:absolute; bottom:0; width:100%; background:rgba(230,0,35,0.9); color:white; font-size:10px; text-align:center; padding:2px 0;">COUPANG</div>
                    </div>
                </a>

                <!-- Info -->
                <div style="flex:1; min-width:150px;">
                    <div style="font-size:1.1rem; font-weight:bold; color:#333; margin-bottom:8px; line-height:1.3;">{p}</div>
                    <div style="font-size:0.9rem; color:#666;">Check availability on both platforms.</div>
                </div>

                <!-- Amazon -->
                <a href="{link_a}" target="_blank" style="text-decoration:none; flex:0 0 auto;">
                    <div style="width:100px; height:100px; border-radius:10px; overflow:hidden; border:1px solid #eee; position:relative;">
                        <img src="{img_a}" style="width:100%; height:100%; object-fit:cover;" referrerpolicy="no-referrer">
                        <div style="position:absolute; bottom:0; width:100%; background:rgba(255,153,0,0.9); color:white; font-size:10px; text-align:center; padding:2px 0;">AMAZON</div>
                    </div>
                </a>
            </div>
            """
            p_html += row
        p_html += "</div>"
        html += p_html
        
    return html.replace("[AD]", AD_PLACEHOLDER)

def make_text_clickable(html, source_url):
    """Wraps text in links."""
    if not html: return ""
    try:
        soup = BS(html, "html.parser")
        for p in soup.find_all("p"):
            if p.find("a"): continue
            text = p.get_text(strip=True)
            if not text: continue
            
            new_a = soup.new_tag("a", href=source_url, target="_blank", rel="noopener noreferrer")
            new_a['style'] = "text-decoration:none; color:inherit; display:block; cursor:pointer;"
            new_a.extend(p.contents)
            p.clear(); p.append(new_a)
        return str(soup)
    except: return html

# ---------------------------------------------------------------------------
# 8. MAIN PIPELINE
# ---------------------------------------------------------------------------
def main():
    print("!!! V10.2 START !!!")
    logs = []
    success = False
    wp_link = "-"
    blog_link = "-"
    final_title = "N/A"
    
    try:
        # Env
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key: raise Exception("Missing OPENAI_API_KEY")
        client = openai.OpenAI(api_key=api_key)
        
        topic = today_topic()
        logs.append(f"Topic: {topic}")
        
        # Crawl
        raw, src_link = crawl_feeds(topic)
        if not src_link: src_link = "https://news.google.com"
        if len(raw) < 500: raw = f"Insights about {topic}."
        
        # Generate
        en_body, ko_body, meta = generate_blog_content(client, topic, raw)
        
        t_en = meta.get("title_en", f"{topic} Perspectives")
        t_ko = meta.get("title_ko", "인사이트")
        final_title = f"{clean_title(t_en)} — {clean_title(t_ko)}"
        logs.append(f"Title: {final_title}")
        
        # Assembly (High Readability CSS)
        css = "font-family:'Pretendard', 'Apple SD Gothic Neo', sans-serif; font-size:18px; line-height:1.8; color:#333; word-break:keep-all;"
        
        full_html = f"""
        <div style="{css}">
            <div class='en-section' style="margin-bottom:60px;">{en_body}</div>
            <hr style="border:0; border-top:1px solid #ddd; margin:60px 0;">
            <div class='ko-section' style="padding:30px; background-color:#fdfdfd; border-radius:16px;">
                <h3 style="margin-top:0; color:#444;">🇰🇷 한국어 인사이트</h3>
                {ko_body}
            </div>
        </div>
        """
        
        # Injections
        full_html = inject_visuals(full_html, topic, meta, src_link)
        full_html = make_text_clickable(full_html, src_link)
        
        # Hero Image (Top Priority)
        hero_kw = meta.get("keywords", [topic])[0] if meta.get("keywords") else topic
        hero_url = generate_image_url(f"{hero_kw} cinematic wallpaper")
        
        hero_block = f"""
        <div style="margin-bottom:50px; text-align:center;">
            <a href="{src_link}" target="_blank" style="display:block; cursor:pointer;">
                <img src="{hero_url}" style="width:100%; border-radius:16px; display:block; box-shadow:0 10px 30px rgba(0,0,0,0.15);" alt="Hero" referrerpolicy="no-referrer">
            </a>
        </div>
        """
        full_html = hero_block + full_html
        
        # Save
        slug = slugify(final_title)[:50]
        os.makedirs("out", exist_ok=True)
        with open(f"out/{slug}.html", "w", encoding="utf-8") as f: f.write(full_html)
        logs.append(f"Saved: out/{slug}.html")
        
        # Publish
        if os.getenv("APPLY", "false").lower() == "true":
            # WP
            from publishers.wordpress_rest import publish as wp_publish
            wp_site = os.getenv("WP_SITE_URL")
            wp_user = os.getenv("WP_USERNAME")
            wp_pass = os.getenv("WP_APP_PASSWORD")
            
            if wp_site:
                # Nuclear Option: Set date to yesterday
                yesterday = (datetime.utcnow() - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%S")
                
                res = wp_publish(
                    wp_site, wp_user, wp_pass,
                    final_title, full_html,
                    hero_image_url=hero_url,
                    slug=slug,
                    categories=[1],
                    date=yesterday,
                    date_gmt=yesterday,
                    status='publish'
                )
                
                # Force Update again just to be safe
                if res.get("id"):
                    pid = res["id"]
                    try:
                        requests.post(
                            f"{wp_site.rstrip('/')}/wp-json/wp/v2/posts/{pid}",
                            auth=(wp_user, wp_pass),
                            json={"status": "publish", "date": yesterday, "date_gmt": yesterday}
                        )
                    except: pass
                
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
                except Exception as e: logs.append(f"Blog Err: {e}")
                
            success = True
        else:
            logs.append("Dry-Run Mode.")
            success = True
            
    except Exception as e:
        logs.append(f"CRASH: {traceback.format_exc()}")
        success = False
        
    finally:
        msg = "\n".join(logs[-12:])
        notify_telegram(f"[{'SUCCESS' if success else 'FAIL'}] Deploy V10.2", msg, success)
        sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
