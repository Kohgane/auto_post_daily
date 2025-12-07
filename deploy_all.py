# -*- coding: utf-8 -*-
"""
deploy_all.py — V13.0 (Gemini Hybrid Engine)
- ENGINE: Hybrid AI system. Tries OpenAI first, switches to Google Gemini on error/limit.
- CONTENT: Generates rich, long-form content (no templates).
- IMAGES: Robust Pollinations URLs with max-z-index for clickability.
- WP: 'Now' date strategy for visibility.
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
    import requests
    import feedparser
    import trafilatura
    from fake_useragent import UserAgent
    import openai
except ImportError:
    print("[SYS] Basic libraries missing. Please pip install openai requests feedparser trafilatura fake-useragent")
    sys.exit(1)

# Try importing Gemini
try:
    import google.generativeai as genai
    HAS_GEMINI = True
except ImportError:
    HAS_GEMINI = False
    print("[SYS] Warning: google-generativeai not installed. Gemini fallback disabled.")

# ---------------------------------------------------------------------------
# 2. CONFIG
# ---------------------------------------------------------------------------
TOPICS = [
    "k-beauty", "k-cafe", "fashion", "book", "music", "movie",
    "blockchain", "economy", "it/tech", "global_affairs", "coffee",
    "photo", "travel", "health", "self_improvement"
]

AD_PLACEHOLDER = """
<div style="margin: 50px 0; padding: 20px; background: #fdfdfd; border: 1px solid #eee; text-align: center; border-radius: 8px;">
    <div style="font-size: 0.7rem; color: #ccc; margin-bottom: 5px;">SPONSORED</div>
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
    if not t: return "Daily Insights"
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
    queries = [f"{topic} news", f"{topic} trends"]
    if topic == "self_improvement":
        queries = ["personal growth", "productivity", "mindfulness", "success habits"]
    return [f"https://news.google.com/rss/search?q={quote_plus(q)}&hl=en-US&gl=US&ceid=US:en" for q in queries]

# ---------------------------------------------------------------------------
# 4. AI ENGINES (OpenAI + Gemini)
# ---------------------------------------------------------------------------
def call_gemini(prompt):
    """
    Calls Google Gemini API.
    """
    if not HAS_GEMINI: return None
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key: return None
    
    try:
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel('gemini-pro')
        resp = model.generate_content(prompt)
        return resp.text
    except Exception as e:
        log(f"Gemini Error: {e}")
        return None

def call_openai(client, messages):
    """
    Calls OpenAI API with retry logic.
    """
    try:
        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=messages,
            max_tokens=4000
        )
        return resp.choices[0].message.content
    except Exception as e:
        log(f"OpenAI Error: {e}")
        return None

def generate_text_hybrid(client, system_role, user_prompt):
    """
    Tries OpenAI -> Falls back to Gemini.
    """
    # 1. Try OpenAI
    content = call_openai(client, [{"role":"system","content":system_role}, {"role":"user","content":user_prompt}])
    if content: return content
    
    # 2. Try Gemini
    log("Switching to Gemini...")
    full_prompt = f"{system_role}\n\n{user_prompt}"
    content = call_gemini(full_prompt)
    if content: return content
    
    raise Exception("All AI services failed.")

# ---------------------------------------------------------------------------
# 5. CONTENT GENERATION
# ---------------------------------------------------------------------------
def crawl_feeds(topic):
    urls = get_feed_urls(topic)
    full_text = ""
    source_link = None
    
    log("Crawling...")
    for url in urls:
        try:
            feed = feedparser.parse(url)
            for entry in getattr(feed, 'entries', [])[:10]:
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
            
            # Use a healthy amount of context for Gemini/GPT
            if len(full_text) > 12000: break 
        except: continue
        
    return full_text, source_link

def format_to_html(text):
    """
    Converts text to HTML paragraphs.
    """
    if not text: return ""
    text = re.sub(r'<html>|<body>|</body>|</html>', '', text)
    # Convert Markdowns
    text = re.sub(r'^\s*#+\s*(.*)', r'<h2>\1</h2>', text, flags=re.MULTILINE)
    text = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', text)
    
    # Paragraphs
    paragraphs = re.split(r'\n\s*\n', text)
    html = ""
    for p in paragraphs:
        p = p.strip()
        if not p: continue
        if "<h2>" in p or "<h3>" in p:
            html += f"{p}\n"
        else:
            clean_p = p.replace("<p>", "").replace("</p>", "")
            html += f"<p>{clean_p}</p>\n"
    return html

def generate_blog_content(client, topic, raw_text):
    log("Generating Rich Content...")
    
    sys_prompt = "You are an expert blog writer. Write long, detailed, and rich content."
    user_prompt = (
        f"TOPIC: {topic}\nSOURCE DATA:\n{raw_text[:12000]}\n\n"
        "INSTRUCTIONS:\n"
        "1. **TITLE**: Specific & Catchy (English — Korean). Ex: '5 Ways to...' — '...하는 5가지 방법'.\n"
        "2. **CONTENT**: Write a VERY LONG blog post (2500+ words).\n"
        "   - Introduction: Hook the reader.\n"
        "   - Body: 3 distinct sections using ## Headers.\n"
        "   - Conclusion.\n"
        "3. **PLACEHOLDERS**: Insert [IMAGE_1] after Section 1, [IMAGE_2] after Section 2.\n"
        "4. **JSON**: End with `{\"title_en\":\"...\", \"title_ko\":\"...\", \"keywords\":[\"k1\"], \"products\":[\"p1\"]}`."
    )
    
    # Call Hybrid Engine
    en_text = generate_text_hybrid(client, sys_prompt, user_prompt)
    
    # Extract JSON
    meta = {}
    try:
        m = re.search(r"```json\s*(\{.*?\})\s*```", en_text, flags=re.S)
        if m:
            meta = json.loads(m.group(1))
            en_text = en_text.replace(m.group(0), "")
    except: pass
    
    # Translate
    log("Translating...")
    ko_sys = "You are a professional translator. Translate to natural Korean (~해요)."
    ko_user = f"Translate the following text to Korean. Keep HTML/Markdown structure.\n\n{en_text[:15000]}"
    
    ko_text = generate_text_hybrid(client, ko_sys, ko_user)
    
    return format_to_html(en_text), format_to_html(ko_text), meta

# ---------------------------------------------------------------------------
# 6. IMAGE & INJECTION
# ---------------------------------------------------------------------------
def generate_ai_image_url(prompt):
    # Ultra-simple prompt for URL stability
    clean = re.sub(r'[^a-zA-Z\s]', '', prompt).split()[:2] # First 2 words only
    safe = quote_plus(" ".join(clean) + " aesthetic")
    seed = random.randint(1, 999999)
    return f"https://image.pollinations.ai/prompt/{safe}?nologo=true&seed={seed}&width=1024&height=600"

def assemble_html(topic, en_html, ko_html, meta, source_url):
    # Inject Images
    keywords = meta.get("keywords", [topic])
    for i in range(1, 3):
        kw = keywords[i-1] if len(keywords) >= i else topic
        img_url = generate_ai_image_url(kw)
        
        # Clickable Block with MAX Z-INDEX
        block = f"""
        <div style="margin: 40px 0; text-align: center; position:relative; z-index:100;">
            <a href="{source_url}" target="_blank" style="display:block; cursor:pointer; position:relative; z-index:2147483647;">
                <img src="{img_url}" alt="{kw}" style="width:100%; max-width:800px; border-radius:12px; display:block; margin:0 auto;" referrerpolicy="no-referrer">
            </a>
            <p style="color:#999; font-size:0.8rem;">{kw}</p>
        </div>
        """
        # Try replacing placeholders
        if f"[IMAGE_{i}]" in en_html:
            en_html = en_html.replace(f"[IMAGE_{i}]", block)
        else:
            # Fallback: append to a paragraph
            en_html = en_html.replace("</p>", f"</p>{block}", 1)

    # Products
    prod_html = ""
    prods = meta.get("products", [])
    if prods:
        prod_html = "<div style='margin-top:50px; padding:20px; border:1px solid #eee; border-radius:10px; background:#fff;'>"
        prod_html += "<h3 style='text-align:center;'>🛍️ Recommended</h3>"
        for p in prods[:4]:
            safe_p = quote_plus(p)
            img_c = generate_ai_image_url(p)
            img_a = generate_ai_image_url(f"{p} product")
            
            prod_html += f"""
            <div style="display:flex; gap:15px; margin-bottom:15px; border-bottom:1px dashed #eee; padding-bottom:10px; align-items:center;">
                <div style="flex:1; font-weight:bold;">{p}</div>
                <a href="https://www.coupang.com/np/search?q={safe_p}" target="_blank" style="z-index:2147483647;">
                    <img src="{img_c}" style="width:60px; height:60px; border-radius:5px;">
                </a>
                <a href="https://www.amazon.com/s?k={safe_p}" target="_blank" style="z-index:2147483647;">
                    <img src="{img_a}" style="width:60px; height:60px; border-radius:5px;">
                </a>
            </div>
            """
        prod_html += "</div>"
    
    css = "font-family: sans-serif; font-size: 18px; line-height: 1.8; color: #333;"
    full_html = f"""
    <div style="{css}">
        <div class='en-section'>{en_html}</div>
        {prod_html}
        <hr style="margin: 50px 0;">
        <div class='ko-section' style="background:#f9f9f9; padding:25px; border-radius:15px;">
            <h2 style="color:#0056b3;">🇰🇷 상세 번역</h2>
            {ko_html}
        </div>
        {AD_PLACEHOLDER}
    </div>
    """
    return full_html

# ---------------------------------------------------------------------------
# 7. WP DIRECT
# ---------------------------------------------------------------------------
def direct_wp_publish(site, user, pw, title, content, slug, hero_url):
    endpoint = f"{site.rstrip('/')}/wp-json/wp/v2/posts"
    auth = base64.b64encode(f"{user}:{pw}".encode()).decode()
    headers = {"Authorization": f"Basic {auth}", "Content-Type": "application/json"}
    
    mid = 0
    try:
        img_data = requests.get(hero_url, timeout=10).content
        m_ep = f"{site.rstrip('/')}/wp-json/wp/v2/media"
        m_h = headers.copy()
        m_h["Content-Disposition"] = 'attachment; filename="hero.jpg"'
        m_h["Content-Type"] = "image/jpeg"
        m_res = requests.post(m_ep, headers=m_h, data=img_data, timeout=30)
        if m_res.status_code == 201: mid = m_res.json().get("id")
    except: pass
    
    # Date: NOW (UTC)
    now_date = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%S")
    
    payload = {
        "title": title,
        "content": content,
        "status": "publish",
        "date_gmt": now_date,
        "slug": slug,
        "categories": [1],
        "featured_media": mid
    }
    
    resp = requests.post(endpoint, headers=headers, json=payload, timeout=30)
    if resp.status_code in [200, 201]:
        return resp.json().get("link")
    raise Exception(f"WP Fail: {resp.text[:200]}")

# ---------------------------------------------------------------------------
# 8. MAIN
# ---------------------------------------------------------------------------
def main():
    print("!!! V13.0 STARTED !!!")
    logs = []
    success = False
    
    try:
        # Check API Keys
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key: raise Exception("No OpenAI Key")
        client = openai.OpenAI(api_key=api_key)
        
        topic = today_topic()
        logs.append(f"Topic: {topic}")
        
        raw, src = crawl_feeds(topic)
        if not src: src = "https://news.google.com"
        
        en, ko, meta = generate_blog_content(client, topic, raw)
        
        t_en = meta.get("title_en", f"{topic} Deep Dive")
        t_ko = meta.get("title_ko", "심층 분석")
        title = f"{clean_title(t_en)} — {clean_title(t_ko)}"
        logs.append(f"Title: {title}")
        
        html = assemble_html(topic, en, ko, meta, src)
        
        # Hero
        hero_url = generate_ai_image_url(topic)
        hero_block = f"""
        <div style="margin-bottom:40px; text-align:center; position:relative; z-index:999;">
            <a href="{src}" target="_blank" style="display:block; cursor:pointer; position:relative; z-index:2147483647;">
                <img src="{hero_url}" style="width:100%; border-radius:15px; display:block;" referrerpolicy="no-referrer">
            </a>
        </div>
        """
        html = hero_block + html
        
        slug = slugify(title)[:60]
        os.makedirs("out", exist_ok=True)
        with open(f"out/{slug}.html", "w", encoding="utf-8") as f: f.write(html)
        
        if os.getenv("APPLY", "false").lower() == "true":
            if os.getenv("WP_SITE_URL"):
                l = direct_wp_publish(os.getenv("WP_SITE_URL"), os.getenv("WP_USERNAME"), os.getenv("WP_APP_PASSWORD"), title, html, slug, hero_url)
                logs.append(f"WP: {l}")
            
            if os.getenv("BLOGGER_BLOG_ID"):
                try:
                    from publishers.blogger_v3 import publish as bl
                    b = bl(os.getenv("BLOGGER_BLOG_ID"), title, html, is_draft=False, labels=[topic])
                    logs.append(f"Blog: {b.get('url')}")
                except Exception as e: logs.append(f"Blog Err: {e}")
            success = True
        else:
            logs.append("Dry-Run.")
            success = True
            
    except Exception as e:
        logs.append(f"Error: {traceback.format_exc()}")
        success = False
        
    finally:
        token = os.getenv("TELEGRAM_BOT_TOKEN")
        chat = os.getenv("TELEGRAM_CHAT_ID")
        if token and chat:
            msg = "\n".join(logs[-10:])
            try:
                requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json={"chat_id": chat, "text": f"[{'SUCCESS' if success else 'FAIL'}] V13.0\n\n{msg}"}, timeout=10)
            except: pass
        sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
