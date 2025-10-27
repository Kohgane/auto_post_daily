# -*- coding: utf-8 -*-
import random
from bs4 import BeautifulSoup as BS

def _extract_text(html):
    try:
        return BS(html or "", "html.parser").get_text(" ", strip=True)
    except Exception:
        return html or ""

def summarize_crawled(items, max_len=900):
    texts, citations = [], []
    for it in (items or [])[:6]:
        txt = _extract_text(it.get("html"))
        if txt:
            texts.append(txt)
        url = it.get("url")
        if url:
            citations.append({"title": url, "url": url})
    joined = " ".join(texts)[: max_len]
    if not joined:
        joined = "자료를 요약하는 중입니다. 곧 실제 크롤링 요약이 채워집니다."
    return joined, citations

def personal_take(category, items, summary):
    base = {
        "travel": "현실적인 동선/예산/날씨 변수를 먼저 보고, 과밀 코스는 과감히 덜어내는 게 좋다.",
        "tech": "초기에는 비용/지연/품질의 균형을 잡고, 캐시와 큐 관리를 일찍 도입해야 확장성이 나온다.",
        "crypto": "단기 변동성보다 실제 사용처가 분명한 프로토콜에 집중하는 편이 리스크 대비 효율적이다.",
        "photo": "장비보다 구도/빛/거리감이 결과를 좌우한다. 후보정은 최소한의 보정으로 방향성을 잡자.",
        "fashion": "캡슐 워드로브로 기본 실루엣을 만들고, 소재/핏을 바꾸며 시즌 변주를 준다.",
        "kbeauty": "피부타입/성분 상성 체크가 핵심. 레이어링은 3단계를 기본으로 맞춘다.",
        "books": "이 책이 유용하려면 당장 적용할 과제가 하나라도 있어야 한다.",
        "music": "초반 트랙과 후반 트랙의 결이 다르면 청취 경험이 갈린다.",
        "movie": "전개 리듬/미장센/사운드가 메시지와 일치하면 몰입감이 올라간다.",
    }
    return base.get((category or "").lower(), "핵심만 빠르게 검토하고, 실행 가능한 선택지부터 시도한다.")

def random_title_en(category):
    c = (category or "Guide").capitalize()
    pool = [
        f"{c} — A Practical Guide You Can Use Today",
        f"Today’s {c}: Fast Summary, Real Tips, My Take",
        f"{c} — What Matters Now (and How to Apply It)",
        f"{c} — 오늘 바로 써먹는 가이드",
        f"{c} Deep Dive: Links · Images · Picks",
    ]
    return random.choice(pool)
