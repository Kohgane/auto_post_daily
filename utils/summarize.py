# -*- coding: utf-8 -*-
import re
from bs4 import BeautifulSoup as BS

_SENT_SPLIT = re.compile(r'(?<=[\.\!\?])\s+')

def _plain(text_or_html: str) -> str:
    if not text_or_html:
        return ""
    try:
        return BS(text_or_html, "html.parser").get_text(" ", strip=True)
    except Exception:
        return str(text_or_html)

def summarize_html(text_or_html: str, max_len: int = 500) -> str:
    """
    아주 단순/안전한 요약기:
    - HTML → 평문
    - 문장 단위로 앞에서부터 채워서 max_len 직전까지 합침
    - 너무 짧으면 원문 앞부분을 자름
    - 절대 외부 모델 호출 안 함 (크롤 텍스트만 사용)
    """
    plain = _plain(text_or_html)
    if not plain:
        return ""

    # 과도한 공백 정리
    plain = re.sub(r'\s+', ' ', plain).strip()

    # 문장 단위로 채우기
    parts = _SENT_SPLIT.split(plain)
    out = []
    cur = 0
    for s in parts:
        s = s.strip()
        if not s:
            continue
        if cur + len(s) + 1 > max_len:
            break
        out.append(s)
        cur += len(s) + 1

    if not out:
        # 문장 분리가 안 됐거나 첫 문장이 너무 길면 앞부분만 자른다
        return plain[:max_len]

    summary = " ".join(out).strip()
    # 너무 짧으면 약간 더 보태기
    if len(summary) < max_len * 0.6 and len(plain) > len(summary):
        tail = plain[len(summary):len(summary) + int(max_len*0.3)]
        summary = (summary + " " + tail).strip()

    return summary