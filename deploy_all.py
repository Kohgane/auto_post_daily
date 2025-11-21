# -*- coding: utf-8 -*-
import os, sys, traceback, re, random, json
from bs4 import BeautifulSoup as BS
from utils.html_sanitize import strip_scripts, replace_adsense_with_shortcode, insert_adsense_between_sections, text_len
from utils.notifier import notify_success, notify_error
from publishers.wordpress_rest import publish as wp_publish
from publishers.wordpress_xmlrpc import publish as wp_xmlrpc_publish
from publishers.blogger_v3 import publish as blogger_publish

# === [Deep Fix] Dependencies ===
try:
    import openai
    import trafilatura
    import requests
    import feedparser
except ImportError as e:
    print(f"[WARN] Missing dependency: {e}. LLM/DeepCrawl features disabled.")
    openai = None
    trafilatura = None

# === [Deep Fix 1] URL Finder (Aggressive) ===
def find_source_url_aggressive(html_raw, category):
    """
    HTML 내에서 외부 링크를 필사적으로 찾는다.
    없으면 RSS 피드를 직접 조회해서라도 URL을 가져온다.
    """
    print(f"[UrlFinder] Searching for source URL in HTML (len={len(html_raw)})...")
    
    # 1. HTML 내 링크 탐색
    soup = BS(html_raw, "html.parser")
    candidates = []
    for a in soup.find_all("a", href=True):
        href = a["href"]
        # 제외할 도메인들
        if any(x in href for x in ["google", "facebook", "twitter", "instagram", "wp-json", "xmlrpc", "github", "localhost"]):
            continue
        if "http" in href and len(href) > 15:
            candidates.append(href)
    
    if candidates:
        best = max(candidates, key=len)
        print(f"[UrlFinder] Found candidate in HTML: {best}")
        return best

    # 2. RSS Fallback (최후의 수단)
    print("[UrlFinder] No link in HTML. Trying RSS fallback...")
    rss_map = {
        "arstechnica.com": "https://arstechnica.com/feed/",
        "tech": "https://techcrunch.com/feed/",
        "news": "http://feeds.bbci.co.uk/news/rss.xml"
    }
    feed_url = rss_map.get(category) or rss_map.get("arstechnica.com")
    
    try:
        f = feedparser.parse(feed_url)
        if f.entries:
            print(f"[UrlFinder] Fallback to RSS latest: {f.entries[0].link}")
            return f.entries[0].link
    except Exception as e:
        print(f"[UrlFinder] RSS fallback failed: {e}")
        pass
        
    return None

# === [Deep Fix 2] Deep Crawler & Content Regenerator ===
def regenerate_post_content(current_html, category):
    """
    기존 내용이 부실하면, 원본 URL을 찾아가서 Full Text를 긁어온 뒤
    LLM을 통해 완벽한 한글 블로그 포스팅으로 재탄생시킵니다.
    """
    # 1. Find Source URL
    source_url = find_source_url_aggressive(current_html, category)
    
    # 2. Fetch Full Text using Trafilatura
    full_text = ""
    if source_url and trafilatura:
        try:
            print(f"[Regen] Fetching {source_url}...")
            downloaded = trafilatura.fetch_url(source_url)
            if downloaded:
                full_text = trafilatura.extract(downloaded, include_comments=False, include_tables=True)
                print(f"[Regen] Trafilatura extracted {len(full_text)} chars.")
        except Exception as e:
            print(f"[Regen] Crawl failed: {e}")

    # 3. Fallback: Use existing HTML text if crawl failed
    if not full_text or len(full_text) < 300:
        print("[Regen] Full text too short or failed. Using existing HTML text for LLM input.")
        full_text = BS(current_html, "html.parser").get_text()

    # 4. Generate New Blog Post via LLM
    api_key = os.getenv("OPENAI_API_KEY")
    if not openai or not api_key:
        print("[Regen] No OpenAI API Key. Skipping LLM.")
        return current_html, None

    print("[Regen] Invoking LLM for Rewrite...")
    try:
        client = openai.OpenAI(api_key=api_key)
        
        # Prompt for structured, rich blog post
        prompt = f"""
        You are a professional tech/trend blogger targeting a Korean audience.
        Rewrite the provided content into a HIGH-QUALITY, ENGAGING blog post in Korean.
        
        **CRITICAL RULES:**
        1. **Title:** Create a provocative, click-bait Korean title. NEVER use the domain name (e.g., 'Arstechnica.com') as the title.
        2. **Language:** 100% Natural Korean (informal/polite mix).
        3. **Length:** MUST be long and detailed (min 2000 chars). Expand on the topic if source is short.
        
        **Structure:**
        - **Intro:** Hook the reader immediately.
        - **Core Story:** Detailed explanation with <h2> headers.
        - **Key Points:** Bullet points (<ul><li>).
        - **Analysis:** Pros/Cons, Future outlook.
        - **Conclusion:** Wrap up.
        
        **Source Content:**
        {full_text[:10000]}
        """
        
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=3000
        )
        
        generated_content = response.choices[0].message.content.strip()
        
        # Separate Title and Body if LLM included title in text
        new_title = ""
        new_body = generated_content
        
        lines = generated_content.split('\n')
        # Heuristic: First line is short and has no tags -> Title
        if len(lines[0]) < 100 and "<" not in lines[0]:
            new_title = lines[0].strip()
            new_body = "\n".join(lines[1:])
            
        # Append original source link
        if source_url:
            new_body += f"<hr><p>Source: <a href='{source_url}'>Original Article</a></p>"
        
        return new_body, new_title

    except Exception as e:
        print(f"[Regen Error] {e}")
        return current_html, None

# === [Deep Fix 3] Image Scraper ===
def find_best_image(html_raw, source_url, category):
    """
    1. Try to find image in current HTML.
    2. If placeholder, try to scrape og:image from source_url.
    3. If fail, use Keyword-based Pollinations AI image.
    """
    # 1. Check current
    soup = BS(html_raw, "html.parser")
    img = soup.find("img")
    current_src = img["src"] if img else ""
    
    if current_src and "http" in current_src and "placeholder" not in current_src and "pollinations" not in current_src:
        return current_src

    # 2. Try Scraping Source
    if source_url:
        try:
            print(f"[Image] Scraping og:image from {source_url}...")
            headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
            r = requests.get(source_url, headers=headers, timeout=10)
            if r.status_code == 200:
                meta_soup = BS(r.text, "html.parser")
                og_img = meta_soup.find("meta", property="og:image")
                if og_img and og_img.get("content"):
                    print(f"[Image] Found real og:image: {og_img['content']}")
                    return og_img['content']
        except Exception as e:
            print(f"[Image] Scraping failed: {e}")

    # 3. Fallback
    keywords = {
        "tech": "technology,future,cyber", "economy": "stock,graph,money",
        "crypto": "bitcoin,blockchain,coin", "travel": "travel,nature,landmark",
        "fashion": "fashion,model,clothes", "food": "food,delicious,restaurant"
    }.get(category, "news,headline")
    
    return f"https://image.pollinations.ai/prompt/{keywords}%20realistic%20cinematic%20high%20quality%204k"


def _text_len(html):
    try:
        return len(BS(html or "", "html.parser").get_text(" ", strip=True))
    except Exception:
        return 0

def main():
    errors, logs = [], []
    wp_link, blogger_link = "-", "-"
    category = os.getenv("CATEGORY","auto").strip()
    
    # === FORCE APPLY (DEBUG MODE) ===
    # 사용자 입력 무시하고 무조건 True로 강제 설정
    APPLY = True 
    print("!!! [DEBUG MODE] FORCING APPLY = TRUE !!!")
    # ================================

    try:
        logs.append(f"[RUN] APPLY={APPLY} CATEGORY={category}")
        if category == "auto":
            rot = [c.strip() for c in os.getenv("CRAWL_WHITELIST","").split(",") if c.strip()]
            if rot:
                from datetime import datetime
                category = rot[datetime.now().weekday() % len(rot)]
        
        print(f"Category selected: {category}")

        from content.generators import build_post
        post = build_post(category, {}) or {}

        # --- [Deep Fix: REGENERATION] ---
        html_raw = post.get("html") or ""
        current_title = post.get("title", "-")
        
        # 1. Regenerate Content (The Big Fix)
        new_body, new_title = regenerate_post_content(html_raw, category)
        
        post["html"] = new_body
        if new_title:
            post["title"] = new_title
            print(f"[Regen] New Title: {new_title}")
            
        # 2. Fix Image
        soup_new = BS(post["html"], "html.parser")
        src_link = soup_new.find("a", href=True)
        source_url = src_link["href"] if src_link else None
        
        post["hero_image_url"] = find_best_image(post["html"], source_url, category)
        # --------------------------------

        # Final Sanitize & AdSense
        html_with_ads = insert_adsense_between_sections(post["html"], interval=2)
        html_out_wp = replace_adsense_with_shortcode(strip_scripts(html_with_ads))
        html_out_blogger = strip_scripts(html_with_ads)

        # Logs
        wp_len = _text_len(html_out_wp); blog_len = _text_len(html_out_blogger)
        logs.append(f"[DeepRegen] Final Length: {wp_len} chars")
        logs.append(f"[DeepRegen] Title: {post.get('title')}")
        logs.append(f"[DeepRegen] Hero: {post.get('hero_image_url')}")

        # === PUBLISH LOGIC ===
        print("--- Publishing Start ---")
        
        # WordPress
        try:
            wp_site = os.getenv("WP_SITE_URL"); wp_user = os.getenv("WP_USERNAME")
            wp_app = os.getenv("WP_APP_PASSWORD"); wp_xmlrpc = os.getenv("WP_XMLRPC_URL")
            
            if wp_site and wp_user and wp_app:
                print(f"Posting to WP REST: {wp_site}")
                res = wp_publish(wp_site, wp_user, wp_app, post.get("title"), html_out_wp, status="publish", hero_image_url=post.get("hero_image_url"))
                wp_link = res.get("link", "-")
                logs.append(f"[WP] Success: {wp_link}")
                print(f"WP Success: {wp_link}")
            elif wp_xmlrpc:
                print(f"Posting to WP XML-RPC: {wp_xmlrpc}")
                wp_xmlrpc_publish(wp_xmlrpc, wp_user, os.getenv("WP_PASSWORD"), post.get("title"), html_out_wp)
                wp_link = "XML-RPC OK"
                logs.append("[WP] XML-RPC OK")
            else:
                print("WP Env missing!")
                errors.append("WP env missing")
        except Exception as e:
            print(f"WP Error: {e}")
            logs.append(f"[WP Err] {e}"); errors.append(str(e))

        # Blogger
        try:
            blog_id = os.getenv("BLOGGER_BLOG_ID")
            if blog_id:
                print(f"Posting to Blogger ID: {blog_id}")
                res = blogger_publish(blog_id, post.get("title"), html_out_blogger, is_draft=False, labels=[category])
                blogger_link = res.get("url", "-")
                logs.append(f"[Blogger] Success: {blogger_link}")
                print(f"Blogger Success: {blogger_link}")
            else:
                print("Blogger ID missing")
        except Exception as e:
            print(f"Blogger Error: {e}")
            logs.append(f"[Blogger Err] {e}"); errors.append(str(e))

    except Exception:
        print("CRASH IN MAIN:")
        print(traceback.format_exc())
        logs.append(traceback.format_exc())
        errors.append("Crash in main")
    finally:
        ok = len(errors) == 0
        header = "✅ AutoPoster Success" if ok else "❌ AutoPoster FAILED"
        msg = [header, f"Cat: {category}", f"Title: {post.get('title')}", f"WP: {wp_link}", f"Blog: {blogger_link}", "Log:", *logs[-20:]]
        if errors: msg.append(f"Err: {errors}")
        try: notify_success(msg) if ok else notify_error(msg)
        except: pass
        sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
