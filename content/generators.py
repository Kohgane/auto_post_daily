# -*- coding: utf-8 -*-
import os, re, requests, logging, random
from datetime import datetime
from bs4 import BeautifulSoup as BS
from jinja2 import Environment, FileSystemLoader

TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), "templates")
env = Environment(loader=FileSystemLoader(TEMPLATE_DIR))
logger = logging.getLogger("generators")
logger.setLevel(os.getenv("LOG_LEVEL", "INFO"))

def _to_korean(text: str) -> str:
    try:
        from google.cloud import translate_v2 as translate
        # GCP 번역 API 키 필요
        client = translate.Client()
        result = client.translate(text, target_language="ko")
        return result.get("translatedText", "")
    except Exception:
        pass
    # Papago fallback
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
    # 완전 실패시
    return "자동 한글 요약: " + (text[:720] + "…") if text else ""

def _textify(html):
    try: return BS(html or "", "html.parser").get_text(" ", strip=True)
    except Exception: return html or ""

def _brief(txt, n=1200):
    t = re.sub(r"\s+"," ", txt or "").strip()
    return (t[:n]+"…") if len(t)>n else t

def pick_hero_and_gallery(crawled, max_gallery=6):
    imgs = []
    for it in crawled:
        img = it.get("image") or it.get("og_image") or ""
        if img: imgs.append(img)
    random.shuffle(imgs)
    hero = imgs[0] if imgs else "https://via.placeholder.com/800x400?text=No+Image"
    gallery = imgs[1:max_gallery+1] if len(imgs) > 1 else []
    return hero, gallery

def build_post(category: str, cfg: dict):
    cat = (category or "auto").strip().lower()
    logger.info(f"[BUILD_POST] category={cat}")

    try:
        from crawler.generic_crawler import crawl_sources as _crawl
    except Exception:
        def _crawl(x): return []
    crawled = _crawl(cat) or []
    logger.info(f"[BUILD_POST] crawled count={len(crawled)}")

    # 본문 풍성하게 요약
    all_text = "\n".join([_textify(it.get("text") or it.get("html")) for it in crawled])
    summary_en = _brief(all_text, 1200) if all_text else ""
    summary_kr = _to_korean(summary_en) if summary_en else ""
    if not summary_kr: summary_kr = "자동 한글 요약: " + (summary_en[:720] + "…") if summary_en else ""

    logger.info(f"[SUMMARY] summary_en={summary_en[:60]}... summary_kr={summary_kr[:60]}...")

    # 추천제품 카드 생성/보장
    try:
        from services.recommender import recommend_products as _recommend_products
    except Exception:
        def _recommend_products(cat, crawled, topic=None, region="KR", limit=6): return []
    raw_products = _recommend_products(cat, crawled, topic={"title": summary_en}, region="KR", limit=6) or []
    # 6개 미만이면 추가 placeholder 보장
    if not raw_products or len(raw_products)<6:
        # fallback: 크롤링 항목 기반 (제품 아닌 경우는 Amazon/Coupang/주제키워드 placeholder 활용)
        fallback = []
        for it in crawled[:6-len(raw_products)]:
            fallback.append({
                "title": it.get("title") or "추천 제품",
                "image": it.get("image") or it.get("og_image") or "https://via.placeholder.com/220x160?text=No+Image",
                "url": it.get("url"),
                "btn_text": "상세보기"
            })
        while len(fallback)<6:
            fallback.append({
                "title":"Amazon Best", 
                "image": "https://via.placeholder.com/220x160?text=Amazon", 
                "url": "https://www.amazon.com/", "btn_text": "구매하기"
            })
        raw_products.extend(fallback[:6-len(raw_products)])
    product_cards = raw_products[:6]

    hero_image_url, gallery = pick_hero_and_gallery(crawled)
    logger.info(f"[HERO_IMG] hero={hero_image_url}")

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
