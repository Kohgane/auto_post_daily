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
    return None

def find_best_image_robust(html_raw, source_url, category):
    """이미지 찾기 최종 보스: 스텔스 크롤링 실패 시 AI 이미지 생성"""
    # 1. Try Stealth Scrape (Real Image)
    real_img = find_best_image_stealth(html_raw, source_url, category)
    if real_img and "pollinations" not in real_img:
        return real_img
    
    # 2. Fallback to AI Image (Always succeed)
    keywords = category.split('.')[0] if category else "technology"
    # Randomize style to avoid boredom
    style = random.choice(["cinematic", "futuristic", "minimalist", "cyberpunk"])
    return f"https://image.pollinations.ai/prompt/{keywords}%20{style}%20high%20quality%204k"

# === 3. Content Regeneration (V2.5) ===

def regenerate_content_v2(current_html, category):
    """
    V2.5: 영어 원문(노출) + 한글 심층 분석(숨김/클릭) + 제품 추천 + 풍성한 내용
    """
    source_url = find_source_url_smart(current_html, category)
    full_text = ""
    
    # Deep Crawl
    if source_url and trafilatura:
        try:
            downloaded = trafilatura.fetch_url(source_url)
            if downloaded:
                full_text = trafilatura.extract(downloaded, include_comments=False, include_tables=True)
        except: pass
    
    if not full_text:
        full_text = BS(current_html, "html.parser").get_text()

    # LLM Generation
    api_key = os.getenv("OPENAI_API_KEY")
    if not openai or not api_key: return current_html, "No API Key"

    try:
        client = openai.OpenAI(api_key=api_key)
        
        # Prompt: Massive Content + Product Recommendations
        prompt = f"""
        You are an expert tech editor.
        Task: Create a comprehensive blog post based on the source text.
        
        **Section 1: English Summary (Visible)**
        - Summarize the key points in English (3-4 paragraphs).
        
        **Section 2: Korean Deep Dive (Hidden Details)**
        - Translate and expand the content into Korean.
        - MUST be very detailed (min 3000 characters).
        - Structure:
            1. **심층 분석 (Deep Analysis):** Explain the technology/event in depth.
            2. **장단점 및 비평 (Pros/Cons):** Critical view.
            3. **관련 제품 추천 (Recommendations):** Suggest 5-6 related product categories or items (generic names) that readers might buy. Format as a list.
            4. **결론 (Conclusion).**
            
        **Source:**
        {full_text[:8000]}
        """
        
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=3500
        )
        content = response.choices[0].message.content
        
        # Title Generation
        title_resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": f"Create a natural, engaging Korean blog title for this topic (No quotes, No markdown): {full_text[:500]}"}]
        )
        new_title = clean_title(title_resp.choices[0].message.content)

        # HTML Output Formatting
        html_prompt = f"""
        Rewrite the above content into HTML format.
        
        Structure:
        <div class='english-summary' style="margin-bottom: 30px;">
           (English Summary Here)
        </div>
        
        <details> 
           <summary style="cursor:pointer; font-size:1.2em; font-weight:bold; color:#0073aa; margin: 20px 0; padding: 10px; background: #f0f0f0; border-radius: 5px;">
               👉 한국어 심층 분석 및 추천 제품 보기 (클릭하여 펼치기)
           </summary>
           <div class='korean-deep-dive' style="margin-top: 15px; padding: 10px; border-left: 3px solid #0073aa;">
               (Korean Content Here - Min 3000 chars)
               (Include 5-6 Product Recommendations List)
           </div>
        </details>
        
        <div class='source-link' style="margin-top:30px; font-size:0.9em; color:#888; border-top: 1px solid #eee; padding-top: 10px;">
           Source: <a href="{source_url}" target="_blank">{source_url}</a>
        </div>
        """
        
        # Chained call
        html_resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "user", "content": prompt},
                {"role": "assistant", "content": content},
                {"role": "user", "content": html_prompt}
            ]
        )
        final_html = html_resp.choices[0].message.content.replace("```html", "").replace("```", "")

        return final_html, new_title

    except Exception as e:
        print(f"[Regen Error] {e}")
        return current_html, None

def _text_len(html):
    try:
        return len(BS(html or "", "html.parser").get_text(" ", strip=True))
    except Exception:
        return 0

# === Main Entry Point ===

def main():
    errors, logs = [], []
    wp_link, blogger_link = "-", "-"
    
    # FORCE APPLY
    APPLY = True
    print("!!! AUTO POSTER STARTED (FORCE APPLY=TRUE) !!!")

    try:
        # 1. Setup
        category = os.getenv("CATEGORY", "auto")
        if category == "auto":
            wl = os.getenv("CRAWL_WHITELIST", "").split(",")
            if wl and wl[0]: category = wl[0].strip()
        
        print(f"Target Category: {category}")
        
        from content.generators import build_post
        post = build_post(category, {}) or {}
        
        # 2. Deep Process (Name Mismatch Fix)
        html_raw = post.get("html", "")
        # CORRECTED FUNCTION CALL
        new_html, new_title = regenerate_content_v2(html_raw, category)
        
        # Image
        source_url = find_source_url_smart(html_raw, category)
        img_url = find_best_image_robust(html_raw, source_url, category)
        
        # 3. Update Post Object
        # Make image clickable (Cursor pointer, Open original link)
        if img_url:
            link_target = source_url if source_url else "#"
            hero_html = f"""
            <a href="{link_target}" target="_blank" style="cursor:pointer; display:block;">
                <img src="{img_url}" style="width:100%; max-width:800px; border-radius:10px;" alt="Hero Image">
            </a>
            """
            post["html"] = hero_html + new_html
        else:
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
