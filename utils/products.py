# auto_post_daily/utils/products.py
import os, re, urllib.parse, random

AMZ_TAG = os.environ.get("AMAZON_ASSOC_TAG")  # yourtag-20
CLOUD_NAME = os.environ.get("CLOUDINARY_CLOUD_NAME")

def _amz_search_link(q: str) -> str:
    base = "https://www.amazon.com/s"
    params = {"k": q}
    if AMZ_TAG:
        params["tag"] = AMZ_TAG
    return f"{base}?{urllib.parse.urlencode(params)}"

def _cloudinary_fetch(url: str) -> str:
    if not (CLOUD_NAME and url and url.startswith("http")):
        return None
    enc = urllib.parse.quote(url, safe="")
    # 가벼운 최적화(원하면 더 추가: f_auto,q_auto,w_640,c_fill...)
    return f"https://res.cloudinary.com/{CLOUD_NAME}/image/fetch/{enc}"

# 지역/도시 간단 감지 (크롤링 URL/타이틀에서)
GEO_MARKERS = {
    "japan|tokyo|osaka|kyoto|hokkaido": ["travel adapter jp", "suica card holder", "pocket wifi", "folding umbrella"],
    "korea|seoul|busan|jeju": ["kt esim", "travel pouch", "neck pillow"],
    "europe|paris|london|rome|barcelona|berlin|amsterdam": ["euro plug adapter", "packing cubes", "anti-theft sling"],
    "usa|new york|la|san francisco|chicago|hawaii": ["tsa locks", "carry-on backpack", "compression socks"],
    "thailand|bangkok|phuket|chiang mai": ["cooling towel", "sandals", "dry bag"],
}

SEED_KEYWORDS = {
    "travel": [
        "packing cubes", "compression bags", "carry-on backpack", "neck pillow",
        "travel adapter", "usb c travel charger", "toiletry bag", "foldable duffle",
        "e-sim card", "tsa locks", "power bank 20000mah"
    ],
    "tech": [
        "external ssd", "usb c hub", "wireless earbuds", "mechanical keyboard",
        "65w gan charger", "nvme enclosure", "webcam 1080p", "hdmi capture card"
    ],
    "crypto": [
        "hardware wallet", "ledger nano", "seed phrase steel", "usb data blocker"
    ],
    "photo": [
        "travel tripod", "camera strap", "sd card u3", "nd filter set", "microfiber cloth"
    ],
    "fashion": [
        "white sneakers", "merino tee", "overshirt", "straight jeans", "belt minimal"
    ],
    "kbeauty": [
        "korean sunscreen", "essence toner", "retinol serum", "ceramide cream", "cleansing balm"
    ],
    "books": [
        "book stand", "clip-on book light", "transparent sticky notes"
    ],
}

def _geo_keywords(crawled):
    text = " ".join([ (it.get("url","") + " " + (it.get("title","") or "")) for it in (crawled or []) ]).lower()
    found = []
    for patt, kws in GEO_MARKERS.items():
        if re.search(patt, text):
            found.extend(kws)
    return list(dict.fromkeys(found))[:6]  # 중복 제거 후 최대 6개

def guess_product_cards(category: str, crawled: list, limit: int=6):
    cards = []
    cat = (category or "").lower()
    kw_pool = list(SEED_KEYWORDS.get(cat, []))

    # 지역 키워드 섞기
    geo_kws = _geo_keywords(crawled)
    kw_pool = geo_kws + kw_pool

    # 랜덤이되 과하지 않게 4~6개
    rnd = random.Random(42)
    rnd.shuffle(kw_pool)
    for kw in kw_pool[: max(4, min(limit, 6))]:
        href = _amz_search_link(kw)
        cards.append({"href": href, "img": None, "title": kw.title(), "price": None})

        # 비었으면 출처 링크 Fallback (+ 이미지 fetch)
        if len(cards) < 4 and crawled:
            for it in crawled:
                u = it.get("url")
                img = it.get("og_image") or it.get("image")
                imgf = _cloudinary_fetch(img) if img else None
                if u:
                    cards.append({"href": u, "img": imgf or img, "title": it.get("title") or "Worth a look", "price": None})
                if len(cards) >= limit: break

        # ★ 모든 카드에 이미지 보정 (없으면 플레이스홀더)
        fixed = []
        for c in cards:
            if not c.get("img"):
                txt = urllib.parse.quote_plus(c.get("title") or "Top Pick")
                c["img"] = f"https://placehold.co/640x400?text={txt}"
            fixed.append(c)

        return fixed[:limit]