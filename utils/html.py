# utils/html.py
from bs4 import BeautifulSoup
import requests
from readability import Document
import trafilatura

def fetch(url, timeout=15, headers=None):
    h = headers or {"User-Agent":"Mozilla/5.0 (Content Engine)"}
    r = requests.get(url, timeout=timeout, headers=h)
    r.raise_for_status()
    return r.text

def extract_readable(html):
    # 우선 trafilatura 시도, 실패하면 readability
    try:
        txt = trafilatura.extract(html, include_comments=False, include_tables=True)
        if txt and len(txt) > 500:
            return txt
    except Exception:
        pass
    doc = Document(html)
    cleaned_html = doc.summary(html_partial=True)
    soup = BeautifulSoup(cleaned_html, "lxml")
    return soup.get_text(separator="\n")

def collect_images(soup, min_width=400):
    imgs = []
    for img in soup.select("img"):
        src = img.get("src") or img.get("data-src") or ""
        if not src: continue
        # 간단 필터 (width 속성/클래스 등으로 향후 개선)
        imgs.append(src)
    return list(dict.fromkeys(imgs))  # dedupe
