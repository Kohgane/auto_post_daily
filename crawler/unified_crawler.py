from .base_crawler import BaseCrawler
import requests

class UnifiedCrawler(BaseCrawler):
    """
    Enhanced Unified Crawler with improved product filtering and link normalization.
    """
    def __init__(self, coupang_keys=None, min_content_length=300, allow_no_image=False):
        self.coupang_keys = coupang_keys
        self.min_content_length = min_content_length
        self.allow_no_image = allow_no_image

    def crawl_articles(self, url_list):
        """
        Article crawling with validation and link formatting.
        """
        articles = []
        for url in url_list:
            try:
                html = self.fetch_html(url)
                soup = self.parse_html(html)

                # Extract content
                title = soup.title.string.strip() if soup.title else "Untitled"
                content = " ".join(p.text.strip() for p in soup.find_all('p') if p.text.strip())
                image = soup.find('img')['src'] if soup.find('img') else None
                source = url

                # Validate content
                if len(content) < self.min_content_length:
                    print(f"Skipped: Content too short for URL {url}")
                    continue
                if not self.allow_no_image and not image:
                    print(f"Skipped: No image found for URL {url}")
                    continue

                # Add to articles list
                articles.append({
                    "title": title,
                    "content": content,
                    "image": self._normalize_image_url(image, source),
                    "source": source
                })

            except Exception as e:
                print(f"Failed to crawl article {url}: {e}")
        return articles

    def fetch_coupang_products(self, query):
        """
        Product fetching for Coupang with topic filtering.
        """
        headers = {"Authorization": f"Bearer {self.coupang_keys['access']}"}
        url = f"https://api.coupang.com/v2/providers/openapi/apis/api/v1/products?query={query}"
        response = requests.get(url, headers=headers).json()

        # Filter to include only relevant categories
        return [
            {
                "name": item["productName"],
                "price": item["productPrice"],
                "image": item["productImage"],
                "link": item["productUrl"]
            }
            for item in response.get("data", [])
            if "fashion" in item["productName"].lower()  # Filter for "fashion"
        ]

    def crawl(self, article_urls, product_query):
        return {
            "articles": self.crawl_articles(article_urls),
            "products": self.fetch_coupang_products(product_query)
        }

    def _normalize_image_url(self, image_url, base_url):
        """
        Normalize relative image URLs to absolute URLs.
        """
        if not image_url:
            return None
        if image_url.startswith("http"):
            return image_url
        from urllib.parse import urljoin
        return urljoin(base_url, image_url)
