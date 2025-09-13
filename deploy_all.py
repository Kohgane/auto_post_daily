# -*- coding: utf-8 -*-
"""
AUTO CONTENT + ONLINE IMAGES + MULTI-PUBLISH (FINAL)
- WordPress: REST API (Application Password, Basic Auth)
- Blogger: HTML 본문 그대로 반영
- Tistory: 반자동 HTML 팩 생성 (모바일 업로드 용이)
- 광고(AdSense) / 제휴(쿠팡·아마존) 삽입 + 중복 방지
- Openverse로 이미지 3장 자동 삽입(대표1+본문2)
- posts/ 폴더가 비어도 매 실행 1개 자동 생성 (주제 로테이션)
- --apply / --dry-run 플래그 + APPLY=true/false 환경변수 모두 지원
필요 패키지: requests, markdown, python-frontmatter,
            google-api-python-client, google-auth, google-auth-oauthlib
"""

import os, json, glob, re, sys, random, tempfile
from datetime import datetime
import requests
import markdown
import base64  # REST Basic Auth에 필요
from cloudinary_uploader import init_cloudinary, upload_local_image

# --- REST 게시 보조 헬퍼 ---
def _strip_scripts(html: str) -> str:
    """REST로 보낼 때만 <script> 제거 (WAF/플러그인 406 회피)"""
    return re.sub(r'(?is)<script[^>]*>.*?</script>', '', html)

def _wp_base_url_from_xmlrpc(url: str) -> str:
    """https://site.com/xmlrpc.php -> https://site.com"""
    return re.sub(r'/xmlrpc\.php$', '', url.rstrip('/'))
# --- /REST 게시 보조 헬퍼 ---

# ========================= ENV CONFIG =========================
# (어딘가 위쪽 유틸 근처에 추가)
def _create_clipboard_files(pack_path: str, title: str) -> tuple[str, str]:
    base, _ = os.path.splitext(pack_path)
    clip_html = base + ".clipboard.html"
    title_txt = base + ".title.txt"
    try:
        html = open(pack_path, "r", encoding="utf-8").read()
        # REST 보낼 때처럼 스크립트는 제거(티스토리도 앱/모바일에서 안전)
        html_clip = _strip_scripts(html)
        open(clip_html, "w", encoding="utf-8").write(html_clip)
    except Exception as e:
        print("[WARN] make clipboard failed:", e)
    try:
        open(title_txt, "w", encoding="utf-8").write(title)
    except Exception as e:
        print("[WARN] write title.txt failed:", e)
    print("Clipboard files:", os.path.basename(clip_html), os.path.basename(title_txt))
    return clip_html, title_txt

def env_cfg():
    return {
        "posts_dir": os.getenv("POSTS_DIR", "posts"),

        # ===================== 자동 생성 설정 =====================
        "auto": {
            "rotation": [
                "fashion", "travel", "self-improvement", "photography",
                "koreanbeauty", "coffee", "music", "movies",
                "books", "economy", "crypto", "k_cafes",
                "tech", "health"  # ★ 추가
            ],
            "keyword_bank": {
                "fashion": ["capsule wardrobe", "style basics", "fit guide", "color theory"],
                "travel": ["carry-on packing", "budget itinerary", "hidden gems", "local food tips"],
                "self-improvement": ["habit stacking", "time blocking", "goal setting", "mindfulness"],
                "photography": ["composition", "natural light", "prime lens", "editing workflow"],
                "koreanbeauty": ["double cleansing", "essence", "SPF routine", "skin barrier"],
                "coffee": ["hand drip", "single origin", "brew ratio", "Korean café"],
                "music": ["playlist curation", "music discovery", "audio quality", "K-pop classics"],
                "movies": ["watchlist", "director's style", "cinematography", "K-cinema"],

                # ★ 새 주제
                "books": ["reading list", "notes", "margins", "speed reading"],
                "economy": ["inflation basics", "interest rates", "ETF", "KOSPI"],
                "crypto": ["bitcoin basics", "wallet safety", "layer2", "staking"],
                "k_cafes": ["Seoul cafe", "interior inspo", "signature drink", "dessert"],
                "tech": ["AI tools", "productivity apps", "cloud basics", "automation"],
                "health": ["home workout", "nutrition basics", "stress relief", "sleep routine"],
            },
            "subtopic_bank": {
                "fashion": [
                    "Emerging Korean streetwear labels to watch",
                    "Indie upcycling labels and small-batch drops",
                    "From Dongmyo to Instagram drops: where trends start",
                    "Eco-minded small-batch streetwear",
                    "Where to discover new K-labels (Musinsa/29CM/Zigzag/Instagram)",
                    "How K-brands mix heritage with street culture",
                    "Affordable-but-hip indie startups to try first",
                    "Local pop-ups, showrooms, and limited capsules"
                ],
                "travel": ["2-day city template", "how to pick a neighborhood", "packing for 4 seasons"],
                "self-improvement": ["30-minute daily routine", "reduce decision fatigue", "focus sprints"],
                "photography": ["shooting in low light", "framing with foreground", "post-process in 10 min"],
                "koreanbeauty": ["AM routine in 5 steps", "SPF myths", "hydration layering"],
                "coffee": ["V60 beginner recipe", "Korean cafés to note", "freshness & grind size"],
                "music": ["using playlists to learn", "mix flow", "finding deep cuts"],
                "movies": ["review template", "themes & motifs", "how to log films"],

                # ★ 새 주제
                "books": [
                    "How to build a reading system",
                    "Note-taking that actually sticks",
                    "Speed reading vs deep reading",
                    "Monthly reading plan (repeatable)"
                ],
                "economy": [
                    "Inflation and interest rates, explained",
                    "ETF vs individual stocks (beginner view)",
                    "KOSPI/KOSDAQ basics for newcomers",
                    "Simple habit: weekly market check"
                ],
                "crypto": [
                    "Bitcoin and Ethereum for beginners",
                    "Wallet setup and safety in 10 minutes",
                    "L2 overview: when and why it matters",
                    "Staking/yield basics (risk-first view)"
                ],
                "k_cafes": [
                    "Seoul mega-cafes worth a visit",
                    "Interior inspo: what photos to take",
                    "Signature drinks to try first",
                    "How to plan a weekend coffee crawl"
                ],
                "tech": [
                    "Beginner AI apps that save time",
                    "Pick your first productivity stack",
                    "Simple automations (no-code friendly)",
                    "Cloud storage + security basics"
                ],
                "health": [
                    "20-min bodyweight workouts (no gear)",
                    "Meal prep basics under 30 minutes",
                    "Easy stress relief routines",
                    "Sleep better with tiny habits"
                ],
            },
            "tone": "friendly, expert, beginner-friendly, concise and practical",
            "target_words": 1000
        },

        # ===================== 광고/제휴 =====================
        "ads": {
            "adsense": {
                "enabled": bool(os.getenv("ADSENSE_CLIENT")),
                "insert_after_paragraph": int(os.getenv("ADSENSE_INSERT_AFTER", "2")),
                "marker": "<!--ADSENSE_MARKER-->",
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
                "<!--NOTICE_MARKER--><p>※ 본 글에는 제휴 링크가 포함되어 있습니다. ..."
                "이 링크를 통해 구매 시, 작성자는 일정 수수료를 받을 수 있습니다.</p>"
            ),
            "common_links_enabled": True,
            "common_key": "common",
        },

        "affiliates": {
            "exclude_categories": ["music", "movies"],
            "providers": {"coupang": True, "amazon": True},
        },

        # ===================== WordPress (REST) =====================
        "wordpress": {
            "enabled": bool(os.getenv("WP_SITE_URL")),
            "site_url": os.getenv("WP_SITE_URL", ""),
            "username": os.getenv("WP_USERNAME", ""),
            "app_password": os.getenv("WP_APP_PASSWORD", ""),
            "default_status": os.getenv("WP_STATUS", "publish"),
        },

        # ===================== Blogger =====================
        "blogger": {
            "enabled": bool(os.getenv("BLOGGER_BLOG_ID")),
            "blog_id": os.getenv("BLOGGER_BLOG_ID", ""),
            "publish": os.getenv("BLOGGER_PUBLISH", "false").lower() == "true",
            "client_secrets_file": "credentials.json",
            "token_file": "token.json",
        },

        # ====== Naver Blog (KO only) ======
        "naver": {
            # OAuth 액세스 토큰만 있으면 발행 가능 (CLI/수동 갱신)
            "enabled": bool(os.getenv("NAVER_ACCESS_TOKEN")),
            "access_token": os.getenv("NAVER_ACCESS_TOKEN", ""),
            # 카테고리 번호(선택). 없으면 기본 카테고리로 게시
            "category_no": os.getenv("NAVER_CATEGORY_NO", "").strip(),
        },

        # ===================== 이미지 소스 =====================
        "images": {
            "provider": "openverse",
            "count": 3,
            "min_width": 1200,
            "query_from": "meta_title_category",
        },

        # Openverse 실패 시 Unsplash 폴백
        "fallback_images": {
            "unsplash_enabled": os.getenv("UNSPLASH_FALLBACK", "true").lower() == "true",
            "unsplash_size": "1600x900"
        },

        # Cloudinary (있으면 자동 업로드)
        "cloudinary": {
            "enabled": bool(os.getenv("CLOUDINARY_CLOUD_NAME")),
            "cloud_name": os.getenv("CLOUDINARY_CLOUD_NAME", ""),
            "api_key": os.getenv("CLOUDINARY_API_KEY", ""),
            "api_secret": os.getenv("CLOUDINARY_API_SECRET", ""),
            "folder": os.getenv("CLOUDINARY_FOLDER", "blog_uploads")
        },

        # ===================== 이중언어 출력 =====================
        "bilingual": {
            "enabled": os.getenv("BILINGUAL", "true").lower() == "true",  # env로 on/off
            "layout": "details",            # details | stack
            "title_separator": " / ",       # EN / KO
            "label_en": "English",
            "label_ko": "한국어"
        },
    }

# ========================= 유틸 =========================
def slugify(s: str) -> str:
    s = s.lower()
    s = re.sub(r'[^a-z0-9\-]+', '-', s)
    s = re.sub(r'-+', '-', s).strip('-')
    return s or 'post'

def _sentence(txt):
    txt = txt.strip()
    return txt if txt.endswith(('.', '!', '?')) else txt + '.'

def _insert_after_paragraph(html: str, snippet: str, after_n: int = 2) -> str:
    try:
        parts = re.split(r'(</p>)', html, flags=re.I)
        if len(parts) < 2:
            return snippet + html
        idx = len(parts)
        close_count = 0
        for i, token in enumerate(parts):
            if token.lower() == '</p>':
                close_count += 1
                if close_count == max(1, int(after_n)):
                    idx = i + 1
                    break
        if close_count < max(1, int(after_n)):
            return html + snippet
        return "".join(parts[:idx] + [snippet] + parts[idx:])
    except Exception:
        return html + snippet

def _download_to_tmp(url: str) -> str | None:
    """원격 이미지를 임시파일로 저장하고 경로 반환"""
    try:
        headers = {"User-Agent": "BlogAutoPublisher/2 (+github-actions)"}
        for attempt in range(3):
            r = requests.get(url, timeout=20, headers=headers, allow_redirects=True)
            if r.status_code >= 500:
                print(f"[WARN] image download retry {attempt+1}: {r.status_code}")
                continue
            r.raise_for_status()
            break
        else:
            print("[WARN] image download failed after retries")
            return None

        ct = r.headers.get('Content-Type','').lower()
        suffix = '.jpg'
        if 'png' in ct: suffix = '.png'
        elif 'webp' in ct: suffix = '.webp'

        import tempfile
        fd, path = tempfile.mkstemp(suffix=suffix)
        with os.fdopen(fd, 'wb') as f:
            f.write(r.content)
        return path
    except Exception as e:
        print("[WARN] image download failed:", e)
        return None

def replace_imgs_to_cloudinary(html: str, cloud_cfg: dict) -> str:
    # ★ 널/비문자열 방어
    if not isinstance(html, str) or not html:
        return html or ""

    try:
        init_cloudinary(cloud_cfg)
    except Exception as e:
        print("[WARN] Cloudinary init failed:", e)
        return html

    srcs = re.findall(r'<img[^>]+src=["\']([^"\']+)["\']', html, flags=re.I)
    if not srcs:
        return html

    out = html
    for s in srcs:
        if not s:
            continue
        # ① 상대경로/데이터 URL/루트절대경로는 아티팩트·티스토리팩에서 깨짐 → 안전 폴백
        if s.startswith('data:') or s.startswith('./') or s.startswith('../') or s.startswith('/'):
            fallback = "https://picsum.photos/1600/900.jpg"
            out = out.replace(s, fallback)
            print("[IMG] replaced non-web URL ->", fallback)
            continue
            
        tmp = _download_to_tmp(s)
        if not tmp: 
            # ② 원격 다운로드 실패 → 폴백으로 치환
            fallback = "https://picsum.photos/1600/900.jpg"
            out = out.replace(s, fallback)
            print("[IMG] fallback (no tmp) ->", fallback)
            continue
    
        try:
            url = upload_local_image(tmp, folder=cloud_cfg.get('folder'))
            if url:
                out = out.replace(s, url)
                print("[IMG] -> Cloudinary:", url)
        except Exception as e:
            print("[WARN] Cloudinary upload failed:", e)
        finally:
            try:
                os.remove(tmp)
            except Exception:
                pass
        # 스킵 조건: data:/상대경로/Unsplash Source
        if s.startswith('data:'): continue
        if s.startswith('./') or s.startswith('../') or s.startswith('/'):
            print("[INFO] skip relative image:", s); continue
         # ---- 핵심: Unsplash Source도 서버에서 '해결' 후 업로드 ----
        resolved_bytes = None
        content_type = None
        try:
            headers = {"User-Agent": "BlogAutoPublisher/2 (+github-actions)"}
            for attempt in range(3):
                r = requests.get(s, timeout=25, headers=headers, allow_redirects=True)
                # Unsplash Source는 302 → 최종 이미지 URL로 리다이렉트됩니다.
                if r.status_code >= 500:
                    print(f"[WARN] image download retry {attempt+1}: {r.status_code}")
                    continue
                r.raise_for_status()
                resolved_bytes = r.content
                content_type = (r.headers.get('Content-Type') or "").lower()
                break
        except Exception as e:
            print("[WARN] image fetch failed:", e)
            resolved_bytes = None

        # 최종 업로드
        if resolved_bytes:
            import tempfile, os
            suffix = ".jpg"
            if 'png' in content_type: suffix = '.png'
            elif 'webp' in content_type: suffix = '.webp'
            fd, path = tempfile.mkstemp(suffix=suffix)
            try:
                with os.fdopen(fd, 'wb') as f:
                    f.write(resolved_bytes)
                try:
                    url = upload_local_image(path, folder=cloud_cfg.get('folder'))
                    if url:
                        out = out.replace(s, url)
                        print("[IMG] -> Cloudinary:", url)
                        continue
                except Exception as e:
                    print("[WARN] Cloudinary upload failed:", e)
            finally:
                try: os.remove(path)
                except: pass
        else:
            print("[WARN] could not resolve image, will try fallback")

        # ---- 최후 폴백: picsum (항상 뜸) ----
        fallback = "https://picsum.photos/1600/900.jpg"
        out = out.replace(s, fallback)
        print("[IMG] fallback ->", fallback)

    return out
    
def _ensure_hero_image(html: str, title: str, category: str, cfg: dict) -> str:
    import random, re
    if not isinstance(html, str) or not html:
        html = ""
    # 이미 이미지가 있으면 그대로 반환
    if re.search(r'<img[^>]+src=["\']', html, flags=re.I):
        return html

    # 없으면 폴백 이미지 하나 삽입(항상 뜨는 picsum)
    img_url = f"https://picsum.photos/1600/900.jpg?random={random.randint(1000,9999)}"
    figure = f'<figure><img src="{img_url}" alt="{title}"/></figure>'
    return figure + "\n" + html
            
def _dedup_block(html: str, marker: str) -> str:
    """marker가 여러 번 있으면 처음 한 번만 남기고 제거"""
    if not marker:
        return html
    count = html.count(marker)
    if count <= 1:
        return html
    first = True
    out = []
    i = 0
    while i < len(html):
        j = html.find(marker, i)
        if j < 0:
            out.append(html[i:])
            break
        out.append(html[i:j])
        if first:
            out.append(marker)
            first = False
        i = j + len(marker)
    return "".join(out)
    
def _inline_images_for_pack(html: str, max_bytes: int = 3_000_000) -> str:
    """
    Tistory pack 전용: 외부 <img src>를 모두 내려받아 data: URL로 인라인.
    - 너무 큰 파일은 건너뛰고 원본 URL 유지(max_bytes)
    - 실패 시 원본 URL 유지(게시 자체는 가능)
    """
    if not isinstance(html, str) or not html:
        return html or ""
    import re, base64, tempfile, os
    out = html
    srcs = re.findall(r'<img[^>]+src=["\']([^"\']+)["\']', html, flags=re.I)
    if not srcs:
        return out

    headers = {"User-Agent": "BlogAutoPublisher/2 (+github-actions)"}
    for s in srcs:
        # data: / 상대경로는 스킵(이미 처리됨)
        if not s or s.startswith("data:") or s.startswith("./") or s.startswith("../") or s.startswith("/"):
            continue
        try:
            r = requests.get(s, timeout=25, headers=headers, allow_redirects=True)
            r.raise_for_status()
            data = r.content
            if len(data) > max_bytes:
                print(f"[INFO] skip inline (too big {len(data)}B):", s)
                continue
            ctype = (r.headers.get("Content-Type") or "image/jpeg").lower()
            if "png" in ctype:
                ext = "png"
            elif "webp" in ctype:
                ext = "webp"
            elif "gif" in ctype:
                ext = "gif"
            else:
                ext = "jpeg"
            b64 = base64.b64encode(data).decode("ascii")
            out = out.replace(s, f"data:image/{ext};base64,{b64}")
            print("[PACK] inlined image:", len(data), "bytes")
        except Exception as e:
            print("[WARN] inline failed:", e)
            continue
    return out

# ===== (ADD) 마커 정리 & 문단 중복 제거 =====
def _strip_markers(html: str, *markers: str) -> str:
    """최종 게시 전에 마커 주석을 완전히 제거"""
    out = html
    for m in markers:
        if m:
            out = out.replace(m, "")
    # 일반 HTML 주석도 정리
    out = re.sub(r'<!--\s*[^>]*?-->', '', out, flags=re.S)
    return out

def _fix_relative_imgs(html: str, base_dir: str | None = None) -> str:
    """
    <img src="./foo.jpg"> 같은 상대경로를 자동 치유.
    - base_dir에 실제 파일이 있으면 data: URL로 인라인
    - 없으면 확정 폴백(picsum) URL로 교체
    """
    if not isinstance(html, str) or not html:
        return html or ""

    import re, os, base64, imghdr, random
    def _inline_from_local(path: str) -> str | None:
        try:
            with open(path, "rb") as f:
                data = f.read()
            fmt = imghdr.what(None, data) or "jpeg"
            b64 = base64.b64encode(data).decode("ascii")
            return f"data:image/{fmt};base64,{b64}"
        except Exception:
            return None

    def _fallback_url() -> str:
        return f"https://picsum.photos/seed/{random.randint(1000,9999)}/1600/900.jpg"

    def repl(m):
        before, src = m.group(1), m.group(2)
        # 절대/데이터 URL은 손대지 않음
        if re.match(r'^(?:https?:)?//', src, flags=re.I) or src.lower().startswith("data:"):
            return m.group(0)

        # base_dir 기준으로 로컬 존재하면 인라인
        if base_dir:
            cand = os.path.normpath(os.path.join(base_dir, src))
            if os.path.isfile(cand):
                inlined = _inline_from_local(cand)
                if inlined:
                    return f'{before}"{inlined}"'

        # 그 외는 확정 폴백
        return f'{before}"{_fallback_url()}"'

    # src 속성 치환
    return re.sub(r'(<img[^>]+src=)["\']([^"\']+)["\']', repl, html, flags=re.I)

def _dedup_paragraphs(html: str, max_repeats: int = 1) -> str:
    """같은 문단(<p>...</p>) 반복 시 최대 max_repeats 회만 유지"""
    paras = re.findall(r'(?is)<p[^>]*>.*?</p>', html)
    seen = {}
    def keep(p):
        body = re.sub(r'\s+', ' ', re.sub(r'(?is)</?p[^>]*>', '', p)).strip().lower()
        cnt = seen.get(body, 0)
        if cnt < max_repeats:
            seen[body] = cnt + 1
            return True
        return False
    out = []
    i = 0
    for m in re.finditer(r'(?is)<p[^>]*>.*?</p>', html):
        out.append(html[i:m.start()])
        p = m.group(0)
        if keep(p):
            out.append(p)
        i = m.end()
    out.append(html[i:])
    return "".join(out)

def build_cta_box(category: str, title: str) -> str:
    label = {
        "fashion": "오늘의 추천 스타일",
        "travel": "여행 준비 체크리스트",
        "self-improvement": "작지만 진지한 다음 스텝",
        "photography": "사진 연습 과제",
        "koreanbeauty": "기본 루틴부터 시작",
        "coffee": "오늘의 커피 추천",
        "music": "플레이리스트 하나 만들기",
        "movies": "영화 로그 남기기"
    }.get(category, "추천 리소스")

    return (
        '<div class="cta-box" style="padding:16px;border:1px solid #eaeaea;'
        'border-radius:12px;margin:24px 0;background:#fafafa;">'
        f'<div style="font-weight:700;margin-bottom:6px;">{label}</div>'
        f'<div style="margin-bottom:10px;">{title}에서 바로 시작해보세요. 작은 한 걸음이면 충분합니다.</div>'
        '<div>'
        '<a href="#top" style="display:inline-block;padding:8px 12px;'
        'border-radius:8px;border:1px solid #ddd;text-decoration:none;">맨 위로</a>'
        '</div>'
        '</div>'
    )

def inject_cta_box(html: str, category: str, title: str, after_n: int = -1) -> str:
    """문단 뒤에 CTA 박스 삽입. after_n=-1이면 본문 맨 끝에."""
    box = build_cta_box(category, title)
    if after_n == -1:
        return html + "\n" + box
    try:
        return _insert_after_paragraph(html, box, after_n=after_n)
    except Exception:
        return html + "\n" + box

def _human_title(category: str, seed_kw: list[str]) -> str:
    import random
    year = datetime.utcnow().year

    # 키워드 정리(표제어화)
    def norm_kw(kw):
        kw = (kw or "").strip()
        if not kw:
            return ""
        # 너무 길면 자름
        if len(kw) > 40:
            kw = kw[:37] + "…"
        # 소문자/대문자 혼합 정리
        return kw.title()

    # 공통 템플릿 (자연스러운 패턴)
    patterns_common = [
        "How to {topic} Without the Overwhelm",
        "{n} Simple Steps to {topic} You’ll Actually Use",
        "Thinking About {topic}? Start Here",
        "What I Learned After Trying {topic}",
        "{topic} — A Practical Starter",
    ]

    # 카테고리별 토픽 문구 후보
    topics = {
        "fashion": [
            "Build a Capsule Wardrobe",
            "Dress Better in 10 Minutes a Day",
            "Style Basics That Actually Work",
            "Fit, Color, and Easy Wins",
        ],
        "coffee": [
            "Brew Better Coffee at Home",
            "Café-Level Pour-Over for Beginners",
            "From Beans to Cup (Zero Fuss)",
        ],
        "koreanbeauty": [
            "A Simple K-Beauty AM Routine",
            "Hydrated Skin, No Overthinking",
            "Barrier-First Skincare",
        ],
        "travel": [
            "Plan a 2-Day City Trip",
            "Pack Smart, Move Light",
            "See More with Less Planning",
        ],
        "photography": [
            "Shoot Better in Natural Light",
            "Composition You Can Learn Fast",
            "Edit Faster, Share Better",
        ],
        "self-improvement": [
            "Build a Small-But-Serious Routine",
            "Habit Stacking That Sticks",
            "Time Blocking Without Burnout",
        ],
        "music": [
            "Curate Playlists That Teach Your Ear",
            "Find Deep Cuts, Not Just Hits",
            "Make a Mix that Flows",
        ],
        "movies": [
            "Log Films the Smart Way",
            "Learn Cinematography by Watching",
            "A Practical Movie Journal",
        ],
    }

    # 숫자 후보
    nums = [5, 7, 9, 10, 12]

    # 토픽 뽑기
    topic = random.choice(topics.get(category, [f"Get Started with {category.title()}"]))

    # 패턴 고르기
    pat = random.choice(patterns_common)

    # 키워드를 부제로 붙일지 확률적으로 결정
    subtitle = ""
    if seed_kw:
        if random.random() < 0.6:
            subtitle = norm_kw(random.choice(seed_kw))

    # 연도/구분자 섞기
    with_year = random.random() < 0.5
    sep = " — " if random.random() < 0.5 else ": "

    # 자리 채우기
    title = pat.format(topic=topic, n=random.choice(nums))

    # 부제 붙이기
    if subtitle:
        title = f"{title}{sep}{subtitle}"

    # 연도 붙이기
    if with_year:
        title = f"{title} ({year})"

    return title

# ========================= SEO Utils (microdata, no <script>) =========================
def _strip_html_tags(s: str) -> str:
    s = re.sub(r'(?is)<script[^>]*>.*?</script>', '', s)
    s = re.sub(r'(?is)<style[^>]*>.*?</style>', '', s)
    s = re.sub(r'(?is)<[^>]+>', ' ', s)
    s = re.sub(r'\s+', ' ', s).strip()
    return s

def _build_meta_description_from_html(html: str, limit: int = 160) -> str:
    txt = _strip_html_tags(html)
    if len(txt) <= limit:
        return txt
    # 문장 경계 우선
    m = re.search(r'(.{60,}?[.!?])', txt)
    if m and len(m.group(1)) <= limit:
        return m.group(1).strip()
    return txt[:limit].rstrip() + "…"

def _build_schema_microdata(title: str, description: str, image_url: str | None,
                            published: str | None = None, modified: str | None = None,
                            site_name: str | None = None) -> str:
    # HTML5에서 body 내부 microdata는 허용됨. meta itemprop 사용.
    pub = published or datetime.utcnow().strftime("%Y-%m-%d")
    mod = modified or pub
    site = site_name or ""
    img_meta = f'<meta itemprop="image" content="{image_url}"/>' if image_url else ''
    site_meta = f'<meta itemprop="publisher" content="{site}"/>' if site else ''
    return (
        '<div class="seo-microdata" itemscope itemtype="https://schema.org/BlogPosting" '
        'style="display:none !important">'
        f'<meta itemprop="headline" content="{title}"/>'
        f'<meta itemprop="description" content="{description}"/>'
        f'{img_meta}'
        f'<meta itemprop="datePublished" content="{pub}"/>'
        f'<meta itemprop="dateModified" content="{mod}"/>'
        f'{site_meta}'
        '</div>'
    )

def inject_seo_meta(title: str, html: str, hero_url: str | None, keywords: list[str] | None = None,
                    seed_kw: list[str] | None = None) -> str:
    # 둘 중 하나로 들어온 값을 통합
    if keywords is None and seed_kw is not None:
        keywords = seed_kw
    """본문 상단에 마이크로데이터(meta itemprop) 삽입"""
    desc = _build_meta_description_from_html(html, limit=160)
    micro = _build_schema_microdata(title=title, description=desc, image_url=hero_url)
    # 살짝의 가시성을 원하는 경우 아래 안내 박스를 주석 해제
    # tip = f'<div class="post-summary" style="padding:12px;border:1px solid #eee;border-radius:8px;margin:8px 0;">{desc}</div>'
    if keywords:
        kw = ", ".join(keywords)
        micro = micro.replace('</div>', f'<meta itemprop="keywords" content="{kw}"/></div>')
    return micro + "\n" + html

# ========================= 로더 =========================
def simple_load(path):
    # frontmatter가 있으면 읽고, 없으면 순수 HTML로 처리
    try:
        import frontmatter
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
    except Exception:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            html = f.read()
        title = os.path.splitext(os.path.basename(path))[0]
        slug = slugify(title)
        return {}, html, slug, title, os.path.dirname(path) or '.', ''

# ========================= 자동 생성기 =========================
def _human_title(category: str, seed_kw: list[str]) -> str:
    import random
    year = datetime.utcnow().year
    bank = {
        "fashion": [
            "Capsule Wardrobe: 7 Steps That Actually Work",
            "K-Fashion Starter: Fit, Colors, and 5 Easy Wins",
            "Dress Better in 10 Minutes a Day",
            "A No-Overwhelm Guide to Style Basics"
        ],
        "coffee": [
            "Brew Better Coffee at Home (Fast)",
            "Café-Level Pour-Over: A Beginner’s Route",
            "From Beans to Cup: Simple Rules that Matter"
        ],
        "koreanbeauty": [
            "K-Beauty AM Routine That’s Truly Simple",
            "Hydrated Skin, Zero Overthinking",
            "Barrier-First Skincare for Busy People"
        ],
        "travel": [
            "2-Day City Template You Can Reuse Anywhere",
            "Pack Smart, Move Light: A Practical Starter",
            "Plan Less, See More: Street-Level Guide"
        ],
    }
    base = random.choice(bank.get(category, [f"Starter Guide to {category.title()}"]))
    # 키워드가 있으면 부제 가끔 붙이기
    if seed_kw and random.random() < 0.6:
        sub = random.choice(seed_kw).title()
        return f"{base} — {sub} ({year})"
    return f"{base} ({year})"
            
def generate_post_text(category, cfg_auto):
    import random
            
    tone = cfg_auto["tone"]; target = cfg_auto["target_words"]
    kw_pool = cfg_auto["keyword_bank"].get(category, [])
    sub_pool = cfg_auto["subtopic_bank"].get(category, [])
    seed_kw = random.sample(kw_pool, k=min(3, len(kw_pool))) if kw_pool else []
    subs = random.sample(sub_pool, k=min(4, len(sub_pool))) if sub_pool else []

    title = _human_title(category, seed_kw)  # ★ 교체

    # --- Natural intro ---
    intros = [
        f"<p>Starting with <b>{category}</b> can feel overwhelming. There’s too much advice out there, most of it conflicting. "
        f"This guide strips it down to what actually works, based on small steps you can repeat daily.</p>",

        f"<p>If you’ve been curious about <b>{category}</b> but didn’t know where to start, you’re not alone. "
        f"I’ve tested different approaches and kept only what feels realistic for beginners.</p>",

        f"<p><b>{category.title()}</b> doesn’t have to be complicated. Think of this as a short checklist you can follow "
        f"without wasting hours. Simple steps, clear mistakes to avoid, and habits that actually stick.</p>"
    ]
    intro = random.choice(intros)

    # --- Section generator ---
    advice_lines = [
        "Start small and focus on consistency, not perfection.",
        "Give yourself 10 minutes a day — it’s enough to build momentum.",
        "Keep notes of what worked; it makes future sessions easier.",
        "Don’t try to do everything at once. One tweak at a time is plenty."
    ]


    sections = []
    for s in subs:
        advice = random.choice(advice_lines)
        sections.append(
            f"<h2>{s.title()}</h2>\n"
            f"<p>{advice} In the context of <i>{s.lower()}</i>, here’s how you can apply it right away:</p>\n"
            f"<ul>"
            f"<li>Break it down into one clear action today.</li>"
            f"<li>Repeat that action in the same setting (time/place) for faster habit-building.</li>"
            f"<li>Adjust once a week instead of chasing daily perfection.</li>"
            f"</ul>"
        )

    # --- Checklist ---
    checklist = (
        "<h2>Quick Checklist</h2>\n"
        "<ul>"
        "<li>Block 20–30 minutes for practice</li>"
        "<li>Pick just one subsection to focus on</li>"
        "<li>Write down one small win at the end</li>"
        "</ul>"
    )

    # --- SEO keywords (natural) ---
    if seed_kw:
        kw_html = (
            "<p><em>Keywords to keep in mind:</em> "
            + ", ".join([f"<span>{kw}</span>" for kw in seed_kw])
            + " — worked in naturally across this guide.</p>"
        )
    else:
        kw_html = ""
    
    #kw_html = "<p><em>SEO keywords:</em> " + ", ".join(seed_kw) + "</p>" if seed_kw else ""

    # --- Summary ---
    summary = (
        "<h2>Summary</h2>\n"
        "<p>Small, repeated actions beat big, unsustainable efforts. "
        "Treat this guide as a loop: try, note what worked, then repeat with small improvements. "
        "Over time, your beginner system will grow into something solid.</p>"
    )

    # --- CTA box ---
    cta_box = (
        "<div style='border:1px solid #ddd; padding:15px; margin:20px 0; "
        "background:#fafafa; border-radius:8px;'>"
        "<strong>👉 Ready to try?</strong><br/>"
        "Pick one step from above and put it into action today. "
        "Your future self will thank you.</div>"
    )

    # --- Combine all parts ---
    body = "\n".join([intro] + sections + [checklist, kw_html, summary, cta_box])

    # 길이 확장 + 중복 줄이기
    # --- Word count padding if too short ---
    if len(re.findall(r'\w+', body)) < target:
        filler = (
            "<p>Remember: progress compounds when you keep it simple. "
            "No need to be perfect — just consistent.</p>"
        )
        while len(re.findall(r'\w+', body)) < target:
            body += filler

    return title, body, seed_kw

# ===== (ADD) 한국어 자동 생성 + 한/영 병치 =====
def generate_post_text_ko(category, cfg_auto):
    import random, re

    tips = [
        "한 번에 다 하려 하지 말고, 작은 단계부터 시작하세요.",
        "매일 10분만 투자해도 충분히 달라집니다.",
        "무엇이 효과 있었는지 짧게 메모해두면 다음 시도가 쉬워집니다.",
        "완벽보다 지속이 중요합니다. 부담을 낮추세요.",
    ]

    # 한국어 제목 후보 (사람 톤)
    title_bank = {
        "fashion": [
            "캡슐 워드로브, 부담 없이 시작하는 법",
            "옷장 다이어트: 딱 필요한 것만 남기는 7단계",
            "핏·컬러·기본기: 막힘 없이 가는 스타일 루틴",
        ],
        "coffee": [
            "집에서 카페처럼: 부담 없는 핸드드립",
            "원두부터 컵까지, 초보를 위한 쉬운 규칙",
        ],
        "koreanbeauty": [
            "아침 루틴, 가볍고 단단하게",
            "수분·차단·장벽: 기본부터 차근차근",
        ],
        "travel": [
            "2일 도시 여행, 가볍게 계획하는 법",
            "짐은 가볍게, 경험은 풍성하게",
        ],
        "photography": [
            "자연광 촬영, 당장 써먹는 팁",
            "구도는 간단하게, 결과는 깔끔하게",
        ],
        "self-improvement": [
            "작지만 진지한 루틴 만들기",
            "시간을 지키는 간단한 습관",
        ],
        "music": [
            "귀가 트이는 플레이리스트",
            "히트곡 말고, 취향을 키우는 선택",
        ],
        "movies": [
            "영화 로그, 꾸준히 남기는 방법",
            "보면서 배우는 촬영·편집 포인트",
        ],
    }
    ko_title = random.choice(title_bank.get(category, [f"{category} 시작 가이드"]))

    # 섹션 뽑기(영문 subtopic_bank 재활용)
    sub_pool = cfg_auto["subtopic_bank"].get(category, [])
    subs = random.sample(sub_pool, k=min(3, len(sub_pool))) if sub_pool else []

    # 인트로
    intro = (
        f"<p><b>{category}</b>를 막 시작하려면 정보가 너무 많아 오히려 막막하죠. "
        "이 글은 복잡한 이론보다, 당장 써먹을 수 있는 작은 단계에 집중합니다. "
        "부담 없이 따라오세요.</p>"
    )

    # 섹션
    sections = []
    for s in subs:
        advice = random.choice(tips)
        sections.append(
            f"<h2>{s}</h2>\n"
            f"<p>{advice} 아래 3가지만 바로 실행해보세요.</p>\n"
            "<ul>"
            "<li>오늘 할 행동 하나만 정하기</li>"
            "<li>같은 시간·장소에서 반복하기</li>"
            "<li>한 주에 한 번만 수정·보완하기</li>"
            "</ul>"
        )

    # 체크리스트/요약/CTA
    checklist = (
        "<h2>빠른 체크리스트</h2>"
        "<ul><li>20~30분 블록 잡기</li>"
        "<li>한 섹션만 파고들기</li>"
        "<li>작은 성과 한 줄 기록하기</li></ul>"
    )
    summary = (
        "<h2>정리</h2>"
        "<p>완벽보다 반복입니다. 작게 시작하고, 기록을 남기고, 다음에 한 걸음만 개선하세요. "
        "한 달이면 분명히 달라집니다.</p>"
    )
    cta = (
        "<div style='border:1px solid #ddd;padding:15px;margin:20px 0;"
        "background:#fafafa;border-radius:8px;'>"
        "<strong>👉 오늘 바로 시작해보기</strong><br/>"
        "욕심을 덜고 작은 한 걸음부터. 내일의 내가 편해집니다."
        "</div>"
    )

    ko_body = "\n".join([intro] + sections + [checklist, summary, cta])
    return ko_title, ko_body


def build_bilingual_page(title_en: str, body_en: str, title_ko: str, body_ko: str, cfg: dict):
    sep = (cfg.get("bilingual") or {}).get("title_separator", " / ")
    label_en = (cfg.get("bilingual") or {}).get("label_en", "English")
    label_ko = (cfg.get("bilingual") or {}).get("label_ko", "한국어")

    merged_title = f"{title_en}{sep}{title_ko}"

    # 탭 없이 단순 스택(모든 블로그에서 안전)
    out = []
    out.append(f'<h2 style="margin-top:0">{label_en}</h2>')
    out.append(body_en)
    out.append("<hr/>")
    out.append(f"<h2>{label_ko}</h2>")
    out.append(body_ko)

    return merged_title, "\n".join(out)

# ========================= 이미지(Openverse) =========================
def openverse_search(query: str | list, size=3, min_width=1200):
    """
    - q가 list/tuple로 들어와도 하나의 문자열로 합쳐 보냄 (400 방지)
    - Openverse 400/실패 시 Unsplash Source 폴백 (키 불필요)
    """
    # 0) 항상 초기화
    results: list = []
    # 1) 쿼리 정규화: list/tuple -> " "로 join
    if isinstance(query, (list, tuple)):
        q_str = " ".join([str(x) for x in query if x])
    else:
        q_str = str(query or "")

    # 2) 폴백 빌더
    def _unsplash_fallback(qtext: str):
        from urllib.parse import quote_plus
        cfg = env_cfg().get("fallback_images", {}) if callable(env_cfg) else {}
        size_hint = (cfg or {}).get("unsplash_size", "1600x900")
        q_encoded = quote_plus(qtext or "blog")
        return [{
            "url": f"https://source.unsplash.com/{size_hint}/?{q_encoded}",
            "title": "photo", "creator": "", "source": "",
            "thumbnail": "", "width": 0, "height": 0
        }]

    # 3) Openverse 호출
    url = "https://api.openverse.engineering/v1/images"
    params = {
        "q": q_str,
        "size": max(1, int(size)) * 2,  # 여유로 크게 가져와 필터링
        "format": "json",
        "license_type": "all",
    }
    
    out = []
    try:
        r = requests.get(url, params=params, timeout=20)
        if r.status_code != 200:
            print(f"[WARN] Openverse non-200: {r.status_code} {r.url}")
            return _unsplash_fallback(q_str)

        data = r.json()
        results = data.get("results") or []
        for item in results:
            w = item.get("width") or 0
            if w and w < min_width:
                continue
            img_url = item.get("url") or item.get("thumbnail")
            if not img_url: 
                continue
            out.append({
                "url": img_url,
                "title": item.get("title") or "image",
                "creator": item.get("creator") or "",
                "source": item.get("foreign_landing_url") or "",
                "thumbnail": item.get("thumbnail"),
                "width": w,
                "height": item.get("height") or 0,
            })
            if len(out) >= size:
                break

        if not out:
            # 결과는 성공이지만 조건에 맞는 게 없을 때
            return _unsplash_fallback(q_str)
        return out

    except Exception as e:
        print("[WARN] Openverse search failed (exception):", e)
        return _unsplash_fallback(q_str)
                
def fig_from_image(img):
    url = img.get("url")
    if not url or url == "photo":
        return ""   # src가 잘못된 경우 아예 건너뜀
    cap_parts = []
    if img.get("creator"): cap_parts.append(f'© {img["creator"]}')
    if img.get("source"):  cap_parts.append(f'<a href="{img["source"]}" target="_blank" rel="noopener">source</a>')
    cap = " · ".join(cap_parts)
    cap_html = f'<figcaption style="font-size:0.9em;color:#666;margin-top:6px;">{cap}</figcaption>' if cap else ""
    alt = (img.get("title") or "image").replace('"','&quot;')
    return (
        '<figure class="post-hero" style="margin:16px 0;">'
        f'<img loading="lazy" decoding="async" src="{img["url"]}" alt="{alt}" '
        'style="width:100%;height:auto;border-radius:12px;display:block;">'
        f'{cap_html}'
        '</figure>'
    )

def inject_online_images(html: str, images: list):
    if not images: return html
    out = fig_from_image(images[0]) + "\n" + html
    for i, idx in enumerate([2, 4], start=1):
        if i < len(images):
            out = _insert_after_paragraph(out, fig_from_image(images[i]), after_n=idx)
    return out

# ========================= 광고/제휴 =========================
def _gather_affiliate_snippets(category, affiliates_cfg, coupang_links, amazon_links):
    out = []
    providers = (affiliates_cfg or {}).get("providers", {})
    if providers.get("coupang") and coupang_links:
        if category and category in coupang_links: out += coupang_links.get(category, [])
        out += coupang_links.get("common", [])
    if providers.get("amazon") and amazon_links:
        if category and category in amazon_links: out += amazon_links.get(category, [])
        out += amazon_links.get("common", [])
    seen = set(); dedup = []
    for h in out:
        if h not in seen:
            seen.add(h); dedup.append(h)
    return dedup

def inject_ads_and_affiliates(
    html,
    adsense_code=None, notice_html="", category="",
    affiliates_cfg=None, coupang_links=None, amazon_links=None,
    adsense_insert_after=2, affiliates_insert_at="end",
    adsense_marker="<!--ADSENSE_MARKER-->", notice_marker="<!--NOTICE_MARKER-->"
):
    out = html

    # 고지문 (맨 앞) — 중복 방지
    if notice_html and notice_marker not in out:
        out = notice_html + "\n" + out
    out = _dedup_block(out, notice_marker)

    # AdSense — 지정 문단 뒤 한 번만
    if adsense_code and adsense_marker not in out:
        out = _insert_after_paragraph(out, adsense_code, after_n=adsense_insert_after)
    out = _dedup_block(out, adsense_marker)

    # 제휴 링크 꼬리 — 음악/영화 제외
    ex = set((affiliates_cfg or {}).get("exclude_categories", []))
    if category not in ex:
        tail = _gather_affiliate_snippets(category, affiliates_cfg, coupang_links, amazon_links)
        if tail:
            block = "<hr/>\n" + "\n".join(tail)
            if isinstance(affiliates_insert_at, int):
                out = _insert_after_paragraph(out, block, after_n=max(1, affiliates_insert_at))
            else:
                out = out + "\n" + block

    # === 최종 보정: 마커 완전 제거 + 중복 문단 정리 ===
    out = _strip_markers(out, adsense_marker, notice_marker)
    out = _dedup_paragraphs(out, max_repeats=1)
    return out

# ========================= 퍼블리셔 =========================
def publish_wordpress_rest(
    site_or_xmlrpc_url: str,
    username: str,
    app_password: str,
    title: str,
    content_html: str,
    status: str = "publish",
    slug: str | None = None,
    *,
    strip_scripts: bool = True,
    timeout: int = 30,
):
    # site_url이 없고 xmlrpc_url만 있으면 거기서 base 추출
    base = site_or_xmlrpc_url or ""
    if base.endswith("/xmlrpc.php"):
        base = _wp_base_url_from_xmlrpc(base)
    api = base.rstrip("/") + "/wp-json/wp/v2/posts"

    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "User-Agent": "BlogAutoPublisher/2 (+github-actions)",
    }
    token = base64.b64encode(f"{username}:{app_password}".encode()).decode()
    headers["Authorization"] = f"Basic {token}"

    payload = {
        "title": title,
        "content": _strip_scripts(content_html) if strip_scripts else content_html,
        "status": status,
    }
    if slug:
        payload["slug"] = slug

# ★ Force default category if provided (env)
    cat_id = os.getenv("WP_CATEGORY_ID")
    if cat_id and cat_id.isdigit():
        payload["categories"] = [int(cat_id)]  # e.g., [123]

    resp = requests.post(api, headers=headers, json=payload, timeout=timeout)
    if resp.status_code == 406:
        raise RuntimeError(
            "WP REST 406 Not Acceptable: 서버가 본문을 거부했습니다(대개 <script>/광고 코드). "
            "본문은 전송 전 자동으로 <script> 제거되었습니다. 계속되면 WAF/보안플러그인 설정 확인."
        )
    if resp.status_code == 401:
        raise RuntimeError("WP REST 401 Unauthorized: 사용자/앱 비밀번호 문제 또는 Application Passwords 비활성화.")
    if resp.status_code == 403:
        raise RuntimeError("WP REST 403 Forbidden: 권한 부족 또는 REST가 플러그인에 의해 차단됨.")

    try:
        resp.raise_for_status()
    except Exception as e:
        snippet = resp.text[:400].replace("\n", " ")
        raise RuntimeError(f"WP REST failed {resp.status_code}: {snippet}") from e

    return resp.json()

import mimetypes

def build_image_query(title: str, category: str, seed_kw: list[str] | None = None, limit: int = 120) -> str:
    """
    제목/카테고리/키워드로 주제 맞춤 이미지 쿼리 생성.
    - 기호/이모지 제거, 길이 제한
    - 카테고리별 보조 태그 추가
    """
    cat_tags = {
        "fashion": ["streetwear", "outfit", "capsule wardrobe", "lookbook", "editorial"],
        "coffee": ["coffee brewing", "pour-over", "barista", "coffee beans", "korean cafe"],
        "koreanbeauty": ["skincare", "k-beauty", "minimal routine", "texture", "bright soft light"],
        "travel": ["city street", "local market", "neighborhood", "walkable"],
        "photography": ["natural light", "composition", "prime lens", "color grading"],
        "self-improvement": ["journal", "desk minimal", "routine", "notebook"],
        "music": ["playlist", "vintage stereo", "headphones", "record store"],
        "movies": ["cinema", "screening", "projection", "film still"],
    }
    # 1) 기본 단어
    parts = [title, category]
    if seed_kw:
        parts += seed_kw[:3]
    parts += cat_tags.get(category, [])
    # 2) 합치고 노이즈 제거
    raw = " ".join([p for p in parts if p])
    raw = re.sub(r"[^\w\s\-]+", " ", raw)    # 기호 제거
    raw = re.sub(r"\s+", " ", raw).strip()
    # 3) 길이 제한
    if len(raw) > limit:
        raw = raw[:limit].rsplit(" ", 1)[0]
    return raw
import mimetypes

def _wp_base_from_cfg(cfg_wp: dict) -> str:
    base = (cfg_wp.get("site_url") or "").rstrip("/")
    if not base and cfg_wp.get("xmlrpc_url"):
        base = _wp_base_url_from_xmlrpc(cfg_wp["xmlrpc_url"])
    return base

def wordpress_upload_media(cfg_wp: dict, file_path: str, filename: str) -> dict | None:
    """
    파일을 워드프레스 미디어로 업로드하고 {id, source_url} 반환
    """
    base = _wp_base_from_cfg(cfg_wp)
    if not base:
        print("[WARN] WP base url missing")
        return None
    api = base + "/wp-json/wp/v2/media"

    auth = base64.b64encode(f"{cfg_wp['username']}:{cfg_wp['app_password']}".encode()).decode()
    headers = {
        "Authorization": f"Basic {auth}",
        "User-Agent": "BlogAutoPublisher/2 (+github-actions)",
        "Content-Disposition": f'attachment; filename="{filename}"',
    }
    ctype, _ = mimetypes.guess_type(filename)
    if ctype:
        headers["Content-Type"] = ctype

    try:
        with open(file_path, "rb") as fp:
            resp = requests.post(api, headers=headers, data=fp, timeout=60)
        if resp.status_code not in (200, 201):
            print(f"[WARN] WP media upload non-2xx {resp.status_code}: {resp.text[:200]}")
            return None
        j = resp.json()
        return {"id": j.get("id"), "source_url": j.get("source_url")}
    except Exception as e:
        print("[WARN] WP media upload failed:", e)
        return None

def wordpress_set_featured_media(cfg_wp: dict, post_id: int, media_id: int) -> bool:
    """
    발행된 포스트의 대표 이미지(Featured Image)를 설정.
    """
    base = _wp_base_from_cfg(cfg_wp)
    if not base:
        return False
    api = f"{base}/wp-json/wp/v2/posts/{post_id}"

    auth = base64.b64encode(f"{cfg_wp['username']}:{cfg_wp['app_password']}".encode()).decode()
    headers = {
        "Authorization": f"Basic {auth}",
        "User-Agent": "BlogAutoPublisher/2 (+github-actions)",
        "Content-Type": "application/json",
    }
    try:
        r = requests.post(api, headers=headers, json={"featured_media": media_id}, timeout=30)
        if r.status_code not in (200, 201):
            print("[WARN] set featured non-2xx:", r.status_code, r.text[:200])
            return False
        return True
    except Exception as e:
        print("[WARN] set featured failed:", e)
        return False
                
def wordpress_localize_and_collect(html: str, cfg_wp: dict) -> tuple[str, int | None]:
    """
    본문 <img>를 WP 미디어로 업로드/치환하고,
    최초 업로드된 media_id를 대표 이미지 후보로 반환.
    """
    if not isinstance(html, str) or not html:
        return html or "", None

    # 1) src 목록
    srcs = re.findall(r'<img[^>]+src=["\']([^"\']+)["\']', html, flags=re.I)
    if not srcs:
        return html, None

    base = _wp_base_from_cfg(cfg_wp)
    replaced = html
    featured_id = None
    seen = set()

    for s in srcs:
        if s in seen:
            continue
        seen.add(s)

        # data:, 상대경로, 이미 WP면 스킵
        if s.startswith("data:") or s.startswith("./") or s.startswith("../"):
            continue
        if base and s.startswith(base):
            continue

        # 바이트 확보
        content, ctype = _resolve_bytes_from_url(s)
        if not content:
            fb = f"https://picsum.photos/1600/900.jpg?rand={random.randint(1000,9999)}"
            content, ctype = _resolve_bytes_from_url(fb)
        if not content:
            print("[WARN] skip localize(no bytes):", s)
            continue

        # 임시 → 업로드
        suffix = ".jpg"
        if "png" in ctype: suffix = ".png"
        elif "webp" in ctype: suffix = ".webp"
        fd, tmp_path = tempfile.mkstemp(suffix=suffix)
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(content)
            up = wordpress_upload_media(cfg_wp, tmp_path, os.path.basename(tmp_path))
            if up and up.get("source_url"):
                replaced = replaced.replace(s, up["source_url"])
                if featured_id is None and up.get("id"):
                    featured_id = up["id"]
                print("[WP IMG] localized:", s, "→", up["source_url"])
        finally:
            try: os.remove(tmp_path)
            except Exception: pass

    return replaced, featured_id

def _wp_base_from_cfg(cfg_wp: dict) -> str:
    base = (cfg_wp.get("site_url") or "").rstrip("/")
    if not base and cfg_wp.get("xmlrpc_url"):
        base = _wp_base_url_from_xmlrpc(cfg_wp["xmlrpc_url"])
    return base

def wordpress_upload_media(cfg_wp: dict, file_path: str, filename: str) -> dict | None:
    """
    파일을 워드프레스 미디어로 업로드하고 {id, source_url} 반환
    """
    base = _wp_base_from_cfg(cfg_wp)
    if not base:
        print("[WARN] WP base url missing")
        return None
    api = base + "/wp-json/wp/v2/media"

    auth = base64.b64encode(f"{cfg_wp['username']}:{cfg_wp['app_password']}".encode()).decode()
    headers = {
        "Authorization": f"Basic {auth}",
        "User-Agent": "BlogAutoPublisher/2 (+github-actions)",
        "Content-Disposition": f'attachment; filename="{filename}"',
    }
    ctype, _ = mimetypes.guess_type(filename)
    if ctype:
        headers["Content-Type"] = ctype

    try:
        with open(file_path, "rb") as fp:
            resp = requests.post(api, headers=headers, data=fp, timeout=60)
        if resp.status_code not in (200, 201):
            print(f"[WARN] WP media upload non-2xx {resp.status_code}: {resp.text[:200]}")
            return None
        j = resp.json()
        return {"id": j.get("id"), "source_url": j.get("source_url")}
    except Exception as e:
        print("[WARN] WP media upload failed:", e)
        return None

def _resolve_bytes_from_url(url: str) -> tuple[bytes | None, str]:
    """
    외부 이미지 URL을 실제 바이트로 가져와 (리다이렉트 추적) (bytes, content_type) 반환
    실패 시 (None, "").
    """
    try:
        headers = {"User-Agent": "BlogAutoPublisher/2 (+github-actions)"}
        r = requests.get(url, headers=headers, timeout=30, allow_redirects=True)
        r.raise_for_status()
        return r.content, (r.headers.get("Content-Type") or "").lower()
    except Exception as e:
        print("[WARN] fetch image bytes failed:", e)
        return None, ""

def wordpress_localize_images(html: str, cfg_wp: dict) -> str:
    """
    본문 내 <img src="..."> 들을 워드프레스 미디어로 업로드한 URL로 교체.
    외부 핫링크 503/차단 문제 해결.
    """
    if not isinstance(html, str) or not html:
        return html or ""

    # 워드프레스 사용 불가 시 그대로
    if not (cfg_wp and cfg_wp.get("enabled") and cfg_wp.get("username") and cfg_wp.get("app_password")):
        return html

    # src 추출
    srcs = re.findall(r'<img[^>]+src=["\']([^"\']+)["\']', html, flags=re.I)
    if not srcs:
        return html

    replaced = html
    seen = set()
    for s in srcs:
        if s in seen:
            continue
        seen.add(s)

        # data:, 상대경로, 이미 WP 도메인이면 스킵
        if s.startswith("data:"):
            continue
        if s.startswith("./") or s.startswith("../"):
            continue
        base = _wp_base_from_cfg(cfg_wp)
        if base and s.startswith(base):
            continue

        # 바이트로 해결 (Unsplash Source 302 포함)
        content, ctype = _resolve_bytes_from_url(s)
        if not content:
            # 최후 폴백: picsum 바이트
            try:
                fb = f"https://picsum.photos/1600/900.jpg?rand={random.randint(1000,9999)}"
                content, ctype = _resolve_bytes_from_url(fb)
            except Exception:
                content, ctype = None, ""
        if not content:
            print("[WARN] skip localize (no bytes):", s)
            continue

        # 임시파일 → WP 업로드
        suffix = ".jpg"
        if "png" in ctype: suffix = ".png"
        elif "webp" in ctype: suffix = ".webp"
        fd, tmp_path = tempfile.mkstemp(suffix=suffix)
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(content)
            up = wordpress_upload_media(cfg_wp, tmp_path, os.path.basename(tmp_path))
            if up and up.get("source_url"):
                replaced = replaced.replace(s, up["source_url"])
                print("[WP IMG] localized:", s, "→", up["source_url"])
        finally:
            try:
                os.remove(tmp_path)
            except Exception:
                pass

    return replaced

def publish_blogger(blog_id, title, content, is_draft=False):
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    creds = Credentials.from_authorized_user_file("token.json", scopes=['https://www.googleapis.com/auth/blogger'])
    service = build('blogger', 'v3', credentials=creds, cache_discovery=False)
    body = {'kind': 'blogger#post', 'title': title, 'content': content}
    # content는 HTML 그대로 전달 (escape 금지)
    return service.posts().insert(blogId=blog_id, body=body, isDraft=is_draft).execute()

def publish_naver(access_token: str, title: str, content_html: str, category_no: str | None = None):
    """
    Naver Blog Write API
    - Endpoint: https://openapi.naver.com/blog/writePost.json
    - Auth: Authorization: Bearer {ACCESS_TOKEN}
    - Form fields: title, contents, (optional) categoryNo
    """
    url = "https://openapi.naver.com/blog/writePost.json"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "User-Agent": "BlogAutoPublisher/2 (+github-actions)"
    }
    # 네이버는 <script> 금지 → 안전하게 제거
    data = {
        "title": title,
        "contents": _strip_scripts(content_html)
    }
    if category_no:
        data["categoryNo"] = category_no

    resp = requests.post(url, headers=headers, data=data, timeout=30)
    # 네이버는 200/201 계열이 아니면 에러문자열을 돌려주는 편
    try:
        resp.raise_for_status()
    except Exception as e:
        raise RuntimeError(f"Naver Blog failed {resp.status_code}: {resp.text[:400]}") from e
    j = resp.json()
    # 예: {"message":{"result":{"postNo":123,"url":"https://blog.naver.com/..."},"@type":"...","@service":"...","@version":"1.0"}}
    try:
        url_out = j["message"]["result"].get("url") or j["message"]["result"].get("postUrl")
    except Exception:
        url_out = None
    print("Naver OK:", url_out or j)
    return j


def _create_clipboard_files(pack_path: str, title: str) -> tuple[str, str]:
    base, _ = os.path.splitext(pack_path)
    clip_html = base + ".clipboard.html"
    title_txt = base + ".title.txt"
    try:
        html = open(pack_path, "r", encoding="utf-8").read()
        html_clip = _strip_scripts(html)  # 붙여넣기용: <script> 제거
        with open(clip_html, "w", encoding="utf-8") as f:
            f.write(html_clip)
    except Exception as e:
        print("[WARN] make clipboard failed:", e)
    try:
        with open(title_txt, "w", encoding="utf-8") as f:
            f.write(title)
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
        # ★ 여기서 인라인 처리
        html_for_pack = _inline_images_for_pack(html)
        with open(path, "w", encoding="utf-8") as f:
            f.write(html_for_pack)
    except Exception as e:
        print("[WARN] write tistory pack failed:", e)
    _create_clipboard_files(path, title)  # 복붙용 파일 생성
    return path

# ========================= JSON I/O =========================
def load_json_if_exists(path):
    if os.path.exists(path):
        try:
            return json.load(open(path, "r", encoding="utf-8"))
        except Exception as e:
            print(f"[WARN] JSON parse failed {path}: {e}")
    return {}

def save_json(path, obj):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)

# ========================= 파이프라인 =========================
def pick_next_category(auto_cfg):
    # 날짜 기반(UTC 일수)으로 인덱스 결정 → 매일 자동 로테이션
    from datetime import date
    rot = auto_cfg["rotation"]
    idx = date.today().toordinal() % len(rot)
    return rot[idx]

def generate_post(category, auto_cfg):
    title, body, seed_kw = generate_post_text(category, auto_cfg)
    # img_query = f"{title} {category} " + " ".join(seed_kw or [])  # (기존)
    img_query = build_image_query(title, category, seed_kw)         # ★ 교체
    return title, body, img_query, seed_kw

def process_generated_post(category, title, body, img_query, seed_kw, cfg, coupang_links, amazon_links, dry_run=True):
    # 이미지
    imgs = openverse_search(img_query, size=max(1, cfg["images"]["count"]), min_width=cfg["images"]["min_width"])
    html = inject_online_images(body, imgs) if imgs else body
    # ★ 자동 글도 혹시 모를 상대경로/깨진 src 치유(폴백 확정)
    html = _fix_relative_imgs(html, base_dir=None)
    hero_url = imgs[0]["url"] if imgs else None
    html = _ensure_hero_image(html, title, category, cfg)
    print("[IMG] candidates:", [i.get("url") for i in (imgs or [])])

    # Cloudinary 치환(있으면)
    cld_cfg = None
    if cfg.get("cloudinary") and cfg["cloudinary"].get("enabled"):
        env_cloud = {
            "cloud_name": os.getenv("CLOUDINARY_CLOUD_NAME", ""),
            "api_key":    os.getenv("CLOUDINARY_API_KEY", ""),
            "api_secret": os.getenv("CLOUDINARY_API_SECRET", ""),
            "folder":     "blog_uploads"
        }
        cld_cfg = cfg.get("cloudinary") if cfg["cloudinary"].get("api_key") else env_cloud
    if cld_cfg and cld_cfg.get("cloud_name") and cld_cfg.get("api_key") and cld_cfg.get("api_secret"):
        html = replace_imgs_to_cloudinary(html, cld_cfg)
        # Cloudinary로 바뀌었을 가능성 → hero도 대체된 첫 이미지 src로 업데이트
        m = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', html, flags=re.I)
        if m:
            hero_url = m.group(1)
    # 실패 대비 마지막 보정
    html = _ensure_hero_image(html, title, category, cfg)
    print("[IMG] hero_url:", hero_url)

    # (옵션) 한/영 병치
    if (cfg.get("bilingual") or {}).get("enabled", True):
        ko_title, ko_body = generate_post_text_ko(category, cfg["auto"])
        # title/body는 영어가 이미 생성되어 있음
        merged_title, merged_html = build_bilingual_page(title, body, ko_title, ko_body, cfg)
        title, body = merged_title, merged_html
                
    # ★ SEO 마이크로데이터 삽입(본문 최상단)
    html = inject_seo_meta(title, html, hero_url, keywords=seed_kw)  # 자동 생성 글
    # 수동 글에서도 html_auto = inject_seo_meta(title, html_auto, hero_url, keywords=seed_kw)
    # ★ CTA 박스 삽입 (본문 끝)
    html = inject_cta_box(html, category, title, after_n=-1)

    # 광고/제휴 (채널별 분리: WP는 테스트 겸 광고 제외, Blogger/Tistory는 유지)
    ads = cfg["ads"].get("adsense") or {}
    wp_ads_code = None  # ← WP는 일단 제외(필요 시 이후 단계적 재도입)
    bt_ads_code = ads.get("code") if ads.get("enabled") else None
    
    html = _ensure_hero_image(html, title, category, cfg)   # ★ 퍼블리시 직전 보정

    html_wp = inject_ads_and_affiliates(
        html=html,
        adsense_code=wp_ads_code,
        notice_html=cfg["coupang_notice"]["notice_html"],
        category=category,
        affiliates_cfg=cfg["affiliates"],
        coupang_links=coupang_links,
        amazon_links=amazon_links,
        adsense_insert_after=cfg["ads"]["adsense"]["insert_after_paragraph"],
        affiliates_insert_at="end",
        adsense_marker=cfg["ads"]["adsense"].get("marker"),
        notice_marker=cfg["coupang_notice"].get("marker"),
    )
    # (기존) html_wp = inject_ads_and_affiliates(...) 까지 만든 뒤
    # === 워드프레스용: 본문 이미지 로컬라이즈 + 대표 이미지 후보 회수
    html_wp, featured_id = wordpress_localize_and_collect(html_wp, cfg.get("wordpress") or {})

    slug = slugify(title)

    # WordPress (REST)
    if cfg["wordpress"]["enabled"]:
        if dry_run:
            print("[DRYRUN] WP(REST):", title)
        else:
            try:
                res = publish_wordpress_rest(
                    cfg["wordpress"].get("site_url") or cfg["wordpress"].get("xmlrpc_url"),
                    cfg["wordpress"]["username"],
                    cfg["wordpress"]["app_password"],
                    title, html_wp,
                    status=cfg["wordpress"]["default_status"],
                    slug=slug,
                    strip_scripts=True,
                )
                print("WP(REST) OK:", res.get("link") or res.get("id"))
                # === 대표 이미지 설정 (가능하면)
                if featured_id and isinstance(res, dict) and res.get("id"):
                    ok = wordpress_set_featured_media(cfg["wordpress"], res["id"], featured_id)
                    print("[WP] set featured:", ok, "media_id=", featured_id)
            except Exception as e:
                import traceback
                print("WP(REST) FAILED:", e)
                traceback.print_exc()

    html_bt = inject_ads_and_affiliates(
        html=html,
        adsense_code=bt_ads_code,
        notice_html=cfg["coupang_notice"]["notice_html"],
        category=category,
        affiliates_cfg=cfg["affiliates"],
        coupang_links=coupang_links,
        amazon_links=amazon_links,
        adsense_insert_after=cfg["ads"]["adsense"]["insert_after_paragraph"],
        affiliates_insert_at="end",
        adsense_marker=cfg["ads"]["adsense"].get("marker"),
        notice_marker=cfg["coupang_notice"].get("marker"),
    )

    # ... html_wp / html_bt 만들어진 위치 바로 아래에:
    html_wp = wordpress_localize_images(html_wp, cfg.get("wordpress") or {})
            
    slug = slugify(title)

    # WordPress (REST)
    if cfg["wordpress"]["enabled"]:
        if dry_run:
            print("[DRYRUN] WP(REST):", title)
        else:
            try:
                res = publish_wordpress_rest(
                    cfg["wordpress"].get("site_url") or cfg["wordpress"].get("xmlrpc_url"),
                    cfg["wordpress"]["username"],
                    cfg["wordpress"]["app_password"],
                    title, html_wp,
                    status=cfg["wordpress"]["default_status"],
                    slug=slug,
                    strip_scripts=True,
                )
                print("WP(REST) OK:", res.get("link") or res.get("id"))
            except Exception as e:
                import traceback
                print("WP(REST) FAILED:", e)
                traceback.print_exc()

    # Blogger
    if cfg["blogger"]["enabled"]:
        if dry_run:
            print("[DRYRUN] Blogger:", title)
        else:
            post = publish_blogger(
                cfg["blogger"]["blog_id"], title, html_bt,
                is_draft=not cfg["blogger"]["publish"]
            )
            print("Blogger OK:", post.get("url") or post.get("id"))

    # Tistory pack
    pack_path = build_tistory_pack(title, html_bt)
    print("Tistory pack:", pack_path)

    # ===== NAVER BLOG (KO only) =====
    if (cfg.get("naver") or {}).get("enabled"):
        try:
            # 한국어 본문만 따로 생성 (이미 bilingual 켜져 있어도 네이버는 KO 전용으로)
            ko_title, ko_body = generate_post_text_ko(category, cfg["auto"])
            # 이미지/광고/마커 등은 플랫폼 특성상 최소화: 광고 스크립트 제거됨(_strip_scripts 사용)
            html_ko = inject_cta_box(ko_body, category, ko_title, after_n=-1)
            # 이미지가 1장도 없으면 히어로 폴백 삽입
            html_ko = _ensure_hero_image(html_ko, ko_title, category, cfg)
            # SEO microdata(메타)도 script 없이 들어가므로 안전
            hero_url_ko = None
            mko = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', html_ko, flags=re.I)
            if mko: hero_url_ko = mko.group(1)
            html_ko = inject_seo_meta(ko_title, html_ko, hero_url_ko, keywords=None)

            publish_naver(
                access_token=cfg["naver"]["access_token"],
                title=ko_title,
                content_html=html_ko,
                category_no=(cfg["naver"].get("category_no") or None)
            )
        except Exception as e:
            import traceback
            print("NAVER FAILED:", e)
            traceback.print_exc()

    return {"category": category, "title": title, "slug": slug, "tistory_pack": pack_path}

def process_manual_file(path, cfg, coupang_links, amazon_links, dry):
    meta, html, slug, title, post_dir, category = simple_load(path)

    # ★ 보장: 최소한 빈 문자열
    html = html or ""

    imgs = openverse_search(f"{title} {category}", size=cfg["images"]["count"], min_width=cfg["images"]["min_width"])
    html_auto = inject_online_images(html, imgs) if imgs else html
    # ★ 상대경로/깨진 src 치유 (posts/example.md 같은 케이스)
    html_auto = _fix_relative_imgs(html_auto, base_dir=post_dir)
    html = _ensure_hero_image(html, title, category, cfg)

    # ★ Cloudinary 치환도 널 안전하므로 그대로 호출
    cld = cfg.get("cloudinary") or {}
    if cld.get("enabled") and cld.get("cloud_name") and cld.get("api_key") and cld.get("api_secret"):
        html_auto = replace_imgs_to_cloudinary(html_auto, cld)

    # 대표 이미지 추출(없어도 문자열 유지)
    hero_url = None
    m = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', html_auto, flags=re.I)
    if m: hero_url = m.group(1)

    html = _ensure_hero_image(html, title, category, cfg)

    # SEO/CTA
    html_auto = inject_seo_meta(title, html_auto, hero_url, keywords=None)
    html_auto = inject_cta_box(html_auto, category or "", title, after_n=-1)

    # ↓↓↓ 반드시 html_auto를 사용해서 채널별 본문 구성
    ads = cfg["ads"].get("adsense") or {}
    wp_ads_code = ads.get("code") if ads.get("enabled") else None
    no_ads_code = None
    
    html_auto = _ensure_hero_image(html_auto, title, category or "", cfg)  # ★ 퍼블리시 직전 보정

    html_wp = inject_ads_and_affiliates(
        html=html_auto,
        adsense_code=wp_ads_code,  # 필요 시만
        notice_html=cfg["coupang_notice"]["notice_html"],
        category=category or "",
        affiliates_cfg=cfg["affiliates"],
        coupang_links=coupang_links,
        amazon_links=amazon_links,
        adsense_insert_after=cfg["ads"]["adsense"]["insert_after_paragraph"],
        affiliates_insert_at="end",
        adsense_marker=cfg["ads"]["adsense"].get("marker"),
        notice_marker=cfg["coupang_notice"].get("marker"),
    )
    # (기존) html_wp = inject_ads_and_affiliates(...) 까지 만든 뒤
    html_wp, featured_id = wordpress_localize_and_collect(html_wp, cfg.get("wordpress") or {})
    # WordPress (REST only)
    if cfg["wordpress"]["enabled"]:
        if dry:
            print("[DRYRUN] WP(REST):", title)
        else:
            try:
                res = publish_wordpress_rest(
                    cfg["wordpress"].get("site_url") or cfg["wordpress"].get("xmlrpc_url"),
                    cfg["wordpress"]["username"],
                    cfg["wordpress"]["app_password"],
                    title, html_wp,
                    status=cfg["wordpress"]["default_status"],
                    slug=slug,
                    strip_scripts=True,  # REST 전송 시 <script> 제거
                )
                print("WP(REST) OK:", res.get("link") or res.get("id"))
                if featured_id and isinstance(res, dict) and res.get("id"):
                    ok = wordpress_set_featured_media(cfg["wordpress"], res["id"], featured_id)
                    print("[WP] set featured:", ok, "media_id=", featured_id)
            except Exception as e:
                print("[WARN] WP(REST) failed:", e)

    html_bt = inject_ads_and_affiliates(
        html=html_auto,
        adsense_code=no_ads_code,  # Blogger/Tistory 스크립트 금지
        notice_html=cfg["coupang_notice"]["notice_html"],
        category=category or "",
        affiliates_cfg=cfg["affiliates"],
        coupang_links=coupang_links,
        amazon_links=amazon_links,
        adsense_insert_after=cfg["ads"]["adsense"]["insert_after_paragraph"],
        affiliates_insert_at="end",
        adsense_marker=cfg["ads"]["adsense"].get("marker"),
        notice_marker=cfg["coupang_notice"].get("marker"),
    )

    # ... html_wp / html_bt 만들어진 위치 바로 아래에:
    html_wp = wordpress_localize_images(html_wp, cfg.get("wordpress") or {})
            
    # 퍼블리시 로직 그대로...

    slug = slugify(title)

    # WordPress (REST only)
    if cfg["wordpress"]["enabled"]:
        if dry:
            print("[DRYRUN] WP(REST):", title)
        else:
            try:
                res = publish_wordpress_rest(
                    cfg["wordpress"].get("site_url") or cfg["wordpress"].get("xmlrpc_url"),
                    cfg["wordpress"]["username"],
                    cfg["wordpress"]["app_password"],
                    title, html_wp,
                    status=cfg["wordpress"]["default_status"],
                    slug=slug,
                    strip_scripts=True,  # REST 전송 시 <script> 제거
                )
                print("WP(REST) OK:", res.get("link") or res.get("id"))
            except Exception as e:
                print("[WARN] WP(REST) failed:", e)

    # Blogger
    if cfg["blogger"]["enabled"]:
        if dry:
            print("[DRYRUN] Blogger:", title)
        else:
            try:
                post = publish_blogger(
                    cfg["blogger"]["blog_id"], title, html_bt,
                    is_draft=not cfg["blogger"]["publish"]
                )
                print("Blogger OK:", post.get("url") or post.get("id"))
            except Exception as e:
                print("[WARN] Blogger publish failed:", e)

    # Tistory pack (항상 실행)
    pack_path = build_tistory_pack(title, html_bt)
    print("Tistory pack:", pack_path)
    return {"category": category, "title": title, "slug": slug, "tistory_pack": pack_path}

    # ===== NAVER BLOG (KO only) =====
    if (cfg.get("naver") or {}).get("enabled"):
        try:
            # 한국어 본문만 따로 생성 (이미 bilingual 켜져 있어도 네이버는 KO 전용으로)
            ko_title, ko_body = generate_post_text_ko(category, cfg["auto"])
            # 이미지/광고/마커 등은 플랫폼 특성상 최소화: 광고 스크립트 제거됨(_strip_scripts 사용)
            html_ko = inject_cta_box(ko_body, category, ko_title, after_n=-1)
            # 이미지가 1장도 없으면 히어로 폴백 삽입
            html_ko = _ensure_hero_image(html_ko, ko_title, category, cfg)
            # SEO microdata(메타)도 script 없이 들어가므로 안전
            hero_url_ko = None
            mko = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', html_ko, flags=re.I)
            if mko: hero_url_ko = mko.group(1)
            html_ko = inject_seo_meta(ko_title, html_ko, hero_url_ko, keywords=None)

            publish_naver(
                access_token=cfg["naver"]["access_token"],
                title=ko_title,
                content_html=html_ko,
                category_no=(cfg["naver"].get("category_no") or None)
            )
        except Exception as e:
            import traceback
            print("NAVER FAILED:", e)
            traceback.print_exc()

def main():
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()

    # CLI 플래그 우선, 없으면 ENV 적용
    if a.apply:
        dry = False
    elif a.dry_run:
        dry = True
    else:
        env_apply = os.getenv("APPLY", "").lower()
        dry = (env_apply != "true")

    cfg = env_cfg()
    print(
        "[CFG] WP enabled:", cfg["wordpress"]["enabled"], "site:", cfg["wordpress"]["site_url"],
        "| Blogger enabled:", cfg["blogger"]["enabled"], "publish:", cfg["blogger"]["publish"]
    )

    coupang_links = load_json_if_exists("coupang_links.json")
    amazon_links  = load_json_if_exists("amazon_links.json")

    # 1) 수동 글 먼저 처리(있다면)
    posts_dir = cfg.get("posts_dir", "posts")
    files = []
    for pat in [os.path.join(posts_dir, "**", "*.md"),
                os.path.join(posts_dir, "**", "*.markdown"),
                os.path.join(posts_dir, "**", "*.html")]:
        files.extend(glob.glob(pat, recursive=True))

    processed = []
    for path in files:
        print("Manual post found:", path)
        processed.append(process_manual_file(path, cfg, coupang_links, amazon_links, dry))

    # 2) 자동 생성 1건
    category = pick_next_category(cfg["auto"])
    title, body, img_query, seed_kw = generate_post(category, cfg["auto"])
    result = process_generated_post(category, title, body, img_query, seed_kw, cfg, coupang_links, amazon_links, dry_run=dry)
    processed.append(result)

    # 3) 리포트
    os.makedirs("out", exist_ok=True)
    report_path = "out/last_run_report.json"
    with open(report_path, "w", encoding="utf-8") as fp:
        fp.write(json.dumps({"ok": True, "generated": processed}, ensure_ascii=False))
    gh_output = os.environ.get("GITHUB_OUTPUT")
    if gh_output:
        with open(gh_output, "a", encoding="utf-8") as fp:
            fp.write(f"report_path={report_path}\n")  # 새 키
            fp.write(f"report={report_path}\n")       # 구 키 호환
    print("REPORT_PATH:", report_path)

if __name__ == "__main__":
    main()
