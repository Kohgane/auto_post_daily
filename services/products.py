# services/products.py
import os, json, re, random
from pathlib import Path
from crawler.product_crawler import extract_open_graph, simple_product_card, build_amazon_url, build_coupang_deeplink

# 레포에 이미 있는 JSON들 활용
ROOT = Path(__file__).resolve().parent.parent
AFF_KEYWORDS = ROOT / "affiliate_keywords.json"   # { "tech":[...], "books":[...], ... }
AMAZON_LINKS  = ROOT / "amazon_links.json"        # [{title, asin|url, image? , category?}, ...]
COUPANG_LINKS = ROOT / "coupang_links.json"       # [{title, url, image?, category?}, ...]

def _load_json(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:
        return []

def _match_category(items, category, kwset):
    out = []
    cat = (category or "").lower()
    for it in items:
        title = (it.get("title") or "").lower()
        itcat = (it.get("category") or "").lower()
        score = 0
        if itcat and itcat == cat: score += 3
        for kw in kwset:
            if kw in title: score += 1
        if score > 0:
            out.append((score, it))
    out.sort(key=lambda x: x[0], reverse=True)
    return [it for _, it in out]

def pick_products_for_category(category: str, crawled:list, limit:int=6) -> list[dict]:
    """주제 키워드 -> 내부 링크 JSON 먼저, 부족하면 크롤링 문서에서 OG 뽑기"""
    kws_map = {}
    try:
        kws_map = json.loads(AFF_KEYWORDS.read_text(encoding="utf-8"))
    except Exception:
        pass
    kwset = [k.lower() for k in (kws_map.get(category) or [])]

    az = _load_json(AMAZON_LINKS)
    cp = _load_json(COUPANG_LINKS)

    # 1) 내부 링크 우선 선별
    ranked = _match_category(az, category, kwset) + _match_category(cp, category, kwset)
    products = []
    tag = os.environ.get("AMAZON_ASSOC_TAG")
    partner = os.environ.get("COUPANG_ACCESS_KEY")
    secret  = os.environ.get("COUPANG_SECRET_KEY")

    for it in ranked:
        title = it.get("title") or "추천 제품"
        img   = it.get("image")
        buy   = it.get("url")
        asin  = it.get("asin")
        if not buy and asin and tag:
            buy = build_amazon_url(asin, tag)
        if buy and "coupang.com" in buy and partner and secret:
            buy = build_coupang_deeplink(partner, secret, buy)
        products.append({
            "title": title, "image": img, "buy_url": buy, "source": it.get("source") or "aff"
        })
        if len(products) >= limit: break

    # 2) 부족하면: 크롤링 문서에서 OG로 보충
    if len(products) < limit:
        for it in crawled:
            try:
                og = extract_open_graph(it["html"], it["url"])
                if og.get("title") and og.get("image"):
                    products.append({
                        "title": og["title"], "image": og["image"],
                        "buy_url": it["url"], "source": "og"
                    })
                    if len(products) >= limit: break
            except Exception:
                pass
    return products[:limit]

def render_product_cards(products: list[dict]) -> list[str]:
    tag = os.environ.get("AMAZON_ASSOC_TAG")
    partner = os.environ.get("COUPANG_ACCESS_KEY")
    secret  = os.environ.get("COUPANG_SECRET_KEY")
    cards = []
    for p in products:
        title = p.get("title") or "추천 제품"
        img   = p.get("image") or "https://placehold.co/600x400"
        buy   = p.get("buy_url") or ""
        if buy and "coupang.com" in buy and partner and secret:
            buy = build_coupang_deeplink(partner, secret, buy)
        cards.append(simple_product_card(title, img, None, buy, p.get("source",""), p.get("excerpt") or ""))
    return cards
