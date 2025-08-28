# -*- coding: utf-8 -*-
import os, re
from datetime import datetime
# -*- coding: utf-8 -*-
from tistory_publisher_semi import build_tistory_pack, inject_ads_and_affiliates

def publish_tistory(access_token, blog_name, title, content, visibility=0, category_id=0):
    """
    호환용 더미: 반자동 팩만 생성하고 '성공' 형태의 더미 응답 반환
    """
    path = build_tistory_pack(title, content)
    print("Tistory(반자동 호환) 팩 생성:", path)
    return {"tistory": {"status": "200", "pack_path": path}}

NOTICE_HTML = "<p>※ 본 글에는 제휴 링크가 포함되어 있습니다. 이 링크를 통해 구매 시, 작성자는 일정 수수료를 받을 수 있습니다.</p>"

def _gather_affiliate_snippets(category, affiliates_cfg, coupang_links, amazon_links):
    out = []
    providers = (affiliates_cfg or {}).get("providers", {})
    if providers.get("coupang") and coupang_links:
        if category and category in coupang_links:
            out += coupang_links.get(category, [])
        out += coupang_links.get("common", [])
    if providers.get("amazon") and amazon_links:
        if category and category in amazon_links:
            out += amazon_links.get(category, [])
        out += amazon_links.get("common", [])
    seen = set(); dedup = []
    for html in out:
        if html not in seen:
            seen.add(html); dedup.append(html)
    return dedup

def _insert_after_paragraph(html, snippet, after_n=2):
    try:
        import re
        parts = re.split(r'(</p>)', html, flags=re.I)
        if len(parts) < 2:
            return snippet + html
        idx = len(parts); close_count = 0
        for i, token in enumerate(parts):
            if token.lower() == '</p>':
                close_count += 1
                if close_count == after_n:
                    idx = i + 1
                    break
        if close_count < after_n:
            return html + snippet
        return "".join(parts[:idx] + [snippet] + parts[idx:])
    except:
        return html + snippet

def inject_ads_and_affiliates(
    html,
    adsense_code=None,
    notice_html=NOTICE_HTML,
    category="",
    affiliates_cfg=None,
    coupang_links=None,
    amazon_links=None,
    adsense_insert_after=2,
    affiliates_insert_at="end"
):
    ex = set((affiliates_cfg or {}).get("exclude_categories", []))
    use_affiliates = (category not in ex)
    out = html
    if adsense_code:
        out = _insert_after_paragraph(out, adsense_code, after_n=adsense_insert_after)
    if notice_html:
        out = (notice_html + "\n") + out
    if use_affiliates:
        tail_snippets = _gather_affiliate_snippets(category, affiliates_cfg, coupang_links, amazon_links)
        if tail_snippets:
            block = "<hr/>\n" + "\n".join(tail_snippets)
            if isinstance(affiliates_insert_at, int):
                out = _insert_after_paragraph(out, block, after_n=max(1, affiliates_insert_at))
            else:
                out = out + "\n" + block
    return out

def build_tistory_pack(title, html):
    os.makedirs("tistory_out", exist_ok=True)
    safe = re.sub(r'[^가-힣A-Za-z0-9_]+','_', title)
    fname = datetime.now().strftime("%Y%m%d_%H%M_") + safe + ".html"
    path = os.path.join("tistory_out", fname)
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    return path
