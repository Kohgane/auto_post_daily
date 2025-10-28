import random
from bs4 import BeautifulSoup as BS

def _extract_text(html):
    try: return BS(html or "", "html.parser").get_text(" ", strip=True)
    except Exception: return html or ""

def _bullets(text: str, k: int = 3, span: int = 18):
    if not text: return ""
    words = text.split()
    chunks = [" ".join(words[i:i+span]) for i in range(0, min(len(words), k*span), span)]
    return "<ul class='check'>" + "".join(f"<li>{c}</li>" for c in chunks) + "</ul>"

def summarize_crawled(items, max_len=700):
    texts, citations = [], []
    for it in (items or [])[:8]:
        txt = _extract_text(it.get("html"))
        if txt: texts.append(txt)
        url = it.get("url")
        if url and not any(c["url"] == url for c in citations):
            citations.append({"title": it.get("title") or url, "url": url})
    joined = " ".join(texts)[: max_len]
    if not joined:
        joined = "핵심을 빠르게 정리합니다. 주요 포인트는 링크와 이미지, 그리고 실제 적용 팁입니다."
    # 더 콤팩트: 1문단 + 3개 불릿
    html = f"<p>{joined}</p>{_bullets(joined, k=3, span=16)}"
    return html, citations

TAKES = {
    "photo": [
        "빛/거리/각도를 먼저 고정하면 장비가 따라온다.",
        "AF에 과의존하지 않고 거리감 훈련을 병행한다.",
        "후보정은 색/톤/콘트라스트 한 방향으로 최소화한다.",
    ],
    # 다른 카테고리도 유지 …
}

def personal_take(category, items, summary_html):
    c = (category or "").lower()
    pool = TAKES.get(c) or ["핵심만 추려 실행 가능한 선택지부터 시도한다."]
    picks = random.sample(pool, k=min(2, len(pool)))
    plain = BS(summary_html, "html.parser").get_text(" ", strip=True)
    return "<p>" + " ".join(picks) + "</p>" + _bullets(plain, k=2, span=20)

def random_title_en(category):
    from .title import random_title
    return random_title(category)