# -*- coding: utf-8 -*-
import os, sys, traceback, re, random, json
from bs4 import BeautifulSoup as BS
from utils.html_sanitize import strip_scripts, replace_adsense_with_shortcode, insert_adsense_between_sections, text_len
from utils.notifier import notify_success, notify_error
from publishers.wordpress_rest import publish as wp_publish
from publishers.wordpress_xmlrpc import publish as wp_xmlrpc_publish
from publishers.blogger_v3 import publish as blogger_publish
from slugify import slugify # WP URL Fix

# === [Ultimate Fix V3.1] Dependencies ===
try:
    import openai
    import trafilatura
    import requests
    import feedparser
    from fake_useragent import UserAgent
except ImportError as e:
    print(f"[WARN] Missing dependency: {e}. Installing fallback...")
    openai = None
    trafilatura = None
    UserAgent = None

# === 1. Utilities ===

def get_random_header():
    try: ua = UserAgent().random
    except: ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
    return {'User-Agent': ua, 'Referer': 'https://www.google.com/'}

def clean_title(title):
    if not title: return "오늘의 뉴스"
    title = re.sub(r'^#+\s*', '', title)
    title = re.sub(r'\*\*|__', '', title)
    title = title.replace('"', '').replace("'", "").strip()
    return title

# === 2. Source Expansion (Billy's, Size?, Coindesk added) ===

def get_feed_url(category):
    """카테고리별 5배 더 많은 소스 + 요청하신 패션 사이트 + Coindesk 추가"""
    feeds = {
        "tech": [
            "https://arstechnica.com/feed/", "https://techcrunch.com/feed/", 
            "https://www.theverge.com/rss/index.xml", "https://www.engadget.com/rss.xml",
            "https://www.wired.com/feed/rss"
        ],
        "fashion": [
            "https://hypebeast.com/feeds/rss", "https://www.highsnobiety.com/feed/",
            # [요청 반영] Billy's & Size? (RSS 미지원 -> 구글 뉴스 피드로 우회)
            "https://news.google.com/rss/search?q=billys+tokyo+sneakers&hl=en-US&gl=US&ceid=US:en",
            "https://news.google.com/rss/search?q=size?+official+sneakers&hl=en-US&gl=US&ceid=US:en",
            "https://www.gq.com/feed/rss", "https://www.vogue.com/feed/rss"
        ],
        "economy": [
            "https://www.cnbc.com/id/100003114/device/rss/rss.html",
            "https://feeds.bloomberg.com/markets/news.rss",
            "https://www.coindesk.com/arc/outboundfeeds/rss/" # Coindesk 추가
        ]
    }
    
    # Handle Coindesk specifically if passed as category
    if "coindesk" in category.lower():
        return "https://www.coindesk.com/arc/outboundfeeds/rss/"

    # Default logic
    cat_key = "tech"
    if "fashion" in category or "style" in category: cat_key = "fashion"
    elif "economy" in category or "finance" in category or "money" in category: cat_key = "economy"
    
    cat_feeds = feeds.get(cat_key, feeds["tech"])
    return random.choice(cat_feeds)

def find_source_url_smart(html_raw, category):
    """HTML 링크 우선 -> 없으면 확장된 RSS 목록에서 랜덤 추출"""
    soup = BS(html_raw, "html.parser")
    
    # 1. HTML 내 링크
    candidates = []
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if any(x in href for x in ["google", "facebook", "twitter", "wp-json", "localhost"]): continue
        if href.startswith("http") and len(href) > 25:
            candidates.append(href)
    if candidates: return max(candidates, key=len)

    # 2. RSS Fallback (Expanded)
    print("[UrlFinder] HTML link failed. Trying Expanded RSS...")
    try:
        feed_url = get_feed_url(category)
        print(f"[UrlFinder] Fetching RSS: {feed_url}")
        f = feedparser.parse(feed_url)
        if f.entries:
            return f.entries[0].link
    except: pass
    return None

# === 3. Images (Thumb + Body Images) ===

def find_best_image_stealth(html_raw, source_url):
    if source_url:
        try:
            r = requests.get(source_url, headers=get_random_header(), timeout=10)
            if r.status_code == 200:
                meta = BS(r.text, "html.parser")
                og = meta.find("meta", property="og:image")
                if og and og.get("content"): return og['content']
        except: pass
    return None

def generate_ai_image(category, style_seed=None):
    keywords = category.split('.')[0] if category else "technology"
    styles = ["cinematic", "photorealistic", "detail_shot", "wide_angle", "studio_lighting"]
    style = style_seed or random.choice(styles)
    return f"https://image.pollinations.ai/prompt/{keywords}%20{style}%20high%20quality%204k%20{random.randint(1,999)}"

# === 4. V3 Content Generation (Massive + Multi-Image) ===

def regenerate_content_v3(current_html, category):
    source_url = find_source_url_smart(current_html, category)
    full_text = ""
    
    # Deep Crawl
    if source_url and trafilatura:
        try:
            downloaded = trafilatura.fetch_url(source_url)
            if downloaded:
                full_text = trafilatura.extract(downloaded, include_comments=False, include_tables=True)
        except: pass
    
    if not full_text: full_text = BS(current_html, "html.parser").get_text()

    # LLM
    api_key = os.getenv("OPENAI_API_KEY")
    if not openai or not api_key: return current_html, "No API Key", source_url

    client = openai.OpenAI(api_key=api_key)
    
    # Prompt: 5000 chars, Image Markers, Product Links
    prompt = f"""
    You are an expert editor. Rewrite this into a HUGE, DETAILED blog post (min 5000 chars).
    
    **Structure:**
    1. **English Summary:** 3 paragraphs.
    2. **Korean Deep Dive:**
       - **Introduction**
       - **[IMG_1]** (Insert marker here)
       - **Detailed Analysis (Chapter 1, 2, 3)**
       - **[IMG_2]** (Insert marker here)
       - **Pros/Cons**
       - **Product Recs:** List 5-6 items with generic search links (e.g. Amazon/Google).
       - **Conclusion**
    
    **Content:**
    {full_text[:12000]}
    """
    
    try:
        # 1. Generate Text
        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=4000
        )
        raw_content = resp.choices[0].message.content

        # 2. Generate Title
        title_resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": f"Create a click-bait Korean title (No markdown): {full_text[:500]}"}]
        )
        new_title = clean_title(title_resp.choices[0].message.content)

        # 3. Convert to HTML
        html_prompt = f"""
        Convert this text to HTML.
        
        Rules:
        - English Summary: <div class='english-summary' style='cursor:pointer;'>...</div>
        - Korean Content: Wrapped in <details><summary>👉 한국어 심층 분석 (클릭)</summary>...</details>
        - Links: Target='_blank'.
        - **Keep [IMG_1] and [IMG_2] markers exactly as is.**
        
        Text:
        {raw_content}
        """
        html_resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": html_prompt}]
        )
        final_html = html_resp.choices[0].message.content.replace("```html", "").replace("```", "")

        # 4. Inject Extra Images
        final_html = final_html.replace("[IMG_1]", f"<img src='{generate_ai_image(category, 'detail')}' style='width:100%; margin:20px 0; border-radius:8px;'>")
        final_html = final_html.replace("[IMG_2]", f"<img src='{generate_ai_image(category, 'mood')}' style='width:100%; margin:20px 0; border-radius:8px;'>")
        
        # 5. Source Link
        final_html += f"<div style='margin-top:30px; font-size:0.8em; color:#999;'>Source: <a href='{source_url}' target='_blank'>{source_url}</a></div>"

        return final_html, new_title, source_url

    except Exception as e:
        print(f"[Regen Err] {e}")
        return current_html, None, source_url

# === Main ===

def main():
    errors, logs = [], []
    wp_link, blog_link = "-", "-"
    print("!!! AUTO POSTER V3.1 STARTED !!!")
    
    try:
        category = os.getenv("CATEGORY", "auto").strip()
        if category == "auto":
            wl = os.getenv("CRAWL_WHITELIST", "").split(",")
            if wl and wl[0]: category = wl[0].strip()

        logs.append(f"Category: {category}")
        from content.generators import build_post
        post = build_post(category, {}) or {}

        # --- V3 Regeneration ---
        new_html, new_title, source_url = regenerate_content_v3(post.get("html", ""), category)
        logs.append(f"Source: {source_url}")
        
        # Images
        hero_img = find_best_image_stealth(post.get("html"), source_url)
        if not hero_img: hero_img = generate_ai_image(category)
        
        # Make Thumbnail Clickable (Hand Cursor + Link to Source)
        link_target = source_url if source_url else "#"
        hero_html = f"""
        <a href="{link_target}" target="_blank" style="cursor:pointer; display:block;">
            <img src="{hero_img}" style="width:100%; border-radius:10px;" alt="Hero">
        </a>
        <p style="text-align:center; cursor:pointer;" onclick="window.open('{link_target}')">
            <small>📸 이미지 클릭 시 원문으로 이동</small>
        </p>
        """
        
        post["html"] = hero_html + new_html
        if new_title: post["title"] = new_title
        post["hero_image_url"] = hero_img

        # Publish
        wp_html = strip_scripts(post["html"]) # WP needs clean HTML
        
        # WordPress (with Slug Fix)
        try:
            wp_site = os.getenv("WP_SITE_URL"); wp_user = os.getenv("WP_USERNAME")
            wp_app = os.getenv("WP_APP_PASSWORD")
            if wp_site and wp_user:
                # Slugify title for clean URL
                slug = slugify(post["title"], allow_unicode=True)
                print(f"Publishing to WP (Slug: {slug})...")
                res = wp_publish(wp_site, wp_user, wp_app, post["title"], wp_html, status="publish", hero_image_url=hero_img, slug=slug)
                wp_link = res.get("link", "-")
                print(f"WP Success: {wp_link}")
                logs.append(f"WP: OK")
        except Exception as e:
            print(f"WP Fail: {e}")
            errors.append(f"WP: {e}")

        # Blogger
        try:
            blog_id = os.getenv("BLOGGER_BLOG_ID")
            if blog_id:
                res = blogger_publish(blog_id, post["title"], wp_html, is_draft=False, labels=[category])
                blog_link = res.get("url", "-")
                print(f"Blogger Success: {blog_link}")
                logs.append(f"Blogger: OK")
        except Exception as e:
            errors.append(f"Blogger: {e}")

    except Exception:
        err = traceback.format_exc()
        print(err)
        errors.append("Crash")
        logs.append(str(err))
    finally:
        ok = len(errors) == 0
        # [LOGGING RESTORED]
        msg = [
            "✅ Success" if ok else "❌ Fail", 
            f"Title: {post.get('title')}", 
            f"WP: {wp_link}", 
            f"Blog: {blog_link}",
            "--- Log ---",
            *logs[-10:], # Show last 10 logs
        ]
        if errors: msg.append(f"Err: {errors}")
        
        try: notify_success(msg) if ok else notify_error(msg)
        except: pass
        sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
