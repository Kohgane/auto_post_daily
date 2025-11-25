import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin

class ArticleCrawler:
    def __init__(self, whitelist, min_chars=800, require_image=True):
        self.whitelist = whitelist
        self.min_chars = min_chars
        self.require_image = require_image

    def fetch_article(self, url):
        # 요청 및 크롤링 작업
        response = requests.get(url, headers={"User-Agent": "Mozilla/5.0"})
        if response.status_code != 200:
            raise Exception(f"Failed to fetch article: {url}")

        soup = BeautifulSoup(response.text, 'html.parser')

        # 제목 추출
        title = soup.find('title').text

        # 본문 추출 (여기서는 p 태그 기준으로 크롤링)
        paragraphs = soup.find_all('p')
        content = " ".join([p.text for p in paragraphs if len(p.text) > 20])  # 20자 이상

        # 필터링 (최소 글자 수 / 이미지 필수 유무 확인)
        if len(content) < self.min_chars:
            raise Exception(f"Content too short: {url}")

        # 이미지 확인
        image = soup.find('img')['src'] if soup.find('img') else None
        if self.require_image and not image:
            raise Exception(f"No image found in article: {url}")

        # 전체 데이터 반환
        return {
            "title": title,
            "content": content,
            "image": urljoin(url, image) if image else None,
            "url": url
        }

    def crawl_whitelist(self):
        articles = []
        for base_url in self.whitelist:
            try:
                article = self.fetch_article(base_url)
                articles.append(article)
            except Exception as e:
                print(f"Error crawling {base_url}: {str(e)}")
        return articles
