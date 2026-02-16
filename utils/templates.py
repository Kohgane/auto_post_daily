# -*- coding: utf-8 -*-
def seed_sources_for(category: str):
    c = (category or "").lower()
    if c == "travel":
        return ["https://www.cntraveler.com/", "https://www.lonelyplanet.com/news", "https://www.timeout.com/travel"]
    if c == "tech":
        return ["https://www.theverge.com/tech", "https://arstechnica.com/gadgets/", "https://www.tomshardware.com/news"]
    if c == "crypto":
        return ["https://www.coindesk.com/", "https://cointelegraph.com/", "https://defillama.com/news"]
    if c == "photo":
        return ["https://petapixel.com/", "https://www.dpreview.com/news"]
    if c == "fashion":
        return ["https://www.vogue.com/fashion", "https://www.hypebeast.com/fashion"]
    if c == "kbeauty":
        return ["https://www.koreancosmetics.org/en/news/", "https://www.stylekorean.com/blog"]
    if c == "books":
        return ["https://www.nytimes.com/section/books/review", "https://www.theguardian.com/books"]
    if c in {"music", "movie"}:
        return ["https://pitchfork.com/reviews/albums/", "https://www.rollingstone.com/music/music-album-reviews/"]
    return ["https://news.google.com/"]


def product_cards_for(category: str, crawled, limit=6):
    """
    클릭시 외부 링크 이동. 이미지/가격은 있으면 채움(없으면 생략).
    실서비스에선 제휴링크/가격 크롤러를 여기로 연결.
    """
    cards = []
    # 간단 매칭: 크롤링 URL 그대로 추천 링크로
    for it in (crawled or [])[:limit]:
        href = it.get("url")
        if not href:
            continue
        cards.append({"href": href, "img": None,
                     "title": "Top Pick", "price": None})
    # 비어 있으면 placeholder
    if not cards:
        cards = [{"href": "https://www.amazon.com/",
                  "img": "https://placehold.co/640x400?text=Top+Pick", "title": "Top Pick", "price": ""}]
    return cards
