# -*- coding: utf-8 -*-
"""
deploy_all.py — V9.2 Stable
- Fixes "No feed entries found" by adding fallback search queries.
- Includes LOGS in both Success and Failure Telegram notifications.
- Ensures images are visible on both WP and Blogger (Absolute URLs).
- Rich content generation with Yoga/Meditation product integration.
"""

import os
import sys
import time
import re
import json
import random
import traceback
import datetime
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
    openai = trafilatura = requests = feedparser = UserAgent = None

# ---------------------------------------------------------------------------
# 2. CONFIGURATION & FALLBACK TOPICS
# ---------------------------------------------------------------------------
TOPICS = [
    "k-beauty", "k-cafe", "fashion", "book", "music", "movie",
    "blockchain", "economy", "it/tech", "global_affairs", "coffee",
    "photo", "travel", "health", "self_improvement"
]

# 토픽별 검색어가 실패할 경우 사용할 백업 검색어 매핑
TOPIC_FALLBACKS = {
    "self_improvement": ["personal growth", "wellness tips", "meditation yoga", "mental health"],
    "k-beauty": ["korean skincare", "korean cosmetics trends"],
    "health": ["fitness trends", "healthy lifestyle"],
    "economy": ["global market news", "finance trends"],
    "it/tech": ["technology news", "ai developments"]
}

MIN_HTML_TEXT_LEN = int(os.getenv("MIN_HTML_TEXT_LEN", "1500"))
MAX_FEED_ENTRIES = int(os.getenv("MAX_FEED_ENTRIES", "50"))
AD_PLACEHOLDER = "<div class='ad-placeholder' style='text-align:center;margin:30px 0;'>[AD_SLOT]</div>"

# ---------------------------------------------------------------------------
# 3. UTILITIES
# ---------------------------------------------------------------------------
def log(*args, **kwargs):
    try: print("[DBG]", *args, **kwargs)
    except: pass

def get_random_header():
    try: return {"User-Agent": UserAgent().random, "Referer": "https://www.google.com/"}
    except: return {"User-Agent": "Mozilla/5.0", "Referer": "https://www.google.com/"}

def clean_title(t):
    if not t: return "Daily Insights"
    t = re.sub(r'^(Title:|Subject:)\s*', '', t, flags=re.I)
    return t.split("\n")[0].strip('"\' ')

def sanitize_title_year(title):
    if not title: return title
    cur = datetime.datetime.utcnow().year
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
    log(f"Topic Index: {idx}, Topic: {t}")
    return t

def get_feed_url(query):
    q = quote_plus(f"{query} when:7d")
    return f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en"

# ---------------------------------------------------------------------------
# 4. TELEGRAM NOTIFICATION (Unified & Robust)
# ---------------------------------------------------------------------------
def send_telegram_notification(title, body_text, success=True):
    bot = os.getenv("TELEGRAM_BOT_TOKEN")
    chat = os.getenv("TELEGRAM_CHAT_ID")
    if not bot or not chat:
        log("[NOTIFY] Telegram keys missing.")
        return False
    
    try:
        icon = "✅" if success else "❌"
        # 메시지 길이 제한 처리
        if len(body_text) > 3000:
            body_text = body_text[:3000] + "\n...[Log Truncated]"
            
        final_msg = f"{icon} {title}\n\n{body_text}"
        
        url = f"https://api.telegram.org/bot{bot}/sendMessage"
        payload = {"chat_id": chat, "text": final_msg} # Plain text only
        
        r = requests.post(url, json=payload, timeout=10)
        if r.status_code == 200:
            log("[NOTIFY] Sent successfully.")
            return True
        else:
            log(f"[NOTIFY] Failed: {r.status_code} {r.text}")
            return False
    except Exception as e:
        log(f"[NOTIFY] Error: {e}")
        return False

# ---------------------------------------------------------------------------
# 5. PRE-CHECKS & SAFE WRAPPERS
# ---------------------------------------------------------------------------
def check_wp_preflight_or_abort():
    if os.getenv("APPLY", "false").lower() != "true": return True
    site = os.getenv("WP_SITE_URL")
    user = os.getenv("WP_USERNAME")
    pw = os.getenv("WP_APP_PASSWORD")
    if not (site and user and pw): raise Exception("[WP] Credentials missing")
    
    try:
        r = requests.get(site.rstrip("/") + "/wp-json/wp/v2/users/me", auth=(user, pw), timeout=10)
        if r.status_code == 200: return True
        else: raise Exception(f"[WP] Auth Failed: {r.status_code}")
    except Exception as e:
        raise Exception(f"[WP] Connection Error: {e}")

def safe_trafilatura_fetch(url):
    try:
        if trafilatura:
            raw = trafilatura.fetch_url(url)
            if raw: return raw
    except: pass
    try:
        r = requests.get(url, headers=get_random_header(), timeout=10)
        if r.status_code == 200: return r.text
    except: pass
    return None

def safe_openai_chat(create_fn, model, messages, max_tokens=2000):
    retries = 3
    for i in range(retries):
        try:
            return create_fn(model=model, messages=messages, max_tokens=max_tokens)
        except Exception as e:
            if "429" in str(e) or "Rate limit" in str(e):
                time.sleep(2 * (i + 1))
            else:
                return None
    return None

# ---------------------------------------------------------------------------
# 6. IMAGE & LINK HELPERS
# ---------------------------------------------------------------------------
def validate_image_url(url):
    if not url: return False
    try:
        r = requests.head(url, timeout=5, headers=get_random_header(), allow_redirects=True)
        return r.status_code == 200 and r.headers.get("content-type", "").startswith("image")
    except: return False

def ensure_uploaded_image_url(url):
    if validate_image_url(url): return url
    try:
        from publishers.wordpress_rest import cloudinary_upload_if_configured
        cloud = cloudinary_upload_if_configured(url)
        if cloud: return cloud
    except: pass
    return None

def generate_ai_image(prompt):
    safe = quote_plus(f"{prompt} high quality photorealistic")
    return f"https://image.pollinations.ai/prompt/{safe}?nologo=true"

def ensure_uploaded_image_data_from_generated(prompt):
    gen = generate_ai_image(prompt)
    return ensure_uploaded_image_url(gen) or gen

def make_content_clickable(html, source_url):
    """Wraps all P text and IMG in anchor tags linking to source."""
    if not html or not source_url: return html
    try:
        soup = BS(html, "html.parser")
        # Paragraphs
        for p in soup.find_all("p"):
            if p.find("a"): continue
            txt = p.get_text(strip=True)
            if not txt: continue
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
# 7. LOGIC: FETCH & GENERATE
# ---------------------------------------------------------------------------
def fetch_entries_with_fallback(topic):
    # 1. Try primary topic
    log(f"Fetching for: {topic}")
    feed = feedparser.parse(get_feed_url(topic))
    entries = getattr(feed, "entries", [])
    
    # 2. If empty, try fallbacks
    if not entries:
        fallbacks = TOPIC_FALLBACKS.get(topic, [topic + " news"])
        for fb in fallbacks:
            log(f"Primary empty. Trying fallback: {fb}")
            feed = feedparser.parse(get_feed_url(fb))
            entries = getattr(feed, "entries", [])
            if entries: break
            
    return entries[:MAX_FEED_ENTRIES]

def generate_content_pipeline(client, topic, entries):
    # Aggregate Text
    full_text = ""
    used_url = None
    hero_candidate = None
    
    for e in entries:
        link = getattr(e, "link", "")
        if not used_url: used_url = link
        
        raw = safe_trafilatura_fetch(link)
        if raw:
            # Try extract image from og:image
            if not hero_candidate:
                s = BS(raw, "html.parser")
                m = s.find("meta", property="og:image")
                if m and m.get("content"): hero_candidate = m["content"]
            
            if trafilatura:
                txt = trafilatura.extract(raw) or ""
            else:
                txt = BS(raw, "html.parser").get_text()
            
            if len(txt) > 300:
                full_text += f"\nSOURCE: {getattr(e,'title','')}\n{txt[:2500]}\n"

    if not full_text:
        full_text = "\n".join([e.title for e in entries])

    # LLM: English Body (Rich)
    # 명상/요가/헬스케어 키워드를 자연스럽게 유도
    context_hint = ""
    if topic in ["self_improvement", "health"]:
        context_hint = "Mention mindfulness, meditation tools, or yoga gear where appropriate."

    en_prompt = (
        f"Write a comprehensive, high-quality blog post in English about '{topic}'. "
        f"Use the provided sources. {context_hint} "
        "Length: 2000+ words. Structure: Intro -> Deep Dive (multiple H2/H3) -> Conclusion. "
        "Insert [IMAGE_1], [IMAGE_2] naturally. Insert [AD] twice. "
        "At the very end, provide a JSON block with 'product_keywords' (6 items) and 'title_en', 'title_ko'."
        f"\nSOURCES:\n{full_text[:45000]}"
    )
    
    resp = safe_openai_chat(client.chat.completions.create, "gpt-4o-mini", [{"role":"user","content":en_prompt}], 14000)
    if not resp: raise Exception("LLM generation failed.")
    
    raw_content = resp.choices[0].message.content
    
    # Parse JSON
    meta = {}
    try:
        m = re.search(r"```json\s*(\{.*?\})\s*```", raw_content, flags=re.S)
        if m:
            meta = json.loads(m.group(1))
            raw_content = raw_content.replace(m.group(0), "")
    except: pass
    
    # LLM: Korean Translation/Summary (Friendly Blogger Tone)
    ko_prompt = (
        "Summarize the above article in Korean. "
        "Tone: Friendly, enthusiastic Power Blogger (~해요 style). "
        "Provide a structured summary (Intro, Key Points, Conclusion). "
        "Output HTML <p>, <b> tags only."
        f"\nARTICLE:\n{raw_content[:10000]}"
    )
    resp_ko = safe_openai_chat(client.chat.completions.create, "gpt-4o-mini", [{"role":"user","content":ko_prompt}], 4000)
    ko_html = resp_ko.choices[0].message.content if resp_ko else "<p>요약 생성 실패</p>"
    
    return raw_content, ko_html, meta, used_url, hero_candidate

# ---------------------------------------------------------------------------
# 8. MAIN
# ---------------------------------------------------------------------------
def main():
    logs = []
    errs = []
    wp_link = "-"
    blog_link = "-"
    final_title = "N/A"
    
    print("!!! deploy_all.py V9.2 STARTED !!!")
    
    try:
        # Setup
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key: raise Exception("OPENAI_API_KEY missing")
        client = openai.OpenAI(api_key=api_key)
        
        env_cat = os.getenv("CATEGORY", "auto")
        topic = today_topic() if env_cat == "auto" else env_cat
        logs.append(f"Topic: {topic}")
        
        # 1. Fetch Feeds (with Fallback)
        entries = fetch_entries_with_fallback(topic)
        if not entries:
            raise Exception(f"No feed entries found for {topic} (including fallbacks).")
        
        # 2. Content Gen
        en_html, ko_html, meta, src_url, hero_cand = generate_content_pipeline(client, topic, entries)
        
        # Titles
        t_en = meta.get("title_en", entries[0].title)
        t_ko = meta.get("title_ko", "최신 트렌드 요약")
        final_title = dedupe_combined_title(sanitize_title_year(f"{t_en} — {t_ko}"))
        
        # 3. Assembly
        # Hero Image
        hero_url = ensure_uploaded_image_url(hero_cand) or ensure_uploaded_image_data_from_generated(f"{topic} aesthetic wallpaper")
        hero_block = f"<div style='margin-bottom:30px;'><a href='{src_url}' target='_blank'><img src='{hero_url}' style='width:100%;border-radius:15px;box-shadow:0 4px 10px rgba(0,0,0,0.1);'></a></div>"
        
        # Body Images
        body_html = en_html
        for i in range(1, 3):
            kw = meta.get("product_keywords", [topic])[i-1] if meta.get("product_keywords") else topic
            img = ensure_uploaded_image_data_from_generated(kw)
            img_tag = f"<div style='margin:20px 0;text-align:center;'><a href='{src_url}' target='_blank'><img src='{img}' style='max-width:100%;border-radius:10px;'></a></div>"
            if f"[IMAGE_{i}]" in body_html:
                body_html = body_html.replace(f"[IMAGE_{i}]", img_tag)
            else:
                # Force inject if missing placeholder
                if i == 1: body_html = img_tag + body_html
        
        # Products (Coupang/Amazon)
        prods = meta.get("product_keywords", [])
        if not prods: prods = [f"{topic} book", f"{topic} kit", "meditation cushion", "yoga mat"]
        
        prod_sec = "<div style='margin-top:40px;padding-top:20px;border-top:2px dashed #ddd;'><h3>🛒 Recommended for You</h3>"
        for p in prods[:6]:
            safe_p = quote_plus(p)
            c_img = ensure_uploaded_image_data_from_generated(f"{p} product shot white background")
            a_img = ensure_uploaded_image_data_from_generated(f"{p} lifestyle usage")
            
            c_link = f"https://www.coupang.com/np/search?component=&q={safe_p}"
            a_link = f"https://www.amazon.com/s?k={safe_p}"
            
            prod_sec += f"""
            <div style='display:flex;gap:15px;margin-bottom:20px;align-items:center;background:#f9f9f9;padding:10px;border-radius:10px;'>
                <div style='flex:1;text-align:center;'>
                    <a href='{c_link}' target='_blank'><img src='{c_img}' style='width:80px;height:80px;object-fit:cover;border-radius:8px;'></a>
                    <br><a href='{c_link}' target='_blank' style='color:#d11;font-weight:bold;text-decoration:none;'>Coupang</a>
                </div>
                <div style='flex:2;font-weight:500;'>{p}</div>
                <div style='flex:1;text-align:center;'>
                    <a href='{a_link}' target='_blank'><img src='{a_img}' style='width:80px;height:80px;object-fit:cover;border-radius:8px;'></a>
                    <br><a href='{a_link}' target='_blank' style='color:#f90;font-weight:bold;text-decoration:none;'>Amazon</a>
                </div>
            </div>"""
        prod_sec += "</div>"
        
        # ADs
        body_html = body_html.replace("[AD]", AD_PLACEHOLDER)
        
        # Clickable Text
        body_html = make_content_clickable(body_html, src_url)
        
        # Final Merge (EN -> Products -> KO)
        final_html = (
            hero_block +
            f"<div class='en-content'>{body_html}</div>" +
            prod_sec +
            f"<hr style='margin:40px 0;border:0;border-top:1px solid #ccc;'>" +
            f"<div class='ko-summary' style='background:#f0f8ff;padding:20px;border-radius:10px;'><h3>🇰🇷 핵심 요약 (Korean Summary)</h3>{ko_html}</div>"
        )
        
        # Save
        slug = slugify(final_title, allow_unicode=True)[:50]
        os.makedirs("out", exist_ok=True)
        with open(f"out/{slug}.html", "w", encoding="utf-8") as f: f.write(final_html)
        logs.append(f"Artifact: out/{slug}.html")
        
        # 4. Publish
        is_apply = os.getenv("APPLY", "false").lower() == "true"
        if is_apply:
            check_wp_preflight_or_abort()
            
            # WP
            wp_site = os.getenv("WP_SITE_URL")
            wp_user = os.getenv("WP_USERNAME")
            wp_pass = os.getenv("WP_APP_PASSWORD")
            
            from publishers.wordpress_rest import publish as wp_pub
            res = wp_publish(wp_site, wp_user, wp_pass, final_title, final_html, hero_image_url=hero_url, slug=slug, categories=[1])
            wp_link = res.get("link", "Err")
            logs.append(f"WP: {wp_link}")
            
            # Blogger
            bid = os.getenv("BLOGGER_BLOG_ID")
            if bid:
                from publishers.blogger_v3 import publish as blog_pub
                bres = blog_pub(bid, final_title, final_html, is_draft=False, labels=[topic])
                blog_link = bres.get("url", "Err")
                logs.append(f"Blog: {blog_link}")
        else:
            logs.append("Dry-run mode.")

    except Exception as e:
        errs.append(str(e))
        logs.append(traceback.format_exc())
    
    finally:
        # Final Notify
        success = (len(errs) == 0)
        msg = f"Topic: {topic if 'topic' in locals() else 'N/A'}\nTitle: {final_title}\nWP: {wp_link}\nBlog: {blog_link}\n\n--- LOGS ---\n" + "\n".join(logs[-6:])
        if errs: msg += f"\n\nERRORS:\n{errs}"
        
        send_telegram_notification(f"[{'SUCCESS' if success else 'FAIL'}] Deploy V9.2", msg, success)
        if not success: sys.exit(1)

if __name__ == "__main__":
    main()
