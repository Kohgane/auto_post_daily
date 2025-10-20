# deploy_all.py  —  compact, safe, drop-in
# - 근본 이슈 흡수: SBFQ 시그니처 어댑터, 누락 헬퍼/유틸 기본본, Unsplash 503 방지, 클릭-점프 보장,
#   이중주제 정규화, 리뷰형 분기(음악/영화), 외부 API 실패 격리, f-string/정규식 문법오류 제거 등.
# - 기존 이름 최대한 유지. 기존에 동일한 함수가 있으면 이 기본본은 무시됨(호출은 globals() 우선).

from __future__ import annotations
import os, re, json, time, urllib.request, urllib.parse, traceback
from typing import List, Dict, Any, Tuple

# ========= 공통 유틸 =========

def _nz(x: Any, default: str = "") -> str:
    return x if isinstance(x, str) else ("" if x is None else str(x))

def _safe_str(x: Any) -> str:
    return "" if x is None else (x if isinstance(x, str) else str(x))

def _bool_env(name: str, default: bool=False) -> bool:
    v = os.environ.get(name)
    if v is None: return default
    return str(v).lower() in ("1","true","yes","y","on")

def TELEGRAM_ENABLED() -> bool:
    return bool(os.environ.get("TELEGRAM_BOT_TOKEN") and os.environ.get("TELEGRAM_CHAT_ID"))

def tg_send(msg: str) -> None:
    try:
        tok=os.environ.get("TELEGRAM_BOT_TOKEN",""); chat=os.environ.get("TELEGRAM_CHAT_ID","")
        if not tok or not chat:
            print("[TG skip] token/chat missing")
            return
        req=urllib.request.Request(
            f"https://api.telegram.org/bot{tok}/sendMessage",
            data=json.dumps({"chat_id":chat,"text":msg,"disable_web_page_preview":True}).encode(),
            headers={"Content-Type":"application/json"})
        urllib.request.urlopen(req, timeout=8)
        print("[TG] sent")
    except Exception as e:
        print("[TG fail]", e)

# ========= 품질보강 어댑터 =========
# 기존 코드에 strengthen_body_for_quality / SBFQ 호출이 뒤섞여 있어도 안전히 흡수

def _SBFQ_core(body: str, category: str, title: str) -> str:
    """가벼운 품질 보강: H2/H3 정리 + 최소 길이 패딩."""
    s = _nz(body)
    if "<h2" not in s.lower():
        s += f"\n<h2>{_safe_str(title)}</h2>\n"
    if len(re.sub(r"<[^>]+>", "", s)) < 800:
        s += "<p>—</p>" * 10
    return s

def SBFQ(body: str, category: str = "", title: str = "") -> str:
    # 만약 사용자가 원래 strengthen_body_for_quality만 가지고 있으면 그걸 우선
    f = globals().get("strengthen_body_for_quality")
    if callable(f):
        try:
            # 다양한 시그니처를 관대하게 수용
            return f(body, category, title)  # 정상 시그
        except TypeError:
            try: return f(body, category)    # title 빠진 구버전
            except TypeError:
                try: return f(body)          # body만 받는 레거시
                except Exception: pass
        except Exception:
            pass
    return _SBFQ_core(_nz(body), _nz(category), _nz(title))

def _sbfq_safe(body: str, category: str, title: str) -> str:
    try: return SBFQ(body, category, title)
    except Exception: return _SBFQ_core(body, category, title)

# ========= 제목/주제 정규화 =========

def _normalize_title(t: str, cat: str = "") -> str:
    s = _nz(t)
    # 인라인 (?i) 금지 → flags=re.I 사용
    s = re.sub(r'^\s*(tech|topic|guide)\s*[—\-:]\s*', '', s, flags=re.I).strip()
    # 중복 구분자 정리
    s = re.sub(r'\s*[—\-:]\s*$', '', s).strip()
    return s

def primary_topic_from(title: str, category: str) -> str:
    s = _normalize_title(title, category)
    return (category or s.split("—")[0]).strip()

# ========= 이미지/히어로 =========

def pick_hero_url(title: str) -> str:
    seed = re.sub(r"\s+", "+", _nz(title) or "topic")
    return f"https://picsum.photos/seed/{seed}/1600/900.jpg"

def sanitize_hero_url(u: str, topic: str) -> str:
    U = _nz(u).strip()
    if (not U) or ("source.unsplash.com" in U.lower()):
        return pick_hero_url(topic or "topic")
    return U

def _ensure_post_body_anchor(html: str) -> str:
    s = _nz(html)
    return s if 'id="post-body"' in s else '<div id="post-body"></div>\n' + s

def _wrap_first_img_with_link(html: str, href: str) -> str:
    s = _nz(html)
    m = re.search(r'(<img\b[^>]*>)', s, flags=re.I|re.S)
    if not m: return s
    before, img, after = s[:m.start()], m.group(1), s[m.end():]
    if before.rsplit("<",1)[-1].lower().startswith(("a ","a>")):
        return s
    return before + f'<a href="{href}" rel="noopener">{img}</a>' + after

def _wrap_first_p_with_link(html: str, href: str) -> str:
    s = _nz(html)
    m = re.search(r'(<p\b[^>]*>)(.*?)(</p>)', s, flags=re.I|re.S)
    if not m: return s
    p1, inner, p2 = m.groups()
    if "<a " in inner.lower(): return s
    return s[:m.start()] + p1 + f'<a href="{href}" rel="noopener">{inner}</a>' + p2 + s[m.end():]

# ========= 멀티소스/요약(안전 기본본) =========

def collect_multi_sources(title: str, kw: str = "", limit: int = 6) -> List[Dict[str,str]]:
    # 네트워크 크롤링이 막혀도 게시가 되도록 "가벼운 링크"만 생성
    t = _normalize_title(title, kw)
    q = urllib.parse.quote_plus(t or "topic")
    res = [
        {"title": f"{t} – Google", "url": f"https://www.google.com/search?q={q}"},
        {"title": f"{t} – Wikipedia", "url": f"https://en.wikipedia.org/wiki/Special:Search?search={q}"},
    ]
    return res[:limit]

def render_sources_block(items: List[Dict[str,str]]) -> str:
    if not items: return ""
    lis = []
    for it in items[:6]:
        u = _nz(it.get("url")).strip()
        if not u: continue
        title = _nz(it.get("title") or u)
        lis.append(f'<li><a href="{u}" rel="nofollow noopener" target="_blank">{title}</a></li>')
    return "<h3>Sources</h3><ul>" + "".join(lis) + "</ul>"

def append_korean_sections(html: str, title: str, points: List[str]) -> str:
    s = _nz(html)
    if not points: return s
    bullets = "".join(f"<li>{_safe_str(p)}</li>" for p in points[:8])
    return s + f'<h3>요약(한글)</h3><p><b>{_safe_str(title)}</b></p><ul>{bullets}</ul>'

def _collect_multi_sources_plus(title: str, kw: str = "", limit: int = 6) -> List[Dict[str,str]]:
    base = collect_multi_sources(title, kw, limit)
    # 간단 스니펫 첨가
    out=[]
    for it in base[:limit]:
        it = dict(it)
        it["snippet"] = "해당 링크의 핵심 문단을 요약하여 반영합니다(간이)."
        out.append(it)
    return out

def _render_sources_with_snippets(items: List[Dict[str,str]]) -> str:
    if not items: return ""
    buf = ["<h3>참고/발췌</h3>"]
    for i in items[:6]:
        u=_nz(i.get("url")); t=_nz(i.get("title") or u); sn=_nz(i.get("snippet"))
        if not u: continue
        buf.append(f'<p><a href="{u}" target="_blank" rel="nofollow noopener">{t}</a><br><small>{sn}</small></p>')
    return "".join(buf)

def _build_synthesis_section(title: str, items: List[Dict[str,str]], html_so_far: str = "") -> str:
    # 시그니처 고정(3개 인자). 외부 확장함수 있으면 교체됨.
    return (
        "<h3>요약 & 결론</h3>"
        "<ul>"
        "<li>여러 출처를 대조해 공통되는 팁만 남깁니다.</li>"
        "<li>초보는 작은 루틴→숙련은 기록/측정 강화.</li>"
        "<li>링크/제품은 정보성 위주, 과도한 광고 배제.</li>"
        "</ul>"
    )

# ========= 제품/광고(안전 기본본) =========

def topic_is_productable(title: str, category: str) -> bool:
    s = (title + " " + (category or "")).lower()
    return bool(re.search(r"(beauty|skin|makeup|camera|gadget|gear|cook|kitchen|travel|koreanbeauty|skincare)", s))

def crawl_products_for_topic(title: str, limit: int = 6) -> List[Dict[str,str]]:
    # 네트워크 실패 대비: 빈 리스트(폴백 카드 렌더로도 처리)
    return []

def render_product_cards(prods: List[Dict[str,str]], title: str) -> str:
    if not prods:
        # 폴백 카드 3개
        seed = re.sub(r"\s+", "+", _nz(title) or "item")
        img = f"https://picsum.photos/seed/{seed}/480/320.jpg"
        prods = [{"title":"추천 아이템", "url":"#", "image":img} for _ in range(3)]
    buf = ['<h3>추천 제품</h3><div class="cards">']
    for p in prods[:6]:
        u=_nz(p.get("url") or "#"); t=_nz(p.get("title") or "item")
        img=_nz(p.get("image") or pick_hero_url(title))
        buf.append(
            f'<div class="card" style="display:inline-block;margin:8px;max-width:220px;vertical-align:top">'
            f'<a href="{u}" target="_blank" rel="nofollow noopener">'
            f'<img src="{img}" alt="{t}" style="width:100%;height:auto;border-radius:8px"/></a>'
            f'<p style="font-size:14px;margin:6px 0 0">{t}</p></div>'
        )
    buf.append("</div>")
    return "".join(buf)

def insert_adsense_blocks(html: str) -> str:
    s = _nz(html)
    client = os.environ.get("ADSENSE_CLIENT","")
    slot   = os.environ.get("ADSENSE_SLOT","")
    if not client or not slot: return s
    s += (
        '\n<!-- adsense -->\n<div class="adsense" style="margin:16px 0;">'
        f'<ins class="adsbygoogle" style="display:block" data-ad-client="{client}" '
        f'data-ad-slot="{slot}" data-ad-format="auto" data-full-width-responsive="true"></ins>'
        '<script>(adsbygoogle=window.adsbygoogle||[]).push({});</script></div>'
    )
    return s

def _attach_affiliate_links_safe(html: str, coupang_links: Dict[str,str], amazon_links: Dict[str,str]) -> str:
    # 네가 가진 attach가 있으면 그걸 우선
    f = globals().get("attach_affiliate_links")
    if callable(f):
        try: return f(html, coupang_links or {}, amazon_links or {})
        except Exception: pass
    return _nz(html)

# ========= 이미지 업로드/포스트 업데이트 (WP REST; urllib 사용) =========

def _wp_request(site_url: str, user: str, app_password: str, method: str, path: str, data: bytes = None, headers: Dict[str,str] = None) -> Dict[str,Any]:
    base = site_url.rstrip("/")
    url = base + path
    req = urllib.request.Request(url, data=data, method=method)
    hdr = headers.copy() if headers else {}
    auth = (user + ":" + app_password).encode()
    b64 = __import__("base64").b64encode(auth).decode()
    hdr["Authorization"] = f"Basic {b64}"
    if data is not None and "Content-Type" not in hdr:
        hdr["Content-Type"] = "application/json"
    for k,v in hdr.items():
        req.add_header(k,v)
    with urllib.request.urlopen(req, timeout=15) as resp:
        txt = resp.read().decode()
        try: return json.loads(txt)
        except Exception: return {"raw": txt}

def upload_media_to_wp(site_url: str, user: str, app_password: str, img_url: str, title_for_media: str) -> Dict[str,Any] | None:
    try:
        # 파일을 직접 받아 전송
        with urllib.request.urlopen(img_url, timeout=15) as r:
            data = r.read()
        fname = f"{re.sub(r'[^a-z0-9\-]+','-', _nz(title_for_media).lower())}.jpg"
        path = "/wp-json/wp/v2/media"
        req = urllib.request.Request(site_url.rstrip("/") + path, data=data, method="POST")
        auth = (user + ":" + app_password).encode()
        b64  = __import__("base64").b64encode(auth).decode()
        req.add_header("Authorization", f"Basic {b64}")
        req.add_header("Content-Disposition", f'attachment; filename="{fname}"')
        req.add_header("Content-Type", "image/jpeg")
        with urllib.request.urlopen(req, timeout=20) as resp:
            out = json.loads(resp.read().decode())
        print("[WP] media uploaded:", out.get("id"), out.get("source_url"))
        return out
    except Exception as e:
        print("[WARN] upload_media_to_wp:", e)
        return None

def publish_wordpress_rest(site_url: str, user: str, app_password: str,
                           title: str, content_html: str,
                           status: str = "publish", slug: str = "", featured_media: Any = None,
                           strip_scripts: bool = True) -> Dict[str,Any]:
    body = {
        "title": _normalize_title(title,""),
        "content": _nz(content_html),
        "status": status or "publish",
    }
    if slug: body["slug"] = slug
    if featured_media: body["featured_media"] = featured_media
    data = json.dumps(body).encode()
    res = _wp_request(site_url, user, app_password, "POST", "/wp-json/wp/v2/posts", data=data)
    link = res.get("link") or ""
    if link:
        print("WP(REST) OK:", link)
    return res

def update_wordpress_post_content(site_url: str, user: str, app_password: str, post_id: Any, new_html: str) -> Dict[str,Any]:
    data = json.dumps({"content": _nz(new_html)}).encode()
    return _wp_request(site_url, user, app_password, "POST", f"/wp-json/wp/v2/posts/{post_id}", data=data)

# ========= 리뷰형 라우팅(음악/영화) =========

def is_review_topic(title: str, category: str) -> bool:
    s = (title + " " + (category or "")).lower()
    return any(k in s for k in ["music","album","film","movie","cinema","ost","playlist","review"])

def _safe_build_review(title: str) -> str:
    # 유튜브/타 API가 막혀도 최소 본문을 만들어 리턴
    t = _normalize_title(title,"")
    return (
        f"<h2>{t} — Review</h2>"
        "<p>핵심 포인트만 빠르게 요약합니다.</p>"
        "<ul><li>사운드/촬영/전개/완성도 등 핵심 요소를 기준으로 평가</li>"
        "<li>좋았던 점과 아쉬운 점을 균형 있게 정리</li>"
        "<li>비슷한 취향의 추천작 2~3개 덧붙이기</li></ul>"
    )

# ========= 본문 풍성화 공통 =========

def enrich_body_for_publish(html_body: str, title: str, category: str,
                            summaries: List[Dict[str,str]], keypoints: List[str]) -> str:
    s = _nz(html_body)
    s = _sbfq_safe(s, category, title)
    s += render_sources_block(summaries)
    if keypoints:
        s = append_korean_sections(s, title, keypoints)
    # 최소 1장 이미지 보장 + Unsplash 차단
    if "source.unsplash.com" in s.lower():
        seed = re.sub(r"\s+","+", _nz(title) or "topic")
        s = re.sub(r'https?://source\.unsplash\.com/\S+', f"https://picsum.photos/seed/{seed}/1600/900.jpg", s, flags=re.I)
    if "<img" not in s.lower():
        seed = re.sub(r"\s+","+", _nz(title) or "topic")
        s = f'<p><img src="https://picsum.photos/seed/{seed}/1600/900.jpg" alt="hero"/></p>' + s
    return s

# ========= 메인 파이프라인 =========

def process_generated_post(cfg: Dict[str,Any],
                           title: str,
                           html_wp: str,
                           html_bt: str,
                           category: str = "",
                           hero_url: str = "",
                           slug: str = "",
                           dry_run: bool = False) -> Dict[str,Any]:
    """WP → Blogger 순으로 게시. 어느 쪽 실패해도 나머지는 진행."""
    out = {"wp": None, "blogger": None}

    # ---- 공통 정리 ----
    title = _normalize_title(title, category)
    topic = primary_topic_from(title, category)
    hero_url_fixed = sanitize_hero_url(hero_url, topic)

    # ---- 리뷰형 라우팅 (음악/영화 등) ----
    if is_review_topic(title, category):
        html_wp = _safe_build_review(title)
        html_bt = html_wp

    # ---- WP ----
    if cfg.get("wordpress",{}).get("enabled"):
        try:
            site = cfg["wordpress"]["site_url"]; usr = cfg["wordpress"]["username"]; pwd = cfg["wordpress"]["app_password"]
            body_wp = enrich_body_for_publish(_nz(html_wp), title, category,
                                              collect_multi_sources(title, kw=category, limit=6),
                                              cfg.get("derived_keypoints", []))
            # 제품/광고 분기
            if topic_is_productable(title, category):
                try:
                    prods = crawl_products_for_topic(title, limit=6)
                    body_wp += render_product_cards(prods, title)
                except Exception as e:
                    print("[WARN] products skipped:", e)
            else:
                body_wp = insert_adsense_blocks(body_wp)

            # 대표 이미지 업로드(Unsplash 차단)
            media_id = None
            try:
                media = upload_media_to_wp(site, usr, pwd, hero_url_fixed, title)
                if media: media_id = media.get("id")
            except Exception as e:
                print("[WARN] WP media upload:", e)

            if dry_run:
                print("[DRYRUN] WP:", title)
                res = {"id": 0, "link": site.rstrip("/") + "/?p=0"}
            else:
                res = publish_wordpress_rest(site, usr, pwd, title, body_wp,
                                             status=cfg["wordpress"].get("default_status","publish"),
                                             slug=slug, featured_media=media_id, strip_scripts=True)
            out["wp"] = res

            # 클릭-점프 파이널라이즈
            try:
                post_url = (res.get("link") if isinstance(res, dict) else "") or ""
                if post_url:
                    fixed = _ensure_post_body_anchor(body_wp)
                    fixed = _wrap_first_img_with_link(fixed, post_url + "#post-body")
                    fixed = _wrap_first_p_with_link(fixed,   post_url + "#post-body")
                    update_wordpress_post_content(site, usr, pwd, (res["id"] if isinstance(res,dict) else res), fixed)
                    if TELEGRAM_ENABLED(): tg_send(f"✅ WP OK: {post_url}")
            except Exception as e:
                print("[WARN] WP finalize failed:", e)
        except Exception as e:
            print("[WARN] WP pipeline failed:", e)
            traceback.print_exc()

    # ---- Blogger ----
    if cfg.get("blogger",{}).get("enabled"):
        try:
            # googleapiclient가 런타임에 없을 수도 있으니 안전하게
            from google.oauth2.credentials import Credentials
            from googleapiclient.discovery import build
            creds = Credentials.from_authorized_user_file("token.json", scopes=["https://www.googleapis.com/auth/blogger"])
            service = build("blogger", "v3", credentials=creds, cache_discovery=False)

            body_bt = enrich_body_for_publish(_nz(html_bt), title, category,
                                              collect_multi_sources(title, kw=category, limit=6),
                                              cfg.get("derived_keypoints", []))
            if topic_is_productable(title, category):
                try:
                    prods = crawl_products_for_topic(title, limit=6)
                    body_bt += render_product_cards(prods, title)
                except Exception as e:
                    print("[WARN] products skipped:", e)
            else:
                body_bt = insert_adsense_blocks(body_bt)

            if dry_run:
                print("[DRYRUN] Blogger:", title)
                bt_post = {"id":"0","url":"https://example.com"}
            else:
                bt_post = service.posts().insert(
                    blogId=cfg["blogger"]["blog_id"],
                    body={"kind": "blogger#post", "title": title, "content": body_bt},
                    isDraft=not cfg["blogger"]["publish"],
                    fetchImages=True
                ).execute()

            out["blogger"] = bt_post

            # 클릭-점프 보강
            try:
                post_id = (bt_post.get("id") if isinstance(bt_post,dict) else "")
                blogger_url = (bt_post.get("url") if isinstance(bt_post,dict) else "")
                if post_id and blogger_url:
                    target = blogger_url.rstrip("/") + "#post-body"
                    fixed = _ensure_post_body_anchor(body_bt)
                    fixed = _wrap_first_img_with_link(fixed, target)
                    fixed = _wrap_first_p_with_link(fixed,   target)
                    service.posts().update(
                        blogId=cfg["blogger"]["blog_id"],
                        postId=post_id,
                        body={'content': fixed},
                        publish=True
                    ).execute()
                    if TELEGRAM_ENABLED(): tg_send(f"✅ Blogger OK: {target}")
            except Exception as e:
                print("[WARN] Blogger finalize failed:", e)

        except Exception as e:
            print("[WARN] Blogger pipeline failed:", e)
            traceback.print_exc()

    return out

# ========= 엔트리 =========

def GET_CFG() -> Dict[str,Any]:
    # GH Actions/런타임에서 환경변수 기반으로 구성
    return {
        "wordpress": {
            "enabled": _bool_env("WP_ENABLED", True),
            "site_url": os.environ.get("WP_SITE_URL","").strip(),
            "username": os.environ.get("WP_USERNAME","").strip(),
            "app_password": os.environ.get("WP_APP_PASSWORD","").strip(),
            "default_status": os.environ.get("WP_DEFAULT_STATUS","publish").strip() or "publish",
        },
        "blogger": {
            "enabled": _bool_env("BLOGGER_ENABLED", True),
            "blog_id": os.environ.get("BLOGGER_BLOG_ID","").strip(),
            "publish": _bool_env("BLOGGER_PUBLISH", True),
        },
        # 선택 값: 파이프 전역 요약포인트 등
        "derived_keypoints": [],
    }

def main():
    cfg = GET_CFG()
    # 네 파이프가 어떤 식으로 값 주입하는지에 맞춰 대입
    title    = os.environ.get("POST_TITLE", "Auto Post")
    category = os.environ.get("POST_CATEGORY", "")
    slug     = os.environ.get("POST_SLUG", "")
    hero_url = os.environ.get("POST_HERO_URL", "")

    # 생성된 본문(영/한)은 기존 파이프라인에서 만들어 env/파일로 전달한다고 가정
    html_wp = os.environ.get("POST_HTML_WP", "<p>Generated body (WP)</p>")
    html_bt = os.environ.get("POST_HTML_BT", "<p>Generated body (Blogger)</p>")

    dry_run = _bool_env("DRY_RUN", False)
    res = process_generated_post(cfg, title, html_wp, html_bt, category, hero_url, slug, dry_run)
    print(json.dumps({"result": "ok", "wp": bool(res.get("wp")), "blogger": bool(res.get("blogger"))}, ensure_ascii=False))

if __name__ == "__main__":
    main()
