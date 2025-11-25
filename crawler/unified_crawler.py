from .base_crawler import BaseCrawler
import requests

class UnifiedCrawler(BaseCrawler):
    """
    Unified crawler for articles and products.
    """
    def __init__(self, coupang_keys=None):
        self.coupang_keys = coupang_keys

    def crawl_articles(self, url_list):
        """
        Crawl multiple articles from a list of URLs.
        """
        articles = []
        for url in url_list:
            try:
                html = self.fetch_html(url)
                soup = self.parse_html(html)
                articles.append({
                    "title": soup.title.string.strip() if soup.title else "Untitled",
                    "content": " ".join(p.text.strip() for p in soup.find_all('p')),
                    "image": soup.find('img')['src'] if soup.find('img') else "",
                    "url": url,
                })
            except Exception as e:
                print(f"Failed to crawl article {url}: {e}")
        return articles

    def fetch_coupang_products(self, query):
        """
        Fetch product information from Coupang API.
        """
        headers = {"Authorization": f"Bearer {self.coupang_keys['access']}"}
        url = f"https://api.coupang.com/v2/providers/openapi/apis/api/v1/products?query={query}"
        response = requests.get(url, headers=headers).json()
        
        return [
            {
                "name": item["productName"],
                "price": item["productPrice"],
                "image": item["productImage"],
                "link": item["productUrl"]
            } for item in response.get("data", [])
        ]

    def crawl(self, article_urls, product_query):
        return {
            "articles": self.crawl_articles(article_urls),
            "products": self.fetch_coupang_products(product_query)
        }
