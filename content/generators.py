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
    return "자동 한글 요약: " + (text[:720] + "…") if text else ""

def _textify(html):
    try: return BS(html or "", "html.parser").get_text(" ", strip=True)
    except Exception: return html or ""

def pick_hero_and_gallery(crawled, max_gallery=6):
    imgs = []
    for it in crawled:
        img = it.get("image") or it.get("og_image") or ""
        if img and img.startswith("http"): imgs.append(img)
    hero = imgs[0] if imgs else "https://via.placeholder.com/800x400?text=No+Image"
    gallery = imgs[1:max_gallery+1] if len(imgs) > 1 else []
    return hero, gallery

def summarize(text, sentences=6):
    try:
        # TextRank or OpenAI API 기반 요약 (생략 가능)
        if len(text) > 1000: return "\n".join(text.splitlines()[:sentences])
        return text
    except: return text

def build_post(category: str, cfg: dict):
    cat = (category or "auto").strip().lower()
    logger.info(f"[BUILD_POST] category={cat}")
    try:
        from crawler.generic_crawler import crawl_sources as _crawl
    except Exception:
        def _crawl(x): return []
    crawled = _crawl(cat) or []
    logger.info(f"[BUILD_POST] crawled count={len(crawled)}")

    # 본문 내용/요약 더 풍성하게
    main_title = crawled[0].get("title") if crawled else cat.capitalize()
    all_texts = [_textify(it.get("text") or it.get("html")) for it in crawled if it.get("text") or it.get("html")]
    all_text = "\n".join(all_texts)
    summary = summarize(all_text, sentences=8)
    summary_en = summary[:1200]
    summary_kr = _to_korean(summary_en)
    if not summary_kr: summary_kr = "자동 한글 요약: " + (summary_en[:720] + "…") if summary_en else ""

    logger.info(f"[SUMMARY] summary_en={summary_en[:60]}... summary_kr={summary_kr[:60]}...")

    # 추천제품: 주제/OG/Price/키워드로 명확하게 선별
    def _choose_products(crawled, limit=6):
        products = []
        for it in crawled:
            p = {}
            p['title'] = it.get("product") or it.get("title") or it.get("og_title") or "추천 제품"
            p['image'] = it.get("image") or it.get("og_image") or "https://via.placeholder.com/220x160?text=No+Image"
            p['url'] = it.get("url")
            p['btn_text'] = "구매하기" if "shop" in (p['url'] or "") else "상세보기"
            p['review'] = _textify(it.get("product_desc") or it.get("text") or "")[:120]
            products.append(p)
        # 6개 미만이면 placeholder+주제 키워드 랜덤으로 보장
        while len(products)<6:
            products.append({
                "title":"아마존 베스트셀러", 
                "image": "https://via.placeholder.com/220x160?text=Amazon", 
                "url": "https://www.amazon.com/", "btn_text": "구매하기", "review":""
            })
        return products[:6]

    product_cards = _choose_products(crawled, limit=6)

    hero_image_url, gallery = pick_hero_and_gallery(crawled)
    logger.info(f"[HERO_IMG] hero={hero_image_url}")

    post_url = (cfg or {}).get("post_url")
    html_out = env.get_template("base.html").render(
        title=main_title,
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
        "title": main_title,
        "html": html_out,
        "hero_image_url": hero_image_url,
        "product_cards": product_cards,
        "summary_en": summary_en,
        "summary_kr": summary_kr,
        "post_url": post_url
    }
