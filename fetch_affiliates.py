# fetch_affiliates.py
import os, json, time, hmac, hashlib, base64, urllib.parse, requests, random
from datetime import datetime

OUTPUT = "affiliate_products.json"
KEYWORDS_FILE = "affiliate_keywords.json"
MAX_PER_CATEGORY = 6
TIMEOUT = 20

# =============== 공통 유틸 ===============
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

def cloudinary_fetch_if_enabled(url):
    cname = os.getenv("CLOUDINARY_CLOUD_NAME","")
    apikey = os.getenv("CLOUDINARY_API_KEY","")
    secret = os.getenv("CLOUDINARY_API_SECRET","")
    if not (cname and apikey and secret):
        return url
    try:
        # 간단 fetch 업로드 (서명/업로드프리셋 없는 경우엔 실패 가능)
        api = f"https://api.cloudinary.com/v1_1/{cname}/image/fetch"
        r = requests.post(api, data={"file": url}, timeout=TIMEOUT)
        if r.ok:
            j = r.json()
            return j.get("secure_url") or j.get("url") or url
    except Exception:
        pass
    return url

# =============== Coupang: Open API 검색 + 딥링크 변환 ===============
# 서명 헤더 (HmacSHA256)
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
    """키워드로 상품 검색 (원본 상품URL/이미지 얻기)."""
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
    """
    원본 상품 URL들을 쿠팡 파트너스 딥링크(추적 링크)로 변환.
    - 여러 개를 한 번에 처리 가능.
    """
    if not urls:
        return {}
    path = "/v2/providers/affiliate_open_api/apis/openapi/deeplink"
    # GET 다건 변환. (공식 문서의 최신 엔드포인트 명칭이 v1일 수도 있으나,
    # 실제 배포 환경에서 이 경로가 동작 사례가 가장 많음)
    params = {"coupangUrls": ",".join([urllib.parse.quote(u, safe=":/?=&") for u in urls])}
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
    # 응답 형식: {"data":[{"originalUrl":"...","shortenUrl":"..."}], ...}
    mapping={}
    for row in (data.get("data") or []):
        orig = row.get("originalUrl"); short=row.get("shortenUrl") or row.get("landingUrl")
        if orig and short:
            mapping[orig] = short
    return mapping

# =============== Amazon PA-API v5: 정식 서명(POST+JSON) ===============
# 호스트/리전 매핑
def paapi_host_region(locale="US"):
    locale = (locale or "US").upper()
    table = {
        "US": ("webservices.amazon.com", "us-east-1"),
        "CA": ("webservices.amazon.ca", "us-east-1"),
        "BR": ("webservices.amazon.com.br", "us-east-1"),
        "MX": ("webservices.amazon.com.mx", "us-east-1"),

        "UK": ("webservices.amazon.co.uk", "eu-west-1"),
        "DE": ("webservices.amazon.de", "eu-west-1"),
        "FR": ("webservices.amazon.fr", "eu-west-1"),
        "IT": ("webservices.amazon.it", "eu-west-1"),
        "ES": ("webservices.amazon.es", "eu-west-1"),
        "IN": ("webservices.amazon.in", "eu-west-1"),

        "JP": ("webservices.amazon.co.jp", "us-west-2"),
        "AU": ("webservices.amazon.com.au", "us-west-2"),
    }
    return table.get(locale, ("webservices.amazon.com", "us-east-1"))

def _sign(key, msg):
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()

def _get_signature_key(key, dateStamp, regionName, serviceName):
    kDate = _sign(("AWS4" + key).encode("utf-8"), dateStamp)
    kRegion = hmac.new(kDate, regionName.encode("utf-8"), hashlib.sha256).digest()
    kService = hmac.new(kRegion, serviceName.encode("utf-8"), hashlib.sha256).digest()
    kSigning = hmac.new(kService, "aws4_request".encode("utf-8"), hashlib.sha256).digest()
    return kSigning

def paapi_search_items(keywords, item_count=10):
    """PA-API v5 SearchItems 정식 서명 요청."""
    access_key = os.getenv("AMAZON_ACCESS_KEY","")
    secret_key = os.getenv("AMAZON_SECRET_KEY","")
    partner_tag = os.getenv("AMAZON_PARTNER_TAG","")
    locale = os.getenv("AMAZON_LOCALE","US")
    if not (access_key and secret_key and partner_tag):
        return []

    host, region = paapi_host_region(locale)
    service = "ProductAdvertisingAPI"
    endpoint = f"https://{host}/paapi5/searchitems"
    target = "com.amazon.paapi5.v1.ProductAdvertisingAPIv1.SearchItems"

    marketplace = {
        "US": "www.amazon.com",
        "CA": "www.amazon.ca",
        "BR": "www.amazon.com.br",
        "MX": "www.amazon.com.mx",
        "UK": "www.amazon.co.uk",
        "DE": "www.amazon.de",
        "FR": "www.amazon.fr",
        "IT": "www.amazon.it",
        "ES": "www.amazon.es",
        "IN": "www.amazon.in",
        "JP": "www.amazon.co.jp",
        "AU": "www.amazon.com.au",
    }.get(locale.upper(), "www.amazon.com")

    body = {
        "Keywords": keywords,
        "ItemCount": min(max(item_count,1),10),
        "PartnerTag": partner_tag,
        "PartnerType": "Associates",
        "Marketplace": marketplace,
        "Resources": [
            "Images.Primary.Large",
            "ItemInfo.Title",
            "Offers.Listings.Price",
        ]
    }
    request_payload = json.dumps(body, separators=(",",":"))

    # ---- Canonical Request (AWS Signature v4)
    t = datetime.utcnow()
    amz_date = t.strftime("%Y%m%dT%H%M%SZ")
    date_stamp = t.strftime("%Y%m%d")

    method = "POST"
    canonical_uri = "/paapi5/searchitems"
    canonical_querystring = ""
    content_type = "application/json; charset=UTF-8"
    content_encoding = "amz-1.0"

    # Canonical headers (소문자 정렬)
    canonical_headers = (
        f"content-encoding:{content_encoding}\n"
        f"content-type:{content_type}\n"
        f"host:{host}\n"
        f"x-amz-date:{amz_date}\n"
        f"x-amz-target:{target}\n"
    )
    signed_headers = "content-encoding;content-type;host;x-amz-date;x-amz-target"
    payload_hash = hashlib.sha256(request_payload.encode("utf-8")).hexdigest()
    canonical_request = "\n".join([
        method,
        canonical_uri,
        canonical_querystring,
        canonical_headers,
        signed_headers,
        payload_hash
    ])

    # String to sign
    algorithm = "AWS4-HMAC-SHA256"
    credential_scope = f"{date_stamp}/{region}/{service}/aws4_request"
    string_to_sign = "\n".join([
        algorithm,
        amz_date,
        credential_scope,
        hashlib.sha256(canonical_request.encode("utf-8")).hexdigest()
    ])

    # Signature
    signing_key = _get_signature_key(secret_key, date_stamp, region, service)
    signature = hmac.new(signing_key, string_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()

    authorization_header = (
        f"{algorithm} Credential={access_key}/{credential_scope}, "
        f"SignedHeaders={signed_headers}, Signature={signature}"
    )

    headers = {
        "Content-Encoding": content_encoding,
        "Content-Type": content_type,
        "Host": host,
        "X-Amz-Date": amz_date,
        "X-Amz-Target": target,
        "Authorization": authorization_header,
    }

    try:
        r = requests.post(endpoint, data=request_payload, headers=headers, timeout=TIMEOUT)
        if not r.ok:
            # print("PAAPI error:", r.status_code, r.text[:200])
            return []
        data = r.json() or {}
        items = (data.get("SearchResult") or {}).get("Items") or []
        out=[]
        for it in items:
            title = (((it.get("ItemInfo") or {}).get("Title") or {}).get("DisplayValue")) or ""
            url   = it.get("DetailPageURL") or ""
            img   = (((it.get("Images") or {}).get("Primary") or {}).get("Large") or {}).get("URL") or ""
            if title and url and img:
                out.append({"name": title, "img": img, "url": url})
        return out
    except Exception:
        return []

# =============== 카테고리별 수집·병합 로직 ===============
def pick_products_for_keywords(keywords):
    items=[]
    for kw in keywords:
        # 1) Coupang
        items += coupang_search(kw, limit=10)
        # 2) Amazon
        items += paapi_search_items(kw, item_count=10)
        time.sleep(0.2)  # 과도한 호출 방지
    # Cloudinary 안정화(옵션)
    stable=[]
    for it in items:
        stable.append({
            "name": it["name"],
            "img": cloudinary_fetch_if_enabled(it["img"]),
            "url": it["url"]
        })
    # 쿠팡 URL → 딥링크 변환
    coupang_urls = [it["url"] for it in stable if "coupang.com" in it["url"]]
    sub_id = os.getenv("COUPANG_SUB_ID","")
    if coupang_urls:
        mapping = coupang_deeplink(coupang_urls, sub_id=sub_id)
        for it in stable:
            if it["url"] in mapping:
                it["url"] = mapping[it["url"]]
    # 중복 제거 + 상위 N개
    stable = dedupe_keep_order(stable, key="name")
    return stable[:MAX_PER_CATEGORY]

def main():
    kw_map = load_json(KEYWORDS_FILE, default={})
    result = {}
    for cat, kws in kw_map.items():
        try:
            result[cat] = pick_products_for_keywords(kws)
        except Exception:
            result[cat] = []
    # 전부 빈 결과면 덮어쓰지 않음 (안전)
    if any(result.values()):
        with open(OUTPUT, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        print("[OK] wrote", OUTPUT)
    else:
        print("[WARN] no results; skip overwrite")

if __name__ == "__main__":
    main()
