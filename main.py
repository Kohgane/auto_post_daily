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

    if not data["articles"]:
        Notifier.send_slack(slack_webhook, "No articles crawled!")
        return

    # Generate post content
    builder = PostBuilder(template_path="templates/post_template.html")
    post_content = builder.build({
        "title": data["articles"][0]["title"],
        "content": data["articles"][0]["content"],
        "articles": data["articles"],
        "products": data["products"]
    })

    # Send notifications
    Notifier.send_slack(slack_webhook, "Post successfully generated!")
    Notifier.send_telegram(telegram_bot_token, telegram_chat_id, "A new post is live!")

if __name__ == "__main__":
    main()
