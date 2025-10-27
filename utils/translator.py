# -*- coding: utf-8 -*-
import os

def to_korean(text: str) -> str:
    """
    간단 번역 자리채움: 실제 번역 API 없을 때도 글이 비지 않게 보장.
    나중에 Papago/Google 번역 연동 시 이 함수 내부만 교체.
    """
    t = (text or "").strip()
    if not t:
        return ""
    # 프리셋 강제 한국어 제목/문장 변환 느낌 (간단 의역)
    return "요약 번역: " + t
