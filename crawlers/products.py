import requests

class ProductCrawler:
    """
    Crawler for fetching product data from APIs like Coupang or Amazon.
    """
    def __init__(self, coupang_keys, amazon_keys):
        self.coupang_access_key = coupang_keys["access"]
        self.coupang_secret_key = coupang_keys["secret"]
        self.amazon_keys = amazon_keys

    def fetch_coupang(self, keyword):
        """
        Fetch product data from Coupang API.
        """
        url = f"https://api.coupang.com/v2/providers/openapi/apis/api/v1/products?query={keyword}"
        headers = {"Authorization": f"Bearer {self.coupang_access_key}"}
        response = requests.get(url, headers=headers).json()

        return [
            {
                "name": product["productName"],
                "price": product["productPrice"],
                "image": product["productImage"],
                "link": product["productUrl"],
            }
            for product in response.get("data", [])[:6]
        ]

    def fetch_amazon(self, keyword):
        """
        Fetch data from Amazon (stub for demonstration).
        """
        # Amazon API 연동 로직 추가 예정
        return []

    def get_products(self, keyword):
        """
        Aggregate product data from Coupang and Amazon.
        """
        coupang_data = self.fetch_coupang(keyword)
        amazon_data = self.fetch_amazon(keyword)
        return {"coupang": coupang_data, "amazon": amazon_data}
