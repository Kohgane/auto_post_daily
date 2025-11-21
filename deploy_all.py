# -*- coding: utf-8 -*-
import os, sys, traceback, re, random, json
from bs4 import BeautifulSoup as BS
from utils.html_sanitize import strip_scripts, replace_adsense_with_shortcode, insert_adsense_between_sections, text_len
from utils.notifier import notify_success, notify_error
from publishers.wordpress_rest import publish as wp_publish
from publishers.wordpress_xmlrpc import publish as wp_xmlrpc_publish
from publishers.blogger_v3 import publish as blogger_publish

# === [Ultimate Fix] Dependencies ===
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

# === 1. Advanced Utilities ===

def clean_title(title):
    """
    LLM이 남긴 마크다운(#, **), 따옴표 등을 제거하여
    워드프레스 퍼머링크(Slug) 생성 오류를 방지한다.
    """
    if not title: return "오늘의 주요 테크 뉴스"
    # Remove Markdown headers
    title = re.sub(r'^#+\s*', '', title)
    # Remove bold/italic markers
    title = re.sub(r'\*\*|__', '', title)
    # Remove quotes
    title = title.replace('"', '').replace("'", "")
    # Remove trailing/leading whitespace
    return title.strip()

def get_random_header():
    """봇 차단 우회를 위한 리얼 브라우저 헤더 생성"""
    try:
        ua = UserAgent().random
    except:
        ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
    
    return {
        'User-Agent': ua,
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.5',
        'Referer': 'https://www.google.com/'
    }

# === 2. Aggressive URL & Image Finding ===

def find_source_url_smart(html_raw, category):
    """HTML 분석 -> RSS 조회 순으로 원문 URL 확보"""
    soup = BS(html_raw, "html.parser")
    
    # Strategy A: Longest Link in HTML
    candidates = []
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if any(x in href for x in ["google", "facebook", "twitter", "wp-json", "xmlrpc", "localhost"]): continue
        if href.startswith("http") and len(href) > 25:
            candidates.append(href)
    
    if candidates:
        return max(candidates, key=len)

    # Strategy B: RSS Fallback
    print("[UrlFinder] HTML link search failed. Trying RSS fallback...")
    rss_map = {
        "arstechnica.com": "https://arstechnica.com/feed/",
        "tech": "https://techcrunch.com/feed/",
    }
    feed_url = rss_map.get(category, "https://arstechnica.com/feed/")
    try:
        f = feedparser.parse(feed_url)
        if f.entries:
            return f.entries[0].link
    except:
        pass
    return None

def find_best_image_stealth(html_raw, source_url, category):
    """Anti-Bot을 뚫고 진짜 og:image를 가져온다"""
    # 1. Existing Image?
    soup = BS(html_raw, "html.parser")
    if soup.find("img"):
        src = soup.find("img")["src"]
        if "http" in src and "placeholder" not in src: return src

    # 2. Stealth Scrape
    if source_url:
        try:
            print(f"[Image] Stealth scraping {source_url}...")
            r = requests.get(source_url, headers=get_random_header(), timeout=10)
            if r.status_code == 200:
                meta_soup = BS(r.text, "html.parser")
                og = meta_soup.find("meta", property="og:image")
                if og and og.get("content"):
                    print(f"[Image] Found Real OG: {og['content']}")
                    return og['content']
        except Exception as e:
            print(f"[Image] Scraping error: {e}")

    # 3. AI Fallback
    keywords = category.split('.')[0] if category else "news"
    return f"https://image.pollinations.ai/prompt/{keywords}%20technology%20realistic%204k"

# === 3. The Core: Content Regeneration ===

def regenerate_content_full(current_html, category):
    """
    [한글 심층 분석] + [영어 원문 보존] 구조로 재탄생
    """
    source_url = find_source_url_smart(current_html, category)
    full_text = ""
    
    # Step 1: Deep Crawl
    if source_url and trafilatura:
        try:
            downloaded = trafilatura.fetch_url(source_url)
            if downloaded:
                full_text = trafilatura.extract(downloaded, include_comments=False, include_tables=True)
        except: pass
    
    if not full_text:
        full_text = BS(current_html, "html.parser").get_text()

    # Step 2: LLM Rewrite
    api_key = os.getenv("OPENAI_API_KEY")
    if not openai or not api_key:
        return current_html, "No API Key"

    try:
        client = openai.OpenAI(api_key=api_key)
        prompt = f"""
        You are a professional IT/Tech editor.
        Rewrite the source text into a generic, high-quality Korean blog post.
        
        **Structure:**
        1. **Title:** Catchy, Clickbait-style (No quotes, No Markdown).
        2. **Introduction:** 3-4 sentences hooking the reader.
        3. **Main Analysis:** Deep dive with <h2> subtitles.
        4. **Conclusion:** Summary and future outlook.
        
        **Rules:**
        - Language: Fluent Korean.
        - Length: Minimum 1500 characters.
        - Do NOT output the Title inside the body. Output only the body HTML.
        
        **Source:**
        {full_text[:8000]}
        """
        
        # Title Generation Separate to avoid Markdown issues
        title_resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": f"Create a provocative Korean blog title for this text (No markdown, just text): {full_text[:500]}"}]
        )
        new_title = clean_title(title_resp.choices[0].message.content)

        # Body Generation
        body_resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}]
        )
        new_korean_body = body_resp.choices[0].message.content

        # Step 3: Assemble Hybrid Content
        final_html = f"""
        <div class='korean-content'>
            {new_korean_body}
        </div>
        <hr style="margin: 30px 0; border: 0; border-top: 1px solid #eee;">
        <div class='original-content'>
            <details>
                <summary style="cursor:pointer; font-weight:bold; color:#555;">🔻 영어 원문 요약 보기 (English Context)</summary>
                <blockquote style="font-size: 0.9em; color: #666; background: #f9f9f9; padding: 15px; border-left: 3px solid #ccc;">
                    {full_text[:1500]}... <br>
                    <a href="{source_url}" target="_blank">[Read Full Article]</a>
                </blockquote>
            </details>
        </div>
        """
        
        return final_html, new_title

    except Exception as e:
        print(f"[Regen Error] {e}")
        return current_html, None

# === Main Entry Point ===

def main():
    logs, errors = [], []
    wp_link, blog_link = "-", "-"
    
    # FORCE APPLY
    APPLY = True
    print("!!! AUTO POSTER STARTED (FORCE APPLY=TRUE) !!!")

    try:
        # 1. Setup
        category = os.getenv("CATEGORY", "auto")
        if category == "auto":
            wl = os.getenv("CRAWL_WHITELIST", "").split(",")
            if wl and wl[0]: category = wl[0].strip() # Simple rotation logic or pick first
        
        print(f"Target Category: {category}")
        
        from content.generators import build_post
        post = build_post(category, {}) or {}
        
        # 2. Deep Process
        html_raw = post.get("html", "")
        new_html, new_title = regenerate_content_full(html_raw, category)
        
        # Image
        img_url = find_best_image_stealth(html_raw, find_source_url_smart(html_raw, category), category)
        
        # 3. Update Post Object
        post["html"] = new_html
        if new_title: post["title"] = new_title
        post["hero_image_url"] = img_url

        # 4. Sanitize
        final_html = insert_adsense_between_sections(post["html"], interval=3)
        wp_html = replace_adsense_with_shortcode(strip_scripts(final_html))
        blog_html = strip_scripts(final_html)

        # 5. Publish
        # WordPress
        try:
            wp_site = os.getenv("WP_SITE_URL"); wp_user = os.getenv("WP_USERNAME")
            wp_app = os.getenv("WP_APP_PASSWORD")
            if wp_site and wp_user and wp_app:
                print("Publishing to WP...")
                res = wp_publish(wp_site, wp_user, wp_app, post["title"], wp_html, status="publish", hero_image_url=img_url)
                wp_link = res.get("link", "-")
                print(f"WP Success: {wp_link}")
        except Exception as e:
            print(f"WP Fail: {e}")
            errors.append(f"WP: {e}")

        # Blogger
        try:
            blog_id = os.getenv("BLOGGER_BLOG_ID")
            if blog_id:
                print("Publishing to Blogger...")
                res = blogger_publish(blog_id, post["title"], blog_html, is_draft=False, labels=[category])
                blog_link = res.get("url", "-")
                print(f"Blogger Success: {blog_link}")
        except Exception as e:
            print(f"Blogger Fail: {e}")
            errors.append(f"Blogger: {e}")

    except Exception:
        err = traceback.format_exc()
        print(err)
        errors.append(err)
    finally:
        # Notify
        ok = len(errors) == 0
        msg = [
            "✅ AutoPoster Success" if ok else "❌ AutoPoster Fail",
            f"Title: {post.get('title', '-')}",
            f"WP: {wp_link}",
            f"Blog: {blog_link}",
            "Errors: " + str(errors) if errors else "No Errors"
        ]
        try: notify_success(msg) if ok else notify_error(msg)
        except: pass
        sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
