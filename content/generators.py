# -*- coding: utf-8 -*-
import os, re, requests, logging
from datetime import datetime
from collections import Counter
from bs4 import BeautifulSoup as BS
from jinja2 import Environment, FileSystemLoader

TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), "templates")
env = Environment(loader=FileSystemLoader(TEMPLATE_DIR))
logger = logging.getLogger("generators")
logger.setLevel(os.getenv("LOG_LEVEL", "INFO"))

def _to_korean(text: str) -> str:
    # GCP → Papago → fallback
    try:
        from google.cloud import translate_v2 as translate
        client = translate.Client()
        result = client.translate(text, target_language="ko")
        return result.get("translatedText", "")
    except Exception:
        pass
    try:
        pid, psec = os.getenv("PAPAGO_CLIENT_ID"), os.getenv("PAPAGO_CLIENT_SECRET")
        if pid and psec:
            r = requests.post("https://openapi.naver.com/v1/papago/n2mt",
                              headers={"X-Naver-Client-Id": pid, "X-Naver-Client-Secret": psec},
                              data={"source":"en","target":"ko","text":text}, timeout=10)
            j = r.json()
            return j.get("message",{}).get("result",{}).get("translatedText", "")
    except Exception:
        pass
    return ""

def _brief(txt, n=900):
    t = re.sub(r"\s+"," ", txt or "").strip()
    return (t[:n]+"…") if len(t)>n else t

def _textify(html):
    try: return BS(html or "", "html.parser").get_text(" ", strip=True)
    except Exception: return html or ""

def _extract_keywords(text: str, n=8):
    text = re.sub(r"[^\w\s]", " ", text or "").lower()
    tokens = [t for t in text.split() if len(t)>2]
    freq = Counter(tokens)
    return [w for w,_ in freq.most_common(n)]

def pick_hero_and_gallery(crawled, max_gallery=6):
    # 우선순위: 크롤링된 image/og_image → cloudinary 업로드 → placeholder
    imgs = []
    for it in crawled:
        img = it.get("image") or it.get("og_image") or ""
        if img: imgs.append(img)
    hero = imgs[0] if imgs else "https://via.placeholder.com/800x400?text=No+Image"
    gallery = imgs[1:max_gallery+1] if len(imgs) > 1 else []
    return hero, gallery

def build_post(category: str, cfg: dict):
    cat = (category or "auto").strip().lower()
    logger.info(f"[BUILD_POST] category={cat}")
    # 1. 크롤러 구성
    try:
        from crawler.generic_crawler import crawl_sources as _crawl
    except Exception:
        def _crawl(x): return []
    crawled = _crawl(cat) or []
    logger.info(f"[BUILD_POST] crawled count={len(crawled)}")

    # 2. 요약 생성
    all_text = "\n".join([_textify(it.get("text") or it.get("html")) for it in crawled]).strip()
    summary_en = _brief(all_text, 1200)
    summary_kr = _to_korean(summary_en) if summary_en else ""
    if not summary_kr: summary_kr = "자동 한글 요약: " + (summary_en[:750] + "…") if summary_en else ""
    logger.info(f"[SUMMARY] summary_en={summary_en[:60]}... summary_kr={summary_kr[:60]}...")

    # 3. 추천제품 카드 최소 6개 생성 보장
    try:
        from services.recommender import recommend_products as _recommend_products
    except Exception:
        def _recommend_products(cat, crawled, topic=None, region="KR", limit=6): return []
    raw_products = _recommend_products(cat, crawled, topic={"title": summary_en}, region="KR", limit=6) or []
    if not raw_products or len(raw_products) < 6:
        # fallback: 크롤링 항목에서 title, image, url 채워서 부족한 수 만큼 기본 카드 보장
        fallback = [{
            "title": it.get("title") or "추천 제품",
            "image": it.get("image") or it.get("og_image") or "https://via.placeholder.com/220x160?text=No+Image",
            "url": it.get("url"),
            "btn_text": "상세보기"
        } for it in crawled[:6-len(raw_products)]]
        raw_products.extend(fallback)
        while len(raw_products)<6:
            raw_products.append({
                "title":"추천 제품", 
                "image": "https://via.placeholder.com/220x160?text=No+Image", 
                "url": None, "btn_text": "상세보기"
            })
    product_cards = raw_products[:6]

    # 4. 히어로 이미지 선정 (fallback)
    hero_image_url, _gallery = pick_hero_and_gallery(crawled)
    logger.info(f"[HERO_IMG] hero={hero_image_url}")

    # 5. 템플릿 렌더링
    post_url = (cfg or {}).get("post_url")
    html_out = env.get_template("base.html").render(
        title=f"{cat.capitalize()} — What Matters Now",
        category=cat,
        date_str=datetime.now().strftime("%Y-%m-%d"),
        hero_image_url=hero_image_url,
        summary_en=summary_en,
        summary_kr=summary_kr,
        product_cards=product_cards,
        post_url=post_url
    )
    logger.info("[BUILD_POST] render complete.")
    return {
        "title": f"{cat.capitalize()} — What Matters Now",
        "html": html_out,
        "hero_image_url": hero_image_url,
        "product_cards": product_cards,
        "summary_en": summary_en,
        "summary_kr": summary_kr,
        "post_url": post_url
    }
