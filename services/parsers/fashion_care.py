# -*- coding: utf-8 -*-
"""
Fashion 소재/세탁팁 파서
- 기사/블로그에서 'Wool/Denim/Cotton/Leather/Down' 등 키워드 주변의
  <ul><li> 항목과 문단을 추출해 테이블화
"""
from bs4 import BeautifulSoup as BS
import re

MATS = ("wool","cashmere","cotton","linen","denim","leather","suede","nylon","polyester","silk","down","goose","feather")
CARE_WORDS = ("wash","hand wash","dry clean","air dry","iron","bleach","cold","warm","shrinks","stain","storage","세탁","건조","표백","드라이","보관","수축","얼룩")

def _clean(s): 
    return re.sub(r"\s+"," ", (s or "").strip())

def extract_fabric_care(crawled_items, limit=10):
    rows = []
    for it in crawled_items or []:
        html = it.get("html") or ""
        if not html: continue
        soup = BS(html, "html.parser")
        text = soup.get_text(" ", strip=True).lower()
        if not any(m in text for m in MATS): 
            continue

        # 리스트 기반 우선 수집
        for ul in soup.find_all(("ul","ol")):
            for li in ul.find_all("li"):
                t = _clean(li.get_text(" ", strip=True))
                tl = t.lower()
                if not t: continue
                if any(m in tl for m in MATS) or any(k in tl for k in CARE_WORDS):
                    # 간단한 규칙: " 소재 — 팁"
                    mat = next((m for m in MATS if m in tl), "")
                    rows.append({"material": mat.capitalize() or "Fabric", "tip": t[:200]})
                    if len(rows) >= limit: return rows

        # 보조: 문단 스캔
        for p in soup.find_all("p"):
            t = _clean(p.get_text(" ", strip=True))
            tl = t.lower()
            if any(m in tl for m in MATS) and any(k in tl for k in CARE_WORDS):
                mat = next((m for m in MATS if m in tl), "")
                rows.append({"material": mat.capitalize() or "Fabric", "tip": t[:200]})
                if len(rows) >= limit: return rows
    return rows[:limit]