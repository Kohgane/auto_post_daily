# -*- coding: utf-8 -*-
import re
import bleach
from bs4 import BeautifulSoup as BS

ALLOWED_TAGS = [
    "p","br","hr","strong","em","b","i","u","blockquote","code","pre","ul","ol","li",
    "h1","h2","h3","h4","h5","h6","span","div","section","figure","figcaption",
    "a","img"
]
ALLOWED_ATTRS = {
    "a": ["href","title","target","rel","name","id","class","style"],
    "img": ["src","alt","title","width","height","loading","decoding","referrerpolicy","class","style"],
    "span": ["id","class","style"],
    "div": ["id","class","style"],
    "section": ["id","class","style"],
    "h1": ["id","class","style"], "h2": ["id","class","style"], "h3": ["id","class","style"],
    "h4": ["id","class","style"], "h5": ["id","class","style"], "h6": ["id","class","style"],
    "figure": ["class","style"], "figcaption": ["class","style"],
}
ALLOWED_PROTOCOLS = ["http","https","mailto"]

def strip_scripts(src: str) -> str:
    if not src:
        return ""
    return re.sub(r"<script\b[^>]*>.*?</script>", "", src, flags=re.IGNORECASE|re.DOTALL)

def replace_adsense_with_shortcode(src: str) -> str:
    if not src:
        return ""
    return re.sub(r"<ins class=\"adsbygoogle\".*?</ins>\s*", "[adsense]", src,
                  flags=re.IGNORECASE|re.DOTALL)

def insert_adsense_between_sections(src: str, interval: int = 3) -> str:
    """
    Insert [adsense] shortcodes between content sections.
    
    Args:
        src: HTML content
        interval: Insert ad after every N sections (default: 3)
    
    Returns:
        HTML with adsense shortcodes inserted
    """
    if not src:
        return ""
    
    # Split by h2 tags to find sections
    parts = re.split(r'(<h2[^>]*>.*?</h2>)', src, flags=re.IGNORECASE|re.DOTALL)
    
    result = []
    section_count = 0
    
    for i, part in enumerate(parts):
        result.append(part)
        
        # Check if this is an h2 tag
        if re.match(r'<h2[^>]*>.*?</h2>', part, re.IGNORECASE|re.DOTALL):
            section_count += 1
            
            # Insert adsense after every interval sections
            if section_count > 0 and section_count % interval == 0 and i < len(parts) - 1:
                result.append("\n[adsense]\n")
    
    return "".join(result)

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