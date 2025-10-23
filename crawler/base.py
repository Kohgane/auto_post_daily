import time, random, requests
from urllib.parse import urlparse
from bs4 import BeautifulSoup
from readability import Document

UAS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17 Safari/605.1.15",
]

def fetch(url:str, timeout=20)->str:
    headers = {"User-Agent": random.choice(UAS), "Accept-Language":"ko,en;q=0.8"}
    r = requests.get(url, headers=headers, timeout=timeout)
    r.raise_for_status()
    return r.text

def extract_readable(html, base_url=None):
    doc = Document(html)
    content_html = doc.summary(html_partial=True)
    soup = BeautifulSoup(content_html, "html.parser")
    # remove scripts/styles
    for tag in soup(["script","style","noscript"]):
        tag.decompose()
    return str(soup)

def discover_links(html, base_url:str):
    soup = BeautifulSoup(html, "html.parser")
    links = []
    for a in soup.select("a[href]"):
        href = a.get("href")
        if href and href.startswith("http"):
            links.append(href)
    # de-dup
    seen=set(); out=[]
    for l in links:
        if l not in seen:
            out.append(l); seen.add(l)
    return out
