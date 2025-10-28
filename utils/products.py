# -*- coding: utf-8 -*-
import os, re, urllib.parse, random, time, hmac, hashlib, json
from typing import List, Dict

AMZ_TAG = os.environ.get("AMAZON_ASSOC_TAG")
CLOUD_NAME = os.environ.get("CLOUDINARY_CLOUD_NAME")
# Coupang Partners (선택)
CP_ACCESS = os.environ.get("COUPANG_ACCESS_KEY")
CP_SECRET = os.environ.get("COUPANG_SECRET_KEY")

def _amz_search_link(q: str) -> str:
    base = "https://www.amazon.com/s"
    params = {"k": q}
    if AMZ_TAG: params["tag"] = AMZ_TAG
    return f"{base}?{urllib.parse.urlencode(params)}"

def _coupang_search_link(q: str) -> str:
    # 제휴 키가 없어도 기본 검색 URL 제공 (제휴키 있으면 딥링크 시도)
    return f"https://www.coupang.com/np/search?&q={urllib.parse.quote(q)}"

def _cloud_fetch(url: str) -> str | None:
    if not (CLOUD_NAME and url and url.startswith("http")): return None
    enc = urllib.parse.quote(url, safe="")
    return f"https://res.cloudinary.com/{CLOUD_NAME}/image/fetch/f_auto,q_auto,w_640/{enc}"

def _placeholder_img(text: str) -> str:
    # 키워드 기반 샘플 이미지(일러스트) – 외관 자연스럽게
    # Unsplash source는 랜덤 이미지 제공. Cloudinary fetch로 프록시/캐시.
    q = urllib.parse.quote_plus((text or "Top Pick")[:48])
    uns = f"https://source.unsplash.com/640x400/?{q}"
    ph = _cloud_fetch(uns) or uns
    return ph

# ---------------- Coupang Deeplink (가능하면) ----------------
def _cp_hmac(method: str, path: str, query: str, secret_key: str, timestamp: str, access_key: str) -> str:
    # Coupang HMAC-SHA256 signature (공식 규격)
    msg = f"{method}{path}{timestamp}{access_key}{query}"
    return hmac.new(bytes(secret_key, "utf-8"), msg.encode("utf-8"), hashlib.sha256).hexdigest()

def _coupang_deeplink(urls: List[str]) -> List[str]:
    """
    Coupang Partners Deeplink API (키가 있으면 사용, 실패하면 원본 반환)
    docs: https://api-gateway.coupang.com
    """
    if not (CP_ACCESS and CP_SECRET) or not urls: 
        return urls
    import requests
    host = "https://api-gateway.coupang.com"
    path = "/v2/providers/affiliate_open_api/apis/openapi/v1/deeplink"
    method = "POST"
    query = ""
    ts = str(int(time.time() * 1000))
    sig = _cp_hmac(method, path, query, CP_SECRET, ts, CP_ACCESS)
    headers = {
        "Content-Type": "application/json;charset=UTF-8",
        "Authorization": f"HMAC-SHA256 Algorithm=HmacSHA256, AccessKey={CP_ACCESS}, Signature={sig}, Timestamp={ts}",
    }
    body = {"coupangUrls": urls}
    try:
        r = requests.post(host + path, headers=headers, data=json.dumps(body), timeout=12)
        r.raise_for_status()
        j = r.json()
        out = []
        for it in j.get("data", []):
            out.append(it.get("shortenUrl") or it.get("landingUrl") or it.get("originalUrl"))
        return out or urls
    except Exception:
        return urls  # 실패해도 원본 URL 사용

# ---------------- 카테고리 키워드 ----------------
GEO_MARKERS = {
    "japan|tokyo|osaka|kyoto|hokkaido": ["suica card holder","jp travel adapter","pocket wifi","folding umbrella"],
    "korea|seoul|busan|jeju": ["kt esim","travel pouch","neck pillow"],
    "europe|paris|london|rome|barcelona|berlin|amsterdam": ["euro plug adapter","packing cubes","anti-theft sling"],
    "usa|new york|la|san francisco|chicago|hawaii": ["tsa locks","carry-on backpack","compression socks"],
    "thailand|bangkok|phuket|chiang mai": ["cooling towel","sandals","dry bag"],
}
SEED_KEYWORDS = {
    "travel": ["packing cubes","compression bags","carry-on backpack","neck pillow","travel adapter","usb c charger 65w","toiletry bag","foldable duffle","e-sim card","tsa locks","power bank 20000mah"],
    "tech": ["external ssd","usb c hub","wireless earbuds","mechanical keyboard","65w gan charger","nvme enclosure","webcam 1080p","hdmi capture card"],
    "crypto": ["hardware wallet","ledger nano","seed phrase steel","usb data blocker"],
    "photo": ["travel tripod","camera strap","sd card u3","nd filter set","microfiber cloth"],
    "fashion": ["white sneakers","merino tee","overshirt","straight jeans","belt minimal"],
    "kbeauty": ["korean sunscreen","essence toner","retinol serum","ceramide cream","cleansing balm"],
    "books": ["book stand","clip-on book light","transparent sticky notes"],
}

def _geo_keywords(crawled):
    text = " ".join([(it.get("url","")+" "+(it.get("title","") or "")) for it in (crawled or [])]).lower()
    found = []
    for patt, kws in GEO_MARKERS.items():
        if re.search(patt, text): found.extend(kws)
    return list(dict.fromkeys(found))[:6]

def _user_in_korea() -> bool:
    # 간단 플래그: 향후 IP/설정 연동 가능. 지금은 환경변수로 덮어쓸 수 있게.
    return os.environ.get("USER_REGION","KR").upper() in {"KR","KOR","KOREA"}

def _force_cloud(img_url: str, title_text: str) -> str:
    # 없는 경우 플레이스홀더 생성
    if not img_url:
        return _placeholder_img(title_text)
    return _cloud_fetch(img_url) or img_url

def _make_cards_from_keywords(keywords: List[str], prefer_cp: bool) -> List[Dict]:
    cards = []
    cp_urls, amz_urls = [], []
    for kw in keywords:
        if prefer_cp:
            cp_urls.append(_coupang_search_link(kw))
        amz_urls.append(_amz_search_link(kw))
    # 쿠팡 딥링크 (가능하면)
    if prefer_cp and cp_urls:
        cp_urls = _coupang_deeplink(cp_urls)
    # 두 플랫폼 섞기: 60% 쿠팡, 40% 아마존 (KR 기준)
    for i, kw in enumerate(keywords):
        if prefer_cp and (i % 5 != 0):   # 0,5,10...은 아마존으로 분산
            href = cp_urls[min(i, len(cp_urls)-1)]
            cards.append({"href": href, "img": _placeholder_img(f"Coupang • {kw}"), "title": kw.title(), "price": None})
        else:
            href = amz_urls[min(i, len(amz_urls)-1)]
            cards.append({"href": href, "img": _placeholder_img(f"Amazon • {kw}"), "title": kw.title(), "price": None})
    return cards

def guess_product_cards(category: str, crawled: list, limit: int=6):
    cards = []
    cat = (category or "").lower()
    kw_pool = list(SEED_KEYWORDS.get(cat, []))
    kw_pool = _geo_keywords(crawled) + kw_pool

    rnd = random.Random(42)
    rnd.shuffle(kw_pool)
    want = max(4, min(limit, 6))
    prefer_cp = _user_in_korea()

    cards = _make_cards_from_keywords(kw_pool[:want], prefer_cp=prefer_cp)

    # 출처 링크 Fallback (+ 이미지 fetch)
    if len(cards) < limit and crawled:
        for it in crawled:
            u = it.get("url")
            img = it.get("og_image") or it.get("image")
            imgf = _cloud_fetch(img) if img else None
            if u:
                cards.append({"href": u, "img": imgf or _placeholder_img(it.get("title") or "Source"), "title": it.get("title") or "Worth a look", "price": None})
            if len(cards) >= limit: break

    fixed = []
    for c in cards[:limit]:
        c["img"] = _force_cloud(c.get("img"), c.get("title") or "Top Pick")
        fixed.append(c)
    return fixed