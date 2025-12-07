# -*- coding: utf-8 -*-
"""
deploy_all.py — V9.3 (Resilient Edition)
- FIX: Cloudinary 401 오류 발생 시 프로그램이 죽지 않고 원본 URL 사용 (Graceful Fallback).
- FIX: 'self_improvement' 등 뉴스 부족 시 대체 키워드(wellness, productivity)로 재시도.
- FIX: 텔레그램 알림 중복 제거 (최종 1회 발송).
- FEAT: 본문/이미지 클릭 시 원본 이동 (Clickable Source).
- FEAT: 쿠팡/아마존 상품 추천 강화.
"""

import os
import sys
import time
import re
import json
import random
import traceback
import datetime
from urllib.parse import quote_plus
from bs4 import BeautifulSoup as BS
from slugify import slugify

# ---------------------------------------------------------------------------
# 1. IMPORTS
# ---------------------------------------------------------------------------
try:
    import openai
    import trafilatura
    import requests
    import feedparser
    from fake_useragent import UserAgent
except ImportError as e:
    print(f"[SYS] Critical import failed: {e}")
    sys.exit(1)

# ---------------------------------------------------------------------------
# 2. CONFIGURATION
# ---------------------------------------------------------------------------
TOPICS = [
    "k-beauty", "k-cafe", "fashion", "book", "music", "movie",
    "blockchain", "economy", "it/tech", "global_affairs", "coffee",
    "photo", "travel", "health", "self_improvement"
]

MAX_FEED_ENTRIES = int(os.getenv("MAX_FEED_ENTRIES", "40"))
AD_PLACEHOLDER = "<div class='ad-placeholder' style='text-align:center; margin: 30px 0; padding: 20px; background: #f8f9fa;'>[AD_SLOT]</div>"

# ---------------------------------------------------------------------------
# 3. UTILITIES
# ---------------------------------------------------------------------------
def log(*args, **kwargs):
    try: print("[DBG]", *args, **kwargs)
    except: pass

def get_random_header():
    try: return {"User-Agent": UserAgent().random, "Referer": "https://www.google.com/"}
    except: return {"User-Agent": "Mozilla/5.0", "Referer": "https://www.google.com/"}

def today_topic():
    offset = int(os.getenv("ROTATION_OFFSET") or "0")
    day_index = int((time.time() + offset * 86400) / 86400)
    idx = day_index % len(TOPICS)
    t = TOPICS[idx]
    log(f"Topic Selection: {t} (idx={idx})")
    return t

def get_feed_urls_for_topic(topic):
    """
    Returns a list of URLs to try. If one fails (empty), next is used.
    """
    keywords = [f"{topic} news"]
    
    # Fallback keywords for tricky topics
    if topic == "self_improvement":
        keywords = ["self improvement tips", "personal growth news", "productivity hacks", "mindfulness news", "wellness trends"]
    elif topic == "health":
        keywords = ["health news", "medical breakthroughs", "nutrition tips", "fitness trends"]
    elif topic == "k-beauty":
        keywords = ["k-beauty trends", "korean skincare news", "korean makeup products"]
        
    urls = []
    for k in keywords:
        q = quote_plus(k)
        urls.append(f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en")
    
    return urls

# ---------------------------------------------------------------------------
# 4. TELEGRAM (Single Shot)
# ---------------------------------------------------------------------------
def send_telegram_notification(title, body_text, success=True):
    bot = os.getenv("TELEGRAM_BOT_TOKEN")
    chat = os.getenv("TELEGRAM_CHAT_ID")
    if not bot or not chat: return False

    try:
        icon = "✅" if success else "❌"
        # Truncate logs if too long
        if len(body_text) > 3000: 
            body_text = body_text[:3000] + "\n...[Log Truncated]"
        
        final_msg = f"{icon} {title}\n\n{body_text}"
        
        url = f"https://api.telegram.org/bot{bot}/sendMessage"
        payload = {"chat_id": chat, "text": final_msg} # Plain text
        
        requests.post(url, json=payload, timeout=10)
        return True
    except:
        return False

# ---------------------------------------------------------------------------
# 5. WP PREFLIGHT
# ---------------------------------------------------------------------------
def check_wp_preflight_or_abort():
    if os.getenv("APPLY", "false").lower() != "true": return True
    
    site = os.getenv("WP_SITE_URL")
    user = os.getenv("WP_USERNAME")
    pw = os.getenv("WP_APP_PASSWORD")
    
    if not (site and user and pw):
        raise Exception("WP Credentials missing.")

    try:
        r = requests.get(site.rstrip("/") + "/wp-json/wp/v2/users/me", auth=(user, pw), timeout=10)
        if r.status_code != 200:
            raise Exception(f"WP Auth Failed: {r.status_code}")
    except Exception as e:
        raise Exception(f"WP Connection Error: {e}")
    return True

# ---------------------------------------------------------------------------
# 6. SAFE FETCH & AI
# ---------------------------------------------------------------------------
def safe_openai_chat(create_fn, model, messages, max_tokens=1000):
    for i in range(3):
        try:
            return create_fn(model=model, messages=messages, max_tokens=max_tokens)
        except Exception as e:
            if "429" in str(e):
                time.sleep(2 * (i + 1))
                continue
            return None
    return None

def safe_trafilatura_fetch(url):
    try:
        return trafilatura.fetch_url(url)
    except:
        try:
            r = requests.get(url, headers=get_random_header(), timeout=10)
            return r.text if r.status_code == 200 else None
        except:
            return None

# ---------------------------------------------------------------------------
# 7. IMAGE HANDLING (Robust Fallback)
# ---------------------------------------------------------------------------
def generate_ai_image(prompt, variant=""):
    q = quote_plus(f"{prompt} {variant}".strip())
    # Pollinations URL
    return f"https://image.pollinations.ai/prompt/{q}?nologo=true&width=1024&height=600&seed={random.randint(0,99999)}"

def ensure_uploaded_image_url(url):
    """
    Tries to upload to Cloudinary. 
    CRITICAL FIX: If Cloudinary fails (401/400 etc), RETURNS THE ORIGINAL URL instead of None.
    """
    if not url: return None
    
    # 1. Try Cloudinary
    try:
        from publishers.wordpress_rest import cloudinary_upload_if_configured
        cloud_url = cloudinary_upload_if_configured(url)
        if cloud_url and cloud_url.startswith("http"):
            return cloud_url
    except Exception as e:
        log(f"[IMG] Cloudinary upload failed ({e}). Using original.")

    # 2. Fallback: Return original URL (pollinations) so image still shows
    return url

# ---------------------------------------------------------------------------
# 8. CONTENT GENERATION
# ---------------------------------------------------------------------------
def fetch_and_aggregate_feeds(topic):
    # Retry logic for topics with sparse news
    urls = get_feed_urls_for_topic(topic)
    
    aggr = []
    valid = []
    
    for url in urls:
        log(f"[FEED] Trying: {url}")
        try:
            feed = feedparser.parse(url)
            entries = getattr(feed, 'entries', [])[:MAX_FEED_ENTRIES]
            if not entries: continue # Try next URL
            
            # Extract content
            for e in entries:
                link = getattr(e, 'link', '')
                title = getattr(e, 'title', '')
                if not link: continue
                
                raw = safe_trafilatura_fetch(link)
                txt = ""
                if raw:
                    if trafilatura: txt = trafilatura.extract(raw) or ""
                    else: txt = BS(raw, "html.parser").get_text()
                    
                if len(txt) > 200:
                    aggr.append(f"TITLE: {title}\nTEXT: {txt[:2000]}\nLINK: {link}\n")
                    valid.append({'title':title, 'link':link})
            
            # If we found enough content, break loop
            if len(valid) >= 1: break
            
        except Exception as e:
            log(f"[FEED] Error parsing {url}: {e}")
            
    return "\n".join(aggr), valid

def generate_content_with_llm(client, topic, source_text):
    # 1. English Content
    sys_prompt = "You are a professional lifestyle editor. Create a high-quality blog post."
    user_prompt = (
        f"TOPIC: {topic}\nSOURCE DATA:\n{source_text[:35000]}\n\n"
        "TASK:\n"
        "1. Write a structured article in English (Intro, Body with <h3>, Conclusion).\n"
        "2. Insert [IMAGE_1], [IMAGE_2] placeholders.\n"
        "3. Insert [AD] placeholder.\n"
        "4. Output JSON at the end: {'title_en':..., 'title_ko':..., 'products': ['item1', 'item2'...]}\n"
    )
    
    resp = safe_openai_chat(client.chat.completions.create, "gpt-4o-mini",
                            [{"role":"system", "content":sys_prompt}, {"role":"user", "content":user_prompt}], 
                            max_tokens=3500)
    
    if not resp: raise Exception("LLM EN generation failed.")
    en_raw = resp.choices[0].message.content
    
    # JSON Extract
    json_data = {}
    try:
        m = re.search(r"```json\s*(\{.*?\})\s*```", en_raw, flags=re.S)
        if m:
            json_data = json.loads(m.group(1))
            en_raw = en_raw.replace(m.group(0), "")
    except: pass
    
    # 2. Korean Content (Rich Blog Style)
    ko_prompt = (
        "Translate and rewrite the English content into a **popular Korean blog style**.\n"
        "GUIDELINES:\n"
        "- Tone: Friendly, engaging (~해요, ~네요).\n"
        "- Use emojis (✨, 💡) to make it lively.\n"
        "- Keep HTML structure (<p>, <h3>).\n"
        "- Add a clear 'Conclusion' section.\n"
        f"CONTENT:\n{en_raw[:25000]}"
    )
    
    resp_ko = safe_openai_chat(client.chat.completions.create, "gpt-4o-mini",
                               [{"role":"user", "content":ko_prompt}],
                               max_tokens=4000)
    
    ko_html = resp_ko.choices[0].message.content if resp_ko else "<p>내용 생성 실패.</p>"
    
    return en_raw, ko_html, json_data

# ---------------------------------------------------------------------------
# 9. INJECTIONS & POST-PROCESSING
# ---------------------------------------------------------------------------
def make_clickable(html, target_url):
    """Wraps text/images in <a> tags linking to source."""
    if not target_url: return html
    soup = BS(html, "html.parser")
    
    # Wrap Paragraphs
    for p in soup.find_all("p"):
        if p.find("a"): continue
        if not p.get_text(strip=True): continue
        
        new_a = soup.new_tag("a", href=target_url, target="_blank", rel="noopener noreferrer")
        new_a['style'] = "text-decoration:none; color:inherit; display:block;"
        # Transfer contents
        new_a.extend(p.contents)
        p.clear()
        p.append(new_a)

    return str(soup)

def inject_visuals_and_products(html, topic, json_data, source_url):
    # 1. Images
    placeholders = ["[IMAGE_1]", "[IMAGE_2]", "[IMAGE_3]"]
    for ph in placeholders:
        if ph in html:
            p_img = f"{topic} aesthetic"
            if topic == "self_improvement": p_img = "morning yoga meditation sunlight wellness"
            
            src = ensure_uploaded_image_url(generate_ai_image(p_img))
            
            # Clickable Image
            img_tag = f"""
            <div style="margin:25px 0; text-align:center;">
                <a href="{source_url}" target="_blank">
                    <img src="{src}" alt="{topic}" style="max-width:100%; height:auto; border-radius:10px; display:block; margin:0 auto; box-shadow:0 4px 10px rgba(0,0,0,0.1);">
                </a>
            </div>
            """
            html = html.replace(ph, img_tag, 1)

    # 2. Ads
    html = html.replace("[AD]", AD_PLACEHOLDER)
    
    # 3. Products
    products = json_data.get("products", [])
    if not products and topic == "self_improvement":
        products = ["Yoga Mat", "Meditation Cushion", "Journal Notebook", "Herbal Tea"]
    
    if products:
        prod_section = "<div style='margin-top:40px; padding-top:20px; border-top:1px solid #eee;'>"
        prod_section += "<h3 style='text-align:center;'>✨ Recommended Items</h3>"
        
        for prod in products[:5]:
            p_src = ensure_uploaded_image_url(generate_ai_image(prod, "product white background"))
            link_c = f"https://www.coupang.com/np/search?q={quote_plus(prod)}"
            link_a = f"https://www.amazon.com/s?k={quote_plus(prod)}"
            
            block = f"""
            <div style="display:flex; gap:15px; margin-bottom:20px; align-items:center; background:#fff; padding:10px; border-radius:8px;">
                <a href="{link_c}" target="_blank" style="flex-shrink:0;">
                    <img src="{p_src}" style="width:100px; height:100px; object-fit:cover; border-radius:8px;">
                </a>
                <div style="flex-grow:1;">
                    <div style="font-weight:bold; font-size:1.1em; margin-bottom:5px;">{prod}</div>
                    <div style="font-size:0.9em;">
                        <a href="{link_c}" target="_blank" style="color:#E60023; font-weight:bold; text-decoration:none; margin-right:10px;">🚀 Coupang</a>
                        <a href="{link_a}" target="_blank" style="color:#FF9900; font-weight:bold; text-decoration:none;">🛒 Amazon</a>
                    </div>
                </div>
            </div>
            """
            prod_section += block
        prod_section += "</div>"
        html += prod_section
        
    return html

# ---------------------------------------------------------------------------
# 10. MAIN
# ---------------------------------------------------------------------------
def main():
    logs = []
    final_title = "N/A"
    wp_link = "-"
    success = False
    
    print("!!! deploy_all.py V9.3 STARTED !!!")
    
    try:
        # Check Env
        if not os.getenv("OPENAI_API_KEY"): raise Exception("No OPENAI_API_KEY.")
        client = openai.OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        
        topic = today_topic()
        logs.append(f"Topic: {topic}")
        
        # Aggregation (with Fallback)
        src_text, entries = fetch_and_aggregate_feeds(topic)
        if not entries: raise Exception(f"No entries for {topic} even after retries.")
        
        source_link = entries[0]['link']
        
        # Generation
        log("Generating Content...")
        en_html, ko_html, meta = generate_content_with_llm(client, topic, src_text)
        
        t_en = meta.get("title_en", entries[0]['title'])
        t_ko = meta.get("title_ko", "오늘의 업데이트")
        
        # Helper: Clean Title
        def dedup(t):
            parts = [p.strip() for p in re.split(r'[-—]', t) if p.strip()]
            return " — ".join(list(dict.fromkeys(parts))) # remove dupes
            
        final_title = dedup(f"{t_en} — {t_ko}")
        
        # Body Assembly
        wrapper_style = "font-family: 'Helvetica Neue', Arial, sans-serif; line-height: 1.8; color: #333;"
        full_body = f"""
        <div style="{wrapper_style}">
            <div class='lang-en'>{en_html}</div>
            <hr style="border: 0; border-top: 2px solid #eee; margin: 40px 0;">
            <div class='lang-ko'>{ko_html}</div>
        </div>
        """
        
        # Injections
        full_body = inject_visuals_and_products(full_body, topic, meta, source_link)
        
        # Clickability
        full_body = make_clickable(full_body, source_link)
        
        # Hero Image
        hero_prompt = f"{topic} wallpaper"
        if topic == "self_improvement": hero_prompt = "calm nature yoga sunlight"
        hero_url = ensure_uploaded_image_url(generate_ai_image(hero_prompt, "4k"))
        
        # Hero HTML
        hero_html = f"""
        <div style="margin-bottom:30px;">
            <a href="{source_link}" target="_blank">
                <img src="{hero_url}" style="width:100%; border-radius:10px; display:block;" alt="Hero">
            </a>
        </div>
        """
        final_html = hero_html + full_body
        
        # Save Artifact
        slug = slugify(t_en)[:50]
        os.makedirs("out", exist_ok=True)
        with open(f"out/{slug}.html", "w", encoding="utf-8") as f:
            f.write(final_html)
        logs.append(f"Generated: out/{slug}.html")
        
        # Publish
        is_apply = os.getenv("APPLY", "false").lower() == "true"
        if is_apply:
            check_wp_preflight_or_abort()
            
            from publishers.wordpress_rest import publish as wp_publish
            wp_site = os.getenv("WP_SITE_URL")
            wp_user = os.getenv("WP_USERNAME")
            wp_pass = os.getenv("WP_APP_PASSWORD")
            
            res = wp_publish(
                wp_site, wp_user, wp_pass,
                final_title, final_html,
                hero_image_url=hero_url,
                slug=slug,
                categories=[1]
            )
            
            wp_link = res.get("link", "Error")
            logs.append(f"WP Published: {wp_link}")
            
            # Blogger
            if os.getenv("BLOGGER_BLOG_ID"):
                try:
                    from publishers.blogger_v3 import publish as blogger_publish
                    b_res = blogger_publish(os.getenv("BLOGGER_BLOG_ID"), final_title, final_html, is_draft=False, labels=[topic])
                    logs.append(f"Blogger: {b_res.get('url')}")
                except Exception as be:
                    logs.append(f"Blogger Error: {be}")
            
            success = True
        else:
            logs.append("Dry-Run Completed.")
            success = True
            
    except Exception as e:
        log(f"[CRITICAL] {traceback.format_exc()}")
        logs.append(f"Error: {e}")
        success = False
        
    finally:
        msg = "\n".join(logs)
        send_telegram_notification(f"[{'SUCCESS' if success else 'FAIL'}] {final_title}", msg, success)
        sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
