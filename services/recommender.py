# -*- coding: utf-8 -*-
import re
from collections import Counter
from typing import Dict, List

from sklearn.feature_extraction.text import TfidfVectorizer


def normalize(s: str) -> str:
    return (s or "").strip().lower()


def extract_keywords(text: str, n=8):
    if not text:
        return []
    text = re.sub(r"[^\w\s]", " ", text.lower())
    tokens = [t for t in text.split() if len(t) > 2]
    freq = Counter(tokens)
    return [w for w, _ in freq.most_common(n)]


def is_product_like(it: Dict) -> bool:
    url = it.get("url") or ""
    title = normalize(it.get("title") or "")
    normalize(it.get("text") or it.get("html") or "")
    if "/product" in url or "/products" in url:
        return True
    # 주요 구매, 리뷰 키워드 포함
    if any(k in title for k in ["buy", "shop", "review", "best", "price", "amazon", "coupang", "store"]):
        return True
    return False


def tfidf_scores(docs, query, top_n=8):
    # docs: list of dicts with text/title
    texts = [normalize(doc.get("title", "") + " " +
                       doc.get("text", "")) for doc in docs]
    q = normalize(query)
    tfidf = TfidfVectorizer().fit([q] + texts)
    q_vec = tfidf.transform([q])
    scores = tfidf.transform(texts).dot(q_vec.T).toarray().ravel()
    return scores


def recommend_products(category: str, crawled: List[Dict], topic: Dict = None, region: str = "KR", limit: int = 8) -> List[Dict]:
    out = []
    topic_text = normalize((topic or {}).get("title") or category or "")
    keywords = extract_keywords(topic_text, n=8)
    # TF-IDF 유사도 점수 계산
    tfidf_score = []
    try:
        tfidf_score = tfidf_scores(crawled, topic_text)
    except Exception:
        tfidf_score = [0]*len(crawled)
    for i, it in enumerate(crawled or []):
        title = it.get("title") or ""
        text = it.get("text") or it.get("html") or ""
        domain = it.get("domain") or (it.get("url") or "").split(
            "/")[2] if it.get("url") else "site"
        img = it.get("image") or (it.get("og") or {}).get("image") or ""
        # 종합 점수: TF-IDF + 키워드매치 + 제품신호 + 도메인
        score = float(tfidf_score[i]) if i < len(tfidf_score) else 0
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
            score += 4
        # image presence increases score
        if img:
            score += 2
        # domain signals (shop domains)
        if any(x in (domain or "") for x in ["amazon", "coupang", "store", "shop"]):
            score += 2
        out.append({
            "title": title or "추천 제품",
            "image": img or "",
            "url": it.get("url"),
            "src": domain,
            "text": text or "",
            "score": score
        })
    # 높은 점수 우선 선택
    out_sorted = sorted(out, key=lambda x: -x["score"])
    result = out_sorted[:limit]
    # 부족하면 NoImage로 채움
    while len(result) < limit:
        result.append({
            "title": "추천 제품",
            "image": "https://via.placeholder.com/220x160?text=No+Image",
            "url": None,
            "src": "no-data",
            "text": "",
            "score": 0
        })
    return result
