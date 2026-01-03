# -*- coding: utf-8 -*-
"""
deploy_all.py — V13.1 (Multi-Engine Hybrid)
- ENGINE: Tries OpenAI -> fails? -> Tries Google Gemini -> fails? -> Local Fallback.
- GEMINI: Requires 'GEMINI_API_KEY' environment variable.
- IMAGES: Flux model for high quality, sanitized for stability.
- WP: 'NOW' (UTC) date strategy for best visibility.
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
    "photo", "travel", "health", "healthcare", "self_improvement"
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

# ... (파일의 다른 부분은 그대로 둡니다) ...

def generate_blog_content(topic, blog_language, main_keyword, sub_keywords):
    """
    주어진 주제, 키워드, 언어로 블로그 포스트의 HTML 콘텐츠를 생성합니다.
    구조적인 요청을 통해 품질 높은 콘텐츠를 생성하도록 프롬프트를 개선했습니다.
    """
    print(f"블로그 콘텐츠 생성 중... (언어: {blog_language})")

    # 새로운 구조적 프롬프트
    prompt = f"""
    Please write a high-quality, detailed, and SEO-optimized blog post on the following topic.

    **Topic:** "{topic}"
    **Main Keyword:** "{main_keyword}"
    **Sub Keywords:** "{', '.join(sub_keywords)}"
    **Language:** "{blog_language}"

    **The post MUST follow this structure strictly:**
    1.  **Introduction (1-2 paragraphs):** Briefly introduce the topic and explain its importance or relevance to the reader.
    2.  **Main Body (at least 3 distinct sub-sections):**
        *   Each sub-section must start with an `<h2>` heading.
        *   Each sub-section should explore a different aspect of the topic, using the provided sub-keywords.
        *   Provide in-depth information, detailed explanations, or practical examples within each sub-section. Each should be at least 2-3 paragraphs long.
    3.  **Conclusion (1-2 paragraphs):** Summarize the key points discussed in the main body and offer a final thought, takeaway, or call to action.

    **Formatting Rules:**
    *   Use HTML tags for formatting (e.g., `<h2>` for headings, `<p>` for paragraphs, `<strong>` for emphasis).
    *   Ensure the entire article is well-organized, coherent, and provides real value to the reader.
    *   The total length should be substantial, aiming for over 800 words.
    *   The final output must be only the HTML content of the post, without any other text or explanation.
    """

    try:
        response = openai.ChatCompletion.create(
            model="gpt-4-turbo-preview",
            messages=[
                {"role": "system", "content": "You are a professional blog post writer who is an expert in SEO."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.7,
            max_tokens=4000,
            top_p=1.0,
            frequency_penalty=0.0,
            presence_penalty=0.0
        )
        content = response.choices[0].message['content'].strip()
        print(f"블로그 콘텐츠 생성 완료 (언어: {blog_language})")
        return content
    except Exception as e:
        print(f"Error generating blog content for {blog_language}: {e}")
        return f"<p>Error generating content: {e}</p>"

# ... (파일의 나머지 부분은 그대로 둡니다) ...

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
    print("!!! V13.1 STARTED !!!")
    logs = []
    success = False
    
    try:
        # Load OpenAI
        api_key = os.getenv("OPENAI_API_KEY")
        client = openai.OpenAI(api_key=api_key) if api_key else None
        
        topic = today_topic()
        logs.append(f"Topic: {topic}")

        # enhanced_auto_post.py 실행 및 결과 캡처
        logs.append("Running enhanced_auto_post.py...")
        result = subprocess.run(
            ['python', 'enhanced_auto_post.py'],
            capture_output=True,
            text=True,
            check=True
        )
        # 실행 결과를 logs에 추가
        logs.append(result.stdout.strip())
        
        raw, src = crawl_feeds(topic)
        if not src: src = "https://news.google.com"
        if len(raw) < 200: raw = f"News about {topic}"
        
        en, ko, meta = generate_blog_content(client, topic, raw)
        
        t_en = meta.get("title_en", f"{topic} News")
        t_ko = meta.get("title_ko", "업데이트")
        title = f"{clean_title(t_en)} — {clean_title(t_ko)}"
        logs.append(f"Title: {title}")
        
        html = assemble_html(topic, en, ko, meta, src)
        
        # Hero
        hero_url = generate_ai_image_url(topic)
        hero_block = f"""
        <div style="margin-bottom:40px; text-align:center; position:relative; z-index:50;">
            <a href="{src}" target="_blank" style="display:block; position:relative; z-index:99999;">
                <img src="{hero_url}" width="100%" referrerpolicy="no-referrer" style="width:100%; border-radius:15px; display:block;">
            </a>
        </div>
        """
        html = hero_block + html
        
        slug = slugify(title)[:60]
        os.makedirs("out", exist_ok=True)
        with open(f"out/{slug}.html", "w", encoding="utf-8") as f: f.write(html)
        
        if os.getenv("APPLY", "false").lower() == "true":
            if os.getenv("WP_SITE_URL"):
                try:
                    l = direct_wp_publish(os.getenv("WP_SITE_URL"), os.getenv("WP_USERNAME"), os.getenv("WP_APP_PASSWORD"), title, html, slug, hero_url)
                    logs.append(f"WP: {l}")
                except Exception as e: logs.append(f"WP Err: {e}")
            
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
        logs.append(f"An error occurred in deploy_all.py: {e}")
        success = False
        
    finally:
        token = os.getenv("TELEGRAM_BOT_TOKEN")
        chat = os.getenv("TELEGRAM_CHAT_ID")
        # 마지막에 logs에 쌓인 모든 내용을 하나의 메시지로 만들어 전송
        if logs:
            final_message = "\n\n".join(logs)
            send_telegram_message(final_message)
        else:
            send_telegram_message("Job finished, but no logs were generated.")
        
        if token and chat:
            msg = "\n".join(logs[-10:])
            try:
                requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json={"chat_id": chat, "text": f"[{'SUCCESS' if success else 'FAIL'}] V13.1\n\n{msg}"}, timeout=10)
            except: pass
        sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
