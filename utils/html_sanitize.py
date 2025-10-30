# -*- coding: utf-8 -*-
import re
from bs4 import BeautifulSoup as BS
import bleach

ALLOWED_TAGS = [
    "p","br","hr","strong","em","b","i","u","blockquote","code","pre","ul","ol","li",
    "h1","h2","h3","h4","h5","h6","span","div","section",
    "a","img","figure","figcaption"
]
ALLOWED_ATTRS = {
    "a": ["href","title","target","rel","name","id","class","style"],
    "img": ["src","alt","title","width","height","loading","referrerpolicy","decoding","class","style"],
    "span": ["id","class","style"],
    "div": ["id","class","style"],
    "section": ["id","class","style"],
    "h1": ["id","class","style"], "h2": ["id","class","style"], "h3": ["id","class","style"],
    "h4": ["id","class","style"], "h5": ["id","class","style"], "h6": ["id","class","style"],
}
ALLOWED_PROTOCOLS = ["http","https","mailto"]

def sanitize_html(html: str) -> str:
    return bleach.clean(
        html or "",
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRS,
        protocols=ALLOWED_PROTOCOLS,
        strip=False
    )
    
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