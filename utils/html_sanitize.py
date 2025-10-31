# -*- coding: utf-8 -*-
# -*- coding: utf-8 -*-
import re
import bleach
from bs4 import BeautifulSoup as BS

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

def strip_scripts(src: str) -> str:
    """<script>…</script> 제거만 수행. 인자 이름은 src 로 고정."""
    if not src:
        return ""
    s = re.sub(r"<script\b[^>]*>.*?</script>", "", src, flags=re.IGNORECASE|re.DOTALL)
    return s

def replace_adsense_with_shortcode(src: str) -> str:
    """
    adsbygoogle 블록을 [adsense] 숏코드로 치환.
    - 인자 이름은 src 로 고정. 절대 전역 'html' 참조하지 않음.
    """
    if not src:
        return ""
    out = re.sub(r"<ins class=\"adsbygoogle\".*?</ins>\s*", "[adsense]", src, flags=re.IGNORECASE|re.DOTALL)
    # 남아있는 <script>는 치환하지 않고 strip_scripts에서 제거됨
    return out

def sanitize_html(src: str) -> str:
    if not src:
        return ""
    return bleach.clean(
        src,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRS,
        protocols=ALLOWED_PROTOCOLS,
        strip=False
    )

def text_len(src: str) -> int:
    try:
        return len(BS(src or "", "html.parser").get_text(" ", strip=True))
    except Exception:
        return 0
    
_SCRIPT_RE = re.compile(r"<script\b[^<]*(?:(?!<\/script>)<[^<]*)*<\/script>", re.IGNORECASE | re.DOTALL)
_ADSENSE_RE = re.compile(r'<ins\s+class="adsbygoogle"[^>]*>.*?<\/ins>\s*', re.IGNORECASE | re.DOTALL)
