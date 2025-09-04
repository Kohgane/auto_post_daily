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

        # 자동 생성 설정
        "auto": {
            "rotation": [
                "fashion", "travel", "self-improvement", "photography",
                "koreanbeauty", "coffee", "music", "movies"
            ],
            "keyword_bank": {
                "fashion": ["capsule wardrobe", "style basics", "fit guide", "color theory"],
                "travel": ["carry-on packing", "budget itinerary", "hidden gems", "local food tips"],
                "self-improvement": ["habit stacking", "time blocking", "goal setting", "mindfulness"],
                "photography": ["composition", "natural light", "prime lens", "editing workflow"],
                "koreanbeauty": ["double cleansing", "essence", "SPF routine", "skin barrier"],
                "coffee": ["hand drip", "single origin", "brew ratio", "Korean café"],
                "music": ["playlist curation", "music discovery", "audio quality", "K-pop classics"],
                "movies": ["watchlist", "director's style", "cinematography", "K-cinema"]
            },
            # ★ K-패션 서브주제 확장(힙 브랜드 초점)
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
                "movies": ["review template", "themes & motifs", "how to log films"]
            },
            "tone": "friendly, expert, beginner-friendly, concise and practical",
            "target_words": 1000
        },

        # 광고/제휴
        "ads": {
            "adsense": {
                "enabled": bool(os.getenv("ADSENSE_CLIENT")),
                "insert_after_paragraph": int(os.getenv("ADSENSE_INSERT_AFTER", "2")),
                "marker": "<!--ADSENSE_MARKER-->",  # 화면에 안 보이는 주석 마커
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
            "marker": "<!--NOTICE_MARKER-->",  # 화면에 안 보이는 주석 마커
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

        # ====== WordPress (REST) ======
        "wordpress": {
            "enabled": bool(os.getenv("WP_SITE_URL")),
            "site_url": os.getenv("WP_SITE_URL", ""),   # ex) https://your-site.wordpress.com
            "username": os.getenv("WP_USERNAME", ""),
            "app_password": os.getenv("WP_APP_PASSWORD", ""),  # 공백 없이!
            "default_status": os.getenv("WP_STATUS", "publish"),
        },

        # ====== Blogger ======
        "blogger": {
            "enabled": bool(os.getenv("BLOGGER_BLOG_ID")),
            "blog_id": os.getenv("BLOGGER_BLOG_ID", ""),
            "publish": os.getenv("BLOGGER_PUBLISH", "false").lower() == "true",
            "client_secrets_file": "credentials.json",
            "token_file": "token.json",
        },

        # 이미지(Openverse)
        "images": {
            "provider": "openverse",
            "count": 3,
            "min_width": 1200,
            "query_from": "meta_title_category",
        },

        # ★ Openverse 실패 시 Unsplash 폴백 옵션
        "fallback_images": {
            "unsplash_enabled": os.getenv("UNSPLASH_FALLBACK", "true").lower() == "true",
            "unsplash_size": "1600x900"
        },
        # ★ Cloudinary (있으면 자동 사용)
        "cloudinary": {
            "enabled": bool(os.getenv("CLOUDINARY_CLOUD_NAME")),
            "cloud_name": os.getenv("CLOUDINARY_CLOUD_NAME", ""),
            "api_key": os.getenv("CLOUDINARY_API_KEY", ""),
            "api_secret": os.getenv("CLOUDINARY_API_SECRET", ""),
            "folder": os.getenv("CLOUDINARY_FOLDER", "blog_uploads")
        },

        # === 추가: 이중언어 토글(기본 True) ===
        "bilingual": {
            "enabled": os.getenv("BILINGUAL", "true").lower() == "true",
            "layout": "details",  # details | stack
        }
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
        r = requests.get(url, timeout=20)
        r.raise_for_status()
        suffix = '.jpg'
        ct = r.headers.get('Content-Type','')
        if 'png' in ct: suffix = '.png'
        elif 'webp' in ct: suffix = '.webp'
        fd, path = tempfile.mkstemp(suffix=suffix)
        with os.fdopen(fd, 'wb') as f:
            f.write(r.content)
        return path
    except Exception as e:
        print("[WARN] image download failed:", e)
        return None

def replace_imgs_to_cloudinary(html: str, cloud_cfg: dict) -> str:
    """본문 내 <img src="...">를 찾아 Cloudinary URL로 교체 (네 uploader 사용)"""
    try:
        init_cloudinary(cloud_cfg)  # 네가 준 시그니처 그대로(cfg dict)
    except Exception as e:
        print("[WARN] Cloudinary init failed:", e)
        return html

    srcs = re.findall(r'<img[^>]+src=["\']([^"\']+)["\']', html, flags=re.I)
    if not srcs:
        return html

    out = html
    for s in srcs:
        if not s or s.startswith('data:'):
            continue
        tmp = _download_to_tmp(s)
        if not tmp:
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
    return out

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
    tone = cfg_auto["tone"]; target = cfg_auto["target_words"]
    kw_pool = cfg_auto["keyword_bank"].get(category, [])
    sub_pool = cfg_auto["subtopic_bank"].get(category, [])
    seed_kw = random.sample(kw_pool, k=min(3, len(kw_pool))) if kw_pool else []
    subs = random.sample(sub_pool, k=min(4, len(sub_pool))) if sub_pool else []

    title = _human_title(category, seed_kw)  # ★ 교체

    intro = (
        f"<p>If you’ve wanted to get into <b>{category}</b> without the overwhelm, "
        "this is a short, repeatable plan. One small win per day—no rabbit holes.</p>"
    )

    sections = []
    for s in subs:
        sections.append(
            f"<h2>{s.title()}</h2>\n"
            f"<p>{_sentence('Why it matters for beginners')} "
            f"{_sentence('What to do in 10 minutes')} "
            f"{_sentence('Common mistake and how to avoid it')}</p>\n"
            f"<ul>"
            f"<li>{_sentence('Start with the minimum viable step')}</li>"
            f"<li>{_sentence('Measure once, improve once')}</li>"
            f"<li>{_sentence('Leave a note for your next session')}</li>"
            f"</ul>"
        )

    checklist = (
        "<h2>Quick Checklist</h2>\n"
        "<ul>"
        "<li>Set a 20–30 minute block</li>"
        "<li>Work through one subsection only</li>"
        "<li>Save progress and one tiny next step</li>"
        "</ul>"
    )
    
    #kw_html = "<p><em>SEO keywords:</em> " + ", ".join(seed_kw) + "</p>" if seed_kw else ""

    summary = (
        "<h2>Summary</h2>\n"
        "<p>Pick a small slice, repeat daily, and keep a written trail. "
        "Your beginner-friendly system grows by doing, not by planning.</p>"
    )

    body = "\n".join([intro] + sections + [checklist, summary]) # kw_html,

    # 길이 확장 + 중복 줄이기
    if len(re.findall(r'\w+', body)) < target:
        seeds = {
            "fashion": "Start with breathable basics and build texture later.",
            "travel": "Keep your base kit fixed so you only vary the context.",
            "self-improvement": "Friction kills routines; remove one blocker a day.",
            "photography": "Light and distance matter more than gear at first.",
            "koreanbeauty": "Your skin barrier is the foundation—don’t strip it.",
            "coffee": "Grind size consistency beats any single gadget upgrade.",
            "music": "Sequence matters—contrast, then cohesion, then surprise.",
            "movies": "Log what you felt, then what you saw, then what you think."
        }
        filler_line = seeds.get(category, "Keep the system small and repeatable.")
        added = []
        while len(re.findall(r'\w+', body + "".join(added))) < target and len(added) < 10:
            added.append(f"<p>{filler_line}</p>")
        body += "\n" + "\n".join(added)

    return title, body, seed_kw

# ===== (ADD) 한국어 자동 생성 + 한/영 병치 =====
def generate_post_text_ko(category, cfg_auto):
    tone = "친절하고 전문가적인 톤, 초보자 친화적, 간결하고 실용적"
    sub_pool = (cfg_auto.get("subtopic_bank") or {}).get(category, []) or []
    seed_kw = (cfg_auto.get("keyword_bank") or {}).get(category, []) or []

    title_map = {
        "fashion": "초보자를 위한 캡슐 워드로브 7단계",
        "travel": "어디든 재사용 가능한 2일 도시 여행 템플릿",
        "self-improvement": "바쁜 초보자를 위한 작지만 진지한 루틴",
        "photography": "자연광 사진 빠른 시작 가이드",
        "koreanbeauty": "K-뷰티 아침 루틴: 수분·보호·간단",
        "coffee": "한국 카페러를 위한 노스트레스 푸어오버 레시피",
        "music": "귀를 훈련시키는 플레이리스트 큐레이션",
        "movies": "영화 로그로 시네마토그래피 배우기"
    }
    title = title_map.get(category, f"{category} 시작 가이드")

    intro = (
        f"<p>이 글은 {tone}로 작성되었습니다. <b>{category}</b>를 시작하고 싶은데 막막했다면, "
        f"아래 체크리스트를 반복 적용해 보세요.</p>"
    )

    sections = []
    for s in sub_pool[:4]:
        sections.append(
            f"<h2>{s}</h2>\n"
            f"<p>왜 중요한지, 10분 안에 무엇을 할지, 흔한 실수와 피하는 방법을 간단히 정리합니다.</p>\n"
            f"<ul>"
            f"<li>최소 실행 단계를 먼저 수행</li>"
            f"<li>한 번 측정하고 한 번 개선</li>"
            f"<li>다음 번을 위한 메모 남기기</li>"
            f"</ul>"
        )

    checklist = (
        "<h2>빠른 체크리스트</h2>\n"
        "<ul>"
        "<li>20–30분 블록 설정</li>"
        "<li>하위 섹션 하나만 처리</li>"
        "<li>작은 다음 단계 한 줄 기록</li>"
        "</ul>"
    )
    #kw_html = "<p><em>SEO 키워드:</em> " + ", ".join(seed_kw) + "</p>" if seed_kw else ""
    summary = (
        "<h2>요약</h2>\n"
        "<p>작게 시작하고 매일 반복하며 기록을 남기세요. 계획보다 실행이 성장의 핵심입니다.</p>"
    )
    filler = {
        "fashion": "통기성 좋은 기본부터 시작하고, 질감은 나중에 더하세요.",
        "travel": "기본 장비는 고정하고 맥락만 바꾸세요.",
        "self-improvement": "마찰을 줄이면 루틴이 유지됩니다.",
        "photography": "처음엔 장비보다 빛과 거리감이 더 중요합니다.",
        "koreanbeauty": "피부 장벽을 우선하세요—과한 세정은 금물.",
        "coffee": "분쇄 균일도가 대부분의 문제를 해결합니다.",
        "music": "대비 → 결속 → 깜짝 요소 순으로 배열해 보세요.",
        "movies": "느낀 점 → 본 것 → 생각 순으로 기록해 보세요."
    }.get(category, "작은 시스템을 반복가능하게 유지하세요.")
    body = "\n".join([intro] + sections + [checklist, summary, f"<p>{filler}</p>"])
    return title, body

def build_bilingual_page(en_title: str, en_html: str, ko_title: str, ko_html: str) -> tuple[str, str]:
    title = f"{en_title} / {ko_title}"
    wrapper = f"""
<section>
  <details open>
    <summary><b>English</b></summary>
    <div lang="en">
      {en_html}
    </div>
  </details>
  <details>
    <summary><b>한국어</b></summary>
    <div lang="ko">
      {ko_html}
    </div>
  </details>
</section>
"""
    return title, wrapper

# ========================= 이미지(Openverse) =========================
def openverse_search(query: str | list, size=3, min_width=1200):
    """
    - q가 list/tuple로 들어와도 하나의 문자열로 합쳐 보냄 (400 방지)
    - Openverse 400/실패 시 Unsplash Source 폴백 (키 불필요)
    """
    # 1) 쿼리 정규화: list/tuple -> " "로 join
    if isinstance(query, (list, tuple)):
        q_str = " ".join([str(x) for x in query if x])
    else:
        q_str = str(query or "")

    # 2) 올바른 도메인으로 고정
    url = "https://api.openverse.engineering/v1/images"

    params = {
        "q": q_str,
        "size": size * 2,
        "format": "json",
        "license_type": "all"
        # "openverse_api": "true"  # 불필요하므로 제거 (일부 설정에서 400 유발 소지)
    }
    def _unsplash_fallback(qtext: str):
        from urllib.parse import quote_plus
        q_encoded = quote_plus(qtext)  # ← 항상 str
        cfg = env_cfg().get("fallback_images", {})
        size_hint = cfg.get("unsplash_size", "1600x900")
        return [{
            "url": f"https://source.unsplash.com/{size_hint}/?{q_encoded}",
            "title": "photo", "creator": "", "source": "",
            "thumbnail": "", "width": 0, "height": 0
        }]

    try:
        import requests
        r = requests.get(url, params=params, timeout=20)
        # 어떤 환경에선 4xx도 raise_for_status 전에 그대로 내려오니 직접 체크
        if r.status_code != 200:
            print(f"[WARN] Openverse non-200: {r.status_code} {r.url}")
            return _unsplash_fallback(q_str)
        r.raise_for_status()
        data = r.json()
        out = []
        for item in (data.get("results") or []):
            w = item.get("width") or 0
            if w and w < min_width:
                continue
            out.append({
                "url": item.get("url"),
                "title": item.get("title") or "",
                "creator": item.get("creator") or "",
                "source": item.get("foreign_landing_url") or "",
                "thumbnail": item.get("thumbnail"),
                "width": w, "height": item.get("height") or 0,
            })
            if len(out) >= size:
                break
        if not out:
            return _unsplash_fallback(q_str)
        return out
    except Exception as e:
        print("[WARN] Openverse search failed (exception):", e)
        return _unsplash_fallback(q_str)
                
def fig_from_image(img):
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

def publish_blogger(blog_id, title, content, is_draft=False):
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    creds = Credentials.from_authorized_user_file("token.json", scopes=['https://www.googleapis.com/auth/blogger'])
    service = build('blogger', 'v3', credentials=creds, cache_discovery=False)
    body = {'kind': 'blogger#post', 'title': title, 'content': content}
    # content는 HTML 그대로 전달 (escape 금지)
    return service.posts().insert(blogId=blog_id, body=body, isDraft=is_draft).execute()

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
        with open(path, "w", encoding="utf-8") as f:
            f.write(html)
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
    rot = auto_cfg["rotation"]
    state_path = "schedule_state.json"
    state = load_json_if_exists(state_path) or {}
    idx = state.get("idx", -1)
    idx = (idx + 1) % len(rot)
    cat = rot[idx]
    state["idx"] = idx
    save_json(state_path, state)
    return cat

def generate_post(category, auto_cfg):
    title, body, seed_kw = generate_post_text(category, auto_cfg)
    img_query = f"{title} {category} " + " ".join(seed_kw or [])
    return title, body, img_query, seed_kw

def process_generated_post(category, title, body, img_query, seed_kw, cfg, coupang_links, amazon_links, dry_run=True):
    # 이미지
    imgs = openverse_search(img_query, size=max(1, cfg["images"]["count"]), min_width=cfg["images"]["min_width"])
    html = inject_online_images(body, imgs) if imgs else body
    hero_url = imgs[0]["url"] if imgs else None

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

    # (옵션) 한/영 병치
    if (cfg.get("bilingual") or {}).get("enabled", True):
        ko_title, ko_body = generate_post_text_ko(category, cfg["auto"])
        bi_title, bi_html = build_bilingual_page(title, html, ko_title, ko_body)
        title, html = bi_title, bi_html
                
    # ★ SEO 마이크로데이터 삽입(본문 최상단)
    html = inject_seo_meta(title, html, hero_url, seed_kw)  # 자동 생성 글
    # 수동 글에서도 html_auto = inject_seo_meta(title, html_auto, hero_url, seed_kw=None)
    # ★ CTA 박스 삽입 (본문 끝)
    html = inject_cta_box(html, category, title, after_n=-1)

    # 광고/제휴 (채널별 분리: WP는 테스트 겸 광고 제외, Blogger/Tistory는 유지)
    ads = cfg["ads"].get("adsense") or {}
    wp_ads_code = None  # ← WP는 일단 제외(필요 시 이후 단계적 재도입)
    bt_ads_code = ads.get("code") if ads.get("enabled") else None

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

    return {"category": category, "title": title, "slug": slug, "tistory_pack": pack_path}

def process_manual_file(path, cfg, coupang_links, amazon_links, dry):
    meta, html, slug, title, post_dir, category = simple_load(path)
    imgs = openverse_search(f"{title} {category}", size=cfg["images"]["count"], min_width=cfg["images"]["min_width"])
    html_auto = inject_online_images(html, imgs) if imgs else html
    hero_url = imgs[0]["url"] if imgs else None

    # Cloudinary (있으면 치환 + hero 갱신)
    if cfg.get("cloudinary") and cfg["cloudinary"].get("enabled"):
        env_cloud = {
            "cloud_name": os.getenv("CLOUDINARY_CLOUD_NAME", ""),
            "api_key":    os.getenv("CLOUDINARY_API_KEY", ""),
            "api_secret": os.getenv("CLOUDINARY_API_SECRET", ""),
            "folder":     "blog_uploads"
        }
        cld_cfg = cfg.get("cloudinary") if cfg["cloudinary"].get("api_key") else env_cloud
        if cld_cfg.get("cloud_name") and cld_cfg.get("api_key") and cld_cfg.get("api_secret"):
            html_auto = replace_imgs_to_cloudinary(html_auto, cld_cfg)
            m = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', html_auto, flags=re.I)
            if m:
                hero_url = m.group(1)

    ads = cfg["ads"].get("adsense") or {}
    wp_ads_code = ads.get("code") if ads.get("enabled") else None
    no_ads_code = None  # Blogger/Tistory에 스크립트 넣기 싫으면 None

    # ★ SEO 메타 삽입
    html_auto = inject_seo_meta(title, html_auto, hero_url)
    # ★ CTA 박스 삽입 (본문 끝)
    html_auto = inject_cta_box(html_auto, category or "", title, after_n=-1)

    # WordPress용
    html_wp = inject_ads_and_affiliates(
        html=html_auto,
        adsense_code=wp_ads_code,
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

    # Blogger/Tistory용 (애드센스 스크립트 제외)
    html_bt = inject_ads_and_affiliates(
        html=html_auto,
        adsense_code=no_ads_code,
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
    result = process_generated_post(category, title, body, seed_kw, img_query, cfg, coupang_links, amazon_links, dry_run=dry)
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
