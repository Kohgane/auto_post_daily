from bs4 import BeautifulSoup
def has_image(html:str)->bool:
    if not html: return False
    s = BeautifulSoup(html, "html.parser")
    return bool(s.find("img"))
def char_len(html:str)->int:
    s = BeautifulSoup(html, "html.parser")
    return len(s.get_text(" ", strip=True))
def passes_quality(html:str, require_image=False, min_chars=800):
    if not html: return False
    if require_image and not has_image(html):
        return False
    if char_len(html) < min_chars:
        return False
    return True
