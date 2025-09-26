# fetch_affiliates.py  (Coupang 전용 / 아마존 제외)
import os, json, time, hmac, hashlib, base64, urllib.parse, requests
from datetime import datetime

OUTPUT = "affiliate_products.json"
KEYWORDS_FILE = "affiliate_keywords.json"
MAX_PER_CATEGORY = 6
TIMEOUT = 20

def load_json(path, default=None):
    if not os.path.exists(path):
        return {} if default is None else default
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def slugify_name(s):
    return "".join(ch.lower() for ch in (s or "") if ch.isalnum())

def dedupe_keep_order(items, key="name"):
    seen=set(); out=[]
    for it in items:
        k = slugify_name(it.get(key,""))
        if k and k not in seen:
            seen.add(k); out.append(it)
    return out

# ---------------------- Coupang Open API ----------------------
def coupang_signed_headers(method, path, query=""):
    access = os.getenv("COUPANG_ACCESS_KEY","")
    secret = os.getenv("COUPANG_SECRET_KEY","")
    if not access or not secret:
        return None
    signed_date = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
    msg = signed_date + method + path + (query or "")
    signature = base64.b64encode(hmac.new(secret.encode(), msg.encode(), hashlib.sha256).digest()).decode()
    return {
        "Authorization": f"CEA algorithm=HmacSHA256, access-key={access}, signed-date={signed_date}, signature={signature}",
        "Content-Type": "application/json;charset=UTF-8"
    }

def coupang_search(keyword, limit=10):
    """키워드로 상품 검색."""
    path = "/v2/providers/affiliate_open_api/apis/openapi/products/search"
    query = f"keyword={urllib.parse.quote(keyword)}&limit={limit}"
    url = f"https://api-gateway.coupang.com{path}?{query}"
    headers = coupang_signed_headers("GET", path, query)
    if not headers:
        return []
    r = requests.get(url, headers=headers, timeout=TIMEOUT)
    if not r.ok:
        return []
    data = r.json() or {}
    prod = (data.get("data") or {}).get("productData") or []
    out=[]
    for p in prod:
        name = p.get("productName") or ""
        link = p.get("productUrl") or ""
        img  = p.get("productImage") or ""
        if name and link and img:
            out.append({"name": name, "img": img, "url": link})
    return out

def coupang_deeplink(urls, sub_id=None):
    """원본 URL → 파트너 딥링크(짧은 링크)로 변환."""
    if not urls:
        return {}
    path = "/v2/providers/affiliate_open_api/apis/openapi/deeplink"
    params = {"coupangUrls": ",".join([urllib.parse.quote(u, safe=':/?=&') for u in urls])}
    if sub_id:
        params["subId"] = sub_id
    query = "&".join([f"{k}={v}" for k,v in params.items()])
    url = f"https://api-gateway.coupang.com{path}?{query}"
    headers = coupang_signed_headers("GET", path, query)
    if not headers:
        return {}
    r = requests.get(url, headers=headers, timeout=TIMEOUT)
    if not r.ok:
        return {}
    data = r.json() or {}
    mapping={}
    for row in (data.get("data") or []):
        orig = row.get("originalUrl"); short=row.get("shortenUrl") or row.get("landingUrl")
        if orig and short:
            mapping[orig] = short
    return mapping

def pick_products_for_keywords(keywords):
    items=[]
    for kw in keywords:
        items += coupang_search(kw, limit=10)
        time.sleep(0.2)
    # 딥링크 치환
    urls = [it["url"] for it in items]
    sub_id = os.getenv("COUPANG_SUB_ID","")  # 선택: 퍼널/카테고리 추적용
    if urls:
        m = coupang_deeplink(urls, sub_id=sub_id)
        for it in items:
            if it["url"] in m:
                it["url"] = m[it["url"]]
    items = dedupe_keep_order(items, key="name")
    return items[:MAX_PER_CATEGORY]

def main():
    kw_map = load_json(KEYWORDS_FILE, default={})
    result = {}
    for cat, kws in kw_map.items():
        try:
            result[cat] = pick_products_for_keywords(kws)
        except Exception:
            result[cat] = []
    if any(result.values()):
        with open(OUTPUT, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        print("[OK] wrote", OUTPUT)
    else:
        print("[WARN] no results; skip overwrite")

if __name__ == "__main__":
    main()
