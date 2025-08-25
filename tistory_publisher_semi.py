# -*- coding: utf-8 -*-
import os, json, re
from datetime import datetime

NOTICE_HTML = "<p>※ 본 글에는 제휴 링크가 포함되어 있습니다. 이 링크를 통해 구매 시, 작성자는 일정 수수료를 받을 수 있습니다.</p>"

def inject_ads_and_affiliates(html, adsense_code=None, notice_html=NOTICE_HTML, category="", affiliates_cfg=None, coupang_links=None, amazon_links=None):
    # -*- coding: utf-8 -*-
import os, re
from datetime import datetime

NOTICE_HTML = "<p>※ 본 글에는 제휴 링크가 포함되어 있습니다. 이 링크를 통해 구매 시, 작성자는 일정 수수료를 받을 수 있습니다.</p>"

def _gather_affiliate_snippets(category, affiliates_cfg, coupang_links, amazon_links):
    """카테고리별 + 공통(common) 링크를 합쳐 HTML 리스트로 반환"""
    out = []
    providers = (affiliates_cfg or {}).get("providers", {})

    # 쿠팡
    if providers.get("coupang") and coupang_links:
        # category 키 우선
        if category and category in coupang_links:
            out += coupang_links.get(category, [])
        # 공통
        out += coupang_links.get("common", [])

    # 아마존
    if providers.get("amazon") and amazon_links:
        if category and category in amazon_links:
            out += amazon_links.get(category, [])
        out += amazon_links.get("common", [])

    # 중복 제거(그대로 순서 유지)
    seen = set()
    dedup = []
    for html in out:
        if html not in seen:
            seen.add(html)
            dedup.append(html)
    return dedup

def _insert_after_paragraph(html, snippet, after_n=2):
    """간단한 단락 기준 삽입: </p> N번째 뒤에 snippet 삽입"""
    try:
        parts = re.split(r'(</p>)', html, flags=re.I)
        if len(parts) < 2:
            return snippet + html  # 단락이 없다면 맨 앞에
        # after_n 뒤에 삽입
        idx = 0
        close_count = 0
        for i, token in enumerate(parts):
            if token.lower() == '</p>':
                close_count += 1
                if close_count == after_n:
                    idx = i + 1
                    break
        if close_count < after_n:
            # 단락 수가 적으면 맨 끝에 붙임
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
    affiliates_insert_at="end"  # "end" 또는 숫자(문단 뒤)
):
    """
    - AdSense: 지정 문단 뒤 삽입
    - 고지문: 본문 맨 앞에 삽입
    - 제휴링크: exclude_categories에 없을 때만 삽입
      * coupang_links.json / amazon_links.json 의 category + common 키를 합쳐 붙임
    """
    ex = set((affiliates_cfg or {}).get("exclude_categories", []))
    use_affiliates = (category not in ex)

    out = html

    # 1) 광고(AdSense)
    if adsense_code:
        out = _insert_after_paragraph(out, adsense_code, after_n=adsense_insert_after)

    # 2) 고지문(맨 앞)
    if notice_html:
        out = (notice_html + "\n") + out

    # 3) 제휴 링크
    if use_affiliates:
        tail_snippets = _gather_affiliate_snippets(category, affiliates_cfg, coupang_links, amazon_links)
        if tail_snippets:
            block = "<hr/>\n" + "\n".join(tail_snippets)
            if isinstance(affiliates_insert_at, int):
                out = _insert_after_paragraph(out, block, after_n=max(1, affiliates_insert_at))
            else:
                # "end" 기본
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


def build_tistory_pack(title, html):
    os.makedirs("tistory_out", exist_ok=True)
    fname = datetime.now().strftime("%Y%m%d_%H%M_") + re.sub(r'[^가-힣A-Za-z0-9_]+','_', title) + ".html"
    path = os.path.join("tistory_out", fname)
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    return path
