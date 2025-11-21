# -*- coding: utf-8 -*-
import os, sys, traceback, re, random, json, time, hmac, hashlib
from bs4 import BeautifulSoup as BS
from utils.html_sanitize import strip_scripts, replace_adsense_with_shortcode, insert_adsense_between_sections, text_len
from utils.notifier import notify_success, notify_error
from publishers.wordpress_rest import publish as wp_publish
from publishers.wordpress_xmlrpc import publish as wp_xmlrpc_publish
from publishers.blogger_v3 import publish as blogger_publish
from slugify import slugify 

# === [Ultimate Fix V4.2] ===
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

# === 1. Affiliate Logic ===

def generate_coupang_deeplink(keyword):
    """쿠팡 파트너스 API: 검색결과 -> 수익 링크 변환"""
    access_key = os.getenv("COUPANG_ACCESS_KEY")
    secret_key = os.getenv("COUPANG_SECRET_KEY")
    target_url = f"https://www.coupang.com/np/search?component=&q={keyword}"
    
    if not access_key or not secret_key:
        return target_url # 키 없으면 일반 검색 링크

    try:
        method = "POST"
        path = "/v2/providers/affiliate_open_api/apis/openapi/v1/deeplink"
        timestamp = str(int(time.time() * 1000))
        message = method + path + timestamp + access_key
        signature = hmac.new(secret_key.encode('utf-8'), message.encode('utf-8'), hashlib.sha256).hexdigest()
        
        headers = {
            "Authorization": f"CEA algorithm=HmacSHA256, access-key={access_key}, signed-date={timestamp}, signature={signature}",
            "Content-Type": "application/json"
        }
        resp = requests.post(f"https://api-gateway.coupang.com{path}", headers=headers, json={"coupangUrls": [target_url]}, timeout=5)
        if resp.status_code == 200:
            return resp.json()["data"][0]["shortenUrl"]
    except: pass
    return target_url

def generate_amazon_link(keyword):
    """아마존 파트너 태그 부착"""
    tag = os.getenv("AMAZON_PARTNER_TAG") or os.getenv("AMAZON_ASSOC_TAG", "")
    base = f"https://www.amazon.com/s?k={keyword}"
    return f"{base}&tag={tag}" if tag else base

# === 2. Utilities ===

def get_random_header():
    try: ua = UserAgent().random
    except: ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
    return {'User-Agent': ua, 'Referer': 'https://www.google.com/'}

def clean_title(title):
    if not title: return "오늘의 뉴스"
    # Remove prefixes AI might add
    title = re.sub(r'^(Title:|Subject:|Viral Title:|Korean Title:)\s*', '', title, flags=re.IGNORECASE)
    title = re.sub(r'^#+\s*', '', title)
    title = re.sub(r'\*\*|__', '', title)
    title = title.split("\n")[0] # Take only the first line
    return title.replace('"', '').replace("'", "").strip()

def get_feed_url(category):
    feeds = {
        "tech": ["https://arstechnica.com/feed/", "https://techcrunch.com/feed/", "https://www.wired.com/feed/rss"],
        "fashion": ["https://hypebeast.com/feeds/rss", "https://www.highsnobiety.com/feed/"],
        "economy": ["https://www.cnbc.com/id/100003114/device/rss/rss.html", "https://www.coindesk.com/arc/outboundfeeds/rss/"]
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

def regenerate_content_v4_2(current_html, category):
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
    
    # 1. Keywords for Products
    kw_resp = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role":"user", "content":f"Extract 5 generic product keywords from this (English, comma separated): {full_text[:2000]}"}]
    )
    keywords = kw_resp.choices[0].message.content.split(',')
    
    # 2. Build Product HTML (Coupang/Amazon)
    products_html = "<div style='margin-top:50px; padding-top:20px; border-top:2px dashed #eee;'>"
    products_html += "<h3 style='text-align:center;'>🛒 Recommended Products</h3>"
    for kw in keywords[:5]:
        kw = kw.strip()
        if not kw: continue
        coupang_link = generate_coupang_deeplink(kw)
        amazon_link = generate_amazon_link(kw)
        img_src = generate_ai_image(kw)
        
        products_html += f"""
        <div style='margin-bottom:20px; text-align:center;'>
            <a href='{coupang_link}' target='_blank'>
               <img src='{img_src}' style='width:80%; max-width:300px; border-radius:10px; box-shadow:0 4px 8px rgba(0,0,0,0.1);'>
            </a><br>
            <b style='font-size:1.1em;'>{kw.title()}</b><br>
            <div style='margin-top:5px;'>
                <a href='{coupang_link}' target='_blank' style='color:#e61e25; font-weight:bold; margin-right:10px;'>[Buy on Coupang]</a>
                <a href='{amazon_link}' target='_blank' style='color:#ff9900; font-weight:bold;'>[Buy on Amazon]</a>
            </div>
        </div>
        """
    products_html += "</div>"

    # 3. Generate Text Content (Visible Summary + Hidden Details)
    prompt = f"""
    Write a blog post.
    
    **Structure:**
    1. **English Summary (Visible):** 3 paragraphs.
    2. **Korean Deep Dive (Hidden):**
       - Introduction
       - 3 Detailed Chapters (Insert [AD] between chapters)
       - **Summary & Conclusion (Korean):** Summarize the Korean content here.
    
    **Source:**
    {full_text[:12000]}
    """
    resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user", "content":prompt}])
    raw_body = resp.choices[0].message.content
    
    # 4. Title (Strict)
    t_resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user", "content":f"Output ONLY the Korean title. Do not include prefixes like 'Title:'. Do not include summary. Text: {full_text[:500]}"}])
    new_title = clean_title(t_resp.choices[0].message.content)

    # 5. HTML Conversion
    html_prompt = f"""
    Convert to HTML.
    
    Rules:
    - English Summary wrapped in: <div class='english-summary'>...</div>
    - Korean Content wrapped in: <details><summary style='font-size:1.2em; font-weight:bold; cursor:pointer;'>👉 한국어 심층 분석 및 추천 제품 (클릭)</summary><div class='korean-body'>... (Place Products HTML here at the end) ...</div></details>
    - Replace [AD] with <div style='text-align:center; margin:20px 0; color:#ccc;'>[AD Placeholder]</div>
    
    Note: I will inject the real Products HTML code into the placeholder. Just write [PRODUCTS_HERE] at the end of the Korean section.
    
    Content:
    {raw_body}
    """
    h_resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user", "content":html_prompt}])
    final_html = h_resp.choices[0].message.content.replace("```html","").replace("```","")
    
    # Inject Products
    final_html = final_html.replace("[PRODUCTS_HERE]", products_html)
    
    # Source Link
    if source_url and source_url.startswith("http"):
        final_html += f"<div style='margin-top:30px; font-size:0.8em; color:#999;'>Source: <a href='{source_url}' target='_blank'>{source_url}</a></div>"
    
    return final_html, new_title, source_url

def main():
    errors, logs = [], []
    wp_link, blog_link = "-", "-"
    print("!!! V4.2 Final Fix STARTED !!!")
    
    try:
        category = os.getenv("CATEGORY", "auto").strip()
        if category == "auto":
            wl = os.getenv("CRAWL_WHITELIST", "").split(",")
            if wl and wl[0]: category = wl[0].strip()
        logs.append(f"Cat: {category}")
        
        from content.generators import build_post
        post = build_post(category, {}) or {}
        
        new_html, new_title, source_url = regenerate_content_v4_2(post.get("html",""), category)
        logs.append(f"Title: {new_title}")
        
        hero_img = find_best_image_stealth(post.get("html"), source_url)
        if not hero_img: hero_img = generate_ai_image(category)
        
        # Clickable Hero -> Source
        target_link = source_url if (source_url and source_url.startswith("http")) else "#"
        hero_html = f"""
        <div style="margin-bottom:30px;">
            <a href="{target_link}" target="_blank">
                <img src="{hero_img}" style="width:100%; border-radius:15px;" alt="Main">
            </a>
        </div>
        """
        post["html"] = hero_html + new_html
        if new_title: post["title"] = new_title
        post["hero_image_url"] = hero_img
        
        wp_html = strip_scripts(post["html"])

        # WP (Safe Int Conversion)
        try:
            wp_site = os.getenv("WP_SITE_URL"); wp_user = os.getenv("WP_USERNAME"); wp_app = os.getenv("WP_APP_PASSWORD")
            raw_cat = os.getenv("WP_CATEGORY_ID", "")
            if not raw_cat.strip(): raw_cat = "1" # Default to 1 if empty
            cat_ids = [int(x.strip()) for x in raw_cat.split(",") if x.strip().isdigit()]
            if not cat_ids: cat_ids = [1]  # Ensure default if parsing results in empty list
            
            if wp_site:
                slug = slugify(post["title"], allow_unicode=True)
                res = wp_publish(wp_site, wp_user, wp_app, post["title"], wp_html, hero_image_url=hero_img, slug=slug, categories=cat_ids)
                wp_link = res.get("link", "-")
                logs.append(f"WP: {wp_link}")
        except Exception as e:
            errors.append(f"WP: {e}")
            logs.append(f"WP Err: {e}")

        # Blog
        try:
            bid = os.getenv("BLOGGER_BLOG_ID")
            if bid:
                res = blogger_publish(bid, post["title"], wp_html, is_draft=False, labels=[category])
                blog_link = res.get("url", "-")
                logs.append(f"Blog: {blog_link}")
        except Exception as e:
            errors.append(f"Blog: {e}")

    except Exception:
        errors.append("Crash")
        logs.append(traceback.format_exc())
    finally:
        ok = len(errors) == 0
        msg = ["✅ Success" if ok else "❌ Fail", f"Title: {post.get('title')}", f"WP: {wp_link}", f"Blog: {blog_link}", "\n--- Logs ---", *logs[-15:]]
        if errors: msg.append(f"Err: {errors}")
        try: notify_success(msg) if ok else notify_error(msg)
        except: pass
        sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
