import re, hashlib, time, hmac, base64
from urllib.parse import urlencode
from .base import fetch, extract_readable

def summarize_html(html:str, max_len=600):
    # naive summary by taking first paragraphs
    import bs4
    soup = bs4.BeautifulSoup(html, "html.parser")
    parts = []
    for p in soup.find_all(["p","li"]):
        txt = p.get_text(" ", strip=True)
        if txt:
            parts.append(txt)
        if sum(len(x) for x in parts) > max_len:
            break
    return " ".join(parts[:20])

def build_amazon_url(asin:str, tag:str)->str:
    # Simple affiliate link builder; requires valid Associate Tag in env
    if not asin or not tag:
        return ""
    return f"https://www.amazon.com/dp/{asin}/?tag={tag}"

def build_coupang_deeplink(partner_key:str, secret_key:str, target_url:str)->str:
    # Coupang Partners "deeplink" API (request signature)
    # Docs: https://partners.coupang.com/ (signing algorithm HMAC-SHA256)
    import requests, time, uuid
    if not (partner_key and secret_key and target_url):
        return ""
    method = "POST"
    path = "/v2/providers/affiliate_open_api/apis/openapi/v1/deeplink"
    domain = "https://api-gateway.coupang.com"
    timestamp = str(int(time.time()*1000))
    message = timestamp + method + path
    signature = base64.b64encode(hmac.new(bytes(secret_key, "utf-8"), bytes(message, "utf-8"), digestmod="sha256").digest())
    auth = f"CEA algorithm=HmacSHA256, access-key={partner_key}, signed-date={timestamp}, signature={signature.decode()}"
    body = {"coupangUrls":[target_url]}
    headers = {"Authorization": auth, "Content-Type":"application/json;charset=UTF-8"}
    r = requests.post(domain+path, json=body, headers=headers, timeout=20)
    r.raise_for_status()
    data = r.json()
    # returns {"data":[{"originUrl":..., "shortenUrl":...}]}
    try:
        return data["data"][0]["shortenUrl"]
    except Exception:
        return ""

def simple_product_card(title, img_url, price_text, buy_url, source_name, excerpt):
    # clickable image => external link
    return f'''
<div class="apd-product-card">
  <a href="{buy_url}" target="_blank" rel="nofollow noopener sponsored">
    <img src="{img_url}" alt="{title}" class="apd-product-img" />
  </a>
  <div class="apd-product-meta">
    <div class="apd-product-title">{title}</div>
    <div class="apd-product-price">{price_text or ""}</div>
    <div class="apd-product-source">from {source_name}</div>
    <div class="apd-product-excerpt">{excerpt}</div>
  </div>
</div>
    '''

# NOTE: For Amazon product data, prefer PA-API. Generic HTML parsing for arbitrary shops is provided below.
def extract_open_graph(url:str):
    html = fetch(url)
    import bs4
    soup = bs4.BeautifulSoup(html, "html.parser")
    og = {m.get("property",""): m.get("content","") for m in soup.select("meta[property^='og:']")}
    title = og.get("og:title") or (soup.title.string if soup.title else url)
    image = og.get("og:image") or ""
    desc = og.get("og:description") or ""
    return {"title": title, "image": image, "desc": desc}
