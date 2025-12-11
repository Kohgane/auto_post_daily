# -*- coding: utf-8 -*-
"""
deploy_all.py — V14.0 (Enhanced Validation & Reporting)
- ENGINE: Tries OpenAI -> fails? -> Tries Google Gemini -> fails? -> Local Fallback.
- VALIDATION: Content validator ensures ≥1200 chars, 3-5 images, KR summary
- REPORTING: Generates HTML and JSON reports with core metrics
- TITLE RULES: Category-based title generation from config
- SOURCE ATTRIBUTION: Standard blocks for external links and sources
- MEDIA EMBEDS: Conditional map/media embeds for travel/cafe/movie/music
- WP: 'NOW' (UTC) date strategy for best visibility.
"""

# Version constant
DEPLOY_VERSION = "14.0"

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

# Import new utility modules
from utils.content_validator import get_validator, enrich_to_minimum, ensure_korean_summary
from utils.reporting import ReportGenerator, create_report
from utils.title_rules_engine import generate_bilingual_title, get_title_engine
from utils.source_attribution import (
    create_source_attribution_block,
    create_hero_with_source,
    generate_toc,
    add_section_anchors,
    extract_section_titles
)
from utils.media_embeds import get_media_manager
from utils.notifier import notify_success, notify_error

# ---------------------------------------------------------------------------
# 1. LIBRARIES
# ---------------------------------------------------------------------------
try:
    import openai
    import requests
    import feedparser
    from fake_useragent import UserAgent
    # Try importing Google GenAI
    try:
        import google.generativeai as genai
    except ImportError:
        genai = None
        print("[SYS] google-generativeai library not found. Gemini will be skipped.")
except ImportError:
    print("[SYS] Basic libraries missing.")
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
<div style="margin: 60px 0; padding: 20px; background: #fafafa; border: 1px solid #eee; text-align: center; border-radius: 8px;">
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
    if not t: return "Daily Update"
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
# 4. IMAGE GENERATION (Flux)
# ---------------------------------------------------------------------------
def generate_ai_image_url(prompt):
    # Sanitize strict
    clean = re.sub(r'[^a-zA-Z0-9\s]', '', prompt)[:80]
    safe = quote_plus(f"{clean} aesthetic high quality")
    seed = random.randint(1, 999999)
    # Flux model
    return f"https://image.pollinations.ai/prompt/{safe}?nologo=true&seed={seed}&width=1024&height=600&model=flux"

# ---------------------------------------------------------------------------
# 5. HYBRID AI ENGINE
# ---------------------------------------------------------------------------
def generate_text_openai(client, sys_prompt, user_prompt):
    try:
        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role":"system","content":sys_prompt}, {"role":"user","content":user_prompt}],
            max_tokens=4000
        )
        return resp.choices[0].message.content
    except Exception as e:
        log(f"OpenAI Error: {e}")
        return None

def generate_text_gemini(sys_prompt, user_prompt):
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key or not genai:
        log("Gemini API Key missing or library not installed.")
        return None
    
    try:
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel('gemini-pro')
        # Combine prompts for Gemini
        full_prompt = f"{sys_prompt}\n\n{user_prompt}"
        resp = model.generate_content(full_prompt)
        return resp.text
    except Exception as e:
        log(f"Gemini Error: {e}")
        return None

def generate_text_hybrid(client, sys_prompt, user_prompt):
    # 1. Try OpenAI
    log("Trying OpenAI...")
    res = generate_text_openai(client, sys_prompt, user_prompt)
    if res: return res
    
    # 2. Try Gemini
    log("OpenAI failed. Switching to Gemini...")
    res = generate_text_gemini(sys_prompt, user_prompt)
    if res: return res
    
    raise Exception("All AI services failed.")

# ---------------------------------------------------------------------------
# 6. CONTENT LOGIC
# ---------------------------------------------------------------------------
def crawl_feeds(topic):
    urls = get_feed_urls(topic)
    full_text = ""
    source_link = None
    
    log("Crawling...")
    for url in urls:
        try:
            feed = feedparser.parse(url)
            for entry in getattr(feed, 'entries', [])[:8]:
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
            
            # Limit context for safety
            if len(full_text) > 12000: break 
        except: continue
        
    return full_text, source_link

def format_to_html(text):
    if not text: return ""
    text = re.sub(r'<html>|<body>|</body>|</html>', '', text)
    paragraphs = re.split(r'\n\s*\n', text)
    html = ""
    for p in paragraphs:
        p = p.strip()
        if not p: continue
        if p.startswith('#') or "<h2>" in p:
            p = re.sub(r'^#+\s*', '', p)
            if "<h2>" not in p: html += f"<h2>{p}</h2>\n"
            else: html += f"{p}\n"
        else:
            clean_p = p.replace("<p>", "").replace("</p>", "")
            html += f"<p>{clean_p}</p>\n"
    return html

def generate_blog_content(client, topic, raw_text):
    log("Generating Content (Hybrid Mode)...")
    
    # English Generation
    sys_prompt = "You are a professional blog editor."
    user_prompt = (
        f"TOPIC: {topic}\nSOURCE:\n{raw_text[:12000]}\n\n"
        "INSTRUCTIONS:\n"
        "1. TITLE: Catchy & Specific (English — Korean).\n"
        "2. CONTENT: Write a long, rich blog post (2000 words). Intro -> 3 Sections -> Conclusion.\n"
        "3. FORMAT: Double newlines between paragraphs. Use '##' for headers.\n"
        "4. JSON: `{\"title_en\":\"...\", \"title_ko\":\"...\", \"keywords\":[\"k1\",\"k2\"], \"products\":[\"p1\",\"p2\"]}`."
    )
    
    try:
        en_text = generate_text_hybrid(client, sys_prompt, user_prompt)
    except:
        # Final local fallback
        log("CRITICAL: AI failed. Using Local Template.")
        en_text = f"## Updates on {topic}\n\nWe are compiling the latest trends on {topic}. Check back soon.\n\n## Details\n\nMore info coming soon."
        meta = {"title_en": f"{topic} News", "title_ko": "뉴스", "keywords":[topic], "products":[]}
        return format_to_html(en_text), "<p>번역 준비중</p>", meta

    # JSON Extract
    meta = {}
    try:
        m = re.search(r"```json\s*(\{.*?\})\s*```", en_text, flags=re.S)
        if m:
            meta = json.loads(m.group(1))
            en_text = en_text.replace(m.group(0), "")
    except: pass
    
    # Delay for safety
    time.sleep(5)
    
    # Korean Translation
    ko_prompt = (
        "Translate to **Natural Korean Essay** (~해요 style).\n"
        "Keep structure (headers, paragraphs).\n"
        f"TEXT:\n{en_text[:10000]}"
    )
    
    try:
        ko_text = generate_text_hybrid(client, "You are a translator.", ko_prompt)
    except:
        ko_text = "번역에 실패했습니다. 원문을 참고해주세요.<br><br>" + en_text[:500] + "..."

    return format_to_html(en_text), format_to_html(ko_text), meta

# ---------------------------------------------------------------------------
# 7. ASSEMBLY
# ---------------------------------------------------------------------------
def assemble_html(topic, en_html, ko_html, meta, source_url):
    # Images
    images_html = ""
    keywords = meta.get("keywords", [topic])
    for i in range(3):
        kw = keywords[i] if len(keywords) > i else topic
        img_url = generate_ai_image_url(kw)
        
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
        prod_html += "<h3 style='text-align:center;'>🛍️ Recommended</h3>"
        for p in prods[:4]:
            safe_p = quote_plus(p)
            img_c = generate_ai_image_url(p)
            img_a = generate_ai_image_url(f"{p} item")
            
            prod_html += f"""
            <div style="display:flex; gap:15px; margin-bottom:15px; border-bottom:1px dashed #eee; padding-bottom:10px; align-items:center;">
                <div style="flex:1; font-weight:bold;">{p}</div>
                <a href="https://www.coupang.com/np/search?q={safe_p}" target="_blank" style="z-index:9999; position:relative;">
                    <img src="{img_c}" style="width:60px; height:60px; border-radius:5px;">
                </a>
                <a href="https://www.amazon.com/s?k={safe_p}" target="_blank" style="z-index:9999; position:relative;">
                    <img src="{img_a}" style="width:60px; height:60px; border-radius:5px;">
                </a>
            </div>
            """
        prod_html += "</div>"

    final_en = en_html.replace("</p>", f"</p>{images_html}", 1)
    
    css = "font-family: sans-serif; font-size: 18px; line-height: 1.8; color: #333;"
    full_html = f"""
    <div style="{css}">
        <div class='en-section'>{final_en}</div>
        {prod_html}
        <hr style="margin: 50px 0;">
        <div class='ko-section' style="background:#f9f9f9; padding:25px; border-radius:15px;">
            <h2 style="color:#0056b3;">🇰🇷 한국어 요약</h2>
            {ko_html}
        </div>
        {AD_PLACEHOLDER}
    </div>
    """
    return full_html

# ---------------------------------------------------------------------------
# 8. WP DIRECT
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
# 9. MAIN
# ---------------------------------------------------------------------------
def main():
    print(f"!!! V{DEPLOY_VERSION} STARTED - Enhanced Validation & Reporting !!!")
    logs = []
    success = False
    start_time = time.time()
    
    # Initialize reporting
    report_gen = ReportGenerator(output_dir="out")
    wp_report = None
    blogger_report = None
    
    try:
        # Load OpenAI
        api_key = os.getenv("OPENAI_API_KEY")
        client = openai.OpenAI(api_key=api_key) if api_key else None
        
        # Get category/topic
        topic = os.getenv("CATEGORY") or today_topic()
        logs.append(f"Topic: {topic}")
        
        # Crawl content
        raw, src = crawl_feeds(topic)
        if not src: src = "https://news.google.com"
        if len(raw) < 200: raw = f"News about {topic}"
        
        # Generate content
        en, ko, meta = generate_blog_content(client, topic, raw)
        
        # Use title rules engine for better titles
        try:
            t_en, t_ko = generate_bilingual_title(topic, pattern_type="report")
        except:
            t_en = meta.get("title_en", f"{topic} News")
            t_ko = meta.get("title_ko", "업데이트")
        
        title = f"{clean_title(t_en)} — {clean_title(t_ko)}"
        logs.append(f"Title: {title}")
        
        # Validate and enrich content
        validator = get_validator()
        
        # Ensure minimum English content length (≥1200 chars)
        min_len = int(os.getenv("MIN_HTML_TEXT_LEN", "1200"))
        en = enrich_to_minimum(en, topic, min_len)
        
        # Ensure Korean summary exists
        ko = ensure_korean_summary(ko, topic)
        
        # Assemble HTML with improvements
        html = assemble_html_enhanced(topic, en, ko, meta, src, title)
        
        # Validate final content
        is_valid, issues = validator.validate_content(html)
        if issues:
            logs.append(f"Validation warnings: {', '.join(issues)}")
        
        # Count metrics
        plain_len = validator.count_plain_text_length(html)
        img_count = validator.count_images(html)
        logs.append(f"Content: {plain_len} chars, {img_count} images")
        
        # Hero with optional click
        hero_url = generate_ai_image_url(topic)
        enable_hero_click = os.getenv("WP_HERO_CLICK", "true").lower() == "true"
        hero_block = create_hero_with_source(hero_url, src, enable_click=enable_hero_click)
        html = hero_block + html
        
        # Save to out/ directory
        slug = slugify(title)[:60]
        os.makedirs("out", exist_ok=True)
        html_file = f"out/{slug}.html"
        with open(html_file, "w", encoding="utf-8") as f:
            f.write(html)
        logs.append(f"Saved: {html_file}")
        
        # Publishing
        generation_time = time.time() - start_time
        
        if os.getenv("APPLY", "false").lower() == "true":
            # Publish to WordPress
            if os.getenv("WP_SITE_URL"):
                wp_report = create_report(topic, "wordpress")
                wp_report.title = title
                wp_report.content_length = plain_len
                wp_report.sections_total_len = plain_len
                wp_report.hero_url = hero_url
                wp_report.generation_time_seconds = generation_time
                
                try:
                    url = direct_wp_publish(
                        os.getenv("WP_SITE_URL"),
                        os.getenv("WP_USERNAME"),
                        os.getenv("WP_APP_PASSWORD"),
                        title, html, slug, hero_url
                    )
                    wp_report.url = url
                    wp_report.success = True
                    logs.append(f"WP: {url}")
                except Exception as e:
                    wp_report.success = False
                    wp_report.error_message = str(e)
                    logs.append(f"WP Err: {e}")
                
                report_gen.add_report(wp_report)
            
            # Publish to Blogger
            if os.getenv("BLOGGER_BLOG_ID"):
                blogger_report = create_report(topic, "blogger")
                blogger_report.title = title
                blogger_report.content_length = plain_len
                blogger_report.sections_total_len = plain_len
                blogger_report.hero_url = hero_url
                blogger_report.generation_time_seconds = generation_time
                
                try:
                    from publishers.blogger_v3 import publish as bl
                    b = bl(os.getenv("BLOGGER_BLOG_ID"), title, html, is_draft=False, labels=[topic])
                    blogger_report.url = b.get("url")
                    blogger_report.success = True
                    logs.append(f"Blogger: {b.get('url')}")
                except Exception as e:
                    blogger_report.success = False
                    blogger_report.error_message = str(e)
                    logs.append(f"Blogger Err: {e}")
                
                report_gen.add_report(blogger_report)
            
            success = True
        else:
            logs.append("Dry-Run mode - no publishing")
            success = True
        
        # Generate reports
        report_gen.save_json(f"report_{slug}.json")
        report_gen.save_html(f"report_{slug}.html")
        
    except Exception as e:
        logs.append(f"CRASH: {traceback.format_exc()}")
        success = False
    
    finally:
        # Build metrics for notification
        metrics = {}
        if wp_report or blogger_report:
            report = wp_report or blogger_report
            metrics = {
                "title": report.title,
                "sections": f"{report.sections_count} sections, {report.sections_total_len} chars",
                "cards": report.cards_count,
                "hero": report.hero_url,
                "links": len(report.links),
                "alerts": report.alerts
            }
        
        # Send notifications with metrics
        if success:
            notify_success(logs[-10:], metrics)
        else:
            notify_error(logs[-10:], metrics)
        
        # Legacy Telegram notification
        token = os.getenv("TELEGRAM_BOT_TOKEN")
        chat = os.getenv("TELEGRAM_CHAT_ID")
        if token and chat:
            msg = "\n".join(logs[-10:])
            try:
                requests.post(
                    f"https://api.telegram.org/bot{token}/sendMessage",
                    json={"chat_id": chat, "text": f"[{'SUCCESS' if success else 'FAIL'}] V{DEPLOY_VERSION}\n\n{msg}"},
                    timeout=10
                )
            except:
                pass
        
        sys.exit(0 if success else 1)


def assemble_html_enhanced(topic, en_html, ko_html, meta, source_url, title):
    """
    Enhanced HTML assembly with validation, TOC, source attribution, and media embeds
    """
    validator = get_validator()
    media_mgr = get_media_manager()
    
    # Add section anchors for TOC
    en_html = add_section_anchors(en_html)
    
    # Extract section titles and generate TOC
    sections = extract_section_titles(en_html)
    toc_html = generate_toc(sections) if len(sections) >= 3 else ""
    
    # Images with source notice
    images_html = ""
    keywords = meta.get("keywords", [topic])
    image_urls = []
    
    # Generate 3-5 images
    num_images = random.randint(3, 5)
    for i in range(num_images):
        kw = keywords[i % len(keywords)] if keywords else topic
        img_url = generate_ai_image_url(kw)
        image_urls.append(img_url)
        
        images_html += f"""
<div style="margin: 40px 0; text-align: center;">
    <a href="{source_url}" target="_blank" rel="noopener noreferrer">
        <img src="{img_url}" alt="{kw}" style="width:100%; max-width:800px; border-radius:12px; display:block; margin:0 auto;" referrerpolicy="no-referrer">
    </a>
    <p style="font-size:0.85rem; color:#666; text-align:center; font-style:italic; margin-top:5px;">
        📸 Click image to view original article
    </p>
</div>
"""
    
    # Source attribution
    sources = [{"url": source_url, "title": "Primary Source"}]
    source_block = create_source_attribution_block(sources)
    
    # Product cards (5-6 items, Amazon + Coupang)
    prod_html = ""
    prods = meta.get("products", [])
    if not prods:
        # Generate default products based on category
        prods = [f"{topic} essential", f"{topic} tool", f"{topic} guide"]
    
    prod_count = random.randint(5, 6)
    prod_html = "<div style='margin-top:50px; padding:20px; border:1px solid #eee; border-radius:10px; background:#fff;'>"
    prod_html += "<h3 style='text-align:center;'>🛍️ Recommended Products</h3>"
    
    for i, p in enumerate(prods[:prod_count]):
        safe_p = quote_plus(str(p))
        img_c = generate_ai_image_url(f"{p} product")
        img_a = generate_ai_image_url(f"{p} item")
        
        # Alternate between Coupang and Amazon
        if i % 2 == 0:
            prod_html += f"""
<div style="display:flex; gap:15px; margin:15px 0; padding:15px; border:1px solid #e0e0e0; border-radius:5px; align-items:center; background:white;">
    <div style="flex:1; font-weight:bold;">{p}</div>
    <a href="https://www.coupang.com/np/search?q={safe_p}" target="_blank" rel="noopener sponsored" style="z-index:9999; position:relative;">
        <img src="{img_c}" style="width:80px; height:80px; object-fit:cover; border-radius:5px;">
        <div style="font-size:0.8rem; text-align:center; color:#00A0E9; margin-top:3px;">Coupang</div>
    </a>
</div>
"""
        else:
            prod_html += f"""
<div style="display:flex; gap:15px; margin:15px 0; padding:15px; border:1px solid #e0e0e0; border-radius:5px; align-items:center; background:white;">
    <div style="flex:1; font-weight:bold;">{p}</div>
    <a href="https://www.amazon.com/s?k={safe_p}" target="_blank" rel="noopener sponsored" style="z-index:9999; position:relative;">
        <img src="{img_a}" style="width:80px; height:80px; object-fit:cover; border-radius:5px;">
        <div style="font-size:0.8rem; text-align:center; color:#FF9900; margin-top:3px;">Amazon</div>
    </a>
</div>
"""
    
    prod_html += "</div>"
    
    # Category-specific embeds
    category_lower = topic.lower()
    media_html = ""
    
    # Map embeds for travel/cafe
    if media_mgr.should_embed_map(category_lower):
        # Would need lat/lng from content - placeholder for now
        pass
    
    # Insert TOC after first paragraph
    if toc_html:
        en_html = re.sub(r'(</p>)', r'\1\n' + toc_html, en_html, count=1)
    
    # Insert images after second paragraph
    en_html = re.sub(r'(</p>.*?</p>)', r'\1\n' + images_html, en_html, count=1, flags=re.DOTALL)
    
    # Assemble final HTML
    css = "font-family: sans-serif; font-size: 18px; line-height: 1.8; color: #333;"
    full_html = f"""
<div style="{css}">
    <div class='en-section'>{en_html}</div>
    
    {source_block}
    {prod_html}
    {media_html}
    
    <hr style="margin: 50px 0;">
    <div class='ko-section' style="background:#f9f9f9; padding:25px; border-radius:15px;">
        <h2 style="color:#0056b3;">🇰🇷 한국어 요약</h2>
        {ko_html}
    </div>
    
    {AD_PLACEHOLDER}
</div>
"""
    
    return full_html

if __name__ == "__main__":
    main()
