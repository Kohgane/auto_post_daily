# -*- coding: utf-8 -*-
import os, sys, traceback, re, random
from bs4 import BeautifulSoup as BS
from utils.html_sanitize import strip_scripts, replace_adsense_with_shortcode, insert_adsense_between_sections, text_len
from utils.notifier import notify_success, notify_error
from publishers.wordpress_rest import publish as wp_publish
from publishers.wordpress_xmlrpc import publish as wp_xmlrpc_publish
from publishers.blogger_v3 import publish as blogger_publish

# === [Deep Fix] OpenAI Import Safety ===
try:
    import openai
except ImportError:
    openai = None
    print("[WARN] 'openai' module not found. LLM features will be disabled.")

# === [Deep Fix 1] LLM Title Generator ===
def generate_better_title(current_title, body_text):
    """제목이 도메인 형식이거나 부실하면 LLM을 통해 재생성"""
    is_bad_title = re.search(r'\.com|\.net|http|www', current_title, re.I) or len(current_title) < 5
    
    if not is_bad_title:
        return current_title

    api_key = os.getenv("OPENAI_API_KEY")
    if not openai or not api_key:
        # Fallback: Extract first meaningful text
        soup = BS(body_text, "html.parser")
        text = soup.get_text(" ", strip=True)[:100]
        return f"오늘의 이슈: {text[:30]}..."

    try:
        client = openai.OpenAI(api_key=api_key)
        prompt = f"""
        아래 내용을 바탕으로 블로그 포스팅용 한국어 제목을 1개만 작성해줘.
        조건:
        1. 클릭하고 싶게 자극적이거나(어그로) 유익해 보이게.
        2. 도메인 이름(arstechnica 등)은 절대 쓰지 마.
        3. 30자 이내.
        
        내용:
        {BS(body_text, "html.parser").get_text()[:500]}
        """
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=100
        )
        new_title = response.choices[0].message.content.strip().replace('"', '')
        print(f"[Title Fix] Changed '{current_title}' -> '{new_title}'")
        return new_title
    except Exception as e:
        print(f"[Title Fix Error] {e}")
        return "오늘의 글로벌 테크/경제 주요 뉴스"

# === [Deep Fix 2] Content Enricher ===
def enrich_content_hard(body_html):
    """본문이 짧으면 강제로 심층 분석 섹션을 추가"""
    soup = BS(body_html, "html.parser")
    text_len = len(soup.get_text())
    
    if text_len > 1500:
        return body_html

    print("[Content Fix] Content is too short. Generating deep analysis...")
    
    api_key = os.getenv("OPENAI_API_KEY")
    if not openai or not api_key:
        return body_html + "<p>추가적인 정보는 원문을 참고해주세요.</p>"

    try:
        client = openai.OpenAI(api_key=api_key)
        prompt = f"""
        아래 글은 뉴스 요약본이야. 이 내용에 대해 다음 3가지 섹션을 추가로 작성해서 HTML(h2, p 태그 사용)로 줘.
        반드시 한국어로 작성해.
        
        1. 💡 심층 분석 (배경 설명)
        2. ⚖️ 장단점 및 비판
        3. 🔮 향후 전망
        
        본문:
        {soup.get_text()[:1000]}
        """
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=1200
        )
        added_html = response.choices[0].message.content.strip()
        return body_html + "<hr>" + added_html
    except Exception as e:
        print(f"[Content Fix Error] {e}")
        return body_html

# === [Deep Fix 3] Image Fixer ===
def fix_hero_image(img_url, category):
    """이미지가 없거나 placeholder라면 Unsplash 등에서 대체"""
    if not img_url or "placeholder" in img_url or "No+Image" in img_url:
        keywords = {
            "tech": "technology", "economy": "finance", "crypto": "bitcoin",
            "travel": "travel", "fashion": "fashion", "food": "food"
        }.get(category, "news")
        # Use a reliable placeholder service or unsplash source if available
        return f"https://image.pollinations.ai/prompt/{keywords}%20realistic%204k"
    return img_url

def _text_len(html):
    try:
        return len(BS(html or "", "html.parser").get_text(" ", strip=True))
    except Exception:
        return 0

def main():
    errors, logs = [], []
    wp_link, blogger_link = "-", "-"
    wp_len, blog_len = 0, 0
    category = os.getenv("CATEGORY","auto").strip()
    APPLY = os.getenv("APPLY","false").lower() == "true"

    try:
        logs.append(f"[RUN] APPLY={APPLY} CATEGORY={category}")
        if category == "auto":
            rot = [c.strip() for c in os.getenv("CRAWL_WHITELIST","").split(",") if c.strip()]
            if rot:
                from datetime import datetime
                category = rot[datetime.now().weekday() % len(rot)]
                logs.append(f"[DBG] auto-rotated category => {category}")

        from content.generators import build_post
        post = build_post(category, {}) or {}

        # --- [Deep Fix Application] ---
        html_raw = post.get("html") or ""
        current_title = post.get("title", "-")
        current_hero = post.get("hero_image_url")

        # 1. Title Fix
        post["title"] = generate_better_title(current_title, html_raw)
        
        # 2. Content Fix
        html_raw = enrich_content_hard(html_raw)
        post["html"] = html_raw
        
        # 3. Image Fix
        post["hero_image_url"] = fix_hero_image(current_hero, category)
        # ------------------------------

        # Insert adsense between sections, then replace existing adsense tags
        html_with_ads = insert_adsense_between_sections(html_raw, interval=3)
        html_out_wp = replace_adsense_with_shortcode(strip_scripts(html_with_ads))
        html_out_blogger = strip_scripts(html_with_ads)

        min_len = int(os.getenv("CRAWL_MIN_CHARS","800"))
        wp_len = text_len(html_out_wp); blog_len = text_len(html_out_blogger)
        logs.append(f"[LenGuard] wp={wp_len} / blogger={blog_len} (min={min_len})")

        # Meta logs
        meta = post.get("meta") or {}
        if meta:
            logs.append(f"[HERO] {post['hero_image_url']}")
            logs.append(f"[SUMMARY_EN_LEN] {meta.get('SUMMARY_EN_LEN')}")
            logs.append(f"[SUMMARY_KR_LEN] {meta.get('SUMMARY_KR_LEN')}")
            logs.append(f"[SECTIONS_TOTAL_LEN] {meta.get('SECTIONS_TOTAL_LEN')}")

        if not APPLY:
            logs.append("[DBG] APPLY=false → publish skipped")
        else:
            # WordPress
            try:
                wp_site = os.getenv("WP_SITE_URL"); wp_user = os.getenv("WP_USERNAME")
                wp_app = os.getenv("WP_APP_PASSWORD"); wp_xmlrpc = os.getenv("WP_XMLRPC_URL") or os.getenv("WP_XMLRPC_ENDPOINT")
                wp_pass = os.getenv("WP_PASSWORD"); wp_status = os.getenv("WP_POST_STATUS","publish").strip().lower()
                if wp_site and wp_user and wp_app:
                    res_wp = wp_publish(wp_site, wp_user, wp_app, post.get("title","-"), html_out_wp, status=wp_status, hero_image_url=post.get("hero_image_url"))
                    wp_link = (res_wp or {}).get("link") or "-"
                    logs.append(f"[WP] Posted via REST (status={wp_status}): {wp_link}")
                elif wp_xmlrpc and wp_user and wp_pass:
                    res_rpc = wp_xmlrpc_publish(wp_xmlrpc, wp_user, wp_pass, post.get("title","-"), html_out_wp)
                    wp_link = getattr(res_rpc, "link", "-")
                    logs.append("[WP] Posted via XML-RPC")
                else:
                    errors.append("WP env missing")
            except Exception as e:
                logs.append(f"[WP ERROR] {e}"); errors.append(str(e))

            # Blogger
            try:
                blog_id = os.getenv("BLOGGER_BLOG_ID")
                blogger_publish_flag = os.getenv("BLOGGER_PUBLISH","true").lower()=="true"
                blogger_draft = os.getenv("BLOGGER_DRAFT","false").lower()=="true"
                if blog_id and blogger_publish_flag:
                    res_b = blogger_publish(blog_id, post.get("title","-"), html_out_blogger, is_draft=blogger_draft, labels=[category] if category else None)
                    blogger_link = (res_b or {}).get("url") or (res_b or {}).get("selfLink") or "-"
                    logs.append(f"[Blogger] Posted (draft={blogger_draft}): {blogger_link}")
                else:
                    errors.append("Blogger disabled or BLOGGER_BLOG_ID missing")
            except Exception as e:
                logs.append(f"[Blogger ERROR] {e}"); errors.append(str(e))

    except Exception:
        logs.append(f"TOPLEVEL:\n{traceback.format_exc()}")
        errors.append("TOPLEVEL:\n" + traceback.format_exc())
    finally:
        ok = (len(errors) == 0)
        header = "✅ AutoPoster Success" if ok else "❌ AutoPoster FAILED"
        lines = [
            header,
            f"Category: {category}",
            f"Title: {post.get('title','-') if isinstance(post,dict) else '-'}",
            f"WP (status={os.getenv('WP_POST_STATUS','publish')}): {wp_link}",
            f"Blogger (draft={os.getenv('BLOGGER_DRAFT','false')}): {blogger_link}",
            f"[Len] WP={wp_len} / Blogger={blog_len}",
            "ConsoleLog:",
            *logs[-50:]
        ]
        if errors:
            lines.append("Errors:"); lines += [f" - {e}" for e in errors]
        try:
            notify_success(lines) if ok else notify_error(lines)
        except Exception as ne:
            print("[Notify] ERROR", ne, file=sys.stderr)
        sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
