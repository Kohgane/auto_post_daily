# -*- coding: utf-8 -*-
import os
from datetime import datetime
from jinja2 import Environment, FileSystemLoader, select_autoescape
# 상단 import에 추가
from services.product_extractor import extract_product_cards
from services.parsers.photo_fashion_beauty import parse_category
from utils.translate import to_korean
from bs4 import BeautifulSoup as BS
from content.category_config import BASE_SOURCES, QUERY_BANK
from crawler.generic_crawler import crawl_with_queries
from services.product_extractor import extract_product_cards
from utils.summarize import summarize_html

TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), "templates")
env = Environment(loader=FileSystemLoader(TEMPLATE_DIR),
                  autoescape=select_autoescape(["html", "xml"]))

def _text_len(html: str) -> int:
    try: return len(BS(html or "", "html.parser").get_text(" ", strip=True))
    except Exception: return len(html or "")

def _make_summary(items, max_paras=6, max_len=220):
    paras = []
    for it in items[:max_paras]:
        t = (it.get("title") or "").strip()
        s = (it.get("text") or "").strip()
        if not (t or s): continue
        if s: s = s.replace("\n"," ").strip()
        paras.append(f"<p><b>{t[:120]}</b> — {s[:max_len]}</p>")
    if not paras: paras = ["<p>Noisy day — but a few things stand out.</p>"]
    return "".join(paras)

def _make_sources(items, limit=12):
    out = []
    for it in items[:limit]:
        u = it.get("url"); t = it.get("title") or u
        if not u: continue
        out.append({"title": t[:140], "url": u})
    return out

def _hero_and_gallery(items):
    hero = None; gallery = []
    for it in items:
        og = it.get("og_image")
        imgs = it.get("images") or []
        if og and not hero: hero = og
        for u in [og] + imgs:
            if u and u not in gallery: gallery.append(u)
        if hero and len(gallery) >= 4: break
    return hero, gallery[:8]

def build_post(category, cfg):
    sources = BASE_SOURCES.get(category, [])
    crawled, product_cards = parse_category(category, sources)

    # 텍스트 요약
    all_text = " ".join(c["text"] for c in crawled)[:6000]
    summary_en = summarize_html(all_text, max_len=500)
    summary_kr = to_korean(BS(summary_en, "html.parser").get_text(" ", strip=True))

    # 이미지
    gallery = []
    for c in crawled:
        gallery += (c.get("images") or [])
    gallery = gallery[:6]
    hero = gallery[0] if gallery else None

    # 출처
    sources_data = [{"title": c["title"], "url": c["url"]} for c in crawled[:10]]

    # 템플릿 렌더
    html_out = env.get_template("base.html").render(
        title=f"{category.capitalize()} — What Matters Now",
        category=category,
        date_str=datetime.now().strftime("%Y-%m-%d"),
        summary_en=summary_en,
        summary_kr=summary_kr,
        hero_image_url=hero,
        gallery=gallery,
        product_cards=product_cards,
        sources=sources_data,
    )
    return {"title": f"{category.capitalize()} — What Matters Now", "html": html_out}
