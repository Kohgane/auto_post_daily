# -*- coding: utf-8 -*-
"""
K-Beauty 성분/주의성분 파서
- incidecoder / beautypedia 류 문서에서 성분 테이블/리스트를 추출
- 완전히 '크롤 텍스트'만 사용
"""
from bs4 import BeautifulSoup as BS
import re

KEYS = ("ingredient","purpose","note","safety")

ROW_WORDS = (
    "ingredient","성분","purpose","benefit","usage","function",
    "note","주의","warning","irritant","allergenic","comedo",
    "safety","ewg","score","grade",
)

def _clean(t): 
    return re.sub(r"\s+"," ", (t or "").strip())

def _rows_from_table(tbl):
    rows = []
    for tr in tbl.find_all("tr"):
        cols = [c.get_text(" ", strip=True) for c in tr.find_all(("td","th"))]
        if len(cols) < 2: 
            continue
        txt = " ".join(cols)
        low = txt.lower()
        if not any(w in low for w in ROW_WORDS):
            # 실제 데이터 행으로 가정
            rows.append({
                "ingredient": cols[0][:80] if cols else "",
                "purpose":    (cols[1] if len(cols)>1 else "")[:140],
                "note":       (cols[2] if len(cols)>2 else "")[:140],
                "safety":     (cols[3] if len(cols)>3 else "")[:40],
            })
    return rows

def _rows_from_lists(soup):
    rows = []
    for ul in soup.find_all(("ul","ol")):
        items = ul.find_all("li")
        if len(items) < 3: continue
        for li in items[:10]:
            t = li.get_text(" ", strip=True)
            if not t: continue
            # e.g. "Niacinamide — brightening (EWG 1)"
            m = re.match(r"([^–—\-:]+)\s*[–—\-:]\s*(.*)", t)
            if m:
                ing, rest = m.group(1), m.group(2)
                rows.append({
                    "ingredient": _clean(ing)[:80],
                    "purpose": _clean(rest)[:160],
                    "note": "",
                    "safety": "",
                })
            else:
                rows.append({"ingredient": _clean(t)[:80], "purpose":"", "note":"", "safety":""})
        if len(rows) >= 10: break
    return rows

def extract_ingredients(crawled_items, limit=12):
    """
    crawled_items: generators.py에서 만든 [{'html','url','title',...}, ...]
    return: [{'ingredient','purpose','note','safety'}, ...]
    """
    out = []
    for it in crawled_items or []:
        html = it.get("html") or ""
        if not html: continue
        soup = BS(html, "html.parser")

        # 1) 명시 테이블 우선
        for tbl in soup.find_all("table"):
            rows = _rows_from_table(tbl)
            for r in rows:
                if len(out) >= limit: break
                if r["ingredient"]:
                    out.append(r)
            if len(out) >= limit: break
        if len(out) >= limit: break

        # 2) 리스트 기반 보조
        if len(out) < limit:
            rows = _rows_from_lists(soup)
            for r in rows:
                if len(out) >= limit: break
                out.append(r)
    return out[:limit]