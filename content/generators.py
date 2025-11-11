# -*- coding: utf-8 -*-
import os, re, requests
from datetime import datetime
from collections import Counter
from bs4 import BeautifulSoup as BS
from jinja2 import Environment, FileSystemLoader

TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), "templates")
env = Environment(loader=FileSystemLoader(TEMPLATE_DIR))

def _to_korean(text: str) -> str:
    # GCP→Papago→fallback
    from google.cloud import translate_v2 as translate
    try:
        client = translate.Client()
        result = client.translate(text, target_language="ko")
        return result.get("translatedText")
    except: pass
    try:
        pid, psec = os.getenv("PAPAGO_CLIENT_ID"), os.getenv("PAPAGO_CLIENT_SECRET")
        if pid and psec:
            r = requests.post("https://openapi.naver.com/v1/papago/n2mt",
                              headers={"X-Naver-Client-Id": pid, "X-Naver-Client-Secret": psec},
                              data={"source":"en","target":"ko","text":text})
            j = r.json()
            return j.get("message",{}).get("result",{}).get("translatedText")
    except: pass
    return ""

def _brief(txt, n=900):
    t = re.sub(r"\s+"," ", txt or "").strip()
    return (t[:n]+"…") if len(t)>n else t

def _summarize_sentences(text, k=6):
    sents = re.split(r'(?<=[.!?])\s+', (text or "").strip())
    sents = [s.strip() for s in sents if len(s.strip())>30]
    if not sents: return ""
    uniq = list(dict.fromkeys(sents))
    scored = []
    for i,s in enumerate(uniq):
        score = max(0, 3 - i//6)
        scored.append((score, i, s))
    scored.sort(reverse=True)
    picks = [tup[2] for tup in scored[:k]]
    return " ".join(picks[:k])

# ---------- 추천기 연동/core --------------
try:
    from services.recommender import recommend_products as _recommend_products
except Exception:
    def _recommend_products(category, crawled, topic=None, region="KR", limit=8):
        return []

def build_post(category: str, cfg: dict):
    cat = (category or "auto").strip().lower()
    crawled = []  # crawl logic omitted
    all_text = "\n".join([(it.get("text") or "") for it in crawled]).strip()
    summary_en = _brief(_summarize_sentences(all_text, k=12), 1200) if all_text else ""
    summary_kr = _to_korean(summary_en) if summary_en else ""
    if not summary_kr: summary_kr = "자동 한글 요약: " + (summary_en[:750] + "…") if summary_en else ""
    # Recommendation
    raw_products = _recommend_products(cat, crawled, topic={"title": summary_en}, region="KR", limit=8)
    product_cards = raw_products if raw_products else []
    # template
    post_url = (cfg or {}).get("post_url")
    html_out = env.get_template("base.html").render(
        title="포스트 제목",
        category=cat,
        date_str=datetime.now().strftime("%Y-%m-%d"),
        hero_image_url=None,  # proper hero logic needed
        summary_en=summary_en, summary_kr=summary_kr,
        product_cards=product_cards,
        post_url=post_url
    )
    return {"title":"포스트 제목", "html":html_out, "summary_kr":summary_kr, "summary_en":summary_en,
            "product_cards":product_cards, "post_url":post_url}
