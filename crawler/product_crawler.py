import requests

class ProductCrawler:
    def __init__(self, coupang_keys, amazon_keys):
        self.coupang_keys = coupang_keys
        self.amazon_keys = amazon_keys

    def fetch_coupang_products(self, keyword):
        """
        Fetch products from Coupang API.
        """
        headers = {
            "Authorization": f"Bearer {self.coupang_keys['access']}"
        }
        url = f"https://api.coupang.com/v2/providers/openapi/apis/api/v1/products?query={keyword}"
        response = requests.get(url, headers=headers).json()
        
        return [
            {
                "name": product["productName"],
                "price": product["productPrice"],
                "image": product["productImage"],
                "link": product["productUrl"]
            } for product in response.get("data", [])
        ]

    def fetch_combined_products(self, keyword):
        """
        Combine products from Coupang and Amazon.
        """
        coupang_products = self.fetch_coupang_products(keyword)
        # Amazon integration can be added here
        return {"coupang": coupang_products, "amazon": []}
