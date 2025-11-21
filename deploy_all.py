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
except ImportError as e:
    print(f"[WARN] Missing dependency: {e}. LLM/DeepCrawl features disabled.")
    openai = None
    trafilatura = None

# === [Deep Fix 1] Deep Crawler & Content Regenerator ===
def regenerate_post_content(current_html, category):
    """
    기존 내용이 부실하면, 원본 URL을 찾아가서 Full Text를 긁어온 뒤
    LLM을 통해 완벽한 한글 블로그 포스팅으로 재탄생시킵니다.
    """
    soup = BS(current_html, "html.parser")
    
    # 1. Find Source URL
    source_url = None
    # Check 'Sources' section or any external link
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if "http" in href and not any(x in href for x in ["google", "facebook", "twitter", "instagram"]):
            source_url = href
            break
            
    if not source_url:
        print("[Regen] No source URL found in HTML. Skipping deep crawl.")
        return current_html, None

    print(f"[Regen] Found source URL: {source_url}")

    # 2. Fetch Full Text using Trafilatura
    full_text = ""
    try:
        downloaded = trafilatura.fetch_url(source_url)
        if downloaded:
            full_text = trafilatura.extract(downloaded, include_comments=False, include_tables=True)
    except Exception as e:
        print(f"[Regen] Crawl failed: {e}")

    if not full_text or len(full_text) < 500:
        print("[Regen] Full text too short or failed. Fallback to simple enrichment.")
        return current_html, None # Fail silently, keep original

    print(f"[Regen] Fetched Full Text: {len(full_text)} chars. Invoking LLM...")

    # 3. Generate New Blog Post via LLM
    api_key = os.getenv("OPENAI_API_KEY")
    if not openai or not api_key:
        return current_html, None

    try:
        client = openai.OpenAI(api_key=api_key)
        
        # Prompt for structured, rich blog post
        prompt = f"""
        You are a professional tech/trend blogger targeting a Korean audience.
        Rewrite the following article content into a rich, engaging blog post in Korean.
        
        **Requirements:**
        1. **Title:** Create a catchy, click-bait style Korean title (plain text, no quotes).
        2. **Structure:**
           - **Intro:** Hook the reader, summarize the news.
           - **Key Takeaways:** Use bullet points (<ul><li>).
           - **Deep Dive:** Detailed explanation of the event/tech using <h2> headers.
           - **Opinion/Verdict:** Your professional analysis (Pros/Cons, Future outlook).
           - **Outro:** Wrap up.
        3. **Format:** Use HTML tags (<h2>, <p>, <ul>, <li>, <blockquote>, <strong>).
        4. **Tone:** Professional yet accessible ("Chutzpah" style - confident, clear).
        5. **Length:** Make it long and detailed (at least 1500 Korean characters).
        
        **Source Article:**
        {full_text[:8000]}
        """
        
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=2500
        )
        
        generated_content = response.choices[0].message.content.strip()
        
        # Separate Title and Body if LLM included title in text
        new_title = ""
        new_body = generated_content
        
        # Simple heuristic: if first line is short and no tags, treat as title
        lines = generated_content.split('\n')
        if len(lines[0]) < 100 and "<" not in lines[0]:
            new_title = lines[0].strip()
            new_body = "\n".join(lines[1:])
            
        # Append original source link
        new_body += f"<hr><p>Source: <a href='{source_url}'>Original Article</a></p>"
        
        return new_body, new_title

    except Exception as e:
        print(f"[Regen Error] {e}")
        return current_html, None

# === [Deep Fix 2] Image Scraper ===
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
    if source_url and trafilatura:
        try:
            print(f"[Image] Scraping og:image from {source_url}...")
            # Simple requests fallback for meta tags since trafilatura focuses on text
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


def main():
    errors, logs = [], []
    wp_link, blogger_link = "-", "-"
    category = os.getenv("CATEGORY","auto").strip()
    APPLY = os.getenv("APPLY","false").lower() == "true"

    try:
        logs.append(f"[RUN] APPLY={APPLY} CATEGORY={category}")
        if category == "auto":
            rot = [c.strip() for c in os.getenv("CRAWL_WHITELIST","").split(",") if c.strip()]
            if rot:
                from datetime import datetime
                category = rot[datetime.now().weekday() % len(rot)]

        from content.generators import build_post
        post = build_post(category, {}) or {}

        # --- [Deep Fix: REGENERATION] ---
        html_raw = post.get("html") or ""
        current_title = post.get("title", "-")
        
        # 1. Regenerate Content (The Big Fix)
        # This function fetches FULL text and rewrites everything.
        new_body, new_title = regenerate_post_content(html_raw, category)
        
        post["html"] = new_body
        if new_title:
            post["title"] = new_title
            
        # 2. Fix Image
        # Extract source URL again from new body to find image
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
        wp_len = text_len(html_out_wp); blog_len = text_len(html_out_blogger)
        logs.append(f"[DeepRegen] Final Length: {wp_len} chars")
        logs.append(f"[DeepRegen] Title: {post.get('title')}")
        logs.append(f"[DeepRegen] Hero: {post.get('hero_image_url')}")

        if not APPLY:
            logs.append("[DBG] APPLY=false → publish skipped")
        else:
            # WordPress
            try:
                wp_site = os.getenv("WP_SITE_URL"); wp_user = os.getenv("WP_USERNAME")
                wp_app = os.getenv("WP_APP_PASSWORD"); wp_xmlrpc = os.getenv("WP_XMLRPC_URL")
                if wp_site and wp_user and wp_app:
                    res = wp_publish(wp_site, wp_user, wp_app, post.get("title"), html_out_wp, status="publish", hero_image_url=post.get("hero_image_url"))
                    wp_link = res.get("link", "-")
                    logs.append(f"[WP] Success: {wp_link}")
                elif wp_xmlrpc:
                    wp_xmlrpc_publish(wp_xmlrpc, wp_user, os.getenv("WP_PASSWORD"), post.get("title"), html_out_wp)
                    wp_link = "XML-RPC OK"
            except Exception as e:
                logs.append(f"[WP Err] {e}"); errors.append(str(e))

            # Blogger
            try:
                blog_id = os.getenv("BLOGGER_BLOG_ID")
                if blog_id:
                    res = blogger_publish(blog_id, post.get("title"), html_out_blogger, is_draft=False, labels=[category])
                    blogger_link = res.get("url", "-")
                    logs.append(f"[Blogger] Success: {blogger_link}")
            except Exception as e:
                logs.append(f"[Blogger Err] {e}"); errors.append(str(e))

    except Exception:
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
