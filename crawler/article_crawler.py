from .core_crawler import BaseCrawler

class ArticleCrawler(BaseCrawler):
    """
    Article crawler for parsing blog content or news articles from a whitelist.
    """
    def fetch_article(self, url):
        """
        Fetch and parse an article from a URL.
        """
        html = self.fetch_html(url)
        soup = self.parse_html(html)

        title = soup.title.string.strip() if soup.title else "Untitled"
        content = " ".join(p.text.strip() for p in soup.find_all('p') if p.text.strip())
        image = soup.find('img')['src'] if soup.find('img') else None

        return {
            "title": title,
            "content": content,
            "image": image or "",
            "url": url  # Track the article source URL.
        }
