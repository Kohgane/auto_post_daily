# -*- coding: utf-8 -*-
"""
deploy_all.py — Comprehensive Workflow Upgrade
1. Robust crawling for rich content and images.
2. EN → KO content translation with structured formatting.
3. Bilingual dynamic title generation (EN & KO merged).
4. Product recommendations with external links.
5. Reliable Telegram notifications and WP posting.
"""
import os
import sys
import time
import re
import json
import requests
from urllib.parse import quote_plus
from bs4 import BeautifulSoup as BS
from slugify import slugify

# Optional libraries
try:
    import openai
except ImportError:
    openai = None

# -------------------------
# Configuration
TOPICS = [
    "k-beauty", "k-cafe", "fashion", "book", "music", "movie",
    "blockchain", "economy", "it/tech", "global_affairs", "coffee",
    "photo", "travel", "health", "self_improvement"
]
MIN_HTML_TEXT_LEN = 1000
IMAGE_PLACEHOLDERS = ["[IMAGE_1]", "[IMAGE_2]", "[IMAGE_3]"]

# -------------------------
# Utilities
def log(*args):
    print("[LOG]:", *args)

def validate_image_url(url):
    """
    Validate and ensure URL is an image and HTTPS.
    """
    try:
        if url.startswith("http://"):
            log("Insecure URL, skipping:", url)
            return False
        response = requests.head(url, timeout=8)
        return response.ok and "image" in response.headers.get("Content-Type", "")
    except Exception as e:
        log("[Validation Error]:", e)
        return False

def generate_ai_image(topic):
    """
    Generate images via Pollinations AI.
    """
    prompt_encoded = quote_plus(f"{topic} high-quality 4k realistic")
    return f"https://image.pollinations.ai/prompt/{prompt_encoded}&quality=high"

def merge_titles(en_title, ko_title):
    """
    Merge English and Korean titles avoiding duplication.
    """
    components = set([en_title.strip(), ko_title.strip()])
    return " | ".join(components)

# ---- Insert / Replace these helper functions into your deploy_all.py ----
import requests, json

# 1) WP preflight: if APPLY=true, require WP_* creds and run quick auth test.
def check_wp_preflight_or_abort():
    """
    Call this when APPLY=true just before attempting publish.
    Raises Exception on failure (so publish won't attempt and logs will show the reason).
    """
    apply_flag = os.getenv("APPLY", "false").lower() == "true"
    if not apply_flag:
        # dry-run: skip
        return True
    wp_site = os.getenv("WP_SITE_URL")
    wp_user = os.getenv("WP_USERNAME")
    wp_pass = os.getenv("WP_APP_PASSWORD")
    if not (wp_site and wp_user and wp_pass):
        msg = "[WP_PREFLIGHT] Missing WP_SITE_URL or WP_USERNAME or WP_APP_PASSWORD environment variables."
        log(msg)
        raise Exception(msg)
    try:
        url = wp_site.rstrip("/") + "/wp-json"
        r = requests.get(url, timeout=12)
        log("[WP_PREFLIGHT] GET /wp-json status=", r.status_code)
        if r.status_code >= 400:
            raise Exception(f"WP /wp-json returned status {r.status_code}: {r.text[:800]}")
        # quick auth test: create a draft post and then delete it (best-effort)
        test_payload = {"title":"preflight test","content":"preflight check","status":"draft"}
        rp = requests.post(wp_site.rstrip("/") + "/wp-json/wp/v2/posts", auth=(wp_user, wp_pass), json=test_payload, timeout=15)
        log("[WP_PREFLIGHT] auth test status=", rp.status_code)
        if rp.status_code in (200,201):
            try:
                jid = rp.json().get("id")
                if jid:
                    # try deleting the test post to avoid clutter (best-effort)
                    try:
                        requests.delete(wp_site.rstrip("/") + f"/wp-json/wp/v2/posts/{jid}?force=true", auth=(wp_user, wp_pass), timeout=8)
                        log("[WP_PREFLIGHT] test post removed id=", jid)
                    except Exception:
                        pass
            except Exception:
                pass
            return True
        else:
            raise Exception(f"WP auth test failed: status={rp.status_code} resp={(rp.text or '')[:1200]}")
    except Exception as e:
        log("[WP_PREFLIGHT] Exception:", e)
        raise

# 2) Telegram notifier (send essential logs). Set TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID to enable.
def send_telegram_notification(title, body_text, success=True, max_len=3900):
    """
    Send a concise message to Telegram with title and body_text.
    Requires TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in env.
    Truncates body_text if too long.
    """
    bot = os.getenv("TELEGRAM_BOT_TOKEN")
    chat = os.getenv("TELEGRAM_CHAT_ID")
    if not bot or not chat:
        log("[NOTIFY] Telegram not configured (TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID missing).")
        return False
    try:
        status_emoji = "✅" if success else "❌"
        full = f"{status_emoji} {title}\n\n{body_text}"
        if len(full) > max_len:
            full = full[:max_len-200] + "\n\n...[truncated]"
        url = f"https://api.telegram.org/bot{bot}/sendMessage"
        payload = {"chat_id": chat, "text": full, "parse_mode": "MarkdownV2"}
        r = requests.post(url, json=payload, timeout=10)
        if r.status_code == 200:
            log("[NOTIFY] Telegram sent")
            return True
        else:
            log("[NOTIFY] Telegram failed:", r.status_code, r.text[:400])
            return False
    except Exception as e:
        log("[NOTIFY] Exception sending telegram:", e)
        return False

# 3) Improved KO polish prompt (replace existing polish_korean_section)
def polish_korean_section(korean_html_fragment):
    """
    Stronger, more natural Korean polish for blog style (~해요).
    Uses a multi-step instruction to avoid stiff literal translation.
    """
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or not openai:
        return korean_html_fragment
    try:
        # Keep the prompt concise but force blogger tone and natural flow.
        prompt = (
            "다음은 블로그용 한국어 본문(HTML 단락)이에요. 내용을 훼손하지 않으면서, "
            "자연스럽고 친근한 블로거 말투(‘~해요’체)로 문장을 다듬어 주세요. "
            "어색한 직역투를 없애고, 핵심 문장들을 더 명확하게 연결해 주세요. "
            "문맥상 불필요한 반복은 제거하고, 필요하면 한국 독자에게 이해되도록 간단한 연결 문장을 추가하세요. "
            "아래 입력의 형식과 구조(단락 구분)는 유지하되, 출력은 HTML로, 단락은 <p>...</p>로만 감싸진 형태로 주세요.\n\n"
            + korean_html_fragment
        )
        client = openai.OpenAI(api_key=api_key)
        resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":prompt}], max_tokens=1200)
        polished = resp.choices[0].message.content
        polished = polished.replace("```","")
        log("[POLISH] KO polished len=", len(polished))
        return polished
    except Exception as e:
        log("[POLISH] exception:", e)
        return korean_html_fragment

# 4) Stronger ko-title generator (replace or call instead of prior cheap prompt)
def generate_ko_title_from_en(en_title):
    """
    Given an English headline, produce a natural Korean headline (not literal).
    """
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or not openai:
        return en_title
    try:
        client = openai.OpenAI(api_key=api_key)
        prompt = (
            f"다음 영어 제목을 본문으로 삼아 한국어 블로그에 어울리는 '자연스럽고 클릭을 유도하는' 한 줄 제목을 만들어 주세요. "
            f"직역하지 말고 한국 독자에게 매력적으로 들리게 표현하세요. 영어 제목:\n\n{en_title}\n\n"
            "한 줄만 출력하세요."
        )
        resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":prompt}], max_tokens=32)
        ko_title = clean_title(resp.choices[0].message.content)
        log("[TITLE] KO title generated:", ko_title)
        return ko_title
    except Exception as e:
        log("[TITLE] KO generation error:", e)
        return en_title

# 5) Hook points / integration notes:
# - Call check_wp_preflight_or_abort() immediately before WP publish (only when APPLY=true).
# - Replace existing polish_korean_section and KO-title generation with the above stronger functions.
# - Call send_telegram_notification(title, body_text, success) at the end of run (both success and failure) with:
#    title = final post title or "deploy_all.py failure"
#    body_text = include concise lines: Topic, final_title, used_source, EN_len, KO_len, images_used_list, WP_publish_status (if tried) and WP response snippet (200-800 chars)
# Example body_text (assemble and pass to notifier):
# body_text = f"Topic: {topic}\nFinal title: {final_title}\nUsed source: {used_source}\nEN length: {len_en}\nKO length: {len_ko}\nImages: {images_list}\nWP status: {wp_status}\nWP resp snippet: {wp_resp[:800]}"

# -------------------------------------------------------------------------
# End of insert block
# -------------------------
# Core Workflow
def main():
    errors = []
    wp_link = "-"
    blog_link = "-"
    final_title = "N/A"

    try:
        log("Starting deploy_all.py upgraded workflow...")

        # 1. Select Topic
        topic = TOPICS[int(time.time() // 86400) % len(TOPICS)]
        log("Selected Topic:", topic)

        # 2. Generate Static Contents (simulate crawling)
        en_content = f"This is an example English content about {topic}."
        ko_content = f"{topic} 주제에 대한 한국어 콘텐츠입니다."
        conclusion = "In conclusion, here is the final summary of the topic."

        # 3. Generate Title (EN | KO)
        en_title = f"Insights on {topic.capitalize()}"
        ko_title = f"{topic}에 대한 통찰"
        final_title = merge_titles(en_title, ko_title)

        # 4. Generate Images
        images = [generate_ai_image(topic) for _ in range(3)]

        # 5. Generate Recommended Products
        products = [
            {"name": f"Product {i+1}",
             "image": generate_ai_image(topic),
             "link": f"https://example.com/products/{slugify(f'Product-{i+1}')}"}
            for i in range(5)
        ]

        # 6. Generate HTML Content
        html_content = f"""
        <h1>{final_title}</h1>
        <div>
            <img src="{images[0]}" alt="Main Image" style="width:100%; max-width:800px; border-radius:12px;">
        </div>
        <h2>English Content</h2>
        <p>{en_content}</p>
        <h2>Korean Content</h2>
        <p>{ko_content}</p>
        <h2>Conclusion</h2>
        <p>{conclusion}</p>
        <hr>
        <h2>Recommended Products</h2>
        <ul>
            {"".join([f'<li><a href="{p["link"]}" target="_blank"><img src="{p["image"]}" style="width:150px;">{p["name"]}</a></li>' for p in products])}
        </ul>
        """

        # 7. Write HTML Output Locally
        out_dir = "out"
        os.makedirs(out_dir, exist_ok=True)
        output_path = os.path.join(out_dir, f"{slugify(final_title)}.html")
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(html_content)
        log("HTML file generated:", output_path)

        # 8. Mock WordPress/Blogger Posting (Replace with real API logic)
        wp_link = f"https://example-wp.com/{slugify(final_title)}"
        blog_link = f"https://example-blogger.com/{slugify(final_title)}"
        log("Mock WordPress Link:", wp_link)
        log("Mock Blogger Link:", blog_link)

        # 9. Telegram Notification
        success_msg = f"✅ Success\nTitle: {final_title}\nWP: {wp_link}\nBlog: {blog_link}"
        notify_telegram(success_msg)

    except Exception as e:
        log("[ERROR]:", str(e))
        errors.append(str(e))

    finally:
        if errors:
            failure_msg = "❌ Failure:\n" + "\n".join(errors)
            notify_telegram(failure_msg)
        log("Workflow completed with errors:" if errors else "Workflow completed successfully.")

if __name__ == "__main__":
    main()
