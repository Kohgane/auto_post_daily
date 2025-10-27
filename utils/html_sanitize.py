# utils/html_sanitize.py
import re

_SCRIPT_RE = re.compile(r"<script\b[^>]*>.*?</script>", flags=re.IGNORECASE|re.DOTALL)
_EVENT_RE  = re.compile(r"\son\w+\s*=\s*\"[^\"]*\"", flags=re.IGNORECASE)  # onclick 등 단순 제거

def strip_scripts(html: str) -> str:
    if not html: return html
    html = _SCRIPT_RE.sub("", html)
    html = _EVENT_RE.sub("", html)
    return html

def replace_adsense_with_shortcode(html: str) -> str:
    if not html: return html
    # adsense 블록을 전부 [adsense]로 대체 (WP 전용)
    html = re.sub(r"<ins class=\"adsbygoogle\".*?</ins>\s*", "[adsense]", flags=re.IGNORECASE|re.DOTALL)
    return html
