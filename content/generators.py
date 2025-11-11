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

def pick_hero(crawled):
    # 진짜 OG/대표 이미지 우선 + https로만
    for it in crawled:
        img = it.get("og_image") or it.get("image") or ""
        if img.startswith("http"): return img
    return "https://via.placeholder.com/800x400?text=No+Image"

def summarize(text, sentences=7):
    lines = [l.strip() for l in text.split("\n") if len(l.strip()) > 20]
    if len(lines) >= sentences:
        return "\n".join(lines[:sentences])
    return text

def classify_link(url):
    # 제품, 뉴스, 블로그 등 출처별 자동 분류
    if not url: return "출처"
    dom = url.split("/")[2] if "://" in url else url
    if any(p in dom for p in ["amazon", "coupang", "store", "shop"]): return "구매하기"
    if any(p in dom for p in ["news", "arstechnica", "verge", "blogger"]): return "기사보기"
    return "출처"

def build_post(category: str, cfg: dict):
    cat = (category or "auto").strip().lower()
    logger.info(f"[BUILD_POST] category={cat}")
    try:
        from crawler.generic_crawler import crawl_sources as _crawl
    except Exception:
        def _crawl(x): return []
    crawled = _crawl(cat) or []
    logger.info(f"[BUILD_POST] crawled count={len(crawled)}")

    # 실제 기사/본문/요약 풍성하게
    main_title = crawled[0].get("title") if crawled else "뉴스 기사"
    all_texts = [_textify(it.get("text") or it.get("html")) for it in crawled if it.get("text") or it.get("html")]
    all_text = "\n".join(all_texts)
    summary = summarize(all_text, sentences=8)
    summary_en = summary[:1200]
    summary_kr = _to_korean(summary_en)
    if not summary_kr: summary_kr = "자동 한글 요약: " + (summary_en[:720] + "…") if summary_en else ""

    logger.info(f"[SUMMARY] summary_en={summary_en[:60]}... summary_kr={summary_kr[:60]}...")

    # 추천제품/추천링크: 실제 제품/뉴스/출처 구분 + 명칭 동적
    def _choose_products(crawled, limit=6):
        cards = []
        for it in crawled:
            title = it.get("product") or it.get("title") or "추천제품/기사"
            image = it.get("image") or it.get("og_image") or "https://via.placeholder.com/220x160?text=No+Image"
            url = it.get("url")
            btn_text = classify_link(url)
            review = _textify(it.get("product_desc") or it.get("text") or "")[:90]
            cards.append({"title": title, "image": image, "url": url, "btn_text": btn_text, "review": review})
        while len(cards) < limit:
            cards.append({
                "title":"추천 기사", 
                "image": "https://via.placeholder.com/220x160?text=News", 
                "url": None, "btn_text": "기사보기", "review":""
            })
        return cards[:limit]

    product_cards = _choose_products(crawled, limit=6)

    hero_image_url = pick_hero(crawled)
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
