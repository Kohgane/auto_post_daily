import requests

class UnifiedCrawler:
    """
    Unified Crawler for Articles, Products (e.g., Coupang, Amazon).
    """
    def __init__(self, whitelist=None, coupang_keys=None, amazon_keys=None):
        self.whitelist = whitelist or []
        self.coupang_keys = coupang_keys or {}
        self.amazon_keys = amazon_keys or {}

    def fetch_articles(self, url):
        """
        Fetch article data (title, content, image) from a given URL.
        """
        response = requests.get(url, headers={"User-Agent": "Mozilla/5.0"})
        response.raise_for_status()
        data = response.json()  # Assuming JSON API, modify for BeautifulSoup if HTML.

        return {
            "title": data.get("title"),
            "content": data.get("content"),
            "image": data.get("image"),
            "source": url,
        }

    def fetch_products_coupang(self, query):
        """
        Fetch Coupang products using API.
        """
        headers = {
            "Authorization": f"Bearer {self.coupang_keys.get('access')}"
        }
        url = f"https://api.coupang.com/v2/providers/openapi/apis/api/v1/products?query={query}"
        response = requests.get(url, headers=headers).json()
        
        return [
            {
                "name": product["productName"],
                "price": product["productPrice"],
                "image": product["productImage"],
                "link": product["productUrl"],
            }
            for product in response.get("data", [])
        ]

# Usage:
# crawler = UnifiedCrawler(
#     whitelist=["https://example-news.com"],
#     coupang_keys={"access": "your-coupang-key"}
# )
# articles = crawler.fetch_articles("https://example-news.com/latest")
# print(articles)
