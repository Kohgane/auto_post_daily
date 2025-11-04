# crawlers/theverge.py
from bs4 import BeautifulSoup
from utils.html import fetch, extract_readable, collect_images

def parse_article(url):
    html = fetch(url)
    soup = BeautifulSoup(html, "lxml")

    title = soup.select_one("h1.c-page-title, h1.c-entry__title")
    title = title.get_text(strip=True) if title else "Untitled"

    body = soup.select_one("div.c-entry-content, div.c-entry__content")
    text = ""
    images = []
    if body:
        text = body.get_text(separator="\n", strip=True)
        images = collect_images(body)
    else:
        text = extract_readable(html)

    # 메타/출처
    author = soup.select_one("span.c-byline__author-name")
    author = author.get_text(strip=True) if author else None

    return {
        "title": title,
        "author": author,
        "text": text,
        "images": images,
        "source_url": url,
        "source_name": "The Verge"
    }

def discover_list(page_url, max_items=20):
    html = fetch(page_url)
    soup = BeautifulSoup(html, "lxml")
    links = []
    for a in soup.select("a.c-entry-box--compact__title, h2 a"):
        href = a.get("href")
        if href and "theverge.com" in href:
            links.append(href)
        if len(links) >= max_items:
            break
    return list(dict.fromkeys(links))
