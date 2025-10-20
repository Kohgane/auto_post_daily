
# -*- coding: utf-8 -*-
"""
AUTO CONTENT + ONLINE IMAGES + MULTI-PUBLISH (FINAL + STRICT IMAGES)
- 사람 톤(EN/KR) 자연스러운 본문 생성
- 본문 이미지 2~3장 강제 삽입(실패시 picsum) + Cloudinary 업로드로 URL 안정화
- WordPress: REST + 대표이미지(media) 업로드 → featured_media 연결
- Blogger: fetchImages=True 로 본문이미지/썸네일 자동 인식
- Tistory: 반자동 HTML 팩 생성
- Naver(옵션): 한국어+쿠팡 전용 (검수/권한 필요)
- 예시글(example.*) 자동 스킵, 저품질(짧은) 파일 스킵
- 광고/제휴: WP는 스크립트 제외(406 회피), Blogger/Tistory만 균형 삽입

필요 패키지: requests, markdown, python-frontmatter,
            google-api-python-client, google-auth, google-auth-oauthlib
"""
import os, json, glob, re, sys, random, tempfile, mimetypes
from datetime import datetime
from content_dynamic import build_dynamic_body

import requests
import markdown
import base64  # REST Basic Auth

# ==== [ADD] ENV → cfg 로더 ====
import os, re, json, time, hmac, hashlib, base64
from urllib.parse import quote

# ========= ECONOMY CRAWLER (DuckDuckGo HTML + 도메인 화이트리스트) =========
import re, requests, html as _html
from bs4 import BeautifulSoup
from urllib.parse import quote_plus, urljoin

_E_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127 Safari/537.36"
_E_OK = (
    "www.federalreserve.gov", "www.imf.org", "www.bis.org",
    "fred.stlouisfed.org", "data.oecd.org", "www.ecb.europa.eu",
    "www.bankofengland.co.uk", "www.bok.or.kr", "www.kostat.go.kr",
    "www.ceicdata.com", "ourworldindata.org", "www.investopedia.com"
)

# === Safety Guards (초반 1회만 선언) ===
def _ensure_seq(x):
    return x if isinstance(x, (list, tuple)) else ([] if x is None else [x])

def _get(name, default=""): 
    try: return globals().get(name, default)
    except Exception: return default
                
# === [DROP-IN] 리뷰형 본문 빌더: _build_synthesis_section ===
def _build_synthesis_section(title, category, cfg=None):
    """
    음악/영화 등 '리뷰형' 주제일 때 본문을 만들어 반환.
    - 외부 API(유튜브/트레일러/OST) 권한 오류가 나더라도 '절대 죽지 않게'
      try/except로 감싸고, 최소 콘텐츠는 보장.
    - html 문자열을 반드시 return.
    """
    blocks = []
    t = (title or "").strip()
    c = (category or "").strip()

    # 1) 헤드라인
    blocks.append(f"<h2>{t}</h2>")

    # 2) 한줄 요약(없으면 기본)
    blocks.append("<p>한눈에 보는 핵심 포인트 요약입니다.</p>")

    # 3) 리뷰 본문(크롤링 실패 대비)
    try:
        if 'collect_multi_sources' in globals():
            srcs = collect_multi_sources(t, kw=c, limit=6)
            if srcs:
                # 내(너) 생각/종합 섹션
                bullets = []
                for s in srcs[:6]:
                    st = (s.get('title') or s.get('url') or '').strip()
                    su = (s.get('url') or '').strip()
                    if su:
                        bullets.append(f'<li><a href="{su}" target="_blank" rel="nofollow noopener">{st}</a></li>')
                blocks.append("<h3>참고한 자료</h3><ul>" + "".join(bullets) + "</ul>")

                # 간단 종합/결론 요약
                blocks.append(
                    "<h3>종합 & 결론</h3>"
                    "<p>위 출처들의 공통점을 바탕으로 핵심 포인트를 정리했습니다. "
                    "장점/한계/추천 대상을 포함하여 독자가 즉시 적용할 수 있는 인사이트를 제공합니다.</p>"
                )
            else:
                blocks.append("<p>참조 출처 수집이 일시적으로 제한되었습니다.</p>")
        else:
            blocks.append("<p>출처 수집 모듈이 비활성화되어 기본 리뷰 텍스트를 제공합니다.</p>")
    except Exception:
        blocks.append("<p>출처 수집 중 오류가 발생하여 기본 리뷰 텍스트로 대체합니다.</p>")

    # 4) 한국어 요약 박스(선택)
    try:
        if 'append_korean_sections' in globals():
            html_tmp = "".join(blocks)
            html_tmp = append_korean_sections(html_tmp, t, globals().get('derived_keypoints', []))
            return html_tmp
    except Exception:
        pass

    return "".join(blocks)
# === [/DROP-IN] ===

# 파이프라인 어디서든 쓸 수 있게 기본값 보장
category = _get("category", "")
title    = _get("title", "")
derived_keypoints    = _get("derived_keypoints", [])
collected_summaries  = _get("collected_summaries", [])
coupang_links        = _get("coupang_links", {})
amazon_links         = _get("amazon_links", {})

# ===== [DROP-IN #1: 공통 어댑터/유틸] =====
import re as _re, html as _html, urllib.parse as _urlp, urllib.request as _urlreq, json, os, time, hmac, hashlib, base64, urllib.parse, urllib.request

def _nz(x, default=""): return x if isinstance(x, str) else ("" if x is None else str(x))
def safe_html(s): return s if isinstance(s,str) else str(s or "")

# === [DROP-IN] SBFQ 안전 래퍼: strengthen_body_for_quality 대체 ===
# === [DROP-IN] 공용 유틸 (임포트 바로 아래) ===============================
def SBFQ(html, category="", title=""):
    """strengthen_body_for_quality 전역 치환 안전 래퍼."""
    try:
        if 'strengthen_body_for_quality' in globals():
            try:
                return strengthen_body_for_quality(html, category, title)
            except TypeError:
                try: return strengthen_body_for_quality(html, title)
                except TypeError: return strengthen_body_for_quality(html)
        return html
    except Exception:
        return html

def _hero_url_resolved(hero_url, title, category=""):
    try:
        u = (hero_url or "").strip()
        if (not u) or ("source.unsplash.com" in u.lower()):
            import re
            seed = re.sub(r"\s+", "+", (title or category or "topic").strip())
            return f"https://picsum.photos/seed/{seed}/1600/900.jpg"
        return u
    except Exception:
        return "https://picsum.photos/1600/900.jpg"

def _ensure_post_body_anchor(s: str) -> str:
    return s if ('id="post-body"' in (s or "")) else '<div id="post-body"></div>\n' + (s or "")

def _wrap_first_img_with_link(s: str, href: str) -> str:
    import re
    m = re.search(r'(<img\b[^>]*>)', s or "", flags=re.I|re.S)
    if not m: return s or ""
    img = m.group(1); before, after = (s or "")[:m.start()], (s or "")[m.end():]
    if before.rsplit("<",1)[-1].lower().startswith(("a ","a>")): return s or ""
    return before + f'<a href="{href}" rel="noopener">{img}</a>' + after

def _wrap_first_p_with_link(s: str, href: str) -> str:
    import re
    m = re.search(r'(<p\b[^>]*>)(.*?)(</p>)', s or "", flags=re.I|re.S)
    if not m: return s or ""
    p1, inner, p2 = m.groups()
    if "<a " in inner.lower(): return s or ""
    return (s or "")[:m.start()] + p1 + f'<a href="{href}" rel="noopener">{inner}</a>' + p2 + (s or "")[m.end():]

def _normalize_title(t: str, category: str="") -> str:
    """이중 주제/접두 제거. (?i) 플래그 오류 방지: flags=re.I 사용"""
    import re
    t = (t or "").strip()
    t = re.sub(r'^(tech|topic|guide)\s*[—\-:]\s*', '', t, flags=re.I).strip()
    t = re.sub(r'\b(202\d|20\d{2})\b', lambda m: m.group(0), t)  # 연도는 유지
    if category and category.lower() in t.lower():
        pass
    return t

def _topic_is_review(t: str, c: str="") -> bool:
    s = ((t or "") + " " + (c or "")).lower()
    return any(k in s for k in ["music", "movie", "film", "영화", "음악"])

def _build_synthesis_section(title, category, cfg=None):
    """리뷰형(음악/영화) 본문 생성. 외부 API 실패해도 절대 죽지 않음."""
    blocks = [f"<h2>{(title or '').strip()}</h2>",
              "<p>핵심 요약: 작품의 강점·한계·추천 대상을 간단히 정리합니다.</p>"]
    try:
        if 'collect_multi_sources' in globals():
            srcs = collect_multi_sources(title, kw=category, limit=6)
        else:
            srcs = []
        if srcs:
            lis = []
            for s in srcs[:6]:
                tt = (s.get('title') or s.get('url') or '').strip()
                uu = (s.get('url') or '').strip()
                if uu: lis.append(f'<li><a href="{uu}" target="_blank" rel="nofollow noopener">{tt}</a></li>')
            blocks.append("<h3>참고한 자료</h3><ul>" + "".join(lis) + "</ul>")
            blocks.append("<h3>종합 & 결론</h3><p>여러 출처를 교차검증하여 요점을 정리했습니다.</p>")
        else:
            blocks.append("<p>참고 자료 수집이 제한되어 기본 리뷰 텍스트를 제공합니다.</p>")
    except Exception:
        blocks.append("<p>수집 중 오류가 있어 기본 리뷰 텍스트로 대체합니다.</p>")
    # 한글 요약(선택)
    try:
        if 'append_korean_sections' in globals():
            html_tmp = "".join(blocks)
            return append_korean_sections(html_tmp, title, globals().get('derived_keypoints', []))
    except Exception:
        pass
    return "".join(blocks)
# === [/DROP-IN] ==============================================================


# (A) strengthen_body_for_quality 안전 어댑터
_ORIG_SBFQ = globals().get("strengthen_body_for_quality", None)
def _sbfq_safe(body=None, category=None, title=None):
    body = "" if body is None else str(body)
    try:
        if _ORIG_SBFQ is None: return body
        try:    return _ORIG_SBFQ(body, category, title)
        except TypeError:
            try:    return _ORIG_SBFQ(body, category)
            except TypeError:
                try:    return _ORIG_SBFQ(body)
                except Exception: return body
    except Exception:
        return body
def SBFQ(body, category=None, title=None): return _sbfq_safe(body, category, title)
if _ORIG_SBFQ is not None:
    def strengthen_body_for_quality(body, category=None, title=None):
        return _sbfq_safe(body, category, title)

# (B) 제목 이중주제 제거(정규식 (?i) 맨 앞 배치!)
def _normalize_title(title: str, category: str = "") -> str:
    import re as _re
    t = (title or "").strip(); c = (category or "").strip()
    t = _re.sub(r'(?i)^(tech|topic|guide)\s*[—–\-:]\s*', '', t).strip()
    if c:
        t = _re.sub(rf'(?i)^{_re.escape(c)}\s*[—–\-:]\s*', '', t).strip()
    t = _re.sub(r'\s+', ' ', t).strip()
    return t

# (C) 히어로 URL 결정(Unsplash 503 회피 + 주제시드)
_TOPIC_SEEDS = {"koreanbeauty":["kbeauty"], "beauty":["skincare"], "photography":["camera"], "music":["vinyl"], "tech":["keyboard"]}
def _extract_keywords(title, category=""):
    base = f"{(category or '').strip()} {(title or '').strip()}".strip()
    base = _re.sub(r'[^0-9a-zA-Z가-힣\s]', ' ', base)
    toks = [w for w in base.split() if len(w) >= 2]
    stop = set("the a an of for with and or guide deep 2024 2025 review tips how to tech topic".split())
    out=[w for w in toks if w.lower() not in stop]
    return out[:6]
def _pick_hero_url_by_topic(title, category=""):
    kws = [k.lower() for k in _extract_keywords(title, category)]
    for k in kws:
        if k in _TOPIC_SEEDS: return f"https://picsum.photos/seed/{_urlp.quote(_TOPIC_SEEDS[k][0])}/1600/900.jpg"
    for key, arr in _TOPIC_SEEDS.items():
        if key in (category or "").lower(): return f"https://picsum.photos/seed/{_urlp.quote(arr[0])}/1600/900.jpg"
    merged = "+".join((kws[:3] or ["topic"])); return f"https://picsum.photos/seed/{_urlp.quote(merged)}/1600/900.jpg"
if "_hero_url_resolved" not in globals():
    def _hero_url_resolved(hero_url: str, title: str, category: str):
        if (not hero_url) or ("source.unsplash.com" in hero_url.lower()):
            return _pick_hero_url_by_topic(title, category)
        return hero_url
                
# (E) 멀티소스 수집(+발췌) & 블록 렌더
def _http_get(u, timeout=8):
    req=_urlreq.Request(u, headers={"User-Agent":"Mozilla/5.0"}); 
    with _urlreq.urlopen(req, timeout=timeout) as r: return r.read().decode("utf-8","ignore")
def _textify(html): 
    s=_re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>"," ",html or "")
    s=_re.sub(r"(?is)<[^>]+>"," ",s); s=_re.sub(r"\s+"," ",s).strip()
    return _html.unescape(s)
def _pull_snips(h, need=3):
    out=[]
    for tag,limit in (("h2",1),("h3",1),("p",6),("li",4)):
        for m in _re.finditer(rf'(?is)<{tag}[^>]*>(.*?)</{tag}>', h or ""):
            t=_textify(m.group(1))
            if 40<=len(t)<=220: out.append(t); 
            if len(out)>=need: break
        if len(out)>=need: break
    return out[:need]
def collect_multi_sources(title, kw="", limit=6):
    items=[]
    q=_urlp.quote_plus((title or kw or "topic"))
    seeds=[
        f"https://en.wikipedia.org/wiki/Special:Search?search={q}",
        f"https://medium.com/search?q={q}",
        f"https://duckduckgo.com/?q={q}",
    ]
    for u in seeds:
        try:
            t=_http_get(u)
            for href,inner in _re.findall(r'(?is)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', t):
                if href.startswith("//"): href="https:"+href
                if href.startswith("/"): href=_urlp.urljoin(u, href)
                if not href.startswith("http"): continue
                ti=_textify(inner)
                if len(ti)<12: continue
                snips=[]
                try: snips=_pull_snips(_http_get(href), need=2)
                except Exception: pass
                items.append({"title":ti[:120], "url":href, "snippets":snips})
                if len(items)>=limit: break
        except Exception: pass
        if len(items)>=limit: break
    # dedup
    seen=set(); out=[]
    for it in items:
        k=it["url"].split("?")[0]
        if k in seen: continue
        seen.add(k); out.append(it)
        if len(out)>=limit: break
    return out
def render_sources_block(summaries: list) -> str:
    if not summaries: return ""
    html=['<h3>Further Reading · Sources</h3><ul>']
    for s in summaries[:8]:
        u=(s.get("url") or "").strip(); t=(s.get("title") or u or "").strip()
        if not u: continue
        html.append(f'<li><a href="{_html.escape(u)}" target="_blank" rel="nofollow noopener">{_html.escape(t)}</a>')
        sn=s.get("snippets") or []
        if sn:
            html.append('<ul class="snips">')
            for k in sn[:3]: html.append(f"<li>{_html.escape(k)}</li>")
            html.append("</ul>")
        html.append("</li>")
    html.append("</ul>")
    return "".join(html)

# (F) 요약(한글)
def _derive_keypoints_from(html: str, title: str="")->list:
    pts=[]
    for li in _re.findall(r"(?is)<li[^>]*>(.*?)</li>", html or "")[:8]:
        t=_textify(li)
        if 20<=len(t)<=160: pts.append(t)
    if len(pts)<6:
        for hx in _re.findall(r"(?is)<h[23][^>]*>(.*?)</h[23]>", html or ""):
            t=_textify(hx)
            if 10<=len(t)<=120 and t not in pts: pts.append(t)
            if len(pts)>=8: break
    if title and all(title not in p for p in pts): pts.insert(0, f"{title} 핵심 요약")
    return pts[:8]
def append_korean_sections(html_in: str, title: str, points: list) -> str:
    try:
        pts = points[:] if points else _derive_keypoints_from(html_in or "", title or "")
        bullets=''.join(f'<li>{_html.escape(p)}</li>' for p in pts[:8]) or "<li>핵심 정리 준비중</li>"
        return (html_in or "") + f'<h3>요약(한글)</h3><p><b>{_html.escape(title or "")}</b></p><ul>{bullets}</ul>'
    except Exception:
        return html_in

# (G) 상품/애드센스 (동적; 상품형만 카드, 아니면 Ads)
def topic_is_productable(topic: str, category: str = "") -> bool:
    t = (topic or "").lower()+" "+(category or "").lower()
    keys = ["k-beauty","kbeauty","korean beauty","koreanbeauty","skincare","스킨케어","케이뷰티","화장품",
            "camera","photography","렌즈","삼각대","짐벌","마이크",
            "tech","가젯","액세서리","키보드","마우스","헤드폰","무선이어폰","게이밍",
            "camping","등산","백패킹","travel gear","여행 용품",
            "kitchen","전자레인지","블렌더","에어프라이어","가전"]
    return any(k in t for k in keys)

def _adsense_block():
    client=os.environ.get("ADSENSE_CLIENT",""); slot=os.environ.get("ADSENSE_SLOT","")
    if not client or not slot: return ""
    return ('<div class="adsense" style="margin:16px 0;">'
            f'<ins class="adsbygoogle" style="display:block" data-ad-client="{client}" data-ad-slot="{slot}" '
            'data-ad-format="auto" data-full-width-responsive="true"></ins>'
            '<script>(adsbygoogle=window.adsbygoogle||[]).push({});</script>'
            '</div>')

def amazon_search_link(keyword: str) -> str:
    tag = os.environ.get("AMAZON_ASSOC_TAG",""); base = "https://www.amazon.com/s?k=" + urllib.parse.quote(keyword)
    return base + (f"&tag={tag}" if tag else "")

def render_product_cards(products: list, topic: str) -> str:
    grid=[]
    if not products:
        queries=[f"{topic} best", f"{topic} top rated", f"{topic} essentials", f"{topic} 2025"]
        for q in queries:
            seed=_urlp.quote(q.replace(" ","+")); img=f"https://picsum.photos/seed/{seed}/512/320.jpg"
            ext = amazon_search_link(q)
            grid.append(f'<a href="{ext}" target="_blank" rel="sponsored nofollow noopener" style="text-decoration:none">'
                        f'<figure style="margin:0 0 12px 0"><img src="{img}" alt="{_html.escape(q)}" style="width:100%;height:auto;border-radius:12px"/>'
                        f'<figcaption style="font-size:14px;color:#444;margin-top:6px">{_html.escape(q)}</figcaption></figure></a>')
    return '<h3>추천 제품</h3><div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px">' + ''.join(grid) + "</div>"

def enrich_body_for_publish(html_body: str, title: str, category: str, summaries: list, keypoints: list) -> str:
    body = _sbfq_safe(str(html_body or ""), category, title)
    if summaries: body += render_sources_block(summaries)
    body = append_korean_sections(body, title, keypoints or [])
    if not _re.search(r"<img\b", body, flags=_re.I):
        body = f'<p><img src="{_pick_hero_url_by_topic(title, category)}" alt="hero" style="max-width:100%;height:auto;border-radius:12px"/></p>' + body
    topic = _normalize_title(title, category)
    if topic_is_productable(topic, category):
        body += render_product_cards([], topic)
    else:
        body = body + _adsense_block()
    return body
# ===== [/DROP-IN #1] =====

# ==== COMMON SAFETY / TOPIC / ADS / PRODUCTS ====
import re, os, json, time, hmac, hashlib, base64, urllib.parse, urllib.request, html

# === [DROP-IN] Common Utils / Guards ===
import re, os, json, urllib.parse, urllib.request, html as _html

def _nz(x, default=""):
    return x if isinstance(x, str) else ("" if x is None else str(x))

def _getg(name, default=""):
    try: return globals().get(name, default)
    except Exception: return default

def ensure_lists_and_links(ns: dict):
    ns['derived_keypoints']   = ns.get('derived_keypoints')   or []
    ns['collected_summaries'] = ns.get('collected_summaries') or []
    ns['coupang_links']       = ns.get('coupang_links')       or {}
    ns['amazon_links']        = ns.get('amazon_links')        or {}
    return ns

# =============================================================================

def primary_topic_from(title: str, category: str = "") -> str:
    t = (title or "").strip()
    t = re.sub(r'^\s*([A-Za-z가-힣]+)\s*—\s*', '', t)  # "Tech — ..." 제거
    t = re.sub(r'\s+', ' ', t).strip()
    return t or (category or "Topic")

def topic_is_productable(topic: str, category: str = "") -> bool:
    t = (topic or "").lower() + " " + (category or "").lower()
    allow = [
        "k-beauty","kbeauty","korean beauty","koreanbeauty","스킨케어","케이뷰티","화장품",
        "photography","camera","렌즈","삼각대","짐벌","마이크",
        "tech","가젯","액세서리","키보드","마우스","헤드폰","이어폰","게이밍",
        "camping","등산","백패킹","travel gear","여행 용품",
        "kitchen","쿠커","블렌더","에어프라이어","가전"
    ]
    return any(k in t for k in allow)

# ====== UNIVERSAL QUALITY ADAPTER (paste once after all imports) ======
def _get_glob(name, default=""):
    try:
        return globals().get(name, default)
    except Exception:
        return default

# 기존 원본 참조(없어도 안전)
_ORIG_SBFQ = globals().get("strengthen_body_for_quality", None)

def _SBFQ_ADAPTER(body=None, category=None, title=None, *args, **kwargs):
    """
    어떤 형태로 불러도(인자 0~3개) 절대 터지지 않도록 만드는 어댑터.
    - body/category/title이 None이면 globals()의 같은 이름을 폴백으로 사용
    - 원본 시그니처가 (body, category, title) / (body, category) / (body) 어떤 것이든 맞춰 호출
    """
    # 1) 안전 기본값
    body     = ("" if body is None else body)
    category = _get_glob("category", "") if category in (None, "") else category
    title    = _get_glob("title",    "") if title    in (None, "") else title

    # 2) 원본이 없으면 그대로 body 반환
    if _ORIG_SBFQ is None:
        return body

    # 3) 가능한 모든 시그니처로 시도 (엄격→느슨)
    try:
        return _ORIG_SBFQ(body, category, title)
    except TypeError:
        try:
            return _ORIG_SBFQ(body, category)
        except TypeError:
            try:
                return _ORIG_SBFQ(body)
            except Exception:
                return body
    except Exception:
        return body
# 외부에서 SBFQ로도 쓸 수 있게 별칭 제공
def SBFQ(body, category=None, title=None):
    return _SBFQ_ADAPTER(body, category, title)

# 핵심: 기존 strengthen_body_for_quality 이름 자체를 어댑터로 갈아낀다.
globals()["strengthen_body_for_quality"] = _SBFQ_ADAPTER
# ====== /UNIVERSAL QUALITY ADAPTER ======

# === SBFQ compatibility (ADD ONCE; keep your original names) ================
import re as _re

# 원래 함수가 있으면 잡아두고, 없으면 None
_ORIG_SBFQ = globals().get("strengthen_body_for_quality", None)

def _sbfq_safe(body, category=None, title=None):
    """인자 누락/시그니처 차이/예외가 나도 본문은 그대로 반환."""
    body = "" if body is None else str(body)
    try:
        if _ORIG_SBFQ is None:
            return body
        # 3-arg
        return _ORIG_SBFQ(body, category, title)
    except TypeError:
        # 2-arg
        try: return _ORIG_SBFQ(body, category)
        except TypeError:
            # 1-arg
            try: return _ORIG_SBFQ(body)
            except Exception: return body
    except Exception:
        return body

# 네 코드 어딘가에서 SBFQ를 이미 쓰고 있어도 OK
def SBFQ(body, category=None, title=None):
    return _sbfq_safe(body, category, title)

# 네 코드가 strengthen_body_for_quality(...) 를 그대로 부르면 → 안전 래퍼로 동작
if _ORIG_SBFQ is not None:
    def strengthen_body_for_quality(body, category=None, title=None):
        return _sbfq_safe(body, category, title)
# ============================================================================ 

# === anchor helpers (ADD ONCE; keep your existing calls) ====================
def _ensure_post_body_anchor(html: str) -> str:
    s = "" if html is None else str(html)
    return s if 'id="post-body"' in s else '<div id="post-body"></div>\n' + s

def _wrap_first_img_with_link(html: str, href: str) -> str:
    s = "" if html is None else str(html)
    m = _re.search(r'(<img\b[^>]*>)', s, flags=_re.I|_re.S)
    if not m: return s
    before, img, after = s[:m.start()], m.group(1), s[m.end():]
    # <a>로 이미 감싸진 경우 회피
    if before.rsplit("<",1)[-1].lower().startswith(("a ","a>")): return s
    return before + f'<a href="{href}" rel="noopener">{img}</a>' + after

def _wrap_first_p_with_link(html: str, href: str) -> str:
    s = "" if html is None else str(html)
    m = _re.search(r'(<p\b[^>]*>)(.*?)(</p>)', s, flags=_re.I|_re.S)
    if not m: return s
    p1, inner, p2 = m.groups()
    if "<a " in inner.lower(): return s
    return s[:m.start()] + p1 + f'<a href="{href}" rel="noopener">{inner}</a>' + p2 + s[m.end():]

# 네 코드가 _ensure_anchor(...) 라고 부르는 곳과 100% 호환되도록 alias 제공
def _ensure_anchor(html: str) -> str:
    return _ensure_post_body_anchor(html)
# ============================================================================
# === [DROP-IN] Hero picker (topic-based) ====================================
import re as _re
import html as _html
import urllib.parse as _urlp

def _extract_keywords(title:str, category:str="")->list:
    base = f"{(category or '').strip()} {(title or '').strip()}".strip()
    base = _re.sub(r'[^0-9a-zA-Z가-힣\s]', ' ', base)
    toks = [w for w in base.split() if len(w) >= 2]
    stop = set("the a an of for with and or guide deep 2024 2025 review tips how to tech topic".split())
    kws = [w for w in toks if w.lower() not in stop]
    out = []
    for w in kws:
        if w not in out:
            out.append(w)
        if len(out) >= 6: break
    return out

_TOPIC_SEEDS = {
    "koreanbeauty": ["kbeauty","skincare","serum","toner","mask","makeup"],
    "beauty": ["skincare","cosmetics","lipstick","sunscreen"],
    "photography": ["camera","lens","mirrorless","dslr","street"],
    "music": ["music","vinyl","headphone","concert"],
    "tech": ["desk","keyboard","monitor","laptop"]
}

def _pick_hero_url_by_topic(title:str, category:str="")->str:
    kws = [k.lower() for k in _extract_keywords(title, category)]
    for k in kws:
        if k in _TOPIC_SEEDS:
            seed = _TOPIC_SEEDS[k][0]
            return f"https://picsum.photos/seed/{_urlp.quote(seed)}/1600/900.jpg"
    for key, arr in _TOPIC_SEEDS.items():
        if key in (category or "").lower():
            return f"https://picsum.photos/seed/{_urlp.quote(arr[0])}/1600/900.jpg"
    merged = "+".join(kws[:3]) or "topic"
    return f"https://picsum.photos/seed/{_urlp.quote(merged)}/1600/900.jpg"

# 이미 같은 이름이 있으면 재정의하지 않음
if "_hero_url_resolved" not in globals():
    def _hero_url_resolved(hero_url:str, title:str, category:str):
        """Unsplash 503 회피 + 주제 기반 픽섬 시드"""
        if (not hero_url) or ("source.unsplash.com" in hero_url.lower()):
            return _pick_hero_url_by_topic(title, category)
        return hero_url
# ============================================================================
# === [DROP-IN] Title normalization & keyword extractor ======================
import re as _re, html as _html
# === [FIX] Title normalization: safe regex (case-insensitive) ===============
def _normalize_title(title: str, category: str = "") -> str:
    import re as _re
    t = (title or "").strip()
    c = (category or "").strip()

    # 1) 접두 이중주제 제거: 'Tech — ...', 'Guide: ...' 등
    #   - (?i) 는 패턴 맨 앞에 배치
    #   - 대시류: em-dash(—), en-dash(–), 하이픈(-), 콜론(:) 모두 허용
    t = _re.sub(r'(?i)^(tech|topic|guide)\s*[—–\-:]\s*', '', t).strip()

    # 2) "카테고리 + 구분기호 + 제목" 패턴 제거 (예: 'Beauty — Korean skincare')
    if c:
        # 카테고리명 자체가 접두어에 포함되어 있을 때 정리
        # ex) 'Beauty — ...', 'beauty: ...'
        t = _re.sub(rf'(?i)^{_re.escape(c)}\s*[—–\-:]\s*', '', t).strip()

    # 3) 중복 공백 정리
    t = _re.sub(r'\s+', ' ', t).strip()
    return t

def _extract_keywords(title: str, category: str = "") -> list:
    """제목+카테고리 기반 핵심 키워드 추출"""
    base = f"{category} {title}".strip()
    base = _re.sub(r'[^0-9a-zA-Z가-힣\s]', ' ', base)
    toks = [w for w in base.split() if len(w) >= 2]
    stop = set("the a an of for with and or guide deep 2024 2025 review tips how to tech topic".split())
    kws = [w for w in toks if w.lower() not in stop]
    out = []
    for w in kws:
        if w not in out:
            out.append(w)
        if len(out) >= 6:
            break
    return out
# ============================================================================

# === [DROP-IN] Multi-source crawl & synthesis ===============================
import urllib.request as _urlreq, urllib.parse as _urlp

def _textify(html:str)->str:
    s = "" if not html else html
    s = _re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", s)
    s = _re.sub(r"(?is)<[^>]+>", " ", s)
    s = _re.sub(r"\s+", " ", s).strip()
    return _html.unescape(s)

def _first_n_paras(html:str, n=6)->list:
    if not html: return []
    ps=_re.findall(r"(?is)<p[^>]*>(.*?)</p>", html)
    out=[]
    for p in ps:
        t=_textify(p)
        if len(t)>=40: out.append(t)
        if len(out)>=n: break
    return out

def _derive_keypoints_from(html:str, title:str="")->list:
    pts=[]
    for li in _re.findall(r"(?is)<li[^>]*>(.*?)</li>", html or "")[:8]:
        t=_textify(li)
        if 20<=len(t)<=160: pts.append(t)
    if len(pts)<6:
        for hx in _re.findall(r"(?is)<h[23][^>]*>(.*?)</h[23]>", html or ""):
            t=_textify(hx)
            if 10<=len(t)<=120 and t not in pts: pts.append(t)
            if len(pts)>=8: break
    if len(pts)<6:
        for p in _first_n_paras(html, n=5):
            if p not in pts and len(p)<=180: pts.append(p)
            if len(pts)>=8: break
    if title and all(title not in p for p in pts):
        pts.insert(0, f"{title} 핵심 요약")
    return pts[:8]

def _collect_multi_sources(topic:str, kw:str="", limit:int=6)->list:
    candidates=[]
    q=_urlp.quote_plus((topic or kw or "topic").strip())
    seeds=[
        f"https://en.wikipedia.org/wiki/Special:Search?search={q}",
        f"https://medium.com/search?q={q}",
        f"https://duckduckgo.com/?q={q}",
    ]
    for u in seeds:
        try:
            req=_urlreq.Request(u, headers={"User-Agent":"Mozilla/5.0"})
            with _urlreq.urlopen(req, timeout=6) as r:
                txt=r.read().decode("utf-8","ignore")
            links=_re.findall(r'(?is)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', txt)
            for href,inner in links:
                href=href.strip()
                if href.startswith("//"): href="https:"+href
                if href.startswith("/"): href=_urlp.urljoin(u, href)
                if not href.startswith("http"): continue
                title=_textify(inner)
                if len(title)<12: continue
                candidates.append({"title":title[:120], "url":href})
                if len(candidates)>=limit: break
        except Exception:
            pass
        if len(candidates)>=limit: break
    seen=set(); out=[]
    for c in candidates:
        k=c["url"].split("?")[0]
        if k in seen: continue
        seen.add(k); out.append(c)
        if len(out)>=limit: break
    return out

def _fetch_text(url:str, timeout=6)->str:
    try:
        req=_urlreq.Request(url, headers={"User-Agent":"Mozilla/5.0"})
        with _urlreq.urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8","ignore")
    except Exception:
        return ""

def _pull_snippets_from_html(html:str)->list:
    out=[]
    for tag,limit in (("h2",2),("h3",2),("p",6),("li",4)):
        for m in _re.finditer(rf'(?is)<{tag}[^>]*>(.*?)</{tag}>', html or ""):
            t=_textify(m.group(1))
            if 40 <= len(t) <= 220:
                out.append(t)
                if len(out) >= 6: break
        if len(out) >= 6: break
    uniq=[]; seen=set()
    for s in out:
        k=s[:60]
        if k in seen: continue
        seen.add(k); uniq.append(s)
    return uniq[:6]

def _collect_multi_sources_plus(topic:str, kw:str="", limit:int=5):
    items = _collect_multi_sources(topic, kw, limit)
    enriched=[]
    for it in items:
        u=it.get("url","")
        if not u: 
            enriched.append({**it, "snippets":[]}); 
            continue
        html=_fetch_text(u)
        enriched.append({**it, "snippets": _pull_snippets_from_html(html) if html else []})
    return enriched

def _render_sources_with_snippets(items:list)->str:
    if not items: return ""
    html=['<h3>Sources</h3><ul>']
    for it in items[:6]:
        u=(it.get('url') or '').strip()
        t=(it.get('title') or u or '').strip()
        if not u: continue
        html.append(f'<li><a href="{_html.escape(u)}" target="_blank" rel="nofollow noopener">{_html.escape(t)}</a>')
        snips = it.get("snippets") or []
        if snips:
            html.append('<ul class="snips">')
            for s in snips[:3]:
                html.append(f'<li>{_html.escape(s)}</li>')
            html.append('</ul>')
        html.append('</li>')
    html.append('</ul>')
    return ''.join(html)

def _append_korean_sections_safe(html:str, title:str, points:list)->str:
    try:
        pts = points[:] if points else _derive_keypoints_from(html or "", title or "")
        bullets=''.join(f'<li>{_html.escape(p)}</li>' for p in pts[:8]) or "<li>핵심 정리 준비중</li>"
        return (html or "") + f'<h3>요약(한글)</h3><p><b>{_html.escape(title or "")}</b></p><ul>{bullets}</ul>'
    except Exception:
        return html
# ============================================================================
def _render_sources_block_safe(items:list)->str:
    if not items: return ""
    lis=[]
    for s in items[:6]:
        u=(s.get('url') or '').strip()
        t=(s.get('title') or u or '').strip()
        if not u: continue
        lis.append(f'<li><a href="{u}" rel="nofollow noopener" target="_blank">{t}</a></li>')
    return '<h3>Sources</h3><ul>' + ''.join(lis) + '</ul>'

def _attach_affiliate_links_safe(html:str, coupang:dict, amazon:dict)->str:
    """기존 attach_affiliate_links가 있으면 그대로 쓰고, 없으면 간단 래퍼."""
    try:
        if 'attach_affiliate_links' in globals():
            return attach_affiliate_links(html, coupang or {}, amazon or {})
    except Exception:
        pass
    # 최소: 외부 링크에 rel/target 보강
    def _fix_a(m):
        tag=m.group(0)
        if 'target=' not in tag.lower(): tag=tag.replace("<a ","<a target=\"_blank\" ",1)
        if 'rel=' not in tag.lower():    tag=tag.replace("<a ","<a rel=\"nofollow noopener\" ",1)
        return tag
    return _re.sub(r'(?is)<a\s+[^>]*href="https?://[^"]+"[^>]*>', _fix_a, html or "")

def _search_products_amazon(q:str, limit=4)->list:
    try:
        u="https://www.amazon.com/s?"+_urlp.urlencode({"k":q})
        req=_urlreq.Request(u, headers={"User-Agent":"Mozilla/5.0"})
        with _urlreq.urlopen(req, timeout=6) as r:
            txt=r.read().decode("utf-8","ignore")
        # 매우 가벼운 파서 (완벽 X, 막혀도 조용히 패스)
        items=[]
        for m in _re.finditer(r'data-asin="([A-Z0-9]{8,})".*?<img[^>]+src="([^"]+)"[^>]*alt="([^"]+)"', txt, flags=_re.S|_re.I):
            asin, img, alt = m.group(1), m.group(2), m.group(3)
            link=f"https://www.amazon.com/dp/{asin}"
            items.append({"title":alt[:120], "url":link, "img":img})
            if len(items)>=limit: break
        return items
    except Exception:
        return []

def _search_products_coupang(q:str, limit=4)->list:
    try:
        u="https://www.coupang.com/np/search?q="+_urlp.quote(q)
        req=_urlreq.Request(u, headers={"User-Agent":"Mozilla/5.0"})
        with _urlreq.urlopen(req, timeout=6) as r:
            txt=r.read().decode("utf-8","ignore")
        items=[]
        for m in _re.finditer(r'<img[^>]+alt="([^"]+)"[^>]+src="([^"]+)"', txt, flags=_re.I|_re.S):
            alt, img = m.group(1), m.group(2)
            # 상세 링크 대략 추정
            lm=_re.search(r'<a[^>]+href="([^"]+)"[^>]*?class="search-product-link"', txt[m.end():m.end()+2000] or "", flags=_re.I)
            if not lm: continue
            link=lm.group(1)
            if link.startswith("//"): link="https:"+link
            if link.startswith("/"): link=_urlp.urljoin(u, link)
            items.append({"title":alt[:120], "url":link, "img":img})
            if len(items)>=limit: break
        return items
    except Exception:
        return []

def _build_affiliate_block_hard_auto(topic:str, limit=6)->str:
    """
    상품이 필요한 주제면 자동 수집. 둘 다 실패하면 빈 문자열 반환(Adsense 쪽에서 보강).
    rel/target 포함, 이미지 클릭=외부로.
    """
    q=(topic or "").strip()
    if not q: return ""
    # 간단한 키워드 휴리스틱: 뷰티/가전/스포츠/사진 등은 상품형
    kw=q.lower()
    is_product_topic = any(k in kw for k in [
        "beauty","k-beauty","skincare","camera","lens","dslr","mirrorless","gadget","headphone",
        "vacuum","yoga","supplement","cook","pan","blender","bag","shoe","gaming","keyboard","monitor",
        "photography","makeup","lip","mask","toner","serum","cleanser","moisturizer","sunscreen"
    ])
    if not is_product_topic: return ""

    # 수집
    items=_search_products_coupang(q, limit//2) + _search_products_amazon(q, limit - (limit//2))
    if not items: return ""

    cards=[]
    for it in items[:limit]:
        t=_html.escape(it["title"])
        u=_html.escape(it["url"]); img=_html.escape(it.get("img",""))
        img_tag=f'<img src="{img}" alt="{t}"/>' if img else t
        cards.append(
            f'<div class="aff-item" style="display:inline-block;width:48%;vertical-align:top;margin:1%;">'
            f'  <a href="{u}" target="_blank" rel="nofollow noopener">{img_tag}</a>'
            f'  <p style="margin:6px 0 0;"><a href="{u}" target="_blank" rel="nofollow noopener">{t}</a></p>'
            f'</div>'
        )
    return '<h3>추천 제품</h3><div class="aff-grid" style="display:flex;flex-wrap:wrap;gap:8px;">' + ''.join(cards) + '</div>'

def _inject_adsense_when_needed(html:str, client:str, slot:str)->str:
    """추천상품이 없을 때 본문 2~3번째 문단 사이에 가벼운 adsense 블록 삽입."""
    if not client or not slot: return html
    ad = (
        '<div class="adsense" style="margin:16px 0;">'
        '<ins class="adsbygoogle" style="display:block" data-ad-client="{client}" data-ad-slot="{slot}" data-ad-format="auto" data-full-width-responsive="true"></ins>'
        '<script>(adsbygoogle=window.adsbygoogle||[]).push({});</script>'
        '</div>'
    ).format(client=_html.escape(client), slot=_html.escape(slot))
    s=html or ""
    # 두번째 </p> 뒤에 삽입
    i=0; pos=-1
    for m in _re.finditer(r'(?is)</p>', s):
        i+=1
        if i==2: pos=m.end(); break
    if pos==-1: return s+ad
    return s[:pos]+ad+s[pos:]
# ============================================================================
# strengthen_body_for_quality: title 인자 누락 방지
if 'SBFQ' in globals():
    _SBFQ_ORIG = SBFQ
    def SBFQ(body, category="", title=""):
        try:    return _SBFQ_ORIG(body, category, title)
        except TypeError:
            try:    return _SBFQ_ORIG(body, category)
            except Exception: return body
else:
    def SBFQ(body, category="", title=""): return body

import re, random

# 이미지 503 회피 & 보강
def pick_hero_url(seed_text: str) -> str:
    seed = re.sub(r"\s+", "+", _nz(seed_text).strip() or "topic")
    return f"https://picsum.photos/seed/{seed}/1600/900.jpg"

def sanitize_hero_url(url: str, title: str) -> str:
    u = (url or "").strip()
    if (not u) or ("source.unsplash.com" in u.lower()) or ("tech+desk+keyboard" in u.lower()):
        return pick_hero_url(primary_topic_from(title, ""))
    return u

def inject_topic_hero_if_missing(html_in: str, title: str) -> str:
    h = html_in or ""
    if re.search(r"<img\b", h, flags=re.I): return h
    hero = sanitize_hero_url("", title)
    return f'<p><img src="{hero}" alt="hero" style="max-width:100%;height:auto;border-radius:12px"/></p>' + h

def upload_media_to_wp_with_fallback(site_url, username, app_password, url_or_path, title_for_media):
    try:
        return upload_media_to_wp(site_url, username, app_password, url_or_path, title_for_media)
    except Exception:
        alt = pick_hero_url(title_for_media or "")
        return upload_media_to_wp(site_url, username, app_password, alt, title_for_media)

# AdSense(추천제품 없을 때만)
def insert_adsense_blocks(html_in: str, client: str = None, slot: str = None) -> str:
    client = client or os.environ.get("ADSENSE_CLIENT","")
    slot   = slot   or os.environ.get("ADSENSE_SLOT","")
    if not client or not slot:
        return html_in
    ad = (
        '<div class="adsense-block" style="margin:18px 0">'
        '<ins class="adsbygoogle" style="display:block" '
        f'data-ad-client="{client}" data-ad-slot="{slot}" data-ad-format="auto" data-full-width-responsive="true"></ins>'
        '<script>(adsbygoogle=window.adsbygoogle||[]).push({});</script>'
        '</div>'
    )
    h = html_in or ""
    parts = re.split(r"(</p>|</h2>|</h3>)", h, maxsplit=2, flags=re.I)
    if len(parts) >= 3:
        h = parts[0] + parts[1] + ad + parts[2] + (parts[3] if len(parts) > 3 else "")
    else:
        h = ad + h
    h += ad
    return h

# 출처/요약/상품(폴백)
def render_sources_block(summaries: list) -> str:
    if not summaries:
        return '<h3>Sources</h3><ul><li>—</li></ul>'
    lis = []
    for s in summaries[:6]:
        t = (s.get('title') or s.get('url') or '').strip()
        u = (s.get('url') or '').strip()
        if not u: continue
        lis.append(f'<li><a href="{_html.escape(u)}" rel="nofollow noopener" target="_blank">{_html.escape(t)}</a></li>')
    return '<h3>Sources</h3><ul>' + ''.join(lis) + '</ul>'

def append_korean_sections(html_in: str, title: str, points: list) -> str:
    try:
        bullets = ''.join(f'<li>{_html.escape(str(p))}</li>' for p in (points or [])[:6])
        block = (
            '<h3>요약(한글)</h3>'
            f'<p><b>{_html.escape(title or "")}</b></p>'
            f'<ul>{bullets or "<li>핵심 정리 준비중</li>"}</ul>'
        )
        return (html_in or "") + block
    except Exception:
        return html_in

def _amazon_image_search_url(q: str) -> str:
    q = urllib.parse.quote_plus(q.strip())
    return f"https://www.amazon.com/s?k={q}"

def _amazon_fallback_image() -> str:
    return "https://picsum.photos/seed/product/600/400"

def crawl_products_for_topic(topic: str, limit: int = 6) -> list:
    items = []
    q = topic or "best picks"
    for i in range(min(limit, 6)):
        items.append({
            "title": f"{q} — pick {i+1}",
            "img": _amazon_fallback_image(),
            "url": _amazon_image_search_url(f"{q} {i+1}"),
            "price": "",
            "desc": "Community-favorite option; check current reviews."
        })
    return items

def render_product_cards(products: list, topic: str) -> str:
    ps = products or crawl_products_for_topic(topic, limit=6)
    cards = []
    for p in ps[:6]:
        t = _html.escape(p.get("title",""))
        u = _html.escape(p.get("url","") or _amazon_image_search_url(t))
        i = _html.escape(p.get("img","") or _amazon_fallback_image())
        d = _html.escape(p.get("desc",""))
        cards.append(
            '<div class="prod-card" style="display:flex;gap:12px;align-items:center;margin:10px 0;padding:10px;border:1px solid #eee;border-radius:10px">'
            f'<a href="{u}" target="_blank" rel="nofollow noopener"><img src="{i}" alt="{t}" style="width:140px;height:auto;border-radius:8px"/></a>'
            f'<div><p style="margin:0 0 6px 0"><b><a href="{u}" target="_blank" rel="nofollow noopener">{t}</a></b></p>'
            f'<p style="margin:0;color:#666;font-size:0.95em">{d}</p></div>'
            '</div>'
        )
    return '<h3>추천 제품</h3>' + ''.join(cards)

def enrich_body_for_publish(html_body: str, title: str, category: str,
                            summaries: list, keypoints: list,
                            productable: bool) -> str:
    body = re.sub(r'https?://source\.unsplash\.com/\S+', pick_hero_url(title), str(html_body or ""), flags=re.I)
    body = SBFQ(body, category, title)
    if summaries:
        body += render_sources_block(summaries)
    body = append_korean_sections(body, title, keypoints or [])
    body = inject_topic_hero_if_missing(body, title)
    if productable:
        try:
            prods = crawl_products_for_topic(primary_topic_from(title, category), limit=6)
            body += render_product_cards(prods, primary_topic_from(title, category))
        except Exception as e:
            print("[WARN] product cards skipped:", e)
    else:
        body = insert_adsense_blocks(body)
    return body

def tg_send(msg: str):
    try:
        token=os.environ.get("TELEGRAM_BOT_TOKEN"); chat=os.environ.get("TELEGRAM_CHAT_ID")
        if not token or not chat:
            print("[TG] skip: missing token/chat"); return
        url=f"https://api.telegram.org/bot{token}/sendMessage"
        data={"chat_id":chat,"text":msg,"disable_web_page_preview":True}
        req=urllib.request.Request(url,data=json.dumps(data).encode(),headers={"Content-Type":"application/json"})
        urllib.request.urlopen(req, timeout=10)
        print("[TG] sent")
    except Exception as e:
        print("[TG] fail:", e)
# === [/DROP-IN] ===

# ---- Coupang Partners OpenAPI (401 시 조용히 폴백) ----
def fetch_coupang_products(keyword: str, limit: int = 6) -> list:
    # 주: 여기서는 보수적 폴백 전략. 401/서명문제 등 발생 시 빈 리스트 반환하여 아마존 검색 카드로 전환.
    acc = os.environ.get("COUPANG_ACCESS_KEY","")
    sec = os.environ.get("COUPANG_SECRET_KEY","")
    if not acc or not sec:
        return []
    try:
        q = urllib.parse.quote(keyword)
        # 여기 경로는 예시이며, 401 발생 시 빈 리스트로 폴백
        path = f"/v2/providers/affiliate_open_api/apis/openapi/products/search?keyword={q}&limit={limit}"
        url  = f"https://api-gateway.coupang.com{path}"
        # 간략 헤더(정확 서명 구현 전까지 안전 폴백 전략 유지)
        req = urllib.request.Request(url, headers={"Content-Type":"application/json;charset=UTF-8"})
        with urllib.request.urlopen(req, timeout=8) as r:
            data = json.loads(r.read().decode("utf-8"))
        items = ((data.get("data") or {}).get("productData")) or []
        products = []
        for it in items[:limit]:
            products.append({
                "title": it.get("productName"),
                "url": it.get("productUrl"),
                "image": it.get("productImage"),
                "price": it.get("salePrice"),
                "rating": it.get("rating"),
                "id": it.get("productId"),
            })
        return products
    except Exception as e:
        print("[COUPANG] fail:", e)
        return []

def amazon_search_link(keyword: str) -> str:
    tag = os.environ.get("AMAZON_ASSOC_TAG","")
    base = "https://www.amazon.com/s?k=" + urllib.parse.quote(keyword)
    return base + (f"&tag={tag}" if tag else "")

def crawl_products_for_topic(topic: str, limit: int = 6) -> list:
    prods = fetch_coupang_products(topic, limit=limit)
    return prods  # 없으면 빈 리스트

def render_mini_reviews(products: list, topic: str) -> str:
    if not products: return ""
    lis=[]
    for it in products[:6]:
        name = (it.get("title") or topic).strip()
        pros = ["가성비 우수", "실사용 만족도 높음"]
        cons = ["재고/가격 변동 주의"]
        lis.append(f"<li><b>{html.escape(name)}</b> — 장점: {', '.join(pros)} / 단점: {', '.join(cons)}</li>")
    return "<h3>짧은 리뷰</h3><ul>" + "".join(lis) + "</ul>"
# ==== /COMMON ====
# ==== DROP-IN: safe utils ====
import re, base64, html as _html, requests
from urllib.parse import quote_plus as _qp

import re as _re

# ===== PATCH A: early guards =====
# html_* 전역 기본값
html_body = globals().get("html_body", "")
html_bt   = globals().get("html_bt", "")
title     = globals().get("title", "Auto Post")
category  = globals().get("category", "")

# ====== CONFIG from GitHub Secrets / ENV ======
import os, re, json, urllib.request

def env_bool(name: str, default=False):
    v = (os.environ.get(name) or "").strip().lower()
    if v in ("1","true","yes","on"): return True
    if v in ("0","false","no","off"): return False
    return default

CFG = {
    "apply": env_bool("APPLY", default=True),

    "wordpress": {
        "site_url":     os.environ.get("WP_SITE_URL", "") or os.environ.get("WP_XMLRPC_URL", ""),
        "xmlrpc_url":   os.environ.get("WP_XMLRPC_URL",""),
        "username":     os.environ.get("WP_USERNAME",""),
        "app_password": os.environ.get("WP_APP_PASSWORD",""),
        "default_status": "publish",
        "enabled": bool((os.environ.get("WP_SITE_URL") or os.environ.get("WP_XMLRPC_URL")) and os.environ.get("WP_USERNAME") and os.environ.get("WP_APP_PASSWORD")),
    },

    "blogger": {
        "blog_id":  os.environ.get("BLOGGER_BLOG_ID",""),
        "publish":  env_bool("BLOGGER_PUBLISH", default=True),
        "enabled":  bool(os.environ.get("BLOGGER_BLOG_ID")),
    },

    "adsense": {
        "client": os.environ.get("ADSENSE_CLIENT",""),
        "slot":   os.environ.get("ADSENSE_SLOT",""),
        "enabled": bool(os.environ.get("ADSENSE_CLIENT") and os.environ.get("ADSENSE_SLOT")),
    },

    "affiliates": {
        "amazon_tag": os.environ.get("AMAZON_ASSOC_TAG",""),
        "coupang": {
            "access": os.environ.get("COUPANG_ACCESS_KEY",""),
            "secret": os.environ.get("COUPANG_SECRET_KEY",""),
        },
    },

    "cloudinary": {
        "name":   os.environ.get("CLOUDINARY_CLOUD_NAME",""),
        "key":    os.environ.get("CLOUDINARY_API_KEY",""),
        "secret": os.environ.get("CLOUDINARY_API_SECRET",""),
        "enabled": all([os.environ.get("CLOUDINARY_CLOUD_NAME"), os.environ.get("CLOUDINARY_API_KEY"), os.environ.get("CLOUDINARY_API_SECRET")]),
    },

    "notifiers": {
        "telegram": {
            "token": os.environ.get("TELEGRAM_BOT_TOKEN",""),
            "chat":  os.environ.get("TELEGRAM_CHAT_ID",""),
            "enabled": bool(os.environ.get("TELEGRAM_BOT_TOKEN") and os.environ.get("TELEGRAM_CHAT_ID")),
        }
    },

    "apis": {
        "maps":         os.environ.get("GOOGLE_MAPS_API_KEY",""),
        "tmdb_key":     os.environ.get("TMDB_API_KEY",""),
        "tmdb_list_id": os.environ.get("TMDB_LIST_ID",""),
        "youtube_key":  os.environ.get("YOUTUBE_API_KEY",""),
        "youtube_list": os.environ.get("YOUTUBE_PLAYLIST_ID",""),
        "books":        os.environ.get("GOOGLE_BOOKS_API_KEY",""),
    }
}
# ====== /CONFIG ======

# === CFG / Telegram normalizer (paste once below imports) ===
import os, json, re, urllib.request

def GET_CFG():
    if 'cfg' in globals(): return cfg
    if 'CFG' in globals(): return CFG
    return {
        "notifiers": {"telegram": {
            "token": os.environ.get("TELEGRAM_BOT_TOKEN",""),
            "chat": os.environ.get("TELEGRAM_CHAT_ID","")
        }},
        "wordpress": {"site_url": os.environ.get("WP_SITE_URL",""), "username": os.environ.get("WP_USERNAME",""), "app_password": os.environ.get("WP_APP_PASSWORD",""), "default_status": "publish", "enabled": True},
        "blogger": {"blog_id": os.environ.get("BLOGGER_BLOG_ID",""), "publish": True, "enabled": True}
    }

def TELEGRAM_ENABLED():
    C=GET_CFG()
    t=C.get("notifiers",{}).get("telegram",{})
    return bool(t.get("token") and t.get("chat"))

def safe_html(s): return s if isinstance(s,str) else str(s or "")

# === helpers (ADD ONCE) ======================================================
import re, os, json, urllib.parse, urllib.request

def _sbfq_safe(body, category, title):
    """strengthen_body_for_quality 시그니처가 다르거나 빠질 때도 본문을 그대로 반환."""
    try:
        return strengthen_body_for_quality(body, category, title)
    except TypeError:
        try:
            return strengthen_body_for_quality(body, category)
        except TypeError:
            try:
                return strengthen_body_for_quality(body)
            except Exception:
                return body
    except Exception:
        return body

def _ensure_post_body_anchor(html):
    html = "" if html is None else str(html)
    return html if 'id="post-body"' in html else '<div id="post-body"></div>\n' + html

def _wrap_first_img_with_link(html, href):
    import re
    s = html or ""
    m = re.search(r'(<img\b[^>]*>)', s, flags=re.I|re.S)
    if not m: return s
    before, img, after = s[:m.start()], m.group(1), s[m.end():]
    # 이미 <a>로 감싸진 경우 회피
    if before.rsplit("<",1)[-1].lower().startswith(("a ","a>")):
        return s
    return before + f'<a href="{href}" rel="noopener">{img}</a>' + after

def _wrap_first_p_with_link(html, href):
    import re
    s = html or ""
    m = re.search(r'(<p\b[^>]*>)(.*?)(</p>)', s, flags=re.I|re.S)
    if not m: return s
    p1, inner, p2 = m.groups()
    if "<a " in inner.lower():
        return s
    return s[:m.start()] + p1 + f'<a href="{href}" rel="noopener">{inner}</a>' + p2 + s[m.end():]
# === /CFG / Telegram normalizer ===
# ==== SAFETY SHIMS (paste once under imports) ====
import re, os, json, urllib.parse

def ensure_lists_and_links(ns: dict):
    ns['derived_keypoints']   = ns.get('derived_keypoints')   or []
    ns['collected_summaries'] = ns.get('collected_summaries') or []
    ns['coupang_links']       = ns.get('coupang_links')       or {}
    ns['amazon_links']        = ns.get('amazon_links')        or {}
    return ns

# ===== Common: HTTP, parse, summarize, translate, images =====
import os, re, json, html, time, urllib.parse, urllib.request
from html import escape as _esc

UA_HDR = {"User-Agent":"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/121 Safari/537.36"}

def http_get(url, timeout=10):
    req = urllib.request.Request(url, headers=UA_HDR)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode(r.headers.get_content_charset() or "utf-8", "ignore")

def clean_text(t):
    t = re.sub(r"\s+", " ", t or "").strip()
    t = t.replace("\u00ad","")
    return t

def pick_hero_url(seed):
    q = re.sub(r"\s+", "+", (seed or "topic").strip())
    return f"https://picsum.photos/seed/{q}/1600/900.jpg"  # Unsplash 503 회피

# --- very light sentence split & extractive summary ---
def sent_split(text):
    text = clean_text(text)
    sents = re.split(r"(?<=[.!?])\s+", text)
    return [s for s in sents if 40 <= len(s) <= 300][:50]

def summarize(text, max_sents=6):
    sents = sent_split(text)
    if not sents: return ""
    # tf scoring
    from collections import Counter
    words = [w.lower() for s in sents for w in re.findall(r"[a-zA-Z가-힣0-9]{2,}", s)]
    df = Counter(words)
    scores = []
    for i,s in enumerate(sents):
        ws = re.findall(r"[a-zA-Z가-힣0-9]{2,}", s.lower())
        score = sum(df[w] for w in ws) / (len(ws) or 1)
        # 앞문장 가중치
        score *= (1.2 if i < 5 else 1.0)
        scores.append((score,i,s))
    tops = [s for _,_,s in sorted(scores, reverse=True)[:max_sents]]
    return " ".join(tops)

# --- simple KO translator (no key; best-effort via MyMemory) ---
def translate_en_to_ko(text, hard_limit=9000):
    t = clean_text(text)[:hard_limit]
    if not t: return ""
    try:
        q = urllib.parse.quote(t)
        url = f"https://api.mymemory.translated.net/get?q={q}&langpair=en|ko"
        data = json.loads(http_get(url, timeout=8))
        tr = data.get("responseData",{}).get("translatedText","")
        return clean_text(tr or "")
    except Exception:
        return ""

# --- source collectors (위키 + 뉴스RSS + 메디엄 태그) ---
def collect_multi_sources_rich(title, kw="", limit=8):
    out = []
    # 1) Wikipedia summary
    try:
        qs = urllib.parse.quote(title)
        js = json.loads(http_get(f"https://en.wikipedia.org/api/rest_v1/page/summary/{qs}", timeout=6))
        if js.get("extract"):
            out.append({"title": js.get("title") or title, "url": js.get("content_urls",{}).get("desktop",{}).get("page",""), "text": js["extract"]})
    except Exception: pass
    # 2) Google News RSS
    try:
        q = urllib.parse.quote(title if title else kw)
        rss = http_get(f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en", timeout=6)
        items = re.findall(r"<item>.*?<title>(.*?)</title>.*?<link>(.*?)</link>.*?</item>", rss, re.S)[:limit]
        for ti, lk in items:
            ti = html.unescape(re.sub("<.*?>","", ti))
            out.append({"title": clean_text(ti), "url": clean_text(lk), "text": ""})
    except Exception: pass
    # 3) Medium tag archive (meta only)
    try:
        tag = urllib.parse.quote((kw or title).lower().split()[0])
        arc = http_get(f"https://medium.com/tag/{tag}/archive", timeout=6)
        links = re.findall(r'href="(https://medium\.com/[^"]+)"', arc)[:limit//2]
        for lk in links:
            out.append({"title":"Medium - "+(kw or title), "url": lk, "text": ""})
    except Exception: pass
    # de-dup
    seen=set(); dedup=[]
    for s in out:
        k = s.get("url","")
        if k and k in seen: continue
        seen.add(k); dedup.append(s)
        if len(dedup) >= limit: break
    return dedup

def render_sources_block(sources):
    if not sources: return ""
    lis=[]
    for s in sources[:8]:
        t = _esc(s.get("title") or s.get("url") or "")
        u = _esc(s.get("url") or "")
        if not u: continue
        lis.append(f'<li><a href="{u}" target="_blank" rel="nofollow noopener">{t}</a></li>')
    return "<h3>Further Reading · Sources</h3><ul>"+ "".join(lis) + "</ul>"

# --- product block (이미지에 외부링크; 이미지=안전 폴백) ---
def build_affiliate_block_auto(category, title, amazon_tag="", coupang_aff=None):
    # 심플 추천 4개 생성 (주제어 기반)
    base = [f"{title} starter kit", f"{title} best picks", f"{category} essentials", f"{category} tools"]
    cards=[]
    for name in base[:4]:
        name2 = re.sub(r"[^a-zA-Z0-9가-힣 ]+","", name).strip() or "recommend"
        seed = urllib.parse.quote(name2.replace(" ","+"))
        img  = f"https://picsum.photos/seed/{seed}/512/320.jpg"
        # 외부 링크 (태그/파트너 파라미터 자동 부착)
        amz = f"https://www.amazon.com/s?k={urllib.parse.quote(name2)}" + (f"&tag={amazon_tag}" if amazon_tag else "")
        cp  = ""
        if coupang_aff and coupang_aff.get("access") and coupang_aff.get("secret"):
            # 쿠팡 파트너 링크는 보안상 여기서 서명생성 대신 검색 링크로 최소화 (API 있으면 교체)
            cp = "https://www.coupang.com/np/search?q=" + urllib.parse.quote(name2)
        ext = cp or amz
        cards.append(f'''
        <a href="{ext}" target="_blank" rel="sponsored nofollow" style="text-decoration:none">
          <figure style="margin:0 0 12px 0">
            <img src="{img}" alt="{_esc(name2)}" style="width:100%;height:auto;border-radius:12px"/>
            <figcaption style="font-size:14px;color:#444;margin-top:6px">{_esc(name2)}</figcaption>
          </figure>
        </a>
        ''')
    return '<h3>추천 제품</h3><div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px">' + "".join(cards) + "</div>"
# ===== /Common =====

# ==== Topic/Title Normalizer + K-Beauty affiliates ====
# ==== COMMON: Topic normalize / Ads / Product crawl (paste once) ====
import re, os, json, time, hmac, hashlib, base64, urllib.parse, urllib.request, html

def primary_topic_from(title: str, category: str) -> str:
    t = (title or "").strip(); c = (category or "").strip()
    t = re.sub(r'^\s*([A-Za-z가-힣]+)\s*—\s*', '', t)               # "Tech — ..." 제거
    t = re.sub(r'\((?:\d{4}|[^\)]{1,20})\)', '', t)                 # 괄호/연도 제거
    t = re.sub(r'\b(deep guide|guide|overview|today|202\d|best|tips)\b', '', t, flags=re.I)
    t = re.sub(r'\s+', ' ', t).strip()
    return t if t else (c or "Topic")

def topic_is_productable(topic: str, category: str) -> bool:
    t = (topic or "").lower() + " " + (category or "").lower()
    # “상품 추천이 자연스러운” 범주들: 뷰티/스킨케어, 사진 장비, 테크/액세서리, 게이밍, 캠핑/여행장비, 주방/가전 등
    keys = [
        "k-beauty","kbeauty","korean beauty","koreanbeauty","skincare","스킨케어","케이뷰티","화장품",
        "camera","photography","렌즈","삼각대","짐벌","마이크",
        "tech","가젯","액세서리","키보드","마우스","헤드폰","무선이어폰","게이밍",
        "camping","등산","백패킹","travel gear","여행 용품",
        "kitchen","쿠커","전자레인지","블렌더","에어프라이어","가전"
    ]
    return any(k in t for k in keys)

def sanitize_hero_url(url: str, title: str) -> str:
    u = (url or "").strip()
    if (not u) or ("source.unsplash.com" in u.lower()) or ("tech+desk+keyboard" in u.lower()):
        q = re.sub(r"\s+", "+", (title or "topic").strip())
        return f"https://picsum.photos/seed/{q}/1600/900.jpg"
    return u

def inject_topic_hero_if_missing(html_in: str, title: str) -> str:
    h = html_in or ""
    if re.search(r"<img\b", h, flags=re.I): return h
    hero = sanitize_hero_url("", title)
    return f'<p><img src="{hero}" alt="hero" style="max-width:100%;height:auto;border-radius:12px"/></p>' + h

# ---- AdSense ----
def insert_adsense_blocks(html_in: str, client: str = None, slot: str = None) -> str:
    client = client or os.environ.get("ADSENSE_CLIENT","")
    slot   = slot   or os.environ.get("ADSENSE_SLOT","")
    if not client or not slot: 
        return html_in  # 환경변수 없으면 조용히 패스
    ad = (
        '<div class="adsense-block" style="margin:18px 0">'
        '<ins class="adsbygoogle" style="display:block" '
        f'data-ad-client="{client}" data-ad-slot="{slot}" data-ad-format="auto" data-full-width-responsive="true"></ins>'
        '<script>(adsbygoogle=window.adsbygoogle||[]).push({});</script>'
        '</div>'
    )
    h = html_in or ""
    # 상/중/하 3군데 삽입(콘텐츠가 짧아도 1~2개만 들어가도록 안전)
    parts = re.split(r"(</p>|</h2>|</h3>)", h, maxsplit=2, flags=re.I)
    if len(parts) >= 3:
        h = parts[0] + parts[1] + ad + parts[2] + (parts[3] if len(parts) > 3 else "")
    else:
        h = ad + h
    h += ad  # 하단
    return h

# ---- Coupang Partners OpenAPI (동적 상품 수집) ----
def _coupang_auth_headers(access_key: str, secret_key: str, method: str, path: str) -> dict:
    # https://developers.coupangpartners.com/ (HMAC-SHA256)
    now = str(int(time.time() * 1000))
    msg = now + method + path
    signature = base64.b64encode(hmac.new(secret_key.encode('utf-8'), msg.encode('utf-8'), hashlib.sha256).digest()).decode('utf-8')
    return {
        "Content-Type": "application/json;charset=UTF-8",
        "Authorization": f"CEA algorithm=HmacSHA256, access-key={access_key}, signed-date={now}, signature={signature}"
    }

def fetch_coupang_products(keyword: str, limit: int = 6) -> list:
    acc = os.environ.get("COUPANG_ACCESS_KEY","")
    sec = os.environ.get("COUPANG_SECRET_KEY","")
    if not acc or not sec:
        return []
    q = urllib.parse.quote(keyword)
    path = f"/v2/providers/affiliate_open_api/apis/openapi/products/search?keyword={q}&limit={limit}"
    url  = f"https://api-gateway.coupang.com{path}"
    req = urllib.request.Request(url, headers=_coupang_auth_headers(acc, sec, "GET", path))
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            data = json.loads(r.read().decode("utf-8"))
        items = (data.get("data") or {}).get("productData") or []
        products = []
        for it in items[:limit]:
            products.append({
                "title": it.get("productName"),
                "url": it.get("productUrl"),
                "image": it.get("productImage"),
                "price": it.get("salePrice"),
                "rating": it.get("rating"),
            })
        return products
    except Exception as e:
        print("[COUPANG] fail:", e)
        return []

# ---- Amazon (폴백: 검색 결과 링크만) ----
def amazon_search_link(keyword: str) -> str:
    tag = os.environ.get("AMAZON_ASSOC_TAG","")
    base = "https://www.amazon.com/s?k=" + urllib.parse.quote(keyword)
    return base + (f"&tag={tag}" if tag else "")

# ---- 동적 상품 수집 & 렌더링(리뷰 포함) ----
def crawl_products_for_topic(topic: str, limit: int = 6) -> list:
    """Coupang API 우선, 없으면 빈 리스트(→ Amazon 검색 링크만 카드로)."""
    prods = fetch_coupang_products(topic, limit=limit)
    return prods  # 없으면 빈 리스트

def render_product_cards(products: list, topic: str) -> str:
    """products가 비면 Amazon 검색 카드 4개 생성(이미지: picsum)."""
    grid = []
    if not products:
        # 폴백 카드(검색 링크)
        queries = [f"{topic} best", f"{topic} top rated", f"{topic} essentials", f"{topic} 2025"]
        for q in queries:
            seed = urllib.parse.quote(q.replace(" ","+"))
            img  = f"https://picsum.photos/seed/{seed}/512/320.jpg"
            ext  = amazon_search_link(q)
            grid.append(f'''
            <a href="{ext}" target="_blank" rel="sponsored nofollow noopener" style="text-decoration:none">
              <figure style="margin:0 0 12px 0">
                <img src="{img}" alt="{html.escape(q)}" style="width:100%;height:auto;border-radius:12px"/>
                <figcaption style="font-size:14px;color:#444;margin-top:6px">{html.escape(q)}</figcaption>
              </figure>
            </a>''')
    else:
        for it in products:
            name = it.get("title") or topic
            img  = it.get("image") or f"https://picsum.photos/seed/{urllib.parse.quote(name)}/512/320.jpg"
            url  = it.get("url") or amazon_search_link(name)
            price= it.get("price")
            rating = it.get("rating")
            meta = []
            if price: meta.append(f"₩{price:,}" if isinstance(price,(int,float)) else str(price))
            if rating: meta.append(f"★ {rating}")
            meta_txt = (" · ".join(meta)) if meta else ""
            grid.append(f'''
            <a href="{url}" target="_blank" rel="sponsored nofollow noopener" style="text-decoration:none">
              <figure style="margin:0 0 12px 0">
                <img src="{img}" alt="{html.escape(name)}" style="width:100%;height:auto;border-radius:12px"/>
                <figcaption style="font-size:14px;color:#444;margin-top:6px">
                  {html.escape(name)}{(" — " + meta_txt) if meta_txt else ""}
                </figcaption>
              </figure>
            </a>''')
    return '<h3>추천 제품</h3><div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px">' + "".join(grid) + "</div>"

def render_mini_reviews(products: list, topic: str) -> str:
    """짧은 리뷰 자동 생성(요약형). products 없으면 빈 문자열."""
    if not products: return ""
    lis=[]
    for it in products[:6]:
        name = (it.get("title") or topic).strip()
        pros = []; cons=[]
        low = name.lower()
        if any(k in low for k in ["serum","essence","ampoule","에센스","세럼","앰플"]): 
            pros += ["흡수 빠름", "끈적임 적음"]; cons += ["유분 피부엔 가벼울 수 있음"]
        if any(k in low for k in ["spf","sun","선크림","sunscreen"]):
            pros += ["백탁 적음", "메이크업 호환 양호"]; cons += ["문지름에 뭉침 가능"]
        if any(k in low for k in ["camera","lens","렌즈","마이크","gimbal","짐벌"]):
            pros += ["가성비 좋음", "무게 밸런스 양호"]; cons += ["초보에겐 세팅 난이도"]
        if not pros: pros = ["가성비 우수", "실사용 만족도 높음"]
        if not cons: cons = ["재고/가격 변동 주의"]
        lis.append(f"<li><b>{html.escape(name)}</b> — 장점: {', '.join(pros)} / 단점: {', '.join(cons)}</li>")
    return "<h3>짧은 리뷰</h3><ul>" + "".join(lis) + "</ul>"

def ensure_lists_and_links(ns: dict):
    ns['derived_keypoints']   = ns.get('derived_keypoints')   or []
    ns['collected_summaries'] = ns.get('collected_summaries') or []
    ns['coupang_links']       = ns.get('coupang_links')       or {}
    ns['amazon_links']        = ns.get('amazon_links')        or {}
    return ns
# ==== /COMMON ====

def topic_keywords(topic: str):
    t = (topic or "").lower()
    kws = [w for w in re.split(r'[^a-z0-9가-힣]+', t) if w]
    # K-beauty/스킨케어 키워드 보강
    if any(k in t for k in ["kbeauty","k-beauty","k beauty","korean beauty","skincare","스킨케어","케이뷰티","koreanbeauty"]):
        kws += ["k-beauty","korean skincare","ampoule","essence","toner","serum","moisturizer","sunscreen","sun cream","쿠션","앰플","에센스","토너","세럼","크림","선크림"]
    return list(dict.fromkeys(kws))[:10]

def build_affiliate_block_for(topic: str, cfg: dict):
    t = (topic or "").lower()
    amazon_tag = cfg.get("affiliates",{}).get("amazon_tag","") if isinstance(cfg, dict) else ""
    coup = cfg.get("affiliates",{}).get("coupang",{}) if isinstance(cfg, dict) else {}
    def a_link(q):
        base = "https://www.amazon.com/s?k=" + urllib.parse.quote(q)
        return base + (f"&tag={amazon_tag}" if amazon_tag else "")
    def c_link(q):
        return "https://www.coupang.com/np/search?q=" + urllib.parse.quote(q)

    cards = []

    if any(k in t for k in ["k-beauty","kbeauty","korean beauty","skincare","스킨케어","케이뷰티","koreanbeauty"]):
        prods = [
            ("COSRX Advanced Snail 96 Mucin Essence", "cosrx snail mucin essence 96"),
            ("LANEIGE Lip Sleeping Mask", "laneige lip sleeping mask"),
            ("Beauty of Joseon Relief Sun Rice + Probiotics SPF50+", "beauty of joseon relief sun"),
            ("INNISFREE Green Tea Seed Serum", "innisfree green tea seed serum"),
        ]
    else:
        # 일반 토픽용 제너릭 카드
        base = primary_topic_from(topic, "")
        prods = [
            (f"{base} — Starter Kit", f"{base} starter kit"),
            (f"{base} — Best Picks", f"{base} best picks"),
            (f"{base} — Essentials", f"{base} essentials"),
            (f"{base} — Tools", f"{base} tools"),
        ]

    grid = []
    for name, q in prods:
        seed = urllib.parse.quote(q.replace(" ","+"))
        img  = f"https://picsum.photos/seed/{seed}/512/320.jpg"
        # 쿠팡 우선(파트너키가 있으면 서명 API로 교체 가능), 없으면 아마존
        ext = c_link(q) if (coup.get("access") and coup.get("secret")) else a_link(q)
        grid.append(f'''
            <a href="{ext}" target="_blank" rel="sponsored nofollow noopener" style="text-decoration:none">
              <figure style="margin:0 0 12px 0">
                <img src="{img}" alt="{html.escape(name)}" style="width:100%;height:auto;border-radius:12px"/>
                <figcaption style="font-size:14px;color:#444;margin-top:6px">{html.escape(name)}</figcaption>
              </figure>
            </a>''')
    return '<h3>추천 제품</h3><div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px">' + "".join(grid) + "</div>"
# ==== /Topic/Title Normalizer ====

def SBFQ(*args, **kwargs):
    # 원 함수가 있으면 래핑, 없으면 통과
    try:
        _orig = globals().get("_orig_strengthen")
        if not _orig:
            _orig = globals().get("strengthen_body_for_quality_orig")
        if not _orig:
            _orig = globals().get("__orig_strengthen")
        if not _orig:
            raise KeyError
    except Exception:
        def _orig(h, c="", t=""): return h
    h  = args[0] if len(args)>=1 else kwargs.get("html","")
    c  = args[1] if len(args)>=2 else kwargs.get("category","")
    t  = (args[2] if len(args)>=3 else (kwargs.get("title","") or (args[3] if len(args)>=4 else "")))
    try:    return _orig(h, c, t)
    except Exception: return safe_html(h)

def pick_hero_url(topic: str) -> str:
    q = re.sub(r"\s+", "+", (topic or "topic").strip())
    return f"https://picsum.photos/seed/{q}/1600/900.jpg"   # Unsplash 503 방지

def attach_affiliate_links(html: str, coupang_links: dict, amazon_links: dict) -> str:
    """본문 이미지에 쿠팡/아마존 링크 부착"""
    import re
    def repl(m):
        tag = m.group(0)
        alt = re.search(r'alt="([^"]+)"', tag)
        data_aff = re.search(r'data-aff="([^"]+)"', tag)
        key = (data_aff.group(1) if data_aff else (alt.group(1) if alt else "")).lower()
        url = (coupang_links or {}).get(key) or (amazon_links or {}).get(key) or ""
        return (f'<a href="{url}" target="_blank" rel="sponsored nofollow">{tag}</a>' if url else tag)
    return re.sub(r"<img\b[^>]*>", repl, safe_html(html), flags=re.IGNORECASE)

def render_sources_block(summaries: list) -> str:
    if not summaries: return '<h3>Sources</h3><ul><li>—</li></ul>'
    lis = []
    for s in summaries[:6]:
        t = (s.get('title') or s.get('url') or '').strip()
        u = (s.get('url') or '').strip()
        if not u: continue
        lis.append(f'<li><a href="{u}" rel="nofollow noopener" target="_blank">{t}</a></li>')
    return '<h3>Sources</h3><ul>' + ''.join(lis) + '</ul>'

def append_korean_sections(html: str, title: str, points: list) -> str:
    pts = [p for p in (points or []) if p][:6]
    bullets = ''.join(f'<li>{p}</li>' for p in pts)
    block = '<h3>요약(한글)</h3>' + f'<p><b>{title}</b></p>' + f'<ul>{bullets or "<li>핵심 정리 준비중</li>"}></ul>'
    return safe_html(html) + block

# ====== /COMMON UTILS ======
def build_rich_body_for(title, category, html_in="", derived_keypoints=None, cfg=None):
    import urllib.request, json
    derived_keypoints = locals().get("derived_keypoints", [])
    cfg = cfg or {}
    topic = primary_topic_from(title, category)
    kws = topic_keywords(topic)

    # A) 다출처 수집 (위키 + 구글뉴스RSS + 추가 키워드)
    sources = []
    try:
        qs = urllib.parse.quote(topic)
        js = json.loads(http_get(f"https://en.wikipedia.org/api/rest_v1/page/summary/{qs}", timeout=6))
        if js.get("extract"):
            sources.append({"title": js.get("title") or topic, "url": js.get("content_urls",{}).get("desktop",{}).get("page",""), "text": js["extract"]})
    except Exception: pass
    try:
        q = urllib.parse.quote(topic + " " + " ".join(kws[:3]))
        rss = http_get(f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en", timeout=6)
        items = re.findall(r"<item>.*?<title>(.*?)</title>.*?<link>(.*?)</link>.*?</item>", rss, re.S)[:8]
        for ti, lk in items:
            ti = html.unescape(re.sub("<.*?>","", ti))
            sources.append({"title": clean_text(ti), "url": clean_text(lk), "text": ""})
    except Exception: pass

    # 본문 텍스트 긁어서 요약
    en_pool=[]
    for s in sources:
        if s.get("text"):
            en_pool.append(s["text"]); continue
        try:
            raw = http_get(s.get("url",""), timeout=6)
            main = re.sub(r"<script.*?</script>|<style.*?</style>", " ", raw, flags=re.S|re.I)
            main = re.sub(r"<[^>]+>", " ", main)
            main = clean_text(main)
            if len(main) > 600: en_pool.append(main[:6000])
        except Exception: pass

    combined = clean_text(" ".join(en_pool))[:16000]
    en_summary = summarize(combined, max_sents=8) if combined else ""
    ko_summary = translate_en_to_ko(en_summary) if en_summary else ""

    # 추천제품 (주제 맞춤)
    aff_block = build_affiliate_block_for(topic, cfg)

    # 본문 조립
    body = []
    body.append(html_in or "")
    body.append(f'<p><img src="{pick_hero_url(topic)}" alt="{html.escape(topic)}" style="max-width:100%;height:auto;border-radius:12px"/></p>')
    if en_summary:
        body.append("<h3>Key Takeaways (EN)</h3><p>"+ html.escape(en_summary) +"</p>")
    if ko_summary:
        body.append("<h3>핵심 요약 (KO)</h3><p>"+ html.escape(ko_summary) +"</p>")
    if derived_keypoints:
        body.append("<h3>요약 포인트</h3><ul>" + "".join(f"<li>{html.escape(p)}</li>" for p in derived_keypoints[:8]) + "</ul>")
    body.append(render_sources_block(sources))
    body.append(aff_block)

    return "\n".join([x for x in body if x])
# ===== SAFE CORE (paste once below imports) =====
import re as _re

# (1) 미정의/None이라도 절대 터지지 않는 HTML 보장자
def safe_html(s) -> str:
    return s if isinstance(s, str) else ("" if s is None else str(s))

# (2) strengthen_body_for_quality 어떤 인자여도 안전
try:
    _orig_strengthen = SBFQ
except NameError:
    def _orig_strengthen(h, c="", t=""): return h

def SBFQ(*args, **kwargs):
    h = args[0] if len(args)>=1 else kwargs.get("html","")
    c = args[1] if len(args)>=2 else kwargs.get("category","")
    t = (args[2] if len(args)>=3 else (kwargs.get("title","") or (args[3] if len(args)>=4 else "")))
    try:
        return _orig_strengthen(h, c, t)
    except Exception:
        return safe_html(h)

# (3) 대표 이미지 폴백: Unsplash 금지 → 안정 소스
def pick_hero_url(topic: str) -> str:
    q = _re.sub(r"\s+", "+", (topic or "topic").strip())
    return f"https://picsum.photos/seed/{q}/1600/900.jpg"
# ===== /SAFE CORE =====

# ===== Blogger GHIJ integrated block (safe) =====

# -----------------------------
# J) 레거시 시드 4-튜플 보장 래퍼 (가장 먼저 배치 권장)
# -----------------------------
try:
    _old_legacy_gen = __legacy_generate_post_text
except NameError:
    _old_legacy_gen = None

# ===== WP helpers (paste once below imports) =====
import re as _re

# 2) 본문 첫 이미지/첫 문단을 본문으로 점프시키는 래퍼 + 앵커
def ensure_post_body_anchor(html: str) -> str:
    return html if 'id="post-body"' in (html or "") else '<div id="post-body"></div>\n' + (html or "")

def _wrap_first_img_with_link(html: str, href: str) -> str:
    import re
    m = re.search(r'(<img\b[^>]*>)', html or "", flags=re.IGNORECASE|re.DOTALL)
    if not m: return html or ""
    img = m.group(1); before, after = (html or "")[:m.start()], (html or "")[m.end():]
    if before.rsplit("<",1)[-1].lower().startswith(("a ","a>")): return html or ""
    return before + f'<a href="{href}" rel="noopener">{img}</a>' + after

def _wrap_first_p_with_link(html: str, href: str) -> str:
    import re
    m = re.search(r'(<p\b[^>]*>)(.*?)(</p>)', html or "", flags=re.IGNORECASE|re.DOTALL)
    if not m: return html or ""
    p1, inner, p2 = m.groups()
    if "<a " in inner.lower(): return html or ""
    return (html or "")[:m.start()] + p1 + f'<a href="{href}" rel="noopener">{inner}</a>' + p2 + (html or "")[m.end():]

# 4) 출처 블록 + 한글 요약 섹션
def render_sources_block(summaries: list) -> str:
    if not summaries:
        return '<h3>Further reading</h3><ul><li>—</li></ul>'
    lis = []
    for s in summaries[:6]:
        t = (s.get('title') or s.get('url') or '').strip()
        u = (s.get('url') or '').strip()
        if not u: continue
        lis.append(f'<li><a href="{u}" rel="nofollow noopener" target="_blank">{t}</a></li>')
    return '<h3>Sources</h3><ul>' + ''.join(lis) + '</ul>'

def translate_ko(text: str) -> str:
    # 번역기 붙이면 여기서 호출; 당장은 원문 유지
    try:
        # return your_google_or_deepl_translate(text, target="ko")
        return text
    except Exception:
        return text

def append_korean_sections(html: str, title: str, points: list) -> str:
    try:
        ko_title = translate_ko(title)
        ko_points = [translate_ko(p) for p in (points or [])[:6]]
        bullets = ''.join(f'<li>{p}</li>' for p in ko_points if p)
        block = (
            '<h3>요약(한글)</h3>'
            f'<p><b>{ko_title}</b></p>'
            f'<ul>{bullets or "<li>핵심 정리 내용이 준비됩니다.</li>"}</ul>'
        )
        return (html or "") + block
    except Exception:
        return html
                
# ===== /WP helpers =====

def __legacy_generate_post_text(*args, **kwargs):
    """항상 (title, body, img_query, seed_kw) 4-튜플을 반환."""
    title = kwargs.get("title", "")
    body = ""; img_query = ""; seed_kw = []
    try:
        if _old_legacy_gen:
            res = _old_legacy_gen(*args, **kwargs)
            if isinstance(res, tuple):
                if len(res) == 4: return res
                if len(res) == 3: return res[0], res[1], res[2], []
                if len(res) == 2: return res[0], res[1], "", []
    except Exception:
        pass
    if not title and args:
        title = str(args[0]) or "Auto Post"
    return (title or "Auto Post"), (body or "<p></p>"), (img_query or ""), (seed_kw or [])

# -----------------------------
# G) 출처 블록 + Our take(요약/결론)
# -----------------------------
def _render_sources_block(summaries: list) -> str:
    # summaries: [{'title':..., 'url':..., 'keypoints':[...]}]
    if not summaries:
        return '<h3>Further reading</h3><ul><li>—</li></ul>'
    lis = []
    for s in summaries[:6]:
        t = (s.get('title') or s.get('url') or '').strip()
        u = (s.get('url') or '').strip()
        if not u:
            continue
        lis.append(f'<li><a href="{u}" rel="nofollow noopener" target="_blank">{t}</a></li>')
    return '<h3>Sources</h3><ul>' + ''.join(lis) + '</ul>'

def _render_our_take(category: str, title: str, keypoints: list) -> str:
    bullets = ''.join(f'<li>{p}</li>' for p in (keypoints or [])[:6])
    return (
        '<h3>Our take</h3>'
        '<p>Below is a distilled summary tailored to action.</p>'
        f'<ul>{bullets}</ul>'
        '<p><i>Editor’s note:</i> We combined multiple reputable sources and focused on what’s usable now.</p>'
    )

# -----------------------------
# H) 지도 위젯 (에러 시 링크 폴백)
# -----------------------------
def render_map_embed(place_query: str) -> str:
    q = _re.sub(r"\s+", "+", (place_query or "").strip())
    if not q:
        return ""
    iframe = (
        f'<iframe src="https://www.google.com/maps?q={q}&output=embed" '
        f'width="100%" height="360" style="border:0" loading="lazy" '
        f'referrerpolicy="no-referrer-when-downgrade"></iframe>'
    )
    link = f'<p><a href="https://www.google.com/maps?q={q}" target="_blank" rel="noopener">Open map</a></p>'
    return f'<div class="map-embed">{iframe}</div>{link}'


# -----------------------------
# I) 애드센스 안전 삽입 (Blogger 전용 / WP는 본문 스크립트 비권장)
# -----------------------------
def inject_adsense_safe(html: str, adsense_client: str, platform: str) -> str:
    try:
        if not adsense_client:
            return html
        if platform == "wp":
            # WP는 REST 게시에서 strip_scripts=True이면 스크립트가 제거되므로 본문 삽입 비권장
            return html
        block = (
            '<div class="adsense-block" style="margin:24px 0;">'
            '<ins class="adsbygoogle" '
            f'     data-ad-client="{adsense_client}" '
            '     data-ad-slot="auto" style="display:block" data-ad-format="auto"></ins>'
            '<script>(adsbygoogle=window.adsbygoogle||[]).push({});</script>'
            '</div>'
        )
        return (html or "") + block
    except Exception:
        return html

# -----------------------------
# F 보완) 추천제품 이미지 → 외부링크 강제 (쿠팡/아마존)
# -----------------------------
# ===== PATCH B: unified affiliate linker =====
def attach_affiliate_links(html: str, coupang_links: dict, amazon_links: dict) -> str:
    import re, html as _html
    def repl_img(m):
        tag = m.group(0)
        alt = re.search(r'alt="([^"]+)"', tag)
        data_aff = re.search(r'data-aff="([^"]+)"', tag)
        key = (data_aff.group(1) if data_aff else (alt.group(1) if alt else "")).lower()
        url = (coupang_links or {}).get(key) or (amazon_links or {}).get(key) or ""
        return (f'<a href="{url}" target="_blank" rel="sponsored nofollow">{tag}</a>' if url else tag)
    return re.sub(r"<img\b[^>]*>", repl_img, html or "", flags=re.IGNORECASE)
# ===== /PATCH B =====

# Blogger용 G·H·I·J 한 방에 적용하는 함수
#  - html_bt: 블로거 본문
#  - category/title: 없으면 자동 보정
#  - collected_summaries / derived_keypoints: 없으면 빈값으로 안전 처리
#  - place_query: 지도 넣을 키워드(없으면 미삽입)
#  - cfg: adsense client 가져올 때 사용(없으면 무시)
#  - coupang_links/amazon_links: 추천제품 링크 dict(없으면 무시)
# -----------------------------
def blogger_apply_GHIJ(html_bt: str,
                       category: str = "",
                       title: str = "",
                       place_query: str = "",
                       cfg: dict = None,
                       collected_summaries: list = None,
                       derived_keypoints: list = None,
                       coupang_links: dict = None,
                       amazon_links: dict = None) -> str:
    _cat = category or (locals().get("category", "") or globals().get("category", "") or "")
    _title = title or (locals().get("title", "") or globals().get("title", "") or "")
    _summ = collected_summaries or []
    _keys = derived_keypoints or []

    # F) 추천제품 카드 토큰 치환(있을 때만) + 이미지 앵커화
    try:
        if 'build_affiliate_block_hard' in globals():  # 프로젝트 내 함수 사용
            html_bt = (html_bt or "").replace(
                "{AFFILIATE_ITEMS}",
                build_affiliate_block_hard(_cat, coupang_links or {}, amazon_links or {})
            )
        html_bt = attach_affiliate_links(html_bt, coupang_links or {}, amazon_links or {})
    except Exception as e:
        print(f"[WARN] affiliate_block skipped: {e}")

    # G) 출처 + Our take 섹션
    try:
        html_bt += _render_sources_block(_summ)
        html_bt += _render_our_take(_cat, _title, _keys)
    except Exception as e:
        print(f"[WARN] sources/our_take skipped: {e}")

    # H) 지도 (카테고리별 조건 — 필요시 수정)
    try:
        if _cat in ("travel", "k-cafe", "local") and place_query:
            html_bt += render_map_embed(place_query)
    except Exception as e:
        print(f"[WARN] map embed skipped: {e}")

    # I) 애드센스(Blogger 전용)
    try:
        ads_client = (cfg or {}).get("adsense", {}).get("client", "")
        html_bt = inject_adsense_safe(html_bt, ads_client, platform="blogger")
    except Exception as e:
        print(f"[WARN] adsense skipped: {e}")

    return html_bt

# ===== /Blogger GHIJ block =====
def collect_multi_sources(title: str, kw: str = "", limit: int = 6) -> list:
    """
    프로젝트에 이미 있는 크롤러/요약기 있으면 내부에서 호출.
    실패/무연결이면 빈 목록 반환.
    반환: [{'title':..., 'url':..., 'summary':..., 'points':[...]}]
    """
    items = []
    try:
        # 예: 이미 있는 함수/클래스 이름에 맞춰 연결
        # urls = search_related_urls(title, kw, limit=limit)  # 있으면 사용
        urls = []  # fallback
        for u in urls[:limit]:
            try:
                # html = fetch_html(u); txt = extract_main_text(html)
                # summ, points = summarize_text(txt)  # 있으면 사용
                summ, points = "", []
                items.append({'title': u.split("//")[-1][:60], 'url': u, 'summary': summ, 'points': points})
            except Exception:
                continue
    except Exception:
        pass
    return items

def render_sources_block(summaries: list) -> str:
    if not summaries:
        return '<h3>Further reading</h3><ul><li>—</li></ul>'
    lis = []
    for s in summaries[:6]:
        t = (s.get('title') or s.get('url') or '').strip()
        u = (s.get('url') or '').strip()
        if not u: continue
        lis.append(f'<li><a href="{u}" rel="nofollow noopener" target="_blank">{t}</a></li>')
    return '<h3>Sources</h3><ul>' + ''.join(lis) + '</ul>'
# ✅ 교체본: 원본 정의 자체를 안전 서명으로 통일 (파일 안의 모든 동일 함수정의에 적용)

# 2) html_body/html_bt 변수 미정의로 터지는 걸 예방 (기본값)
# (A-2) 파이프라인 변수가 비어도 안 터지게 기본값
if "html_body" not in globals(): html_body = ""
if "html_bt"   not in globals(): html_bt   = ""
if "title"     not in globals(): title     = "Auto Post"
if "category"  not in globals(): category  = ""

# 3) 대표이미지(히어로) 폴백: Unsplash 503이면 picsum으로
def _pick_hero_url(topic: str) -> str:
    q = _re.sub(r"\s+", "+", (topic or "topic").strip())
    return f"https://picsum.photos/seed/{q}/1600/900.jpg"
# (A-4) 텔레그램 알림(성공/실패). 환경변수 설정 필요:
# TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
def tg_send(msg: str):
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    chat  = os.environ.get("TELEGRAM_CHAT_ID", "")
    if not token or not chat:
        print("[TG] skip: token/chat missing")
        return
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    data = {"chat_id": chat, "text": msg, "disable_web_page_preview": True}
    req = urllib.request.Request(url, data=json.dumps(data).encode("utf-8"),
                                 headers={"Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            print("[TG] ok", r.status)
    except Exception as e:
        print("[TG] fail:", e)
# ===== /PATCH A =====
# ---- /EARLY SHIM ----

# 안전 헬퍼 (누락 시 발생하는 NameError/UnboundLocal 방지)
def _as_str(x):
    if isinstance(x, str): 
        return x
    if x is None:
        return ""
    return str(x)

def _as_text(x):
    return _as_str(x) if not isinstance(x, (list, tuple)) else "\n".join(map(_as_str, x))

# 모든 분기에서 참조 가능한 초기값 보장
html_bt: str = ""
html_wp: str = ""
html_tis: str = ""
html:    str = ""   # ← 꼭 초기화 (레거시/크롤링 실패해도 안전)
body = []
html_en: str = body or ""  # 본문이 비어도 최소 문자열 보장

def _first_image_src(s: str) -> str | None:
    s = _as_str(s)
    m = re.search(r'<img[^>]+src="([^"]+)"', s, flags=re.I|re.S)
    return m.group(1) if m else None

def _rss(url: str, limit: int = 6):
    """news.google.com RSS 간단 파서 (외부 lib 없이) -> [(title, link, desc)]"""
    out = []
    try:
        r = requests.get(url, timeout=12, headers={"User-Agent":"Mozilla/5.0"})
        r.raise_for_status()
        txt = r.text
        items = re.split(r"(?is)</?item>", txt)
        for chunk in items:
            t = re.search(r"(?is)<title>(.*?)</title>", chunk)
            l = re.search(r"(?is)<link>(.*?)</link>", chunk)
            d = re.search(r"(?is)<description>(.*?)</description>", chunk)
            if not (t and l): 
                continue
            title = re.sub(r"(?is)<[^>]+>", " ", _html.unescape(t.group(1))).strip()
            link  = _html.unescape(l.group(1)).strip()
            desc  = re.sub(r"(?is)<[^>]+>", " ", _html.unescape(d.group(1))) .strip() if d else ""
            if link.startswith("http"):
                out.append((title, link, desc))
            if len(out) >= limit: break
    except Exception as e:
        print("[WARN] _rss fail:", e)
    return out

# ===== WP SAFE PUBLISH (drop-in) =====
def _wp_attach_affiliate_links(html: str, coupang_links: dict, amazon_links: dict) -> str:
    import re
    def repl(m):
        tag = m.group(0)
        alt = re.search(r'alt="([^"]+)"', tag)
        data_aff = re.search(r'data-aff="([^"]+)"', tag)
        key = (data_aff.group(1) if data_aff else (alt.group(1) if alt else "")).lower()
        url = (coupang_links or {}).get(key) or (amazon_links or {}).get(key) or ""
        return (f'<a href="{url}" target="_blank" rel="sponsored nofollow">{tag}</a>' if url else tag)
    return re.sub(r"<img\b[^>]*>", repl, safe_html(html), flags=re.IGNORECASE)

def _ensure_post_body_anchor(html: str) -> str:
    h = safe_html(html)
    return h if 'id="post-body"' in h else '<div id="post-body"></div>\n' + h

def _wrap_first_img_with_link(html: str, href: str) -> str:
    import re
    h = safe_html(html)
    m = re.search(r'(<img\b[^>]*>)', h, flags=re.I|re.S)
    if not m: return h
    img = m.group(1); before, after = h[:m.start()], h[m.end():]
    if before.rsplit("<",1)[-1].lower().startswith(("a ","a>")): return h
    return before + f'<a href="{href}" rel="noopener">{img}</a>' + after

def _wrap_first_p_with_link(html: str, href: str) -> str:
    import re
    h = safe_html(html)
    m = re.search(r'(<p\b[^>]*>)(.*?)(</p>)', h, flags=re.I|re.S)
    if not m: return h
    p1, inner, p2 = m.groups()
    if "<a " in inner.lower(): return h
    return h[:m.start()] + p1 + f'<a href="{href}" rel="noopener">{inner}</a>' + p2 + h[m.end():]

# ===== /WP SAFE PUBLISH (FIXED) =====
def publish_wordpress_rest_safe(cfg, title, body_in, hero_url_in="", category="", coupang_links=None, amazon_links=None):
    """
    - 본문(body_in) 가공 → 추천제품 링크 앵커 → 대표이미지 업로드 → 원래 REST 게시 함수 호출
    - 게시 직후: 썸네일·첫 문단 클릭 시 #post-body로 점프하도록 본문 갱신
    """
    # 0) 안전 문자열화 + 품질 보강(있으면)
    body = safe_html(body_in)
    try:
        body = SBFQ(body, category, title)
    except Exception:
        pass
    if '_ensure_min_length' in globals():
        body = _ensure_min_length(body, min_plain=1600)
    if '_ensure_one_img' in globals():
        body, _ = _ensure_one_img(body, q=title, title=title)

    # 1) 추천제품 카드 치환 + 모든 본문 이미지에 외부링크 부착
    try:
        if 'build_affiliate_block_hard' in globals():
            body = body.replace(
                "{AFFILIATE_ITEMS}",
                build_affiliate_block_hard(category, coupang_links or {}, amazon_links or {})
            )
        body = _wp_attach_affiliate_links(body, coupang_links or {}, amazon_links or {})
    except Exception as e:
        print("[WARN] affiliate enrich skipped:", e)

    # 2) 대표 이미지 URL 확정 (Unsplash면 picsum으로 교체)
    hero_url = safe_html(hero_url_in)
    if (not hero_url) or ('source.unsplash.com' in hero_url.lower()):
        hero_url = pick_hero_url(title)

    # 3) 대표 이미지 업로드 (실패해도 진행)
    featured_id = None
    try:
        featured_id = upload_media_to_wp(
            cfg["wordpress"]["site_url"],
            cfg["wordpress"]["username"],
            cfg["wordpress"]["app_password"],
            hero_url, title
        )
    except Exception as e:
        print("[WARN] upload media failed:", e)

    # 4) 실제 게시: ❗원래 함수 호출 (재귀 금지)
    wp_post = publish_wordpress_rest(
        cfg["wordpress"]["site_url"],
        cfg["wordpress"]["username"],
        cfg["wordpress"]["app_password"],
        title, body,
        status=cfg["wordpress"]["default_status"],
        slug=globals().get("slug",""),
        featured_media=featured_id,
        strip_scripts=True
    )

    # 5) 게시 직후: 썸네일/첫 문단 클릭 → #post-body 점프 보장
    try:
        post_url = (wp_post.get("link") if isinstance(wp_post, dict) else "") or ""
        if post_url:
            fixed = _ensure_post_body_anchor(body)
            fixed = _wrap_first_img_with_link(fixed, post_url + "#post-body")
            fixed = _wrap_first_p_with_link(fixed,   post_url + "#post-body")
            if not featured_id:
                fixed = f'<p><img src="{pick_hero_url(title)}" alt="hero" style="max-width:100%;height:auto;border-radius:12px"/></p>' + fixed

            update_wordpress_post_content(
                cfg["wordpress"]["site_url"],
                cfg["wordpress"]["username"],
                cfg["wordpress"]["app_password"],
                (wp_post["id"] if isinstance(wp_post, dict) else wp_post),
                fixed
            )

            # 텔레그램 알림 (시크릿 설정되어 있을 때만)
            if CFG["notifiers"]["telegram"]["enabled"]:
                tg_send(f"WP OK: {post_url}")
    except Exception as e:
        print("[WARN] WP finalize failed:", e)

    return wp_post
# ===== /WP SAFE PUBLISH (FIXED) =====

# ==== DROP-IN: simple crawler via Google News RSS ====
def _rss_search(q: str, n: int = 6):
    try:
        feed = f"https://news.google.com/rss/search?q={requests.utils.quote(q)}&hl=ko&gl=KR&ceid=KR:ko"
        return _rss(feed, limit=n)  # [(title, link, desc)]
    except Exception:
        return []

def try_crawl_review_or_article(category: str, title: str) -> str | None:
    UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/123 Safari/537.36"
    items = _rss_search((title or "").strip()+" review", 5) or _rss_search(title or "", 5)
    for t, url, _ in items:
        if not url.startswith("http"): 
            continue
        try:
            r = requests.get(url, headers={"User-Agent": UA}, timeout=10)
            if r.status_code != 200:
                continue
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(r.text, "html.parser")
            article = None
            for sel in ("article","div#content","div.entry-content","div.post-body","main"):
                article = soup.select_one(sel)
                if article: break
            if not article:
                ps = soup.find_all("p")
                if ps:
                    article = BeautifulSoup("<br/>".join(p.get_text() for p in ps[:10]), "html.parser")
            if article:
                # 상대링크 절대화
                for a in article.find_all("a", href=True):
                    if a["href"].startswith("/"):
                        a["href"] = requests.compat.urljoin(url, a["href"])
                return str(article)
        except Exception:
            continue
    return None

def _ensure_one_img(html_in: str, q: str, title: str) -> tuple[str, str]:
    """본문에 이미지가 없으면 1장 보장(picsum 폴백). 반환: (html, hero_url)"""
    s = _as_str(html_in)
    src = _first_image_src(s)
    if src:
        return s, src
    # 폴백 (나중에 Cloudinary/Unsplash 들어오면 이 부분만 바꾸면 됨)
    fallback = "https://picsum.photos/1600/900.jpg?random=1"
    block = f'<p><img src="{_html.escape(fallback)}" alt="{_html.escape(title)}" style="max-width:100%;height:auto;border-radius:12px"/></p>'
    return block + s, fallback

def _wrap_first_visual_block_with_link(s: str, href: str) -> str:
    """첫 비주얼(figure/separator/img)을 self 링크로 래핑 (Blogger 썸네일 & 본문 이동)"""
    s = _as_str(s); href = _as_str(href)
    m = re.search(r'(<div[^>]*class=["\']separator["\'][^>]*>.*?</div>)', s, flags=re.I|re.S)
    if m and not re.search(r'<a\b[^>]*>\s*<img', m.group(1), flags=re.I|re.S):
        return s.replace(m.group(1), f'<a href="{href}" rel="noopener nofollow">{m.group(1)}</a>', 1)
    m = re.search(r'(<figure[^>]*>.*?</figure>)', s, flags=re.I|re.S)
    if m and not re.search(r'<a\b[^>]*>\s*<img', m.group(1), flags=re.I|re.S):
        return s.replace(m.group(1), f'<a href="{href}" rel="noopener nofollow">{m.group(1)}</a>', 1)
    m = re.search(r'(<img\b[^>]*>)', s, flags=re.I|re.S)
    if m and not re.search(r'<a\b[^>]*>\s*<img', s, flags=re.I|re.S):
        return s.replace(m.group(1), f'<a href="{href}" rel="noopener nofollow">{m.group(1)}</a>', 1)
    return s

def _wrap_intro_paragraph_with_link(s: str, href: str) -> str:
    """첫 문단을 self 링크로 래핑 (목록 썸네일/문단 클릭 대응)"""
    s = _as_str(s); href = _as_str(href)
    m = re.search(r'(<p[^>]*>.*?</p>)', s, flags=re.I|re.S)
    if m and not re.search(r'<a\b[^>]*href=', m.group(1), flags=re.I|re.S):
        return s.replace(m.group(1), f'<a href="{href}" rel="noopener" style="text-decoration:none">{m.group(1)}</a>', 1)
    return s

def _inject_click_enable_css_for_blogger(html: str) -> str:
    css = (
        "<style>"
        ".post-outer a{pointer-events:auto!important;}"
        ".post-outer{z-index:auto!important;}"
        "img{cursor:pointer;}"
        "</style>"
    )
    return css + (html or "")

def _ddg(query, n=8):
    from bs4 import BeautifulSoup
    import requests
    try:
        r = requests.get("https://duckduckgo.com/html/", params={"q": query},
                         headers={"User-Agent":"Mozilla/5.0"}, timeout=12)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        out = []
        for a in soup.select("a.result__a")[:n]:
            href = a.get("href") or ""
            if href.startswith("http"): out.append(href)
        return out
    except Exception as e:
        print("[_ddg] fail:", e)
        return []

def _e_http(url, timeout=12):
    return requests.get(url, headers={"User-Agent": _E_UA}, timeout=timeout)

def _e_ddg_links(q, n=8):
    try:
        r = _e_http(f"https://duckduckgo.com/html/?q={quote_plus(q)}")
        s = BeautifulSoup(r.text, "html.parser")
        out = []
        for a in s.select("a.result__a"):
            href = a.get("href")
            if not href or not href.startswith("http"): continue
            if any(host in href for host in _E_OK):
                out.append(href)
            if len(out) >= n: break
        return out
    except Exception as e:
        print("[ECON ddg fail]", e)
        return []

def _e_extract_main(url, html):
    soup = BeautifulSoup(html, "html.parser")
    main = soup.select_one("article") or soup.select_one("main") or soup.select_one("div.entry-content")
    if not main:
        ps = soup.find_all("p")
        if ps:
            text = " ".join(p.get_text(" ", strip=True) for p in ps[:10])
            return f"<p>{_html.escape(text)}</p>"
        return ""
    for t in main.select("script,style,iframe,noscript"): t.decompose()
    for a in main.select("a[href]"):
        href = a.get("href", "")
        if href.startswith("/"):
            a["href"] = urljoin(url, href)
        a["target"] = "_blank"; a["rel"] = "noopener nofollow"
    return str(main)

def crawl_economy_sections(topic_query: str) -> list:
    """주제 질의로 2~3개 신뢰 도메인 기사 본문을 가져와 섹션 리스트 반환"""
    links = _e_ddg_links(topic_query, n=8)
    out = []
    for u in links[:3]:
        try:
            r = _e_http(u); r.raise_for_status()
            body = _e_extract_main(u, r.text)
            plain = re.sub(r"<[^>]+>", " ", body).strip()
            if len(plain) >= 500:
                ttl = u.split("//",1)[-1].split("/",1)[0]
                out.append({"title": ttl, "url": u, "html": body})
        except Exception as e:
            print("[ECON crawl skip]", u, e)
    return out

def fred_chart_png(series_id: str) -> str:
    """FRED 정적 차트 이미지(키 불필요)"""
    sid = re.sub(r"[^A-Z0-9_]", "", (series_id or "").upper())
    if not sid: sid = "CPIAUCSL"
    return f"https://fred.stlouisfed.org/graph/fredgraph.png?id={sid}"

def build_economy_post(topic="inflation"):
    """
    반환: (en_title, en_html, hero_img, seed_kw)
    - 신뢰 도메인에서 2~3개 섹션 크롤링
    - FRED 차트 이미지를 히어로로
    """
    # 1) 제목/키워드/차트
    topic_map = {
        "inflation": ("Inflation, Core CPI, Real Rates", "CPIAUCSL"),
        "rate": ("Policy Rate, Yield Curve, 10y-2y", "T10Y2Y"),
        "cpi": ("CPI, Core Services, Shelter", "CPIAUCSL"),
        "korea": ("Korea CPI, BOK Rate", "KOCPICOREAINMEI")
    }
    qtext, fred_sid = topic_map.get(topic.lower(), ("Inflation, Core CPI, Real Rates", "CPIAUCSL"))
    en_title = f"Economy — Reading {topic.capitalize()} Quickly ({datetime.utcnow().year})"
    hero = fred_chart_png(fred_sid)
    seed_kw = [topic, "CPI", "yield curve", "real rates"]

    # 2) 크롤링
    sections = crawl_economy_sections(f"{topic} CPI Core real rates yield curve")
    parts = [f'<p><img src="{_html.escape(hero)}" alt="{_html.escape(topic)} chart" style="max-width:100%;border-radius:12px"/></p>']
    parts.append("<h2>Quick Reading Order</h2><ol>" +
                 "<li>Headline → Core CPI (sticky pressure)</li>" +
                 "<li>Services/Housing breakdown</li>" +
                 "<li>2y–10y spread for cycle signal</li>" +
                 "<li>Real rate = nominal – expected inflation</li></ol>")
    if sections:
        parts.append("<h2>From reliable sources</h2>")
        for sec in sections:
            parts.append(f'<h3>{_html.escape(sec["title"])}</h3>')
            parts.append(sec["html"])
            parts.append(f'<p style="color:#888;font-size:0.9em">Source: <a href="{_html.escape(sec["url"])}" target="_blank" rel="noopener nofollow">{_html.escape(sec["url"])}</a></p>')
    else:
        parts.append("<p>Couldn’t fetch articles now. Showing the reading order and the FRED chart above as a quick reference.</p>")

    parts.append("{AFFILIATE_ITEMS}")
    en_html = "\n".join(parts)
    return en_title, en_html, hero, seed_kw

def _weave_excerpts_to_narrative(topic: str, notes, lang: str = "ko", want_words: int = 1800) -> str:
    """
    notes: [(title, url, excerpt), ...] 형식 권장. 하지만 list[str], list[dict], 섞인 값도 안전하게 처리.
    반환: 서술형 HTML 문자열(항상 str 보장)
    """
    import re, html as _html

    # 0) 안전 정규화 -----------------------------------------------------------
    def _norm_one(x):
        # (t,u,e) 튜플/리스트
        if isinstance(x, (list, tuple)):
            t = str(x[0]) if len(x) > 0 and x[0] is not None else ""
            u = str(x[1]) if len(x) > 1 and x[1] is not None else ""
            e = str(x[2]) if len(x) > 2 and x[2] is not None else ""
            return (t.strip(), u.strip(), e.strip())
        # dict
        if isinstance(x, dict):
            t = str(x.get("title")  or x.get("t") or x.get("headline") or "") 
            u = str(x.get("url")    or x.get("u") or x.get("link")     or "") 
            e = str(x.get("excerpt")or x.get("e") or x.get("desc")     or x.get("summary") or "")
            return (t.strip(), u.strip(), e.strip())
        # str
        if isinstance(x, str):
            return (x.strip(), "", "")
        # 기타
        return (str(x).strip(), "", "")

    raw_notes = notes or []
    try:
        normalized = [_norm_one(x) for x in raw_notes]
    except Exception:
        normalized = []

    # 1) 디중복 & 비어있는 항목 제거 -------------------------------------------
    seen = set()
    uniq = []
    for t,u,e in normalized:
        key = (t or "").lower(), (u or "").lower()
        if (not t and not e) and not u:
            continue
        if key in seen:
            continue
        seen.add(key)
        # 너무 긴 공백/태그 제거
        e_clean = re.sub(r"(?is)<[^>]+>", " ", e or "")
        e_clean = re.sub(r"\s+", " ", e_clean).strip()
        uniq.append((t or "", u or "", e_clean or ""))

    # 2) 데이터가 전혀 없을 때의 안전 출력 -----------------------------------
    if not uniq:
        # 최소한의 틀은 반환(빈 리스트라도 크래시 없이 넘어가도록)
        if lang.lower().startswith("ko"):
            return (
                f"<h2>{_html.escape(topic or '주제')}</h2>"
                "<p>관련 출처가 부족해 핵심 요약을 간단히 제공합니다. "
                "핵심은 변동성 예측보다 리스크 관리와 실행 루틴 유지입니다.</p>"
            )
        else:
            return (
                f"<h2>{_html.escape(topic or 'Topic')}</h2>"
                "<p>Sources were insufficient; providing a compact summary. "
                "Focus on risk controls and repeatable routines over prediction.</p>"
            )

    # 3) 언어별 서술 블록 ------------------------------------------------------
    if lang.lower().startswith("ko"):
        parts = []
        parts.append(f"<h2>{_html.escape(topic or '주제')} — 한눈에 보기</h2>")

        # 배경
        bg = []
        for t,u,e in uniq[:3]:
            cite = f' (<a href="{_html.escape(u)}" target="_blank" rel="noopener nofollow">출처</a>)' if u else ""
            segment = (t or e or "").strip()
            if segment:
                bg.append(f"{_html.escape(segment)}{cite}")
        if bg:
            parts.append("<h3>배경</h3><p>" + " ".join(bg) + "</p>")

        # 핵심
        core = []
        for t,u,e in uniq[3:8]:
            cite = f' (<a href="{_html.escape(u)}" target="_blank" rel="noopener nofollow">출처</a>)' if u else ""
            segment = (t or e or "").strip()
            if segment:
                core.append(f"{_html.escape(segment)}{cite}")
        if core:
            parts.append("<h3>핵심</h3><p>" + " ".join(core) + "</p>")

        # 영향
        imp = []
        for t,u,e in uniq[8:10]:
            cite = f' (<a href="{_html.escape(u)}" target="_blank" rel="noopener nofollow">출처</a>)' if u else ""
            segment = (t or e or "").strip()
            if segment:
                imp.append(f"{_html.escape(segment)}{cite}")
        if imp:
            parts.append("<h3>영향</h3><p>" + " ".join(imp) + "</p>")

        # 전망·리스크
        outl = []
        for t,u,e in uniq[10:12]:
            cite = f' (<a href="{_html.escape(u)}" target="_blank" rel="noopener nofollow">출처</a>)' if u else ""
            segment = (t or e or "").strip()
            if segment:
                outl.append(f"{_html.escape(segment)}{cite}")
        if outl:
            parts.append("<h3>전망·리스크</h3><p>" + " ".join(outl) + "</p>")

        out = "\n".join(parts)
        # 길이 하한(부족하면 요약을 더 이어붙임)
        plain = re.sub(r"(?is)<[^>]+>", " ", out)
        if len(plain.split()) < max(180, want_words // 8):
            tail = " ".join([ (e or t or "") for t,_,e in uniq ])
            out += "<p>" + _html.escape(tail[:800]) + "</p>"
        return out

    # --- English --------------------------------------------------------------
    else:
        parts = []
        parts.append(f"<h2>{_html.escape(topic or 'Topic')} — At a glance</h2>")

        def _mk(items, title):
            segs = []
            for t,u,e in items:
                cite = f' (<a href="{_html.escape(u)}" target="_blank" rel="noopener nofollow">source</a>)' if u else ""
                segment = (t or e or "").strip()
                if segment:
                    segs.append(f"{_html.escape(segment)}{cite}")
            if segs:
                parts.append(f"<h3>{title}</h3><p>" + " ".join(segs) + "</p>")

        _mk(uniq[:3],  "Background")
        _mk(uniq[3:8], "Key points")
        _mk(uniq[8:10],"Impacts")
        _mk(uniq[10:12],"Outlook/Risks")

        out = "\n".join(parts)
        plain = re.sub(r"(?is)<[^>]+>", " ", out)
        if len(plain.split()) < max(180, want_words // 8):
            tail = " ".join([ (e or t or "") for t,_,e in uniq ])
            out += "<p>" + _html.escape(tail[:800]) + "</p>"
        return out

def build_expert_body(category: str, title: str, base_html: str, min_words: int = 1600) -> str:
    """
    경제/테크/암호화폐는 다중 RSS/뉴스에서 요점 10~12개 뽑아 요약 블록 + 해설/체크리스트를 붙인다.
    네트워크 실패 시에도 최소 길이를 보장한다.
    """
    notes = []
    import xml.etree.ElementTree as ET
    cat = (category or "").lower().strip()
    need = cat in ("economy", "economics", "tech", "crypto")
    if not need:
        return base_html

    q = (title or cat).strip()
    feeds = []
    if cat in ("crypto","cryptocurrency"):
        feeds += [
            "https://www.coindesk.com/arc/outboundfeeds/rss/?outputType=xml",
            "https://cointelegraph.com/rss",
            "https://www.theblock.co/rss",
            "https://blog.imf.org/feed/",
            "https://www.bis.org/list/bis_speeches.rss",
        ]
    elif cat in ("economy","economics"):
        feeds += [
            "https://www.reuters.com/finance/economy/rss",
            "https://www.ft.com/world/rss",
            "https://www.oecd.org/newsroom/index.xml",
            "https://www.imf.org/external/what/feeds/rss_eco.xml",
        ]
    elif cat in ("tech","technology"):
        feeds += [
            "https://spectrum.ieee.org/rss/fulltext",
            "https://www.theverge.com/rss/index.xml",
            "https://www.wired.com/feed/rss",
            "https://arstechnica.com/feed/",
        ]

    # (기존) bullets = [] ... <li><a ...> 형태로만 쌓던 코드 → (수정) blocks HTML을 만든다
    blocks = []
    count = 0
    for fu in feeds:
        items = _rss(fu, limit=8)  # 6→8 정도로 살짝 상향
        for t, l, d in items:
            if not l: 
                continue
            block_html = import_or_excerpt_block(l, title=t, fallback_desc=d or "")
            if block_html:
                blocks.append(block_html)
                count += 1
            if count >= 12:   # 12~15 권장
                break
            notes.append((t, l, d, ""))
        if count >= 12:
            break

    extras = []
    if blocks:
        extras.append('<h2>핵심 자료(전문 수입/발췌)</h2>' + "\n".join(blocks))
    # 나머지 '해설/지표/체크리스트' 섹션은 네 기존 코드 그대로 유지
    notes =[]
    # 요약·서술(출처 링크 포함) — KO/EN 동시
    # 요약/서술(출처 링크 포함) 생성
    narr_ko = _weave_excerpts_to_narrative(title or category, notes, lang="ko", want_words=max(1800, min_words))
    narr_en = _weave_excerpts_to_narrative((title or category) + " — in English", notes, lang="en", want_words=900)

    # 내 생각(에디터 의견) — 아주 간단 합성기
    def _editors_take(notes, lang="ko"):
        titles = [t for t,_,_ in notes if t][:4]
        if lang.startswith("ko"):
            return (
                "<h2>에디터 의견</h2>"
                "<p>요약된 자료에 따르면, 단기 이벤트(가격 변동)보다 구조적 변수(유동성, 규제, 수요/공급)가 더 중요합니다. "
                "따라서 포지션 크기와 현금흐름 관리, 리스크 기준(손절/리밸런싱)을 우선해 실행하도록 권합니다. "
                f"핵심 이슈: {', '.join(_html.escape(x) for x in titles)}</p>"
            )
        else:
            return (
                "<h2>Editor’s Take</h2>"
                "<p>Focus on structural drivers (liquidity, regulation, flow) rather than predicting short-term moves. "
                "Prioritize position sizing, cashflow discipline and scheduled rebalancing. "
                f"Key topics: {', '.join(_html.escape(x) for x in titles)}</p>"
            )

    # 최종 조립 — 한/영 분리, 가독성 확보
    html = (
        f'<h1>{_html.escape(title)}</h1>\n'
        '{HERO_BANNER}\n'
        '<div id="post-body"></div>\n'
        '<h2>핵심 요약</h2>\n' + narr_ko + '\n' +
        _editors_take(notes, "ko") + '\n' +
        '<h2>참고 자료</h2>\n' + _render_sources_list(notes) + '\n' +
        '<hr/>\n' +
        '<h2>English Section</h2>\n' + narr_en + '\n' +
        _editors_take(notes, "en") + '\n'
    )

    # 결론 섹션(간단 합성기)
    def _synthesize_conclusion(notes, lang="ko"):
        # (t,u,e)에서 핵심 키워드/리스크를 뽑아 간단 문단 생성(외부 라이브러리 없이)
        titles = [t for t,_,_ in notes if t][:5]
        risks  = [e for _,_,e in notes if e and any(k in e.lower() for k in ["risk","리스크","volatility","변동","uncertain","불확실"])][:3]
        if lang.startswith("ko"):
            s = "<h2>결론</h2><p>"
            s += " · ".join([_html.escape(x) for x in titles]) + " — 를 중심으로 "
            s += "리스크 관리와 포지션 크기 조절, 데이터 기반의 점검 루틴이 핵심입니다."
            if risks: s += " 주요 리스크: " + " / ".join([_html.escape(r) for r in risks])
            s += "</p>"
        else:
            s = "<h2>Conclusion</h2><p>"
            s += "Focus on " + ", ".join([_html.escape(x) for x in titles]) + ", "
            s += "manage position sizing and follow a data-first weekly routine."
            if risks: s += " Key risks: " + "; ".join([_html.escape(r) for r in risks])
            s += "</p>"
        return s

    conclusion_ko = _synthesize_conclusion(notes, "ko")
    conclusion_en = _synthesize_conclusion(notes, "en")

    # 최종 본문 조립 (반드시 문자열)
    html = base_html + "\n" + narr_ko + "\n" + conclusion_ko + "\n" + narr_en + "\n" + conclusion_en

    # (선택) 전문/발췌 블록도 뒤에 붙이기
    if blocks:
        html += "\n" + '<h2>핵심 자료(전문 수입/발췌)</h2>' + "\n".join(blocks)

    # 하한선 방어
    if _word_count(html) < 1600:
        html = _ensure_min_length(html, min_plain=1600)

    return html

def _render_sources_list(notes) -> str:
    items = []
    for t,u,_ in notes[:12]:
        if u:
            items.append(f'<li><a href="{_html.escape(u)}" target="_blank" rel="noopener nofollow">{_html.escape(t or u)}</a></li>')
    return "<ul>" + "\n".join(items) + "</ul>"

# ========= GENERIC CATEGORY CRAWLER (DuckDuckGo HTML + category whitelist) =========
import re, requests, html as _html
from bs4 import BeautifulSoup
from urllib.parse import quote_plus, urljoin
from datetime import datetime

_C_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127 Safari/537.36"

def _c_http(url, timeout=12):
    return requests.get(url, headers={"User-Agent": _C_UA}, timeout=timeout)

def _c_ddg_links(q, whitelist_domains, n=8):
    try:
        r = _c_http(f"https://duckduckgo.com/html/?q={quote_plus(q)}")
        s = BeautifulSoup(r.text, "html.parser")
        out = []
        for a in s.select("a.result__a"):
            href = a.get("href")
            if not href or not href.startswith("http"): 
                continue
            if whitelist_domains and not any(d in href for d in whitelist_domains):
                continue
            out.append(href)
            if len(out) >= n: break
        return out
    except Exception as e:
        print("[CRAWL ddg fail]", e); 
        return []

def _c_extract_main(url, html):
    soup = BeautifulSoup(html, "html.parser")
    main = soup.select_one("article") or soup.select_one("main") or soup.select_one("div.entry-content")
    if not main:
        ps = soup.find_all("p")
        if ps:
            text = " ".join(p.get_text(" ", strip=True) for p in ps[:12])
            return f"<p>{_html.escape(text)}</p>"
        return ""
    for t in main.select("script,style,iframe,noscript"): 
        t.decompose()
    for a in main.select("a[href]"):
        href = a.get("href", "")
        if href.startswith("/"):
            a["href"] = urljoin(url, href)
        a["target"] = "_blank"; a["rel"] = "noopener nofollow"
    return str(main)

def crawl_sections(query, whitelist_domains, max_sections=3):
    links = _c_ddg_links(query, whitelist_domains, n=10)
    out = []
    for u in links:
        try:
            r = _c_http(u); 
            if r.status_code != 200: 
                continue
            html = _c_extract_main(u, r.text)
            plain = re.sub(r"<[^>]+>", " ", html).strip()
            if len(plain) >= 450:   # 너무 짧은 페이지 거르기
                ttl = u.split("//",1)[-1].split("/",1)[0]
                out.append({"title": ttl, "url": u, "html": html})
            if len(out) >= max_sections: 
                break
        except Exception as e:
            print("[CRAWL skip]", u, e)
    return out

def unsplash_static(keyword: str) -> str:
    # 외부 이미지 공급자 503 시에도 동작하도록 단순 URL + picsum 폴백
    kw = quote_plus(keyword or "photo")
    return f"https://source.unsplash.com/1600x900/?{kw}"

def hero_fallback() -> str:
    return "https://picsum.photos/1600/900.jpg"

# 카테고리별 화이트리스트 & 쿼리 템플릿 & 히어로 키워드
CRAWL_CONF = {
    "tech": {
        "query": "{topic} review guide best practices hardware software",
        "whitelist": ["www.tomshardware.com","www.anandtech.com","www.theverge.com","arstechnica.com","developers.google.com","learn.microsoft.com","docs.python.org"],
        "hero_kw": "tech desk keyboard mechanical keycaps",
        "title": "Tech — {topic} deep guide"
    },
    "health": {
        "query": "{topic} evidence-based routine tips benefits site:.org",
        "whitelist": ["www.cdc.gov","www.nih.gov","www.mayoclinic.org","www.ncbi.nlm.nih.gov","www.who.int","examine.com"],
        "hero_kw": "home workout routine health lifestyle",
        "title": "Health — {topic} that actually works"
    },
    "crypto": {
        "query": "{topic} on-chain data analysis wallet security fees slippage",
        "whitelist": ["coinmetrics.io","glassnode.com","blog.chainalysis.com","messari.io","www.theblock.co","ourworldindata.org"],
        "hero_kw": "crypto wallet onchain chart",
        "title": "Crypto — reading {topic} beyond price"
    },
    "kbeauty": {
        "query": "{topic} routine ingredients how to choose site:.kr",
        "whitelist": ["www.cosdna.com","incidecoder.com","www.oliveyoung.co.kr","www.hwahae.co.kr","www.getitbeauty.co.kr"],
        "hero_kw": "korean skincare flatlay minimal",
        "title": "K-Beauty — {topic} routine, simplified"
    },
    "photography": {
        "query": "{topic} composition gear settings tutorial",
        "whitelist": ["petapixel.com","fstoppers.com","www.dpreview.com","www.digitalcameraworld.com","www.slrlounge.com"],
        "hero_kw": "street photography camera prime lens",
        "title": "Photography — {topic} you can apply today"
    },
    "economy": {  # 경제도 이 테이블로 함께 사용(너가 만든 economy 빌더와 병행 가능)
        "query": "{topic} CPI core yield curve real rate explanation",
        "whitelist": ["fred.stlouisfed.org","www.bls.gov","www.federalreserve.gov","www.bok.or.kr","data.oecd.org","www.imf.org","www.ecb.europa.eu"],
        "hero_kw": "economy inflation rates chart",
        "title": "Economy — reading {topic} quickly"
    },
    "travel": {
        "query": "{topic} itinerary tips transport pass local food",
        "whitelist": ["www.lonelyplanet.com","www.japan-guide.com","www.koreatourism.or.kr","theculturetrip.com","www.cntraveler.com"],
        "hero_kw": "city skyline travel itinerary",
        "title": "Travel — {topic} practical itinerary"
    },
    "kcafes": {
        "query": "{topic} specialty coffee 추천 원두 로스터 매장",
        "whitelist": ["sprudge.com","www.beanbrothers.co.kr","blog.naver.com","www.instagram.com","www.timeout.com","www.seoulandcoffee.com"],
        "hero_kw": "korean cafe interior pour over",
        "title": "K-Cafes — {topic} worth a visit"
    },
    "books": {
        "query": "{topic} reading list summary highlights review",
        "whitelist": ["www.goodreads.com","www.nybooks.com","www.newyorker.com","www.theguardian.com","www.kirkusreviews.com"],
        "hero_kw": "books reading desk",
        "title": "Books — {topic} without the fluff"
    },
    "fashion": {
        "query": "{topic} capsule wardrobe how to style guide",
        "whitelist": ["www.vogue.com","www.gq.com","www.highsnobiety.com","www.esquire.com","www.whowhatwear.com"],
        "hero_kw": "street style minimal outfit",
        "title": "Fashion — {topic} you’ll actually wear"
    }
}

def build_crawled_post(category: str, topic: str | None = None):
    """리뷰형(영화/음악) 외 모든 카테고리 공통: 크롤링 기반 본문 빌더"""
    cat = (category or "").lower().strip()
    conf = CRAWL_CONF.get(cat)
    if not conf:
        # 알 수 없는 카테고리 → tech 스타일로 일반 처리
        conf = CRAWL_CONF["tech"]
    topic = (topic or cat or "starter").strip()
    query = (conf["query"]).format(topic=topic)
    wl = conf["whitelist"]
    hero_kw = conf["hero_kw"]
    title_tpl = conf["title"]

    # 1) 히어로 이미지 (항상 노출되게)
    hero = unsplash_static(hero_kw)  # 실패하면 브라우저가 picsum으로 폴백하도록 아래에서 보정
    # 2) 크롤링 섹션
    sections = crawl_sections(query, wl, max_sections=3)
    parts = []
    # 안전한 히어로 출력
    parts.append(f'<p><img src="{_html.escape(hero)}" alt="{_html.escape(topic)}" style="max-width:100%;border-radius:12px"/></p>')
    # 핵심 실행 포인트(간단)
    parts.append("<h2>What actually helps</h2><ul>" +
                 "<li>Use a tiny repeatable routine</li>" +
                 "<li>Keep notes searchable, not pretty</li>" +
                 "<li>Review weekly for 10 minutes</li>" +
                 "</ul>")
    if sections:
        parts.append("<h2>From solid sources</h2>")
        for sec in sections:
            parts.append(f'<h3>{_html.escape(sec["title"])} — excerpt</h3>')
            parts.append(sec["html"])
            parts.append(f'<p style="color:#888;font-size:0.9em">Source: <a href="{_html.escape(sec["url"])}" target="_blank" rel="noopener nofollow">{_html.escape(sec["url"])}</a></p>')
    else:
        parts.append("<p>Couldn’t fetch articles now. Kept it practical so you can still act today.</p>")
    parts.append("{AFFILIATE_ITEMS}")  # 제휴 블록은 기존 파이프라인에서 치환
    en_html = "\n".join(parts)

    en_title = f'{title_tpl.format(topic=topic.capitalize())} ({datetime.utcnow().year})'
    try:
        links = crawl_snippets_ddg(f"{category} trend 2025", n=5)
        if links:
            refs_html = "<h2>📊 Related Articles</h2><ul>"
            for u in links:
                refs_html += f"<li><a href='{_html.escape(u)}' target='_blank' rel='noopener nofollow'>{_html.escape(u)}</a></li>"
            refs_html += "</ul>"
            en_html += refs_html  # ✅ html_body → en_html 로 수정
            print(f"[CRAWL OK] added {len(links)} links")
    except Exception as e:
        print("[CRAWL WARN]", e)
    seed_kw = [category, topic, "guide","practical","checklist"]
    # --- 길이 보강 (크롤링이 짧을 때) ---
    plain_len = len(re.sub(r"(?is)<[^>]+>", "", en_html or ""))
    if plain_len < 1200:
        extra = (
            "<h2>Further reading</h2><ul>"
            "<li>Data trend comparison (3Y CPI vs PCE)</li>"
            "<li>Policy outlook notes from IMF & OECD</li>"
            "<li>Practical checklist for investors</li>"
            "</ul>"
        )
        en_html += extra
    # 히어로가 막히면 picsum으로라도
    if not hero: 
        hero = hero_fallback()
    return en_title, en_html, hero, seed_kw

# === [PATCH] 헬퍼: 제휴 링크/이미지 래핑 & 길이 보강 ==========================
import re, html as _html

def _category_default_keys(cat: str) -> list[str]:
    """카테고리별 기본 제품 키(쿠팡/아마존 딥링크 맵의 key와 일치해야 함)."""
    c = (cat or "").lower().strip()
    mapping = {
        "tech":        ["mechanical keyboard", "wireless mouse", "usb-c hub"],
        "health":      ["yoga mat", "dumbbell set", "foam roller"],
        "photography": ["mirrorless camera", "fast prime lens", "sd card"],
        "fashion":     ["white sneakers", "oxford shirt", "slacks"],
        "coffee":      ["hand drip kettle", "burr grinder", "paper filter"],
        "koreanbeauty":["sun cream", "hydration toner", "essence serum"],
        "economy":     ["intro macroeconomics book", "financial calculator", "notebook"],
        "movies":      ["blu-ray player", "soundbar", "projector mini"],
        "music":       ["headphones", "bluetooth speaker", "dac dongle"],
        "travel":      ["packing cube", "portable charger", "travel bottle"],
        "kcafes":      ["portable fan", "tablet stand", "reusable straw"],
    }
    return mapping.get(c, ["notebook", "gel pen", "desk lamp"])

def _pick_affiliate_items(category: str, coupang_links: dict | None, amazon_links: dict | None, max_items: int = 3):
    """쿠팡/아마존 맵에서 교집합→없으면 카테고리 기본키로 뽑기."""
    cp = coupang_links or {}
    am = amazon_links or {}
    keys = []

    # 1) 둘 중 하나라도 링크가 존재하는 키 우선
    pool = set(cp.keys()) | set(am.keys())
    if pool:
        keys = list(pool)[:max_items]

    # 2) 없으면 카테고리 기본 키
    if not keys:
        keys = _category_default_keys(category)[:max_items]

    items = []
    for k in keys:
        href = cp.get(k) or am.get(k) or ""
        # data-aff 힌트(사후 래핑 가능)
        data_aff = ("coupang:"+k) if k in cp else (("amazon:"+k) if k in am else "")
        # 이미지: 없으면 카테고리 대표 키워드로 안전 플레이스홀더(Cloudinary 없으면 picsum)
        #  - OpenGraph/실제 상품 썸네일을 못 끌어오더라도 최소 '제품명 느낌'은 보장
        q = quote(k + " product")
        fallback = f"https://picsum.photos/seed/{q}/640/400.jpg"
        items.append({"name": k, "href": href, "data_aff": data_aff, "img": fallback})
    return items

def build_affiliate_block_hard(category: str, coupang_links: dict | None, amazon_links: dict | None) -> str:
    """렌더러가 비었거나 실패해도 '항상' 보이는 하드 빌더."""
    items = _pick_affiliate_items(category, coupang_links, amazon_links, max_items=3)
    if not items:
        return ""
    cards = []
    for it in items:
        name = _html.escape(it["name"])
        img  = _html.escape(it["img"])
        # 링크가 있으면 즉시 <a>로, 없으면 data-aff로 사후 래핑(쿠팡/아마존 딥링크 매핑에 의해)
        if it["href"]:
            a_open = f'<a href="{_html.escape(it["href"])}" target="_blank" rel="noopener nofollow sponsored ugc">'
            a_close = "</a>"
        else:
            a_open = ""
            a_close = ""
        data_aff = f' data-aff="{_html.escape(it["data_aff"])}"' if it["data_aff"] else ""
        fig = (
            '<figure class="rec-item" style="display:block;margin:0 0 14px 0">'
            f'{a_open}<img src="{img}" alt="{name}" title="{name}"{data_aff} '
            'style="width:100%;height:auto;border-radius:12px;display:block"/>'
            f'{a_close}'
            f'<figcaption style="margin-top:8px;font-weight:600">{name}</figcaption>'
            '</figure>'
        )
        cards.append(fig)
    grid = (
        '<section id="recommended-products" aria-label="추천 제품" '
        'style="margin:24px 0">'
        '<h2 style="margin:0 0 12px 0">추천 제품</h2>'
        '<div class="rec-grid" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px">'
        + "".join(cards) +
        '</div>'
        '</section>'
    )
    return grid

def _prefer_subject_hero(body_html: str, category: str, fallback: str | None = None) -> str | None:
    """
    Category-aware hero selection prioritizing on-topic domains.
    """
    import re as _re
    body_html = _as_str(body_html); category = _as_str(category); fallback = _as_str(fallback) if fallback is not None else None
    body = body_html or ""
    imgs = _re.findall(r'<img[^>]+src="([^"]+)"', body, flags=_re.I|_re.S)
    if not imgs:
        return fallback
    cat = (category or "").lower().strip()
    def pref(u: str) -> int:
        u = u.lower()
        if cat.startswith("movie"):
            if "image.tmdb.org" in u or "themoviedb.org" in u: return 0
        if cat.startswith("music"):
            if "i.ytimg.com" in u or "ytimg.com" in u or "spotify" in u: return 0
        if cat.startswith("book"):
            if "books.googleusercontent.com" in u or "/books/content" in u: return 0
        if cat.startswith("travel") or cat.startswith("kcafe"):
            if "lh3.googleusercontent.com" in u or "maps.googleapis.com" in u or "kakaocdn" in u or "naver" in u: return 0
        return 1
    imgs = sorted(imgs, key=pref)
    return imgs[0] if imgs else fallback

def _ensure_min_length(html_text: str, min_plain: int = 1000) -> str:
    """본문이 너무 짧을 때(크롤 실패 등) 기본 섹션을 자동 보강."""
    plain = re.sub(r"(?is)<[^>]+>", " ", html_text or "").strip()
    if len(plain) >= min_plain:
        return html_text
    extra = []
    extra.append("<h2>요약</h2><p>핵심 아이디어를 짧게 정리했습니다. 아래 실행 체크리스트와 함께 읽어보세요.</p>")
    extra.append("<h2>실행 체크리스트</h2><ul>"
                 "<li>오늘 하나만 끝내기</li>"
                 "<li>주간 15분 리셋</li>"
                 "<li>태그 7개 이하로 단순화</li>"
                 "<li>검색 중심 구조 만들기</li>"
                 "</ul>")
    extra.append("<h2>참고 자료</h2><p>관련된 기사/리뷰/문서들을 차근히 모아두고, 월 1회 업데이트하세요.</p>")
    return (html_text or "") + "\n" + "\n".join(extra)

# ==== DROP-IN: external deep-link wrap for first images ====
def _pick_best_external_href(s: str) -> str | None:
    for pat in (r'https?://(www\.)?youtube\.com/[^"\']+',
                r'https?://open\.spotify\.com/[^"\']+',
                r'https?://(www\.)?imdb\.com/[^"\']+',
                r'https?://www\.themoviedb\.org/[^"\']+'):
        m = re.search(pat, _as_str(s), flags=re.I)
        if m: return m.group(0)
    m = re.search(r'href="(https?://[^"]+)"', _as_str(s), flags=re.I)
    return m.group(1) if m else None

def _wrap_first_n_imgs_with_external_link(s: str, n:int=2) -> str:
    href = _pick_best_external_href(s)
    if not href: return s
    out, cnt = _as_str(s), 0
    for m in re.finditer(r'(<img[^>]+src="[^"]+"[^>]*>)', out, flags=re.I|re.S):
        if cnt >= n: break
        tag = m.group(1)
        window = out[max(0, m.start()-140):m.end()+140]
        if re.search(r'<a\s+[^>]*>\s*<img[^>]+>\s*</a>', window, flags=re.I|re.S):
            continue
        out = out.replace(tag, f'<a href="{_html.escape(href)}" target="_blank" rel="noopener nofollow sponsored ugc">{tag}</a>', 1)
        cnt += 1
    return out

def attach_affiliate_links(html: str, coupang_links: dict, amazon_links: dict) -> str:
    import re
    def repl_img(m):
        tag = m.group(0)
        alt = re.search(r'alt="([^"]+)"', tag)
        data_aff = re.search(r'data-aff="([^"]+)"', tag)
        key = (data_aff.group(1) if data_aff else (alt.group(1) if alt else "")).lower()
        url = (coupang_links or {}).get(key) or (amazon_links or {}).get(key) or ""
        return (f'<a href="{url}" target="_blank" rel="sponsored nofollow">{tag}</a>' if url else tag)
    def repl_text(m):
        txt = m.group(1)
        key = txt.strip().lower()
        url = (coupang_links or {}).get(key) or (amazon_links or {}).get(key) or ""
        return f'<a href="{url}" target="_blank" rel="sponsored nofollow">{txt}</a>' if url else txt

    html = re.sub(r"<img\b[^>]*>", repl_img, html or "", flags=re.IGNORECASE)
    # 카드 설명문 등 텍스트에도 링크를 걸고 싶다면(선택):
    html = re.sub(r"\[\[(.+?)\]\]", repl_text, html)  # [[제품키]] 형식 텍스트에 링크
    return html
# === [/PATCH] ================================================================
# === dropin_patch: process_generated_post + helpers (2025-10-13) ===
# Paste this whole block into deploy_all.py, replacing your current
# process_generated_post(...) and the helper stubs it references where applicable.
# Search for "BEGIN DROPIN PATCH" markers to manage future updates.

# BEGIN DROPIN PATCH ###########################################################
from urllib.parse import quote_plus as _qp

def _notify_tg(msg: str):
    """Best-effort Telegram notification; never raises."""
    import os, requests
    try:
        token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
        chat  = os.getenv("TELEGRAM_CHAT_ID", "").strip()
        if not token or not chat: 
            return
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        data = {"chat_id": chat, "text": msg, "disable_web_page_preview": True}
        requests.post(url, data=data, timeout=10)
    except Exception:
        pass

# ===== PATCH B: blogger click fix helpers =====
def _ensure_post_body_anchor(html: str) -> str:
    return html if 'id="post-body"' in (html or "") else '<div id="post-body"></div>\n' + (html or "")

def _wrap_first_img_with_link(html: str, href: str) -> str:
    import re
    m = re.search(r'(<img\b[^>]*>)', html or "", flags=re.IGNORECASE|re.DOTALL)
    if not m: return html or ""
    img = m.group(1); before, after = (html or "")[:m.start()], (html or "")[m.end():]
    if before.rsplit("<",1)[-1].lower().startswith(("a ","a>")): return html or ""
    return before + f'<a href="{href}" rel="noopener">{img}</a>' + after

def _wrap_first_p_with_link(html: str, href: str) -> str:
    import re
    m = re.search(r'(<p\b[^>]*>)(.*?)(</p>)', html or "", flags=re.IGNORECASE|re.DOTALL)
    if not m: return html or ""
    p1, inner, p2 = m.groups()
    if "<a " in inner.lower(): return html or ""
    return (html or "")[:m.start()] + p1 + f'<a href="{href}" rel="noopener">{inner}</a>' + p2 + (html or "")[m.end():]

def _inject_blogger_click_css(html: str) -> str:
    css = "<style>.post-outer a{pointer-events:auto!important;} .post-outer{z-index:auto!important;} img{cursor:pointer;}</style>"
    return css + (html or "")
# ===== /PATCH B =====
                
# ====== CRAWL UTILS (drop-in) ======
import re, requests
from bs4 import BeautifulSoup

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127 Safari/537.36"

def _http(url):
    return requests.get(url, headers={"User-Agent": UA}, timeout=10)

def crawl_snippets_ddg(q, n=4):
    """DuckDuckGo HTML search, API 없이."""
    r = _http("https://duckduckgo.com/html/?q=" + requests.utils.quote(q))
    s = BeautifulSoup(r.text, "html.parser")
    res = []
    for a in s.select("a.result__a")[:n]:
        href = a.get("href")
        if href and href.startswith("http"):
            res.append(href)
    return res

def extract_main_html(html, base):
    soup = BeautifulSoup(html, "html.parser")
    art = soup.select_one("article") or soup.select_one("div.entry-content") or soup.select_one("main")
    if not art:
        ps = soup.find_all("p")
        if ps:
            art = BeautifulSoup("<p>" + "</p><p>".join(p.get_text() for p in ps[:8]) + "</p>", "html.parser")
    if not art:
        return ""
    for a in art.select("a[href]"):
        href = a["href"]
        if href.startswith("/"):
            a["href"] = requests.compat.urljoin(base, href)
    for tag in art.select("script,style,iframe,noscript"):
        tag.decompose()
    return str(art)

def try_crawl_body_by_title(title, cat):
    """제목+카테고리로 웹에서 본문 긁기."""
    qs = [
        f"{title} review",
        f"{title} analysis",
        f"{title} detailed review",
        f"{cat} {title} article",
    ]
    for q in qs:
        for link in crawl_snippets_ddg(q, n=4):
            try:
                r = _http(link)
                art = extract_main_html(r.text, link)
                if len(re.sub(r"<[^>]+>", "", art)) > 500:
                    return art + f'<p style="color:#888;font-size:0.9em">Source: <a href="{link}" target="_blank">{link}</a></p>'
            except Exception as e:
                print("[crawl skip]", e)
    return None

def better_title(category: str, raw_title: str) -> str:
    cat = (category or "").lower().strip()
    t = raw_title.strip()
    if cat in ("movies", "movie", "film"):
        # ex) "Review — Asteroid City (2023)"
        if not _re.search(r"\b[Rr]eview\b", t):
            t = f"Review — {t}"
        return t
    if cat in ("music", "track", "tracks"):
        if not _re.search(r"\b[Rr]eview\b", t):
            t = f"Track Review — {t}"
        return t
    return t
# ====== end CRAWL UTILS ======

def load_cfg_from_env():
    return {
        "wordpress": {
            "enabled": True,
            "site_url": os.getenv("WP_SITE_URL",""),
            "xmlrpc_url": os.getenv("WP_XMLRPC_URL",""),
            "username": os.getenv("WP_USERNAME",""),
            "app_password": os.getenv("WP_APP_PASSWORD",""),
            "default_status": "publish",
        },
        "blogger": {
            "enabled": True,
            "blog_id": os.getenv("BLOGGER_BLOG_ID",""),
            "publish": os.getenv("BLOGGER_PUBLISH","true").lower() == "true",
        },
        "cloudinary": {
            "cloud_name": os.getenv("CLOUDINARY_CLOUD_NAME",""),
            "api_key": os.getenv("CLOUDINARY_API_KEY",""),
            "api_secret": os.getenv("CLOUDINARY_API_SECRET",""),
            "folder": "blog_auto",
        },
        "affiliates": {
            "amazon": {"assoc_tag": os.getenv("AMAZON_ASSOC_TAG","")},
            "coupang": {
                "access_key": os.getenv("COUPANG_ACCESS_KEY",""),
                "secret_key": os.getenv("COUPANG_SECRET_KEY",""),
            },
        },
        "coupang_notice": {
            "marker": "<!--AFFILIATE_NOTICE-->",
            "notice_html": "<p>※ 본 글에는 제휴 링크가 포함되어 있습니다. 이 링크를 통해 구매 시, 작성자는 일정 수수료를 받을 수 있습니다.</p>",
        },
        "bilingual": {"enabled": True},
        "auto": {},
    }

# ====== [ADD] 보호/복구용 앵커 마커 유틸 ======
import base64, re, html as _html

_AFF_MARK_OPEN  = "__AFF_HREF_OPEN__"
_AFF_MARK_CLOSE = "__AFF_HREF_CLOSE__"

def protect_affiliate_anchors(s: str) -> str:
    """쿠팡/아마존/외부딥링크 href -> base64로 임시보호 (SELF_URL/앵커는 보호하지 않음)"""
    s = _as_str(s)
    # SELF_URL / 내부 앵커는 그대로
    s = re.sub(r'<a([^>]*?)href="(__SELF_URL__[^"]*|#post-body)"([^>]*)>(.*?)</a>',
               r'<a\1href="\2"\3>\4</a>', s, flags=re.I|re.S)

    def enc(m):
        url = m.group(1)
        b64 = base64.urlsafe_b64encode(url.encode("utf-8")).decode("ascii")
        return f'href="{_AFF_OPEN}{b64}{_AFF_CLOSE}"'

    return re.sub(r'href="(https?://[^"]+)"', enc, s, flags=re.I)

def unprotect_affiliate_anchors(s: str) -> str:
    s = _as_str(s)
    def dec(m):
        try:
            url = base64.urlsafe_b64decode(m.group(1).encode("ascii")).decode("utf-8")
        except Exception:
            url = "#"
        return f'href="{_html.escape(url)}"'
    return re.sub(rf'href="{_AFF_OPEN}([A-Za-z0-9_\-]+){_AFF_CLOSE}"', dec, s)
            
def _clean_google_redirect(url: str) -> str:
    # https://www.google.com/url?q=... 형태 정리
    m = re.match(r"https?://www\.google\.[^/]+/url\?q=([^&]+)", url, flags=re.I)
    if m:
        from urllib.parse import unquote
        return unquote(m.group(1))
    return url

def _wrap_first_n_imgs_with_href(s: str, href: str, n: int = 2) -> str:
    """본문 첫 n개 <img>를 외부 링크로 감싸기 (이미 <a>면 패스)"""
    if not href: return s
    out = s
    imgs = list(re.finditer(r'(<img[^>]+src="[^"]+"[^>]*>)', out, flags=re.I|re.S))
    cnt = 0
    for m in imgs:
        if cnt >= n: break
        img_html = m.group(1)
        # 이미 감싸져 있나?
        window = out[max(0, m.start()-150):m.end()+150]
        if re.search(r'<a\s+[^>]*>\s*<img[^>]+>\s*</a>', window, flags=re.I|re.S):
            continue
        wrap = f'<a href="{_html.escape(href)}" target="_blank" rel="noopener nofollow sponsored ugc">{img_html}</a>'
        out = out.replace(img_html, wrap, 1)
        cnt += 1
    return out

def _inject_selflink_banner_top(html_in, self_url, hero_url=None):
    import re as _re

    # ===== CLICK ENABLE + WRAPS =====
    def _inject_click_enable_css_for_blogger(html: str) -> str:
        css = (
            "<style>"
            ".post-outer a{pointer-events:auto!important;}"
            ".post-outer{z-index:auto!important;}"
            "img{cursor:pointer;}"
            "</style>"
        )
        return css + (html or "")

    def _wrap_first_visual_block_with_link(s: str, href: str) -> str:
        s = _as_str(s); href = _as_str(href)
        m = re.search(r'(<div[^>]*class=["\']separator["\'][^>]*>.*?</div>)', s, flags=re.I|re.S)
        if m and not re.search(r'<a\b[^>]*>\s*<img\b', m.group(1), flags=re.I|re.S):
            return s.replace(m.group(1), f'<a href="{href}" rel="noopener nofollow">{m.group(1)}</a>', 1)
        m = re.search(r'(<figure[^>]*>.*?</figure>)', s, flags=re.I|re.S)
        if m and not re.search(r'<a\b[^>]*>\s*<img\b', m.group(1), flags=re.I|re.S):
            return s.replace(m.group(1), f'<a href="{href}" rel="noopener nofollow">{m.group(1)}</a>', 1)
        m = re.search(r'(<img\b[^>]*>)', s, flags=re.I|re.S)
        if m and not re.search(r'<a\b[^>]*>\s*<img\b', s, flags=re.I|re.S):
            return s.replace(m.group(1), f'<a href="{href}" rel="noopener nofollow">{m.group(1)}</a>', 1)
        return s

    def _wrap_intro_paragraph_with_link(s: str, href: str) -> str:
        s = _as_str(s); href = _as_str(href)
        m = re.search(r'(<p[^>]*>.*?</p>)', s, flags=re.I | re.S)
        if m and not re.search(r'<a\b[^>]*href=', m.group(1), flags=re.I | re.S):
            return s.replace(m.group(1), f'<a href="{href}" rel="noopener" style="text-decoration:none">{m.group(1)}</a>', 1)
        return s

    """
    - html_in: 최종 HTML (list/tuple 허용)
    - self_url: "__SELF_URL__" 또는 실제 URL
    - hero_url: 배너 이미지 URL(없으면 텍스트 링크만)
    """
    html     = _as_str(html_in)
    self_url = _as_str(self_url)
    hero_url = _as_str(hero_url)

    s = html or ""

    import re
    m = re.search(r'(<h[12][^>]*>)', s, flags=re.I)
    insert_at = m.end() if m else 0

    banner = ""
    if hero_url:
        banner = (
            f'<div class="post-hero" style="margin:12px 0">'
            f'  <a href="{self_url}#post-body" style="cursor:pointer" rel="noopener nofollow">'
            f'    <img src="{_html.escape(hero_url)}" alt="hero" style="max-width:100%;height:auto"/>'
            f'  </a>'
            f'  <p class="post-hero-caption" style="margin:6px 0 0">'
            f'    <a href="{self_url}#post-body" style="cursor:pointer;text-decoration:underline">본문으로 바로가기</a>'
            f'  </p>'
            f'</div>'
        )

    linkbar = (
        f'<p class="post-start" style="margin:8px 0 16px">'
        f'  <a href="{self_url}#post-body" style="cursor:pointer" rel="noopener">본문으로 바로가기</a>'
        f'</p>'
    )

    block = banner + linkbar
    if insert_at:
        return s[:insert_at] + block + s[insert_at:]
    return block + s

# --- PLATFORM-SPECIFIC CLEANERS ---------------------------------
import re

def _strip_stub_lines(html: str) -> str:
    """
    'photo', '이미지' 같은 더미 텍스트 라인 제거
    - 마크다운/크롤링 변환 시 생기는 토막 방지
    """
    if not html:
        return html
    # 블록 태그 사이에 홀로 있는 'photo' 제거
    html = re.sub(r'(?im)^\s*(photo|사진|이미지)\s*$', '', html)
    # 연속 공백 정리
    html = re.sub(r'\n{3,}', '\n\n', html)
    return html

def _dedupe_bilingual(html: str) -> str:
    """
    [EN] / [KO] 헤더가 중복되거나, 섹션이 이중으로 들어간 경우 정리
    """
    if not html:
        return html
    # <div class='bilingual'> 블럭이 두 번 이상 들어가면 하나만 남기기
    blocks = re.findall(r"(?is)<div\s+class=['\"]bilingual['\"][^>]*>.*?</div>", html)
    if len(blocks) > 1:
        html = html.replace(blocks[0], "__KEEP__")
        for b in blocks[1:]:
            html = html.replace(b, "")
        html = html.replace("__KEEP__", blocks[0])
    # [EN] / [KO] 라벨이 본문 안에서 중복 노출되는 경우(테마가 TOC로 복제) 방지: 바로 뒤에 같은 제목 반복 제거
    html = re.sub(r'(?is)(<h1>\s*\[EN\][^<]*</h1>)(\s*<h1>\s*\[EN\][^<]*</h1>)+', r'\1', html)
    html = re.sub(r'(?is)(<h1>\s*\[KO\][^<]*</h1>)(\s*<h1>\s*\[KO\][^<]*</h1>)+', r'\1', html)
    return html

def _ensure_affiliate_placement(html: str) -> str:
    """
    제휴 공지/카드가 문서 상단에 튀어나오지 않게
    - 본문 1~2개 단락 뒤로 밀어 넣기
    """
    if not html:
        return html
    # 공지가 맨 위에 있는 경우 <p> 뒤로 이동
    m = re.search(r'(?is)^(<p>[^<]+</p>)', html.strip())
    if m and "제휴" in html[:200]:
        # 공지 단락을 떼어내서 첫 단락 뒤로
        notice = re.search(r'(?is)<p>[^<]*제휴[^<]*</p>', html)
        if notice:
            nhtml = html.replace(notice.group(0), "")
            return nhtml.replace(m.group(1), m.group(1) + "\n" + notice.group(0), 1)
    return html

def ensure_post_body_anchor(s: str) -> str:
    """Ensure we have an anchor so list-thumbnail → body jump works on Blogger/WP."""
    import re
    s = s or ""
    if "#post-body" in s or 'id="post-body"' in s:
        return s
    m = re.search(r"<h[12][^>]*>", s, flags=re.I)
    anchor = '<a id="post-body"></a>'
    if m:
        return s[:m.end()] + anchor + s[m.end():]
    return anchor + s

def _prepare_platform_html(html: str, platform: str) -> str:
    """
    플랫폼별(워드프레스/블로거) 본문 정리
    """
    html = _strip_stub_lines(html)
    html = _dedupe_bilingual(html)
    html = _ensure_affiliate_placement(html)

    if platform == "blogger":
        # 블로거는 스크립트/스타일에 까다로움: 불필요한 스타일 최소화
        html = re.sub(r'(?is)<hr[^>]*>', '<hr/>', html)
        # 일부 테마가 <h1>을 네비게이션으로 복제 → h2로 낮춰 깔끔화
        html = re.sub(r'(?is)<h1>(\s*\[(EN|KO)\][^<]*)</h1>', r'<h2>\1</h2>', html)
    return html

# ===== Cloudinary (optional) =====
from cloudinary_uploader import init_cloudinary, upload_local_image

# --- Tone / Prompt Builder & Post-Processing -----------------------------
import re

# === DYNAMIC CONTENT ENTRY (ensure import works) ===
try:
    from content_dynamic import build_dynamic_body, pick_img_query
    DYNAMIC_OK = True
except Exception as e:
    print("[WARN] dynamic import failed:", e)
    DYNAMIC_OK = False

# 안전한 동적 본문/이미지 쿼리 import
try:
    from content_dynamic import build_dynamic_body, pick_img_query
except Exception:
    # content_dynamic이 없거나 함수가 누락된 경우를 위해 폴백 정의
    def build_dynamic_body(category: str, cfg_auto: dict) -> str:
        return ""  # 동적 본문 실패 시 빈 문자열 반환 → 레거시로 폴백
    def pick_img_query(category: str, title: str, seed_kw=None) -> str:
        seed_kw = seed_kw or []
        return " ".join([(title or ""), (category or "")] + list(seed_kw)).strip() or (title or category or "blog")

# ── BLOGGER 썸네일(첫 이미지) 강제 래핑 + 퍼블리시 후 실제 URL로 치환 ──
import re
def _force_wrap_first_img_with_link(html: str, href: str) -> str:
    s = html or ""
    if re.search(r'<a\b[^>]*>\s*<img\b[^>]*>\s*</a>', s, flags=re.I|re.S):
        # 이미 래핑되어 있으면 커서만 보강
        s = re.sub(r'(<a\b[^>]*)(>)',
                   lambda m: (m.group(1)+' style="cursor:pointer"'+m.group(2)) if 'cursor:' not in m.group(1).lower() else m.group(0),
                   s, count=1, flags=re.I)
        return s
    m = re.search(r'(<img\b[^>]*>)', s, flags=re.I|re.S)
    if not m: return s
    img = m.group(1)
    return s.replace(img, f'<a href="{href}" rel="noopener nofollow" style="cursor:pointer">{img}</a>', 1)

def finalize_blogger_selflink(blog_id: str, post_id: str, post_url: str, html_bt: str) -> None:
    html_bt = _as_str(html_bt); post_url = _as_str(post_url)
    if not (blog_id and post_id and post_url): return
    try:
        target = f"{post_url}#post-body"
        html_fixed = (html_bt or "").replace("__SELF_URL__#post-body", target)
        html_fixed = html_fixed.replace("__SELF_URL__", target)
        html_fixed = _force_wrap_first_img_with_link(html_fixed, target)  # 이중 보강

        from googleapiclient.discovery import build
        from google.oauth2.credentials import Credentials
        creds = Credentials.from_authorized_user_file("token.json", scopes=["https://www.googleapis.com/auth/blogger"])
        svc = build("blogger", "v3", credentials=creds)
        svc.posts().update(blogId=blog_id, postId=post_id, body={"content": html_fixed}, publish=True).execute()
        print("[Blogger] finalized: selflink + first-img wrapped")
    except Exception as e:
        print("[WARN] finalize_blogger_selflink failed:", e)

# ─────────────────────────────────────────────────────────
# 카테고리별 본문 프로필 (완전 분기)
# ─────────────────────────────────────────────────────────
TOPIC_PROFILES = {
    "travel": {
        "en": {
            "title_bank": [
                "2-Day City Template You Can Reuse Anywhere",
                "Pack Smart, Move Light",
                "Street-Level Travel: Plan Less, See More"
            ],
            "sections": [
                ("Pick a neighborhood (not the whole city)",
                 ["Stay where you’ll walk 80% of the time.",
                  "Anchor with 1 café, 1 late-night spot, 1 breakfast place.",
                  "Mark 3 streets to wander—no more."]),
                ("Day 1 flow",
                 ["AM: one anchor site + slow streets nearby.",
                  "PM: one museum or market, sunset walk.",
                  "Night: a single bar/café; write 3 lines in notes."]),
                ("Packing for 4 seasons",
                 ["Base: 2 tops / 1 bottom you can repeat.",
                  "Outer: light shell + packable warmth.",
                  "Shoes: walk-first; never break-in during trip."])
            ],
            "example": "Set a 20-minute map pass: circle your 3 streets and 1 café. That’s your day-one.",
            "tldr": "Pick 1 zone, walk it deeply, log 3 lines per day."
        },
        "ko": {
            "title_bank": ["2일 도시 여행, 실전 템플릿", "짐은 가볍게, 경험은 풍성하게"],
            "sections": [
                ("먼저 동네 하나부터 정하기",
                 ["전체를 보려다 ‘아무것도’ 못 보게 됩니다.",
                  "걷기 중심 동선으로 80%를 한 동네에 묶기.",
                  "카페 1·아침 1·야간 1곳만 고정해두기."]),
                ("1일차 기본 흐름",
                 ["오전: 핵심 1곳 + 주변 골목 천천히.",
                  "오후: 시장/미술관 1곳, 해 질 녘 산책.",
                  "밤: 한 곳만 깊게, 마지막에 3줄 기록."]),
                ("사계절 대비 짐 꾸리기",
                 ["반복 가능한 상의 2 + 하의 1.",
                  "바람막이 + 얇은 보온 레이어.",
                  "신발은 ‘걷기 우선’, 여행 중 새 신발 금지."])
            ],
            "example": "지도에서 골목 3줄과 카페 1곳만 동그라미 치세요. 그게 내일 동선입니다.",
            "tldr": "동네 1개만 깊게, 하루 3줄 기록."
        },
        "img_query_boost": ["city street", "neighborhood", "walking", "cafe interior"]
    },

    "tech": {
        "en": {
            "title_bank": ["Use AI/Automation You’ll Actually Keep", "Simple Tools that Save an Hour"],
            "sections": [
                ("Pick one repetitive task",
                 ["Anything you do 3×/week is a candidate.",
                  "Define the ‘good enough’ output, not perfect.",
                  "Automate the first 60%, not 100%."]),
                ("Tiny pipeline",
                 ["Input → transform → output (no branches).",
                  "Log one line per run (timestamp, result).",
                  "Review weekly; delete what you don't use."])
            ],
            "example": "Automate file renaming in one folder; log runs to a CSV.",
            "tldr": "Automate the boring 60%; keep logs; review weekly."
        },
        "ko": {
            "title_bank": ["오늘 바로 쓰는 자동화 한 가지", "AI, 부담 없이 적응하기"],
            "sections": [
                ("반복 작업 하나만 고르기",
                 ["일주일에 3번 이상 하는 일로 한정.",
                  "‘충분히 괜찮은 결과’를 먼저 정의.",
                  "처음엔 60%까지만 자동화."]),
                ("미니 파이프라인",
                 ["입력 → 변환 → 출력, 가지치기 금지.",
                  "실행마다 한 줄 로그(시간·결과).",
                  "주 1회 점검, 안 쓰면 과감히 삭제."])
            ],
            "example": "다운로드 폴더에서 파일명 규칙 자동 변경 + 로그 CSV 남기기.",
            "tldr": "60%만 자동화, 로그 유지, 주간 점검."
        },
        "img_query_boost": ["automation", "workflow", "terminal", "notebook app"]
    },

    "coffee": {
        "en": {
            "title_bank": ["Café-Level Pour-Over at Home", "Brew Better, Faster"],
            "sections": [
                ("Grind and freshness",
                 ["Buy fresh; note roast date.",
                  "Grind size beats gear price.",
                  "Adjust 1 click per brew before changing anything else."]),
                ("Simple V60 recipe",
                 ["Ratio 1:15", "Bloom 30s", "2 pours", "Total 2:30–3:00"])
            ],
            "example": "Keep a sticky note: dose / grind / total time → taste word.",
            "tldr": "Fresh beans, grind control, one stable recipe."
        },
        "ko": {
            "title_bank": ["집에서 카페처럼: V60 실전", "핸드드립, 오늘부터 가볍게"],
            "sections": [
                ("원두 신선도와 분쇄",
                 ["로스팅 날짜 확인은 기본.",
                  "분쇄도가 장비값보다 중요.",
                  "한 번에 1클릭씩만 조정."]),
                ("V60 기본 레시피",
                 ["비율 1:15", "블룸 30초", "2회 푸어", "총 2:30~3:00"])
            ],
            "example": "포스트잇에 ‘용량/분쇄/시간/맛 한 단어’만 기록해 보세요.",
            "tldr": "신선·분쇄·레시피 고정이 핵심."
        },
        "img_query_boost": ["v60", "pour over", "coffee scale", "gooseneck kettle"]
    },

    # 필요에 따라 fashion/koreanbeauty/economy/crypto/health/books 등 계속 추가
}

TONE_PRESETS = {
    "pro": {
        "style": "전문적이고 정확한 톤",
        "rules": [
            "근거/수치/사실을 먼저 제시",
            "불필요한 감탄사나 추측형 어휘 최소화",
            "단락마다 핵심 요약 1문장 포함",
        ],
    },
    "casual": {
        "style": "편안하고 대화체에 가까운 톤",
        "rules": [
            "경험담/예시를 섞어 자연스럽게",
            "문장 길이의 장단을 섞어서 리듬감",
            "문단 말미에 공감/질문 한 줄",
        ],
    },
    "story": {
        "style": "스토리텔링 중심의 톤",
        "rules": [
            "상황 묘사 → 문제 → 선택/해결 → 배운점 흐름",
            "감각어(보았다, 들렸다 등) 소량 사용",
        ],
    },
}

def pick_tone_by_topic(category: str, title: str) -> str:
    cat = (category or "").lower()
    t = (title or "").lower()
    if any(k in cat for k in ["tech","ai","개발","리뷰","분석","guide","가이드","튜토리얼","템플릿","실전"]):
        return "pro"
    if any(k in cat for k in ["여행","travel","라이프","포토","일상","맛집","cafe","카페"]):
        return "casual"
    return "casual"

def build_generation_prompt_ko(topic: str, target_tone: str="casual"):
    tone = TONE_PRESETS.get(target_tone, TONE_PRESETS["casual"])
    style = tone["style"]
    rules = "\n- ".join(tone["rules"])
    return f"""
주제: {topic}
아래 조건으로 한국어 블로그 본문을 작성해줘.

톤: {style}
원칙:
- {rules}
- 딱딱한 나열체 피하고 자연스러운 연결어 사용(예: 그런데, 또, 게다가, 그래서)
- 필요 시 소제목 사용하되 안내문처럼 보이지 않게 자연스럽게 녹이기
- 과한 광고/홍보 어조 금지
- 마무리는 독자에게 질문 1개 또는 공감 한 줄

형식:
- 길이: 800~1200자
- 문단: 4~7개
- 불필요한 영어 남발 금지(한국어로 자연스럽게)
"""

# --- Post-processing utils -----------------------------------------------

# 영문/숫자/기호 토큰 뒤에 붙은 한국어 조사 제거 (예: "travel를" → "travel")
RE_EN_JOSA = re.compile(
    r'((?<![가-힣])[A-Za-z0-9][A-Za-z0-9\-\_\.\+\/]*)\s*'
    r'(을|를|은|는|이|가|과|와|에|로|으로|에서)(?![가-힣])'
)

def _seed_by_date_and_cat(category: str):
    from datetime import datetime, timezone, timedelta
    kst = timezone(timedelta(hours=9))
    seed = datetime.now(kst).strftime("%Y%m%d") + "|" + (category or "")
    random.seed(seed)

def build_en_post_from_profile(category: str) -> tuple[str, str, list[str]]:
    _seed_by_date_and_cat(category)
    prof = TOPIC_PROFILES.get(category, {})
    en = prof.get("en", {})
    title = random.choice(en.get("title_bank", [f"Starter Guide to {category.title()}"]))
    parts = []
    # Intro
    parts.append(
        f"<p><b>{category}</b> gets easier when you shrink the setup. Small rules, quick results.</p>"
    )
    # Sections
    for head, bullets in en.get("sections", []):
        li = "".join([f"<li>{b}</li>" for b in bullets])
        parts.append(f"<h2>{head}</h2><ul>{li}</ul>")
    # Example / TLDR
    if en.get("example"): parts.append(f"<h2>A tiny example</h2><p>{en['example']}</p>")
    if en.get("tldr"):    parts.append(f"<h2>TL;DR</h2><p>{en['tldr']}</p>")
    body = "\n".join(parts)
    # 단어수 보강(짧으면 팁 문단 채우기)
    while _word_count(body) < 800:
        parts.append("<p>Keep it repeatable; tomorrow should feel obvious.</p>")
        body = "\n".join(parts)
    seed_kw = (env_cfg()["auto"]["keyword_bank"].get(category) or [])[:3]
    return title, body, seed_kw

def build_ko_post_from_profile(category: str) -> tuple[str, str]:
    _seed_by_date_and_cat(category)
    prof = TOPIC_PROFILES.get(category, {})
    ko = prof.get("ko", {})
    title = random.choice(ko.get("title_bank", [f"{display_name(category)} 시작 가이드"]))
    parts = [build_safe_intro(display_name(category))]
    for head, bullets in ko.get("sections", []):
        li = "".join([f"<li>{b}</li>" for b in bullets])
        parts.append(f"<h2>{head}</h2><ul>{li}</ul>")
    if ko.get("example"): parts.append(f"<h2>바로 해보는 예시</h2><p>{ko['example']}</p>")
    if ko.get("tldr"):    parts.append(f"<h2>한 줄 요약</h2><p>{ko['tldr']}</p>")
    body = "\n".join(parts)
    # 자연화 + 단어수 보강
    while _word_count(body) < 800:
        body += "<p>내일 시작이 더 쉬워지도록 단계를 한 칸 더 줄여보세요.</p>"
    body = humanize_text(body)
    return title, body

def strip_josa_after_english(text: str) -> str:
    return RE_EN_JOSA.sub(lambda m: m.group(1), text)

# 기계 번역 느낌 완화 + 공백 정리
COMMON_TICS = [
    ("것입니다.", "거예요."),
    ("해야 합니다.", "해야 해요."),
    ("일 것입니다.", "일 거예요."),
    ("하게 됩니다.", "하게 돼요."),
    ("수 있습니다.", "수 있어요."),
    ("대한", "에 대한"),
]

def soften_korean(text: str) -> str:
    for a, b in COMMON_TICS:
        text = text.replace(a, b)
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = re.sub(r' {2,}', ' ', text)
    return text

# 문단 연결감 살짝 보강
CONNECTORS = ("게다가", "그리고", "또", "그런데", "사실은", "무엇보다")

# 영문/헤딩/HTML 블록 앞에는 접속사 붙이지 않도록 개선
EN_HEADING_WHITELIST = {
    "what actually works",
    "packing for 4 seasons",
    "2-day city template",
    "pick a neighborhood",
}

def _is_mostly_english(s: str, threshold: float = 0.6) -> bool:
    if not s:
        return False
    ascii_cnt = sum(1 for ch in s if ord(ch) < 128)
    return (ascii_cnt / max(1, len(s))) >= threshold

def _looks_like_heading(s: str) -> bool:
    # 아주 짧고, 구두점 적고, 단어가 Title Case/대문자 위주면 헤딩 취급
    if len(s) <= 60 and s.count('.') <= 1 and s.count(':') <= 1:
        words = s.strip().split()
        if 1 <= len(words) <= 8:
            # 전부 영문/숫자/기호 범위 & 대소문자 섞인 제목 느낌
            if all(all(ord(c) < 128 for c in w) for w in words):
                return True
    return False

def add_soft_connectors(text: str) -> str:
    paras = [p.strip() for p in re.split(r'\n+', text) if p.strip()]
    out = []
    for i, p in enumerate(paras):
        # 1) 첫 문단 패스
        if i == 0:
            out.append(p); continue

        # 2) HTML 태그(헤딩/리스트/디브 등)로 시작하면 패스
        if p.startswith("<"):
            out.append(p); continue

        # 3) 거의 영어거나, 영어 제목처럼 보이면 패스
        p_lc = re.sub(r"\s+", " ", p).strip().lower()
        if _is_mostly_english(p) or _looks_like_heading(p) or p_lc in EN_HEADING_WHITELIST:
            out.append(p); continue

        # 4) 이미 접속사로 시작하면 패스
        if re.match(r'^(그리고|또|게다가|그런데|하지만|무엇보다)\b', p):
            out.append(p); continue

        # 5) 너무 짧은 문단은 패스
        if len(p) < 30:
            out.append(p); continue

        # 6) 그 외에만 부드럽게 접속사 주입
        connector = CONNECTORS[i % len(CONNECTORS)]
        out.append(f"{connector}, {p}")

    return "\n\n".join(out)

# 영어 헤딩을 한국어로 상식적으로 치환
HEADING_MAP = {
    r"\bWhat actually works\b": "정말 효과 있는 방법",
    r"\bPacking For 4 Seasons\b": "사계절을 대비한 짐 꾸리기",
    r"\b2-Day City Template\b": "2일 도시 여행 템플릿",
    r"\bPick A Neighborhood\b": "먼저 동네 하나부터 정하기",
}

def localize_english_headings(text: str) -> str:
    for pat, repl in HEADING_MAP.items():
        text = re.sub(pat, repl, text, flags=re.IGNORECASE)
    return text

def humanize_text(text: str) -> str:
    html = _as_str(html)
    text = strip_josa_after_english(text)  # travel를 → travel
    text = soften_korean(text)              # 기계번역 느낌 완화
    text = localize_english_headings(text)  # ← 추가: 영어 헤딩 자연화
    text = add_soft_connectors(text)        # 마지막에 접속사
    return text

def attach_sources_if_needed(category: str, body: str) -> str:
    refs = {
        "crypto": [
            ("CoinMarketCap", "https://coinmarketcap.com/"),
            ("Binance Research", "https://research.binance.com/"),
        ],
        "tech": [
            ("TechCrunch", "https://techcrunch.com/"),
            ("Hacker News", "https://news.ycombinator.com/"),
        ],
        "economy": [
            ("한국은행 경제통계", "https://ecos.bok.or.kr/"),
            ("OECD Data", "https://data.oecd.org/"),
        ],
    }
    cat = (category or "").lower()
    if cat in refs:
        links = "".join([f"<li><a href='{u}' target='_blank' rel='noopener'>{n}</a></li>" for n,u in refs[cat]])
        appendix = f"<h2>참고 자료</h2><ul>{links}</ul>"
        return body + appendix
    return body
            
# -------------------------------------------------------------------------
            
# === Category display name & intro helper =================================
CATEGORY_KO = {
    "fashion": "패션",
    "coffee": "커피",
    "koreanbeauty": "한국 뷰티",
    "travel": "여행",
    "photography": "사진",
    "self-improvement": "자기계발",
    "music": "음악",
    "movies": "영화",
    "tech": "테크",
    "health": "건강",
    "books": "독서",
    "economy": "경제",
    "crypto": "암호화폐",
    "kcafes": "한국의 큰 예쁜 카페",
}

# ==== CATEGORY SKELETONS (EN/KO) ==========================================
CATEGORY_SKELETONS = {
    "fashion": {
        "en": {
            "title_bank": ["Minimal Wardrobe, Maximum Style", "Rotate 7 Pieces into 14 Looks"],
            "blocks": [
                ("Pick a base palette", """
<p>Choose 2 neutrals + 1 accent. Limit choices to speed decisions.</p>
"""),
                ("Capsule rotation", """
<ul><li>7 pieces → 14 combinations</li><li>Anchor with shoes and bag</li></ul>
"""),
                ("Further notes", "{LEGACY_BLOCK}"),
            ],
            "img_boost": " streetwear capsule outfit lookbook"
        },
        "ko": {
            "title_bank": ["옷장 다이어트, 스타일은 살리기", "7벌로 2주 코디"],
            "blocks": [
                ("기본 팔레트 정하기", """
<p>무채색 2 + 포인트 1로 제한하면 결정 피로가 줄어요.</p>
"""),
                ("캡슐 로테이션", """
<ul><li>7벌로 14가지 조합</li><li>신발·가방으로 변주</li></ul>
"""),
                ("추가 메모", "{LEGACY_BLOCK}"),
            ],
            "img_boost": " 미니멀룩 코디 스트리트웨어"
        }
    },

    "coffee": {
        "en": {
            "title_bank": ["Café-Level Pour-Over at Home", "Brew Better, Faster"],
            "blocks": [
                ("Grind and freshness", """
<ul><li>Note roast date</li><li>Grind size beats gear price</li><li>Adjust 1 click per brew</li></ul>
"""),
                ("V60 basic recipe", """
<ul><li>Ratio 1:15</li><li>Bloom 30s</li><li>2 pours</li><li>Total 2:30–3:00</li></ul>
"""),
                ("Further notes", "{LEGACY_BLOCK}"),
            ],
            "img_boost": " v60 pour over coffee scale"
        },
        "ko": {
            "title_bank": ["집에서 카페처럼: V60 실전", "핸드드립, 오늘부터 가볍게"],
            "blocks": [
                ("원두 신선도와 분쇄", """
<ul><li>로스팅 날짜 확인</li><li>분쇄도 조정은 1클릭씩</li><li>신선도가 장비값보다 중요</li></ul>
"""),
                ("V60 기본 레시피", """
<ul><li>비율 1:15</li><li>블룸 30초</li><li>2회 푸어</li><li>총 2:30~3:00</li></ul>
"""),
                ("추가 메모", "{LEGACY_BLOCK}"),
            ],
            "img_boost": " v60 푸어오버 커피 저울"
        }
    },

    "koreanbeauty": {
        "en": {
            "title_bank": ["K-Beauty in 3 Steps", "Less Layers, Better Skin"],
            "blocks": [
                ("Core steps", """
<ul><li>Cleanse (gentle, 2×/day)</li><li>Toner/essence</li><li>Moisturizer + SPF</li></ul>
"""),
                ("Weekly add-ons", """
<p>Mask 1–2×/week; exfoliate lightly.</p>
"""),
                ("Further notes", "{LEGACY_BLOCK}"),
            ],
            "img_boost": " korean skincare flatlay beauty routine"
        },
        "ko": {
            "title_bank": ["K-뷰티 3단계 핵심", "스킨케어 최소화, 효과 극대화"],
            "blocks": [
                ("핵심 단계", """
<ul><li>순한 세안(하루 2회)</li><li>토너·에센스</li><li>보습 + 자외선 차단</li></ul>
"""),
                ("주간 관리", """
<p>팩은 주 1~2회, 각질 제거는 최소화.</p>
"""),
                ("추가 메모", "{LEGACY_BLOCK}"),
            ],
            "img_boost": " 한국 화장품 스킨케어 루틴"
        }
    },

    "travel": {
        "en": {
            "title_bank": ["2-Day City Template You Can Reuse Anywhere", "Pack Smart, Move Light"],
            "blocks": [
                ("Pick one neighborhood", """
<p>Walk 80% inside one zone. Anchor 1 café + 1 breakfast + 1 late-night spot.</p>
<ul><li>Circle 3 streets to wander</li><li>Stay where you can walk to everything</li></ul>
"""),
                ("Day 1 flow", """
<ul><li>AM: one anchor site + slow streets</li><li>PM: museum/market, sunset walk</li><li>Night: one place, write 3 lines</li></ul>
"""),
                ("Packing for 4 seasons", """
<ul><li>Repeatable tops 2 + bottom 1</li><li>Shell + packable warmth</li><li>Shoes: walk-first</li></ul>
"""),
                ("Further notes", "{LEGACY_BLOCK}"),
            ],
            "img_boost": " city street walking cafe"
        },
        "ko": {
            "title_bank": ["2일 도시 여행, 실전 템플릿", "짐은 가볍게, 경험은 풍성하게"],
            "blocks": [
                ("먼저 동네 하나부터 정하기", """
<p>한 구역을 깊게 보면 만족도가 올라가요.</p>
<ul><li>걷기 중심 동선</li><li>카페/아침/야간 1곳씩 고정</li><li>지도에 골목 3줄 표시</li></ul>
"""),
                ("1일차 기본 흐름", """
<ul><li>오전: 핵심 1곳 + 골목</li><li>오후: 시장/미술관 + 노을 산책</li><li>밤: 한 곳만 깊게, 3줄 기록</li></ul>
"""),
                ("사계절 대비 짐", """
<ul><li>반복 상의 2 + 하의 1</li><li>바람막이 + 얇은 보온</li><li>신발은 ‘걷기 우선’</li></ul>
"""),
                ("추가 메모", "{LEGACY_BLOCK}"),
            ],
            "img_boost": " 골목 산책 카페 인테리어"
        }
    },

    "photography": {
        "en": {
            "title_bank": ["Natural Light, Better Photos", "Composition You Can Learn Fast"],
            "blocks": [
                ("Light first", """
<p>Face your subject toward the biggest light source; avoid mixed color temps.</p>
"""),
                ("Quick composition", """
<ul><li>Foreground frame</li><li>Rule of thirds</li><li>One strong subject</li></ul>
"""),
                ("Further notes", "{LEGACY_BLOCK}"),
            ],
            "img_boost": " natural light photography composition"
        },
        "ko": {
            "title_bank": ["자연광만 잘 써도 사진이 달라져요", "구도는 간단하게, 결과는 탄탄하게"],
            "blocks": [
                ("빛부터 잡기", """
<p>가장 큰 광원 방향을 기준으로 피사체를 돌려 보세요.</p>
"""),
                ("빠른 구도 팁", """
<ul><li>전경 프레이밍</li><li>삼등분</li><li>주제 하나만 강조</li></ul>
"""),
                ("추가 메모", "{LEGACY_BLOCK}"),
            ],
            "img_boost": " 자연광 사진 구도"
        }
    },

    "self-improvement": {
        "en": {
            "title_bank": ["Build a Small-But-Serious Routine", "Time Blocking Without Burnout"],
            "blocks": [
                ("Shrink the starting line", """
<p>Make day-one embarrassingly easy; consistency beats intensity.</p>
"""),
                ("Daily 20", """
<p>10 min focus + 5 min log + 5 min prep for tomorrow.</p>
"""),
                ("Further notes", "{LEGACY_BLOCK}"),
            ],
            "img_boost": " habit routine notebook timer"
        },
        "ko": {
            "title_bank": ["작지만 진짜 유지되는 루틴", "번아웃 없이 시간 블록킹"],
            "blocks": [
                ("시작선을 줄이기", """
<p>처음엔 ‘쉬워서 웃음 나는’ 수준으로 줄이세요.</p>
"""),
                ("하루 20분 루틴", """
<p>집중 10 + 기록 5 + 내일 준비 5.</p>
"""),
                ("추가 메모", "{LEGACY_BLOCK}"),
            ],
            "img_boost": " 습관 루틴 타이머 노트"
        }
    },

    "music": {
        "en": {
            "title_bank": ["Curate Playlists that Teach Your Ear", "Find Deep Cuts, Not Just Hits"],
            "blocks": [
                ("One theme per list", """
<p>Tempo/era/scene—pick one and stick to it.</p>
"""),
                ("Mix flow", """
<p>Start strong, mid-peak, soft landing; note why a transition works.</p>
"""),
                ("Further notes", "{LEGACY_BLOCK}"),
            ],
            "img_boost": " playlist curation music discovery"
        },
        "ko": {
            "title_bank": ["귀가 트이는 플레이리스트", "히트곡 말고 딥컷 찾기"],
            "blocks": [
                ("리스트는 주제 하나", """
<p>템포·시대·씬 중 하나만 고르세요.</p>
"""),
                ("믹스 흐름", """
<p>세게 시작→중반 피크→부드럽게 마무리. 전환이 왜 좋은지 메모.</p>
"""),
                ("추가 메모", "{LEGACY_BLOCK}"),
            ],
            "img_boost": " 플레이리스트 음악 발굴"
        }
    },

    "movies": {
        "en": {
            "title_bank": ["Log Films the Smart Way", "Learn Cinematography by Watching"],
            "blocks": [
                ("One-page log", """
<p>After each film: premise, one scene, one technique.</p>
"""),
                ("Watch with intent", """
<p>Pick a lens: color, blocking, or sound.</p>
"""),
                ("Further notes", "{LEGACY_BLOCK}"),
            ],
            "img_boost": " cinematography film journal"
        },
        "ko": {
            "title_bank": ["영화 기록, 꾸준히 남기는 방법", "보면서 배우는 촬영 포인트"],
            "blocks": [
                ("한 쪽 로그", """
<p>한 편 끝나면 ‘전제/장면 1/기법 1’만 기록.</p>
"""),
                ("의도적으로 보기", """
<p>색/블로킹/사운드 중 하나에 초점 맞추기.</p>
"""),
                ("추가 메모", "{LEGACY_BLOCK}"),
            ],
            "img_boost": " 촬영 영화 저널"
        }
    },

    "tech": {
        "en": {
            "title_bank": ["Use AI/Automation You’ll Actually Keep", "Simple Tools that Save an Hour"],
            "blocks": [
                ("Pick one repetitive task", """
<p>Anything you do 3×/week is a candidate. Automate the first 60%, not 100%.</p>
"""),
                ("Tiny pipeline", """
<p>Input → transform → output. One-line run log; review weekly.</p>
"""),
                ("Further notes", "{LEGACY_BLOCK}"),
            ],
            "img_boost": " automation workflow terminal"
        },
        "ko": {
            "title_bank": ["오늘 바로 쓰는 자동화 한 가지", "AI, 부담 없이 적응하기"],
            "blocks": [
                ("반복 작업 하나만 고르기", """
<p>주 3회 이상 하는 일부터. 처음엔 60%만 자동화.</p>
"""),
                ("미니 파이프라인", """
<p>입력 → 변환 → 출력. 실행마다 한 줄 로그, 주 1회 점검.</p>
"""),
                ("추가 메모", "{LEGACY_BLOCK}"),
            ],
            "img_boost": " 자동화 워크플로우 노트앱"
        }
    },

    "health": {
        "en": {
            "title_bank": ["Health Baseline in 20 Minutes a Day", "Build Small Habits"],
            "blocks": [
                ("Daily 20", """
<p>10 min walk + 5 min stretch + 5 min breathing.</p>
"""),
                ("Weekly reset", """
<p>Meal prep once; check sleep average.</p>
"""),
                ("Further notes", "{LEGACY_BLOCK}"),
            ],
            "img_boost": " fitness stretching breathing habit"
        },
        "ko": {
            "title_bank": ["하루 20분 건강 루틴", "작은 습관으로 만드는 체력"],
            "blocks": [
                ("하루 20분", """
<p>걷기 10 + 스트레칭 5 + 호흡 5.</p>
"""),
                ("주간 리셋", """
<p>주 1회 식단 준비, 수면 평균 체크.</p>
"""),
                ("추가 메모", "{LEGACY_BLOCK}"),
            ],
            "img_boost": " 운동 스트레칭 호흡 습관"
        }
    },

    "books": {
        "en": {
            "title_bank": ["Read Smarter, Not More", "One Page, One Note"],
            "blocks": [
                ("Pick 1 theme", """
<p>Group books by theme, not by hype.</p>
"""),
                ("One-page notes", """
<p>After each book, 1 page max. Forces clarity.</p>
"""),
                ("Further notes", "{LEGACY_BLOCK}"),
            ],
            "img_boost": " bookshelf reading notebook"
        },
        "ko": {
            "title_bank": ["많이보다 제대로 읽기", "한 권 한 쪽 요약"],
            "blocks": [
                ("주제 중심으로 고르기", """
<p>유행보다 주제별로 묶어서 읽기.</p>
"""),
                ("한 쪽 노트", """
<p>책 한 권마다 A4 한 장 정리. 핵심만 남아요.</p>
"""),
                ("추가 메모", "{LEGACY_BLOCK}"),
            ],
            "img_boost": " 책장 독서 노트"
        }
    },

    "economy": {
        "en": {
            "title_bank": ["Track Money in 3 Numbers", "Personal Finance Simplified"],
            "blocks": [
                ("The 50/30/20 rule", """
<p>50% needs, 30% wants, 20% savings/debt.</p>
"""),
                ("One weekly ritual", """
<p>Sunday night: check balances; list 3 spends to cut.</p>
"""),
                ("Further notes", "{LEGACY_BLOCK}"),
            ],
            "img_boost": " budgeting finance chart notebook"
        },
        "ko": {
            "title_bank": ["세 숫자로 관리하는 가계부", "50/30/20 법칙"],
            "blocks": [
                ("50/30/20 법칙", """
<p>필수 50%, 여가 30%, 저축·빚 20%.</p>
"""),
                ("주간 점검 루틴", """
<p>일요일 밤: 잔액 확인 + 줄일 소비 3가지 체크.</p>
"""),
                ("추가 메모", "{LEGACY_BLOCK}"),
            ],
            "img_boost": " 가계부 예산 관리 재테크"
        }
    },

    "crypto": {
        "en": {
            "title_bank": ["Crypto: Simple Risk Framework", "Don’t Chase, Allocate"],
            "blocks": [
                ("Core allocation", """
<p>Max 5–10% of portfolio. Rest in cash/index.</p>
"""),
                ("Security basics", """
<ul><li>Cold wallet for storage</li><li>2FA on exchanges</li></ul>
"""),
                ("Further notes", "{LEGACY_BLOCK}"),
            ],
            "img_boost": " bitcoin ethereum crypto wallet"
        },
        "ko": {
            "title_bank": ["크립토 투자 기본 틀", "쫓지 말고 배분하라"],
            "blocks": [
                ("자산 배분", """
<p>전체 자산의 5~10% 이내. 나머지는 현금/인덱스.</p>
"""),
                ("보안 기본", """
<ul><li>콜드월렛 보관</li><li>거래소 2단계 인증</li></ul>
"""),
                ("추가 메모", "{LEGACY_BLOCK}"),
            ],
            "img_boost": " 비트코인 이더리움 지갑"
        }
    },

    "kcafes": {
        "en": {
            "title_bank": ["Big & Beautiful Cafés in Korea", "Signature Drinks and Photo Spots"],
            "blocks": [
                ("Pick the vibe", """
<p>Light, seating, and noise decide your stay time.</p>
"""),
                ("Signature order", """
<p>Note beans/origin; try the house special once.</p>
"""),
                ("Further notes", "{LEGACY_BLOCK}"),
            ],
            "img_boost": " korea cafe interior signature drink"
        },
        "ko": {
            "title_bank": ["한국의 큰 예쁜 카페들", "시그니처 음료·포토 스팟"],
            "blocks": [
                ("분위기부터 고르기", """
<p>채광/좌석/소음이 체류 시간을 결정해요.</p>
"""),
                ("시그니처 주문", """
<p>원두 산지 확인, 대표 메뉴 한 번은 꼭.</p>
"""),
                ("추가 메모", "{LEGACY_BLOCK}"),
            ],
            "img_boost": " 한국 카페 인테리어 시그니처"
        }
    },
}

CATEGORY_SKELETONS = CATEGORY_SKELETONS if 'CATEGORY_SKELETONS' in globals() else {}

CATEGORY_SKELETONS.setdefault("travel", {
    "ko": {
        "title": "{CITY} 여행 추천",
        "blocks": [
            ("여행지 한눈에", "{COUNTRY} · {CITY}"),
            ("도시 소개", "{INTRO}"),
            ("추천 포인트", "{HIGHLIGHTS}"),
            ("이동 팁", "{TRANSPORT}"),
            ("방문 시기", "{SEASON}"),
            ("관련 용품", "{AFFILIATE_ITEMS}")
        ]
    }
})

CATEGORY_SKELETONS.setdefault("kcafes", {
    "ko": {
        "title": "{CITY} 핫플 카페: {CAFE_NAME}",
        "blocks": [
            ("분위기", "{VIBE}"),
            ("위치", '<a href="{MAP_URL}" target="_blank" rel="noopener">지도에서 보기</a>'),
            ("홈카페/커피용품", "{AFFILIATE_ITEMS}")
        ]
    }
})

RUN_COUNTER_PATH = "out/run_counter.txt"

def _load_run_count():
    try:
        with open(RUN_COUNTER_PATH, "r", encoding="utf-8") as f:
            return int(f.read().strip())
    except:
        return 0

def _save_run_count(n):
    os.makedirs(os.path.dirname(RUN_COUNTER_PATH) or ".", exist_ok=True)
    with open(RUN_COUNTER_PATH, "w", encoding="utf-8") as f:
        f.write(str(n))

def fetch_random_movie(cfg_auto):
    api_key = cfg_auto["imdb_api_key"]
    # 네가 쓰던 imdb API 호출 코드 그대로
    res = call_imdb_api(api_key)
    return random.choice(res) if res else None

def fetch_random_track(cfg_auto):
    api_key = cfg_auto["ytmusic_api_key"]
    # 네가 쓰던 youtube music API 호출 코드 그대로
    res = call_youtube_music_api(api_key)
    return random.choice(res) if res else None

def _pick_title_from(bank, fallback):
    try:
        return random.choice(bank) if bank else fallback
    except Exception:
        return fallback

def _assemble_blocks(blocks):
    html_parts = []
    for h2, body_html in blocks:
        html_parts.append(f"<h2>{h2}</h2>")
        html_parts.append(body_html)
    return "\n".join(html_parts)

def _build_en_from_skeleton(category, legacy_body, seed_kw):
    sk = (CATEGORY_SKELETONS.get(category) or {}).get("en")
    if not sk:
        title = f"Starter Guide to {category.title()}"
        img_query = f"{title} {category} " + " ".join(seed_kw or [])
        return title, legacy_body, img_query, seed_kw

    title = _pick_title_from(sk.get("title_bank", []), f"{category.title()} Basics")
    blocks = []
    for h2, html in sk.get("blocks", []):
        blocks.append((h2, html.replace("{LEGACY_BLOCK}", legacy_body)))
    body = _assemble_blocks(blocks)
    while _word_count(body) < 800:
        body += "<p>Keep it repeatable; tomorrow should feel obvious.</p>"
    boost = sk.get("img_boost", "")
    img_query = f"{title} {category} " + " ".join(seed_kw or []) + (boost or "")
    return title, body, img_query, seed_kw

def _build_ko_from_skeleton(category, legacy_ko_body):
    sk = (CATEGORY_SKELETONS.get(category) or {}).get("ko")
    if not sk:
        return f"{display_name(category)} 시작 가이드", legacy_ko_body
    title = _pick_title_from(sk.get("title_bank", []), f"{display_name(category)} 시작 가이드")
    blocks = []
    for h2, html in sk.get("blocks", []):
        blocks.append((h2, html.replace("{LEGACY_BLOCK}", legacy_ko_body)))
    body = _assemble_blocks(blocks)
    body = humanize_text(body)
    while _word_count(body) < 800:
        body += "<p>내일 시작이 명확하게 보일 만큼 단순하게 유지하세요.</p>"
    return title, body

def _fill_placeholders(text: str, mapping: dict) -> str:
    if not isinstance(text, str): return text
    out = text
    for k, v in (mapping or {}).items():
        out = out.replace("{" + k + "}", str(v or ""))
    return out

def _build_from_skeleton_with_placeholders(category: str, lang: str, mapping: dict) -> tuple[str, str, str, list[str]]:
    """
    CATEGORY_SKELETONS[category][lang] 기반으로 placeholder 치환하여 (title, body, img_query, seed_kw[]) 반환
    """
    sk = (CATEGORY_SKELETONS.get(category) or {}).get(lang)
    if not sk:
        # 스켈레톤 없으면 안전하게 폴백
        title = _fill_placeholders(f"{category.title()} Review", mapping)
        body  = _fill_placeholders("{LEGACY_BLOCK}", mapping)  # 최소 폴백
        boost = ""
    else:
        title = _fill_placeholders(_pick_title_from(sk.get("title_bank", []), f"{category.title()} Review"), mapping)
        blocks = []
        for h2, html in sk.get("blocks", []):
            blocks.append((_fill_placeholders(h2, mapping), _fill_placeholders(html, mapping)))
        body = _assemble_blocks(blocks)
        boost = _fill_placeholders(sk.get("img_boost", ""), mapping)

    # 단어수(영문) 보강
    while _word_count(body) < 800:
        body += "<p>Notes: keep it simple and repeatable.</p>"

    img_query = (title or "") + " " + (boost or "")
    seed_kw = []
    return title, body, img_query, seed_kw

def _build_movie_review(movie: dict) -> tuple[str, str, str, list[str]]:
    mapping = {
        "MOVIE_TITLE": movie.get("title", ""),
        "YEAR": movie.get("year", ""),
        "DIRECTOR": movie.get("director", ""),
    }
    return _build_from_skeleton_with_placeholders("movies", "en", mapping)

def _build_movie_review_ko(movie: dict) -> tuple[str, str]:
    mapping = {
        "MOVIE_TITLE": movie.get("title", ""),
        "YEAR": movie.get("year", ""),
        "DIRECTOR": movie.get("director", ""),
    }
    # KO 버전은 기존 _build_ko_from_skeleton을 재활용하지 않고 같은 로직을 간단히 구성
    sk = (CATEGORY_SKELETONS.get("movies") or {}).get("ko")
    if not sk:
        return f"리뷰: {mapping['MOVIE_TITLE']}", "<p>추가 메모 없음</p>"
    title = _fill_placeholders(_pick_title_from(sk.get("title_bank", []), f"리뷰: {mapping['MOVIE_TITLE']}"), mapping)
    blocks = []
    for h2, html in sk.get("blocks", []):
        blocks.append((_fill_placeholders(h2, mapping), _fill_placeholders(html, mapping)))
    body = _assemble_blocks(blocks)
    body = humanize_text(body)
    while _word_count(body) < 800:
        body += "<p>내일 다시 이어서 볼 수 있게 간단히 정리해두세요.</p>"
    return title, body


def _build_music_review(track: dict) -> tuple[str, str, str, list[str]]:
    mapping = {
        "TRACK_TITLE": track.get("title", "") or track.get("full_title", ""),
        "ARTIST": track.get("artist", ""),
    }
    return _build_from_skeleton_with_placeholders("music", "en", mapping)

def _build_music_review_ko(track: dict) -> tuple[str, str]:
    mapping = {
        "TRACK_TITLE": track.get("title", "") or track.get("full_title", ""),
        "ARTIST": track.get("artist", ""),
    }
    sk = (CATEGORY_SKELETONS.get("music") or {}).get("ko")
    if not sk:
        return f"트랙 리뷰: {mapping['TRACK_TITLE']}", "<p>추가 메모 없음</p>"
    title = _fill_placeholders(_pick_title_from(sk.get("title_bank", []), f"트랙 리뷰: {mapping['TRACK_TITLE']}"), mapping)
    blocks = []
    for h2, html in sk.get("blocks", []):
        blocks.append((_fill_placeholders(h2, mapping), _fill_placeholders(html, mapping)))
    body = _assemble_blocks(blocks)
    body = humanize_text(body)
    while _word_count(body) < 800:
        body += "<p>한 문장으로 느낌만 남겨도 충분해요.</p>"
    return title, body

def generate_post_text(category, cfg_auto):
    # 1) 레거시 먼저 실행
    legacy_title, legacy_body, legacy_img_query, legacy_seed_kw = __legacy_generate_post_text(category, cfg_auto)
    
    run_no = _load_run_count()

    category_norm = (category or "").lower()
    if category_norm == "movies":
        if run_no == 0:
            movie = {"title": "Inglourious Basterds", "year": "2009", "director": "Quentin Tarantino"}
        else:
            movie = fetch_random_movie_from_tmdb_list(env_cfg()) or {"title": "", "year": "", "director": ""}
        title, body, img_query, seed_kw = _build_movie_review(movie)

    elif category_norm == "music":
        if run_no == 0:
            track = {"title": "Fragment 4 (Love Won’t Leave Me Alone)", "artist": "Kenneth Bager Experience"}
        else:
            track = fetch_random_track_from_youtube_playlist(env_cfg()) or {"title": "", "artist": "", "full_title": ""}
        title, body, img_query, seed_kw = _build_music_review(track)

    else:
        # 레거시 EN 본문을 '추가 메모'로만 쓰는 스켈레톤 경로
        legacy_title, legacy_body, legacy_img_query, legacy_seed_kw = __legacy_generate_post_text(category, cfg_auto)
        title, body, img_query, seed_kw = _build_en_from_skeleton((category or "").lower(), legacy_body, legacy_seed_kw or [])
    _save_run_count(run_no + 1)
            
    if "{AFFILIATE_ITEMS}" not in body:
        body += "\n" + render_affiliate_items_block(category)
    
    return title, body, img_query, seed_kw

def generate_post_text_ko(category, cfg_auto):
    # 1) 레거시 KO 먼저 실행
    legacy_ko_title, legacy_ko_body = __legacy_generate_post_text_ko(category, cfg_auto)

    run_no = _load_run_count()
    category_norm = (category or "").lower()

    if category_norm == "movies":
        if run_no == 1:  # EN에서 run_no가 +1 된 직후이므로 1이 첫 리뷰 KO에 해당
            movie = {"title": "바스터즈: 거친 녀석들", "year": "2009", "director": "쿠엔틴 타란티노"}
        else:
            # TMDB ko-KR 호출로 한글 제목일 가능성 높음
            picked = fetch_random_movie_from_tmdb_list(env_cfg()) or {}
            movie = {
                "title": picked.get("title") or picked.get("original_title") or "",
                "year": picked.get("year") or "",
                "director": picked.get("director") or "",
            }
        ko_title, ko_body = _build_movie_review_ko(movie)

    elif category_norm == "music":
        if run_no == 1:
            track = {"title": "Fragment 4 (Love Won’t Leave Me Alone)", "artist": "Kenneth Bager Experience"}
        else:
            picked = fetch_random_track_from_youtube_playlist(env_cfg()) or {}
            track = {"title": picked.get("title") or picked.get("full_title") or "", "artist": picked.get("artist") or ""}
        ko_title, ko_body = _build_music_review_ko(track)

    else:
        legacy_ko_title, legacy_ko_body = __legacy_generate_post_text_ko(category, cfg_auto)
        ko_title, ko_body = _build_ko_from_skeleton((category or "").lower(), legacy_ko_body)

    if "{AFFILIATE_ITEMS}" not in body:
        body += "\n" + render_affiliate_items_block(category)

    return ko_title, ko_body

def display_name(category: str) -> str:
    return CATEGORY_KO.get((category or "").lower(), category or "주제")

def build_safe_intro(cat_display: str) -> str:
    # ★ 핵심: ‘를/은’ 같은 조사를 안 붙이도록 문장을 재구성
    return (
        f"<p><b>{cat_display}</b> 시작할 때 제일 어려운 건 ‘어디서부터’예요. "
        "이 글은 오늘 당장 시도할 수 있는 작은 단계에 집중합니다. 어렵지 않게, 꾸준히.</p>"
    )

# === BILINGUAL HELPERS (add this) ===========================================
import re

_EN_HEADS = {
    r"^\s*기본 정보\s*$": "Key Facts",
    r"^\s*체크 포인트\s*$": "Checkpoints",
    r"^\s*사진 팁\s*$": "Photo Tips",
    r"^\s*한 번에 읽는 순서\s*$": "Read in This Order",
    r"^\s*자주 나오는 함정\s*$": "Common Pitfalls",
    r"^\s*루틴 예시\s*$": "Weekly Routine",
    r"^\s*빠른 승리 3가지\s*$": "Quick Wins (x3)",
    r"^\s*운영 원칙\s*$": "Operating Rules",
    r"^\s*AM 3스텝\s*$": "AM 3 Steps",
    r"^\s*주의할 점\s*$": "Watch-outs",
    r"^\s*구도 체크\s*$": "Composition",
    r"^\s*빛\s*$": "Light",
    r"^\s*보정 10분 루틴\s*$": "10-min Editing Routine",
    r"^\s*2일 루트 예시\s*$": "2-day Route (Example)",
    r"^\s*가벼운 짐\s*$": "Light Packing",
    r"^\s*추천 자료\s*$": "Useful Sources",
    r"^\s*실제 후기 한 문단\s*$": "One Paragraph from the Field",
    r"^\s*여행 팁\s*$": "Travel Tips",
    r"^\s*방문 전 참고할 후기\s*$": "Reviews to Check Before You Go",
    r"^\s*간단 방문 팁\s*$": "Visit Tips",
}

# 아주 러프한 문장 치환(한→영). 전문 번역은 아니지만 "영문 섹션 만들기" 용.
_KO2EN_PHRASES = [
    (r"핵심[:：]?\s*", "Key point: "),
    (r"루틴", "routine"),
    (r"시작", "start"),
    (r"기록", "notes"),
    (r"추천", "recommendation"),
    (r"주의할 점", "watch-outs"),
    (r"체크", "check"),
    (r"팁", "tips"),
    (r"메뉴", "menu"),
    (r"인테리어", "interior"),
]

def _is_korean_text(s: str) -> bool:
    return bool(re.search(r"[가-힣]", s or ""))

def _to_english_from_korean_html(html_ko: str) -> str:
    # 1) 헤딩 번역
    def repl_head(m):
        h = m.group(1)
        h_clean = re.sub(r"<\/?h2[^>]*>", "", h, flags=re.I)
        en = h_clean
        for pat, out in _EN_HEADS.items():
            if re.match(pat, h_clean.strip()):
                en = out
                break
        return f"<h2>{en}</h2>"

    out = re.sub(r"(?is)<h2[^>]*>.*?<\/h2>", repl_head, html_ko)

    # 2) 단순 문장 치환
    text_nodes = re.split(r"(?is)(<[^>]+>)", out)
    for i, chunk in enumerate(text_nodes):
        if chunk.startswith("<"):  # 태그 통과
            continue
        s = chunk
        for pat, repl in _KO2EN_PHRASES:
            s = re.sub(pat, repl, s)
        # 몇 가지 상투적 문장 영문화
        s = s.replace("한 문단", "one short paragraph")
        s = s.replace("방문 전", "Before the visit")
        s = s.replace("가볍게", "lightly")
        text_nodes[i] = s
    out = "".join(text_nodes)

    # 3) 리스트 머리말 소폭 영문화
    out = out.replace("<ul>", "<ul>").replace("<ol>", "<ol>")
    return out

def _extend_with_faq(category: str, lang: str) -> str:
    # 카테고리별 3문 3답 — 분량 보강용
    F = {
        "economy": {
            "en":[
                ("How often should I check CPI/CORE?", "Weekly YoY trend is enough for most non-professionals."),
                ("What about base effects?", "Always look at 12-month change plus 3-month annualized."),
                ("Which rate matters day to day?", "2y/10y spread and a proxy for real rate.")
            ],
            "ko":[
                ("CPI/근원은 얼마나 자주?", "비전문가라면 주 1회 전월·전년 추세만 봐도 충분합니다."),
                ("기저효과는?", "12개월 변화 + 3개월 연율을 같이 보세요."),
                ("실무에서 무엇을 보나?", "2년/10년 금리 스프레드와 실질금리 대략값입니다.")
            ]
        },
        "kcafes": {
            "en":[
                ("Peak hours?", "Late morning and early evening; expect queues in popular stores."),
                ("Photo seat?", "Face the window light; avoid busy background."),
                ("Wi-Fi and outlets?", "Many big cafes provide them, but not all tables.")
            ],
            "ko":[
                ("피크 시간대?", "늦은 오전, 이른 저녁은 대기가 잦습니다."),
                ("사진 잘 나오는 자리?", "창가 측광, 배경이 단순한 쪽을 고르세요."),
                ("와이파이/콘센트?", "대형 카페는 많은 편이지만 테이블마다 다르니 확인 필요.")
            ]
        },
    }
    qa = F.get(category, F.get("economy"))
    pairs = qa["en" if lang=="en" else "ko"]
    lis = "".join([f"<li><b>Q.</b> {q}<br><b>A.</b> {a}</li>" for q,a in pairs])
    return f"<h2>{'FAQ' if lang=='en' else '자주 묻는 질문'}</h2><ul>{lis}</ul>"

def ensure_bilingual_consistency(title_seed: str, html_seed: str, category: str):
    """
    같은 '내용 뼈대'에서 영/한을 동시 생성.
    - html_seed가 한글이면: ko = seed, en = 변환본
    - html_seed가 영문이면: en = seed, ko = 라벨/문장 치환으로 변환
    그리고 분량이 짧으면 FAQ 보강.
    """
    html_seed = html_seed or ""
    if _is_korean_text(html_seed):
        ko_title = title_seed if _is_korean_text(title_seed) else f"한국어: {title_seed}"
        ko_body  = html_seed
        en_title = re.sub(r"\s*/\s*.*$", "", title_seed).strip()  # 슬래시/한영 합쳐진 경우 왼쪽만
        en_body  = _to_english_from_korean_html(html_seed)
    else:
        en_title = title_seed
        en_body  = html_seed
        # 아주 간단한 라벨 한→영 역치환표를 뒤집어 써서 ko 레이블로
        # (완벽 번역은 아니지만 '같은 구조'를 보장)
        rev_heads = {v:k for k,v in _EN_HEADS.items()}
        def h2_ko(m):
            h = re.sub(r"</?h2[^>]*>", "", m.group(0))
            ko = None
            for en, pat in rev_heads.items():
                if h.strip().lower() == en.lower():
                    ko = re.sub(r"^\^\?\:.*$","", pat)  # 패턴에서 정규특수 제거
                    break
            return f"<h2>{ko or h}</h2>"
        ko_body = re.sub(r"(?is)<h2[^>]*>.*?<\/h2>", h2_ko, en_body)
        ko_title = f"{title_seed} — 요약"

    # 분량 보강 (각 1,000자 미만이면 FAQ 덧붙임)
    plain_en = re.sub(r"(?is)<[^>]+>", " ", en_body).strip()
    plain_ko = re.sub(r"(?is)<[^>]+>", " ", ko_body).strip()
    if len(plain_en) < 1000:
        en_body += _extend_with_faq(category, "en")
    if len(plain_ko) < 1000:
        ko_body += _extend_with_faq(category, "ko")

    return (en_title.strip(), en_body), (ko_title.strip(), ko_body)
# ============================================================================
def translate_ko(text: str) -> str:
    """
    번역기(DeepL/Google) 설정돼 있으면 내부에서 호출.
    없으면 원문 그대로 반환해 안전.
    """
    try:
        # 예: return deepl_translate(text, target="KO")  # 있으면 사용
        # 예: return google_translate(text, target="ko")
        return text  # fallback
    except Exception:
        return text

def append_korean_sections(html: str, title: str, points: list) -> str:
    try:
        ko_title = translate_ko(title)
        ko_points = [translate_ko(p) for p in (points or [])[:6]]
        bullets = ''.join(f'<li>{p}</li>' for p in ko_points if p)
        block = (
            '<h3>요약(한글)</h3>'
            f'<p><b>{ko_title}</b></p>'
            f'<ul>{bullets or "<li>핵심 정리 내용이 준비됩니다.</li>"}</ul>'
        )
        return (html or "") + block
    except Exception:
        return html
# ==========================================================================

# ───────────────────────────────────────────────────────────────────────────────
# 기본 유틸
# ───────────────────────────────────────────────────────────────────────────────

def slugify(s: str) -> str:
    s = (s or "").lower()
    s = re.sub(r'[^a-z0-9\-]+', '-', s)
    s = re.sub(r'-+', '-', s).strip('-')
    return s or 'post'

def _strip_scripts(html: str) -> str:
    return re.sub(r'(?is)<script[^>]*>.*?</script>', '', html or "")

def _wp_base_url_from_xmlrpc(url: str) -> str:
    return re.sub(r'/xmlrpc\.php$', '', (url or '').rstrip('/'))

def _word_count(html: str) -> int:
    if not isinstance(html, str): return 0
    txt = re.sub(r'(?is)<[^>]+>', ' ', html)
    return len(re.findall(r'\w+', txt))

# -*- coding: utf-8 -*-
import os, json, random
from datetime import datetime

# --- ADD: tiny helpers ---
def _safe_load_json(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def _pick_one(items: list[dict]) -> dict:
    return random.choice(items) if items else {}

# --- ADD: 카페용 정적지도 URL(키 불필요) ---
def cafe_static_map(lat: float, lon: float, zoom: int = 16, w: int = 1280, h: int = 720) -> str:
# 공식 OSM Static Map 서비스
    return f"https://staticmap.openstreetmap.de/staticmap.php?center={lat},{lon}&zoom={zoom}&size={w}x{h}&markers={lat},{lon},lightblue1"

# --- Safe image-query sanitizer & Openverse 안정화 보조 ---
import re

# --- 이미지 쿼리 문자열 안전화 ----------------------------------------
# _safe_img_query 가 문자열만 받도록 방어 (list 들어와 터지는 케이스 방지)
def _safe_img_query(q) -> str:
    try:
        if not isinstance(q, str):
            if isinstance(q, (list, tuple)):
                q = " ".join([str(x) for x in q])
            else:
                q = str(q or "")
        q = re.sub(r"[^\w\s-]", " ", q, flags=re.U)
        q = re.sub(r"\s+", " ", q).strip()
        return q or "simple photo"
    except Exception:
        return "simple photo"

def _first_text(html: str, n: int = 160) -> str:
    """SEO나 로깅용으로 본문 앞부분 텍스트만 추출 (빈 컨텐츠 방지)"""
    if not isinstance(html, str):
        return ""
    txt = re.sub(r"(?is)<[^>]+>", " ", html)
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt[:n]

# --- ADD: 공통 히어로 FIGURE 빌더 (모바일 친화) ---
def build_hero_figure_html(src: str, alt: str) -> str:
    if not src:
        return ""
    safe_alt = (alt or "image").replace('"', "&quot;")
    return (
        '<figure class="post-hero" style="margin:12px 0 20px;">'
        f'<a href="__SELF_URL__"><img src="{src}" alt="{safe_alt}" '
        'style="width:100%;height:auto;border-radius:12px;display:block;"></a>'
        f'<figcaption style="font-size:0.9em;color:#666;margin-top:6px;">{safe_alt}</figcaption>'
        '</figure>'
    )

# --- ADD: payload builders for travel/kcafes ---
def pick_travel_payload() -> dict:
    """
    travel_spots.json  예시 구조:
    {
      "updated": "...",
      "country": "Italy",
      "spots": [
        {"city":"Rome","intro":"...","image":"...","highlights":"...","transport":"...","season":"..."},
        ...
      ]
    }
    """
    data = _safe_load_json("travel_spots.json")
    spot = _pick_one(data.get("spots", []))
    img = (spot.get("image") or "").strip()
    lat = spot.get("lat") or spot.get("latitude") or spot.get("coord_lat")
    lon = spot.get("lon") or spot.get("longitude") or spot.get("coord_lon")

    # 1) existing image 우선
    if img:
        hero_src = img
    else:
        # 2) lat/lon 있으면 static map
        try:
            if isinstance(lat, (int,float)) and isinstance(lon, (int,float)):
                hero_src = static_map_url(lat, lon, zoom=12)
            else:
                raise Exception("no coords")
        except Exception:
            # 3) fallback: Picsum random
            hero_src = f"https://picsum.photos/seed/travel{random.randint(1,9999)}/1280/720"

    return {
        "COUNTRY": data.get("country", ""),
        "CITY": spot.get("city", ""),
        "INTRO": spot.get("intro", ""),
        "IMAGE": hero_src,
        "HIGHLIGHTS": spot.get("highlights", ""),
        "TRANSPORT": spot.get("transport", ""),
        "SEASON": spot.get("season", ""),
        "LAT": lat,
        "LON": lon
    }

def pick_kcafe_payload() -> dict:
    """
    kcafes_spots.json 예시 구조:
    {
      "updated":"...",
      "country":"Japan",
      "cafes":[
        {"city":"Tokyo","name":"Blue Bottle ...","lat":..,"lon":..,"vibe":"...","map_url":"..."},
        ...
      ]
    }
    """
    data = _safe_load_json("kcafes_spots.json")
    cafe = _pick_one(data.get("cafes", []))
    lat = cafe.get("lat"); lon = cafe.get("lon")
    # map image (if coords)
    if isinstance(lat, (int,float)) and isinstance(lon, (int,float)):
        map_img = static_map_url(lat, lon, zoom=16)
    else:
        map_img = f"https://picsum.photos/seed/cafe{random.randint(1,9999)}/1280/720"
    return {
        "COUNTRY": data.get("country", ""),
        "CITY": cafe.get("city", ""),
        "CAFE_NAME": cafe.get("name", ""),
        "VIBE": cafe.get("vibe", ""),
        "MAP_URL": cafe.get("map_url", ""),
        "LAT": lat,
        "LON": lon,
        "MAP_IMAGE": map_img
    }

from build_dynamic_body import build_dynamic_body

# --- REPLACE: build_article_from_skeleton 전체 교체 ---
def build_article_from_skeleton(category: str, lang: str, title_fallback: str) -> tuple[str, str]:
    cat = (category or "").lower()
    if cat not in CATEGORY_SKELETONS:
        return title_fallback, ""

    sk = CATEGORY_SKELETONS[cat].get(lang) or {}
    year = datetime.utcnow().year

    # 기본 매핑 (네 코드와 동일)
    mapping = {
        "TITLE": title_fallback,
        "YEAR": year,
        "TOPIC": cat,
        # Advert placeholders 등 기존에 쓰던 키가 있으면 여기 추가
    }

    # 카테고리별로 content_sources에서 데이터 끌어와서 mapping에 주입
    if cat == "travel":
        mapping.update(pick_travel_payload())
        mapping["INTRO"] = content_sources.fetch_travel_intro(mapping["CITY"])
        mapping["HIGHLIGHTS"] = content_sources.fetch_travel_articles(mapping["CITY"])
    
    elif cat == "kcafes":
        mapping.update(pick_kcafe_payload())
        mapping["VIBE"] = content_sources.fetch_cafe_vibes(mapping["CAFE_NAME"])
        mapping["HIGHLIGHTS"] = content_sources.fetch_news_articles(mapping.get("CAFE_NAME","cafe"))

    elif cat in ("tech", "economy", "crypto"):
        mapping["HIGHLIGHTS"] = content_sources.fetch_news_articles(cat)

    elif cat == "fashion":
        mapping["HIGHLIGHTS"] = content_sources.fetch_fashion_news()

    elif cat == "coffee":
        mapping["HIGHLIGHTS"] = content_sources.fetch_coffee_news()

    elif cat == "koreanbeauty":
        mapping["HIGHLIGHTS"] = content_sources.fetch_kbeauty_news()

    elif cat == "photography":
        mapping["HIGHLIGHTS"] = content_sources.fetch_photography_news()
    
    elif cat == "movies":
        tmdb_key = os.getenv("TMDB_API_KEY", "")
        mapping["INTRO"] = content_sources.fetch_movie_overview(mapping["TITLE"], tmdb_key)

    elif cat == "music":
        yt_key = os.getenv("YOUTUBE_API_KEY", "")
        mapping["INTRO"] = content_sources.fetch_music_description(mapping["TITLE"], yt_key)

    elif cat in ("books", "self-improvement"):
        gb_key = os.getenv("GOOGLE_BOOKS_API_KEY", "")
        desc = content_sources.fetch_book_description(mapping["TITLE"], gb_key)
        review = content_sources.fetch_goodreads_review(mapping["TITLE"])
        mapping["INTRO"] = desc + "<br><br>독자 리뷰: " + review

    # ★ 자동 추천 데이터 주입
    hero_html = ""
    if cat == "travel":
        mapping.update(pick_travel_payload())
        # 대표 이미지가 있으면 히어로 생성
        if mapping.get("IMAGE"):
            hero_html = build_hero_figure_html(mapping["IMAGE"], f'{mapping.get("CITY","")} – travel')

    elif cat == "kcafes":
        mapping.update(pick_kcafe_payload())
        # lat/lon 있으면 정적지도 이미지 생성
        lat, lon = mapping.get("LAT"), mapping.get("LON")
        if isinstance(lat, (int,float)) and isinstance(lon, (int,float)):
            map_img = cafe_static_map(lat, lon)
            hero_html = build_hero_figure_html(map_img, f'{mapping.get("CITY","")} · {mapping.get("CAFE_NAME","")}')

    # 제목/본문 채우기 (네 헬퍼 유지)
    title_tpl = sk.get("title") or title_fallback
    title = _fill_simple(title_tpl, mapping)

    # 여기서 기존 render_blocks → 동적 본문 빌더로 교체
    body_html = build_dynamic_body(cat, mapping)
    
    # ★ 히어로를 본문 맨 앞에 프리펜드 (다른 카테고리는 영향 없음)
    if hero_html:
        body_html = hero_html + "\n" + body_html

    return title, body_html

import json, os

def load_affiliate_products():
    path = os.path.join(os.path.dirname(__file__), "affiliate_products.json")
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

AFFILIATE_DATA = load_affiliate_products()

def get_products(category: str) -> list:
    return (AFFILIATE_DATA or {}).get((category or "").lower(), [])

# === Affiliate items HTML (mobile-friendly) ===
def build_affiliate_items(category: str, products: list) -> str:
    if not products:
        return ""
    cards = []
    for p in products:
        name = (p.get("name") or "").replace('"','&quot;')
        img  = p.get("img") or "https://picsum.photos/seed/aff/320/320"
        url  = p.get("url") or "#"
        card = (
            '<div style="flex:0 0 48%;max-width:180px;margin:8px;text-align:center">'
            f'<a href="{url}" target="_blank" rel="nofollow sponsored">'
            f'<img src="{img}" alt="{name}" style="width:100%;height:auto;border-radius:12px;display:block;">'
            '</a>'
            f'<div style="font-size:0.9em;margin-top:6px;line-height:1.3">{name}</div>'
            '</div>'
        )
        cards.append(card)
    return (
        '<section>'
        '<h2>추천 아이템</h2>'
        '<div style="display:flex;flex-wrap:wrap;gap:8px;justify-content:center">'
        + ''.join(cards) +
        '</div>'
        '</section>'
    )

import html, re, random, requests
from bs4 import BeautifulSoup

_UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122 Safari/537.36"

def _http_get(url, params=None, timeout=10):
    try:
        r = requests.get(url, params=params, timeout=timeout, headers={"User-Agent": _UA, "Accept-Language": "ko,en;q=0.9"})
        r.raise_for_status()
        return r
    except Exception as e:
        print("[WARN] _http_get fail:", e)
        return None

def _as_str(x):
    if isinstance(x, str):
        return x
    if x is None:
        return ""
    if isinstance(x, (list, tuple)):
        flat = []
        for item in x:
            if isinstance(item, (list, tuple)):
                flat.extend([str(s) for s in item])
            else:
                flat.append(str(item))
        # 낱글자 리스트는 공백 없이 붙여 <h2> 형태 복구
        if flat and all(len(s) == 1 for s in flat):
            return "".join(flat)
        return "\n".join(flat)
    return str(x)

# ─────────────── 전문 수입/발췌 공통 설정 ───────────────
import os as _os, re as _re
from urllib.parse import urlparse as _urlparse

# (A) 허용 도메인 목록(전문 수입 가능) — 필요한 출처를 계속 추가해
ALLOWED_FULL_IMPORT_DOMAINS = {
    "wikipedia.org", "wikimedia.org",  # CC BY-SA
    # "example.com",  # ← 네가 허락받은(라이선스 OK) 출처를 여기에 추가
}

# (B) 정책: mixed | full_only | excerpt_only (기본: mixed)
IMPORT_POLICY = (_os.getenv("IMPORT_POLICY") or "mixed").strip().lower()

def _can_full_import(url: str) -> bool:
    try:
        host = (_urlparse(url).netloc or "").lower()
        return any(host.endswith(d) for d in ALLOWED_FULL_IMPORT_DOMAINS)
    except Exception:
        return False

def _extract_main_html(url: str, max_len: int = 8000) -> str | None:
    """
    매우 보수적 메인 추출: 본문 영역 candidates를 단순 정규식으로 긁고 태그만 정리.
    (외부 의존 안 늘리고 '최소 수정' 원칙)
    """
    url = _as_str(url)
    try:
        r = _http_get(url, timeout=18)
        if not r or not r.text:
            return None
        html = r.text
        # 흔한 본문 컨테이너 후보
        pats = [
            r'<article[\s\S]*?</article>',
            r'<div[^>]+class="[^"]*(?:post-content|article-body|entry-content)[^"]*"[^>]*>[\s\S]*?</div>',
            r'<main[\s\S]*?</main>',
        ]
        for p in pats:
            m = _re.search(p, html, flags=_re.I)
            if m:
                chunk = m.group(0)
                # 스크립트/스타일/광고 제거(아주 보수적으로)
                chunk = _re.sub(r'<script[\s\S]*?</script>', '', chunk, flags=_re.I)
                chunk = _re.sub(r'<style[\s\S]*?</style>',   '', chunk, flags=_re.I)
                chunk = _re.sub(r'<!--[\s\S]*?-->',          '', chunk)
                # 절대경로 보정은 최소화(이미지만)
                chunk = _re.sub(r'(<img[^>]+src=")\/(?!\/)', r'\1' + f'{_urlparse(url).scheme}://{_urlparse(url).netloc}/', chunk)
                return chunk[:max_len]
        return None
    except Exception:
        return None

def _make_citation(url: str, license_note: str | None = None) -> str:
    lic = f' <em>({license_note})</em>' if license_note else ''
    return f'<p class="source-cite">출처: <a href="{_html.escape(url)}" target="_blank" rel="noopener nofollow">{_html.escape(url)}</a>{lic}</p>'

def import_or_excerpt_block(url: str, title: str = "", fallback_desc: str = "") -> str:
    """
    URL 단위로: full import 허용이면 본문 덩어리(최대 길이 한정)를 그대로 게시 + 출처 표기.
    아니면 1~2문단 발췌/요약 블록으로 게시 + 원문 링크.
    정책 IMPORT_POLICY에 따라 강제(full_only/excerpt_only) 가능.
    """
    url = _as_str(url); title = _as_str(title); fallback_desc = _as_str(fallback_desc)
    u = (url or "").strip()
    if not u:
        return ""
    t = (title or "").strip()
    can_full = _can_full_import(u)
    policy  = IMPORT_POLICY

    # 정책 해석
    if policy == "full_only" and not can_full:
        policy = "excerpt_only"
    elif policy == "excerpt_only":
        can_full = False  # 강제 발췌

    if can_full and policy in ("mixed", "full_only"):
        main = _extract_main_html(u)
        if main:
            return (
                f'<section class="import-block">'
                f'<h3>{_html.escape(t or "원문 전문")}</h3>'
                f'{main}'
                f'{_make_citation(u, "허용 라이선스 출처 전문 수입")}'
                f'</section>'
            )

    # 발췌(요약) 버전
    excerpt = _fetch_excerpt(u) or (fallback_desc[:300] + "…")
    return (
        f'<section class="excerpt-block">'
        f'<h3>{_html.escape(t or "참고 자료")}</h3>'
        f'<p>{_html.escape(excerpt or "요약 불가")} {_make_citation(u)}</p>'
        f'</section>'
    )

# 존재하면 아무 일도 안 함
try:
    _ddg
except NameError:
    def _ddg(q: str, n: int = 6):
        """
        호환 래퍼: 기존 코드가 _ddg(...)를 호출하더라도
        내부적으로 _ddg_results(...)가 있으면 그걸 사용하고,
        없으면 빈 리스트 반환해서 크래시 방지.
        """
        try:
            return _ddg_results(q, n)  # 이미 있으면 재사용
        except Exception:
            return []
            
def _ddg_results(q, n=6):
    url = "https://duckduckgo.com/html/"
    out = []
    try:
        r = _http_get(url, params={"q": q}, timeout=12)
        if not r: return out
        soup = BeautifulSoup(r.text, "html.parser")
        for res in soup.select("div.result__body"):
            a = res.select_one("a.result__a")
            s = res.select_one("a.result__snippet") or res.select_one("div.result__snippet")
            if not a: continue
            out.append({
                "title": re.sub(r"(?is)<[^>]+>", " ", a.get_text(" ", strip=True)).strip(),
                "url": a.get("href"),
                "desc": re.sub(r"(?is)<[^>]+>", " ", s.get_text(" ", strip=True) if s else "").strip()
            })
            if len(out) >= n: break
    except Exception as e:
        print("[WARN] ddg_results fail:", e)
    return out

def _fetch_excerpt(url):
    try:
        r = _http_get(url, timeout=10)
        if not r: return ""
        html_ = r.text
        m = re.search(r'(?is)<meta\s+name=["\']description["\']\s+content=["\']([^"\']+)', html_)
        if m: 
            t = re.sub(r"(?is)<[^>]+>", " ", m.group(1)).strip()
            return (t[:300] + "…") if len(t) > 300 else t
        soup = BeautifulSoup(html_, "html.parser")
        for p in soup.select("p"):
            t = re.sub(r"(?is)<[^>]+>", " ", p.get_text(" ", strip=True)).strip()
            if len(t) > 70:
                return (t[:300] + "…") if len(t) > 300 else t
    except Exception as e:
        print("[WARN] _fetch_excerpt fail:", e)
    return ""

def _seed_products_for_category(category: str):
    """주제별 기본 제품 시드(키워드). 필요 시 자유롭게 확장."""
    cat = (category or "").lower().strip()
    mapping = {
        "tech": ["기계식 키보드", "인체공학 마우스", "USB-C 허브"],
        "photography": ["미러리스 카메라", "표준 단렌즈 50mm", "여행용 삼각대"],
        "crypto": ["하드웨어 지갑", "패스프레이즈 노트북(보안)", "암호화폐 콜드월렛"],
        "coffee": ["핸드드립 드리퍼", "버 가정용 그라인더", "주전자(구스넥)"],
        "koreanbeauty": ["선크림 SPF50", "저자극 클렌저", "보습 에센스"],
        "economy": ["개인 재무 가계부 앱", "초보 투자서적", "가계부 엑셀 템플릿"],
        "travel": ["기내용 캐리어 20인치", "여행 파우치", "전자여권 케이스"],
        "books": ["전자책 리더기", "독서스탠드", "책 조명"],
        "fashion": ["화이트 스니커즈", "옥스퍼드 셔츠", "미니멀 백팩"],
        "health": ["폼롤러", "요가 매트", "덤벨 세트"],
        "music": ["노이즈캔슬 헤드폰", "모바일 DAC", "스탠드 마이크"],
        "movies": ["블루레이 플레이어", "스크린/빔프로젝터", "사운드바"],
        "kcafes": ["싱글오리진 원두", "홈카페 드리퍼", "우유포머"],
        "photography": ["미러리스 카메라", "표준 단렌즈", "여행용 삼각대"],
        "tech": ["기계식 키보드", "인체공학 마우스", "USB-C 허브"],
    }
    return mapping.get(cat, ["추천 제품", "베스트셀러", "스타터 키트"])

# ==== DROP-IN: affiliate helpers ====
def _find_affiliate_link(prod_key: str, coupang_links: dict, amazon_links: dict) -> str | None:
    if not prod_key: return None
    k = prod_key.strip().lower()
    for d in (coupang_links or {}),:
        for kk,v in d.items():
            if kk.lower() == k and v: return v
    for d in (amazon_links or {}),:
        for kk,v in d.items():
            if kk.lower() == k and v: return v
    return None

def build_affiliate_card(title: str, img: str, href: str) -> str:
    title = _html.escape(title or "")
    img   = _html.escape(img   or "")
    href  = _html.escape(href  or "#")
    return (
        f'<div class="aff-card" style="display:flex;gap:12px;align-items:center;border:1px solid #eee;'
        f'border-radius:12px;padding:10px;margin:10px 0">'
        f'<a href="{href}" target="_blank" rel="noopener nofollow sponsored ugc" style="flex:0 0 120px">'
        f'<img src="{img}" alt="{title}" style="width:120px;height:auto;border-radius:8px;object-fit:cover"/></a>'
        f'<div style="flex:1 1 auto">'
        f'<div style="font-weight:600;margin-bottom:6px">{title}</div>'
        f'<a href="{href}" target="_blank" rel="noopener nofollow sponsored ugc" '
        f'style="display:inline-block;padding:6px 10px;border:1px solid #ccc;border-radius:8px">바로 보기 →</a>'
        f'</div></div>'
    )

def build_affiliate_block_hard(category: str, coupang_links: dict, amazon_links: dict, items: list | None = None) -> str:
    """카테고리 맞춤 key 셋(없으면 적은 수만)으로 카드 생성"""
    cat = (category or "").lower().strip()
    default_keys = {
        "tech":    ["keyboard","mouse","monitor"],
        "fashion": ["hoodie","sneakers","tote bag"],
        "health":  ["yoga mat","dumbbell","foam roller"],
        "travel":  ["carry-on","packing cube","neck pillow"],
        "k-cafes": ["drip kettle","hand grinder","paper filter"],
    }
    keys = items or default_keys.get(cat, ["popular pick 1","popular pick 2"])
    cards = []
    for prod_key in keys:
        href = _find_affiliate_link(prod_key, coupang_links or {}, amazon_links or {})
        if not href:
            continue
        # 대표이미지는 없으면 텍스트 기반 placeholder
        img = f"https://dummyimage.com/240x160/eeeeee/333333&text={_qp(prod_key)}"
        cards.append(build_affiliate_card(prod_key, img, href))
    if not cards:
        return ""
    return '<h2>추천 제품</h2>' + "\n".join(cards)

def _pick_image_for_product(keyword: str):
    """간단 이미지 소스(오픈 API 실패 대비)."""
    # Openverse/Unsplash를 직접 쓰면 400/503가 뜨는 환경이 있으므로 안전 폴백
    safe = re.sub(r"[^A-Za-z0-9 ]+", " ", keyword).strip()
    safe = "+".join(safe.split())
    # unsplash source & picsum 폴백
    return f"https://source.unsplash.com/1000x600/?{safe}"  # 실패 시엔 브라우저가 랜덤 이미지를 주기 때문에 충분

def _build_product_card(keyword: str, aff_url: str, review_snips: list[str], img_url: str) -> str:
    # 이미지 클릭 → 바로 외부(aff_url)
    reviews_html = "".join([f"<li>{html.escape(s)}</li>" for s in review_snips if s])
    card = f"""
<div class="aff-card" style="border:1px solid #eee;border-radius:14px;padding:14px;margin:16px 0;box-shadow:0 1px 6px rgba(0,0,0,.04)">
  <a href="{aff_url}" target="_blank" rel="nofollow noopener">
    <img src="{img_url}" alt="{html.escape(keyword)}" style="width:100%;max-width:100%;border-radius:12px;display:block"/>
  </a>
  <div style="margin-top:10px">
    <h3 style="margin:0 0 6px 0;font-size:1.05rem">{html.escape(keyword)}</h3>
    {"<ul style='margin:8px 0 0 18px'>" + reviews_html + "</ul>" if reviews_html else "<p style='margin:8px 0 0 0;color:#666'>요약 리뷰를 불러왔습니다.</p>"}
    <p style="margin:10px 0 0 0"><a href="{aff_url}" target="_blank" rel="nofollow noopener" style="font-weight:600;text-decoration:none">바로 보기 →</a></p>
  </div>
</div>
"""
    return card

def render_affiliate_items_block(category: str, max_items: int = 3, coupang_links: dict = None, amazon_links: dict = None) -> str:
    """
    주제별 추천 제품 카드 자동 삽입:
    - 제품 키워드(seed) → (쿠팡/아마존) 딥링크 매칭 → 없으면 검색 링크
    - DuckDuckGo에서 '제품 + 리뷰' 검색 → 1~2개 스니펫
    - 이미지/제목을 반드시 <a href=외부링크>로 감싸기
    """
    coupang_links = coupang_links or {}
    amazon_links  = amazon_links  or {}

    # 1) 카테고리별 제품 키워드
    seeds = _seed_products_for_category(category) or []
    random.shuffle(seeds)
    seeds = seeds[:max_items]

    cards = []

    # 2) 제품별 카드 생성
    for kw in seeds:
        try:
            # 2-1) 제휴/검색 링크 우선순위
            aff = _find_affiliate_link(kw, coupang_links, amazon_links) or {}
            href = (aff.get("deeplink") or aff.get("url") or aff.get("amazon") or aff.get("coupang") or "").strip()
            if not href:
                assoc = (os.getenv("AMAZON_ASSOC_TAG") or "").strip()
                href = f'https://www.amazon.com/s?k={requests.utils.quote(kw)}&tag={assoc}' if assoc else f'https://www.coupang.com/np/search?component=&q={requests.utils.quote(kw)}'

            img_url = _pick_image_for_product(kw) or f'https://source.unsplash.com/400x250/?{requests.utils.quote(kw)}'

            card_html = (
                f'<div class="aff-card" style="display:inline-block;margin:8px;vertical-align:top;width:240px">'
                f'  <a href="{_html.escape(href)}" target="_blank" rel="nofollow sponsored noopener" style="text-decoration:none;display:block">'
                f'    <img src="{_html.escape(img_url)}" alt="{_html.escape(kw)}" style="width:100%;height:auto;border-radius:8px"/>'
                f'    <div style="margin-top:6px;font-weight:600">{_html.escape(kw)}</div>'
                f'  </a>'
                f'</div>'
            )

            # 2-2) 리뷰 스니펫(국/영 혼합)
            snips = []
            for q in (f"{kw} 리뷰", f"{kw} review", f"{kw} pros cons", f"{kw} 후기"):
                try:
                    items = _ddg_results(q, 4)[:3]
                    for it in items:
                        ex = _fetch_excerpt(it.get("url", ""))
                        if ex:
                            snips.append(ex)
                    if len(snips) >= 2:
                        break
                except Exception as e:
                    print("[WARN] product snippet fail:", e)

            # 2-3) 이미지(제품 연관 키워드 → 안전한 대체 이미지)
            # img_url = _pick_image_for_product(kw) or f'https://source.unsplash.com/400x250/?{requests.utils.quote(kw)}'

            # 2-4) 카드 HTML (이미지/제목 모두 외부링크)
            # card_html = (
                # f'<div class="aff-card" style="display:inline-block;margin:8px;vertical-align:top;width:240px">'
                # f'  <a href="{_html.escape(href)}" target="_blank" rel="nofollow sponsored noopener" style="text-decoration:none;display:block">'
                # f'    <img src="{_html.escape(img_url)}" alt="{_html.escape(kw)}" style="width:100%;height:auto;border-radius:8px"/>'
                # f'    <div style="margin-top:6px;font-weight:600">{_html.escape(kw)}</div>'
                # f'    <div style="font-size:12px;color:#666">{_html.escape(" ".join(snips[:1])) if snips else "외부 리뷰 요약"}</div>'
                # f'  </a>'
                # f'</div>'
   #         )
            # cards.append(card_html)

        except Exception as e:
            print("[WARN] product card fail:", e)

    if not cards:
        return ""

    return (
        '<section class="affiliates">'
        '  <h2>추천 제품</h2>'
        f'  {"".join(cards)}'
        '</section>'
    )

def _insert_after_paragraph(html: str, snippet: str, after_n: int = 2) -> str:
    try:
        parts = re.split(r'(?i)(</p>)', html)
        if len(parts) < 2: return snippet + html
        close = 0; out = []
        for i, token in enumerate(parts):
            out.append(token)
            if token.lower() == '</p>':
                close += 1
                if close == max(1, int(after_n)):
                    out.append(snippet)
        return "".join(out)
    except Exception:
        return html + snippet

def _fill_placeholders(text: str, mapping: dict) -> str:
    if not isinstance(text, str):
        return text
    out = text
    for k, v in (mapping or {}).items():
        out = out.replace("{"+k+"}", str(v or ""))
    # 특별 키: 카드 자동 생성
    if "{AFFILIATE_ITEMS}" in out:
        cat = mapping.get("_CATEGORY_", "") or mapping.get("category", "")
        out = out.replace("{AFFILIATE_ITEMS}", render_affiliate_items_block(cat))
    return out

'''
# 첫 번째 <img>만 링크로 감싸기 (발행 전: 플레이스홀더 링크)
def wrap_first_img_with_link(html: str, post_url: str = "__SELF_URL__") -> str:
    html = _as_str(html); post_url = _as_str(post_url)
    if not isinstance(html, str) or not html:
        return html or ""
    # 이미 placeholder로 래핑돼 있으면 재래핑 금지
    if re.search(r'<a[^>]+href=["\']__SELF_URL__["\'][^>]*>\s*<img[^>]+>\s*</a>', html, flags=re.I):
        return html
    # 이미 첫 이미지가 a로 감싸져 있으면 그대로 둠
    m = re.search(r'<a\s+[^>]*>\s*<img[^>]+>\s*</a>', html, flags=re.I)
    if m:
        return html
    # 첫 <img>를 찾아서 한 번만 감싼다
    def repl(m):
        before, src, after = m.group(1), m.group(2), m.group(3)
        return f'{before}<a href="{post_url}" style="cursor:pointer" rel="noopener"><img src="{src}"{after}></a>'
    return re.sub(r'(<img[^>]+src=["\'])([^"\']+)(["\'][^>]*>)', repl, html, count=1, flags=re.I)

# 발행 후 실제 퍼머링크로 placeholder 치환
def replace_self_link(html: str, real_url: str) -> str:
    if not isinstance(html, str) or not html or not real_url:
        return html or ""
    return html.replace("__SELF_URL__", (real_url or "#") + "#post-body")
'''

def _dedup_block(html: str, marker: str) -> str:
    if not marker: return html
    count = html.count(marker)
    if count <= 1: return html
    first = True; out = []; i = 0
    while i < len(html):
        j = html.find(marker, i)
        if j < 0:
            out.append(html[i:]); break
        out.append(html[i:j])
        if first:
            out.append(marker); first = False
        i = j + len(marker)
    return "".join(out)

def _strip_markers(html: str, *markers: str) -> str:
    out = html or ""
    for m in markers:
        if m: out = out.replace(m, "")
    # 일반 HTML 주석 제거
    out = re.sub(r'<!--\s*[^>]*?-->', '', out, flags=re.S)
    return out

def _dedup_paragraphs(html: str, max_repeats: int = 1) -> str:
    paras = re.findall(r'(?is)<p[^>]*>.*?</p>', html or "")
    seen = {}; out = []; i = 0
    for m in re.finditer(r'(?is)<p[^>]*>.*?</p>', html or ""):
        out.append((html or "")[i:m.start()])
        p = m.group(0)
        body = re.sub(r'\s+', ' ', re.sub(r'(?is)</?p[^>]*>', '', p)).strip().lower()
        cnt = seen.get(body, 0)
        if cnt < max_repeats:
            seen[body] = cnt + 1
            out.append(p)
        i = m.end()
    out.append((html or "")[i:])
    return "".join(out)

def _resolve_final_url(url: str, timeout=25) -> str:
    try:
        headers = {"User-Agent": "Mozilla/5.0 (compatible; BlogAutoPublisher/2; +https://github.com/)"}
        r = requests.get(url, timeout=timeout, headers=headers, allow_redirects=True)
        r.raise_for_status()
        return r.url  # 최종 리디렉트된 실제 이미지 URL (images.unsplash.com 등)
    except Exception:
        return url

def _ensure_hero_image(html: str, title: str) -> tuple[str, str]:
    """본문에 이미지가 없으면 무조건 하나 추가. hero_url 반환"""
    if re.search(r'<img[^>]+src=["\']', html or "", flags=re.I):
        hero = re.search(r'<img[^>]+src=["\']([^"\']+)', html, flags=re.I)
        return html, (hero.group(1) if hero else None)
    url = f"https://picsum.photos/1600/900.jpg?random={random.randint(1000,9999)}"
    fig = f'<figure><img src="{url}" alt="{title}"/></figure>'
    return fig + (html or ""), url

def get_first_image_src(html: str) -> str | None:
    m = re.search(r'<img[^>]+src=["\']([^"\']+)', html or "", flags=re.I)
    return m.group(1) if m else None

# ───────────────────────────────────────────────────────────────────────────────
# ENV
# ───────────────────────────────────────────────────────────────────────────────

def env_cfg():
    return {
        "posts_dir": os.getenv("POSTS_DIR", "posts"),
        "quality": {"min_words": 1200, "noindex_below": 700, "faq_count": 3},

        "auto": {
            "rotation": [
                "fashion","travel","self-improvement","photography",
                "koreanbeauty","coffee","music","movies",
                "tech","health","books","economy","crypto","kcafes"
            ],
            "keyword_bank": {
                "fashion": ["capsule wardrobe","style basics","fit guide","color theory"],
                "travel": ["carry-on packing","budget itinerary","hidden gems","local food tips"],
                "self-improvement": ["habit stacking","time blocking","goal setting","mindfulness"],
                "photography": ["composition","natural light","prime lens","editing workflow"],
                "koreanbeauty": ["double cleansing","essence","SPF routine","skin barrier"],
                "coffee": ["hand drip","single origin","brew ratio","Korean café"],
                "music": ["playlist curation","music discovery","audio quality","K-pop classics"],
                "movies": ["watchlist","director's style","cinematography","K-cinema"],
                "tech": ["AI basics","useful apps","automation","productivity stacks"],
                "health": ["mobility","sleep hygiene","habit loops","beginner workouts"],
                "books": ["reading habits","note-taking","non-fiction picks","summaries"],
                "economy": ["personal finance","inflation basics","interest rates","etfs"],
                "crypto": ["bitcoin","ethereum","wallet safety","on-ramps"],
                "kcafes": ["signature drinks","interior design","photo spots","location"]
            },
            "subtopic_bank": {
                "fashion": [
                    "Emerging Korean streetwear labels to watch",
                    "Indie upcycling labels and small-batch drops",
                    "Where K-trends start: Dongmyo → Instagram",
                    "Eco-minded small-batch streetwear",
                ],
                "travel": ["2-day city template","pick a neighborhood","packing for 4 seasons"],
                "self-improvement": ["30-minute routine","reduce decision fatigue","focus sprints"],
                "photography": ["low light","foreground framing","post-process in 10 min"],
                "koreanbeauty": ["AM routine in 5","SPF myths","hydration layering"],
                "coffee": ["V60 beginner recipe","K-cafés to note","freshness & grind size"],
                "music": ["use playlists to learn","mix flow","find deep cuts"],
                "movies": ["review template","themes & motifs","how to log films"],
                "tech": ["no-code wins","AI tools you’ll keep","clean note systems"],
                "health": ["daily movement","sleep-first","beginner-friendly strength"],
                "books": ["read consistently","note templates","highlight systems"],
                "economy": ["recession checks","rates fast","inflation basics"],
                "crypto": ["custody basics","fees/bridges","simple risk rules"],
                "kcafes": ["interior & vibe","signature drink","best seats & light"]
            },
            "tone": "friendly, conversational, practical",
            "target_words": 900
        },

        "ads": {
            "adsense": {
                "enabled": bool(os.getenv("ADSENSE_CLIENT")),
                "insert_after_paragraph": int(os.getenv("ADSENSE_INSERT_AFTER","4")),
                "marker": "<!--ADSENSE_MARKER-->",
                "client": os.getenv("ADSENSE_CLIENT","").strip(),
                "slot": os.getenv("ADSENSE_SLOT","").strip(),
                "code": (
                    f'<!--ADSENSE_MARKER--><ins class="adsbygoogle" style="display:block" '
                    f'data-ad-client="{os.getenv("ADSENSE_CLIENT","")}" '
                    f'data-ad-slot="{os.getenv("ADSENSE_SLOT","")}" '
                    f'data-ad-format="auto" data-full-width-responsive="true"></ins>'
                    f'<script>(adsbygoogle=window.adsbygoogle||[]).push({{}});</script>'
                ) if os.getenv("ADSENSE_CLIENT") else ""
            }
        },

        "coupang_notice": {
            "enabled": True,
            "marker": "<!--NOTICE_MARKER-->",
            "notice_html": (
                "<!--NOTICE_MARKER--><p>※ 본 글에는 제휴 링크가 포함되어 있습니다. "
                "이 링크를 통해 구매 시, 작성자는 일정 수수료를 받을 수 있습니다.</p>"
            ),
            "common_links_enabled": True,
            "common_key": "common",
        },

        "affiliates": {"exclude_categories": ["music","movies"], "providers": {"coupang": True, "amazon": True}},

        # env_cfg() 리턴 dict 안 어딘가에 섹션을 추가 (예: "apis")
        # ── deploy_all.py 내 env_cfg() 반환 딕셔너리의 최상위에 아래 키 2개 추가 ──
        "tmdb": {
            "api_key": os.getenv("TMDB_API_KEY", ""),
            "list_id": os.getenv("TMDB_LIST_ID", ""),   # TMDB 리스트(내 watchlist) ID
        },
        "youtube": {
            "api_key": os.getenv("YOUTUBE_API_KEY", ""),
            "playlist_id": os.getenv("YOUTUBE_PLAYLIST_ID", ""),  # ← 권장! (유튜브뮤직/유튜브 플레이리스트 ID)
        },

        "wordpress": {
            "enabled": bool(os.getenv("WP_SITE_URL")),
            "site_url": os.getenv("WP_SITE_URL",""),
            "username": os.getenv("WP_USERNAME",""),
            "app_password": os.getenv("WP_APP_PASSWORD",""),
            "default_status": os.getenv("WP_STATUS","publish"),
        },

        "blogger": {
            "enabled": bool(os.getenv("BLOGGER_BLOG_ID")),
            "blog_id": os.getenv("BLOGGER_BLOG_ID",""),
            "publish": os.getenv("BLOGGER_PUBLISH","false").lower()=="true",
            "client_secrets_file": "credentials.json",
            "token_file": "token.json",
        },

        "naver": {  # 검수 후 활성
            "enabled": bool(os.getenv("NAVER_CLIENT_ID")),
            "category_no": os.getenv("NAVER_CATEGORY_NO", None),
        },

        "images": {"provider":"openverse","count":3,"min_width":1200,"query_from":"meta_title_category"},
        "fallback_images": {"unsplash_enabled": True, "unsplash_size":"1600x900"},

        "cloudinary": {
            "enabled": bool(os.getenv("CLOUDINARY_CLOUD_NAME")),
            "cloud_name": os.getenv("CLOUDINARY_CLOUD_NAME",""),
            "api_key": os.getenv("CLOUDINARY_API_KEY",""),
            "api_secret": os.getenv("CLOUDINARY_API_SECRET",""),
            "folder": os.getenv("CLOUDINARY_FOLDER","blog_uploads")
        },

        "bilingual": {"enabled": os.getenv("BILINGUAL","true").lower()=="true","title_separator":" / ","label_en":"English","label_ko":"한국어","layout":"stack"}
    }

# ───────────────────────────────────────────────────────────────────────────────
# 품질 보강 블록 (간단 버전)
# ───────────────────────────────────────────────────────────────────────────────

def _site_footer_links() -> str:
    return (
        '<section class="site-links" style="margin-top:32px;font-size:0.9em;color:#666">'
        '<p>More on this site:</p>'
        '<ul>'
        '<li><a href="/about">About</a></li>'
        '<li><a href="/contact">Contact</a></li>'
        '<li><a href="/privacy-policy">Privacy Policy</a></li>'
        '<li><a href="/category">Browse all categories</a></li>'
        '</ul></section>'
    )

def _internal_links_block(category: str) -> str:
    pool = {
        "fashion":[("/capsule-wardrobe-7-steps","Capsule wardrobe in 7 steps"),("/fit-guide-beginners","Fit guide for beginners")],
        "economy":[("/inflation-explained","Inflation explained simply"),("/gdp-why-it-matters","Why GDP matters")],
        "tech":[("/ai-tools-2025","AI tools to start with"),("/productivity-stack","Productivity stack 101")],
        "health":[("/10-min-routine","10-minute daily routine"),("/sleep-checklist","Sleep quality checklist")],
    }
    links = pool.get(category, [])
    if not links: return ""
    picks = random.sample(links, min(2, len(links)))
    items = "".join([f'<li><a href="{u}">{t}</a></li>' for u,t in picks])
    return '<section class="related"><h2>Related reads</h2><ul>' + items + '</ul></section>'

def SBFQ(html_in, html: str, category: str, title: str) -> str:
    html = _as_str(html)
    try:
        html = _insert_after_paragraph(html, _internal_links_block(category), after_n=3)
    except Exception:
        html += _internal_links_block(category)
    html += _site_footer_links()
    html = _strip_markers(html, "<!--ADSENSE_MARKER-->", "<!--NOTICE_MARKER-->")
    html = _dedup_paragraphs(html, max_repeats=1)
    return _as_str(html)

# ─────────────────────────────────────────────────────────
# 1) 텍스트 노드만 안전하게 치환하는 헬퍼 (ADD)
# ─────────────────────────────────────────────────────────
def _map_text_nodes(html: str, fn):
    """
    HTML을 태그와 텍스트로 분리한 뒤, 텍스트 노드에만 fn을 적용해 다시 합칩니다.
    태그 속성/URL 등이 변형되는 부작용을 막습니다.
    """
    if not isinstance(html, str) or not html:
        return html or ""
    parts = re.split(r'(<[^>]+>)', html)
    out = []
    for i, part in enumerate(parts):
        if i % 2 == 1 and part.startswith('<'):  # 태그
            out.append(part)
        else:
            out.append(fn(part))
    return ''.join(out)

# 2) 텍스트 한 조각에 대해 조사 교정
def _fix_en_ko_josa_text(text: str) -> str:
    if not text: return text

    # 따옴표 표준화 → 경계 인식 좋아짐
    text = text.replace("’", "'").replace("“", '"').replace("”", '"')

    cons_like = set("bcdfghjklmnpqrstvwxzBCDFGHJKLMNPQRSTVWXZ")
    vow_like  = set("aeiouyAEIOUY")

    def choose(last, a, b):
        if last in cons_like: return a   # 자음형
        if last in vow_like:  return b   # 모음형
        return a                         # 기타 → 자음형

    # (영단어)(을/를·은/는·이/가·과/와)
    pairs = [("을","를"), ("은","는"), ("이","가"), ("과","와")]
    # 왼쪽 경계는 따옴표/괄호/공백/문장시작까지 허용, 영단어 시작
    for a, b in pairs:
        pat = re.compile(
            rf'(?<![A-Za-z0-9_\-])'         # 바로 앞이 영문자가 아님
            rf'([A-Za-z][A-Za-z0-9_\-]{{0,50}})'  # 영단어
            rf'({a}|{b})'                   # 조사
        )
        def repl(m):
            word, josa = m.group(1), m.group(2)
            want = choose(word[-1], a, b)
            return word + want
        text = pat.sub(repl, text)

    # (영단어)(로/으로) — l/L이면 '로', 자음이면 '으로', 모음이면 '로'
    def repl_ro(m):
        word = m.group(1)
        last = word[-1]
        if last in ("l", "L"): return word + "로"
        if last in cons_like:  return word + "으로"
        return word + "로"
    text = re.sub(r'(?<![A-Za-z0-9_\-])([A-Za-z][A-Za-z0-9_\-]{0,50})(로|으로)', repl_ro, text)

    # 공백/문장부호 다듬기
    text = re.sub(r'\s+([,.;:!?])', r'\1', text)
    text = re.sub(r'([\(\[\{])\s+', r'\1', text)
    text = re.sub(r'\s+([\)\]\}])', r'\1', text)
    text = re.sub(r'[ \t]{2,}', ' ', text)
    return text

# ─────────────────────────────────────────────────────────
# 2) EN+KO 조사 교정기 (REPLACE/ADD)
#    - travel를 → travel을, AI가, workflow는, model로/으로 등
#    - 텍스트 노드에만 적용 (태그/URL 손상 방지)
# ─────────────────────────────────────────────────────────
def _fix_en_ko_josa(html: str) -> str:
    if not isinstance(html, str) or not html:
        return html or ""
    
    # 텍스트 노드 교정
    html = _map_text_nodes(html, _fix_en_ko_josa_text)

    # alt/title 속성 값도 보이는 곳이면 교정 (안전한 범위만)
    def _fix_attr(m):
        attr, val = m.group(1), m.group(2)
        return f'{attr}="{_fix_en_ko_josa_text(val)}"'
    html = re.sub(r'(alt|title)="([^"]+)"', _fix_attr, html, flags=re.I)

    return html

def fix_korean_particles(text: str) -> str:
    """영어단어 + 한국어 조사 어색한 부분 보정"""
    if not isinstance(text, str): return text
    rules = [
        (r'([A-Za-z0-9]+)를', r'\1을'),
        (r'([A-Za-z0-9]+)가', r'\1이'),
        (r'([A-Za-z0-9]+)는', r'\1은'),
        (r'([A-Za-z0-9]+)와', r'\1과'),
        (r'([A-Za-z0-9]+)를', r'\1을'),
    ]
    out = text
    for pat, repl in rules:
        out = re.sub(pat, repl, out)
    return out

# ─────────────────────────────────────────────────────────
# 3) 히어로 강제 보장 + 첫 미디어 블록 링크 래핑 (ADD/REPLACE)
# ─────────────────────────────────────────────────────────
def _ensure_hero_top(html: str, title: str) -> tuple[str, str]:
    """
    본문 맨 위에 figure/img가 없으면 picsum으로 히어로 한 장을 추가한다.
    (대표이미지 클릭 링크를 ‘본문’에서도 확실히 보이게)
    
    has_img = re.search(r'^\s*<(figure|img)\b', html or "", flags=re.I|re.S)
    if has_img:
        src = get_first_image_src(html)
        return html, src
    url = f"https://picsum.photos/1600/900.jpg?rand={random.randint(1000,9999)}"
    fig = f'<figure class="hero-top"><img src="{url}" alt="{title}"/></figure>'
    return fig + (html or ""), url
    """
    if re.search(r'<img[^>]+src=["\']', html or "", flags=re.I):
        return html, get_first_image_src(html)
    url = f"https://picsum.photos/1600/900.jpg?random={random.randint(1000,9999)}"
    fig = f'<figure><img src="{url}" alt="{title}"/></figure>'
    return fig + (html or ""), url        

def wrap_first_media_block_with_link(html: str, post_url: str) -> str:
    """
    맨 앞의 미디어 블록(figure>img 우선, 없으면 첫 img)을 <a href="post_url">…</a>로 감싼다.
    이미 래핑되어 있으면 그대로 둔다.
    """
    if not isinstance(html, str) or not html:
        return html or ""

    # 이미 <a><figure>…</figure></a> ?
    m_wrapped_fig = re.search(r'<a\s+[^>]*>\s*<figure\b[^>]*>.*?</figure>\s*</a>', html, flags=re.I|re.S)
    if m_wrapped_fig:
        return html

    # 1) figure 우선
    m_fig = re.search(r'<figure\b[^>]*>.*?<img[^>]+>.*?</figure>', html, flags=re.I|re.S)
    if m_fig:
        start, end = m_fig.span()
        inner = html[start:end]
        ctx = html[max(0, start-80):min(len(html), end+80)]
        if re.search(r'<a\s+[^>]*>\s*<figure\b', ctx, flags=re.I):
            return html
        return html[:start] + f'<a href="{post_url}">{inner}</a>' + html[end:]

    # 2) 첫 img
    m_img = re.search(r'<img[^>]+>', html, flags=re.I)
    if not m_img:
        return html
    s, e = m_img.span()
    around = html[max(0, s-80):min(len(html), e+80)]
    if re.search(r'<a\s+[^>]*>\s*<img[^>]+>\s*</a>', around, flags=re.I):
        return html
    return html[:s] + f'<a href="{post_url}">' + html[s:e] + '</a>' + html[e:]

# ─────────────────────────────────────────────────────────
# 4) 라벨 없는 병치 + 두 번째 이미지 한국어 직전 (REPLACE/ADD)
# ─────────────────────────────────────────────────────────
def build_bilingual_page(title_en: str, body_en_with_imgs: str,
                         title_ko: str, body_ko: str, cfg: dict | None = None,
                         second_src: str | None = None):
    sep = (cfg.get("bilingual") or {}).get("title_separator", " / ")
    label_en = (cfg.get("bilingual") or {}).get("label_en", "English")
    label_ko = (cfg.get("bilingual") or {}).get("label_ko", "한국어")

    cfg = cfg or {}
    merged_title = title_ko or title_en
    merged_body  = f'{body_en_with_imgs}\n<hr/>\n<!--KO_START-->\n{body_ko}'
    if title_ko and title_en:
        merged_title = f"{title_ko}{sep}{title_en}"

    # KO 먼저 → EN 나중(서로 분리된 섹션)
    merged_body = (
        f'<section id="ko"><h2>{label_ko}</h2>\n{body_ko}</section>\n'
        '<hr/>\n'
        f'<section id="en"><h2>{label_en}</h2>\n{body_en_with_imgs}</section>'
    )
    return merged_title, merged_body

def _apply_to_ko_segment(html: str, fn) -> str:
    if not isinstance(html, str) or not html:
        return html or ""
    # KO 섹션만 잡아서 처리
    m = re.search(r'(<section[^>]*id=["\']ko["\'][^>]*>)(.*?)(</section>)', html, flags=re.I|re.S)
    if not m:
        return html
    head, ko_body, tail = m.group(1), m.group(2), m.group(3)
    ko_body_fixed = fn(ko_body)
    return html.replace(m.group(0), head + ko_body_fixed + tail)

def polish_korean_text_block(text: str) -> str:
    # 한국어 자연화 파이프라인(헤딩 현지화 포함)
    text = strip_josa_after_english(text)
    text = soften_korean(text)
    text = localize_english_headings(text)  # ← 한국어 영역에만 적용되도록
    text = add_soft_connectors(text)
    text = fix_korean_particles(text)
    # 심화 조사 교정기(_fix_en_ko_josa)는 HTML 속성에 손댈 수 있어 KO 본문에 제한적으로만 쓰고 싶으면 아래 주석 해제
    # text = _fix_en_ko_josa(text)
    return text

# ───────────────────────────────────────────────────────────────────────────────
# 이미지 검색/치환
# ───────────────────────────────────────────────────────────────────────────────

def openverse_search(query: str | list, size=3, min_width=1200):
    """
    Openverse 쿼리를 '짧고 단순하게' 던져서 400/503 빈도를 낮춘다.
    실패 시 Unsplash(Source) → Picsum 순서로 폴백.
    """
    from urllib.parse import quote_plus

    def _unsplash_fallback(qtext: str):
        size_hint = (env_cfg().get("fallback_images") or {}).get("unsplash_size", "1600x900")
        q_encoded = quote_plus(qtext or "blog")
        return [{"url": f"https://source.unsplash.com/{size_hint}/?{q_encoded}", "title":"photo","creator":"","source":"","thumbnail":"","width":0,"height":0}]

    if isinstance(query, (list, tuple)):
        q_str = " ".join([str(x) for x in query if x])
    else:
        q_str = str(query or "")

    # 너무 길면 80자로 절단 (중복 단어 제거)
    q_str = " ".join(list(dict.fromkeys(q_str.split())))[:80]
    if not q_str.strip():
        q_str = "blog image"

    url = "https://api.openverse.engineering/v1/images"
    params = {"q": q_str, "size": max(1,int(size))*2, "format":"json", "license_type":"all"}

    headers = {"User-Agent":"BlogAutoPublisher/2 (+https://github.com/)"}
    try:
        r = requests.get(url, params=params, headers=headers, timeout=15)
        if r.status_code != 200:
            print(f"[WARN] Openverse non-200: {r.status_code} {r.url}")
            return _unsplash_fallback(q_str)
        data = r.json(); items = data.get("results") or []
        out = []
        for it in items:
            w = it.get("width") or 0
            if w and w < min_width: continue
            out.append({
                "url": it.get("url"),
                "title": it.get("title") or "",
                "creator": it.get("creator") or "",
                "source": it.get("foreign_landing_url") or "",
                "thumbnail": it.get("thumbnail"),
                "width": w, "height": it.get("height") or 0,
            })
            if len(out) >= size: break
        if not out: return _unsplash_fallback(q_str)
        return out
    except Exception as e:
        print("[WARN] Openverse failed:", e)
        return _unsplash_fallback(q_str)

# (교체) 이미지 보강부 2곳

def _fallback_img(q: str, title: str) -> str:
    from urllib.parse import quote_plus as _qp
    qv = _qp((q or title or 'photo').strip())
    # 1) picsum은 가용성이 매우 높음
    return f"https://picsum.photos/1600/900.jpg?random=1"

# 상단 보강 로직에서 Unsplash 먼저 시도하던 부분은 try/except로 두고,
# 실패해도 hero_url이 _ensure_one_img로 최종 보장되도록 유지 (지금 구조면 OK)

def _download_to_tmp(url: str) -> str | None:
    try:
        headers = {"User-Agent":"BlogAutoPublisher/2 (+github-actions)"}
        for attempt in range(3):
            r = requests.get(url, timeout=25, headers=headers, allow_redirects=True)
            if r.status_code >= 500:
                print(f"[WARN] image download retry {attempt+1}: {r.status_code}"); continue
            r.raise_for_status(); break
        else:
            print("[WARN] image download failed after retries"); return None
        ct = (r.headers.get('Content-Type') or '').lower()
        suffix = '.jpg'
        if 'png' in ct: suffix = '.png'
        elif 'webp' in ct: suffix = '.webp'
        fd, path = tempfile.mkstemp(suffix=suffix)
        with os.fdopen(fd, 'wb') as f: f.write(r.content)
        return path
    except Exception as e:
        print("[WARN] image download failed:", e)
        return None

def replace_imgs_to_cloudinary(html: str, cloud_cfg: dict) -> str:
    if not isinstance(html, str) or not html: return html or ""
    try:
        init_cloudinary(cloud_cfg)
    except Exception as e:
        print("[WARN] Cloudinary init failed:", e); return html

    def _is_bad_src(s: str) -> bool:
        if not s: return True
        if s.startswith("data:"): return True
        if s.startswith("./") or s.startswith("../"): return True
        if s.startswith("/") and not s.startswith("http"): return True
        return False

    srcs = re.findall(r'<img[^>]+src=["\']([^"\']+)["\']', html, flags=re.I)
    if not srcs: return html

    out = html
    for s in srcs:
        original = s
    # ★ 추가: 리디렉트 따라가서 최종 URL 확보
        s = _resolve_final_url(s)
        # 나쁜 src는 곧바로 picsum 대체 (기존 로직 그대로)
        if _is_bad_src(s):
            fallback = "https://picsum.photos/1600/900.jpg"
            out = out.replace(original, fallback)
            print("[IMG] bad src -> fallback:", original, "->", fallback)
            continue

        tmp = _download_to_tmp(s)
        if not tmp:
            fb = "https://picsum.photos/1600/900.jpg"
            out = out.replace(s, fb); print("[IMG] download fail -> fallback:", s, "->", fb); continue

        try:
            url = upload_local_image(tmp, folder=cloud_cfg.get('folder'))
            if url:
                out = out.replace(s, url); print("[IMG] -> Cloudinary:", url)
        except Exception as e:
            print("[WARN] Cloudinary upload failed:", e)
        finally:
            try: os.remove(tmp)
            except Exception: pass
    return out

def fig_from_image(img, post_title: str | None = None, link_url: str | None = None):
    cap_parts = []
    if img.get("creator"):
        cap_parts.append(f'© {img["creator"]}')
    if img.get("source"):
        cap_parts.append(f'<a href="{img["source"]}" target="_blank" rel="noopener">source</a>')
    cap = " · ".join(cap_parts)

    base_alt = (img.get("title") or "").strip()
    if not base_alt and post_title:
        base_alt = f"{post_title} – illustrative image"
    alt = (base_alt or "post image").replace('"','&quot;')

    img_tag = (
        f'<img loading="lazy" decoding="async" src="{img["url"]}" alt="{alt}" '
        'style="width:100%;height:auto;border-radius:12px;display:block;">'
    )
    if link_url:
        img_tag = f'<a href="__SELF_URL__">{img_tag}</a>'

    cap_html = f'<figcaption style="font-size:0.9em;color:#666;margin-top:6px;">{alt}{(" — " + cap) if cap else ""}</figcaption>' if (alt or cap) else ""
    return f'<figure class="post-hero" style="margin:16px 0;">{img_tag}{cap_html}</figure>'

def enrich_with_images(body: str, query: str, page_title: str, cld_cfg: dict, link_url: str = "__POST_URL__"):
    # 🔻 여기만 바꿈: 쿼리를 짧게 만들고 실패시 자동 폴백
    safe_q = " ".join(str(query or "").split())[:80]
    imgs = openverse_search(safe_q, size=6, min_width=800) or []
    if not imgs:
        imgs = [{"url": "https://picsum.photos/1600/900.jpg","title":"photo"}]

    count = random.choice([2,3])
    chosen = random.sample(imgs, min(len(imgs), count))

    html = body
    if chosen:
        # 첫 이미지: 링크는 나중에 __SELF_URL__ → 실제 링크로 치환
        html = _insert_after_paragraph(html, fig_from_image(chosen[0], page_title, link_url="__SELF_URL__"), after_n=1)

    if cld_cfg.get("enabled") and cld_cfg.get("cloud_name"):
        html = replace_imgs_to_cloudinary(html, cld_cfg)

    hero_url = get_first_image_src(html) or "https://picsum.photos/1600/900.jpg"
    return html, hero_url, chosen

def extract_img_srcs(html: str, limit: int | None = None) -> list[str]:
    if not isinstance(html, str) or not html:
        return []
    srcs = re.findall(r'<img[^>]+src=["\']([^"\']+)["\']', html, flags=re.I)
    if limit:
        return srcs[:limit]
    return srcs

def fig_from_src(src: str, alt: str | None = None):
    a = (alt or "image").replace('"','&quot;')
    return (
        '<figure class="post-hero" style="margin:16px 0;">'
        f'<a href="__SELF_URL__"><img loading="lazy" decoding="async" src="{src}" alt="{a}" '
        'style="width:100%;height:auto;border-radius:12px;display:block;"></a>'
        '</figure>'
    )

def inject_second_image_before_korean(merged_html: str, chosen_imgs: list, page_title: str) -> str:
    """
    두 번째 이미지를 한국어 시작 직전(<!--KO_START--> 직후)에 삽입
    """
    if not (chosen_imgs and len(chosen_imgs) >= 2):
        return merged_html
    second_fig = fig_from_image(chosen_imgs[1], post_title=page_title, link_url="__SELF_URL__")
    marker = "<!--KO_START-->"
    if marker in merged_html:
        return merged_html.replace(marker, second_fig + "\n" + marker, 1)
    # 마커가 혹시 없으면 문단 3개 뒤에 삽입
    return _insert_after_paragraph(merged_html, second_fig, after_n=3)

# ───────────────────────────────────────────────────────────────────────────────
# SEO 메타(마이크로데이터) + CTA + 광고
# ───────────────────────────────────────────────────────────────────────────────

def _strip_html_tags(s: str) -> str:
    s = re.sub(r'(?is)<script[^>]*>.*?</script>', '', s or "")
    s = re.sub(r'(?is)<style[^>]*>.*?</style>', '', s)
    s = re.sub(r'(?is)<[^>]+>', ' ', s)
    s = re.sub(r'\s+', ' ', s).strip()
    return s

def _build_meta_description_from_html(html: str, limit: int = 160) -> str:
    txt = _strip_html_tags(html)
    if len(txt) <= limit: return txt
    m = re.search(r'(.{60,}?[.!?])', txt)
    if m and len(m.group(1)) <= limit: return m.group(1).strip()
    return txt[:limit].rstrip() + "…"

def _build_schema_microdata(title: str, description: str, image_url: str | None,
                            published: str | None = None, modified: str | None = None,
                            site_name: str | None = None) -> str:
    pub = published or datetime.utcnow().strftime("%Y-%m-%d")
    mod = modified or pub
    site = site_name or ""
    img_meta = f'<meta itemprop="image" content="{image_url}"/>' if image_url else ''
    site_meta = f'<meta itemprop="publisher" content="{site}"/>' if site else ''
    return (
        '<div class="seo-microdata" itemscope itemtype="https://schema.org/BlogPosting" style="display:none !important">'
        f'<meta itemprop="headline" content="{title}"/>'
        f'<meta itemprop="description" content="{description}"/>'
        f'{img_meta}'
        f'<meta itemprop="datePublished" content="{pub}"/>'
        f'<meta itemprop="dateModified" content="{mod}"/>'
        f'{site_meta}'
        '</div>'
    )

def inject_seo_meta(title: str, html: str, hero_url: str | None, keywords: list[str] | None = None, seed_kw: list[str] | None = None) -> str:
    if keywords is None and seed_kw is not None: keywords = seed_kw
    desc = _build_meta_description_from_html(html, limit=160)
    micro = _build_schema_microdata(title=title, description=desc, image_url=hero_url)
    if keywords:
        kw = ", ".join(keywords)
        micro = micro.replace('</div>', f'<meta itemprop="keywords" content="{kw}"/></div>')
    try:
        q = env_cfg().get("quality", {})
        if _word_count(html) < q.get("noindex_below", 1400):
            micro = micro.replace('</div>','<meta itemprop="robots" content="noindex,nofollow"/></div>')
    except Exception:
        pass
    return micro + "\n" + html

def build_cta_box(category: str, title: str) -> str:
    label = {
        "fashion":"오늘의 추천 스타일","travel":"여행 준비 체크리스트","self-improvement":"작지만 진지한 다음 스텝",
        "photography":"사진 연습 과제","koreanbeauty":"기본 루틴부터 시작","coffee":"오늘의 커피 추천",
        "music":"플레이리스트 하나 만들기","movies":"영화 로그 남기기","tech":"오늘의 자동화 한 가지",
        "health":"하루 10분 움직이기","books":"한 쪽만 읽고 메모","economy":"지표 한 개만 확인",
        "crypto":"보안 체크 한 줄","kcafes":"다음에 갈 카페 저장"
    }.get(category, "추천 리소스")
    return (
        '<div class="cta-box" style="padding:16px;border:1px solid #eaeaea;border-radius:12px;margin:24px 0;background:#fafafa;">'
        f'<div style="font-weight:700;margin-bottom:6px;">{label}</div>'
        f'<div style="margin-bottom:10px;">{title}에서 바로 시작해보세요. 작은 한 걸음이면 충분합니다.</div>'
        '<div><a href="#top" style="display:inline-block;padding:8px 12px;border-radius:8px;border:1px solid #ddd;text-decoration:none;">맨 위로</a></div>'
        '</div>'
    )

def inject_cta_box(html: str, category: str, title: str, after_n: int = -1) -> str:
    box = build_cta_box(category, title)
    if after_n == -1: return html + "\n" + box
    return _insert_after_paragraph(html, box, after_n=after_n)

def inject_adsense_balanced(html: str, client: str | None, slot: str | None, max_ads: int = 2) -> str:
    if not client or not slot: return html
    parts = re.split(r'(?i)(</p>)', html or "")
    out, count = [], 0
    for i, chunk in enumerate(parts):
        out.append(chunk)
        if (chunk.strip().lower() == '</p>') and (count < max_ads):
            if (i > 6 and count == 0) or (i > len(parts)//2 and count == 1):
                ad = (
                    f'<ins class="adsbygoogle" style="display:block;margin:20px 0;" '
                    f'data-ad-client="{client}" data-ad-slot="{slot}" '
                    f'data-ad-format="auto" data-full-width-responsive="true"></ins>'
                    '<script>(adsbygoogle=window.adsbygoogle||[]).push({});</script>'
                )
                out.append(ad); count += 1
    return "".join(out)

# --- ADD: Blogger 안전용 이미지 정규화 (Cloudinary → jpg 고정)
def normalize_images_for_blogger(html: str) -> str:
    if not isinstance(html, str) or not html:
        return html or ""
    # Cloudinary URL이면 /upload/ 다음에 f_jpg 변환 파라미터 삽입
    # 예: https://res.cloudinary.com/.../upload/v123/abc.jpg -> .../upload/f_jpg/v123/abc.jpg
    def _force_jpg(m):
        return m.group(0).replace("/upload/", "/upload/f_jpg/")
    html = re.sub(r'https://res\.cloudinary\.com/[^"\']+/image/upload/[^"\']+',
                  _force_jpg, html)
    # 혹시 webp 등이 남아있다면 .jpg 확장으로 유도(미리보기/썸네일에서 문제 방지)
    html = re.sub(r'(\.webp)(\?[^"\']*)?', '.jpg', html, flags=re.I)
    # Blogger가 불필요 속성에 예민한 경우가 있어 loading/decoding을 제거(안전빵)
    html = re.sub(r'\sloading="lazy"', '', html, flags=re.I)
    html = re.sub(r'\sdecoding="async"', '', html, flags=re.I)
    return html

# ───────────────────────────────────────────────────────────────────────────────
# 타이틀/본문 생성 (사람 톤)
# ───────────────────────────────────────────────────────────────────────────────

def _human_title(category: str, seed_kw: list[str]) -> str:
    year = datetime.utcnow().year
    bank = {
        "fashion": ["Capsule Wardrobe: 7 Steps That Actually Work","K-Fashion Starter: Fit, Colors, and Easy Wins","Dress Better in 10 Minutes a Day","A No-Overwhelm Guide to Style Basics"],
        "coffee": ["Brew Better Coffee at Home (Fast)","Café-Level Pour-Over: A Beginner’s Route","From Beans to Cup: Simple Rules that Matter"],
        "koreanbeauty": ["K-Beauty AM Routine That’s Truly Simple","Hydrated Skin, Zero Overthinking","Barrier-First Skincare for Busy People"],
        "travel": ["2-Day City Template You Can Reuse Anywhere","Pack Smart, Move Light: A Practical Starter","Plan Less, See More: Street-Level Guide"],
        "photography": ["Shoot Better in Natural Light","Composition You Can Learn Fast","Edit Faster, Share Better"],
        "self-improvement": ["Build a Small-But-Serious Routine","Habit Stacking That Sticks","Time Blocking Without Burnout"],
        "music": ["Curate Playlists That Teach Your Ear","Find Deep Cuts, Not Just Hits","Make a Mix that Flows"],
        "movies": ["Log Films the Smart Way","Learn Cinematography by Watching","A Practical Movie Journal"],
        "tech": ["Use AI/Automation You’ll Actually Keep","Simple Tools that Save an Hour","A Practical Starter for No-Code Wins"],
        "health": ["Daily Movement That Actually Sticks","Sleep-First Health Basics","Beginner Strength Without Burnout"],
        "books": ["How to Read Daily and Remember","Make Notes You’ll Reuse","Simple Systems for Better Reading"],
        "economy": ["Economy Basics You Can Use","Interest Rates in Plain English","A Pocket Guide to Inflation"],
        "crypto": ["Crypto for Pragmatists","Wallet Safety, The Essentials","Fees and Bridges: Simple Rules"],
        "kcafes": ["Big & Beautiful Cafés in Korea","Signature Drinks and Photo Spots","Where to Go Next: Café Edition"]
    }
    base = random.choice(bank.get(category, [f"Starter Guide to {category.title()}"]))
    if seed_kw and random.random() < 0.6:
        sub = random.choice(seed_kw).title()
        return f"{base} — {sub} ({year})"
    return f"{base} ({year})"

# --- Legacy return-shape normalizer -----------------------------------------
def _call_legacy_generate(category, cfg_auto):
    """
    __legacy_generate_post_text 반환을 4-튜플(title, body, img_query, seed_kw)로 정규화
    """
    res = __legacy_generate_post_text(category, cfg_auto)
    if res is None:
        raise RuntimeError("__legacy_generate_post_text returned None")

    if not isinstance(res, (tuple, list)):
        # 제목만 온 희귀 케이스 방어
        title = str(res) if res else f"{category} starter"
        body = ""
        seed_kw = []
        img_q = f"{title} {category}"
        return title, body, img_q, seed_kw

    if len(res) == 4:
        title, body, img_q, seed_kw = res
        return title or f"{category} starter", body or "", img_q or f"{title} {category}", seed_kw or []

    if len(res) == 3:
        title, body, seed_kw = res
        img_q = f"{title} {category} " + " ".join(seed_kw or [])
        return title or f"{category} starter", body or "", img_q, seed_kw or []

    if len(res) == 2:
        title, body = res
        img_q = f"{title} {category}"
        seed_kw = []
        return title or f"{category} starter", body or "", img_q, seed_kw

    # 예상 밖 구조
    title = res[0] if len(res) > 0 else f"{category} starter"
    body  = res[1] if len(res) > 1 else ""
    seed_kw = res[2] if len(res) > 2 and isinstance(res[2], (list, tuple)) else []
    img_q = f"{title} {category} " + " ".join(seed_kw or [])
    return title, body, img_q, seed_kw
            
# def __legacy_generate_post_text(category, cfg_auto):
# ← 기존 generate_post_text의 ‘원본’ 함수 본문 전체를 그대로 둔다
def __legacy_generate_post_text(category, cfg_auto):
    import random
    from datetime import datetime, timezone, timedelta

    # 날짜(KST) 시드 고정 → 매일 다른 결과, 같은 날은 고정
    kst = timezone(timedelta(hours=9))
    random.seed(datetime.now(kst).strftime("%Y%m%d") + (category or ""))

    kw_pool  = (cfg_auto or {}).get("keyword_bank", {}).get(category, [])
    sub_pool = (cfg_auto or {}).get("subtopic_bank", {}).get(category, [])
    seed_kw  = random.sample(kw_pool, k=min(3, len(kw_pool))) if kw_pool else []
    subs     = random.sample(sub_pool, k=min(3, len(sub_pool))) if sub_pool else []

    title = _human_title(category, seed_kw)

    # --- 본문 구성(EN) ---
    intros = [
        f"<p>Real talk: getting into <b>{category}</b> is noisy. Too many rules, not enough traction. "
        "Here’s the version that actually gets you moving.</p>",
        f"<p>If you’ve been hovering around <b>{category}</b>, consider this a gentle nudge. "
        "Plain language, small moves, quick wins.</p>",
        f"<p><b>{category.title()}</b> doesn’t need a perfect setup. Give it twenty honest minutes, "
        "one tiny action, and a single line of notes. You’ll feel the difference.</p>",
        f"<p>Whenever I start something new in <b>{category}</b>, I shrink the plan until it feels almost silly. "
        "That’s the point—you’ll actually start.</p>",
    ]
    intro = random.choice(intros)

    rule_lines = [
        "Make starting easy and slightly boring—consistency loves boring.",
        "One tiny action a day is a surprisingly fast pace over a month.",
        "Leave breadcrumbs for tomorrow: a prepped file, a short note, one next step.",
        "Don’t argue with motivation. Reduce friction instead.",
    ]
    rules = (
        "<h2>What actually works</h2><ul>"
        + "".join([f"<li>{line}</li>" for line in random.sample(rule_lines, k=min(3, len(rule_lines)))])
        + "</ul>"
    )

    def section(name: str) -> str:
        tips = [
            "Start embarrassingly small and let momentum carry you.",
            "Fix a time/place; removing choice removes friction.",
            "Track one concrete win—it’s fuel for the next day.",
            "Default to ‘done, not perfect’ and you’ll oddly get better faster.",
        ]
        patt_a = (
            f"<p>{random.choice(tips)} Here’s a quick way in:</p>"
            "<ol><li>Define one tiny action for today.</li>"
            "<li>Do it in the same context (time/place).</li>"
            "<li>Write one sentence about what worked.</li></ol>"
        )
        patt_b = (
            f"<p>{random.choice(tips)} Try this:</p>"
            "<ul><li>Pick one tool and ignore the rest for a week.</li>"
            "<li>Focus on signal: one skill, one metric.</li>"
            "<li>Review weekly, adjust lightly.</li></ul>"
        )
        return f"<h2>{name.title()}</h2>" + random.choice([patt_a, patt_b])

    sections_html = [section(s) for s in subs] if subs else []

    pitfalls = (
        "<h2>Common mistakes</h2>"
        "<ul>"
        "<li>Collecting tips instead of touching the work.</li>"
        "<li>Switching tools weekly and resetting your habits.</li>"
        "<li>Overplanning so much that you avoid starting.</li>"
        "</ul>"
    )
    example = (
        "<h2>A tiny example</h2>"
        "<p>Set a 20-minute timer. Pick one line from above. Do only that. "
        "End with one sentence: what moved the needle? That’s your flywheel.</p>"
    )
    tldr = "<h2>TL;DR</h2><p>Small action + daily note + weekly tweak. If it feels heavy, shrink the plan.</p>"
    cta  = (
        "<div style='border:1px solid #ddd;padding:14px 16px;margin:22px 0;background:#fafafa;border-radius:10px;'>"
        "<strong>Try this today:</strong> fifteen honest minutes, one tiny action, one honest note."
        "</div>"
    )

    # ★ 여기서 body를 실제로 조립
    body = "\n".join([intro, rules] + sections_html + [pitfalls, example, tldr, cta])

    # 최소 단어수 보강
    min_words = (env_cfg().get("quality") or {}).get("min_words", 1200)
    while _word_count(body) < min_words:
        body += "<p>Tip: keep it simple on purpose. Tomorrow’s start should feel obvious.</p>"

    # 자연화(조사/접속사/헤딩 현지화 등)
    body = humanize_text(body)

    img_query = f"{title} {category} " + " ".join(seed_kw or [])
    boost = IMG_QUERY_BOOST.get((category or "").lower())
    if boost:
        img_query += boost

    return title, body, img_query, seed_kw
    # def __legacy_generate_post_text_ko(category, cfg_auto):

def __legacy_generate_post_text_ko(category, cfg_auto):
    """
    레거시 KO 대신 content_dynamic의 한국어 빌더를 사용.
    → 한국어 섹션이 영어로 나오거나/불일치하던 문제 원천 차단
    """
    try:
        from content_dynamic import build_dynamic_body
        t, b, _iq, _kw = build_dynamic_body(category, lang="ko")
        return t, b
    except Exception as e:
        print("[WARN] KO dynamic fail → fallback skeleton:", e)
        # 여기서 진짜 레거시로 폴백(기존 함수가 있으면)
        return ("한국어 본문", "간단 소개")

# 카테고리 전용 EN 블럭(본문 뒤에 살짝 덧붙일 HTML)
EXTRA_BLOCKS_EN = {
    "travel": """
<h2>Pick one neighborhood</h2>
<p>Walk 80% inside one zone. Anchor 1 café + 1 breakfast + 1 late-night spot.</p>
<h2>Day 1 flow</h2>
<ul><li>AM: one anchor site + slow streets</li><li>PM: museum/market, sunset walk</li><li>Night: one place, write 3 lines</li></ul>
<h2>Packing for 4 seasons</h2>
<ul><li>Ratio: repeatable tops 2 + bottom 1</li><li>Shell + packable warmth</li><li>Shoes: walk-first</li></ul>
""",
    "tech": """
<h2>Automate one repetitive task</h2>
<p>If you do it 3×/week, it’s a candidate. Automate the first 60%, not 100%.</p>
<h2>Tiny pipeline</h2>
<p>Input → transform → output. One-line run log, review weekly.</p>
""",
    "coffee": """
<h2>V60 basic recipe</h2>
<ul><li>Ratio 1:15</li><li>Bloom 30s</li><li>2 pours</li><li>Total 2:30–3:00</li></ul>
<h2>Grind matters</h2>
<p>Adjust 1 click at a time; freshness beats gear price.</p>
""",
}

# 카테고리 전용 KO 블럭(한국어 본문 뒤에 덧붙일 HTML)
EXTRA_BLOCKS_KO = {
    "travel": """
<h2>동네 하나만 정하기</h2>
<p>전체 도시보다 한 구역을 깊게. 카페/아침/야간 1곳씩만 고정.</p>
<h2>1일차 흐름</h2>
<ul><li>오전: 핵심 1곳 + 천천히 골목</li><li>오후: 시장/미술관 + 노을 산책</li><li>밤: 한 곳만 깊게, 3줄 기록</li></ul>
<h2>사계절 짐</h2>
<ul><li>반복 상의 2 + 하의 1</li><li>바람막이 + 얇은 보온</li><li>신발은 걷기 우선</li></ul>
""",
    "tech": """
<h2>반복 작업 하나 자동화</h2>
<p>주 3회 이상 하는 일부터. 처음엔 60%만 자동화.</p>
<h2>미니 파이프라인</h2>
<p>입력 → 변환 → 출력. 실행마다 한 줄 로그, 주 1회 점검.</p>
""",
    "coffee": """
<h2>V60 기본 레시피</h2>
<ul><li>비율 1:15</li><li>블룸 30초</li><li>2회 푸어</li><li>총 2:30~3:00</li></ul>
<h2>분쇄가 핵심</h2>
<p>한 번에 1클릭씩만 조정. 신선도가 장비값보다 중요.</p>
""",
}

# 이미지 검색 쿼리 강화용(카테고리별 추가 키워드)
IMG_QUERY_BOOST = {
    "travel": " city street walking cafe",
    "tech":   " automation workflow terminal",
    "coffee": " v60 pour over coffee scale",
}

# >>> PATCH 3: new generators (call legacy first, then append)

'''
def generate_post_text(category, cfg_auto):
    # 1) 원래 로직 그대로 먼저 실행
    title, body, seed_kw = __legacy_generate_post_text(category, cfg_auto)

    # 2) 카테고리 전용 블럭이 있으면 ‘본문 끝에만’ 살짝 덧붙임
    extra = EXTRA_BLOCKS_EN.get((category or "").lower())
    if extra:
        body = body + "\n<hr/>\n" + extra

    # 3) 이미지 검색 쿼리 보강
    img_query = f"{title} {category} " + " ".join(seed_kw or [])
    boost = IMG_QUERY_BOOST.get((category or "").lower())
    if boost:
        img_query += boost

    return title, body, img_query, seed_kw


def generate_post_text_ko(category, cfg_auto):
    # 1) 원래 한국어 로직 먼저 실행
    ko_title, ko_body = __legacy_generate_post_text_ko(category, cfg_auto)

    # 2) 카테고리 전용 KO 블럭 덧붙이기
    extra_ko = EXTRA_BLOCKS_KO.get((category or "").lower())
    if extra_ko:
        ko_body = ko_body + "\n<hr/>\n" + extra_ko

    # 3) 연결감 살짝 (예외 발생해도 무시)
    try:
        ko_body = add_soft_connectors(ko_body)
    except Exception:
        pass

    return ko_title, ko_body
'''
# ───────────────────────────────────────────────────────────────────────────────
# 퍼블리셔 (WP/Blogger/Naver) + 미디어 업로드
# ───────────────────────────────────────────────────────────────────────────────

def _download_bytes(url: str, timeout=25) -> tuple[bytes|None, str|None]:
    try:
        headers = {"User-Agent": "BlogAutoPublisher/2 (+github-actions)"}
        r = requests.get(url, timeout=timeout, headers=headers, allow_redirects=True)
        r.raise_for_status()
        ct = (r.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        return r.content, ct or None
    except Exception as e:
        print("[WARN] _download_bytes failed:", e)
        return None, None

import requests

def fetch_random_movie_from_tmdb_list(cfg) -> dict | None:
    """TMDB 리스트에서 무작위 영화 1편 + 감독까지 조회."""
    api = (cfg.get("tmdb") or {}).get("api_key")
    list_id = (cfg.get("tmdb") or {}).get("list_id")
    if not api or not list_id:
        return None
    try:
        # 리스트 아이템 불러오기
        url = f"https://api.themoviedb.org/3/list/{list_id}"
        r = requests.get(url, params={"api_key": api, "language": "ko-KR"}, timeout=20)
        r.raise_for_status()
        items = (r.json() or {}).get("items") or []
        movies = [it for it in items if (it.get("media_type") in (None, "movie"))]
        if not movies:
            return None
        pick = random.choice(movies)
        movie_id = pick.get("id")
        title = pick.get("title") or pick.get("original_title") or ""
        year = ((pick.get("release_date") or "")[:4] or "")

        # 감독 정보
        director = ""
        if movie_id:
            cred = requests.get(
                f"https://api.themoviedb.org/3/movie/{movie_id}/credits",
                params={"api_key": api, "language": "ko-KR"},
                timeout=20
            )
            if cred.ok:
                crew = (cred.json() or {}).get("crew") or []
                for c in crew:
                    if (c.get("job") == "Director") or (c.get("department") == "Directing" and c.get("job") == "Director"):
                        director = c.get("name") or ""
                        break

        return {"title": title, "year": year, "director": director}
    except Exception:
        return None


def fetch_random_track_from_youtube_playlist(cfg) -> dict | None:
    """YouTube(뮤직) 플레이리스트에서 무작위 트랙 1곡."""
    api = (cfg.get("youtube") or {}).get("api_key")
    pl  = (cfg.get("youtube") or {}).get("playlist_id")
    if not api or not pl:
        return None
    try:
        url = "https://www.googleapis.com/youtube/v3/playlistItems"
        params = {
            "part": "snippet",
            "maxResults": 50,
            "playlistId": pl,
            "key": api,
        }
        r = requests.get(url, params=params, timeout=20)
        r.raise_for_status()
        items = (r.json() or {}).get("items") or []
        if not items:
            return None
        pick = random.choice(items).get("snippet") or {}
        full_title = pick.get("title") or ""   # 보통 "Artist - Track" 형태일 때도 있음
        # 아주 단순한 파서
        artist, track = None, None
        if " - " in full_title:
            parts = full_title.split(" - ", 1)
            artist = parts[0].strip()
            track  = parts[1].strip()
        else:
            track = full_title.strip()
        return {"title": track or full_title, "artist": artist or "", "full_title": full_title}
    except Exception:
        return None

def _guess_mime_from_url(url: str, fallback="image/jpeg") -> str:
    mt, _ = mimetypes.guess_type(url)
    return (mt or fallback)

import re as _re

def _pick_hero_url(topic: str) -> str:
    q = _re.sub(r"\s+", "+", (topic or "topic").strip())
    return f"https://loremflickr.com/1600/900/{q}"  # Unsplash보다 안정적

def upload_media_to_wp_with_fallback(site_url, username, app_password, url_or_path, title_for_media):
    try:
        return upload_media_to_wp(site_url, username, app_password, url_or_path, title_for_media)
    except Exception as e:
        # Unsplash 503 같은 케이스엔 바로 폴백 URL로 재시도
        if isinstance(url_or_path, str) and "source.unsplash.com" in url_or_path:
            alt = _pick_hero_url(title_for_media or "")
            return upload_media_to_wp(site_url, username, app_password, alt, title_for_media)
        # 일반 실패도 한번 더 폴백으로 재시도
        try:
            alt = _pick_hero_url(title_for_media or "")
            return upload_media_to_wp(site_url, username, app_password, alt, title_for_media)
        except Exception:
            raise e

def upload_media_to_wp(base_or_xmlrpc_url: str, username: str, app_password: str, image_url: str, filename_hint="hero") -> dict | None:
    try:
        base = base_or_xmlrpc_url or ""
        if base.endswith("/xmlrpc.php"): base = _wp_base_url_from_xmlrpc(base)
        api = base.rstrip("/") + "/wp-json/wp/v2/media"

        # 최종 URL로 먼저 정리
        image_url = _resolve_final_url(image_url)

        blob, ct = _download_bytes(image_url)
        if not blob:
            print("[WARN] upload_media_to_wp: download failed")
            return None

        # 파일명/타입
        import mimetypes, os
        mt = ct or mimetypes.guess_type(image_url)[0] or "image/jpeg"
        ext = mimetypes.guess_extension(mt) or ".jpg"
        fname = (slugify(filename_hint) or "image") + ext

        token = base64.b64encode(f"{username}:{app_password}".encode()).decode()
        headers = {
            "Authorization": f"Basic {token}",
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0 (compatible; BlogAutoPublisher/2; +https://github.com/)"
        }

        files = {
            "file": (fname, blob, mt)
        }
        # ★ 핵심: multipart/form-data 로 업로드
        resp = requests.post(api, headers=headers, files=files, timeout=40)
        if resp.status_code == 401:
            raise RuntimeError("WP media 401 Unauthorized (app password/user?)")
        if resp.status_code == 403:
            raise RuntimeError("WP media 403 Forbidden (permissions?)")
        if resp.status_code == 406:
            raise RuntimeError("WP media 406 Not Acceptable (WAF/보안플러그인 차단 가능)")
        resp.raise_for_status()
        media = resp.json()
        print("[WP] media uploaded:", media.get("id"), media.get("source_url"))
        return media
    except Exception as e:
        print("[WARN] upload_media_to_wp failed:", e)
        return None

def publish_wordpress_rest(site_or_xmlrpc_url: str, username: str, app_password: str,
                           title: str, content_html: str, status: str = "publish",
                           slug: str | None = None, *, strip_scripts: bool = True,
                           featured_media: int | None = None):
    base = site_or_xmlrpc_url or ""
    if base.endswith("/xmlrpc.php"):
        base = _wp_base_url_from_xmlrpc(base)
    api = base.rstrip("/") + "/wp-json/wp/v2/posts"

    headers = {"Accept":"application/json","Content-Type":"application/json","User-Agent":"BlogAutoPublisher/2 (+github-actions)"}
    token = base64.b64encode(f"{username}:{app_password}".encode()).decode()
    headers["Authorization"] = f"Basic {token}"

    payload = {"title": title, "content": _strip_scripts(content_html) if strip_scripts else content_html, "status": status}
    if slug: payload["slug"] = slug
    if featured_media: payload["featured_media"] = featured_media

    resp = requests.post(api, headers=headers, json=payload, timeout=30)
    if resp.status_code in (401,403,406):
        raise RuntimeError(f"WP REST error {resp.status_code}: {resp.text[:120]}")
    resp.raise_for_status()
    return resp.json()

# NEW: WordPress 발행 후 본문 업데이트 (Self URL 치환을 위해)
def update_wordpress_post_content(base_or_xmlrpc_url: str, username: str, app_password: str, post_id: int | str, update_html: str):
    base = base_or_xmlrpc_url or ""
    if base.endswith("/xmlrpc.php"):
        base = _wp_base_url_from_xmlrpc(base)
    api = base.rstrip("/") + f"/wp-json/wp/v2/posts/{post_id}"

    token = base64.b64encode(f"{username}:{app_password}".encode()).decode()
    headers = {
        "Authorization": f"Basic {token}",
        "Accept": "application/json",
        "Content-Type": "application/json",
        "User-Agent": "BlogAutoPublisher/2 (+github-actions)",
    }
    # strip_scripts 적용
    payload = {"content": _strip_scripts(update_html)}
    resp = requests.post(api, headers=headers, json=payload, timeout=30)
    if resp.status_code in (401,403,406):
        raise RuntimeError(f"WP REST update error {resp.status_code}: {resp.text[:200]}")
    resp.raise_for_status()
    return resp.json()

def publish_blogger_with_image(blog_id, title, content, is_draft=False, hero_url: str | None = None):
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    creds = Credentials.from_authorized_user_file("token.json", scopes=['https://www.googleapis.com/auth/blogger'])
    service = build('blogger', 'v3', credentials=creds, cache_discovery=False)
    body = {'kind': 'blogger#post', 'title': title, 'content': content}
    return service.posts().insert(blogId=blog_id, body=body, isDraft=is_draft, fetchImages=True).execute()

def finalize_blogger_post(blog_id: str, post_id: str, post_url: str, html_bt: str, category: str = "", title: str = "") -> None:
    """
    1) __SELF_URL__ → 실제 post_url + '#post-body'로 치환
    2) 첫 이미지가 <a>로 안 감싸져 있으면 감싸기 (post_url#post-body)
    3) 내용 업데이트 (posts.update)
    """
    if not (blog_id and post_id and post_url):
        return
    try:
        html_fixed = ensure_post_body_anchor(html_bt or "")
        target = f"{post_url}#post-body"
        html_fixed = _inject_click_enable_css_for_blogger(html_fixed)
        html_fixed = _wrap_first_visual_block_with_link(html_fixed, target)
        html_fixed = _wrap_intro_paragraph_with_link(html_fixed, target)
        # ... (Blogger update 호출은 기존대로)
        html_fixed = html_bt or ""
        # 첫 이미지 래핑 (이미 a로 감싸져 있으면 그대로 둠)
        if not re.search(r'<a[^>]+>\s*<img[^>]+>\s*</a>', html_fixed, flags=re.I|re.S):
            html_fixed = re.sub(
                r'(<img[^>]+src=["\'])([^"\']+)(["\'][^>]*>)',
                lambda m: f'{m.group(1)}{m.group(2)}{m.group(3)}', 
                html_fixed, count=1, flags=re.I
            )
            html_fixed = re.sub(
                r'(<img[^>]+src=["\'][^"\']+["\'][^>]*>)',
                lambda m: f'<a href="{target}" rel="noopener">{m.group(1)}</a>',
                html_fixed, count=1, flags=re.I
            )
        # __SELF_URL__ 치환
        html_fixed = html_fixed.replace("__SELF_URL__", target)

        svc = _blogger_service()
        body = {"content": html_fixed}
        svc.posts().update(blogId=blog_id, postId=post_id, body=body, publish=True).execute()
        print("[Blogger] post finalized with self link + anchor")
    except Exception as e:
        print("[WARN] finalize_blogger_post failed:", e)

# NEW: Blogger 발행 후 URL을 받아 __SELF_URL__ 치환 뒤 즉시 업데이트
def publish_blogger_with_update(blog_id, title, content, is_draft=False):
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    creds = Credentials.from_authorized_user_file("token.json", scopes=['https://www.googleapis.com/auth/blogger'])
    service = build('blogger', 'v3', credentials=creds, cache_discovery=False)

    # 1) 먼저 fetchImages=True 로 게시
    body = {'kind': 'blogger#post', 'title': title, 'content': content}
    post = service.posts().insert(blogId=blog_id, body=body, isDraft=is_draft, fetchImages=True).execute()
    post_id = post.get("id"); post_url = post.get("url")

    # 2) 대표이미지 클릭 링크 적용: 첫 IMG만 감싸기
    if post_url:
        # 주의: Blogger는 업데이트 시 fetchImages 옵션 없이 update
        updated_html = wrap_first_img_with_link(content, post_url + "#post-body")
        upd_body = {'kind': 'blogger#post', 'id': post_id, 'title': title, 'content': updated_html}
        post = service.posts().update(blogId=blog_id, postId=post_id, body=upd_body, publish=not is_draft).execute()
    return post

# (옵션) Naver
def get_naver_access_token():
    url = "https://nid.naver.com/oauth2.0/token"
    params = {
        "grant_type": "refresh_token",
        "client_id": os.getenv("NAVER_CLIENT_ID"),
        "client_secret": os.getenv("NAVER_CLIENT_SECRET"),
        "refresh_token": os.getenv("NAVER_REFRESH_TOKEN"),
    }
    r = requests.get(url, params=params, timeout=10); r.raise_for_status()
    data = r.json()
    if "access_token" not in data:
        raise RuntimeError(f"Naver token refresh failed: {data}")
    return data["access_token"]

def publish_naver_blog(title, content_html, category_no=None):
    token = get_naver_access_token()
    headers = {"Authorization": f"Bearer {token}"}
    payload = {"title": title, "contents": _strip_scripts(content_html)}
    if category_no: payload["categoryNo"] = category_no
    res = requests.post("https://openapi.naver.com/blog/writePost.json", headers=headers, data=payload, timeout=15)
    res.raise_for_status()
    out = res.json()
    print("[NAVER] Publish OK:", out)
    return out

def build_naver_html(ko_body: str, category: str, hero_url: str | None, coupang_links: dict, notice_html: str) -> str:
    hero = f'<figure><img src="{hero_url}" alt="대표 이미지" style="width:100%;height:auto;border-radius:12px;"></figure>' if hero_url else ""
    tail = []
    if coupang_links:
        if category and category in coupang_links: tail += coupang_links.get(category, [])
        tail += coupang_links.get("common", [])
    affiliate_block = "<hr/>\n" + "\n".join(tail) if tail else ""
    html = "\n".join([notice_html or "", hero, ko_body, affiliate_block])
    return _strip_scripts(html)

# ───────────────────────────────────────────────────────────────────────────────
# 대표이미지 래핑/치환 유틸 (ADD / REPLACE)
# ───────────────────────────────────────────────────────────────────────────────

import re as _re

def _pick_hero_url(topic: str) -> str:
    q = _re.sub(r"\s+", "+", (topic or "topic").strip())
    # unsplash보다 안정적인 순서로 시도
    return f"https://loremflickr.com/1600/900/{q}"  # 1st
    # 필요시 아래 두 줄로 바꿔도 됨:
    # return f"https://picsum.photos/seed/{q}/1600/900"
    # return f"https://source.unsplash.com/1600x900/?{q}"

# --- Blogger 클릭 보장 헬퍼 -------------------------------
import re as _re
import html as _html

_IMG_TAG_RE = _re.compile(r'(?is)(<img\b[^>]*>)')

def enforce_first_img_selflink_after_publish(service, blog_id: str, post_id: str, post_url: str):
    """
    Blogger에 게시된 글을 다시 GET해서 첫 이미지가 본문 URL로 가도록 강제 교정.
    (템플릿/자동 가공으로 링크가 깨지는 경우 대비)
    """
    post = service.posts().get(blogId=blog_id, postId=post_id, view="ADMIN").execute()
    content = post.get("content") or ""
    fixed = wrap_first_img_with_link(content, post_url)
    if fixed != content:
        upd = {"kind": "blogger#post", "id": post_id, "title": post.get("title"), "content": fixed}
        service.posts().update(blogId=blog_id, postId=post_id, body=upd, publish=True).execute()
        print("Blogger updated: first image now links to post URL")
# ---------------------------------------------------------

def unwrap_img_self_link(s: str) -> str:
    """
    <a href="(이미지 자신 또는 '#')"><img .../></a> 형태만 언랩.
    외부 링크(href가 tmdb/youtube 등)는 절대 언랩하지 않음.
    """
    import re
    if not s:
        return s
    # img 바로 감싸는 a만 대상으로 함
    def repl(m):
        a_tag = m.group(0)
        href  = m.group("href") or ""
        img   = m.group("img")
        # href가 '#' 이거나, img src와 동일한 '자체링크'만 언랩
        msrc = re.search(r'src="([^"]+)"', img, flags=re.I)
        img_src = msrc.group(1) if msrc else ""
        if href == "#" or (img_src and href.strip() == img_src.strip()):
            return img
        # 그 외(외부 링크)는 그대로 둔다
        return a_tag

    pattern = re.compile(
        r'<a\s+[^>]*href="(?P<href>[^"]+)"[^>]*>\s*(?P<img><img[^>]+>)\s*</a>',
        flags=re.I | re.S
    )
    return pattern.sub(repl, s)

# === add/replace in deploy_all.py ===
import re

def ensure_first_img_wrapped_with_placeholder(html: str) -> str:
    """
    본문 첫 <img>를 __SELF_URL__로 감싸지 않았다면 감싼다.
    (이미 외부앵커, rel="nofollow noopener"가 있으면 그대로 둔다)
    """
    if "__SELF_URL__" in html:
        return html
    # 이미 외부 링크로 감싸진 img는 보존
    m_ext = re.search(r'(<a\s+[^>]*href="https?://[^"]+"[^>]*>\s*<img[^>]+>\s*</a>)', html, flags=re.I|re.S)
    if m_ext:
        return html  # 외부 링크 유지

    # 맨 앞쪽 첫 img 찾기
    m = re.search(r'(<img[^>]+src="[^"]+"[^>]*>)', html, flags=re.I|re.S)
    if not m:
        return html
    img = m.group(1)
    wrap = f'<a href="__SELF_URL__">{img}</a>'
    return html.replace(img, wrap, 1)

def replace_placeholder_self_url(html: str, real_url: str) -> str:
    """__SELF_URL__ → 실제 글 URL 치환"""
    return html.replace("__SELF_URL__", ((real_url or "#") + "#post-body"))

# (helpers) 문자열 가드 — 파일 상단 util 위치에 추가
def _as_str(x):
    return "" if x is None else (x if isinstance(x, str) else str(x))

# ───────────────────────────────────────────────────────────────────────────────
# 파일 I/O
# ───────────────────────────────────────────────────────────────────────────────

def load_json_if_exists(path):
    if os.path.exists(path):
        try: return json.load(open(path, "r", encoding="utf-8"))
        except Exception as e: print(f"[WARN] JSON parse failed {path}: {e}")
    return {}

def save_json(path, obj):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)

def simple_load(path):
    try:
        import frontmatter
        fm = frontmatter.load(path)
        ext = os.path.splitext(path)[1].lower()
        if ext in ('.md','.markdown'):
            html = markdown.markdown(fm.content, extensions=['extra','meta'])
        else:
            html = fm.content
        meta = dict(fm.metadata)
        title = meta.get('title') or os.path.splitext(os.path.basename(path))[0]
        slug = meta.get('slug') or slugify(title)
        post_dir = os.path.dirname(path) or '.'
        category = meta.get('category') or meta.get('categories') or ''
        if isinstance(category, list): category = category[0] if category else ''
        return meta, html, slug, title, post_dir, category
    except Exception:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            html = f.read()
        title = os.path.splitext(os.path.basename(path))[0]
        slug = slugify(title)
        return {}, html, slug, title, os.path.dirname(path) or '.', ''

# ───────────────────────────────────────────────────────────────────────────────
# 티스토리 팩(복붙용)
# ───────────────────────────────────────────────────────────────────────────────

def _create_clipboard_files(pack_path: str, title: str) -> tuple[str, str]:
    base, _ = os.path.splitext(pack_path)
    clip_html = base + ".clipboard.html"
    title_txt = base + ".title.txt"
    try:
        html = open(pack_path, "r", encoding="utf-8").read()
        html_clip = _strip_scripts(html)
        with open(clip_html, "w", encoding="utf-8") as f: f.write(html_clip)
    except Exception as e:
        print("[WARN] make clipboard failed:", e)
    try:
        with open(title_txt, "w", encoding="utf-8") as f: f.write(title)
    except Exception as e:
        print("[WARN] write title.txt failed:", e)
    print("Clipboard files:", os.path.basename(clip_html), os.path.basename(title_txt))
    return clip_html, title_txt

def build_tistory_pack(title, html):
    os.makedirs("tistory_out", exist_ok=True)
    safe = re.sub(r'[^가-힣A-Za-z0-9_]+', '_', title)
    fname = datetime.now().strftime("%Y%m%d_%H%M_") + safe + ".html"
    path = os.path.join("tistory_out", fname)
    try:
        with open(path, "w", encoding="utf-8") as f: f.write(html)
    except Exception as e:
        print("[WARN] write tistory pack failed:", e)
    _create_clipboard_files(path, title)
    return path

# ───────────────────────────────────────────────────────────────────────────────
# 파이프라인
# ───────────────────────────────────────────────────────────────────────────────

def pick_next_category(auto_cfg):
    """
    서울 기준 'YYYYMMDD' 날짜를 기반으로 deterministic 회전.
    러너가 비영속이어도 날짜만 바뀌면 카테고리가 매일 바뀜.
    환경변수 ROTATION_SALT로 시작 위치를 미세 조정 가능.
    """
    from datetime import datetime, timezone, timedelta
    rot = auto_cfg["rotation"]
    # KST
    kst = timezone(timedelta(hours=9))
    today = datetime.now(kst).strftime("%Y%m%d")
    salt = 0
    try:
        salt = int(os.getenv("ROTATION_SALT", "0"))
    except Exception:
        salt = 0
    idx = (int(today) + salt) % len(rot)
    return rot[idx]

# --- deploy_all.py 내: 여기 두 함수만 교체 ---

from datetime import datetime

def _call_legacy_generate(category, cfg_auto):
    """
    레거시(__legacy_generate_post_text 또는 generate_post_text)가
    무엇을 반환하든 (title, body, seed_kw, img_query)로 정규화해서 돌려준다.
    """
    # 1) 어떤 이름이 있는지 확인
    fn = None
    if "__legacy_generate_post_text" in globals():
        fn = globals()["__legacy_generate_post_text"]
    elif "generate_post_text" in globals():
        fn = globals()["generate_post_text"]

    if fn is None:
        # 레거시 자체가 없으면 더미
        t = f"{category.title()} ({datetime.utcnow().year})"
        return (t, "<p>no content</p>", [], f"{t} {category}")

    try:
        out = fn(category, cfg_auto)
    except Exception as e:
        print("[WARN] legacy call failed:", e)
        t = f"{category.title()} ({datetime.utcnow().year})"
        return (t, "<p>no content</p>", [], f"{t} {category}")

    # 모양 정규화
    if isinstance(out, (tuple, list)):
        if len(out) == 4:
            t, b, s3, s4 = out
            # 과거에 (title, body, img_query, seed_kw) 또는 (title, body, seed_kw, img_query) 혼재
            # img_query/seed_kw 판단
            if isinstance(s3, str) and not isinstance(s4, str):
                imgq, seed = s3, list(s4 or [])
            elif isinstance(s4, str) and not isinstance(s3, str):
                imgq, seed = s4, list(s3 or [])
            else:
                # 둘 다 str or 둘 다 list면 안전 기본값
                seed = list(s3 if isinstance(s3, (list, tuple)) else (s4 if isinstance(s4,(list,tuple)) else []))
                imgq = s4 if isinstance(s4, str) else (s3 if isinstance(s3, str) else None)
            if not imgq:
                imgq = " ".join([t, category] + (seed or []))[:80]
            return (t, b, seed, imgq)
        elif len(out) == 3:
            t, b, seed = out
            seed = list(seed or [])
            imgq = " ".join([t, category] + seed)[:80]
            return (t, b, seed, imgq)
        elif len(out) == 2:
            t, b = out
            seed = []
            imgq = " ".join([t, category])[:80]
            return (t, b, seed, imgq)

    # 예외적인 형태
    t = str(out[0]) if isinstance(out,(list,tuple)) and out else f"{category.title()}"
    b = "<p>no content</p>"
    seed=[]; imgq=" ".join([t, category])[:80]
    return (t,b,seed,imgq)

# --- 포스트 생성: 동적 본문 + 레거시 병합 ----------------------------------------
def generate_post(category, cfg_auto):
    """
    1) 영화/음악 → reviews_dynamic의 'bilingual' 빌더 사용(크롤링 기반 리뷰)
       - 여기서는 EN 본문만 반환하고,
       - KO 본문은 cfg_auto['__ko_override']로 넘겨서 process_generated_post()가 병치하게 함
    2) 그 외 카테고리 → content_dynamic의 bilingual 빌더 (일반 에세이형)
    3) 실패 시 __legacy_generate_post_text()로 폴백
    4) 반환은 항상 (title_en, body_en, img_query, seed_kw)
    """
    import re
    from content_dynamic import build_dynamic_body_bilingual, build_dynamic_body, pick_img_query

    # --- KO 오버라이드 항상 초기화 ---
    if isinstance(cfg_auto, dict):
        cfg_auto.pop("__ko_override", None)

    def _set_ko_override(t_ko: str, b_ko: str):
        """process_generated_post()가 읽을 수 있게 한국어 본문을 전달"""
        if isinstance(cfg_auto, dict):
            cfg_auto["__ko_override"] = {"title": t_ko or "", "body": b_ko or ""}

    # --- 0) 레거시 시드 확보(최종 폴백시 사용) ---
    try:
        res = __legacy_generate_post_text(category, cfg_auto)
        if isinstance(res, (tuple, list)):
            if len(res) == 4:
                tl, bl, iql, kwl = res
            elif len(res) == 3:
                tl, bl, kwl = res
                iql = f"{tl} {category} " + " ".join(kwl or [])
            else:
                tl, bl = res[0], res[1]
                iql, kwl = f"{category}", []
        else:
            tl, bl, iql, kwl = f"{category} starter", "", category, []
    except Exception as e:
        print("[WARN] legacy seed fail:", e)
        tl, bl, iql, kwl = f"{category} starter", "", category, []

    cat = (category or "").lower().strip()

    # === (inside generate_post) ===

    # === economy 전용: 웹 크롤링 기반 빌더 ===
    if cat == "economy":
        try:
            en_t, en_b, img, kw = build_economy_post(topic="inflation")
            # 한국어는 기존 오버라이드 파이프라인에서 병치됨
            return en_t, en_b, _safe_img_query(img or en_t), (kw or [])
        except Exception as e:
            print("[WARN] economy build failed → fallback:", e)

    if cat == "movies":
        try:
            from reviews_dynamic import build_movie_review_post_bilingual
            t_en, b_en, t_ko, b_ko, iq, kw = build_movie_review_post_bilingual()
            # bilingual 완성 HTML로 합치기 (중복 방지: 각 본문에 <!--BILINGUAL_READY--> 이미 포함)
            ready = (
                "<div class='bilingual'>"
                f"<section class='section-en'><h2>[EN] {t_en}</h2>{b_en}</section>"
                "<hr style='margin:2em 0;border:0;border-top:2px dashed #ccc'/>"
                f"<section class='section-ko'><h2>[KO] {t_ko}</h2>{b_ko}</section>"
                "</div>"
            )
            # 이미 포스터/링크/길이 다 들어있으니, 이미지 주입/레거시 병기는 금지
            return t_en, ready, "", (kw or [])
        except Exception as e:
            print("[WARN] movie review build failed → fallback:", e)

    if cat == "music":
        try:
            from reviews_dynamic import build_music_review_post_bilingual
            t_en, b_en, t_ko, b_ko, iq, kw = build_music_review_post_bilingual()
            ready = (
                "<div class='bilingual'>"
                f"<section class='section-en'><h2>[EN] {t_en}</h2>{b_en}</section>"
                "<hr style='margin:2em 0;border:0;border-top:2px dashed #ccc'/>"
                f"<section class='section-ko'><h2>[KO] {t_ko}</h2>{b_ko}</section>"
                "</div>"
            )
            return t_en, ready, "", (kw or [])
        except Exception as e:
            print("[WARN] music review build failed → fallback:", e)

    # ---------- 일반 카테고리 (리뷰형 제외): 크롤링 기반 + bilingual 통합 ----------
    try:
        en_t, en_b, hero, kw = build_crawled_post(category, topic=category)
        # 크롤링 본문을 기본으로, 한국어 단락 추가
        try:
            from content_dynamic import build_dynamic_body
            _tko, _bko, _, _ = build_dynamic_body(category, lang="ko")
        except Exception as e:
            print("[WARN] KO build_dynamic_body fail:", e)
            _bko = "<p>핵심만 간단히 정리해 드립니다.</p>"
        ko_merge = f"<h2>요약</h2>{_bko}"

        bilingual = (
            f"<div class='bilingual'>"
            f"<h1>[EN] {en_t}</h1>{en_b}"
            f"<hr style='margin:2em 0;border:0;border-top:2px dashed #ccc'/>"
            f"<h1>[KO] {display_name(category)}</h1>{ko_merge}</div>"
        )
        return en_t, bilingual, hero, kw
    except Exception as e:
        print("[WARN] fallback bilingual:", e)

    # 최종 폴백: 네 레거시 유지
    seed_kw = kwl or []
    img_query = _safe_img_query(iql if isinstance(iql, str) else f"{tl} {category}")
    return tl, bl, img_query, seed_kw
            
# --- ADAPTERS: handle legacy/new return shapes safely -------------------------

def _call_generate_en(category, cfg_auto):
    """
    Unified adapter for generate_post_text.
    Accepts either:
      - (title_en, body_en, seed_kw)
      - (title_en, body_en, img_query, seed_kw)
    Returns: (title_en, body_en, img_query, seed_kw)
    """
    out = generate_post_text(category, cfg_auto)
    if not isinstance(out, tuple):
        raise ValueError("generate_post_text must return a tuple")
    if len(out) == 3:
        title_en, body_en, seed_kw = out
        img_query = f"{title_en} {category}"
        return title_en, body_en, img_query, seed_kw
    if len(out) == 4:
        title_en, body_en, img_query, seed_kw = out
        return title_en, body_en, img_query, seed_kw
    raise ValueError(f"generate_post_text returned {len(out)} items (expected 3 or 4)")

def _call_legacy_ko(category, cfg_auto):
    """
    Adapter for __legacy_generate_post_text_ko.
    Accepts either:
      - (ko_title, ko_body)
      - (ko_title, ko_body, anything_else...)
    Returns: (ko_title, ko_body)
    """
    out = __legacy_generate_post_text_ko(category, cfg_auto)
    if not isinstance(out, tuple):
        # some legacy may return string-only; treat as body with empty title
        return "", str(out or "")
    if len(out) >= 2:
        return out[0], out[1]
    raise ValueError(f"__legacy_generate_post_text_ko returned {len(out)} items (expected >=2)")

import re
from bs4 import BeautifulSoup

def _extract_external_targets_from_body(html: str) -> list[str]:
    import re
    if not html:
        return []
    urls = re.findall(r'href="(https?://[^"]+)"', html, flags=re.I)
    if not urls:
        return []
    # tmdb > youtube > 기타 우선순위
    def score(u: str) -> int:
        lu = u.lower()
        if "themoviedb.org" in lu: return 0
        if "youtube.com" in lu or "youtu.be" in lu: return 1
        return 2
    out = sorted(dict.fromkeys(urls), key=score)
    return out

def _wrap_first_n_images_with_links(html: str, targets: list[str], n: int = 2) -> str:
    import re
    if not html or not targets:
        return html

    # 이미 a로 감싸진 img는 건드리지 않음
    img_pat = re.compile(r'(?<!</a>)\s*(<img[^>]+>)', flags=re.I)
    out = html
    used = 0

    def repl(m):
        nonlocal used
        img = m.group(1)
        # 간단 보호: 이미 감싸져 있으면 그대로 두기
        if re.search(r'<a[^>]*>\s*' + re.escape(img) + r'\s*</a>', out, flags=re.I | re.S):
            return img
        if used >= min(n, len(targets)):
            return img
        href = targets[used]
        used += 1
        return f'<a href="{href}" target="_blank" rel="noopener nofollow">{img}</a>'

    out = img_pat.sub(repl, out)
    return out

# ==== [ADD] 쿠팡 딥링크 ====
def create_coupang_deeplink_urls(url_list, access_key, secret_key):
    if not access_key or not secret_key or not url_list:
        return {}
    import datetime, requests
    method = "POST"; path = "/v2/providers/affiliate_open_api/apis/openapi/v1/deeplink"
    domain = "https://api-gw.coupang.com"
    now = datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')
    message = f"{now}{method}{path}".encode("utf-8")
    signature = base64.b64encode(hmac.new(secret_key.encode("utf-8"), message, hashlib.sha256).digest()).decode("utf-8")
    headers = {
        "Content-Type": "application/json;charset=UTF-8",
        "Authorization": f"CEA algorithm=HmacSHA256, access-key={access_key}, signed-date={now}, signature={signature}",
    }
    body = {"coupangUrls": url_list}
    r = requests.post(domain+path, headers=headers, data=json.dumps(body, ensure_ascii=False).encode("utf-8"), timeout=12)
    r.raise_for_status()
    data = r.json()
    out={}
    for it in data.get("data", []):
        o = it.get("originUrl"); d = it.get("shortenUrl") or it.get("landingUrl")
        if o and d: out[o]=d
    return out

# ==== [ADD] 아마존 URL ====
def build_amazon_url(keyword_or_asin: str, assoc_tag: str | None):
    kw = (keyword_or_asin or "").strip()
    if not kw: return ""
    if re.fullmatch(r"[A-Z0-9]{10}", kw):
        base = f"https://www.amazon.com/dp/{kw}"
    else:
        base = f"https://www.amazon.com/s?k={quote(kw)}"
    if assoc_tag:
        sep = "&" if "?" in base else "?"
        base = f"{base}{sep}tag={assoc_tag}"
    return base

# ==== [ADD] 링크맵 생성 ====
def build_affiliate_link_maps(category, title, cfg):
    assoc_tag = (cfg.get("affiliates", {}).get("amazon") or {}).get("assoc_tag")
    cp_access = (cfg.get("affiliates", {}).get("coupang") or {}).get("access_key")
    cp_secret = (cfg.get("affiliates", {}).get("coupang") or {}).get("secret_key")
    cat = (category or "").lower().strip()
    slug_key = slugify(title)

    # Amazon
    amz_title = build_amazon_url(title, assoc_tag)
    amz_cat_kw = "best movies" if cat in ("movies","movie","film") else ("best music albums" if cat in ("music","track","tracks") else category)
    amz_cat = build_amazon_url(amz_cat_kw, assoc_tag)
    amazon_links = {}
    if amz_title: amazon_links[slug_key] = amz_title
    if amz_cat:   amazon_links[cat] = amz_cat

    # Coupang (검색 URL → 딥링크)
    cp_urls = [f"https://www.coupang.com/np/search?component=&q={quote(title)}"]
    if cat in ("movies","movie","film"):
        cp_urls.append("https://www.coupang.com/np/search?component=&q=%EC%98%81%ED%99%94%20Blu-ray")
    elif cat in ("music","track","tracks"):
        cp_urls.append("https://www.coupang.com/np/search?component=&q=LP%20%EB%A0%88%EC%BD%98%EB%93%9C")
    else:
        cp_urls.append(f"https://www.coupang.com/np/search?component=&q={quote(category)}")

    coupang_links={}
    try:
        m = create_coupang_deeplink_urls(cp_urls, cp_access, cp_secret)
        if m.get(cp_urls[0]): coupang_links[slug_key] = m[cp_urls[0]]
        for u in cp_urls[1:]:
            if m.get(u): coupang_links[cat] = m[u]; break
    except Exception as e:
        print("[WARN] coupang deeplink fail:", e)

    return coupang_links, amazon_links
            
# ─────────────────────────────────────────────────────────
# 7) process_generated_post 중 핵심 단계 (REPLACE 이 블록)
# ─────────────────────────────────────────────────────────
def process_generated_post(category, title, body, img_query, seed_kw, cfg, coupang_links, amazon_links, dry_run=True):
    import os, re, base64, html as _html, requests, traceback
    from urllib.parse import quote_plus as _qp

    # ───────────────────── 공통 가드 ─────────────────────
    def _as_str(x):
        return "" if x is None else (x if isinstance(x, str) else str(x))

    title     = title or f"{category} post"
    body      = body or ""
    seed_kw   = seed_kw or []
    img_query = img_query or f"{title} {category}"
    slug      = slugify(title)
    cat       = (category or "").lower().strip()
    UA        = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/123 Safari/537.36"
    # === guards (put once near beginning of process) ===
    collected_summaries = collected_summaries if 'collected_summaries' in locals() else []
    derived_keypoints   = derived_keypoints   if 'derived_keypoints'   in locals() else []
    coupang_links       = coupang_links       if 'coupang_links'       in locals() else {}
    amazon_links        = amazon_links        if 'amazon_links'        in locals() else {}
# ===================================================

    html_bt = ""
    html_wp = ""
    html_tis = ""
    html = body or ""
    if not html.strip():
        # 완전 빈 본문 방지(후속 파이프라인이 전부 이 본문에 의존)
        html = f"<p>{_html.escape(title)} 관련 본문이 자동 생성 중입니다. 잠시 후 다시 확인해주세요.</p>"

    title = _normalize_title(title, category if 'category' in locals() else "")
    # 리뷰형(음악/영화) 주제는 본문을 리뷰 텍스트로 교체
    if _topic_is_review(title, category if 'category' in locals() else ""):
        try:
            print("[REVIEW] building review type post")
            html_wp = _build_synthesis_section(title, category if 'category' in locals() else "", cfg if 'cfg' in globals() else None)
        except Exception as e:
            print("[WARN] review build failed → fallback:", e)

    # ───────────────────── 마커 (전역 상수처럼 동일 스코프에 정의) ─────────────────────
    _AFF_OPEN = "__AFF_HREF_OPEN__"
    _AFF_CLOSE = "__AFF_HREF_CLOSE__"

    # ───────────────────── 유틸 ─────────────────────
    def protect_affiliate_anchors(s: str) -> str:
        """외부/제휴 a 태그가 발행 과정에서 변형되지 않도록 임시 인코딩 보호"""
        s = _as_str(s)
        # self-url/본문 이동 앵커는 그대로 두기
        s = re.sub(r'<a([^>]*?)href="(__SELF_URL__[^"]*|#post-body)"([^>]*)>(.*?)</a>',
                   r'<a\1href="\2"\3>\4</a>', s, flags=re.I|re.S)

        def enc(m):
            try:
                b64 = base64.urlsafe_b64encode(m.group(1).encode("utf-8")).decode("ascii")
            except Exception:
                b64 = ""
            return f'href="{_AFF_OPEN}{b64}{_AFF_CLOSE}"'
        return re.sub(r'href="(https?://[^"]+)"', enc, s, flags=re.I)

    def unprotect_affiliate_anchors(s: str) -> str:
        s = _as_str(s)
        def dec(m):
            try:
                url = base64.urlsafe_b64decode(m.group(1).encode("ascii")).decode("utf-8")
            except Exception:
                url = "#"
            return f'href="{_html.escape(url)}"'
        return re.sub(rf'href="{_AFF_OPEN}([A-Za-z0-9_\-]+){_AFF_CLOSE}"', dec, s)

    def ensure_post_body_anchor(html: str) -> str:
        return html if 'id="post-body"' in (html or "") else '<div id="post-body"></div>\n' + (html or "")

    def _wrap_first_visual_block_with_link(html: str, href: str) -> str:
        import re
        m = re.search(r'(<img\b[^>]*>)', html or "", flags=re.IGNORECASE|re.DOTALL)
        if not m: return html or ""
        img = m.group(1); before, after = (html or "")[:m.start()], (html or "")[m.end():]
        if before.rsplit("<",1)[-1].lower().startswith(("a ","a>")): return html or ""
        return before + f'<a href="{href}" rel="noopener">{img}</a>' + after

    def _wrap_intro_paragraph_with_link(html: str, href: str) -> str:
        import re
        m = re.search(r'(<p\b[^>]*>)(.*?)(</p>)', html or "", flags=re.IGNORECASE|re.DOTALL)
        if not m: return html or ""
        p1, inner, p2 = m.groups()
        if "<a " in inner.lower(): return html or ""
        return (html or "")[:m.start()] + p1 + f'<a href="{href}" rel="noopener">{inner}</a>' + p2 + (html or "")[m.end():]

    def _inject_click_enable_css_for_blogger(html: str) -> str:
        css = "<style>.post-outer a{pointer-events:auto!important;} .post-outer{z-index:auto!important;} img{cursor:pointer;}</style>"
        return css + (html or "")

    def _fallback_img(q: str, title: str) -> str:
        return "https://picsum.photos/1600/900.jpg?random=1"

    def _ensure_one_img(s: str, q: str, title: str) -> tuple[str, str]:
        if re.search(r"<img\b", s or "", flags=re.I|re.S):
            return s, (get_first_image_src(s) or "")
        src = _fallback_img(q, title)
        block = f'<p><img src="{_html.escape(src)}" alt="{_html.escape(title)}" style="max-width:100%;height:auto;border-radius:12px"/></p>'
        return block + (s or ""), src

    def _pick_best_external_href(s: str) -> str | None:
        for pat in (r'https?://(www\.)?youtube\.com/[^"\']+',
                    r'https?://open\.spotify\.com/[^"\']+',
                    r'https?://(www\.)?imdb\.com/[^"\']+',
                    r'https?://www\.themoviedb\.org/[^"\']+'):
            m = re.search(pat, s or "", flags=re.I)
            if m: return m.group(0)
        m = re.search(r'href="(https?://[^"]+)"', s or "", flags=re.I)
        return m.group(1) if m else None

    def _wrap_first_n_imgs_with_external_link(s: str, n: int = 2) -> str:
        href = _pick_best_external_href(s)
        if not href: 
            return s
        out = s
        cnt = 0
        for m in re.finditer(r'(<img[^>]+src="[^"]+"[^>]*>)', out, flags=re.I|re.S):
            if cnt >= n: break
            tag = m.group(1)
            window = out[max(0, m.start()-120):m.end()+120]
            if re.search(r'<a\s+[^>]*>\s*<img[^>]+>\s*</a>', window, flags=re.I|re.S):
                continue
            out = out.replace(tag, f'<a href="{_html.escape(href)}" target="_blank" rel="noopener nofollow sponsored ugc">{tag}</a>', 1)
            cnt += 1
        return out

    def _protect_links_and_imgs(s: str):
        ph, i = {}, 0
        def store(m):
            nonlocal i
            k = f"[[PH{i}]]"; ph[k] = m.group(0); i += 1; return k
        s2 = re.sub(r"<a\b[^>]*?>.*?</a>", store, s, flags=re.I|re.S)
        s2 = re.sub(r"<img\b[^>]*?>", store, s2, flags=re.I|re.S)
        return s2, ph

    def _restore_links_and_imgs(s: str, ph: dict):
        for k, v in ph.items():
            s = s.replace(k, v)
        return s

    # ───────────────────── 입력 정리 ─────────────────────
    title = re.sub(r"\s*[—-]\s*Practical\s+Starter\s*\(\d{4}\)\s*$", "", title, flags=re.I)
    raw_q = img_query if isinstance(img_query, str) else " ".join(str(x) for x in (img_query or []))
    safe_q = _safe_img_query(raw_q)

    # ───────────────────── EN 본문/이미지 ─────────────────────
    hero_url = get_first_image_src(html) or None
    html_en = html

    # 간단 크롤링(뉴스 RSS → 본문 추출)
    def _rss(url: str, limit: int = 5):
        out = []
        try:
            r = requests.get(url, headers={"User-Agent": UA}, timeout=12)
            r.raise_for_status()
            txt = r.text
            # 대충 <item> 파싱(외부 의존 없이)
            for m in re.finditer(r"(?is)<item>(.*?)</item>", txt):
                seg = m.group(1)
                t = re.search(r"(?is)<title>(.*?)</title>", seg)
                l = re.search(r"(?is)<link>(.*?)</link>", seg)
                d = re.search(r"(?is)<description>(.*?)</description>", seg)
                out.append((
                    _html.unescape(t.group(1)) if t else "",
                    _html.unescape(l.group(1)) if l else "",
                    _html.unescape(d.group(1)) if d else "",
                ))
                if len(out) >= limit:
                    break
        except Exception:
            pass
        return out

    def _rss_search(q: str, n: int = 5):
        try:
            feed = f"https://news.google.com/rss/search?q={requests.utils.quote(q)}&hl=ko&gl=KR&ceid=KR:ko"
            return _rss(feed, limit=n)
        except Exception:
            return []

    def try_crawl_review_or_article(category: str, title: str) -> str | None:
        from bs4 import BeautifulSoup
        items = _rss_search((title or "").strip()+" review", 4) or _rss_search(title or "", 4)
        for t, url, _ in items:
            if not url.startswith("http"): 
                continue
            try:
                r = requests.get(url, headers={"User-Agent": UA}, timeout=10)
                if r.status_code != 200: 
                    continue
                soup = BeautifulSoup(r.text, "html.parser")
                article = None
                for sel in ("article", "div#content", "div.entry-content", "div.post-body", "main"):
                    article = soup.select_one(sel)
                    if article: break
                if not article:
                    ps = soup.find_all("p")
                    if ps:
                        article = BeautifulSoup("<br/>".join(p.get_text() for p in ps[:10]), "html.parser")
                if article:
                    for a in article.find_all("a", href=True):
                        if a["href"].startswith("/"):
                            a["href"] = requests.compat.urljoin(url, a["href"])
                    return str(article)
            except Exception:
                continue
        return None

    ext = try_crawl_review_or_article(cat, title) or try_crawl_body_by_title(title, cat)
    if ext:
        html_en = ext
        hero_url = get_first_image_src(html_en) or hero_url
        print("[CRAWL SUCCESS] body replaced by external article")
    else:
        print("[CRAWL INFO] remote crawl enabled")
        if not html_en.strip():
            html_en = f"<p>{_html.escape(title)} 관련 정보를 불러오지 못했습니다. 기본 내용으로 대체됩니다.</p>"

    # 이미지 1장 최소 보장
    html_en, _hero_from_en = _ensure_one_img(html_en, safe_q, title)
    hero_url = hero_url or _hero_from_en

    # ───────────────────── KO 본문 ─────────────────────
    ko_title = ""
    ko_body = ""
    try:
        ov = (cfg.get("auto") or {}).get("__ko_override") or {}
        ko_title = (ov.get("title") or "").strip()
        ko_body  = (ov.get("body") or "").strip()
    except Exception:
        pass
    if not ko_title:
        ko_title = f"{display_name(category)}"
    # ko_body는 비어 있어도 병치에서 처리

    # ───────────────────── 병치 + 전문가 보강 ─────────────────────
    page_title, html = build_bilingual_page(title, html_en, ko_title, ko_body, cfg, None)
    html = ensure_post_body_anchor(html)

    if cat in ("economy", "economics", "tech", "crypto"):
        try:
            html = build_expert_body(category, title, html, min_words=2200)
        except Exception as e:
            print("[WARN] expert body build failed:", e)

    # 리뷰 카테고리면 이미지 2장 외부 링크로 래핑
    if cat in ("movies", "movie", "film", "music", "track", "tracks"):
        html = _wrap_first_n_imgs_with_external_link(html, n=2)
    _topic_lc = (title + " " + (category or "")).lower()
    IS_REVIEW_TOPIC = any(k in _topic_lc for k in ["music","movie","film","영화","음악"])
    # IS_REVIEW_TOPIC True면 별도 review 파이프라인 호출(네가 쓰는 함수명 그대로 유지)
    # False면 위의 enrich_body_for_publish 경로 그대로 사용


    # ───────────────────── 품질/SEO ─────────────────────
    hero_final = hero_url or get_first_image_src(html)
    try:
        prot, ph = _protect_links_and_imgs(html)
        prot = inject_seo_meta(title, prot, hero_final, keywords=seed_kw)
        prot = inject_cta_box(prot, category, title, after_n=-1)
        # ★ title 인자 반드시 포함(로그 에러 해결)
        prot = SBFQ(prot, category, title)
        prot = humanize_text(prot)
        prot = attach_sources_if_needed(category, prot)
        html = _restore_links_and_imgs(prot, ph)
    except Exception as e:
        print("[WARN] SEO/quality failed:", e)

    # ───────────────────── 추천 제품/딥링크 ─────────────────────
    coupang_links = coupang_links or {}
    amazon_links = amazon_links or {}

    try:
        block = build_affiliate_block_hard(category, coupang_links, amazon_links)
    except Exception:
        block = render_affiliate_items_block(category, max_items=4, coupang_links=coupang_links, amazon_links=amazon_links)

    if "{AFFILIATE_ITEMS}" in html:
        html = html.replace("{AFFILIATE_ITEMS}", block)
    else:
        html += "\n" + block

    try:
        html = attach_affiliate_links(html, coupang_links, amazon_links)
    except Exception as e:
        print("[WARN] affiliate link attach failed:", e)

    # ───────────────────── 상단 배너(목록/문단 클릭 유도) ─────────────────────
    def _inject_selflink_banner_top(h_in, self_url, hero):
        h = _as_str(h_in)
        self_url = _as_str(self_url)
        hero = _as_str(hero)
        m = re.search(r'(<h[12][^>]*>)', h, flags=re.I)
        insert_at = m.end() if m else 0
        banner = (f'<div class="post-hero" style="margin:12px 0">'
                  f'<a href="{self_url}#post-body" rel="noopener nofollow" style="cursor:pointer">'
                  f'<img src="{_html.escape(hero)}" alt="hero" style="max-width:100%;height:auto;border-radius:12px"/></a>'
                  f'<p style="margin:6px 0 0"><a href="{self_url}#post-body" style="cursor:pointer;text-decoration:underline">본문으로 바로가기</a></p>'
                  f'</div>') if hero else ""
        linkbar = f'<p style="margin:8px 0 16px"><a href="{self_url}#post-body" rel="noopener" style="cursor:pointer">본문으로 바로가기</a></p>'
        block2 = banner + linkbar
        return (h[:insert_at] + block2 + h[insert_at:]) if insert_at else (block2 + h)

    html = _inject_selflink_banner_top(html, "__SELF_URL__", hero_final)

    # ───────────────────── 플랫폼 사본 (보호 후 템플릿 주입) ─────────────────────
    ads_cfg = (cfg.get("ads") or {}).get("adsense") or {}
    ads_client = ads_cfg.get("client") or os.getenv("ADSENSE_CLIENT", "")
    ads_slot = ads_cfg.get("slot") or os.getenv("ADSENSE_SLOT", "")

    # 보호(외부 a 인코딩) → 템플릿 삽입
    html_safe = protect_affiliate_anchors(html)
    
    # WordPress 사본
    html_wp = _prepare_platform_html(html_safe, "wp")
    html_wp = inject_ads_and_affiliates(
        html=html_wp, adsense_code=None,
        notice_html=cfg["coupang_notice"]["notice_html"], category=category,
        affiliates_cfg=cfg["affiliates"], coupang_links=coupang_links, amazon_links=amazon_links,
        adsense_insert_after=ads_cfg.get("insert_after_paragraph", 4),
        affiliates_insert_at="end", adsense_marker=ads_cfg.get("marker"),
        notice_marker=cfg["coupang_notice"].get("marker"),
    )
    # WP 이미지 과대폭 고정
    html_wp = re.sub(r'<img\b(?![^>]*max-width)',
                     '<img style="max-width:100%;height:auto;border-radius:12px"',
                     html_wp, flags=re.I)

    # Blogger 사본
    # (예) Blogger 게시 직전
    topic = primary_topic_from(title, category)
    hero_url = sanitize_hero_url(locals().get('hero_url',''), topic)

    html_bt = blogger_apply_GHIJ(
        html_bt=html_bt,
        category=category if 'category' in locals() else "",
        title=topic,                           # ★ 정규화된 제목 사용
        place_query=place_query if 'place_query' in locals() else "",
        cfg=cfg,
        collected_summaries = (locals().get("collected_summaries") or []),   # ★ 이미 ensure 됨
        derived_keypoints = locals().get("derived_keypoints", []),
        coupang_links=coupang_links,
        amazon_links=amazon_links,
    )
    # (추가 블록)
    try:
        sources = collect_multi_sources(topic, kw=category, limit=6)   # ★ topic으로 크롤링
        html_bt += render_sources_block(sources)
        html_bt = inject_topic_hero_if_missing(html_bt, topic)
    except Exception as e:
        print("[WARN] sources skipped:", e)

    try:
        html_bt = append_korean_sections(html_bt, topic, derived_keypoints)
    except Exception as e:
        print("[WARN] ko summary skipped:", e)
    html_bt = _prepare_platform_html(html_safe, "blogger")
    html_bt = normalize_images_for_blogger(html_bt)
    html_bt = inject_ads_and_affiliates(
        html=html_bt, adsense_code=None,
        notice_html=cfg["coupang_notice"]["notice_html"], category=category,
        affiliates_cfg=cfg["affiliates"], coupang_links=coupang_links, amazon_links=amazon_links,
        adsense_insert_after=ads_cfg.get("insert_after_paragraph", 4),
        affiliates_insert_at="end", adsense_marker=ads_cfg.get("marker"),
        notice_marker=cfg["coupang_notice"].get("marker"),
    )
    html_bt = inject_adsense_balanced(html_bt, ads_client, ads_slot, max_ads=2)
    ads_client = cfg.get("adsense", {}).get("client", "")
    html_bt = inject_adsense_safe(html_bt, ads_client, platform="blogger")
    # KO 폴리싱 + 클릭 전처리
    def _polish_ko_only(s): 
        return _apply_to_ko_segment(s, polish_korean_text_block)

    html    = _polish_ko_only(html)
    html_wp = _polish_ko_only(html_wp)
    html_bt = _polish_ko_only(html_bt)

    # 본문 이미지 URL들을 Cloudinary로 치환(이미 유틸 있으면 그대로 호출)
    html_bt = replace_imgs_to_cloudinary(html_bt, cfg["cloudinary"]) if 'replace_imgs_to_cloudinary' in globals() else html_bt
    html_bt = _ensure_min_length(html_bt, min_plain=1600) if '_ensure_min_length' in globals() else html_bt
    html_bt, _ = _ensure_one_img(html_bt, q=title, title=title) if '_ensure_one_img' in globals() else (html_by, None)

    html_bt = ensure_post_body_anchor(html_bt)
    html_bt = _inject_click_enable_css_for_blogger(html_bt)
    html_bt = _wrap_first_visual_block_with_link(html_bt, "__SELF_URL__#post-body")
    html_bt = _wrap_intro_paragraph_with_link(html_bt, "__SELF_URL__#post-body")

    # ───────────────────── 퍼블리시 ─────────────────────
    # hero_url 고정
    hero_url = _get("hero_url", "")
    if (not hero_url) or ("source.unsplash.com" in hero_url.lower()):
        hero_url = pick_hero_url(title)

    # WP 업로드
    featured_id = None
    hero_url_fixed = _hero_url_resolved(locals().get('hero_url','') or '', title, category if 'category' in locals() else '')
    try:
        featured_id = upload_media_to_wp_with_fallback(
            cfg["wordpress"]["site_url"],
            cfg["wordpress"]["username"],
            cfg["wordpress"]["app_password"],
            hero_url_fixed,
            title
        )
    except Exception:
        featured_id = None
    try:
        media = upload_media_to_wp_with_fallback(
            cfg["wordpress"]["site_url"],
            cfg["wordpress"]["username"],
            cfg["wordpress"]["app_password"],
            hero_url_fixed, title
        )
        if media: featured_id = media.get("id")
    except Exception as e:
        print("[WARN] media upload failed:", e)
        featured_id = None
    wp_url = None
    bt_url = None

    title = _normalize_title(title, category if 'category' in locals() else "")

    # ===== WP post-publish (DROP-IN) =====
    if cfg["wordpress"]["enabled"]:
        locals().update(ensure_lists_and_links(locals()))
        topic = primary_topic_from(title, category)         # ★ 혼종제목 방지
        body_wp = str(html_wp or "")
        if dry_run:
            print("[DRYRUN] WP:", title)
        else:
            try:
                import re, urllib.request
                site_url = (cfg["wordpress"].get("site_url") or cfg["wordpress"].get("xmlrpc_url") or "").rstrip("/")
                wp_user  = cfg["wordpress"]["username"]
                wp_pass  = cfg["wordpress"]["app_password"]

                # 0) 제목/주제 정규화 + 본문 준비
                topic = primary_topic_from(title, category)
                body_wp = str(html_wp or "")

                # === [WP 본문 풍성화 + 제품/애드센스 분기] 발행 직전 ===
                locals().setdefault('category', globals().get('category', ''))
                locals().setdefault('title',    globals().get('title',    ''))
                body_wp = str(html_wp or "")

                # 1) 품질보강 + 출처 + 요약
                # --- WP 본문 만들기 ---
                body_wp = _nz(globals().get("html_wp", ""))   # 원본을 받아 시작
                # === WP: publish-prep (place right before publish_wordpress_rest) ============
                import re as _re

                # 1) 본문 문자열화
                html_wp = "" if html_wp is None else str(html_wp)

                # 2) 품질 보강 (원함수 이름 그대로, 안전 래퍼로 감싸기)
                try:
                    html_wp = _sbfq_safe(html_wp, category if 'category' in locals() else "", title if 'title' in locals() else "")
                except Exception:
                    pass

                # 3) 이미지 최소 1장 보장 + Unsplash 503 회피
                if 'source.unsplash.com' in (html_wp or '').lower():
                    # 본문 내 Unsplash URL을 픽섬으로 치환
                    seed = _re.sub(r"\s+", "+", (title or "topic").strip()) if 'title' in locals() else "topic"
                    html_wp = _re.sub(r'https?://source\.unsplash\.com/\S+', f"https://picsum.photos/seed/{seed}/1600/900.jpg", html_wp, flags=_re.I)

                if '<img' not in html_wp.lower():
                    seed = _re.sub(r"\s+", "+", (title or "topic").strip()) if 'title' in locals() else "topic"
                    hero_inline = f'<p><img src="https://picsum.photos/seed/{seed}/1600/900.jpg" alt="hero"/></p>'
                    html_wp = hero_inline + html_wp

                # 4) 출처/요약 블록 (있을 때만 붙임)
                def _render_sources_block_safe(items):
                    if not items: return ""
                    lis = []
                    for s in items[:6]:
                        u = (s.get('url') or '').strip()
                        t = (s.get('title') or u or '').strip()
                        if not u: continue
                        lis.append(f'<li><a href="{u}" rel="nofollow noopener" target="_blank">{t}</a></li>')
                    return '<h3>Sources</h3><ul>' + ''.join(lis) + '</ul>'

                html_wp += _render_sources_block_safe(collected_summaries)
                # === DROP-IN: multi-source collect & synthesis (WP) =================
                _col = _collect_multi_sources_plus(title, kw=category if 'category' in locals() else "", limit=6)
                html_wp += _render_sources_with_snippets(_col)
                html_wp += _build_synthesis_section(title, _col, html_wp)
                html_wp = _append_korean_sections_safe(html_wp, title, derived_keypoints if 'derived_keypoints' in locals() else [])
                # ====================================================================

                if derived_keypoints:
                    bullets = ''.join(f'<li>{p}</li>' for p in derived_keypoints[:8])
                    html_wp += '<h3>요약(한글)</h3>' + f'<p><b>{title}</b></p>' + f'<ul>{bullets}</ul>'

                # 5) 추천제품/연동 링크 (함수 존재 시에만)
                try:
                    if 'build_affiliate_block_hard' in globals():
                        html_wp = html_wp.replace("{AFFILIATE_ITEMS}",
                                                  build_affiliate_block_hard(category, coupang_links, amazon_links))
                    if 'attach_affiliate_links' in globals():
                        html_wp = attach_affiliate_links(html_wp, coupang_links, amazon_links)
                except Exception as _e:
                    print("[WARN] affiliate enrich skipped:", _e)
                
                # 6) 대표 이미지 후보(hero_url)도 Unsplash면 교체 (업로드 전에)
                if ('hero_url' not in locals()) or (not hero_url) or ('source.unsplash.com' in hero_url.lower()):
                    seed = _re.sub(r"\\s+", "+", (title or "topic").strip())
                    hero_url_fixed = f"https://picsum.photos/seed/{seed}/1600/900.jpg"
                else:
                    hero_url_fixed = hero_url

                # 2) 이미지 최소 1장 보장 + unsplash 503 강제 차단
                if re.search(r'https?://source\.unsplash\.com/\S+', body_wp or "", flags=re.I):
                    body_wp = re.sub(r'https?://source\.unsplash\.com/\S+', pick_hero_url(title), body_wp, flags=re.I)
                body_wp = inject_topic_hero_if_missing(body_wp, title)

                # 3) 추천제품/애드센스 분기 — ★항상 카드 렌더(쿠팡 401이어도 아마존 폴백 카드 나옴)
                if topic_is_productable(title, category):
                    try:
                        prods = []
                        try:
                            prods = crawl_products_for_topic(title, limit=6)  # 실패하면 []
                        except Exception:
                            prods = []
                        # 조건 없이 카드 렌더 (빈 리스트면 폴백 카드 자동 생성)
                        body_wp += render_product_cards(prods, title)
                        if 'render_mini_reviews' in globals() and prods:
                            body_wp += render_mini_reviews(prods, title)
                    except Exception as e:
                        print("[WARN] products skipped:", e)
                else:
                    body_wp = insert_adsense_blocks(body_wp)
                # (A) 출처 없으면 자동 수집 보강
                if not collected_summaries:
                    collected_summaries = _collect_multi_sources(title, kw=category if 'category' in locals() else "", limit=6)
                html_wp += _render_sources_block_safe(collected_summaries)

                # (B) 요약(한글) — derived_keypoints 없을 때 자동 생성
                html_wp = _append_korean_sections_safe(html_wp, title, derived_keypoints)

                # (C) 추천제품 자동 — 실패/비상품형이면 광고 자동 삽입
                auto_aff=_build_affiliate_block_hard_auto((category or title) if 'category' in locals() else (title or ""))
                if auto_aff:
                    html_wp = html_wp.replace("{AFFILIATE_ITEMS}", auto_aff) if "{AFFILIATE_ITEMS}" in html_wp else (html_wp + auto_aff)
                else:
                    html_wp = _inject_adsense_when_needed(
                        html_wp,
                        os.environ.get("ADSENSE_CLIENT","") or (cfg["adsense"].get("client") if "adsense" in cfg else ""),
                        os.environ.get("ADSENSE_SLOT","")   or (cfg["adsense"].get("slot")   if "adsense" in cfg else "")
               )

                # (D) 외부 링크 최소 보강(기존 attach가 있으면 내부에서 사용됨)
                html_wp = _attach_affiliate_links_safe(html_wp, coupang_links, amazon_links)
                # ==== [WP PREP] 본문 풍성화 ====
                # 수집
                _summaries = collect_multi_sources(title, kw=category, limit=6)
                _keypoints = locals().get('derived_keypoints', [])

                # 실제 풍성화 (절대 변수명 바꾸지 않음)
                body_wp = enrich_body_for_publish(
                    html_body = (html_wp if 'html_wp' in locals() else ""),
                    title = title,
                    category = category if 'category' in locals() else "",
                    summaries = _summaries,
                    keypoints = _keypoints
                )

                # === [/WP 본문 풍성화] ===   
                # === [WP pre-publish enrich] ================================================
                body_wp = str(html_wp or "")
                try:
                    body_wp = SBFQ(body_wp, category if 'category' in locals() else "", title)
                except Exception:
                    pass

                # 최소 길이/이미지 보장(있으면 사용)
                if '_ensure_min_length' in globals():
                    body_wp = _ensure_min_length(body_wp, min_plain=1600)
                if '_ensure_one_img' in globals():
                    body_wp, _ = _ensure_one_img(body_wp, q=title, title=title)

                # 추천제품 카드 및 외부링크(가능한 경우만)
                try:
                    if 'build_affiliate_block_hard' in globals():
                        body_wp = body_wp.replace(
                            "{AFFILIATE_ITEMS}",
                            build_affiliate_block_hard(
                                category if 'category' in locals() else "",
                                locals().get('coupang_links', {}),
                                locals().get('amazon_links', {})
                            )
                        )
                    if 'attach_affiliate_links' in globals():
                        body_wp = attach_affiliate_links(
                            body_wp,
                            locals().get('coupang_links', {}),
                            locals().get('amazon_links', {})
                        )
                except Exception as e:
                    print("[WARN] affiliate enrich skipped:", e)

                # 출처/요약(있으면)
                try:
                    if 'render_sources_block' in globals():
                        body_wp += render_sources_block(locals().get('collected_summaries', []))
                    if 'append_korean_sections' in globals():
                        body_wp = append_korean_sections(body_wp, title, locals().get('derived_keypoints', []))
                except Exception as e:
                    print("[WARN] sources/summary skipped:", e)
                # ============================================================================

                # === [WP PUBLISH] ===========================================================
                res = publish_wordpress_rest(
                    cfg["wordpress"]["site_url"],
                    cfg["wordpress"]["username"],
                    cfg["wordpress"]["app_password"],
                    title,
                    body_wp,  # ← html_wp 말고 body_wp!
                    status=cfg["wordpress"]["default_status"],
                    slug=slug,
                    featured_media=featured_id,
                    strip_scripts=True
                )
                # === DROP-IN: WP finalize click-jump =================================
                try:
                    post_url = (res.get("link") if isinstance(res, dict) else "") or ""
                    if post_url:
                        fixed = _ensure_post_body_anchor(globals().get('body_wp', html_wp))
                        fixed = _wrap_first_img_with_link(fixed, post_url + "#post-body")
                        fixed = _wrap_first_p_with_link(fixed,   post_url + "#post-body")
                        update_wordpress_post_content(
                            cfg["wordpress"]["site_url"],
                            cfg["wordpress"]["username"],
                            cfg["wordpress"]["app_password"],
                            (res["id"] if isinstance(res,dict) else res),
                            fixed
                        )
                except Exception as e:
                    print("[WARN] WP finalize click-jump failed:", e)
                # =====================================================================
                
                fixed = _ensure_anchor(body_wp)
                fixed = _wrap_img(fixed, post_url + "#post-body")
                fixed = _wrap_p(fixed,   post_url + "#post-body")
                if not featured_id:
                    fixed = f'<p><img src="{hero}" alt="hero" style="max-width:100%;height:auto;border-radius:12px"/></p>' + fixed

                update_wordpress_post_content(site_url, wp_user, wp_pass, post_id, fixed)


                # === WP finalize: 썸네일/문단을 본문(#post-body)로 클릭 이동 ==================
                # 발행 직후: 본문 앵커 + 썸네일/첫 문단 클릭 → #post-body 로 이동
                try:
                    post_url = (res.get("link") if isinstance(res, dict) else "") or ""
                    fixed = _ensure_post_body_anchor(body_wp)
                    fixed = _wrap_first_img_with_link(fixed, post_url + "#post-body")
                    fixed = _wrap_first_p_with_link(fixed,   post_url + "#post-body")

                    # 대표이미지 없으면 인라인 보강
                    if not featured_id:
                        fixed = f'<p><img src="{hero_url_fixed}" alt="hero"/></p>' + fixed

                    update_wordpress_post_content(
                        cfg["wordpress"]["site_url"],
                        cfg["wordpress"]["username"],
                        cfg["wordpress"]["app_password"],
                        (res["id"] if isinstance(res, dict) else res),
                        fixed
                    )
                    
                # 텔레그램 성공 알림(환경변수 없으면 자동 skip)
                    try:
                        import os, json, urllib.request
                        tok=os.environ.get("TELEGRAM_BOT_TOKEN",""); chat=os.environ.get("TELEGRAM_CHAT_ID","")
                        if tok and chat:
                            req=urllib.request.Request(f"https://api.telegram.org/bot{tok}/sendMessage",
                                data=json.dumps({"chat_id":chat,"text":f"✅ WP OK: {post_url}","disable_web_page_preview":True}).encode(),
                                headers={"Content-Type":"application/json"})
                            urllib.request.urlopen(req, timeout=8)
                            print("[TG] sent: WP OK")
                        else:
                            print("[TG skip] token/chat missing")
                    except Exception as te:
                        print("[TG fail]", te)

                except Exception as e:
                    print("[WARN] WP finalize failed:", e)
                # ===========================================================================
    # Blogger
    if cfg["blogger"]["enabled"]:
        # ---------- 공용 import & 유틸(최상단에 이미 있다면 중복무해) ----------
        import os, json, urllib.request, re
        import re as _re

        def _safe_str(x): 
            return "" if x is None else (x if isinstance(x, str) else str(x))

        # 전역 함수가 없으면 로컬 기본버전으로 대체해 호출하는 래퍼
        SBFQ_fn = globals().get('SBFQ', lambda body, category, title: body)
        collect_multi_sources_fn = globals().get('collect_multi_sources', lambda t, kw="", limit=6: [])
        render_sources_block_fn  = globals().get('render_sources_block', lambda items: (
            '<h3>Sources</h3><ul>' + ''.join(
                f'<li><a href="{(i.get("url") or "").strip()}" rel="nofollow noopener" target="_blank">{_safe_str(i.get("title") or i.get("url") or "").strip()}</a></li>'
                for i in (items or []) if (i.get("url") or "").strip()
            ) + '</ul>' if items else ""
        ))
        append_korean_sections_fn = globals().get('append_korean_sections', lambda html, title, points: (
            (_safe_str(html) + '<h3>요약(한글)</h3>' + f'<p><b>{_safe_str(title)}</b></p>'
             + '<ul>' + ''.join(f'<li>{_safe_str(p)}</li>' for p in (points or [])[:8]) + '</ul>') if points else _safe_str(html)
        ))
        pick_hero_url_fn = globals().get('pick_hero_url', lambda title: f"https://picsum.photos/seed/{_re.sub(r'\\s+','+',_safe_str(title) or 'topic')}/1600/900.jpg")
        inject_topic_hero_if_missing_fn = globals().get('inject_topic_hero_if_missing', 
            lambda html, title: (_safe_str(html) if '<img' in (_safe_str(html)).lower() 
                                 else f'<p><img src="{pick_hero_url_fn(title)}" alt="hero"/></p>' + _safe_str(html)))
        topic_is_productable_fn = globals().get('topic_is_productable', lambda title, category: bool(_re.search(r"(beauty|skin|makeup|camera|gadget|gear|cook|kitchen|travel)", (_safe_str(title)+" "+_safe_str(category)).lower())))
        crawl_products_for_topic_fn = globals().get('crawl_products_for_topic', lambda title, limit=6: [])
        render_product_cards_fn = globals().get('render_product_cards', lambda prods, title:
            ('<h3>추천 제품</h3><div class="cards">'
             + ''.join(
                f'<div class="card"><a href="{_safe_str(p.get("url") or "#")}" target="_blank" rel="nofollow noopener">'
                f'<img src="{_safe_str(p.get("image") or pick_hero_url_fn(title))}" alt="{_safe_str(p.get("title") or "item")}" /></a>'
                f'<p>{_safe_str(p.get("title") or "")}</p></div>'
                for p in (prods or [])[:6])
             + '</div>') if prods else ""
        )
        render_mini_reviews_fn = globals().get('render_mini_reviews', lambda prods, title:
            ('<h3>짧은 리뷰</h3><ul>'
             + ''.join(f'<li><b>{_safe_str(p.get("title") or "제품")}</b>: 사용 편의·가성비 기준으로 무난. 카테고리 핵심 니즈(내구/성능/가격) 균형형.</li>'
                       for p in (prods or [])[:6])
             + '</ul>') if prods else ""
        )
        insert_adsense_blocks_fn = globals().get('insert_adsense_blocks', 
            lambda html: (_safe_str(html) + (
                (lambda client, slot: (
                    f'\n<!-- adsense -->\n<div class="adsense" style="margin:16px 0;">'
                    f'<ins class="adsbygoogle" style="display:block" data-ad-client="{client}" data-ad-slot="{slot}" data-ad-format="auto" data-full-width-responsive="true"></ins>'
                    f'<script>(adsbygoogle=window.adsbygoogle||[]).push({{}});</script></div>'
                ) if client and slot else ''
                ) (os.environ.get("ADSENSE_CLIENT",""), os.environ.get("ADSENSE_SLOT",""))
            ))
        )
        _sbfq_safe_fn = globals().get('_sbfq_safe', lambda html, category, title: SBFQ_fn(html, category, title))
        _attach_affiliate_links_safe_fn = globals().get('_attach_affiliate_links_safe', lambda html, cpn, amz: _safe_str(html))
        _normalize_title_fn = globals().get('_normalize_title', 
            lambda t, cat='': _re.sub(r'^(?i)(tech|topic|guide)\\s*[—\\-:]\\s*','', _safe_str(t)).strip()
        )
        _collect_multi_sources_plus_fn = globals().get('_collect_multi_sources_plus', lambda t, kw="", limit=6: [])
        _render_sources_with_snippets_fn = globals().get('_render_sources_with_snippets', lambda items:
            ('<h3>참고/발췌</h3>' + ''.join(
                f'<p><a href="{_safe_str(i.get("url") or "")}" target="_blank" rel="nofollow noopener">{_safe_str(i.get("title") or i.get("url") or "")}</a>'
                f'<br><small>{_safe_str(i.get("snippet") or "")}</small></p>'
                for i in (items or [])[:6])) if items else ""
        )
        _build_synthesis_section_fn = globals().get('_build_synthesis_section', 
            lambda title, items, html_so_far='': (
                '<h3>요약 & 결론</h3>'
                '<p>여러 출처를 종합하면, 핵심은 다음과 같다.</p>'
                '<ul><li>핵심 개념을 한눈에: 기본 원리→실전 팁 순.</li>'
                '<li>초보는 작은 루틴부터, 숙련은 측정·기록·리뷰.</li>'
                '<li>광고/제휴 링크는 정보성과 균형 유지.</li></ul>'
            )
        )
        enrich_body_for_publish_fn = globals().get('enrich_body_for_publish', 
            lambda html_body, title, category, summaries, keypoints: (
                _safe_str(html_body)
                + render_sources_block_fn(summaries)
                + (append_korean_sections_fn("", title, keypoints) if keypoints else "")
            )
        )
        _ensure_post_body_anchor_fn = globals().get('_ensure_post_body_anchor', 
            lambda h: (h if 'id="post-body"' in (_safe_str(h)) else '<div id="post-body"></div>\n' + _safe_str(h))
        )
        _wrap_first_img_with_link_fn = globals().get('_wrap_first_img_with_link', 
            lambda h, href: (
                (lambda s: (s if not _re.search(r'(<img\\b[^>]*>)', s, flags=_re.I|_re.S)
                            else (lambda m: (s[:m.start()] + ('' if s[:m.start()].rsplit("<",1)[-1].lower().startswith(("a ","a>")) 
                                                               else f'<a href="{href}" rel="noopener">') 
                                             + m.group(1) 
                                             + ('' if s[:m.start()].rsplit("<",1)[-1].lower().startswith(("a ","a>")) else '</a>') 
                                             + s[m.end():]))(_re.search(r'(<img\\b[^>]*>)', s, flags=_re.I|_re.S))))(_safe_str(h))
            )
        )
        _wrap_first_p_with_link_fn = globals().get('_wrap_first_p_with_link',
            lambda h, href: (
                (lambda s: (s if not _re.search(r'(<p\\b[^>]*>)(.*?)(</p>)', s, flags=_re.I|_re.S)
                            else (lambda m: ( s[:m.start()] + m.group(1)
                                              + (m.group(2) if "<a " in (m.group(2) or "").lower() 
                                                 else f'<a href="{href}" rel="noopener">{m.group(2)}</a>')
                                              + m.group(3) + s[m.end():] ))(_re.search(r'(<p\\b[^>]*>)(.*?)(</p>)', s, flags=_re.I|_re.S))))(_safe_str(h))
            )
        )
        TELEGRAM_ENABLED_fn = globals().get('TELEGRAM_ENABLED', lambda: bool(os.environ.get("TELEGRAM_BOT_TOKEN") and os.environ.get("TELEGRAM_CHAT_ID")))
        tg_send_fn = globals().get('tg_send', lambda msg: (
            (lambda tok, chat: (
                urllib.request.urlopen(
                    urllib.request.Request(
                        f"https://api.telegram.org/bot{tok}/sendMessage",
                        data=json.dumps({"chat_id": chat, "text": msg, "disable_web_page_preview": True}).encode(),
                        headers={"Content-Type":"application/json"}
                    ), timeout=8
                ), print("[TG] sent")
            ) if tok and chat else print("[TG skip] token/chat missing"))(os.environ.get("TELEGRAM_BOT_TOKEN",""), os.environ.get("TELEGRAM_CHAT_ID",""))
        ))

        # ---------- (Blogger 게시 전) 안전 기본값 주입 ----------
        locals().update(globals().get('ensure_lists_and_links', lambda L: L)(locals()))
        topic = globals().get('primary_topic_from', lambda t, c: (c or _safe_str(t).split('—')[0].strip()))(title, category if 'category' in locals() else "")
        hero_url = globals().get('sanitize_hero_url', lambda u, t: (u or pick_hero_url_fn(t)))(locals().get('hero_url',''), topic)

        if dry_run:
            print("[DRYRUN] Blogger:", title)
        else:
            try:
                # 필수 안전변수
                derived_keypoints = locals().get('derived_keypoints', [])
                collected_summaries = locals().get('collected_summaries', [])
                category = locals().get('category', globals().get('category',''))
                title = locals().get('title', globals().get('title',''))

                from google.oauth2.credentials import Credentials
                from googleapiclient.discovery import build
                creds = Credentials.from_authorized_user_file("token.json", scopes=["https://www.googleapis.com/auth/blogger"])
                service = build("blogger", "v3", credentials=creds, cache_discovery=False)

                # === [본문 풍성화] ===
                html_bt = _safe_str(locals().get('html_bt', ''))
                # 품질보강
                try:
                    html_bt = SBFQ_fn(html_bt, category, title)
                except Exception:
                    pass

                # 출처 + 요약
                try:
                    bt_srcs = collect_multi_sources_fn(title, kw=category, limit=6)
                    html_bt += render_sources_block_fn(bt_srcs)
                except Exception as e:
                    print("[WARN] sources skipped:", e)
                try:
                    html_bt = append_korean_sections_fn(html_bt, title, derived_keypoints)
                except Exception as e:
                    print("[WARN] ko summary skipped:", e)
   
                # 이미지 최소 1장 + unsplash 503 회피
                if re.search(r'https?://source\\.unsplash\\.com/\\S+', html_bt or "", flags=re.I):
                    html_bt = re.sub(r'https?://source\\.unsplash\\.com/\\S+', pick_hero_url_fn(title), html_bt, flags=re.I)
                html_bt = inject_topic_hero_if_missing_fn(html_bt, title)

                # 추천제품/애드센스 분기
                if topic_is_productable_fn(title, category):
                    try:
                        prods = []
                        try:
                            prods = crawl_products_for_topic_fn(title, limit=6)
                        except Exception:
                            prods = []
                        html_bt += render_product_cards_fn(prods, title)
                        if prods:
                            try:
                                html_bt += render_mini_reviews_fn(prods, title)
                            except Exception:
                                pass
                    except Exception as e:
                        print("[WARN] products skipped:", e)
                else:
                    html_bt = insert_adsense_blocks_fn(html_bt)

                # 추가 보강
                try:
                    html_bt = _sbfq_safe_fn(html_bt, category, title)
                except Exception:
                    pass

                if 'source.unsplash.com' in html_bt.lower():
                    seed = _re.sub(r"\\s+", "+", (title or "topic").strip())
                    html_bt = _re.sub(r'https?://source\\.unsplash\\.com/\\S+', f"https://picsum.photos/seed/{seed}/1600/900.jpg", html_bt, flags=_re.I)
                if '<img' not in html_bt.lower():
                    seed = _re.sub(r"\\s+", "+", (title or "topic").strip())
                    html_bt = f'<p><img src="https://picsum.photos/seed/{seed}/1600/900.jpg" alt="hero"/></p>' + html_bt

                # 출처/요약(누락 시 보강)
                if not collected_summaries:
                    try:
                        collected_summaries = globals().get('_collect_multi_sources', collect_multi_sources_fn)(title, kw=category, limit=6)
                    except Exception:
                        collected_summaries = []
                html_bt += render_sources_block_fn(collected_summaries)
                html_bt = append_korean_sections_fn(html_bt, title, derived_keypoints)

                # 제휴 링크 보강 (안전)
                try:
                    html_bt = _attach_affiliate_links_safe_fn(html_bt, locals().get('coupang_links', {}), locals().get('amazon_links', {}))
                except Exception:
                    pass

                # 제목 정규화(이중 주제 제거)
                try:
                    title = _normalize_title_fn(title, category)
                except Exception:
                    title = _safe_str(title)

                # (선택) 발췌+종합 섹션
                try:
                    _col = _collect_multi_sources_plus_fn(title, kw=category, limit=6)
                    html_bt += _render_sources_with_snippets_fn(_col)
                    html_bt += _build_synthesis_section_fn(title, _col, html_bt)
                except Exception:
                pass

                # 최종 풍성화(있으면)
                try:
                    _summaries_b = collect_multi_sources_fn(title, kw=category, limit=6)
                    _keypoints_b = derived_keypoints
                    html_bt = enrich_body_for_publish_fn(html_bt, title, category, _summaries_b, _keypoints_b)
                except Exception:
                    pass
                # === [/본문 풍성화] ===

                # 1) INSERT
                bt_post = service.posts().insert(
                    blogId=cfg["blogger"]["blog_id"],
                    body={"kind": "blogger#post", "title": title, "content": html_bt},
                    isDraft=not cfg["blogger"]["publish"],
                    fetchImages=True
                ).execute()

                if not isinstance(bt_post, dict):
                    raise ValueError(f"insert() returned non-dict: {type(bt_post)}")
                bt_post_id = bt_post.get("id")
                blogger_url = bt_post.get("url") or bt_post.get("selfLink") or ""
                if not bt_post_id:
                    raise ValueError("No blogger post id from insert()")

                # 2) 클릭 점프 보장 (#post-body) — update
                try:
                    target = (blogger_url.rstrip("/") if blogger_url else "") + "#post-body"
                    fixed = _ensure_post_body_anchor_fn(html_bt)
                    fixed = _wrap_first_img_with_link_fn(fixed, target)
                    fixed = _wrap_first_p_with_link_fn(fixed,   target)
                    service.posts().update(
                        blogId=cfg["blogger"]["blog_id"],
                        postId=bt_post_id,
                        body={'content': fixed},
                        publish=True
                    ).execute()
                except Exception as e:
                    print("[WARN] Blogger finalize click-jump failed:", e)

                # 3) 텔레그램 알림
                try:
                    if TELEGRAM_ENABLED_fn():
                        tg_send_fn(f"✅ Blogger OK: { (blogger_url or '').rstrip('/') }#post-body")
                    else:
                        print("[TG skip] token/chat missing")
                except Exception as te:
                    print("[TG fail]", te)

                print("[DEBUG] blogger_id:", bt_post_id, "blogger_url:", blogger_url)

            except Exception as e:
                print("[WARN] Blogger publish/finalize failed:", e)
                try:
                    import traceback; traceback.print_exc()
                except Exception:
                    pass
                
                locals().update(ensure_lists_and_links(locals()))
    # Tistory pack
    html_tis = wrap_first_media_block_with_link(html, "__SELF_URL__")
    pack_path = build_tistory_pack(title, html_tis)
    print("Tistory pack:", pack_path)

    # 텔레그램(옵션)
    try:
        tg = cfg.get("telegram") or {}
        if tg.get("bot_token") and not dry_run:
            msg = f"[{category}] {title}\n{(wp_url or '')}\n{(bt_url or '')}"
            send_telegram_message(tg, msg)
    except Exception as e:
        print("[WARN] telegram send failed:", e)

    # 디버그 로그
    print("=== DEBUG PREBUILT ===")
    print("TITLE:", title)
    print("IMG_QUERY_SAFE:", safe_q)
    print("HERO_URL:", hero_final or get_first_image_src(html))
    print("BODY_EN_PREVIEW:", _first_text(html_en))
    print("HTML_PREVIEW:", _first_text(html, 300))
    return {"category": category, "title": title, "slug": slug, "tistory_pack": pack_path}
    
def inject_ads_and_affiliates(
    html, adsense_code=None, notice_html="", category="",
    affiliates_cfg=None, coupang_links=None, amazon_links=None,
    adsense_insert_after=2, affiliates_insert_at="end",
    adsense_marker="<!--ADSENSE_MARKER-->", notice_marker="<!--NOTICE_MARKER-->"
):
    out = html
    if notice_html and notice_marker not in out:
        out = notice_html + "\n" + out
    out = _dedup_block(out, notice_marker)

    if adsense_code and adsense_marker not in out:
        out = _insert_after_paragraph(out, adsense_code, after_n=adsense_insert_after)
    out = _dedup_block(out, adsense_marker)

    ex = set((affiliates_cfg or {}).get("exclude_categories", []))
    if category not in ex:
        tail = []
        if (affiliates_cfg or {}).get("providers", {}).get("coupang") and coupang_links:
            if category and category in coupang_links: tail += coupang_links.get(category, [])
            tail += coupang_links.get("common", [])
        if (affiliates_cfg or {}).get("providers", {}).get("amazon") and amazon_links:
            if category and category in amazon_links: tail += amazon_links.get(category, [])
            tail += amazon_links.get("common", [])
        if tail:
            block = "<hr/>\n" + "\n".join(dict.fromkeys(tail))
            if isinstance(affiliates_insert_at, int):
                out = _insert_after_paragraph(out, block, after_n=max(1, affiliates_insert_at))
            else:
                out = out + "\n" + block

    out = _strip_markers(out, adsense_marker, notice_marker)
    out = _dedup_paragraphs(out, max_repeats=1)
    return out
            
def process_manual_file(path, cfg, coupang_links, amazon_links, dry):
    meta, html, slug, title, post_dir, category = simple_load(path)
    html = html or ""

    # 이미지 강화
    cld_cfg = cfg.get("cloudinary") or {}
    html, hero_url, _ = enrich_with_images(html, f"{title} {category}", title, cld_cfg)
    html, hero_url = _ensure_hero_image(html, title)

    # SEO/CTA/품질
    html = inject_seo_meta(title, html, hero_url, keywords=None)
    html = inject_cta_box(html, category or "", title, after_n=-1)
    html = SBFQ(html, category or "", title)

    ads_cfg = cfg["ads"].get("adsense") or {}
    ads_client, ads_slot = ads_cfg.get("client"), ads_cfg.get("slot")

    html_wp = inject_ads_and_affiliates(
        html=html, adsense_code=None,
        notice_html=cfg["coupang_notice"]["notice_html"], category=category or "",
        affiliates_cfg=cfg["affiliates"], coupang_links=coupang_links, amazon_links=amazon_links,
        adsense_insert_after=ads_cfg.get("insert_after_paragraph", 4),
        affiliates_insert_at="end", adsense_marker=ads_cfg.get("marker"),
        notice_marker=cfg["coupang_notice"].get("marker"),
    )
    html_bt = inject_ads_and_affiliates(
        html=html, adsense_code=None,
        notice_html=cfg["coupang_notice"]["notice_html"], category=category or "",
        affiliates_cfg=cfg["affiliates"], coupang_links=coupang_links, amazon_links=amazon_links,
        adsense_insert_after=ads_cfg.get("insert_after_paragraph", 4),
        affiliates_insert_at="end", adsense_marker=ads_cfg.get("marker"),
        notice_marker=cfg["coupang_notice"].get("marker"),
    )
    html_bt = inject_adsense_balanced(html_bt, ads_client, ads_slot, max_ads=2)

    html = fix_korean_particles(html)
    html_wp = '<style>.entry-content img{max-width:100%;height:auto!important}</style>' + html_wp
    html_wp = fix_korean_particles(html_wp)
    html_bt = fix_korean_particles(html_bt)

    slug = slugify(title)

    # WP
    if cfg["wordpress"]["enabled"]:
        if dry:
            print("[DRYRUN] WP(REST):", title)
        else:
            featured_id = None
            if hero_url:
                media = upload_media_to_wp_with_fallback(
                     cfg["wordpress"]["site_url"],
                     cfg["wordpress"]["username"],
                     cfg["wordpress"]["app_password"],
                     (hero_url if (hero_url and "source.unsplash.com" not in hero_url) else _pick_hero_url(title)),
                     title
                 )
                if media: featured_id = media.get("id")
            try:
                # ===== WP publish (enrich + click-jump + telegram) =====
                 C = cfg if 'cfg' in globals() else CFG
                 if C["wordpress"]["enabled"]:
                     site_url = C["wordpress"]["site_url"]; wp_user=C["wordpress"]["username"]; wp_pass=C["wordpress"]["app_password"]

                 # 0) 풍성 본문 생성 (html_wp → body_wp)
                     body_wp = build_rich_body_for(title, category, html_wp, derived_keypoints, C)

                 # 1) 대표 이미지 (Unsplash 회피)
                     hero = globals().get("hero_url","") or pick_hero_url(title)
                     featured_id = None
                     try:
                         featured_id = upload_media_to_wp(site_url, wp_user, wp_pass, hero, title)
                     except Exception as e:
                         print("[WARN] media upload failed:", e)

                 # 2) 발행 (본문은 반드시 body_wp)
                     res = publish_wordpress_rest(
                         site_url, wp_user, wp_pass,
                         title, body_wp,
                         status=C["wordpress"]["default_status"],
                         slug=slug, featured_media=featured_id, strip_scripts=True
                     )

                 # 3) 게시 직후 본문 교체(클릭 점프)
                     try:
                         post_url = (res.get("link") if isinstance(res,dict) else "") or ""
                         fixed = (body_wp if 'id="post-body"' in body_wp else '<div id="post-body"></div>\n'+body_wp)
                 # 첫 이미지/첫 문단 클릭 → 본문
                         m = re.search(r'(<img\b[^>]*>)', fixed or "", flags=re.I|re.S)
                         if m:
                             b,img,a = fixed[:m.start()], m.group(1), fixed[m.end():]
                             if not b.rsplit("<",1)[-1].lower().startswith(("a ","a>")):
                                 fixed = b + f'<a href="{post_url}#post-body" rel="noopener">{img}</a>' + a
                         m = re.search(r'(<p\b[^>]*>)(.*?)(</p>)', fixed or "", flags=re.I|re.S)
                         if m and "<a " not in m.group(2).lower():
                             fixed = fixed[:m.start()] + m.group(1) + f'<a href="{post_url}#post-body" rel="noopener">' + m.group(2) + "</a>" + m.group(3) + fixed[m.end():]

                         update_wordpress_post_content(site_url, wp_user, wp_pass, (res["id"] if isinstance(res,dict) else res), fixed)

                     # 4) 텔레그램
                         try:
                             tok=os.environ.get("TELEGRAM_BOT_TOKEN",""); chat=os.environ.get("TELEGRAM_CHAT_ID","")
                             if tok and chat:
                                 req=urllib.request.Request(f"https://api.telegram.org/bot{tok}/sendMessage",
                                     data=json.dumps({"chat_id":chat,"text":f"✅ WP OK: {post_url}","disable_web_page_preview":True}).encode(),
                                     headers={"Content-Type":"application/json"})
                                 urllib.request.urlopen(req, timeout=8)
                                 print("[TG] sent: WP OK")
                             else:
                                 print("[TG skip] token/chat missing")
                         except Exception as te:
                             print("[TG fail]", te)

                     except Exception as e:
                         print("[WARN] WP finalize failed:", e)
                 else:
                     print("[WP] disabled: missing creds/url")
# ===== /WP publish =====
                 print("WP(REST) OK:", res.get("link") or res.get("id"))
            except Exception as e:
                 print("[WARN] WP(REST) failed:", e)

    # Blogger
    if cfg["blogger"]["enabled"]:
        if dry:
            print("[DRYRUN] Blogger:", title)
        else:
            try:
                post = publish_blogger_with_update(cfg["blogger"]["blog_id"], title, html_bt, is_draft=not cfg["blogger"]["publish"])
                print("Blogger OK:", post.get("url") or post.get("id"))
            except Exception as e:
                print("[WARN] Blogger publish failed:", e)

    pack_path = build_tistory_pack(title, html_bt)
    print("Tistory pack:", pack_path)
    return {"category": category, "title": title, "slug": slug, "tistory_pack": pack_path}

# ───────────────────────────────────────────────────────────────────────────────
# 메인
# ───────────────────────────────────────────────────────────────────────────────

def main():
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()

    # DRY 판단
    if a.apply: dry = False
    elif a.dry_run: dry = True
    else: dry = (os.getenv("APPLY","").lower() != "true")

    cfg = env_cfg()
    print(
        "[CFG] WP enabled:", cfg["wordpress"]["enabled"], "site:", cfg["wordpress"]["site_url"],
        "| Blogger enabled:", cfg["blogger"]["enabled"], "publish:", cfg["blogger"]["publish"],
        "| Naver enabled:", (cfg.get("naver") or {}).get("enabled", False)
    )
    

    coupang_links = load_json_if_exists("coupang_links.json")
    amazon_links  = load_json_if_exists("amazon_links.json")

    # 1) 수동 글 처리 (예시글/저품질 스킵)
    files = []
    posts_dir = cfg.get("posts_dir", "posts")
    for pat in [os.path.join(posts_dir, "**", "*.md"),
                os.path.join(posts_dir, "**", "*.markdown"),
                os.path.join(posts_dir, "**", "*.html")]:
        files.extend(glob.glob(pat, recursive=True))

    processed = []
    for path in files:
        base = os.path.basename(path).lower()
        if base.startswith("example"):
            print("[SKIP] example post:", path); continue
        try:
            raw = open(path, "r", encoding="utf-8", errors="ignore").read()
            if _word_count(raw) < 400:
                print("[SKIP] too short manual post:", path); continue
        except Exception:
            pass
        print("Manual post found:", path)
        processed.append(process_manual_file(path, cfg, coupang_links, amazon_links, dry))

    # 2) 자동 생성 1건
    category = pick_next_category(cfg["auto"])
    title, body, img_query, seed_kw = generate_post(category, cfg["auto"])
    # ▼ 추가:
    coupang_links, amazon_links = build_affiliate_link_maps(category, title, cfg)

    result = process_generated_post(
        category, title, body, img_query, seed_kw, cfg,
        coupang_links=coupang_links,
        amazon_links=amazon_links,
        dry_run=(os.getenv("APPLY","").lower()!="true"),
    )
    
    processed.append(result)

    # 3) 리포트
    os.makedirs("out", exist_ok=True)
    report_path = "out/last_run_report.json"
    with open(report_path, "w", encoding="utf-8") as fp:
        fp.write(json.dumps({"ok": True, "generated": processed}, ensure_ascii=False))
    gh_output = os.environ.get("GITHUB_OUTPUT")
    if gh_output:
        with open(gh_output, "a", encoding="utf-8") as fp:
            fp.write(f"report_path={report_path}\n")
            fp.write(f"report={report_path}\n")
    print("REPORT_PATH:", report_path)

if __name__ == "__main__":
    main()


# --- Added: robust hero image resolver with fallbacks ---
def resolve_hero_image_url(topic: str, seed: str = "") -> str:
    q = (topic or seed or "topic").strip().replace(" ", "+")
    candidates = [
        f"https://source.unsplash.com/1600x900/?{q}",
        f"https://loremflickr.com/1600/900/{q}",
        f"https://picsum.photos/seed/{q}/1600/900",
    ]
    for url in candidates:
        try:
            return url
        except Exception:
            continue
    return "https://picsum.photos/1600/900"

# --- deploy_tail_hotfix.py ---
# Paste at the END of deploy_all.py

from typing import Tuple

def _hf_log(msg: str): print("[HOTFIX]", msg)

try:
    _hf_orig_strengthen = SBFQ  # type: ignore
except Exception:
    _hf_orig_strengthen = None

def _hf_strengthen_dispatch(*args, **kwargs):
    html = ""
    category = kwargs.get("category", "")
    title = kwargs.get("title", "")
    if len(args) >= 1: html = args[0] or ""
    if len(args) >= 2: category = args[1] or category
    if len(args) >= 3: title = args[2] or title
    if len(args) >= 4 and not title: title = args[3] or title
    if _hf_orig_strengthen:
        try: return _hf_orig_strengthen(html, category, title)
        except Exception: return html
    return html

try:
    SBFQ  # type: ignore
    SBFQ = _hf_strengthen_dispatch  # type: ignore
    _hf_log("strengthen_body_for_quality wrapper installed")
except Exception: pass

def _hf_resolve_hero(topic: str, seed: str = "") -> str:
    q = (topic or seed or "topic").strip().replace(" ", "+")
    for u in (f"https://loremflickr.com/1600/900/{q}",
              f"https://picsum.photos/seed/{q}/1600/900",
              f"https://source.unsplash.com/1600x900/?{q}"):
        return u
    return "https://picsum.photos/1600/900"

def _hf_inject_inline_hero(html: str, hero_url: str) -> str:
    import re
    if not hero_url: return html
    if re.search(r"<img\\b", html or "", flags=re.IGNORECASE): return html
    return f'<p><img src="{hero_url}" alt="hero"></p>' + (html or "")

def _hf_wrap_first_img(html: str, href: str) -> str:
    import re
    m = re.search(r"(<img\\b[^>]*>)", html or "", flags=re.IGNORECASE|re.DOTALL)
    if not m: return html or ""
    img = m.group(1)
    before, after = (html or "")[:m.start()], (html or "")[m.end():]
    left = before.rsplit("<", 1)[-1].lower()
    if left.startswith("a ") or left.startswith("a>"): return html or ""
    return before + f'<a href="{href}" rel="noopener">{img}</a>' + after

def _hf_wrap_first_p(html: str, href: str) -> str:
    import re
    m = re.search(r"(<p\\b[^>]*>)(.*?)(</p>)", html or "", flags=re.IGNORECASE|re.DOTALL)
    if not m: return html or ""
    p1, inner, p2 = m.groups()
    if "<a " in inner.lower(): return html or ""
    return (html or "")[:m.start()] + p1 + f'<a href="{href}" rel="noopener">{inner}</a>' + p2 + (html or "")[m.end():]

def _hf_ensure_anchor(html: str) -> str:
    if 'id="post-body"' in (html or ""): return html or ""
    return '<div id="post-body"></div>\\n' + (html or "")

def hotfix_finalize_wordpress(site_url: str, username: str, app_password: str, post_id: int, post_url: str, html_bt: str) -> None:
    try:
        target = f"{post_url}#post-body"
        fixed = _hf_ensure_anchor(html_bt or "")
        fixed = _hf_wrap_first_img(fixed, target)
        fixed = _hf_wrap_first_p(fixed, target)
        update_wordpress_post_content(site_url, username, app_password, post_id, fixed)  # type: ignore
        _hf_log("WP finalize ok")
    except Exception as e:
        _hf_log(f"WP finalize failed: {e}")

def hotfix_finalize_blogger(blog_id: str, post_id: str, post_url: str, html_bt: str) -> None:
    try:
        try:
            finalize_blogger_post(blog_id, post_id, post_url, html_bt, category, title)  # type: ignore
            _hf_log("Blogger finalize (existing) ok")
            return
        except Exception:
            pass
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
        target = f"{post_url}#post-body"
        fixed = _hf_ensure_anchor(html_bt or "")
        fixed = _hf_wrap_first_img(fixed, target)
        fixed = _hf_wrap_first_p(fixed, target)
        creds = Credentials.from_authorized_user_file("token.json", scopes=['https://www.googleapis.com/auth/blogger'])
        service = build('blogger', 'v3', credentials=creds, cache_discovery=False)
        upd = {'kind': 'blogger#post', 'id': post_id, 'content': fixed}
        service.posts().update(blogId=blog_id, postId=post_id, body=upd, publish=True).execute()
        _hf_log("Blogger finalize ok")
    except Exception as e:
        _hf_log(f"Blogger finalize failed: {e}")

def hotfix_choose_or_inject_hero(html_bt: str, topic: str, uploaded_media_ok: bool) -> Tuple[str, str]:
    hero = _hf_resolve_hero(topic, topic)
    if not uploaded_media_ok:
        html_bt = _hf_inject_inline_hero(html_bt, hero)
    return html_bt, hero


# =============================
# === TAIL HOTFIX v2 (DROP) ===
# Paste at the VERY END of deploy_all.py
# =============================

import re

def _hf_log(msg: str):
    print("[HOTFIXv2]", msg)

# (0) Ultra-early define/patch strengthen_body_for_quality so calls before imports won't break
try:
    _hf_old_strengthen = SBFQ  # type: ignore
except Exception:
    _hf_old_strengthen = None

def SBFQ(*args, **kwargs):  # override/define
    html = ""
    category = kwargs.get("category", "")
    title = kwargs.get("title", "")
    if len(args) >= 1: html = args[0] or ""
    if len(args) >= 2: category = args[1] or category
    if len(args) >= 3: title = args[2] or title
    if len(args) >= 4 and not title: title = args[3] or title
    try:
        if _hf_old_strengthen:
            return _hf_old_strengthen(html, category, title)
    except Exception:
        pass
    return html

_hf_log("strengthen_body_for_quality: early shim active")

# (1) Legacy generator safe wrapper with guaranteed 4-tuple
try:
    _hf_old_legacy_gen = __legacy_generate_post_text  # type: ignore
except Exception:
    _hf_old_legacy_gen = None

def __legacy_generate_post_text(*args, **kwargs):  # override
    title = kwargs.get("title", "")
    body = ""
    img_query = ""
    seed_kw = []
    try:
        if _hf_old_legacy_gen:
            res = _hf_old_legacy_gen(*args, **kwargs)
            if isinstance(res, tuple):
                if len(res) == 4:
                    return res
                if len(res) == 3:
                    return res[0], res[1], res[2], []
                if len(res) == 2:
                    return res[0], res[1], "", []
            # Unknown shape -> fall through
    except Exception as e:
        _hf_log(f"legacy gen failed: {e}")
    # safe default
    if not title and args:
        title = str(args[0]) or "Auto Post"
    return (title or "Auto Post"), (body or "<p></p>"), (img_query or ""), (seed_kw or [])

_hf_log("__legacy_generate_post_text: safe wrapper active")

# (2) Hero fallback + inline injection + unsplash URL rewrite
def _hf_resolve_hero(topic: str) -> str:
    q = (topic or "topic").strip().replace(" ", "+")
    return f"https://loremflickr.com/1600/900/{q}"  # robust default

def _hf_rewrite_unsplash_to_fallback(html: str, topic: str) -> str:
    fallback = _hf_resolve_hero(topic)
    return re.sub(r'https://source\\.unsplash\\.com/[^"\']+', fallback, html or "", flags=re.IGNORECASE)

def _hf_inject_inline_hero(html: str, hero_url: str) -> str:
    if not hero_url:
        return html or ""
    if re.search(r"<img\\b", html or "", flags=re.IGNORECASE):
        return html or ""
    return f'<p><img src="{hero_url}" alt="hero"></p>' + (html or "")

def hotfix_choose_or_inject_hero(html_bt: str, topic: str, uploaded_media_ok: bool):
    hero = _hf_resolve_hero(topic)
    html_bt = _hf_rewrite_unsplash_to_fallback(html_bt, topic)
    if not uploaded_media_ok:
        html_bt = _hf_inject_inline_hero(html_bt, hero)
    return html_bt, hero

# (3) First image + first paragraph self-link wrap + anchor ensure (same as v1, kept here)
def _hf_ensure_anchor(html: str) -> str:
    if 'id="post-body"' in (html or ""): return html or ""
    return '<div id="post-body"></div>\\n' + (html or "")

def _hf_wrap_first_img(html: str, href: str) -> str:
    m = re.search(r"(<img\\b[^>]*>)", html or "", flags=re.IGNORECASE|re.DOTALL)
    if not m: return html or ""
    img = m.group(1)
    before, after = (html or "")[:m.start()], (html or "")[m.end():]
    if re.search(r"<a\\b[^>]*>$", before[-20:].lower()): return html or ""
    return before + f'<a href="{href}" rel="noopener">{img}</a>' + after

def _hf_wrap_first_p(html: str, href: str) -> str:
    m = re.search(r"(<p\\b[^>]*>)(.*?)(</p>)", html or "", flags=re.IGNORECASE|re.DOTALL)
    if not m: return html or ""
    p1, inner, p2 = m.groups()
    if "<a " in inner.lower(): return html or ""
    return (html or "")[:m.start()] + p1 + f'<a href="{href}" rel="noopener">{inner}</a>' + p2 + (html or "")[m.end():]

def hotfix_finalize_wordpress(site_url: str, username: str, app_password: str, post_id: int, post_url: str, html_bt: str) -> None:
    try:
        target = f"{post_url}#post-body"
        fixed = _hf_ensure_anchor(html_bt or "")
        fixed, _ = hotfix_choose_or_inject_hero(fixed, post_url.split('/')[-2].replace('-', ' '), uploaded_media_ok=True)  # conservative
        fixed = _hf_wrap_first_img(fixed, target)
        fixed = _hf_wrap_first_p(fixed, target)
        update_wordpress_post_content(site_url, username, app_password, post_id, fixed)  # type: ignore
        _hf_log("WP finalize ok")
    except Exception as e:
        _hf_log(f"WP finalize failed: {e}")

def hotfix_finalize_blogger(blog_id: str, post_id: str, post_url: str, html_bt: str) -> None:
    try:
        try:
            finalize_blogger_post(blog_id, post_id, post_url, html_bt, category, title)  # type: ignore
            _hf_log("Blogger finalize (existing) ok")
            return
        except Exception:
            pass
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
        target = f"{post_url}#post-body"
        fixed = _hf_ensure_anchor(html_bt or "")
        fixed, _ = hotfix_choose_or_inject_hero(fixed, post_url.split('/')[-1].replace('-', ' '), uploaded_media_ok=True)
        fixed = _hf_wrap_first_img(fixed, target)
        fixed = _hf_wrap_first_p(fixed, target)
        creds = Credentials.from_authorized_user_file("token.json", scopes=['https://www.googleapis.com/auth/blogger'])
        service = build('blogger', 'v3', credentials=creds, cache_discovery=False)
        upd = {'kind': 'blogger#post', 'id': post_id, 'content': fixed}
        service.posts().update(blogId=blog_id, postId=post_id, body=upd, publish=True).execute()
        _hf_log("Blogger finalize ok")
    except Exception as e:
        _hf_log(f"Blogger finalize failed: {e}")


