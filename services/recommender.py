# services/recommender.py
import os, re, random
from urllib.parse import urlencode, quote_plus
import requests
from bs4 import BeautifulSoup as BS
from services.cloudi import upload_remote

UA = {"User-Agent":"Mozilla/5.0"}

def _amazon_aff(url: str) -> str:
    tag = os.getenv("AMAZON_ASSOC_TAG")
    if not (url and tag):
        return url
    sep = "&" if "?" in url else "?"
    return f"{url}{sep}tag={quote_plus(tag)}"

def _coupang_aff(prod_id: str) -> str | None:
    # 단순 링크 대행. 정식 파트너 API는 서버사이드 서명 필요하므로 여기선 랜딩 링크 기본형
    if not prod_id: return None
    return f"https://link.coupang.com/re/AFFSRP?lptag=AF3752862&pageKey={quote_plus(prod_id)}&itemId={quote_plus(prod_id)}"

def _get_og_meta(u: str) -> dict:
    try:
        r = requests.get(u, headers=UA, timeout=10)
        if not r.ok: return {}
        s = BS(r.text, "html.parser")
        og = {}
        for p in ["title","image","description","url","site_name"]:
            el = s.find("meta", attrs={"property":f"og:{p}"}) or s.find("meta", attrs={"name":f"og:{p}"})
            if el and el.get("content"): og[p]=el["content"].strip()
        if not og.get("title"):
            t = s.find("title")
            if t and t.text.strip(): og["title"]=t.text.strip()
        return og
    except Exception:
        return {}

def _img_fallback(urls: list[str]) -> str | None:
    for u in urls:
        cdn = upload_remote(u)
        if cdn: return cdn
    for u in urls:
        if u: return u
    return None

def _guess_keywords(category: str, topic: dict) -> list[str]:
    t = (topic or {}).get("title","")
    base = {
        "music": ["vinyl storage","turntable mat","headphone stand","cd wallet","speaker stand"],
        "movie": ["blu-ray case","poster frame","projector screen","popcorn maker","soundbar"],
        "photo": ["camera strap","sd card","tripod travel","camera backpack","cleaning kit"],
        "kbeauty": ["facial toner","essence","sheet mask","sunscreen","lip tint"],
        "fashion": ["white sneaker","denim jacket","beanie","crossbody bag","belt"],
        "books": ["book light","book stand","bookmark metal","notebook dotted","pen set"],
        "tech": ["usb-c hub","nvme enclosure","bluetooth keyboard","monitor light","webcam cover"],
        "travel": ["packing cubes","neck pillow","luggage scale","travel adapter","toiletry bag"],
        "crypto": ["hardware wallet","seed phrase metal","usb-c cable","cold wallet case","faraday pouch"],
        "auto": ["phone mount","seat organizer","glass cleaner","tire inflator","usb charger"]
    }
    lst = base.get(category, ["gift idea","desk setup","minimal gadget"])
    random.shuffle(lst)
    return lst[:5]

def _amazon_search_url(q: str) -> str:
    return f"https://www.amazon.com/s?{urlencode({'k': q})}"

def _pick_amazon_results(qs: list[str], limit=4) -> list[dict]:
    out=[]
    for q in qs:
        url = _amazon_search_url(q)
        og = _get_og_meta(url)
        title = og.get("title") or q
        img = _img_fallback([og.get("image")])
        link = _amazon_aff(og.get("url") or url)
        out.append({"title": title, "image": img, "url": link, "src":"amazon"})
        if len(out)>=limit: break
    return out

def _pick_coupang_results(qs: list[str], limit=4) -> list[dict]:
    # 페이지 단위 OG 메타만 사용(간단형). 실제 상품 상세 pageKey/itemId는 검색 결과 파싱 필요 → 간단 대체.
    out=[]
    for q in qs:
        url = f"https://www.coupang.com/np/search?q={quote_plus(q)}"
        og = _get_og_meta(url)
        title = og.get("title") or f"Coupang · {q}"
        img = _img_fallback([og.get("image")])
        link = url  # 개별상품 링크 대신 검색랜딩(클릭 후 사용자가 선택)
        out.append({"title": title, "image": img, "url": link, "src":"coupang"})
        if len(out)>=limit: break
    return out

def _merge_shuffle(a: list[dict], b: list[dict], limit=8) -> list[dict]:
    pool = (a or []) + (b or [])
    pool = [p for p in pool if p.get("url")]
    random.shuffle(pool)
    return pool[:limit]

def recommend_products(category: str, crawled: list[dict], topic: dict=None, region: str="KR", limit=8) -> list[dict]:
    """
    모든 주제에 제품 카드 생성.
    - music/movie: 해당 주제 관련 굿즈/소품
    - image: OG→Cloudinary 폴백
    - url: 외부 링크 (새탭)
    """
    cat = (category or "auto").strip().lower()
    qs = _guess_keywords(cat, topic or {})
    # 지역별 우선순위: KR → Coupang 우선, 그 외 Amazon 우선
    if (os.getenv("COUPANG_ACCESS_KEY") and os.getenv("COUPANG_SECRET_KEY")) or region.upper()=="KR":
        c = _pick_coupang_results(qs, limit=limit//2 or 4)
        a = _pick_amazon_results(qs, limit=limit - len(c))
        return _merge_shuffle(c, a, limit=limit)
    else:
        a = _pick_amazon_results(qs, limit=limit)
        return a[:limit]
