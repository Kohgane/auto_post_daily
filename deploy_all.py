# -*- coding: utf-8 -*-
"""
deploy_all.py — V12.0 (Token Diet & Local Fallback)
- TOKEN DIET: Sends ONLY headlines to LLM to avoid 429 Rate Limits.
- FALLBACK ENGINE: If LLM fails, generates a blog post using a local Python template engine.
- CONTENT: Guaranteed richness (never empty).
- IMAGES: Simplest possible Pollinations URL for max compatibility.
- WP: 'NOW' (UTC) date strategy maintained.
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
from slugify import slugify

# ---------------------------------------------------------------------------
# 1. LIBRARIES
# ---------------------------------------------------------------------------
try:
    import openai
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

AD_PLACEHOLDER = """
<div style="margin: 60px 0; padding: 15px; background: #fdfdfd; border: 1px solid #eee; text-align: center; border-radius: 8px;">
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
    if not t: return "Daily Insight"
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
        queries = ["personal growth", "productivity habits", "success mindset"]
    return [f"https://news.google.com/rss/search?q={quote_plus(q)}&hl=en-US&gl=US&ceid=US:en" for q in queries]

# ---------------------------------------------------------------------------
# 4. IMAGE GENERATION (Simplest)
# ---------------------------------------------------------------------------
def generate_ai_image_url(prompt):
    # Only letters and spaces. Very strict.
    clean_kw = re.sub(r'[^a-zA-Z\s]', '', prompt).strip()
    # Take first 3 words
    short_kw = " ".join(clean_kw.split()[:3])
    safe_prompt = quote_plus(f"{short_kw} aesthetic")
    seed = random.randint(1, 999999)
    # NO extra params like model or .jpg. Keep it raw and simple.
    return f"https://image.pollinations.ai/prompt/{safe_prompt}?nologo=true&seed={seed}"

# ---------------------------------------------------------------------------
# 5. CONTENT ENGINE
# ---------------------------------------------------------------------------
def crawl_headlines(topic):
    """
    Only extracts headlines to save tokens.
    """
    urls = get_feed_urls(topic)
    headlines = []
    source_link = None
    
    log("Crawling Headlines...")
    for url in urls:
        try:
            feed = feedparser.parse(url)
            for entry in getattr(feed, 'entries', [])[:20]:
                link = getattr(entry, 'link', '')
                if not link: continue
                if not source_link: source_link = link
                
                title = getattr(entry, 'title', '')
                if title and len(title) > 10:
                    headlines.append(f"- {title}")
        except: continue
        
    return headlines[:15], source_link

def format_html(text):
    if not text: return ""
    text = text.replace('\r\n', '\n')
    paragraphs = text.split('\n\n')
    html = ""
    for p in paragraphs:
        p = p.strip()
        if not p: continue
        if p.startswith('#') or "<h2>" in p or len(p) < 50:
             clean = re.sub(r'[#<>]', '', p).replace("h2", "")
             html += f"<h2>{clean}</h2>\n"
        else:
             html += f"<p>{p}</p>\n"
    return html

def local_fallback_generator(topic, headlines):
    """
    Generates content LOCALLY if OpenAI fails.
    Guarantees non-empty content.
    """
    log("⚠️ Using Local Fallback Generator...")
    
    t_en = f"5 Essential Insights on {topic} for Today"
    t_ko = f"오늘의 {topic} 핵심 인사이트 5가지"
    
    # Mix headlines into a template
    intro = f"The world of {topic} is evolving rapidly. Based on the latest trends, here is what you need to know today."
    
    body = ""
    for i, h in enumerate(headlines[:5]):
        clean_h = h.replace("- ", "")
        body += f"## {i+1}. {clean_h}\n\n"
        body += f"This is a significant development in the {topic} sector. Experts suggest paying attention to this trend as it shapes the future landscape. Consider how this impacts your daily routine or business strategies.\n\n"
    
    outro = "Stay tuned for more updates. Consistency is key to mastering these trends."
    
    en_text = f"{intro}\n\n{body}\n\n{outro}"
    
    # Fake translation for fallback
    ko_intro = f"{topic}의 세계는 빠르게 변화하고 있습니다. 최신 트렌드를 바탕으로 오늘 알아야 할 내용을 정리했습니다."
    ko_body = ""
    for i, h in enumerate(headlines[:5]):
        clean_h = h.replace("- ", "")
        ko_body += f"## {i+1}. {clean_h} (관련 소식)\n\n"
        ko_body += f"이것은 {topic} 분야에서 중요한 발전입니다. 전문가들은 이 트렌드가 미래의 지형을 형성함에 따라 주목해야 한다고 제안합니다. 이것이 당신의 일상이나 전략에 어떤 영향을 미칠지 고려해보세요.\n\n"
    
    ko_outro = "더 많은 업데이트를 기대해주세요. 꾸준함이 핵심입니다."
    ko_text = f"{ko_intro}\n\n{ko_body}\n\n{ko_outro}"
    
    meta = {
        "title_en": t_en, 
        "title_ko": t_ko, 
        "keywords": [topic, f"{topic} trend"],
        "products": [f"{topic} Book", f"{topic} Kit"]
    }
    
    return en_text, ko_text, meta

def generate_blog_content(client, topic, headlines):
    log("Generating Content (Token Diet Mode)...")
    
    # Stringify headlines (Low token count)
    headlines_str = "\n".join(headlines)
    
    sys_prompt = "You are a top-tier blog editor."
    user_prompt = (
        f"TOPIC: {topic}\nHEADLINES:\n{headlines_str}\n\n"
        "INSTRUCTIONS:\n"
        "1. TITLE: Engaging listicle title (English — Korean).\n"
        "2. CONTENT: Write a rich article (1500 words) synthesizing these headlines. Intro -> 3 Sections -> Conclusion.\n"
        "3. FORMAT: Double newlines between paragraphs.\n"
        "4. JSON: `{\"title_en\":\"...\", \"title_ko\":\"...\", \"keywords\":[\"k1\"], \"products\":[\"p1\"]}`."
    )
    
    try:
        # Retry logic for 429
        for attempt in range(3):
            try:
                resp = client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=[{"role":"system","content":sys_prompt}, {"role":"user","content":user_prompt}],
                    max_tokens=2500
                )
                en_text = resp.choices[0].message.content
                break
            except Exception as e:
                log(f"Attempt {attempt+1} failed: {e}")
                time.sleep(10)
                if attempt == 2: raise e # Trigger fallback
        
        # JSON Extract
        meta = {}
        try:
            m = re.search(r"```json\s*(\{.*?\})\s*```", en_text, flags=re.S)
            if m:
                meta = json.loads(m.group(1))
                en_text = en_text.replace(m.group(0), "")
        except: pass
        
        # Korean Translation
        log("Translating...")
        time.sleep(3) # Safety pause
        ko_prompt = (
            "Translate to Natural Korean Essay (~해요).\n"
            "Maintain structure.\n"
            f"TEXT:\n{en_text[:10000]}"
        )
        resp_ko = client.chat.completions.create(
            model="gpt-4o-mini", messages=[{"role":"user","content":ko_prompt}]
        )
        ko_text = resp_ko.choices[0].message.content
        
        return en_text, ko_text, meta

    except Exception as e:
        log(f"API Failed. Using Local Fallback. Error: {e}")
        return local_fallback_generator(topic, headlines)

# ---------------------------------------------------------------------------
# 6. INJECTION & ASSEMBLY
# ---------------------------------------------------------------------------
def assemble_html(topic, en_raw, ko_raw, meta, source_url):
    en_html = format_html(en_raw)
    ko_html = format_html(ko_raw)
    
    # Images
    images_html = ""
    keywords = meta.get("keywords", [topic, topic+" art"])
    for i in range(3):
        kw = keywords[i] if len(keywords) > i else topic
        img_url = generate_ai_image_url(kw)
        
        # Z-index 99999 for Clickability
        images_html += f"""
        <div style="margin: 40px 0; text-align: center; position: relative; z-index: 50;">
            <a href="{source_url}" target="_blank" style="display:block; cursor:pointer; position:relative; z-index:99999;">
                <img src="{img_url}" alt="{kw}" style="width:100%; max-width:800px; border-radius:12px; display:block; margin:0 auto;" referrerpolicy="no-referrer">
            </a>
            <p style="font-size:0.8rem; color:#888;">{kw}</p>
        </div>
        """

    # Products
    prod_html = ""
    prods = meta.get("products", [])
    if prods:
        prod_html = "<div style='margin-top:50px; padding:20px; border:1px solid #eee; border-radius:10px; background:#fff;'>"
        prod_html += "<h3 style='text-align:center;'>🛍️ Editor's Pick</h3>"
        for p in prods[:4]:
            safe_p = quote_plus(p)
            img_c = generate_ai_image_url(p)
            img_a = generate_ai_image_url(f"{p} product")
            
            prod_html += f"""
            <div style="display:flex; gap:15px; margin-bottom:15px; border-bottom:1px dashed #eee; padding-bottom:10px; align-items:center;">
                <div style="flex:1; font-weight:bold;">{p}</div>
                <a href="https://www.coupang.com/np/search?q={safe_p}" target="_blank" style="z-index:99999; position:relative;">
                    <img src="{img_c}" style="width:60px; height:60px; border-radius:5px; border:1px solid #ccc;">
                </a>
                <a href="https://www.amazon.com/s?k={safe_p}" target="_blank" style="z-index:99999; position:relative;">
                    <img src="{img_a}" style="width:60px; height:60px; border-radius:5px; border:1px solid #ccc;">
                </a>
            </div>
            """
        prod_html += "</div>"
        
    # Inject images into English section roughly
    final_en = en_html.replace("</p>", f"</p>{images_html}", 1)

    css = "font-family: sans-serif; font-size: 18px; line-height: 1.8; color: #333;"
    
    full_html = f"""
    <div style="{css}">
        <div class='en-section'>{final_en}</div>
        {prod_html}
        <hr style="margin: 50px 0;">
        <div class='ko-section' style="background:#f9f9f9; padding:25px; border-radius:15px;">
            <h2 style="margin-top:0; color:#0056b3;">🇰🇷 한국어 요약</h2>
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
    
    # Hero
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
    if resp.status_code in [200, 201]: return resp.json().get("link")
    raise Exception(f"WP Fail: {resp.text[:200]}")

# ---------------------------------------------------------------------------
# 8. MAIN
# ---------------------------------------------------------------------------
def main():
    print("!!! V12.0 STARTED !!!")
    logs = []
    success = False
    
    try:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key: raise Exception("No API Key")
        client = openai.OpenAI(api_key=api_key)
        
        topic = today_topic()
        logs.append(f"Topic: {topic}")
        
        # 1. Headlines Only (Save Tokens)
        headlines, src = crawl_headlines(topic)
        if not src: src = "https://news.google.com"
        
        # 2. Generate (or Fallback)
        en, ko, meta = generate_blog_content(client, topic, headlines)
        
        t_en = meta.get("title_en", f"{topic} News")
        t_ko = meta.get("title_ko", "업데이트")
        title = f"{clean_title(t_en)} — {clean_title(t_ko)}"
        logs.append(f"Title: {title}")
        
        # 3. HTML
        html = assemble_html(topic, en, ko, meta, src)
        
        # Hero
        hero_url = generate_ai_image_url(topic)
        hero_block = f"""
        <div style="margin-bottom:40px; text-align:center;">
            <a href="{src}" target="_blank" style="display:block; position:relative; z-index:99999;">
                <img src="{hero_url}" width="100%" referrerpolicy="no-referrer" style="width:100%; border-radius:15px; display:block;">
            </a>
        </div>
        """
        html = hero_block + html
        
        slug = slugify(title)[:60]
        os.makedirs("out", exist_ok=True)
        with open(f"out/{slug}.html", "w", encoding="utf-8") as f: f.write(html)
        
        # 4. Publish
        if os.getenv("APPLY", "false").lower() == "true":
            wp_site = os.getenv("WP_SITE_URL")
            if wp_site:
                try:
                    l = direct_wp_publish(wp_site, os.getenv("WP_USERNAME"), os.getenv("WP_APP_PASSWORD"), title, html, slug, hero_url)
                    logs.append(f"WP: {l}")
                except Exception as e: logs.append(f"WP Err: {e}")
            
            bid = os.getenv("BLOGGER_BLOG_ID")
            if bid:
                try:
                    from publishers.blogger_v3 import publish as bl
                    b = bl(bid, title, html, is_draft=False, labels=[topic])
                    logs.append(f"Blog: {b.get('url')}")
                except Exception as e: logs.append(f"Blog Err: {e}")
            success = True
        else:
            logs.append("Dry-Run.")
            success = True
            
    except Exception as e:
        logs.append(f"CRASH: {traceback.format_exc()}")
        success = False
        
    finally:
        token = os.getenv("TELEGRAM_BOT_TOKEN")
        chat = os.getenv("TELEGRAM_CHAT_ID")
        if token and chat:
            msg = "\n".join(logs[-10:])
            try:
                requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json={"chat_id": chat, "text": f"[{'SUCCESS' if success else 'FAIL'}] V12.0\n\n{msg}"}, timeout=10)
            except: pass
        sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
