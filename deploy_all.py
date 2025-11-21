# -*- coding: utf-8 -*-
import os, sys, traceback, re, random, json
from bs4 import BeautifulSoup as BS
from utils.html_sanitize import strip_scripts, replace_adsense_with_shortcode, insert_adsense_between_sections, text_len
from utils.notifier import notify_success, notify_error
from publishers.wordpress_rest import publish as wp_publish
from publishers.wordpress_xmlrpc import publish as wp_xmlrpc_publish
from publishers.blogger_v3 import publish as blogger_publish
from slugify import slugify 

# === [Ultimate Fix V3.5] ===
try:
    import openai
    import trafilatura
    import requests
    import feedparser
    from fake_useragent import UserAgent
except ImportError:
    openai = None
    trafilatura = None
    UserAgent = None

def get_random_header():
    try: ua = UserAgent().random
    except: ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
    return {'User-Agent': ua, 'Referer': 'https://www.google.com/'}

def clean_title(title):
    if not title: return "오늘의 뉴스"
    title = re.sub(r'^#+\s*', '', title)
    title = re.sub(r'\*\*|__', '', title)
    return title.replace('"', '').replace("'", "").strip()

def get_feed_url(category):
    feeds = {
        "tech": [
            "https://arstechnica.com/feed/", "https://techcrunch.com/feed/", 
            "https://www.theverge.com/rss/index.xml", "https://www.wired.com/feed/rss"
        ],
        "fashion": [
            "https://hypebeast.com/feeds/rss", "https://www.highsnobiety.com/feed/",
            "https://news.google.com/rss/search?q=billys+tokyo+sneakers&hl=en-US&gl=US&ceid=US:en",
            "https://news.google.com/rss/search?q=size?+official+sneakers&hl=en-US&gl=US&ceid=US:en"
        ],
        "economy": [
            "https://www.cnbc.com/id/100003114/device/rss/rss.html",
            "https://www.coindesk.com/arc/outboundfeeds/rss/"
        ]
    }
    if "coindesk" in category.lower(): return "https://www.coindesk.com/arc/outboundfeeds/rss/"
    cat_key = "tech"
    if "fashion" in category: cat_key = "fashion"
    elif "economy" in category: cat_key = "economy"
    return random.choice(feeds.get(cat_key, feeds["tech"]))

def find_source_url_smart(html_raw, category):
    soup = BS(html_raw, "html.parser")
    candidates = [a["href"] for a in soup.find_all("a", href=True) 
                  if "http" in a["href"] and len(a["href"]) > 25 
                  and not any(x in a["href"] for x in ["google", "facebook", "twitter", "wp-json"])]
    if candidates: return max(candidates, key=len)
    
    try:
        f = feedparser.parse(get_feed_url(category))
        if f.entries: return f.entries[0].link
    except: pass
    return None

def find_best_image_stealth(html_raw, source_url):
    if source_url:
        try:
            r = requests.get(source_url, headers=get_random_header(), timeout=10)
            if r.status_code == 200:
                og = BS(r.text, "html.parser").find("meta", property="og:image")
                if og and og.get("content"): return og['content']
        except: pass
    return None

def generate_ai_image(prompt_text):
    return f"https://image.pollinations.ai/prompt/{prompt_text}%20high%20quality%20realistic%204k%20{random.randint(1,9999)}"

def regenerate_content_v3_5(current_html, category):
    source_url = find_source_url_smart(current_html, category)
    if not source_url: return current_html, None, None

    full_text = ""
    if trafilatura:
        try:
            d = trafilatura.fetch_url(source_url)
            if d: full_text = trafilatura.extract(d, include_comments=False)
        except: pass
    
    if not full_text: full_text = BS(current_html, "html.parser").get_text()
    
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key: return current_html, None, source_url
    
    client = openai.OpenAI(api_key=api_key)
    
    # PROMPT: Massive content, Product Images, Link Restrictions
    prompt = f"""
    Rewrite this into an EXTREMELY DETAILED blog post (min 8000 chars).
    
    **Rules:**
    1. **No links in body text** EXCEPT for Product Recommendations and Source.
    2. **Structure:**
       - English Summary (Visible)
       - Korean Deep Dive (Hidden details)
       - **Product Recommendations**: List 5 items.
         For each item, generate this HTML EXACTLY:
         <div class='product-item' style='margin-bottom:20px; text-align:center;'>
            <a href='https://www.google.com/search?q=BUY+PRODUCT_NAME' target='_blank'>
               <img src='https://image.pollinations.ai/prompt/PRODUCT_NAME%20minimalist%20product%20photo' style='width:80%; border-radius:10px; box-shadow:0 4px 8px rgba(0,0,0,0.1);'>
            </a>
            <br>
            <b>PRODUCT_NAME</b><br>
            <small>Click image to search</small>
         </div>
    
    **Source Text:**
    {full_text[:15000]}
    """
    
    try:
        # 1. Generate Body
        resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user", "content":prompt}])
        raw = resp.choices[0].message.content
        
        # 2. Generate Title
        t_resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user", "content":f"Clickbait Korean Title: {full_text[:500]}"}])
        new_title = clean_title(t_resp.choices[0].message.content)

        # 3. HTML Formatting
        html_prompt = f"""
        Convert to HTML:
        <div class='english-summary'>...</div>
        <details><summary>👉 한국어 심층 분석 (클릭)</summary>... (Insert Product HTMLs here) ...</details>
        
        Keep the product HTML exactly as generated previously.
        Text: {raw}
        """
        h_resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user", "content":html_prompt}])
        final_html = h_resp.choices[0].message.content.replace("```html","").replace("```","")
        
        # 4. Source Link Fix
        final_html += f"<div style='margin-top:30px; color:#888;'>Source: <a href='{source_url}' target='_blank'>{source_url}</a></div>"
        
        return final_html, new_title, source_url
    except Exception as e:
        print(f"Regen Error: {e}")
        return current_html, None, source_url

def main():
    errors, logs = [], []
    wp_link, blog_link = "-", "-"
    print("!!! V3.5 STARTED !!!")
    
    try:
        category = os.getenv("CATEGORY", "auto").strip()
        if category == "auto":
            wl = os.getenv("CRAWL_WHITELIST", "").split(",")
            if wl and wl[0]: category = wl[0].strip()
        
        from content.generators import build_post
        post = build_post(category, {}) or {}
        
        new_html, new_title, source_url = regenerate_content_v3_5(post.get("html",""), category)
        
        hero_img = find_best_image_stealth(post.get("html"), source_url)
        if not hero_img: hero_img = generate_ai_image(category)
        
        # Clickable Hero (Safe)
        link_target = source_url if source_url and source_url.startswith("http") else "#"
        hero_html = f"""
        <div style="text-align:center; margin-bottom:20px;">
            <a href="{link_target}" target="_blank" style="display:block;">
                <img src="{hero_img}" style="width:100%; max-width:800px; border-radius:10px;" alt="Hero">
            </a>
            <p><a href="{link_target}" target="_blank" style="text-decoration:none; color:#555;">📸 이미지 클릭 시 원문 이동</a></p>
        </div>
        """
        post["html"] = hero_html + new_html
        if new_title: post["title"] = new_title
        post["hero_image_url"] = hero_img
        
        wp_html = strip_scripts(post["html"])

        # WP Publish with Category
        try:
            wp_site = os.getenv("WP_SITE_URL"); wp_user = os.getenv("WP_USERNAME")
            wp_app = os.getenv("WP_APP_PASSWORD")
            # Fetch Category ID from Env (Default: 1)
            cat_ids = [int(x) for x in os.getenv("WP_CATEGORY_ID", "1").split(",")]
            
            if wp_site and wp_user:
                slug = slugify(post["title"], allow_unicode=True)
                print(f"Posting to WP (Cats: {cat_ids})...")
                res = wp_publish(wp_site, wp_user, wp_app, post["title"], wp_html, 
                               hero_image_url=hero_img, slug=slug, categories=cat_ids)
                wp_link = res.get("link", "-")
                print(f"WP Success: {wp_link}")
                logs.append("WP: OK")
        except Exception as e:
            print(f"WP Fail: {e}")
            errors.append(f"WP: {e}")

        # Blogger
        try:
            bid = os.getenv("BLOGGER_BLOG_ID")
            if bid:
                res = blogger_publish(bid, post["title"], wp_html, is_draft=False, labels=[category])
                blog_link = res.get("url", "-")
                print(f"Blogger Success: {blog_link}")
        except Exception as e:
            errors.append(f"Blogger: {e}")

    except Exception:
        errors.append("Crash")
        print(traceback.format_exc())
    finally:
        ok = len(errors) == 0
        msg = ["✅ Success" if ok else "❌ Fail", f"Title: {post.get('title')}", f"WP: {wp_link}", f"Blog: {blog_link}"]
        if errors: msg.append(f"Err: {errors}")
        try: notify_success(msg) if ok else notify_error(msg)
        except: pass
        sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
