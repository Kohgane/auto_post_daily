# -*- coding: utf-8 -*-
"""
deploy_all.py — V9.0 FINAL (The "One-Shot" Success Version)
- Solves Telegram duplication (sends only ONCE at the end with logs).
- Solves thin content (Aggressive crawling + Long prompt).
- Solves clickable images/text (Wraps all assets in source anchors).
- Solves WP list visibility (Ensures hero image is passed as featured_media).
- Solves Product links (Images link to Affiliate URLs).
- Solves Title (Summary/Conclusion style in EN/KO).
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

# Optional libs
try:
    import openai
    import trafilatura
    import requests
    import feedparser
    from fake_useragent import UserAgent
except Exception:
    openai = trafilatura = requests = feedparser = UserAgent = None

# -------------------------
# CONFIGURATION
# -------------------------
TOPICS = [
    "k-beauty","k-cafe","fashion","book","music","movie","blockchain",
    "economy","it/tech","global_affairs","coffee","photo","travel","health","self_improvement"
]
MIN_HTML_TEXT_LEN = int(os.getenv("MIN_HTML_TEXT_LEN", "1500")) # Increased constraint
MAX_FEED_ENTRIES = int(os.getenv("MAX_FEED_ENTRIES", "50"))     # Increased crawling
IMAGE_PLACEHOLDERS = ["[IMAGE_1]", "[IMAGE_2]", "[IMAGE_3]"]
AD_PLACEHOLDER = "<div class='ad-placeholder' style='text-align:center;margin:20px 0;'>[AD_SLOT]</div>"

# -------------------------
# LOGGING & HEADERS
# -------------------------
def log(*args, **kwargs):
    try:
        print("[DBG]", *args, **kwargs)
    except:
        pass

def get_random_header():
    try:
        return {"User-Agent": UserAgent().random, "Referer": "https://www.google.com/"}
    except Exception:
        return {"User-Agent": "Mozilla/5.0", "Referer": "https://www.google.com/"}

# -------------------------
# UTILITIES
# -------------------------
def clean_title(t):
    if not t: return "Today's Update"
    t = re.sub(r'^(Title:|Subject:)\s*', '', t, flags=re.I)
    t = re.sub(r'^[#\s]+', '', t)
    return t.split("\n")[0].replace('"', '').replace("'", '').strip()

def sanitize_title_year(title):
    if not title: return title
    try:
        cur_year = datetime.datetime.utcnow().year
        def repl(m):
            y = int(m.group(0))
            return str(cur_year) if y < cur_year else str(y)
        title2 = re.sub(r'\b(19\d{2}|20\d{2})\b', repl, title)
        return title2.strip()
    except:
        return title

def dedupe_combined_title(title):
    if not title: return title
    parts = [p.strip() for p in re.split(r'\s+—\s+|\s+-\s+|\s+–\s+', title) if p.strip()]
    seen = set(); out = []
    for p in parts:
        k = p.lower()
        if k not in seen:
            out.append(p); seen.add(k)
    return ' — '.join(out) if out else title

def today_topic():
    offset = int(os.getenv("ROTATION_OFFSET") or "0")
    day_index = int((time.time() + offset * 86400) / 86400)
    idx = day_index % len(TOPICS)
    log(f"[TOPIC] Index: {idx}, Topic: {TOPICS[idx]}")
    return TOPICS[idx]

def get_feed_url_for_topic(topic):
    q = quote_plus(f"{topic} when:7d")
    return f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en"

# -------------------------
# TELEGRAM (SINGLE NOTIFY)
# -------------------------
def send_telegram_notification(title, body_text, success=True, max_len=3800):
    bot = os.getenv("TELEGRAM_BOT_TOKEN")
    chat = os.getenv("TELEGRAM_CHAT_ID")
    if not bot or not chat:
        log("[NOTIFY] Telegram keys missing.")
        return False
    try:
        status = "✅" if success else "❌"
        full = f"{status} {title}\n\n{body_text}"
        if len(full) > max_len:
            full = full[:max_len-200] + "\n\n...[truncated]"
        
        url = f"https://api.telegram.org/bot{bot}/sendMessage"
        # Plain text to avoid parsing errors
        payload = {"chat_id": chat, "text": full}
        r = requests.post(url, json=payload, timeout=10)
        if r.status_code == 200:
            log("[NOTIFY] Sent successfully.")
            return True
        else:
            log(f"[NOTIFY] Failed: {r.status_code} {r.text[:200]}")
            return False
    except Exception as e:
        log(f"[NOTIFY] Error: {e}")
        return False

# -------------------------
# WP PREFLIGHT
# -------------------------
def check_wp_preflight_or_abort():
    if os.getenv("APPLY", "false").lower() != "true":
        return True
    wp_site = os.getenv("WP_SITE_URL")
    wp_user = os.getenv("WP_USERNAME")
    wp_pass = os.getenv("WP_APP_PASSWORD")
    if not (wp_site and wp_user and wp_pass):
        raise Exception("[WP_PREFLIGHT] Credentials missing.")
    try:
        # Simple auth check
        r = requests.get(wp_site.rstrip("/") + "/wp-json/wp/v2/users/me", auth=(wp_user, wp_pass), timeout=10)
        if r.status_code == 200:
            return True
        else:
            raise Exception(f"[WP_PREFLIGHT] Auth failed: {r.status_code}")
    except Exception as e:
        raise Exception(f"[WP_PREFLIGHT] Connection failed: {e}")

# -------------------------
# SAFE FETCH & OPENAI
# -------------------------
def safe_trafilatura_fetch(url):
    try:
        import trafilatura
        try:
            raw = trafilatura.fetch_url(url)
            if raw: return raw
        except: pass
    except: pass
    
    # Fallback requests
    try:
        r = requests.get(url, headers=get_random_header(), timeout=15)
        if r.status_code == 200: return r.text
    except: pass
    return None

def safe_openai_chat(create_fn, model, messages, max_tokens=2000, retries=3):
    import time
    delay = 2
    for i in range(retries):
        try:
            resp = create_fn(model=model, messages=messages, max_tokens=max_tokens)
            return resp
        except Exception as e:
            log(f"[LLM] Attempt {i+1} failed: {e}")
            if "Rate limit" in str(e) or "429" in str(e):
                time.sleep(delay)
                delay *= 2
            else:
                break
    return None

# -------------------------
# IMAGE & LINK PROCESSING
# -------------------------
def validate_image_url(url):
    if not url: return False, None
    try:
        h = requests.head(url, timeout=5, headers=get_random_header(), allow_redirects=True)
        if h.status_code == 200:
            return True, h.headers.get("content-type", "")
    except:
        pass
    return False, None

def generate_ai_image(prompt_text, variant="default"):
    safe = quote_plus(f"{prompt_text} {variant}")
    return f"https://image.pollinations.ai/prompt/{safe}%20photorealistic%204k%20detailed"

def ensure_uploaded_image_url(url):
    ok, _ = validate_image_url(url)
    if ok: return url
    # Cloudinary fallback if configured
    try:
        from publishers.wordpress_rest import cloudinary_upload_if_configured
        cloud = cloudinary_upload_if_configured(url)
        if cloud: return cloud
    except: pass
    return None

def ensure_uploaded_image_data_from_generated(prompt, variant="default"):
    gen = generate_ai_image(prompt, variant)
    return ensure_uploaded_image_url(gen) or gen

def make_content_clickable(html_content, source_url):
    """
    1. Wraps ALL <p> text in <a href=source_url>.
    2. Wraps ALL <img> in <a href=source_url> (unless already wrapped).
    """
    if not html_content or not source_url: return html_content
    try:
        soup = BS(html_content, "html.parser")
        
        # Wrap Paragraphs
        for p in soup.find_all("p"):
            if p.find("a"): continue # Skip if already has link
            text = p.get_text().strip()
            if not text: continue
            
            new_a = soup.new_tag("a", href=source_url, target="_blank", rel="noopener noreferrer")
            new_a['style'] = "color:inherit; text-decoration:none; display:block;"
            new_a.extend(p.contents)
            p.clear()
            p.append(new_a)

        # Wrap Images (that are not already linked)
        for img in soup.find_all("img"):
            parent = img.parent
            if parent.name == "a":
                continue
            new_a = soup.new_tag("a", href=source_url, target="_blank", rel="noopener noreferrer")
            new_a['style'] = "display:block; text-align:center;"
            img.replace_with(new_a)
            new_a.append(img)
            
        return str(soup)
    except Exception as e:
        log(f"[CLICKABLE] Error: {e}")
        return html_content

# -------------------------
# FEED & LLM LOGIC
# -------------------------
def fetch_feed_entries(topic, max_entries=MAX_FEED_ENTRIES):
    if not feedparser: return []
    try:
        feed = feedparser.parse(get_feed_url_for_topic(topic))
        return getattr(feed, "entries", [])[:max_entries]
    except: return []

def fetch_and_extract_text(item):
    url = item if isinstance(item, str) else getattr(item, "link", None)
    if not url: return "", None
    
    raw = safe_trafilatura_fetch(url)
    if raw:
        if trafilatura:
            txt = trafilatura.extract(raw, include_comments=False) or BS(raw,"html.parser").get_text()
        else:
            txt = BS(raw,"html.parser").get_text()
        
        # Extract meta image
        soup = BS(raw, "html.parser")
        og_img = soup.find("meta", property="og:image")
        img = og_img["content"] if og_img else None
        return txt, url, img
    return "", url, None

def main():
    logs = []
    errors = []
    wp_link = "-"
    blog_link = "-"
    final_title = "N/A"
    
    print("!!! deploy_all.py V9.0 STARTED !!!")
    
    try:
        env_cat = os.getenv("CATEGORY", "auto").strip()
        topic = today_topic() if env_cat == "auto" else env_cat
        logs.append(f"Topic: {topic}")

        # 1. Aggressive Crawling
        entries = fetch_feed_entries(topic)
        aggregated_text = ""
        used_source = None
        best_img = None
        
        feed_titles = [getattr(e, "title", "") for e in entries]
        
        for e in entries:
            txt, url, img = fetch_and_extract_text(e)
            if txt and len(txt) > 500:
                aggregated_text += f"\nSOURCE: {getattr(e,'title','Unknown')}\n{txt[:3000]}\n"
                if not used_source: 
                    used_source = url
                    best_img = img # Use first valid image as hero candidate

        if not aggregated_text:
            logs.append("Source insufficient, using titles.")
            aggregated_text = "\n".join(feed_titles)

        # 2. LLM: English Content Generation (Rich)
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key or not openai:
            raise Exception("OPENAI_API_KEY missing")
            
        client = openai.OpenAI(api_key=api_key)
        
        # Rich EN Body Prompt
        en_prompt = (
            f"Write a VERY rich, detailed, and comprehensive blog post in English about '{topic}'. "
            "Use the provided source text as a base but expand significantly. "
            "The article must be at least 2000 words long. "
            "Include placeholders [IMAGE_1], [IMAGE_2], [IMAGE_3] and [AD] naturally. "
            "End with a JSON block containing 'product_keywords' (up to 6) and 'recommended_cafes' (optional). "
            f"\nSOURCES:\n{aggregated_text[:50000]}"
        )
        
        en_resp = safe_openai_chat(client.chat.completions.create, "gpt-4o-mini", [{"role":"user","content":en_prompt}], 14000)
        en_raw = en_resp.choices[0].message.content if en_resp else ""
        
        # Extract JSON
        json_meta = {}
        m = re.search(r"```json\s*(\{.*?\})\s*```", en_raw, flags=re.S)
        if m:
            try:
                json_meta = json.loads(m.group(1))
                en_raw = en_raw.replace(m.group(0), "")
            except: pass
            
        # 3. LLM: Korean Summary/Translation (At the end)
        ko_prompt = (
            "Summarize and translate the key takeaways of the following article into Korean. "
            "Use a very natural, friendly blogger tone (~해요). "
            "This section will be appended to the end of the post. "
            "Output ONLY the HTML content (<p>...</p>) for this summary section. "
            f"\nTEXT:\n{en_raw[:15000]}"
        )
        ko_resp = safe_openai_chat(client.chat.completions.create, "gpt-4o-mini", [{"role":"user","content":ko_prompt}], 4000)
        ko_html = ko_resp.choices[0].message.content if ko_resp else ""
        
        # 4. LLM: Title (Summary & Conclusion Style)
        title_prompt = (
            "Create a catchy, clickable title for this post. "
            "It should summarize the conclusion. "
            "Format: 'English Title — Korean Title'. "
            f"\nCONTENT:\n{en_raw[:3000]}"
        )
        title_resp = safe_openai_chat(client.chat.completions.create, "gpt-4o-mini", [{"role":"user","content":title_prompt}], 100)
        final_title = clean_title(title_resp.choices[0].message.content) if title_resp else f"Update on {topic}"
        final_title = dedupe_combined_title(sanitize_title_year(final_title))

        # 5. Content Assembly
        full_body = en_raw + "\n<hr/>\n" + "<h3>📝 요약 및 결론</h3>" + ko_html
        
        # 6. Image & Product Insertion
        # Hero Image
        hero_img = ensure_uploaded_image_url(best_img) or ensure_uploaded_image_data_from_generated(topic, "hero")
        
        # Body Images replacement
        for i in range(1, 4):
            key = f"product_keywords"
            kw = json_meta.get(key, [topic])[i-1] if json_meta.get(key) and len(json_meta[key]) >= i else topic
            
            # Generate or find image
            img_url = ensure_uploaded_image_data_from_generated(kw, "article")
            # Wrap in anchor to source
            img_html = f"<div style='text-align:center;margin:20px 0;'><a href='{used_source or '#'}' target='_blank'><img src='{img_url}' alt='{kw}' style='width:100%;border-radius:10px;'></a></div>"
            
            # Replace placeholder or append if missing
            if f"[IMAGE_{i}]" in full_body:
                full_body = full_body.replace(f"[IMAGE_{i}]", img_html)
            else:
                # If placeholder missing, just inject randomly or after headers
                pass # Simplification for stability

        # Product Section (Coupang/Amazon) - 5 to 6 items
        prod_kws = json_meta.get("product_keywords", [])
        if not prod_kws:
            prod_kws = [topic, topic+" accessories"] # Fallback
            
        products_html = "<div style='margin-top:50px;border-top:2px dashed #ccc;padding-top:20px;'><h3>🛒 Recommended Items</h3>"
        for kw in prod_kws[:6]:
            safe_kw = quote_plus(kw)
            # Create separate images for Coupang and Amazon
            coupang_img = ensure_uploaded_image_data_from_generated(kw, "product view")
            amazon_img = ensure_uploaded_image_data_from_generated(kw, "lifestyle view")
            
            coupang_link = f"https://www.coupang.com/np/search?component=&q={safe_kw}"
            amazon_link = f"https://www.amazon.com/s?k={safe_kw}"
            
            products_html += f"""
            <div style='display:flex; gap:10px; margin-bottom:20px; align-items:center;'>
                <div style='flex:1; text-align:center;'>
                    <a href='{coupang_link}' target='_blank'><img src='{coupang_img}' style='width:100px;height:100px;object-fit:cover;border-radius:8px;'></a>
                    <br><a href='{coupang_link}' style='color:red;font-weight:bold;'>Coupang</a>
                </div>
                <div style='flex:2;'>
                    <b>{kw}</b>
                </div>
                <div style='flex:1; text-align:center;'>
                    <a href='{amazon_link}' target='_blank'><img src='{amazon_img}' style='width:100px;height:100px;object-fit:cover;border-radius:8px;'></a>
                    <br><a href='{amazon_link}' style='color:orange;font-weight:bold;'>Amazon</a>
                </div>
            </div>
            """
        products_html += "</div>"
        full_body += products_html

        # [AD] Replacement
        if "[AD]" in full_body:
            full_body = full_body.replace("[AD]", AD_PLACEHOLDER)
        else:
            full_body = AD_PLACEHOLDER + full_body

        # 7. Make Everything Clickable (Source wrapping)
        # Wrap TEXT paragraphs and generic images with the Source URL
        full_body = make_content_clickable(full_body, used_source)
        
        # Hero section (Clickable)
        hero_html = f"<div style='margin-bottom:20px;'><a href='{used_source or '#'}' target='_blank'><img src='{hero_img}' style='width:100%;border-radius:15px;' alt='hero'></a></div>"
        
        final_html = hero_html + full_body
        
        # Sanitize
        try:
            from utils.html_sanitize import strip_scripts
            final_html = strip_scripts(final_html)
        except: pass

        # Save Artifact
        slug = slugify(final_title, allow_unicode=True)
        os.makedirs("out", exist_ok=True)
        with open(f"out/{slug}.html", "w", encoding="utf-8") as f:
            f.write(final_html)
        logs.append(f"Generated: out/{slug}.html")

        # 8. PUBLISH
        apply = os.getenv("APPLY", "false").lower() == "true"
        
        if apply:
            check_wp_preflight_or_abort()
            
            # WP
            wp_site = os.getenv("WP_SITE_URL")
            wp_user = os.getenv("WP_USERNAME")
            wp_pass = os.getenv("WP_APP_PASSWORD")
            
            from publishers.wordpress_rest import publish as wp_publish
            # Pass hero_img to ensure thumbnail shows in list
            res = wp_publish(wp_site, wp_user, wp_pass, final_title, final_html, hero_image_url=hero_img, slug=slug, categories=[1])
            wp_link = res.get("link", "-")
            
            # Blogger
            bid = os.getenv("BLOGGER_BLOG_ID")
            if bid:
                from publishers.blogger_v3 import publish as blogger_publish
                bres = blogger_publish(bid, final_title, final_html, is_draft=False, labels=[topic])
                blog_link = bres.get("url", "-")
        else:
            logs.append("DRY-RUN mode. No publish.")

    except Exception as e:
        errors.append(str(e))
        logs.append(traceback.format_exc())

    finally:
        # 9. FINAL NOTIFICATION (ONE TIME ONLY)
        is_success = (len(errors) == 0)
        
        msg_body = f"""
Topic: {topic if 'topic' in locals() else 'N/A'}
Title: {final_title}
Source: {used_source if 'used_source' in locals() else 'N/A'}
WP: {wp_link}
Blog: {blog_link}

--- Logs (Last 5) ---
{chr(10).join(logs[-5:])}
        """
        
        if errors:
            msg_body += f"\n\nERRORS:\n{errors}"

        send_telegram_notification(
            f"[{'SUCCESS' if is_success else 'FAIL'}] Deploy Report",
            msg_body,
            success=is_success
        )
        
        if not is_success:
            sys.exit(1)

if __name__ == "__main__":
    main()
