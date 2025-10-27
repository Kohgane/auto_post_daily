# -*- coding: utf-8 -*-
import random
from bs4 import BeautifulSoup as BS

def _extract_text(html):
    try:
        return BS(html or "", "html.parser").get_text(" ", strip=True)
    except Exception:
        return html or ""

def _bulletize(text: str, k: int = 6):
    if not text: return ""
    words = text.split()
    # 가볍게 문장 단위로 쪼갠 느낌의 리스트
    chunks = [" ".join(words[i:i+18]) for i in range(0, min(len(words), k*18), 18)]
    return "<ul class='check'>" + "".join(f"<li>{c}</li>" for c in chunks) + "</ul>"

def summarize_crawled(items, max_len=900):
    texts, citations, titles = [], [], []
    for it in (items or [])[:8]:
        txt = _extract_text(it.get("html"))
        if txt:
            texts.append(txt)
        url = it.get("url")
        if url and not any(c["url"] == url for c in citations):
            citations.append({"title": it.get("title") or url, "url": url})
        if it.get("title"): titles.append(it["title"])
    joined = " ".join(texts)[: max_len]
    if not joined:
        joined = "자료를 요약하는 중입니다. 곧 실제 크롤링 요약이 채워집니다."
    # 요약 + 핵심 포인트 블릿
    return f"<p>{joined}</p>{_bulletize(joined, k=6)}", citations

TAKES = {
    "travel": [
        "과밀 코스는 과감히 덜어내고, 이동 시간과 피로도를 먼저 최적화한다.",
        "성수기라도 아침/폐장 직전 타임에 동선을 짜면 대기열을 많이 줄일 수 있다.",
        "예약/결제/교통카드까지 선행 세팅하면 현지 변수에 덜 흔들린다.",
    ],
    "tech": [
        "초기엔 성능보다 안정성·관측성을 먼저 확보하는 편이 전체 속도를 높인다.",
        "캐시/큐/서킷브레이커 같은 기본기를 일찍 도입하면 스케일 부담이 줄어든다.",
    ],
    "crypto": [
        "토큰 가격보다 실제 사용처·수익흐름을 먼저 점검한다.",
        "온체인 데이터는 지표 하나로 단정하지 말고, 최소 3개 이상 교차 확인한다.",
    ],
    "photo": [
        "장비보다 구도·빛·거리감이 사진을 바꾼다. 후보정은 일관된 방향으로.",
    ],
    "fashion": [
        "캡슐 워드로브로 실루엣을 고정하고 소재/핏으로 계절감을 준다.",
    ],
    "kbeauty": [
        "피부타입과 성분 상성이 우선. 과한 레이어링은 트러블의 지름길이다.",
    ],
    "books": [
        "당장 적용할 과제를 1개라도 뽑아내면 독서 ROI가 급격히 높아진다.",
    ],
    "music": [
        "전개 리듬과 사운드 텍스처가 메시지와 맞아떨어질 때 몰입도가 오른다.",
    ],
    "movie": [
        "미장센/컷 길이/음향의 합이 이야기의 감정을 설득한다.",
    ],
}

def personal_take(category, items, summary_html):
    c = (category or "").lower()
    pool = TAKES.get(c) or ["핵심만 빠르게 검토하고, 실행 가능한 선택지부터 시도한다."]
    picks = random.sample(pool, k=min(2, len(pool)))
    return "<p>" + " ".join(picks) + "</p>" + _bulletize(BS(summary_html, "html.parser").get_text(" ", strip=True), k=4)

def random_title_en(category):
    c = (category or "Guide").capitalize()
    pool = [
        f"{c} — A Practical Guide You Can Use Today",
        f"Today’s {c}: Fast Summary, Real Tips, My Take",
        f"{c} — What Matters Now (and How to Apply It)",
        f"{c} Deep Dive: Links · Images · Picks",
    ]
    return random.choice(pool)