# -*- coding: utf-8 -*-
import re
from bs4 import BeautifulSoup as BS

_SCRIPT_RE = re.compile(r"<script\b[^<]*(?:(?!<\/script>)<[^<]*)*<\/script>", re.IGNORECASE | re.DOTALL)
_ADSENSE_RE = re.compile(r'<ins\s+class="adsbygoogle"[^>]*>.*?<\/ins>\s*', re.IGNORECASE | re.DOTALL)

def strip_scripts(html: str) -> str:
    if not isinstance(html, str):
        return ""
    # script 제거
    html = _SCRIPT_RE.sub("", html)
    return html

def replace_adsense_with_shortcode(html: str) -> str:
    if not isinstance(html, str):
        return ""
    # adsense ins 태그 → [adsense]
    return _ADSENSE_RE.sub("[adsense]", html)

def text_len(html: str) -> int:
    try:
        return len(BS(html or "", "html.parser").get_text(" ", strip=True))
    except Exception:
        return len(html or "")