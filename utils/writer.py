# auto_post_daily/utils/writer.py
import random
from bs4 import BeautifulSoup as BS

def _extract_text(html):
    try:
        return BS(html or "", "html.parser").get_text(" ", strip=True)
    except Exception:
        return html or ""

def _bullet(text: str, k: int = 6, span: int = 18):
    if not text: return ""
    words = text.split()
    chunks = [" ".join(words[i:i+span]) for i in range(0, min(len(words), k*span), span)]
    return "<ul class='check'>" + "".join(f"<li>{c}</li>" for c in chunks) + "</ul>"

def summarize_crawled(items, max_len=1100):
    texts, citations, titles = [], [], []
    for it in (items or [])[:10]:
        txt = _extract_text(it.get("html"))
        if txt:
            texts.append(txt)
        url = it.get("url")
        if url and not any(c["url"] == url for c in citations):
            citations.append({"title": it.get("title") or url, "url": url})
        if it.get("title"): titles.append(it["title"])
    joined = " ".join(texts)[: max_len]
    if not joined:
        joined = "자료를 요약하는 중입니다. 곧 크롤링 요약이 채워집니다."
    # 본문 + 체크리스트 혼합
    html = f"<p>{joined}</p>{_bullet(joined, k=6, span=16)}"
    return html, citations

TAKES = {
    "travel": [
        "과밀 코스는 과감히 덜어내고 이동·대기 시간을 먼저 줄인다.",
        "예산·거리·날씨를 1차 필터로, 취향은 2차로 반영하면 실패율이 낮다.",
        "현지 결제·통신·교통 카드는 선행 세팅이 체감 품질을 좌우한다.",
    ],
    "tech": [
        "성능보다 안정성과 관측 가능성을 먼저 확보하면 전체 속도가 오른다.",
        "캐시/큐/리밋/서킷브레이커 등 기본기를 일찍 도입해 스케일 리스크를 줄인다.",
    ],
    "crypto": [
        "가격보다 사용처와 현금흐름을 먼저 확인한다.",
        "온체인 지표는 최소 3종 이상을 교차 검증한다.",
    ],
    "photo": ["구도·빛·거리감이 장비보다 결과를 좌우한다.", "후보정은 최소한으로 방향성을 통일한다."],
    "fashion": ["실루엣을 정하고 소재·핏으로 계절감을 더한다.", "과한 로고보다 핏과 길이가 체감을 만든다."],
    "kbeauty": ["성분 상성을 체크하고 레이어링은 3단계 내로 시작한다.", "트러블 땐 단계별로 원인 분리 테스트."],
    "books": ["책에서 당장 적용할 태스크를 1개라도 뽑아내야 ROI가 오른다."],
    "music": ["리듬과 텍스처가 메시지와 맞아떨어질 때 몰입도가 오른다."],
    "movie": ["미장센/컷/음향의 합이 감정선을 설득한다."],
}

def personal_take(category, items, summary_html):
    c = (category or "").lower()
    pool = TAKES.get(c) or ["핵심만 빠르게 검토하고 실행 가능한 선택지부터 시도한다."]
    picks = random.sample(pool, k=min(2, len(pool)))
    plain = BS(summary_html, "html.parser").get_text(" ", strip=True)
    return "<p>" + " ".join(picks) + "</p>" + _bullet(plain, k=4, span=20)

def random_title_en(category):  # 하위호환
    from .title import random_title
    return random_title(category)