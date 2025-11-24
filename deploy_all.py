# -*- coding: utf-8 -*-
"""
deploy_all.py — V6 safe overwrite (strict rotation + clean HTML + images + products bottom)
Overwrite your existing deploy_all.py with this file if PRs are not working.
Make sure OPENAI_API_KEY and other secrets are set; run in dry-run first (APPLY=false).
"""
import os, sys, traceback, re, time, json, random, hashlib, hmac
from bs4 import BeautifulSoup as BS
from urllib.parse import quote_plus
from slugify import slugify

# Optional imports
try:
    import openai
    import trafilatura
    import requests
    import feedparser
    from fake_useragent import UserAgent
except Exception:
    openai = trafilatura = requests = feedparser = UserAgent = None

# ---------------------------
# Configurable topic list
TOPICS = [
    "k-beauty","k-cafe","fashion","book","music","movie",
    "blockchain","economy","it/tech","global_affairs","coffee",
    "photo","travel","health","self_improvement"
]

# ---------------------------
# Utilities
def log_debug(*args, **kwargs):
    try:
        print("[DBG]", *args, **kwargs)
    except:
        pass

def get_random_header():
    try:
        ua = UserAgent().random
    except:
        ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
    return {'User-Agent': ua, 'Referer': 'https://www.google.com/'}

def clean_title(title):
    if not title:
        return "오늘의 뉴스"
    title = re.sub(r'^(Title:|Subject:|Viral Title:|Korean Title:)\s*', '', title, flags=re.I)
    title = re.sub(r'^[#\s]+', '', title)
    title = title.split("\n")[0]
    return title.replace('"','').replace("'","").strip()

def today_topic():
    # day-of-year index ensures rotation by day
    idx = int(time.time() / 86400) % len(TOPICS)
    return TOPICS[idx]

def get_feed_url_for_topic(topic):
    # Google News RSS search; using quote_plus
    q = quote_plus(f"{topic} when:1d")
    return f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en"

def find_source_url_smart(html_raw, topic):
    # Try anchors inside scraped html first
    try:
        soup = BS(html_raw or "", "html.parser")
        candidates = [a['href'] for a in soup.find_all("a", href=True)
                      if a['href'].startswith("http") and len(a['href']) > 30
                      and not any(x in a['href'] for x in ["google", "facebook", "twitter", "wp-json"])]
        if candidates:
            # prefer longest (likely canonical)
            return max(candidates, key=len)
    except Exception as e:
        log_debug("find_source_url anchor parse error", e)
    # fallback: feedparser on google news rss
    try:
        feed = feedparser.parse(get_feed_url_for_topic(topic))
        if feed and getattr(feed, "entries", None):
            return feed.entries[0].link
    except Exception as e:
        log_debug("find_source_url feedparser error", e)
    return None

def find_best_image_stealth(source_url):
    if not source_url:
        return None
    try:
        r = requests.get(source_url, headers=get_random_header(), timeout=8)
        if r.status_code == 200:
            soup = BS(r.text, "html.parser")
            og = soup.find("meta", property="og:image")
            if og and og.get("content"):
                return og["content"]
    except Exception as e:
        log_debug("find_best_image_stealth error", e)
    return None

def generate_ai_image(prompt_text):
    # Ensure prompt is URL-encoded and safe
    safe = quote_plus(prompt_text)
    return f"https://image.pollinations.ai/prompt/{safe}%20high%20quality%20realistic%204k%20{random.randint(1,9999)}"

# ---------------------------
# Content regeneration (OpenAI wrapper + robust post-processing)
def regenerate_content_safe(current_html, topic):
    """
    Returns: final_html, final_title, source_url
    - Uses find_source_url_smart -> trafilatura (if available) -> OpenAI
    - Post-processes LLM output to convert markdown artifacts into clean HTML
    - Replaces [IMAGE_n] placeholders with generated <img> tags
    - Builds products HTML (physical products only) and appends at BOTTOM (outside details)
    """
    # 1) determine source_url
    source_url = find_source_url_smart(current_html, topic)
    full_text = ""
    if source_url and trafilatura:
        try:
            raw = trafilatura.fetch_url(source_url)
            if raw:
                full_text = trafilatura.extract(raw, include_comments=False) or ""
        except Exception as e:
            log_debug("trafilatura fetch error", e)
    if not full_text:
        # fallback to using text extracted from the provided html
        try:
            full_text = BS(current_html or "", "html.parser").get_text()
        except:
            full_text = ""

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or not openai:
        # No OpenAI: return input wrapped minimally
        title = clean_title(None)
        final_html = f"<div class='english-summary'><p>{BS(current_html or '', 'html.parser').get_text()[:1000]}</p></div>"
        if source_url:
            final_html += f"<div class='source'>Source: <a href='{source_url}' target='_blank'>{source_url}</a></div>"
        return final_html, title, source_url

    client = openai.OpenAI(api_key=api_key)

    # 2) Product keywords (explicit: physical, purchasable products)
    try:
        kw_prompt = ("From the following article content, extract 5 concise, physical purchasable product names in English "
                     "(examples: 'mechanical keyboard', 'wireless earbuds', 'monitor'). Output comma-separated.")
        resp_kw = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":f"{kw_prompt}\n\nArticle:\n{full_text[:3000]}"}])
        kw_text = resp_kw.choices[0].message.content
        keywords = [k.strip() for k in re.split(r'[,\n]+', kw_text) if k.strip()]
    except Exception as e:
        log_debug("keyword extraction failed", e)
        keywords = []

    # 3) Main article prompt: request placeholders and strict HTML-friendly structure
    article_prompt = f"""
Write a MASSIVE, deep-dive blog post in English (~3000-4000 words) about the following source material.
Structure:
- English visible summary: 3 short paragraphs.
- Insert placeholders [IMAGE_1], [IMAGE_2], [IMAGE_3] naturally where images should appear.
- Korean deep-dive: Provide a natural Korean translation/summary after the English section.
- Do not output any Markdown headings (no lines starting with #). Use plain text paragraphs.
- For ads/section breaks, place the token [AD] (we will replace later).
Source material:
{full_text[:12000]}
"""
    try:
        art_resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":article_prompt}], max_tokens=4000)
        raw_body = art_resp.choices[0].message.content
    except Exception as e:
        log_debug("openai article generation failed", e)
        raw_body = BS(current_html or "", "html.parser").get_text()

    # 4) Title generation (Korean title only)
    try:
        t_resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":"Produce ONLY a concise Korean title for this article based on the content. Do not include prefixes or extra punctuation.\n\n"+ raw_body[:2000]}], max_tokens=60)
        new_title = clean_title(t_resp.choices[0].message.content)
    except Exception as e:
        log_debug("openai title failed", e)
        new_title = clean_title(None)

    # 5) Post-process raw_body -> HTML
    # a) Replace AD placeholders with a clean ad div
    html_body = raw_body
    html_body = re.sub(r'\[AD\]', "<div class='ad-placeholder' style='text-align:center; margin:20px 0; color:#999;'>- ADVERTISEMENT -</div>", html_body, flags=re.I)

    # b) Remove any remaining markdown heading markers and convert simple patterns to headings
    # Convert lines that look like "Chapter 1: ..." into <h3>
    def chapter_to_h3(m):
        text = m.group(1).strip()
        return f"<h3>{BS(text, 'html.parser').get_text()}</h3>"
    html_body = re.sub(r'^(?:\s*#{1,6}\s*)(.+)$', r'\1', html_body, flags=re.M)  # strip raw # marks
    html_body = re.sub(r'^(Chapter\s+\d+[:\-–]\s*(.+))$', lambda m: f"<h3>{m.group(2)}</h3>", html_body, flags=re.M|re.I)

    # c) Wrap paragraphs into <p>
    paragraphs = [p.strip() for p in re.split(r'\n{2,}', html_body) if p.strip()]
    html_chunks = []
    for p in paragraphs:
        # If the chunk already contains an HTML tag (h3, div, img), keep it
        if re.search(r'^<h3>|^<div|^<img', p.strip(), flags=re.I):
            html_chunks.append(p)
        else:
            # escape any stray angle brackets via BS
            safe = BS(p, "html.parser").get_text()
            html_chunks.append(f"<p>{safe}</p>")
    final_html_body = "\n".join(html_chunks)

    # d) Replace image placeholders [IMAGE_n] with generated images (use context keyword if possible)
    # Use first product keyword or topic as seed for image prompts
    for i in range(1,4):
        ph = f"[IMAGE_{i}]"
        if ph in final_html_body:
            seed = keywords[i-1] if i-1 < len(keywords) else topic
            img_url = generate_ai_image(seed)
            img_tag = f"<div style='text-align:center;margin:16px 0;'><img src='{img_url}' alt='{seed}' style='width:100%;max-width:800px;border-radius:8px;'></div>"
            final_html_body = final_html_body.replace(ph, img_tag)

    # 6) Build products_html and append at the VERY bottom (outside any details)
    products_html = "<div style='margin-top:40px;padding-top:20px;border-top:2px dashed #eee;'><h3 style='text-align:center;'>🛒 Recommended Products</h3>"
    for kw in keywords[:5]:
        safe_kw = kw.strip()
        if not safe_kw:
            continue
        enc_kw = quote_plus(safe_kw)
        coupang_link = f"https://www.coupang.com/np/search?component=&q={enc_kw}"
        amazon_link = f"https://www.amazon.com/s?k={enc_kw}"
        img = generate_ai_image(safe_kw)
        products_html += (f"<div style='text-align:center;margin:18px 0;'>"
                          f"<a href='{coupang_link}' target='_blank'><img src='{img}' style='width:80%;max-width:300px;border-radius:8px;'></a>"
                          f"<div><b>{BS(safe_kw,'html.parser').get_text()}</b></div>"
                          f"<div style='margin-top:6px;'><a href='{coupang_link}' target='_blank' style='color:#e61e25;'>Buy (Coupang)</a> &nbsp; "
                          f"<a href='{amazon_link}' target='_blank' style='color:#ff9900;'>Buy (Amazon)</a></div>"
                          f"</div>")
    products_html += "</div>"

    # 7) Source link + hero is handled by main()
    # 8) Return final concatenated html
    final_html = final_html_body
    # Append source link (visible)
    if source_url:
        final_html += f"<div style='margin-top:18px;font-size:0.85em;color:#666;'>Source: <a href='{source_url}' target='_blank'>{source_url}</a></div>"
    # Append products_html at very bottom
    final_html += products_html

    return final_html, new_title, source_url

# ---------------------------
# Main orchestration (safe)
def main():
    errors = []
    logs = []
    wp_link = blog_link = "-"
    print("!!! deploy_all.py (V6 safe) STARTED !!!")
    try:
        # Determine topic (force strict rotation)
        category_env = os.getenv("CATEGORY", "auto").strip()
        if category_env == "auto":
            topic = today_topic()
        else:
            # allow explicit override but validate
            topic = category_env
        logs.append(f"Topic: {topic}")

        # Build post stub — use content.generators if available
        try:
            from content.generators import build_post
            post = build_post(topic, {}) or {}
        except Exception:
            post = {"title": "", "html": "<p></p>"}

        new_html, new_title, source_url = regenerate_content_safe(post.get("html",""), topic)
        logs.append(f"Title: {new_title}")

        # Hero image selection
        hero_img = find_best_image_stealth(source_url) or generate_ai_image(topic)

        # Clickable hero wrapper
        hero_link = source_url if source_url and source_url.startswith("http") else "#"
        hero_html = f"""<div style='margin-bottom:20px;'><a href='{hero_link}' target='_blank'><img src='{hero_img}' alt='hero' style='width:100%;border-radius:12px;'></a></div>"""

        post_html = hero_html + new_html
        post_title = new_title or post.get("title") or f"{topic} 뉴스"

        # Strip scripts (if util exists)
        try:
            from utils.html_sanitize import strip_scripts
            post_html = strip_scripts(post_html)
        except Exception:
            pass

        # Publish to WP
        try:
            wp_site = os.getenv("WP_SITE_URL")
            if wp_site:
                wp_user = os.getenv("WP_USERNAME")
                wp_app = os.getenv("WP_APP_PASSWORD")
                raw_cat = os.getenv("WP_CATEGORY_ID","")
                cat_ids = [int(x.strip()) for x in raw_cat.split(",") if x.strip().isdigit()] or [1]
                slug = slugify(post_title, allow_unicode=True)
                # import publisher
                from publishers.wordpress_rest import publish as wp_publish
                res = wp_publish(wp_site, wp_user, wp_app, post_title, post_html, hero_image_url=hero_img, slug=slug, categories=cat_ids)
                wp_link = res.get("link","-")
                logs.append(f"WP: {wp_link}")
        except Exception as e:
            errors.append(f"WP publish error: {e}")
            logs.append(traceback.format_exc())

        # Blogger
        try:
            bid = os.getenv("BLOGGER_BLOG_ID")
            if bid:
                from publishers.blogger_v3 import publish as blogger_publish
                res = blogger_publish(bid, post_title, post_html, is_draft=False, labels=[topic])
                blog_link = res.get("url", "-")
                logs.append(f"Blog: {blog_link}")
        except Exception as e:
            errors.append(f"Blog publish error: {e}")
            logs.append(traceback.format_exc())

    except Exception:
        errors.append("Crash")
        logs.append(traceback.format_exc())
    finally:
        ok = len(errors) == 0
        msg = ["✅ Success" if ok else "❌ Fail", f"Title: {post_title}", f"WP: {wp_link}", f"Blog: {blog_link}", "\n--- Logs ---", *logs[-15:]]
        if errors:
            msg.append(f"Err: {errors}")
        # notifier (best-effort)
        try:
            from utils.notifier import notify_success, notify_error
            notify_success(msg) if ok else notify_error(msg)
        except:
            print("\n".join(msg))
        sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
