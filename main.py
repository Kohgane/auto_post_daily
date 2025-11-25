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
    data = crawler.crawl(article_urls, product_query="best laptops")

    # Generate post content
    builder = PostBuilder(template_path="templates/post_template.html")
    post_content = builder.build({
        "title": "Daily Post",
        "content": data["articles"][0]["content"],
        "articles": data["articles"],
        "products": data["products"]
    })

    # Notify success
    try:
        Notifier.send_slack(slack_webhook, "New post created successfully!")
        Notifier.send_telegram(telegram_bot_token, telegram_chat_id, "New post available.")
    except Exception as e:
        print(f"Notification failed: {e}")

if __name__ == "__main__":
    main()
