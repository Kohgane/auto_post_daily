import os
from dotenv import load_dotenv
from crawler.unified_crawler import UnifiedCrawler
from posts.build_post import PostBuilder
from utils.notification import Notifier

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
    data = crawler.crawl(article_urls, product_query="fashion shoes")
    
    # Validate crawled data
    if not data["articles"]:
        Notifier.send_slack(slack_webhook, "No articles crawled!")
        return

    # Update content to reflect current year dynamically
    data["articles"][0]["title"] = data["articles"][0]["title"].replace("2023", "2025")

    # Generate post content
    builder = PostBuilder(template_path="templates/post_template.html")
    post_content = builder.build({
        "title": data["articles"][0]["title"],
        "content": data["articles"][0]["content"],
        "image": data["articles"][0].get("image", "https://via.placeholder.com/150"),
        "articles": data["articles"],
        "products": data["products"]
    })

    # Send notifications
    try:
        Notifier.send_slack(slack_webhook, f"Post successfully generated: {data['articles'][0]['title']}")
        Notifier.send_telegram(telegram_bot_token, telegram_chat_id, f"New post available: {data['articles'][0]['title']}")
    except Exception as e:
        print(f"Notification failed: {e}")

if __name__ == "__main__":
    main()
