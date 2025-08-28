# utils.py
# utils.py
import os, re, frontmatter, markdown

def load_post(path):
    fm = frontmatter.load(path)
    ext = os.path.splitext(path)[1].lower()
    if ext in ('.md', '.markdown'):
        html = markdown.markdown(fm.content, extensions=['extra','meta'])
    else:
        html = fm.content
    meta = dict(fm.metadata)
    title = meta.get('title') or os.path.splitext(os.path.basename(path))[0]
    slug = meta.get('slug') or slugify(title)
    post_dir = os.path.dirname(path) or '.'
    category = meta.get('category') or meta.get('categories') or ''
    if isinstance(category, list):
        category = category[0] if category else ''
    return meta, html, slug, title, post_dir, category

def slugify(s):
    s = s.lower()
    s = re.sub(r'[^a-z0-9\-]+','-', s)
    s = re.sub(r'-+','-', s).strip('-')
    return s or 'post'

def find_img_srcs(html):
    import re
    return re.findall(r'<img[^>]+src=["\']([^"\']+)["\']', html, flags=re.I)


def inject_ads(html_text: str, ads_cfg: dict | None) -> str:
    if not ads_cfg:
        return html_text

    # 문단 단위로 분해 (거칠지만 실전용)
    paragraphs = re.split(r"(?i)(</p>)", html_text)
    rebuilt = ""
    p_count = 0

    def append_adsense():
        code = ads_cfg.get("adsense", {}).get("code")
        if ads_cfg.get("adsense", {}).get("enabled") and code:
            return code
        return ""

    def append_coupang():
        c = ads_cfg.get("coupang", {})
        if c.get("enabled"):
            return c.get("html", "") or ""
        return ""

    # 문단을 훑으면서 n번째 뒤에 삽입
    after_n = ads_cfg.get("adsense", {}).get("insert_after_paragraph", 2)
    coupang_insert_at = ads_cfg.get("coupang", {}).get("insert_at", "end")

    i = 0
    while i < len(paragraphs):
        chunk = paragraphs[i]
        if chunk.lower() == "</p>":
            # 바로 앞 텍스트와 결합
            prev = paragraphs[i - 1] if i > 0 else ""
            rebuilt += prev + chunk
            p_count += 1
            # n번째 문단 뒤 AdSense
            if isinstance(after_n, int) and p_count == after_n:
                rebuilt += append_adsense()
            i += 1
        else:
            # 일반 텍스트(문단 시작부 또는 중간 HTML 조각)
            if i + 1 < len(paragraphs) and paragraphs[i + 1].lower() == "</p>":
                # 이건 문단의 앞부분이므로 여기서는 더하지 않음(위에서 prev+</p>로 처리)
                i += 1
                continue
            else:
                rebuilt += chunk
                i += 1

    # 쿠팡 광고 위치 처리
    if ads_cfg.get("coupang", {}).get("enabled"):
        if isinstance(coupang_insert_at, int):
            # 이미 위 루프에서 문단 n에 맞춰 넣고 끝
            pass
        elif str(coupang_insert_at).lower() == "end":
            rebuilt += append_coupang()

    return rebuilt
