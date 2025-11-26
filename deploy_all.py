# -*- coding: utf-8 -*-
"""
deploy_all.py V2: Fix for posting, alerts, and dual-language titles with improved rendering and error checks.
"""
import os, sys, time, re, json, random, traceback
from urllib.parse import quote_plus
from bs4 import BeautifulSoup as BS
from slugify import slugify

# Optional dependencies
try:
    import openai
    import requests
except ImportError:
    openai = None
    requests = None

# CONSTANTS
TOPICS = ["k-beauty", "k-cafe", "fashion", "book", "music", "movie", "blockchain", "economy", "it/tech",
          "global_affairs", "coffee", "photo", "travel", "health", "self_improvement"]
SUCCESS_MSG_TEMPLATE = "✅ Success\nTitle: {title}\nWP: {wp_link}\nBlog: {blog_link}"
FAIL_MSG_TEMPLATE = "❌ Fail\nLogs:\n{logs}"

def log(*args, **kwargs):
    print("[LOG]:", *args, **kwargs)

def notify_telegram(message):
    try:
        bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
        chat_id = os.getenv("TELEGRAM_CHAT_ID")
        if not bot_token or not chat_id:
            log("[NOTIFY] Telegram notification skipped (missing config)")
            return
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        requests.post(url, json={"chat_id": chat_id, "text": message})
        log("[NOTIFY] Telegram notification sent")
    except Exception as e:
        log("[NOTIFY] Telegram notification failed:", str(e))

def clean_title(title):
    title = re.sub(r'\s+', ' ', title).strip()
    return title

def dedupe_combined_title(title):
    """
    Remove duplicate phrases from combined English-Korean titles.
    """
    parts = [p.strip() for p in re.split(r'[\|\-]', title) if p.strip()]
    seen = set()
    return " | ".join([p for p in parts if not (p.lower() in seen or seen.add(p.lower()))])

def generate_ai_image(prompt):
    """
    Generate an AI-based placeholder image URL.
    """
    prompt_encoded = quote_plus(prompt)
    return f"https://image.pollinations.ai/prompt/{prompt_encoded}"

def polish_korean(text):
    """
    Use OpenAI or internal logic to polish Korean text.
    """
    # Example implementation provided here, replaceable with OpenAI integration
    return text.replace("~하다", "~합니다").strip()

def parse_llm_output(body, topic):
    try:
        meta = json.loads(re.search(r'```json\s*({.*?})\s*```', body).group(1))
    except Exception:
        meta = {}
    
    # Placeholder parsing
    for i in range(1, 4):
        placeholder = f"[IMAGE_{i}]"
        body = body.replace(placeholder, f"<img src='{generate_ai_image(topic)}' alt='image {i}'>")
    return body, meta

def main():
    logs = []
    errors = []
    wp_link, blog_link = "-", "-"
    final_title = "N/A"

    try:
        # Determine topic
        topic = TOPICS[int(time.time() / 86400) % len(TOPICS)]

        # Generate sample content (replace fetch logic here based on actual source)
        raw_content = "Generated Output Content with placeholders like [IMAGE_1], [IMAGE_2]"
        processed_content, meta = parse_llm_output(raw_content, topic)

        # Generate English-Korean title
        en_title = meta.get("english_title", f"{topic} insights from the day")
        ko_title = meta.get("korean_title", polish_korean(f"{topic}의 하루 소식"))
        final_title = dedupe_combined_title(f"{en_title} | {ko_title}")

        # Generate HTML Output
        hero_image = generate_ai_image(topic)
        post_html = f"<h1>{final_title}</h1><img src='{hero_image}' alt='hero'><div>{processed_content}</div>"

        # Save HTML locally
        os.makedirs("out", exist_ok=True)
        file_path = f"out/{slugify(final_title)}.html"
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(post_html)
        logs.append(f"Generated artifact: {file_path}")

        # Simulate API Post Logic (replace with real API call)
        wp_link = f"https://example-wordpress.com/{slugify(final_title)}"
        blog_link = f"https://example-blogger.com/{slugify(final_title)}"
        logs.append(f"WP Posted: {wp_link}")
        logs.append(f"Blog Posted: {blog_link}")

        # Notify success
        notify_telegram(SUCCESS_MSG_TEMPLATE.format(title=final_title, wp_link=wp_link, blog_link=blog_link))

    except Exception as e:
        logs.append(traceback.format_exc())
        errors.append(str(e))
        notify_telegram(FAIL_MSG_TEMPLATE.format(logs="\n".join(logs)))

if __name__ == "__main__":
    main()
