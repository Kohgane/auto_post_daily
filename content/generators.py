# -*- coding: utf-8 -*-
import os, datetime
from bs4 import BeautifulSoup as BS
from jinja2 import Environment, FileSystemLoader, select_autoescape
# 상단 import에 추가
from utils.translate import to_korean
from services.product_extractor import extract_product_cards

from content.category_config import BASE_SOURCES, QUERY_BANK
from crawler.generic_crawler import crawl_with_queries
from services.product_extractor import extract_product_cards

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

def build_post(category: str, cfg: dict) -> dict:
    cat = (category or "auto").lower()
    if cat == "auto": cat = "photo"  # 로테이션이 cat을 채워주는 구조라면 제거해도 됨

    min_chars = int(os.environ.get("CRAWL_MIN_CHARS") or 1800)
    max_pages = int(os.environ.get("CRAWL_MAX_PAGES") or 24)

    base = BASE_SOURCES.get(cat) or []
    qbank = QUERY_BANK.get(cat) or ["guide","review","best"]
    # 1차 크롤
    items = crawl_with_queries(base, qbank[:6], min_chars=min_chars, max_pages=max_pages)
    # 길이 확인
    agg_len = sum(len((it.get("text") or "")) for it in items)
    if agg_len < min_chars and len(qbank) > 6:
        # 2차 확장
        items = crawl_with_queries(base, qbank, min_chars=min_chars, max_pages=max_pages)
    # 요약(EN) — 크롤 문단 요약 함수 그대로 사용
    summary_en = _make_summary(items, max_paras=8, max_len=280)

    # 번역(크롤 텍스트만)
    summary_kr = ""
    try:
        summary_kr = to_korean(BS(summary_en, "html.parser").get_text(" ", strip=True))
    except Exception:
        summary_kr = ""
    # 요약/근거/출처 — 크롤만으로
    thoughts_en = ""  # 하드필 금지 → 의견 섹션 제거(또는 summary에서 파생된 1~2줄만 유지하고 싶으면 여기에 생성)

    # 제품 카드 (이미지/링크 확정)
    product_cards = extract_product_cards(items, limit=8)

    # 이미지/히어로
    hero, gallery = _hero_and_gallery(items)

    # 출처
    sources = _make_sources(items, limit=12)

    # 템플릿 렌더
    now = datetime.datetime.now()
    meta_desc = BS(summary_en or "", "html.parser").get_text(" ", strip=True)[:280]
    tpl = env.get_template("base.html")
    html_out = tpl.render(
        title=f"{cat.capitalize()} — What Matters Now",
        category=cat, date_str=now.strftime("%Y-%m-%d"), date_year=now.strftime("%Y"),
        meta_desc=meta_desc,
        hero_image_url=hero, gallery=gallery,
        summary_en=summary_en, summary_kr=summary_kr,  # ← 한글 요약 주입
        thoughts_en="", thoughts_kr="",                # ← 하드필 금지 요구에 따라 비움
        product_cards=product_cards, sources=sources
    )

    return {
        "title": f"{cat.capitalize()} — What Matters Now",
        "slug": f"{cat}-what-matters-now",
        "category": cat,
        "html": html_out,
        "hero": hero,
        "labels": [cat],
        "meta_desc": meta_desc,
    }