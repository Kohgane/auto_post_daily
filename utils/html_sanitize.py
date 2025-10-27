# auto_post_daily/utils/html_sanitize.py
import re

# <script>...</script> 제거
_SCRIPT_RE = re.compile(r"<script\b[^>]*>.*?</script>", flags=re.IGNORECASE | re.DOTALL)

# onClick, onload 등 인라인 이벤트 제거 (양따옴표/홑따옴표 모두)
_EVENT_ATTR_RE = re.compile(r"\son\w+\s*=\s*(\"[^\"]*\"|'[^']*')", flags=re.IGNORECASE)

# adsense <ins class="adsbygoogle"> 블록 제거/치환 (따옴표 자유롭게)
_ADSENSE_INS_RE = re.compile(
    r"<ins\s+class=('|\")adsbygoogle('|\")[^>]*>.*?</ins>\s*",
    flags=re.IGNORECASE | re.DOTALL
)

def strip_scripts(html: str) -> str:
    if not html:
        return html
    html = _SCRIPT_RE.sub("", html)
    html = _EVENT_ATTR_RE.sub("", html)
    return html

def replace_adsense_with_shortcode(html: str) -> str:
    """
    WP 전송용: adsense <ins ...> 블록을 [adsense] 숏코드로 치환.
    """
    if not html:
        return html
    return _ADSENSE_INS_RE.sub("[adsense]", html)
