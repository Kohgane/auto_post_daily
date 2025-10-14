# ========================= [A] 공용 헬퍼(추가/교체) =========================
import re, os, html, json, random, traceback
from bs4 import BeautifulSoup
import requests

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122 Safari/537.36"

def _req(url, params=None, timeout=12):
    headers = {"User-Agent": UA, "Accept-Language": "ko,en;q=0.9"}
    r = requests.get(url, params=params, headers=headers, timeout=timeout)
    r.raise_for_status()
    return r

def _strip_html(t): 
    return re.sub(r"(?is)<[^>]+>", " ", t or "").strip()

def _shorten(t, n=900):
    t = (t or "").strip()
    return (t[:n] + "…") if len(t) > n else t

def _p(s): return f"<p>{s}</p>"
def _h2(s): return f"<h2>{s}</h2>"
def _ul(xs): return "<ul>" + "".join(f"<li>{x}</li>" for x in xs if x) + "</ul>"

# --- DDG HTML 크롤러(외부키 없이 동작) ---
def _ddg(q: str, n=6):
    out = []
    try:
        r = _req("https://duckduckgo.com/html/", params={"q": q}, timeout=12)
        soup = BeautifulSoup(r.text, "html.parser")
        for res in soup.select("div.result__body"):
            a = res.select_one("a.result__a")
            s = res.select_one("a.result__snippet") or res.select_one("div.result__snippet")
            if not a: continue
            out.append({
                "title": _strip_html(a.get_text(" ", strip=True)),
                "url": a.get("href"),
                "desc": _strip_html(s.get_text(" ", strip=True) if s else "")
            })
            if len(out) >= n: break
    except Exception as e:
        print("[WARN] _ddg failed:", e)
    return out

def _fetch_excerpt(url: str):
    try:
        r = _req(url, timeout=10)
        htmlt = r.text
        m = re.search(r'(?is)<meta\s+name=["\']description["\']\s+content=["\']([^"\']+)', htmlt)
        if m: 
            return _shorten(_strip_html(m.group(1)), 450)
        soup = BeautifulSoup(htmlt, "html.parser")
        for p in soup.select("p"):
            t = _strip_html(p.get_text(" ", strip=True))
            if len(t) > 80: 
                return _shorten(t, 450)
    except Exception as e:
        print("[WARN] excerpt fail:", e)
    return ""

# --- 품질/길이 보강 (title 인자 누락 에러 수정) ---
def strengthen_body_for_quality(body_html: str, category: str, title: str):
    plain = _strip_html(body_html)
    if len(plain) >= 1200:
        return body_html
    add = []
    add.append(_h2("Practical checklist"))
    add.append(_ul([
        "One small action today",
        "Weekly 15-minute reset",
        "Keep ≤7 tags",
        "Search-first workflow"
    ]))
    add.append(_h2("Related reads"))
    add.append(_ul([
        "Inflation explained simply",
        "Why GDP matters",
        "Market rotation explained"
    ]))
    return body_html + "\n" + "\n".join(add)

# --- 카테고리 표시명(짧은 한글 타이틀 용) ---
def display_name(category: str) -> str:
    m = {
        "movies":"영화","movie":"영화","film":"영화",
        "music":"음악","track":"음악",
        "economy":"경제","tech":"테크","books":"도서",
        "kcafes":"K-카페","travel":"여행"
    }
    return m.get((category or "").lower().strip(), category or "글")

# --- 본문 첫 이미지 src 추출 ---
def get_first_image_src(s: str|None) -> str|None:
    if not s: return None
    m = re.search(r'<img[^>]+src="([^"]+)"', s, flags=re.I)
    return m.group(1) if m else None

# --- 안전한 이미지쿼리(공백/기호 정리) ---
def _safe_img_query(q: str) -> str:
    q = (q or "").strip()
    q = re.sub(r"[^A-Za-z0-9가-힣 ,:/._-]+", " ", q)
    q = re.sub(r"\s+", " ", q).strip()
    return q or "photo"

# --- 썸네일(목록→본문)용 배너 삽입 ---
def _inject_selflink_banner_top(s: str, url_placeholder: str, hero: str | None) -> str:
    if 'class="post-hero-self"' in (s or ""):   # ← 이미 있으면 재삽입 금지
        return s
    hero_src = hero or get_first_image_src(s)
    if not hero_src:
        return s
    banner = (
        f'<p class="post-hero-self" style="margin:0 0 18px 0">'
        f'<a href="{url_placeholder}" class="selflink" rel="noopener">'
        f'<img src="{html.escape(hero_src)}" alt="" style="max-width:100%;height:auto;border-radius:12px"/></a></p>'
    )
    m = re.search(r'(<h[12][^>]*>)', s or "", flags=re.I)
    return s[:m.start()] + banner + s[m.start():] if m else banner + (s or "")

# --- 리뷰(영화/음악): 본문 안 첫 n개 이미지를 외부 링크로 강제 래핑 ---
def _wrap_first_n_imgs_with_external_link(s: str, href: str, n: int = 2) -> str:
    if not href: return s
    out, cnt = s, 0
    for m in re.finditer(r'(<img[^>]+src="[^"]+"[^>]*>)', out, flags=re.I|re.S):
        if cnt >= n: break
        tag = m.group(1)
        # 이미 a로 감싸져 있으면 skip
        around = out[max(0, m.start()-120):m.end()+120]
        if re.search(r'<a\s+[^>]*>\s*<img[^>]+>\s*</a>', around, flags=re.I|re.S):
            continue
        wrap = f'<a href="{html.escape(href)}" target="_blank" rel="noopener nofollow sponsored ugc">{tag}</a>'
        out = out.replace(tag, wrap, 1)
        cnt += 1
    return out

# --- (제휴 포함) 외부 <a> 보호/복원 : 퍼블리시 전후 href 깨짐 방지 ---
_AFF_MARK = "__AFF_PROTECT__"
def protect_affiliate_anchors(s: str) -> str:
    def repl(m):
        a = m.group(0)
        return a.replace("<a", f"<{_AFF_MARK}a").replace("</a>", f"</{_AFF_MARK}a>")
    return re.sub(r"<a\s+[^>]*href=\"https?://[^\"']+\"[^>]*>.*?</a>", repl, s, flags=re.I|re.S)

def unprotect_affiliate_anchors(s: str) -> str:
    return s.replace(f"<{_AFF_MARK}a", "<a").replace(f"</{_AFF_MARK}a>", "</a>")

# --- 제휴 링크 찾아 래핑(쿠팡/아마존 맵 키 기반) ---
def _find_affiliate_link(key: str, coupang_links: dict, amazon_links: dict) -> str|None:
    if not key: return None
    k = key.strip().lower()
    for kk, vv in (coupang_links or {}).items():
        if kk.lower() == k and vv: return vv
    for kk, vv in (amazon_links or {}).items():
        if kk.lower() == k and vv: return vv
    return None

def _linkify_affiliate_images(s: str, coupang_links: dict, amazon_links: dict) -> str:
    """
    <img data-aff="coupang:키"> / <img data-aff="amazon:키"> 만 감싼다.
    매핑 실패면 래핑하지 않는다(깨진 앵커 방지).
    """
    out = s
    def _find_aff(key: str):
        key_l = (key or "").strip().lower()
        for k,v in (coupang_links or {}).items():
            if k.lower() == key_l: return v
        for k,v in (amazon_links or {}).items():
            if k.lower() == key_l: return v
        return None

    for m in re.finditer(r'(<img[^>]+data-aff="([^":]+):([^"]+)"[^>]*>)', out, flags=re.I):
        full, vendor, key = m.group(1), m.group(2).lower(), m.group(3).strip()
        href = _find_aff(key) if vendor in ("coupang","amazon") else None
        if href:
            wrap = f'<a href="{_html.escape(href)}" target="_blank" rel="noopener nofollow sponsored ugc">{full}</a>'
            out = out.replace(full, wrap, 1)
        # else: 건드리지 않음
    return out

# --- 간단 병치 페이지(EN/KO) ---
def build_bilingual_page(title_en: str, body_en: str, title_ko: str, body_ko: str, cfg: dict, _):
    # 제목 EN/KO 병기
    page_title = f"{title_en} / {title_ko}"
    html = (
        f"<h1>{html.escape(page_title)}</h1>"
        f"<section class='section-en'><h2>[EN] {html.escape(title_en)}</h2>{body_en}</section>"
        f"<hr style='margin:2em 0;border:0;border-top:1px dashed #ccc'/>"
        f"<section class='section-ko'><h2>[KO] {html.escape(title_ko)}</h2>{body_ko}</section>"
    )
    return page_title, html

# --- 본문이 너무 짧으면 안전 보강 ---
def _ensure_min_length(body_html: str, min_plain: int = 1000) -> str:
    if len(_strip_html(body_html)) >= min_plain: return body_html
    add = [
        _h2("Notes"),
        _ul(["Saved for quick reference.", "Will update this section as sources grow."]),
    ]
    return body_html + "\n" + "\n".join(add)

# ========================= [B] 메인 처리 (교체) =========================
def process_generated_post(category, title, body, img_query, seed_kw, cfg, coupang_links, amazon_links, dry_run=True):
    """
    - 크롤링 내용(가능 시) + 기존 body 병합
    - 리뷰(영화·음악): 본문 첫 2장 외부 링크(TMDB/YouTube/Spotify 등) 강제
    - 상단 히어로 배너(__SELF_URL__)로 '목록 썸네일 클릭 → 본문' 보장 (WP/블로거 공통)
    - 제휴 링크 이미지/텍스트 래핑 (쿠팡/아마존)
    - EN/KO 병기, 한국어 블록 비면 안전 대체문구
    - 보호/복원(aff) 순서 고정
    """
    import re as _re

    # ── 0) 안전 기본값 ──────────────────────────────────────────
    title = title or f"{category} post"
    body  = body or ""
    seed_kw = seed_kw or []
    img_query = img_query or f"{title} {category}"
    slug = slugify(title)
    cat = (category or "").lower().strip()
    
    # ---- Fallback topic crawler (non-review) ----
    def _crawl_snippets_for_topic(title: str, category: str, limit: int = 4) -> str:
        """짧은 본문/크롤 실패 시 DDG에서 3~4개 발췌 묶음"""
        html_parts = []
        try:
            q = f"{title} {category} guide tips review"
            hits = _ddg(q, limit + 2)
            took = 0
            for it in hits:
                ex = _fetch_excerpt(it["url"])
                if not ex:
                    continue
                html_parts.append(
                    f'<blockquote>{_html.escape(ex)}'
                    f'<br><a href="{_html.escape(it["url"])}" target="_blank" rel="noopener" '
                    f'style="font-size:0.9em;color:#666">{_html.escape(it["title"])}</a></blockquote>'
                )
                took += 1
                if took >= limit:
                    break
        except Exception as e:
            print("[CRAWL] topic snippets fail:", e)
        return "\n".join(html_parts)

    def _build_topic_body_nonreview(title: str, category: str) -> tuple[str, str]:
        """패션/테크/건강/경제 등 비-리뷰 글의 EN/KO를 안전 골격 + 크롤 스니펫으로 생성"""
        # EN
        en = []
        en.append(_p(f"This is a practical take on <b>{_html.escape(title)}</b>. Fast checklist first, details after."))
        en.append(_h2("Quick structure"))
        en.append(_ul([
            "Start with what you already wear/use",
            "Add one upgrade at a time",
            "Keep ≤7 tags / categories",
            "Weekly 15-minute reset"
        ]))
        sn = _crawl_snippets_for_topic(title, category, limit=4)
        if sn:
            en.append(_h2("From the web"))
            en.append(sn)
        en_body = _ensure_min_length("\n".join(en), min_plain=1000)

        # KO
        ko = []
        ko.append(_p(f"<b>{_html.escape(title)}</b>를 ‘빨리 적용 가능한 순서’로 정리합니다."))
        ko.append(_h2("빠른 구조"))
        ko.append(_ul([
            "지금 입는/쓰는 것부터 정리",
            "업그레이드는 한 번에 하나",
            "태그/범주 7개 이하 유지",
            "주 15분 리셋"
        ]))
        if sn:
            ko.append(_h2("웹에서 발췌"))
            ko.append(sn)  # 인용은 원문 유지(헤더만 한글)
        ko_body = _ensure_min_length("\n".join(ko), min_plain=800)
        return en_body, ko_body
    
    # ── 1) 바디 + 크롤링 스니펫 합치기 ──────────────────────────
    #    (리뷰면 제목/채널/작품명으로 DDG 스니펫 붙임)
    merged = body
    try:
        q = f"{title} {category} review analysis" if cat in ("movies","movie","film","music","track","tracks") else f"{title} {category} explainer guide"
        ddg = _ddg(q, 5)
        if ddg:
            merged += _h2("From the web")
            for it in ddg[:3]:
                ex = _fetch_excerpt(it["url"])
                if ex:
                    merged += f'\n<blockquote>{html.escape(ex)}<br><a href="{html.escape(it["url"])}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">{html.escape(it["title"])}</a></blockquote>'
    except Exception as e:
        print("[CRAWL FAIL] use local generated body")
    
    # ── 1) 바디 + 크롤링 스니펫 합치기 ──────────────────────────
    merged = body or ""
    try:
        is_review = cat in ("movies","movie","film","music","track","tracks")
        if is_review:
            q = f"{title} {category} review analysis"
            hits = _ddg(q, 5)
            if hits:
                merged += _h2("From the web")
                for it in hits[:3]:
                    ex = _fetch_excerpt(it["url"])
                    if ex:
                        merged += (f'\n<blockquote>{_html.escape(ex)}<br>'
                                   f'<a href="{_html.escape(it["url"])}" target="_blank" rel="noopener" '
                                   f'style="font-size:0.9em;color:#666">{_html.escape(it["title"])}</a></blockquote>')
        else:
            # 비-리뷰인데 merged가 짧으면 '무조건' 안전 골격 생성
            if len(re.sub(r"(?is)<[^>]+>", "", merged).strip()) < 300:
                en_fallback, ko_fallback = _build_topic_body_nonreview(title, category)
                merged = en_fallback
                # KO 기본값(오버라이드가 비었을 때만)
                locals()["__KO_DEFAULT__"] = {"title": f"{display_name(category)}", "body": ko_fallback}
    except Exception as e:
        print("[CRAWL FAIL] use local generated body")
    
    # ── 2) 이미지 확보 + 히어로 ──────────────────────────────────
    hero_url = get_first_image_src(merged) or get_first_image_src(body)

    # KO 본문 확보 (오버라이드 우선, 없으면 위에서 만든 기본)
    ko_override = (cfg.get("auto") or {}).get("__ko_override") or {}
    ko_title = (ko_override.get("title") or "").strip() or (locals().get("__KO_DEFAULT__", {}).get("title")) or f"{display_name(category)}"
    ko_body  = (ko_override.get("body")  or "").strip() or (locals().get("__KO_DEFAULT__", {}).get("body"))  or "<p>핵심만 간단히 정리해 드립니다.</p>"

    # EN 본문은 merged 사용
    html_en = merged
    page_title, html = build_bilingual_page(title, html_en, ko_title, ko_body, cfg, None)

    # ── 5) 리뷰: 본문 첫 2장 외부 링크로 래핑 ───────────────────
    def _pick_best_external_href(s: str) -> str | None:
        # TMDB/YouTube/Spotify/IMDB 순
        for pat in (r'https?://www\.themoviedb\.org/[^"\']+',
                    r'https?://(www\.)?youtube\.com/[^"\']+',
                    r'https?://(music\.)?youtube\.com/[^"\']+',
                    r'https?://open\.spotify\.com/[^"\']+',
                    r'https?://(www\.)?imdb\.com/[^"\']+'):
            m = _re.search(pat, s, flags=_re.I)
            if m: return m.group(0)
        m = _re.search(r'href="(https?://[^"]+)"', s, flags=_re.I)
        return m.group(1) if m else None

    if cat in ("movies","movie","film","music","track","tracks"):
        ext = _pick_best_external_href(html_all)
        if ext:
            html_all = _wrap_first_n_imgs_with_external_link(html_all, ext, n=2)

    # ── 6) 목록 썸네일 → 본문 이동(히어로 배너) ─────────────────
    html_all = _inject_selflink_banner_top(html_all, "__SELF_URL__", hero_url)

    # ── 7) 제휴 이미지 강제 링크화 ─────────────────────────────
    try:
        html_all = _linkify_affiliate_images(html_all, coupang_links or {}, amazon_links or {})
    except Exception as e:
        print("[WARN] affiliate linkify failed:", e)

    # ── 8) 품질/길이 보강 + SEO 파이프라인(보호/복원 레일) ────
    try:
        prot = protect_affiliate_anchors(html_all)
        hero_final = hero_url or get_first_image_src(prot)
        prot = inject_seo_meta(title, prot, hero_final, keywords=seed_kw)     # (네 기존 함수 사용)
        prot = inject_cta_box(prot, category, title, after_n=-1)             # (네 기존 함수 사용)
        prot = strengthen_body_for_quality(prot, category, title)
        prot = humanize_text(prot)                                           # (네 기존 함수 사용)
        prot = attach_sources_if_needed(category, prot)                       # (네 기존 함수 사용)
        html_all = unprotect_affiliate_anchors(prot)
    except Exception as e:
        print("[WARN] quality/seo pipeline failed:", e)

    # ── 9) 플랫폼별 사본 생성 ───────────────────────────────────
    ads_cfg = (cfg.get("ads") or {}).get("adsense") or {}
    ads_client, ads_slot = ads_cfg.get("client"), ads_cfg.get("slot")

    # WordPress
    html_wp = _prepare_platform_html(html_all, "wp")  # (네 기존 함수)
    html_wp = inject_ads_and_affiliates(              # (네 기존 함수)
        html=html_wp, adsense_code=None,
        notice_html=cfg["coupang_notice"]["notice_html"], category=category,
        affiliates_cfg=cfg["affiliates"], coupang_links=coupang_links, amazon_links=amazon_links,
        adsense_insert_after=ads_cfg.get("insert_after_paragraph", 4),
        affiliates_insert_at="end", adsense_marker=ads_cfg.get("marker"),
        notice_marker=cfg["coupang_notice"].get("marker"),
    )

    # Blogger
    html_bt = _prepare_platform_html(html_all, "blogger")  # (네 기존 함수)
    html_bt = normalize_images_for_blogger(html_bt)        # (네 기존 함수)
    html_bt = inject_ads_and_affiliates(                   # (네 기존 함수)
        html=html_bt, adsense_code=None,
        notice_html=cfg["coupang_notice"]["notice_html"], category=category,
        affiliates_cfg=cfg["affiliates"], coupang_links=coupang_links, amazon_links=amazon_links,
        adsense_insert_after=ads_cfg.get("insert_after_paragraph", 4),
        affiliates_insert_at="end", adsense_marker=ads_cfg.get("marker"),
        notice_marker=cfg["coupang_notice"].get("marker"),
    )
    html_bt = inject_adsense_balanced(html_bt, ads_client, ads_slot, max_ads=2)  # (네 기존 함수)

    # ── 10) 한국어만 최종 폴리싱(자연화) ────────────────────────
    def _apply_to_ko_segment(s, fn):
        # 네 기존에 있던 헬퍼가 있다면 그걸 쓰고, 없으면 단순 치환 패스
        try:
            return _apply_to_ko_segment(s, fn)
        except Exception:
            return s
    try:
        html_all = _apply_to_ko_segment(html_all, polish_korean_text_block)
        html_wp  = _apply_to_ko_segment(html_wp,  polish_korean_text_block)
        html_bt  = _apply_to_ko_segment(html_bt,  polish_korean_text_block)
    except Exception:
        pass

    print("[DEBUG] placeholder present in WP?", "__SELF_URL__" in html_wp)

    # ── 11) 퍼블리시 (WP→Blogger) ─────────────────────────────
    featured_id = None

    # WordPress
    if cfg["wordpress"]["enabled"]:
        if dry_run:
            print("[DRYRUN] WP:", title)
        else:
            try:
                base = (cfg["wordpress"].get("site_url") or cfg["wordpress"].get("xmlrpc_url") or "").rstrip("/")
                # 이미지 2장 업로드 → src 치환
                img_srcs = extract_img_srcs(html_wp, limit=2)                 # (네 기존 함수)
                uploaded_map = {}
                for idx, url in enumerate(img_srcs):
                    media = upload_media_to_wp(                                # (네 기존 함수)
                        base, cfg["wordpress"]["username"], cfg["wordpress"]["app_password"],
                        url, filename_hint=f"{title}-{idx+1}"
                    )
                    if media:
                        wp_media_url = media.get("source_url") or url
                        uploaded_map[url] = wp_media_url
                        if idx == 0 and not featured_id:
                            featured_id = media.get("id")
                for old, new in uploaded_map.items():
                    html_wp = html_wp.replace(old, new)

                # 발행
                res = publish_wordpress_rest(                                  # (네 기존 함수)
                    cfg["wordpress"].get("site_url") or cfg["wordpress"].get("xmlrpc_url"),
                    cfg["wordpress"]["username"], cfg["wordpress"]["app_password"],
                    title, html_wp, status=cfg["wordpress"]["default_status"],
                    slug=slug, featured_media=featured_id, strip_scripts=True,
                )
                wp_id = res.get("id"); wp_url = res.get("link")
                print("WP(REST) OK:", wp_url)

                # 배너 __SELF_URL__ → 실제 글 URL 치환
                if wp_id and wp_url:
                    updated_html = html_wp.replace("__SELF_URL__", wp_url)
                    if updated_html != html_wp:
                        updated_html = _fix_en_ko_josa(fix_korean_particles(updated_html))  # (네 기존 함수 2종)
                        update_wordpress_post_content(                                      # (네 기존 함수)
                            cfg["wordpress"].get("site_url") or cfg["wordpress"].get("xmlrpc_url"),
                            cfg["wordpress"]["username"], cfg["wordpress"]["app_password"],
                            wp_id, updated_html
                        )
                        print("WP updated(html placeholder → post URL + anchor unprotect)")
            except Exception as e:
                print("[WARN] WP publish flow failed:", e)
                traceback.print_exc()

    # Blogger
    if cfg["blogger"]["enabled"]:
        if dry_run:
            print("[DRYRUN] Blogger:", title)
        else:
            try:
                from google.oauth2.credentials import Credentials
                from googleapiclient.discovery import build
                creds = Credentials.from_authorized_user_file(
                    "token.json",
                    scopes=["https://www.googleapis.com/auth/blogger"]
                )
                service = build("blogger", "v3", credentials=creds, cache_discovery=False)

                # 게시
                post = service.posts().insert(
                    blogId=cfg["blogger"]["blog_id"],
                    body={"kind":"blogger#post", "title": title, "content": html_bt},
                    isDraft=not cfg["blogger"]["publish"],
                    fetchImages=True,
                ).execute()

                post_id = post.get("id")
                post_url = post.get("url")
                print("[DEBUG] blogger_id:", post_id, "blogger_url:", post_url)

                # __SELF_URL__ → 실제 글 URL (목록 썸네일 클릭 이슈 해결)
                if post_id and post_url:
                    updated_html = (html_bt or "").replace("__SELF_URL__", post_url)
                    post = service.posts().update(
                        blogId=cfg["blogger"]["blog_id"],
                        postId=post_id,
                        body={"kind":"blogger#post","id":post_id,"title":title,"content":updated_html},
                        publish=cfg["blogger"]["publish"],
                    ).execute()
                    print("[Blogger] finalized: selflink + first-img wrapped")
                    print("Blogger OK:", post.get("url") or post.get("id"))
            except Exception as e:
                print("[WARN] Blogger publish failed:", e)
                traceback.print_exc()

    # Tistory pack (미리보기/백업)
    html_tis = wrap_first_media_block_with_link(html_all, "__SELF_URL__")      # (네 기존 함수)
    pack_path = build_tistory_pack(title, html_tis)                             # (네 기존 함수)
    print("Tistory pack:", pack_path)

    # 로그
    print("=== DEBUG PREBUILT ===")
    print("TITLE:", title)
    print("IMG_QUERY_SAFE:", _safe_img_query(img_query))
    print("HERO_URL:", hero_url or get_first_image_src(html_all))
    # _first_text는 네 파일에 이미 있으니 그대로 사용
    print("BODY_EN_PREVIEW:", _first_text(merged))
    print("HTML_PREVIEW:", _first_text(html_all, 300))

    return {"category": category, "title": title, "slug": slug, "tistory_pack": pack_path}