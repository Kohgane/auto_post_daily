import os
from dotenv import load_dotenv
from crawler.unified_crawler import UnifiedCrawler
from posts.build_post import PostBuilder
from utils.notification import Notifier
from utils.title_generator import generate_summary_title

load_dotenv()

def main():
    # Load configurations
    article_urls = os.getenv("CRAWL_URLS").split(",")
    coupang_keys = {
        "access": os.getenv("COUPANG_ACCESS_KEY"),
        "secret": os.getenv("COUPANG_SECRET_KEY")
    }
    slack_webhook = os.getenv("SLACK_WEBHOOK_URL")
    telegram_bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
    telegram_chat_id = os.getenv("TELEGRAM_CHAT_ID")

    # Crawl data
    crawler = UnifiedCrawler(coupang_keys=coupang_keys)
    data = crawler.crawl(article_urls, product_query="fashion")

    if not data["articles"]:
        Notifier.send_slack(slack_webhook, "No articles crawled!")
        return

    # Generate dynamic title with English and Korean
    generated_title = generate_summary_title(
        [article["title"] for article in data["articles"]],
        language="en-ko"
    )

    # Generate post content
    builder = PostBuilder(template_path="templates/post_template.html")
    post_content = builder.build({
        "title": generated_title,
        "content": data["articles"][0]["content"],
        "image": data["articles"][0].get("image", "https://placekitten.com/200/300"),  # Updated to use alternate placeholder
        "articles": data["articles"],
        "products": data["products"]
    })

    # Send notifications
    try:
        Notifier.send_slack(slack_webhook, f"Post generated: {generated_title}")
        Notifier.send_telegram(telegram_bot_token, telegram_chat_id, f"A new post is ready: {generated_title}")
    except Exception as e:
        print(f"Notification failed: {e}")

if __name__ == "__main__":
    main()
