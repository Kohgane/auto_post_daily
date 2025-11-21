# -*- coding: utf-8 -*-
import os, sys, traceback, re, random, json
from bs4 import BeautifulSoup as BS
from utils.html_sanitize import strip_scripts, replace_adsense_with_shortcode, insert_adsense_between_sections, text_len
from utils.notifier import notify_success, notify_error
from publishers.wordpress_rest import publish as wp_publish
from publishers.wordpress_xmlrpc import publish as wp_xmlrpc_publish
from publishers.blogger_v3 import publish as blogger_publish
from slugify import slugify 

# === [Ultimate Fix V4.0] ===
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

def inject_adsense_markers(html):
    """Replaces [AD] markers with actual AdSense code placeholder or shortcode"""
    # If you use a plugin like 'Ad Inserter', you might not need raw JS.
    # But here is a generic responsive unit.
    ad_code = """
    <div style="margin: 30px 0; text-align:center;">
        <!-- AutoPoster Ad -->
        <ins class="adsbygoogle"
             style="display:block"
             data-ad-client="ca-pub-XXXXXXXXXXXXXXXX"
             data-ad-slot="1234567890"
             data-ad-format="auto"
             data-full-width-responsive="true"></ins>
        <script>
             (adsbygoogle = window.adsbygoogle || []).push({});
        </script>
    </div>
    """
    # For now, we use a placeholder that WP plugins can target, or basic script
    if "[AD]" in html:
        return html.replace("[AD]", ad_code)
    return html

def regenerate_content_v4(current_html, category):
    source_url = find_source_url_smart(current_html, category)
    full_text = ""
    if source_url and trafilatura:
        try:
            d = trafilatura.fetch_url(source_url)
            if d: full_text = trafilatura.extract(d, include_comments=False)
        except: pass
    
    if not full_text: full_text = BS(current_html, "html.parser").get_text()
    
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key: return current_html, None, source_url
    
    client = openai.OpenAI(api_key=api_key)
    
    # PROMPT: Structure Change, Coupang/Amazon Links, Ad Markers
    prompt = f"""
    You are a professional tech blogger. Write a MASSIVE blog post (min 10,000 characters).
    
    **Structure Rules:**
    1. **Main Body (Korean Deep Dive):**
       - Start with a strong hook.
       - Write 3-4 extremely detailed chapters explaining the news.
       - **Insert the marker '[AD]' between every chapter.** (Important!)
    
    2. **Product Recommendations (Shopping Links):**
       - Suggest 5 related products.
       - **MUST** use this HTML format for each:
         <div class='product-item' style='border:1px solid #eee; padding:15px; margin:10px 0; border-radius:10px; text-align:center;'>
            <a href='https://www.coupang.com/np/search?component=&q=PRODUCT_NAME' target='_blank' style='text-decoration:none;'>
               <img src='https://image.pollinations.ai/prompt/PRODUCT_NAME%20product%20photo' style='width:150px; height:150px; object-fit:cover; border-radius:10px;'>
               <br><h4 style='margin:10px 0; color:#333;'>PRODUCT_NAME (Click to Buy)</h4>
            </a>
            <a href='https://www.amazon.com/s?k=PRODUCT_NAME' target='_blank' style='font-size:0.8em; color:#0073aa;'>Search on Amazon</a>
         </div>
    
    3. **English Summary (Conclusion):**
       - Place this at the VERY END.
       - 3 paragraph summary.
    
    **Source Text:**
    {full_text[:15000]}
    """
    
    try:
        # 1. Generate Content
        resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user", "content":prompt}])
        raw = resp.choices[0].message.content
        
        # 2. Generate Title
        t_resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user", "content":f"Create a viral Korean title: {full_text[:500]}"}])
        new_title = clean_title(t_resp.choices[0].message.content)

        # 3. HTML Formatting (Simple wrapper, content is already HTML-ish from prompt)
        # We just wrap it to ensure validity
        html_prompt = f"""
        Wrap this content in a <div>. Ensure the Product HTML remains exactly as requested.
        Replace any markdown like **bold** with <b>tags</b>.
        
        Content:
        {raw}
        """
        h_resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user", "content":html_prompt}])
        final_html = h_resp.choices[0].message.content.replace("```html","").replace("```","")
        
        # 4. AdSense Injection
        final_html = inject_adsense_markers(final_html)
        
        # 5. Source Link (Valid Check)
        if source_url and source_url.startswith("http"):
            final_html += f"<div style='margin-top:50px; padding-top:20px; border-top:1px solid #ccc; font-size:0.8em; color:#888;'>Source: <a href='{source_url}' target='_blank' rel='nofollow'>{source_url}</a></div>"
        
        return final_html, new_title, source_url
    except Exception as e:
        print(f"Regen Error: {e}")
        return current_html, None, source_url

def main():
    errors, logs = [], []
    wp_link, blog_link = "-", "-"
    print("!!! V4.0 STARTED !!!")
    
    try:
        category = os.getenv("CATEGORY", "auto").strip()
        if category == "auto":
            wl = os.getenv("CRAWL_WHITELIST", "").split(",")
            if wl and wl[0]: category = wl[0].strip()
        
        logs.append(f"Category: {category}")
        
        from content.generators import build_post
        post = build_post(category, {}) or {}
        
        new_html, new_title, source_url = regenerate_content_v4(post.get("html",""), category)
        logs.append(f"Regen Done. Source: {source_url}")
        
        hero_img = find_best_image_stealth(post.get("html"), source_url)
        if not hero_img: hero_img = generate_ai_image(category)
        
        # Hero Image (Clean, Clickable, No Text Below)
        link_target = source_url if (source_url and source_url.startswith("http")) else "#"
        hero_html = f"""
        <div style="margin-bottom:30px;">
            <a href="{link_target}" target="_blank" style="cursor:pointer; display:block;">
                <img src="{hero_img}" style="width:100%; max-width:800px; border-radius:10px; box-shadow:0 5px 15px rgba(0,0,0,0.1);" alt="Featured">
            </a>
        </div>
        """
        post["html"] = hero_html + new_html
        if new_title: post["title"] = new_title
        post["hero_image_url"] = hero_img
        
        wp_html = strip_scripts(post["html"])

        # WP Publish
        try:
            wp_site = os.getenv("WP_SITE_URL"); wp_user = os.getenv("WP_USERNAME")
            wp_app = os.getenv("WP_APP_PASSWORD")
            cat_ids = [int(x) for x in os.getenv("WP_CATEGORY_ID", "1").split(",")]
            
            if wp_site and wp_user:
                slug = slugify(post["title"], allow_unicode=True)
                print(f"Posting WP (Slug: {slug})...")
                res = wp_publish(wp_site, wp_user, wp_app, post["title"], wp_html, 
                               hero_image_url=hero_img, slug=slug, categories=cat_ids)
                wp_link = res.get("link", "-")
                print(f"WP Success: {wp_link}")
                logs.append(f"WP Link: {wp_link}")
        except Exception as e:
            print(f"WP Fail: {e}")
            errors.append(f"WP: {e}")
            logs.append(f"WP Err: {e}")

        # Blogger
        try:
            bid = os.getenv("BLOGGER_BLOG_ID")
            if bid:
                res = blogger_publish(bid, post["title"], wp_html, is_draft=False, labels=[category])
                blog_link = res.get("url", "-")
                print(f"Blogger Success: {blog_link}")
                logs.append(f"Blogger Link: {blog_link}")
        except Exception as e:
            errors.append(f"Blogger: {e}")
            logs.append(f"Blog Err: {e}")

    except Exception:
        err = traceback.format_exc()
        print(err)
        errors.append("Crash")
        logs.append(f"Crash: {err}")
    finally:
        ok = len(errors) == 0
        # LOGS INCLUDED IN BOTH SUCCESS AND FAIL
        msg = [
            "✅ Success" if ok else "❌ Fail", 
            f"Title: {post.get('title')}", 
            f"WP: {wp_link}", 
            f"Blog: {blog_link}",
            "\n--- Execution Logs ---",
            *logs[-15:], # Last 15 lines
        ]
        if errors: msg.append(f"Err: {errors}")
        try: notify_success(msg) if ok else notify_error(msg)
        except: pass
        sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
