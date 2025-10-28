import os, re, urllib.parse, random

AMZ_TAG = os.environ.get("AMAZON_ASSOC_TAG")
CLOUD_NAME = os.environ.get("CLOUDINARY_CLOUD_NAME")

def _amz_search_link(q: str) -> str:
    base = "https://www.amazon.com/s"
    params = {"k": q}
    if AMZ_TAG: params["tag"] = AMZ_TAG
    return f"{base}?{urllib.parse.urlencode(params)}"

def _cloud_fetch(url: str) -> str | None:
    if not (CLOUD_NAME and url and url.startswith("http")):
        return None
    enc = urllib.parse.quote(url, safe="")
    return f"https://res.cloudinary.com/{CLOUD_NAME}/image/fetch/{enc}"

def _placeholder_img(text: str) -> str:
    t = urllib.parse.quote_plus((text or "Top Pick")[:40])
    ph = f"https://placehold.co/640x400?text={t}"
    # placehold.co도 Cloudinary로 감싸 주면 캐싱/최적화 유리
    return _cloud_fetch(ph) or ph

GEO_MARKERS = {
    "japan|tokyo|osaka|kyoto|hokkaido": ["travel adapter jp","suica card holder","pocket wifi","folding umbrella"],
    "korea|seoul|busan|jeju": ["kt esim","travel pouch","neck pillow"],
    "europe|paris|london|rome|barcelona|berlin|amsterdam": ["euro plug adapter","packing cubes","anti-theft sling"],
    "usa|new york|la|san francisco|chicago|hawaii": ["tsa locks","carry-on backpack","compression socks"],
    "thailand|bangkok|phuket|chiang mai": ["cooling towel","sandals","dry bag"],
}

SEED_KEYWORDS = {
    "travel": ["packing cubes","compression bags","carry-on backpack","neck pillow","travel adapter","usb c travel charger","toiletry bag","foldable duffle","e-sim card","tsa locks","power bank 20000mah"],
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
    # 중복 제거
    return list(dict.fromkeys(found))[:6]

def guess_product_cards(category: str, crawled: list, limit: int=6):
    cards = []
    cat = (category or "").lower()
    kw_pool = list(SEED_KEYWORDS.get(cat, []))
    kw_pool = _geo_keywords(crawled) + kw_pool

    rnd = random.Random(42)
    rnd.shuffle(kw_pool)
    want = max(4, min(limit, 6))
    for kw in kw_pool[:want]:
        href = _amz_search_link(kw)
        cards.append({"href": href, "img": _placeholder_img(kw), "title": kw.title(), "price": None})

    # 출처 링크 Fallback (+ 이미지 fetch)
    if len(cards) < limit and crawled:
        for it in crawled:
            u = it.get("url")
            img = it.get("og_image") or it.get("image")
            imgf = _cloud_fetch(img) if img else None
            if u:
                cards.append({"href": u, "img": imgf or _placeholder_img(it.get("title") or "Source"), "title": it.get("title") or "Worth a look", "price": None})
            if len(cards) >= limit: break

    # 최종 슬라이스
    return cards[:limit]