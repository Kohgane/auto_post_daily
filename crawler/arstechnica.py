# crawlers/arstechnica.py
from bs4 import BeautifulSoup
from utils.html import fetch, extract_readable, collect_images

def parse_article(url):
    html = fetch(url)
    soup = BeautifulSoup(html, "lxml")

    title = soup.select_one("h1.article-title, h1")
    title = title.get_text(strip=True) if title else "Untitled"

    body = soup.select_one("div[itemprop='articleBody'], article")
    text = ""
    images = []
    if body:
        text = body.get_text(separator="\n", strip=True)
        images = collect_images(body)
    else:
        text = extract_readable(html)

    author = soup.select_one(".byline .author a, .byline .author")
    author = author.get_text(strip=True) if author else None

    return {
        "title": title,
        "author": author,
        "text": text,
        "images": images,
        "source_url": url,
        "source_name": "Ars Technica"
    }

def discover_list(page_url, max_items=20):
    html = fetch(page_url)
    soup = BeautifulSoup(html, "lxml")
    links = []
    for a in soup.select("h2 a, .tease.article a"):
        href = a.get("href")
        if href and "arstechnica.com" in href:
            links.append(href)
        if len(links) >= max_items:
            break
    return list(dict.fromkeys(links))
