# -*- coding: utf-8 -*-
"""
Universal product recommender
- 입력: 카테고리, 크롤 결과(items), 주제 키워드(topic), 지역
- 출력: product_cards = [{title, href, img, price?}, ...]
- 규칙:
  * music/movie: 작품/아티스트 기반 굿즈/소품(포스터, LP, CD, 티셔츠 등) 링크
  * 그 외: 크롤 문서 내 상품/브랜드/모델 키워드 추출 후 아마존/쿠팡 링크 조합
  * 모든 링크는 ensure_affiliate()로 최종 변환
"""
import os, re, html, requests
from bs4 import BeautifulSoup as BS
from urllib.parse import quote_plus
from services.affiliates import ensure_affiliate

HEADERS = {"User-Agent":"Mozilla/5.0"}

def _og_image(url: str) -> str:
    try:
        r = requests.get(url, timeout=8, headers=HEADERS)
        if not r.ok: return ""
        s = BS(r.text, "html.parser")
        m = s.find("meta", property="og:image") or s.find("meta", attrs={"name":"twitter:image"})
        if m: return m.get("content") or ""
    except Exception:
        pass
    return ""

def _amazon_search_links(q: str, n=8):
    # 아마존 기본 검색 URL (이미지 크롤은 각 링크 og:image 추출)
    url = f"https://www.amazon.com/s?k={quote_plus(q)}"
    return [{"title": q, "href": url, "img": "", "price": ""}][:n]

def _coupang_search_links(q: str, n=8):
    # 쿠팡 검색 URL(파트너 링크는 ensure_affiliate에서 처리)
    url = f"https://www.coupang.com/np/search?q={quote_plus(q)}"
    return [{"title": q, "href": url, "img": "", "price": ""}][:n]

def _derive_keywords(category: str, topic: dict, items: list) -> list:
    """
    topic: {'title','artist','movie','music'} 등 선택적
    items: 크롤 결과(제목/문단) → 키워드 샘플링
    """
    keys = []
    if category in ("music","movie"):
        # 작품/아티스트/감독/앨범명 등에서 키워드 구성
        for k in ("title","artist","album","movie","director"):
            v = (topic or {}).get(k)
            if v: keys.append(str(v))
        # 굿즈/소품 확장어
        tail = ["poster","LP","vinyl","CD","t-shirt","figure","OST","blu-ray","photocard"]
        keys = [f"{k} {t}" for k in keys for t in tail][:8]
    else:
        # 일반 카테고리: 문단에서 대문자/모델명/숫자 붙은 토큰 추출
        blob = " ".join((it.get("title") or "") + " " + (it.get("text") or "") for it in (items or []))[:5000]
        cand = re.findall(r"\b([A-Z][A-Za-z0-9\-]{2,})\b", blob)
        keys = list(dict.fromkeys(cand))[:8] or ["best picks"]
    return keys

def recommend_products(category: str, items: list, topic: dict = None, region: str = None, limit: int = 8):
    region = (region or os.environ.get("REGION") or "KR").upper()
    keys = _derive_keywords(category, topic, items)
    out = []
    for k in keys:
        links = []
        # KR 우선 쿠팡, 그 외 아마존
        if region == "KR":
            links = _coupang_search_links(k, n=1)
        else:
            links = _amazon_search_links(k, n=1)
        for l in links:
            href = ensure_affiliate(l["href"])
            img = l["img"] or _og_image(href)
            out.append({"title": l["title"], "href": href, "img": img, "price": ""})
            if len(out) >= limit:
                return out
    return out