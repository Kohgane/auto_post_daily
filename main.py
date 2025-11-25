import os
from dotenv import load_dotenv
from crawler.article_crawler import ArticleCrawler
from crawler.product_crawler import ProductCrawler
from content_builder import ContentBuilder
from utils import send_notification

load_dotenv()

def main():
    # Load configurations
    whitelist = os.getenv("CRAWL_WHITELIST").split(",")
    coupang_keys = {
        "access": os.getenv("COUPANG_ACCESS_KEY"),
        "secret": os.getenv("COUPANG_SECRET_KEY")
    }

    # Fetch Articles
    article_crawler = ArticleCrawler()
    articles = [article_crawler.fetch_article(url) for url in whitelist]

    # Fetch Products
    product_crawler = ProductCrawler(coupang_keys=coupang_keys, amazon_keys={})
    products = product_crawler.fetch_combined_products(keyword="laptops")

    # Build Content
    builder = ContentBuilder(template_path="templates/post_template.html")
    post_content = builder.build({
        "title": articles[0]["title"],
        "content": articles[0]["content"],
        "products": products
    })

    # Notify (Optional)
    try:
        send_notification(method="slack", webhook=os.getenv("SLACK_WEBHOOK_URL"), message="Post created!")
    except Exception as e:
        print(f"Failed to send notification: {str(e)}")

if __name__ == "__main__":
    main()
