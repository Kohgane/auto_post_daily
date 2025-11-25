import requests
from bs4 import BeautifulSoup

class BaseCrawler:
    """
    Base class for all crawlers, providing common methods.
    """
    def fetch_html(self, url):
        """
        Generic HTTP GET request to fetch HTML content.
        """
        response = requests.get(url, headers={"User-Agent": "Mozilla/5.0"})
        response.raise_for_status()
        return response.text

    def parse_html(self, html):
        """
        Parse HTML content into a BeautifulSoup object.
        """
        return BeautifulSoup(html, 'html.parser')
