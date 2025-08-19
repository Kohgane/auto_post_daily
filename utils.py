# utils.py
import os
import re
import frontmatter
import markdown

def load_post(path: str):
    """
    posts/<..>.md(.markdown) → (meta, html, slug, title, post_dir)
    md면 Markdown → HTML 변환, html 파일이면 본문 그대로 사용
    """
    fm = frontmatter.load(path)
    ext = os.path.splitext(path)[1].lower()
    if ext in (".md", ".markdown"):
        html = markdown.markdown(fm.content, extensions=["extra", "meta"])
    else:
        html = fm.content

    meta = dict(fm.metadata or {})
    title = meta.get("title") or os.path.splitext(os.path.basename(path))[0]
    slug = meta.get("slug") or slugify(title)
    post_dir = os.path.dirname(path) or "."
    return meta, html, slug, title, post_dir


def slugify(s: str) -> str:
    s = (s or "").lower()
    s = re.sub(r"[^a-z0-9\-]+", "-", s)
    s = re.sub(r"-+", "-", s).strip("-")
    return s or "post"


def find_img_srcs(html: str):
    # <img ... src="..."> 추출
    return re.findall(r'<img[^>]+src=["\\\']([^"\\\']+)["\\\']', html or "", flags=re.I)


def inject_ads(html: str, ads_cfg: dict, platform: str = "generic") -> str:
    """
    <p> 단위로 문단을 세어 특정 문단 뒤에 광고/배너 삽입.
    - platform == "tistory" 일 때는 스크립트 삽입을 피함(원하시면 로직 조정)
    - ads_cfg 예:
        {
          "adsense": {"enabled": true, "insert_after_paragraph": 2, "code": "<ins ...></ins>..."},
          "coupang": {"enabled": false, "insert_at": "end" | 3, "html": "<a ...>...</a>"}
        }
    """
    if not html:
        return html
    ads_cfg = ads_cfg or {}

    # 티스토리는 스크립트 차단 이슈가 많아 삽입 생략 (필요시 켜세요)
    if platform == "tistory":
        return html

    # '</p>' 기준으로 분해(구분 토큰 포함 유지)
    parts = re.split(r"(</p>)", html, flags=re.I)
    rebuilt = ""
    p_count = 0

    for i in range(0, len(parts), 2):
        segment = parts[i]
        closing = parts[i + 1] if i + 1 < len(parts) else ""
        if segment.strip():
            p_count += 1
        rebuilt += segment + closing

        # ----- AdSense 삽입 -----
        adsense = (ads_cfg.get("adsense") or {})
        if adsense.get("enabled"):
            after_n = int(adsense.get("insert_after_paragraph", 2) or 2)
            if p_count == after_n:
                rebuilt += adsense.get("code", "")

        # ----- Coupang 문단 위치 삽입 -----
        coup = (ads_cfg.get("coupang") or {})
        if coup.get("enabled"):
            insert_at = coup.get("insert_at", "end")
            if isinstance(insert_at, int) and p_count == insert_at:
                rebuilt += coup.get("html", "")

    # ----- Coupang 문서 끝 삽입 -----
    coup = (ads_cfg.get("coupang") or {})
    if coup.get("enabled") and coup.get("insert_at", "end") == "end":
        rebuilt += coup.get("html", "")

    return rebuilt
