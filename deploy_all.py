# -*- coding: utf-8 -*-
import os, sys, traceback, re, random, json, time, hmac, hashlib
from bs4 import BeautifulSoup as BS
from utils.html_sanitize import strip_scripts, replace_adsense_with_shortcode, insert_adsense_between_sections, text_len
from utils.notifier import notify_success, notify_error
from publishers.wordpress_rest import publish as wp_publish
from publishers.wordpress_xmlrpc import publish as wp_xmlrpc_publish
from publishers.blogger_v3 import publish as blogger_publish
from slugify import slugify 

# === [Ultimate Fix V4.1] ===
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
    """
    쿠팡 파트너스 API를 사용하여 '검색 결과 페이지'를 '수익 링크'로 변환
    """
    access_key = os.getenv("COUPANG_ACCESS_KEY")
    secret_key = os.getenv("COUPANG_SECRET_KEY")
    
    # 기본 검색 URL
    target_url = f"https://www.coupang.com/np/search?component=&q={keyword}"
    
    if not access_key or not secret_key:
        # 키가 없으면 그냥 일반 검색 링크 반환 (수익 X)
        return target_url

    try:
        # HMAC Signature 생성
        method = "POST"
        path = "/v2/providers/affiliate_open_api/apis/openapi/v1/deeplink"
        timestamp = str(int(time.time() * 1000)) # Milliseconds
        
        message = method + path + timestamp + access_key
        signature = hmac.new(secret_key.encode('utf-8'), message.encode('utf-8'), hashlib.sha256).hexdigest()
        
        headers = {
            "Authorization": f"CEA algorithm=HmacSHA256, access-key={access_key}, signed-date={timestamp}, signature={signature}",
            "Content-Type": "application/json"
        }
        
        data = {"coupangUrls": [target_url]}
        
        resp = requests.post(f"https://api-gateway.coupang.com{path}", headers=headers, json=data, timeout=5)
        if resp.status_code == 200:
            # 성공 시 단축 URL 반환
            return resp.json()["data"][0]["shortenUrl"]
    except Exception as e:
        print(f"[Coupang API Err] {e}")
    
    return target_url

def generate_amazon_link(keyword):
    """
    아마존 검색 URL에 파트너 태그 부착
    """
    tag = os.getenv("AMAZON_PARTNER_TAG", "") # 예: kohgane-20
    base_url = f"https://www.amazon.com/s?k={keyword}"
    if tag:
        return f"{base_url}&tag={tag}"
    return base_url

# === 2. Utilities ===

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

def inject_adsense_markers(html):
    # 실제 광고 코드는 플러그인(Ad Inserter)이나 WP 설정에서 [AD] 숏코드를 치환하도록 설정하는 것이 가장 좋습니다.
    # 여기서는 단순 마커만 남기거나, 필요한 경우 JS 코드를 직접 넣습니다.
    return html # 여기서는 [AD]를 그대로 둡니다 (플러그인 활용 권장)

def regenerate_content_v4_1(current_html, category):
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
    
    # 1. First, extract Keywords for products
    kw_resp = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role":"user", "content":f"Extract 5 generic product keywords related to this text (comma separated, English only): {full_text[:2000]}"}]
    )
    keywords = kw_resp.choices[0].message.content.split(',')
    
    # 2. Generate HTML for products with REAL Affiliate Links
    products_html = "<div class='product-recommendations' style='margin-top:40px;'>"
    products_html += "<h3>🛍️ Editor's Pick (추천 제품)</h3>"
    
    for kw in keywords[:5]:
        kw = kw.strip()
        if not kw: continue
        
        # Generate Real Links
        coupang_link = generate_coupang_deeplink(kw)
        amazon_link = generate_amazon_link(kw)
        img_src = generate_ai_image(kw)
        
        products_html += f"""
        <div class='product-item' style='border:1px solid #eee; padding:15px; margin:15px 0; border-radius:10px; text-align:center; background:#f9f9f9;'>
            <a href='{coupang_link}' target='_blank' style='text-decoration:none; display:block;'>
               <img src='{img_src}' style='width:100%; max-width:200px; height:200px; object-fit:cover; border-radius:10px; margin-bottom:10px;'>
               <h4 style='margin:5px 0; color:#333;'>{kw.title()}</h4>
               <span style='display:inline-block; padding:8px 15px; background:#e61e25; color:white; border-radius:20px; font-size:0.9em; font-weight:bold;'>Buy on Coupang (Korea)</span>
            </a>
            <div style='margin-top:10px;'>
                <a href='{amazon_link}' target='_blank' style='color:#0073aa; font-size:0.9em;'>🔎 Search on Amazon (Global)</a>
            </div>
        </div>
        """
    products_html += "</div>"

    # 3. Generate Main Content
    prompt = f"""
    Write a detailed blog post (min 8000 chars).
    
    **Structure:**
    - **Korean Deep Dive (Body):** Detailed analysis. Use [AD] marker every 3 paragraphs.
    - **Conclusion (English Summary):** At the very end.
    
    **Source:**
    {full_text[:12000]}
    """
    
    resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user", "content":prompt}])
    body_raw = resp.choices[0].message.content
    
    # 4. Title
    t_resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user", "content":f"Viral Korean Title: {full_text[:500]}"}])
    new_title = clean_title(t_resp.choices[0].message.content)

    # 5. Assemble
    html_prompt = f"""
    Convert this to clean HTML. Replace markdown with tags.
    {body_raw}
    """
    h_resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user", "content":html_prompt}])
    final_body = h_resp.choices[0].message.content.replace("```html","").replace("```","")
    
    # Merge: Body + [Products] + Source
    final_html = final_body + products_html
    if source_url and source_url.startswith("http"):
        final_html += f"<div style='margin-top:50px; color:#999; font-size:0.8em;'>Source: <a href='{source_url}' target='_blank' rel='nofollow'>{source_url}</a></div>"
    
    return final_html, new_title, source_url

def main():
    errors, logs = [], []
    wp_link, blog_link = "-", "-"
    print("!!! V4.1 Affiliate Edition STARTED !!!")
    
    try:
        category = os.getenv("CATEGORY", "auto").strip()
        if category == "auto":
            wl = os.getenv("CRAWL_WHITELIST", "").split(",")
            if wl and wl[0]: category = wl[0].strip()
        logs.append(f"Cat: {category}")
        
        from content.generators import build_post
        post = build_post(category, {}) or {}
        
        # Regen V4.1
        new_html, new_title, source_url = regenerate_content_v4_1(post.get("html",""), category)
        logs.append(f"Regen OK. Src: {source_url}")
        
        # Hero
        hero_img = find_best_image_stealth(post.get("html"), source_url)
        if not hero_img: hero_img = generate_ai_image(category)
        
        hero_html = f"""
        <div style="margin-bottom:30px;">
            <a href="{source_url if source_url else '#'}" target="_blank">
                <img src="{hero_img}" style="width:100%; border-radius:10px;" alt="Main">
            </a>
        </div>
        """
        post["html"] = hero_html + new_html
        if new_title: post["title"] = new_title
        post["hero_image_url"] = hero_img
        
        wp_html = strip_scripts(post["html"])

        # WP
        try:
            wp_site = os.getenv("WP_SITE_URL"); wp_user = os.getenv("WP_USERNAME"); wp_app = os.getenv("WP_APP_PASSWORD")
            cat_ids = [int(x) for x in os.getenv("WP_CATEGORY_ID", "1").split(",")]
            if wp_site:
                slug = slugify(post["title"], allow_unicode=True)
                print(f"WP Posting (Slug: {slug})...")
                res = wp_publish(wp_site, wp_user, wp_app, post["title"], wp_html, hero_image_url=hero_img, slug=slug, categories=cat_ids)
                wp_link = res.get("link", "-")
                print(f"WP Success: {wp_link}")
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
                print(f"Blog: {blog_link}")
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
