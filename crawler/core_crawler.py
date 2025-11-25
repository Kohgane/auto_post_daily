import requests
from bs4 import BeautifulSoup

class BaseCrawler:
    """
    Core base class for crawlers. Defines common methods for HTTP requests.
    """
    def fetch_html(self, url):
        """
        Fetch HTML content from a URL.
        """
        response = requests.get(url, headers={"User-Agent": "Mozilla/5.0"})
        response.raise_for_status()  # Raise HTTP errors if any
        return response.text

    def parse_html(self, html):
        """
        Parse HTML content and return BeautifulSoup object.
        """
        return BeautifulSoup(html, 'html.parser')
