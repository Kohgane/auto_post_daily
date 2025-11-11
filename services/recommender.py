# -*- coding: utf-8 -*-
"""
Heuristic recommender for product cards.
Improves relevance by using topic/title/summary keywords and product-like signals.
"""
from typing import List, Dict
import re
from collections import Counter

def normalize(s: str) -> str:
    return (s or "").strip().lower()

def extract_keywords(text: str, n=8):
    if not text:
        return []
    text = re.sub(r"[^\w\s]", " ", text.lower())
    tokens = [t for t in text.split() if len(t)>2]
    freq = Counter(tokens)
    return [w for w,_ in freq.most_common(n)]

def is_product_like(it: Dict) -> bool:
    url = it.get("url") or ""
    title = normalize(it.get("title") or "")
    text = normalize(it.get("text") or it.get("html") or "")
    if "/product" in url or "/products" in url:
        return True
    if "buy" in title or "store" in url or "shop" in url:
        return True
    # short heuristics
    if any(k in title for k in ["review","best","buy","price","amazon","coupang","shop"]):
        return True
    return False

def recommend_products(category: str, crawled: List[Dict], topic: Dict=None, region: str="KR", limit: int=8) -> List[Dict]:
    out = []
    topic_text = normalize((topic or {}).get("title") or category or "")
    keywords = extract_keywords(topic_text, n=8)
    for it in crawled or []:
        title = it.get("title") or ""
        text = it.get("text") or it.get("html") or ""
        domain = it.get("domain") or (it.get("url") or "").split("/")[2] if it.get("url") else "site"
        img = it.get("image") or (it.get("og") or {}).get("image") or ""
        score = 0
        lt = normalize(title)
        lx = normalize(text)
        # keywords match
        for kw in keywords:
            if kw in lt:
                score += 4
            if kw in lx:
                score += 2
        # product-like boost
        if is_product_like(it):
            score += 3
        # image presence increases score
        if img:
            score += 2
        # domain signals (shop domains)
        if any(x in (domain or "") for x in ["amazon", "coupang", "store", "shop"]):
            score += 2
        # if score low skip
        if score <= 0 and not is_product_like(it):
            continue
        out.append({
            "title": title or "추천 제품",
            "image": img or "",
            "url": it.get("url"),
            "src": domain,
            "text": text or "",
        })
        if len(out) >= limit:
            break
    # fill placeholders if needed
    while len(out) < limit:
        out.append({
            "title": "추천 제품",
            "image": "https://via.placeholder.com/220x160?text=No+Image",
            "url": None,
            "src": "no-data",
            "text": ""
        })
    return out
