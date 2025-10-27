# utils/products.py
import os, urllib.parse

AMZ_TAG = os.environ.get("AMAZON_ASSOC_TAG")  # 예: yourtag-20
CLOUD_NAME = os.environ.get("CLOUDINARY_CLOUD_NAME")  # fetch 변환용 (선택)

def _amz_search_link(q: str) -> str:
    base = "https://www.amazon.com/s"
    params = {"k": q}
    if AMZ_TAG:
        params["tag"] = AMZ_TAG
    return f"{base}?{urllib.parse.urlencode(params)}"

def _cloudinary_fetch(url: str) -> str:
    if not (CLOUD_NAME and url and url.startswith("http")):
        return None
    # 간단 fetch
    enc = urllib.parse.quote(url, safe="")
    return f"https://res.cloudinary.com/{CLOUD_NAME}/image/fetch/{enc}"

# 카테고리 -> 대표 키워드
SEED_KEYWORDS = {
    "travel": ["packing cubes","travel adapter","carry-on backpack","neck pillow"],
    "tech": ["external ssd","wireless earbuds","usb c hub","mechanical keyboard"],
    "crypto": ["hardware wallet"],
    "photo": ["tripod travel","mirrorless camera lens","sd card u3"],
    "fashion": ["white sneakers","overshirt","straight jeans"],
    "kbeauty": ["korean sunscreen","essence toner","retinol serum"],
    "books": ["book stand","clip-on book light"],
}

def guess_product_cards(category: str, crawled: list, limit: int=6):
    cards = []
    # 1) 카테고리 키워드 기반 아마존 검색 카드
    for kw in SEED_KEYWORDS.get((category or "").lower(), [])[:limit]:
        href = _amz_search_link(kw)
        cards.append({"href": href, "img": None, "title": kw.title(), "price": None})
        if len(cards) >= limit: break

    # 2) 비었으면 크롤링 출처 그대로 추천 (썸네일은 Cloudinary fetch 시도)
    if len(cards) < limit and crawled:
        for it in crawled:
            u = it.get("url")
            img = (it.get("og_image") or it.get("image") or None)
            imgf = _cloudinary_fetch(img) if img else None
            if u:
                cards.append({"href": u, "img": imgf or img, "title": "Worth a look", "price": None})
            if len(cards) >= limit: break

    # 3) 여전히 비면 플레이스홀더 1개
    if not cards:
        cards = [{"href":"https://www.amazon.com/", "img":"https://placehold.co/640x400?text=Top+Pick", "title":"Top Pick", "price":""}]
    return cards
