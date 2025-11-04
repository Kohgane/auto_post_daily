from bs4 import BeautifulSoup
from utils.html import fetch, extract_readable, collect_images

def parse_article(url):
    html = fetch(url)
    soup = BeautifulSoup(html, "lxml")

    title = soup.select_one("h1")
    title = title.get_text(strip=True) if title else "Untitled"

    body = soup.select_one("article")
    text, images = "", []
    if body:
        text = str(body)
        images = collect_images(body)
    else:
        text = extract_readable(html)

    return {
        "title": title,
        "author": None,
        "text": text,
        "images": images,
        "source_url": url,
        "source_name": "Lonely Planet"
    }

def discover_list(page_url, max_items=20):
    html = fetch(page_url)
    soup = BeautifulSoup(html, "lxml")
    links = []
    for a in soup.select("a"):
        href = a.get("href")
        if href and "lonelyplanet.com" in href:
            links.append(href)
        if len(links) >= max_items:
            break
    return list(dict.fromkeys(links))
