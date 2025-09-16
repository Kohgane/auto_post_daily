# -*- coding: utf-8 -*-
"""
AUTO CONTENT + ONLINE IMAGES + MULTI-PUBLISH (FINAL + NAVER)
- WordPress: REST API (Application Password, Basic Auth)
- Blogger: HTML 본문 그대로 반영
- Tistory: 반자동 HTML 팩 생성 (모바일 업로드 용이)
- Naver Blog: Refresh Token → Access Token 갱신 후 한국어+쿠팡 전용 포스팅
- 광고(AdSense) / 제휴(쿠팡·아마존) 삽입 + 중복 방지
- Openverse로 이미지 3장 자동 삽입(대표1+본문2) + 실패 시 Unsplash/Picsum 폴백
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

# === Quality helpers ===
def _word_count(html: str) -> int:
    if not isinstance(html, str): return 0
    txt = re.sub(r'(?is)<[^>]+>', ' ', html)
    return len(re.findall(r'\w+', txt))

def _toc_from_headings(html: str) -> str:
    heads = re.findall(r'(?is)<h2[^>]*>(.*?)</h2>', html)
    if not heads: return ""
    items = []
    for i,h in enumerate(heads, start=1):
        anchor = f"sec-{i}"
        html = re.sub(rf'(?is)<h2([^>]*)>{re.escape(h)}</h2>', f'<h2 id="{anchor}" \\1>{h}</h2>', html, count=1)
        items.append(f'<li><a href="#{anchor}">{re.sub(r"<[^>]+>","",h)}</a></li>')
    toc = '<nav class="post-toc" style="border:1px solid #eee;padding:12px;border-radius:8px;margin:16px 0;"><strong>On this page</strong><ol style="margin:8px 0 0 18px;">' + "".join(items) + '</ol></nav>'
    return toc

def _author_box() -> str:
    return (
        '<aside class="author-box" style="margin:24px 0;border:1px solid #eaeaea;border-radius:12px;padding:16px;background:#fafafa">'
        '<div style="font-weight:700;margin-bottom:6px">About the author</div>'
        '<p style="margin:0">Practical, beginner-friendly how-to’s only. Each post is tested and trimmed to what actually works.</p>'
        '</aside>'
    )

def _faq_block(topic: str, n: int = 3) -> str:
    qs = [
        f"Where should a beginner start with {topic}?",
        f"What’s the most common mistake in {topic}?",
        f"How can I see results in 2 weeks with {topic}?",
        f"Which tools are worth it vs. optional in {topic}?",
        f"How do I practice {topic} daily without burning out?"
    ]
    qs = qs[:max(1,n)]
    lis = []
    for q in qs:
        lis.append(f"<dt>{q}</dt><dd><p>Keep it small and repeatable. Use a 20-minute block, one clear action, and a weekly review to adjust.</p></dd>")
    return '<section class="faq"><h2>FAQ</h2><dl>' + "".join(lis) + '</dl></section>'

def _references_block(category: str) -> str:
    bank = {
        "fashion": [
            ("Color & contrast basics", "https://en.wikipedia.org/wiki/Color_theory"),
            ("Fabric primers", "https://www.masterclass.com/articles/types-of-fabric")
        ],
        "coffee": [
            ("Extraction basics", "https://en.wikipedia.org/wiki/Coffee_extraction"),
            ("Brew ratios", "https://www.baristahustle.com/lesson/brew-ratios/")
        ],
        "koreanbeauty": [
            ("Sunscreen basics", "https://www.aad.org/public/everyday-care/sun-protection/sunscreen"),
            ("Skin barrier", "https://www.ncbi.nlm.nih.gov/books/NBK532276/")
        ],
        "travel": [
            ("Packing light", "https://onebag.com/"),
            ("Public transit tips", "https://www.intltravel.us/transport")
        ],
        "tech": [
            ("FOSS basics", "https://opensource.guide/"),
            ("Web performance", "https://web.dev/learn/")
        ],
        "health": [
            ("Physical activity guidelines", "https://www.who.int/news-room/fact-sheets/detail/physical-activity"),
            ("Nutrition basics", "https://www.hsph.harvard.edu/nutritionsource/healthy-eating-plate/")
        ],
        "books": [
            ("How to read better", "https://fs.blog/how-to-read-a-book/"),
            ("Note-taking", "https://www.coursera.org/articles/note-taking")
        ],
        "economy": [
            ("Inflation primer", "https://www.imf.org/en/About/Factsheets/Sheets/2016/07/27/15/31/Inflation"),
            ("GDP basics", "https://www.bea.gov/resources/learning-center/what-to-know-gdp")
        ],
        "crypto": [
            ("Blockchain basics", "https://www.ibm.com/topics/blockchain"),
            ("Keys & wallets", "https://bitcoin.org/en/you-need-to-know")
        ],
        "cafes-korea": [
            ("Seoul tourism (official)", "https://english.visitseoul.net/"),
            ("Design & interiors inspo", "https://www.archdaily.com/")
        ],
    }
    links = bank.get(category, [])
    if not links: return ""
    items = "".join([f'<li><a href="{u}" target="_blank" rel="nofollow noopener">{t}</a></li>' for t,u in links])
    return '<section class="refs"><h2>References & further reading</h2><ul>' + items + '</ul></section>'

# === helpers: image + wp media ===
def get_first_image_src(html: str) -> str | None:
    if not isinstance(html, str):
        return None
    m = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', html or "", flags=re.I)
    return m.group(1) if m else None

# --- REST 게시 보조 헬퍼 ---
def _strip_scripts(html: str) -> str:
    """REST/Naver로 보낼 때 안전하게 <script> 제거"""
    return re.sub(r'(?is)<script[^>]*>.*?</script>', '', html)

def _wp_base_url_from_xmlrpc(url: str) -> str:
    """https://site.com/xmlrpc.php -> https://site.com"""
    return re.sub(r'/xmlrpc\.php$', '', url.rstrip('/'))

# ========================= ENV CONFIG =========================
def _create_clipboard_files(pack_path: str, title: str) -> tuple[str, str]:
    base, _ = os.path.splitext(pack_path)
    clip_html = base + ".clipboard.html"
    title_txt = base + ".title.txt"
    try:
        html = open(pack_path, "r", encoding="utf-8").read()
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
        "quality": {
            "min_words": 1200,          # 최소 단어 수(짧으면 자동로 확장)
            "noindex_below": 700,       # 이보다 짧으면 noindex 부여
            "faq_count": 3              # FAQ 자동 생성 개수
        },

        "adsense": {
            "client": os.getenv("ADSENSE_CLIENT", "").strip(),
            "slot": os.getenv("ADSENSE_SLOT", "").strip(),
        },

        # 자동 생성 설정
        "auto": {
            "rotation": [
                "fashion", "travel", "self-improvement", "photography",
                "koreanbeauty", "coffee", "music", "movies",
                "tech", "health", "books", "economy", "crypto",
                "kcafes"  # 한국의 대형 예쁜 카페 소개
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
                "tech": ["AI basics", "useful apps", "automation", "productivity stacks"],
                "health": ["mobility", "sleep hygiene", "habit loops", "beginner workouts"],
                "books": ["reading habits", "note-taking", "non-fiction picks", "summaries"],
                "economy": ["personal finance", "inflation basics", "interest rates", "etfs"],
                "crypto": ["bitcoin", "ethereum", "wallet safety", "on-ramps"],
                "kcafes": ["signature drinks", "interior design", "photo spots", "location"]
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
                "tech": ["no-code automation wins", "ai tools you’ll keep", "clean note systems"],
                "health": ["daily movement checklist", "sleep first strategies", "beginner-friendly strength"],
                "books": ["how to read consistently", "note templates that stick", "favorite highlight systems"],
                "economy": ["basics you can use", "quick recession checks", "understanding rates fast"],
                "crypto": ["custody basics", "fees and bridges", "simple risk rules"],
                "kcafes": ["interior and vibe", "signature drink picks", "best seats and light"]
            },
            "tone": "friendly, expert, beginner-friendly, concise and practical",
            "target_words": 900
        },

        # 광고/제휴
        "ads": {
            "adsense": {
                "enabled": bool(os.getenv("ADSENSE_CLIENT")),
                "insert_after_paragraph": int(os.getenv("ADSENSE_INSERT_AFTER", "4")),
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
                "<!--NOTICE_MARKER--><p>※ 본 글에는 제휴 링크가 포함되어 있습니다. "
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
            "site_url": os.getenv("WP_SITE_URL", ""),
            "username": os.getenv("WP_USERNAME", ""),
            "app_password": os.getenv("WP_APP_PASSWORD", ""),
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

        # ====== NAVER Blog ======
        "naver": {
            "enabled": bool(os.getenv("NAVER_CLIENT_ID")),
            "category_no": os.getenv("NAVER_CATEGORY_NO", None),  # 없으면 기본 카테고리
        },

        # 이미지(Openverse)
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

        # Cloudinary (있으면 자동 사용)
        "cloudinary": {
            "enabled": bool(os.getenv("CLOUDINARY_CLOUD_NAME")),
            "cloud_name": os.getenv("CLOUDINARY_CLOUD_NAME", ""),
            "api_key": os.getenv("CLOUDINARY_API_KEY", ""),
            "api_secret": os.getenv("CLOUDINARY_API_SECRET", ""),
            "folder": os.getenv("CLOUDINARY_FOLDER", "blog_uploads")
        },

        # Bilingual (EN+KO)
        "bilingual": {
            "enabled": os.getenv("BILINGUAL", "true").lower() == "true",
            "title_separator": " / ",
            "label_en": "English",
            "label_ko": "한국어",
            "layout": "stack",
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

# ===== 사이트 품질 시그널 유틸 =====
def _site_footer_links() -> str:
    return (
        '<section class="site-links" style="margin-top:32px;font-size:0.9em;color:#666">'
        '<p>More on this site:</p>'
        '<ul>'
        '<li><a href="/about">About</a></li>'
        '<li><a href="/contact">Contact</a></li>'
        '<li><a href="/privacy-policy">Privacy Policy</a></li>'
        '<li><a href="/category">Browse all categories</a></li>'
        '</ul>'
        '</section>'
    )

def _internal_links_block(category: str) -> str:
    pool = {
        "fashion": [
            ("/capsule-wardrobe-7-steps", "Capsule wardrobe in 7 steps"),
            ("/fit-guide-beginners", "Fit guide for beginners"),
            ("/color-theory-basics", "Color theory basics"),
        ],
        "coffee": [
            ("/home-brewing-guide", "Home brewing guide"),
            ("/latte-art-beginners", "Latte art for beginners"),
            ("/best-coffee-beans-2025", "Best beans this year"),
        ],
        "economy": [
            ("/inflation-explained", "Inflation explained simply"),
            ("/gdp-why-it-matters", "Why GDP matters"),
            ("/crypto-vs-stocks", "Crypto vs stocks"),
        ],
        "tech": [
            ("/ai-tools-2025", "AI tools to start with"),
            ("/cloud-basics", "Cloud basics for builders"),
            ("/productivity-stack", "Productivity stack 101"),
        ],
        "health": [
            ("/10-min-routine", "10-minute daily routine"),
            ("/mobility-basics", "Mobility basics"),
            ("/sleep-checklist", "Sleep quality checklist"),
        ],
    }
    links = pool.get(category, [])
    if not links: return ""
    import random
    picks = random.sample(links, min(2, len(links)))
    items = "".join([f'<li><a href="{u}">{t}</a></li>' for u,t in picks])
    return '<section class="related"><h2>Related reads</h2><ul>' + items + '</ul></section>'

def strengthen_body_for_quality(html: str, category: str, title: str) -> str:
    try:
        html = _insert_after_paragraph(html, _internal_links_block(category), after_n=3)
    except Exception:
        html += _internal_links_block(category)
    html += _site_footer_links()
    html = _strip_markers(html, "<!--ADSENSE_MARKER-->", "<!--NOTICE_MARKER-->")
    html = _dedup_paragraphs(html, max_repeats=1)
    return html

# ===== 애드센스 분산 =====
def inject_adsense_balanced(html: str, client: str | None, slot: str | None, max_ads: int = 2) -> str:
    if not client or not slot: return html
    import re
    parts = re.split(r'(?i)(</p>)', html)
    out, count = [], 0
    for i, chunk in enumerate(parts):
        out.append(chunk)
        if chunk.strip().lower() == '</p>' and count < max_ads:
            if (i > 6 and count == 0) or (i > len(parts)//2 and count == 1):
                ad = (
                    f'<ins class="adsbygoogle" style="display:block;margin:20px 0;" '
                    f'data-ad-client="{client}" data-ad-slot="{slot}" '
                    f'data-ad-format="auto" data-full-width-responsive="true"></ins>'
                    '<script>(adsbygoogle=window.adsbygoogle||[]).push({});</script>'
                )
                out.append(ad)
                count += 1
    return "".join(out)

def _download_to_tmp(url: str) -> str | None:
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

        fd, path = tempfile.mkstemp(suffix=suffix)
        with os.fdopen(fd, 'wb') as f:
            f.write(r.content)
        return path
    except Exception as e:
        print("[WARN] image download failed:", e)
        return None

def wp_localize_content_images(base_or_xmlrpc_url: str, username: str, app_password: str, html: str) -> str:
    """
    본문 내 <img src=...>를 모두 워드프레스 /media에 업로드하고
    src를 업로드된 media의 source_url로 치환.
    실패 시 원본 src 유지.
    """
    if not isinstance(html, str) or not html:
        return html or ""

    base = base_or_xmlrpc_url or ""
    if base.endswith("/xmlrpc.php"):
        base = _wp_base_url_from_xmlrpc(base)
    media_api = base.rstrip("/") + "/wp-json/wp/v2/media"
    auth = base64.b64encode(f"{username}:{app_password}".encode()).decode()
    headers_base = {"Authorization": f"Basic {auth}"}

    def _upload_bytes(blob: bytes, filename_hint: str, content_type: str | None = None) -> str | None:
        try:
            if not blob:
                return None
            fname = os.path.basename((filename_hint.split("?")[0] or "img").rstrip("/")) or "img"
            if "." not in fname:
                fname += ".jpg"
            headers = dict(headers_base)
            headers["Content-Disposition"] = f'attachment; filename="{fname}"'
            headers["Content-Type"] = (content_type or "image/jpeg")  # ← 기본값 강제
            resp = requests.post(media_api, headers=headers, data=blob, timeout=35)
            resp.raise_for_status()
            return resp.json().get("source_url")
        except Exception as e:
            print("[WARN] wp_localize_content_images upload fail:", e)
            return None

    def _download(url: str) -> tuple[bytes|None, str|None]:
        try:
            r = requests.get(url, timeout=25, headers={"User-Agent": "BlogAutoPublisher/2 (+github-actions)"}, allow_redirects=True)
            r.raise_for_status()
            ct = (r.headers.get("Content-Type") or "").split(";")[0].strip().lower() or None
            return r.content, ct
        except Exception as e:
            print("[WARN] wp_localize_content_images download fail:", e)
            return None, None

    srcs = re.findall(r'<img[^>]+src=["\']([^"\']+)["\']', html, flags=re.I)
    out = html
    for s in srcs:
        if not s or not s.startswith("http"):
            # 상대경로/데이터URI 등은 건너뜀 (이미 replace_imgs_to_cloudinary가 처리했을 수도 있음)
            continue
        blob, ct = _download(s)
        if not blob:
            # 최후 폴백: 항상 응답되는 picsum 이미지를 올려서라도 본문이 '빈 이미지'가 되지 않게
            fb = "https://picsum.photos/1600/900.jpg"
            blob, ct = _download(fb)
            if not blob:
                continue
            up = _upload_bytes(blob, fb, content_type=ct)
            if up:
                out = out.replace(s, up)
                print("[WP] localized fallback image:", s, "->", up)
            continue
    return out

def replace_imgs_to_cloudinary(html: str, cloud_cfg: dict) -> str:
    """본문 내 이미지를 Cloudinary로 업로드. 실패 시 원본을 유지하고 최후엔 picsum으로 대체."""
    if not isinstance(html, str) or not html:
        return html or ""

    try:
        init_cloudinary(cloud_cfg)
    except Exception as e:
        print("[WARN] Cloudinary init failed:", e)
        return html

    # 상대/빈 경로 제거용
    def _is_bad_src(s: str) -> bool:
        if not s: return True
        if s.startswith("data:"): return True
        if s.startswith("./") or s.startswith("../"): return True
        if s.startswith("/") and not s.startswith("http"): return True
        return False

    srcs = re.findall(r'<img[^>]+src=["\']([^"\']+)["\']', html, flags=re.I)
    if not srcs:
        return html

    out = html
    for s in srcs:
        original = s
        # 나쁜 src는 곧바로 picsum 대체
        if _is_bad_src(s):
            fallback = "https://picsum.photos/1600/900.jpg"
            out = out.replace(original, fallback)
            print("[IMG] bad src -> fallback:", original, "->", fallback)
            continue

        # 우선 직접 다운로드(Unsplash Source 포함) → 업로드
        tmp = _download_to_tmp(s)
        if not tmp:
            # 다운로드 자체가 실패 → 최후 fallback
            fallback = "https://picsum.photos/1600/900.jpg"
            out = out.replace(original, fallback)
            print("[IMG] download fail -> fallback:", original, "->", fallback)
            continue

        try:
            url = upload_local_image(tmp, folder=cloud_cfg.get('folder'))
            if url:
                out = out.replace(original, url)
                print("[IMG] -> Cloudinary:", url)
            else:
                # Cloudinary가 None을 주면 원본 유지 (표시만 되게)
                print("[WARN] Cloudinary returned None, keeping original:", original)
        except Exception as e:
            print("[WARN] Cloudinary upload failed:", e)
            # 업로드 실패해도 원본 유지
        finally:
            try: os.remove(tmp)
            except Exception: pass

    return out

def _ensure_hero_image(html: str, title: str, category: str, cfg: dict) -> str:
    import random
    if not isinstance(html, str) or not html:
        html = ""
    if re.search(r'<img[^>]+src=["\']', html, flags=re.I):
        return html
    img_url = f"https://picsum.photos/1600/900.jpg?random={random.randint(1000,9999)}"
    figure = f'<figure><img src="{img_url}" alt="{title}"/></figure>'
    return figure + "\n" + html

def _dedup_block(html: str, marker: str) -> str:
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

def _strip_markers(html: str, *markers: str) -> str:
    out = html
    for m in markers:
        if m:
            out = out.replace(m, "")
    out = re.sub(r'<!--\s*[^>]*?-->', '', out, flags=re.S)
    return out

def _dedup_paragraphs(html: str, max_repeats: int = 1) -> str:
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
        "movies": "영화 로그 남기기",
        "tech": "오늘의 자동화 한 가지",
        "health": "하루 10분 움직이기",
        "books": "한 쪽만 읽고 메모",
        "economy": "지표 한 개만 확인",
        "crypto": "보안 체크 한 줄",
        "kcafes": "다음에 갈 카페 저장"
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

def _safe_hero_url(url: str | None) -> str | None:
    """다운로드가 확실한 URL만 통과. 안 되면 picsum으로 대체."""
    if not url or not url.startswith("http"):
        return "https://picsum.photos/1600/900.jpg"
    try:
        headers = {"User-Agent": "BlogAutoPublisher/2 (+github-actions)"}
        r = requests.get(url, timeout=12, headers=headers, allow_redirects=True)
        r.raise_for_status()
        ct = (r.headers.get("Content-Type") or "").lower()
        if not ct.startswith("image/"):
            return "https://picsum.photos/1600/900.jpg"
        return r.url  # 최종 이미지 URL
    except Exception:
        return "https://picsum.photos/1600/900.jpg"

def inject_cta_box(html: str, category: str, title: str, after_n: int = -1) -> str:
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
    m = re.search(r'(.{60,}?[.!?])', txt)
    if m and len(m.group(1)) <= limit:
        return m.group(1).strip()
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
    if keywords is None and seed_kw is not None:
        keywords = seed_kw
    desc = _build_meta_description_from_html(html, limit=160)
    micro = _build_schema_microdata(title=title, description=desc, image_url=hero_url)
    if keywords:
        kw = ", ".join(keywords)
        micro = micro.replace('</div>', f'<meta itemprop="keywords" content="{kw}"/></div>')
    # --- quality: noindex for short posts ---
    try:
        q = env_cfg().get("quality", {})
        if _word_count(html) < q.get("noindex_below", 700):
            micro = micro.replace('</div>','<meta itemprop="robots" content="noindex,nofollow"/></div>')
    except Exception:
        pass
    return micro + "\n" + html

# ========================= 로더 =========================
def simple_load(path):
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

# ========================= 타이틀/본문 생성 =========================
def _human_title(category: str, seed_kw: list[str]) -> str:
    year = datetime.utcnow().year
    bank = {
        "fashion": [
            "Capsule Wardrobe: 7 Steps That Actually Work",
            "K-Fashion Starter: Fit, Colors, and Easy Wins",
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
        "photography": [
            "Shoot Better in Natural Light",
            "Composition You Can Learn Fast",
            "Edit Faster, Share Better"
        ],
        "self-improvement": [
            "Build a Small-But-Serious Routine",
            "Habit Stacking That Sticks",
            "Time Blocking Without Burnout"
        ],
        "music": [
            "Curate Playlists That Teach Your Ear",
            "Find Deep Cuts, Not Just Hits",
            "Make a Mix that Flows"
        ],
        "movies": [
            "Log Films the Smart Way",
            "Learn Cinematography by Watching",
            "A Practical Movie Journal"
        ],
        "tech": [
            "Use AI/Automation You’ll Actually Keep",
            "Simple Tools that Save an Hour",
            "A Practical Starter for No-Code Wins"
        ],
        "health": [
            "Daily Movement That Actually Sticks",
            "Sleep-First Health Basics",
            "Beginner Strength Without Burnout"
        ],
        "books": [
            "How to Read Daily and Remember",
            "Make Notes You’ll Reuse",
            "Simple Systems for Better Reading"
        ],
        "economy": [
            "Economy Basics You Can Use",
            "Interest Rates in Plain English",
            "A Pocket Guide to Inflation"
        ],
        "crypto": [
            "Crypto for Pragmatists",
            "Wallet Safety, The Essentials",
            "Fees and Bridges: Simple Rules"
        ],
        "kcafes": [
            "Big & Beautiful Cafés in Korea",
            "Signature Drinks and Photo Spots",
            "Where to Go Next: Café Edition"
        ]
    }
    base = random.choice(bank.get(category, [f"Starter Guide to {category.title()}"]))
    if seed_kw and random.random() < 0.6:
        sub = random.choice(seed_kw).title()
        return f"{base} — {sub} ({year})"
    return f"{base} ({year})"

def generate_post_text(category, cfg_auto):
    import random, re
    tone = cfg_auto["tone"]
    target = cfg_auto["target_words"]
    kw_pool = cfg_auto["keyword_bank"].get(category, [])
    sub_pool = cfg_auto["subtopic_bank"].get(category, [])
    seed_kw = random.sample(kw_pool, k=min(3, len(kw_pool))) if kw_pool else []
    subs = random.sample(sub_pool, k=min(4, len(sub_pool))) if sub_pool else []

    title = _human_title(category, seed_kw)

    intros = [
        f"<p>Starting with <b>{category}</b> can feel overwhelming. This guide strips it down to small steps you can repeat.</p>",
        f"<p>If you’ve been curious about <b>{category}</b> but didn’t know where to start, you’re not alone. Here’s a practical, beginner-first path.</p>",
        f"<p><b>{category.title()}</b> doesn’t have to be complicated. Follow a short checklist, avoid common pitfalls, and keep what works.</p>"
    ]
    intro = random.choice(intros)

    advice_lines = [
        "Start small and focus on consistency, not perfection.",
        "Give yourself 10 minutes a day — it’s enough to build momentum.",
        "Keep short notes of what worked; it compounds results.",
        "Don’t try everything at once. One tweak at a time."
    ]

    sections = []
    for s in subs:
        advice = random.choice(advice_lines)
        sections.append(
            f"<h2>{s.title()}</h2>\n"
            f"<p>{advice} In the context of <i>{s.lower()}</i>, try this:</p>\n"
            "<ul>"
            "<li>Define one clear action today.</li>"
            "<li>Do it in the same time/place for habit strength.</li>"
            "<li>Adjust weekly instead of chasing daily perfection.</li>"
            "</ul>"
        )

    checklist = (
        "<h2>Quick Checklist</h2>\n"
        "<ul><li>Block 20–30 minutes for practice</li>"
        "<li>Pick just one subsection to focus on</li>"
        "<li>Write down one small win</li></ul>"
    )

    kw_html = ("<p><em>Keywords to keep in mind:</em> " +
               ", ".join([f"<span>{kw}</span>" for kw in seed_kw]) +
               " — used naturally across this guide.</p>") if seed_kw else ""

    summary = (
        "<h2>Summary</h2>\n"
        "<p>Small, repeated actions beat big, unsustainable efforts. "
        "Treat this guide as a loop: try, note what worked, repeat with minor improvements.</p>"
    )

    cta_box = (
        "<div style='border:1px solid #ddd; padding:15px; margin:20px 0; "
        "background:#fafafa; border-radius:8px;'>"
        "<strong>👉 Ready to try?</strong><br/>Pick one step and put it into action today.</div>"
    )

    body = "\n".join([intro] + sections + [checklist, kw_html, summary, cta_box])

    # 품질 강화(내부링크/푸터/정리)
    body = strengthen_body_for_quality(body, category, title)

    # 길이 보정
    while len(re.findall(r'\w+', body)) < target:
        body += "<p>Progress compounds when you keep it simple. No need to be perfect — just consistent.</p>"

    return title, body, seed_kw

# ===== 한국어 버전 =====
def generate_post_text_ko(category, cfg_auto):
    tips = [
        "한 번에 다 하려 하지 말고, 작은 단계부터 시작하세요.",
        "매일 10분만 투자해도 충분히 달라집니다.",
        "무엇이 효과 있었는지 짧게 메모해두면 다음 시도가 쉬워집니다.",
        "완벽보다 지속이 중요합니다. 부담을 낮추세요.",
    ]
    title_bank = {
        "fashion": ["캡슐 워드로브, 부담 없이 시작하는 법", "핏·컬러·기본기: 막힘 없이 가는 스타일 루틴"],
        "coffee": ["집에서 카페처럼: 부담 없는 핸드드립", "원두부터 컵까지, 초보를 위한 쉬운 규칙"],
        "koreanbeauty": ["아침 루틴, 가볍고 단단하게", "수분·차단·장벽: 기본부터 차근차근"],
        "travel": ["2일 도시 여행, 가볍게 계획하는 법", "짐은 가볍게, 경험은 풍성하게"],
        "photography": ["자연광 촬영, 당장 써먹는 팁", "구도는 간단하게, 결과는 깔끔하게"],
        "self-improvement": ["작지만 진지한 루틴 만들기", "시간을 지키는 간단한 습관"],
        "music": ["귀가 트이는 플레이리스트", "히트곡 말고, 취향을 키우는 선택"],
        "movies": ["영화 로그, 꾸준히 남기는 방법", "보면서 배우는 촬영·편집 포인트"],
        "tech": ["오늘 당장 쓰는 간단 자동화", "AI를 부담 없이 적응시키는 법"],
        "health": ["하루 10분 루틴으로 몸 트기", "잠부터 바로잡는 건강 습관"],
        "books": ["꾸준히 읽고 남기는 독서 루틴", "하이라이트를 기록으로 바꾸는 법"],
        "economy": ["경제 상식, 핵심만 빠르게", "금리/물가를 쉽게 읽는 법"],
        "crypto": ["지갑 보안과 기본 개념", "초보를 위한 간단 규칙"],
        "kcafes": ["한국의 대형 예쁜 카페들", "시그니처 음료와 포토 스팟"]
    }
    ko_title = random.choice(title_bank.get(category, [f"{category} 시작 가이드"]))

    sub_pool = cfg_auto["subtopic_bank"].get(category, [])
    subs = random.sample(sub_pool, k=min(3, len(sub_pool))) if sub_pool else []

    intro = (
        f"<p><b>{category}</b>를 막 시작하려면 정보가 너무 많아 오히려 막막하죠. "
        "이 글은 복잡한 이론보다, 당장 써먹을 수 있는 작은 단계에 집중합니다.</p>"
    )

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

    checklist = (
        "<h2>빠른 체크리스트</h2>"
        "<ul><li>20~30분 블록 잡기</li>"
        "<li>한 섹션만 파고들기</li>"
        "<li>작은 성과 한 줄 기록하기</li></ul>"
    )
    summary = (
        "<h2>정리</h2>"
        "<p>완벽보다 반복입니다. 작게 시작하고, 기록을 남기고, 다음에 한 걸음만 개선하세요.</p>"
    )
    cta = (
        "<div style='border:1px solid #ddd;padding:15px;margin:20px 0;"
        "background:#fafafa;border-radius:8px;'>"
        "<strong>👉 오늘 바로 시작해보기</strong><br/>"
        "욕심을 덜고 작은 한 걸음부터.</div>"
    )

    # ① ko_body를 먼저 만든다
    ko_body = "\n".join([intro] + sections + [checklist, summary, cta])

    # ② 그 다음 품질 강화(내부링크/푸터/중복정리)
    ko_body = strengthen_body_for_quality(ko_body, category, ko_title)
    return ko_title, ko_body

def build_bilingual_page(title_en: str, body_en: str, title_ko: str, body_ko: str, cfg: dict):
    sep = (cfg.get("bilingual") or {}).get("title_separator", " / ")
    label_en = (cfg.get("bilingual") or {}).get("label_en", "English")
    label_ko = (cfg.get("bilingual") or {}).get("label_ko", "한국어")
    merged_title = f"{title_en}{sep}{title_ko}"
    out = []
    out.append(f'<h2 style="margin-top:0">{label_en}</h2>')
    out.append(body_en)
    out.append("<hr/>")
    out.append(f"<h2>{label_ko}</h2>")
    out.append(body_ko)
    return merged_title, "\n".join(out)

# ========================= 이미지(Openverse) =========================
def openverse_search(query: str | list, size=3, min_width=1200):
    def _picsum_fallback(qtext: str):
        return [{
            "url": "https://picsum.photos/1600/900.jpg",
            "title": "photo", "creator": "", "source": "",
            "thumbnail": "", "width": 1600, "height": 900,
                }]

    if isinstance(query, (list, tuple)):
        q_str = " ".join([str(x) for x in query if x])
    else:
        q_str = str(query or "")

    url = "https://api.openverse.engineering/v1/images"
    params = {"q": q_str, "size": max(1, int(size)) * 2, "format": "json", "license_type": "all"}

    try:
        r = requests.get(url, params=params, timeout=20)
        if r.status_code != 200:
            print(f"[WARN] Openverse non-200: {r.status_code} {r.url}")
            return _picsum_fallback(q_str)
        data = r.json()
        items = data.get("results") or []
        out = []
        for item in items:
            w = item.get("width") or 0
            if w and w < min_width:
                continue
            out.append({
                "url": item.get("url"),
                "title": item.get("title") or "",
                "creator": item.get("creator") or "",
                "source": item.get("foreign_landing_url") or "",
                "thumbnail": item.get("thumbnail"),
                "width": w,
                "height": item.get("height") or 0,
            })
            if len(out) >= size:
                break
        if not out:
            return _picsum_fallback(q_str)
        return out
    except Exception as e:
        print("[WARN] Openverse search failed (exception):", e)
        return _picsum_fallback(q_str)

def fig_from_image(img, post_title: str | None = None):
    # 캡션 문자열 준비
    cap_parts = []
    if img.get("creator"):
        cap_parts.append(f'© {img["creator"]}')
    if img.get("source"):
        cap_parts.append(f'<a href="{img["source"]}" target="_blank" rel="noopener">source</a>')
    cap = " · ".join(cap_parts)

    # ALT 텍스트 (제목 기반 + 포스트 제목 보강)
    base_alt = (img.get("title") or "").strip()
    if not base_alt and post_title:
        base_alt = f"{post_title} – illustrative image"
    alt = (base_alt or "post image").replace('"', '&quot;')

    # figcaption 생성 (alt와 cap 함께)
    cap_html = ""
    if alt or cap:
        cap_html = (
            f'<figcaption style="font-size:0.9em;color:#666;margin-top:6px;">'
            f'{alt}{(" — " + cap) if cap else ""}</figcaption>'
        )

    return (
        '<figure class="post-hero" style="margin:16px 0;">'
        f'<img loading="lazy" decoding="async" src="{img["url"]}" alt="{alt}" '
        'style="width:100%;height:auto;border-radius:12px;display:block;">'
        f'{cap_html}'
        '</figure>'
    )

def inject_online_images(html: str, images: list, page_title: str | None = None):
    if not images: return html
    out = fig_from_image(images[0], page_title) + "\n" + html
    for i, idx in enumerate([2, 4], start=1):
        if i < len(images):
            out = _insert_after_paragraph(out, fig_from_image(images[i], page_title), after_n=idx)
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
    if notice_html and notice_marker not in out:
        out = notice_html + "\n" + out
    out = _dedup_block(out, notice_marker)

    if adsense_code and adsense_marker not in out:
        out = _insert_after_paragraph(out, adsense_code, after_n=adsense_insert_after)
    out = _dedup_block(out, adsense_marker)

    ex = set((affiliates_cfg or {}).get("exclude_categories", []))
    if category not in ex:
        tail = _gather_affiliate_snippets(category, affiliates_cfg, coupang_links, amazon_links)
        if tail:
            block = "<hr/>\n" + "\n".join(tail)
            if isinstance(affiliates_insert_at, int):
                out = _insert_after_paragraph(out, block, after_n=max(1, affiliates_insert_at))
            else:
                out = out + "\n" + block

    out = _strip_markers(out, adsense_marker, notice_marker)
    out = _dedup_paragraphs(out, max_repeats=1)
    return out

# ========================= 퍼블리셔 =========================

# ===== WordPress/Blogger: featured image helpers =====
import mimetypes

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

def _guess_mime_from_url(url: str, fallback="image/jpeg") -> str:
    mt, _ = mimetypes.guess_type(url)
    return (mt or fallback)

def upload_media_to_wp(base_or_xmlrpc_url: str, username: str, app_password: str, image_url: str, filename_hint="hero") -> dict | None:
    try:
        base = base_or_xmlrpc_url or ""
        if base.endswith("/xmlrpc.php"):
            base = _wp_base_url_from_xmlrpc(base)
        api = base.rstrip("/") + "/wp-json/wp/v2/media"

        blob, ct = _download_bytes(image_url)
        if not blob:
            # 최후 폴백: picsum을 다운받아 올린다
            fb = "https://picsum.photos/1600/900.jpg"
            blob, ct = _download_bytes(fb)
            if not blob:
                print("[WARN] upload_media_to_wp: download failed")
                return None
            image_url = fb

        ext = ".jpg"
        if (ct or "").endswith("png"): ext = ".png"
        elif (ct or "").endswith("webp"): ext = ".webp"
        elif (ct or "").endswith("gif"): ext = ".gif"
        fname = (slugify(filename_hint) or "image") + ext

        token = base64.b64encode(f"{username}:{app_password}".encode()).decode()
        headers = {
            "Authorization": f"Basic {token}",
            "Accept": "application/json",
            "Content-Disposition": f'attachment; filename="{fname}"',
            "Content-Type": (ct or "image/jpeg"),  # 406 방지: 기본값 강제
        }
        resp = requests.post(api, headers=headers, data=blob, timeout=35)
        if resp.status_code in (401,403,406):
            # 한 번 더: picsum으로 재시도
            if "picsum.photos" not in image_url:
                fb = "https://picsum.photos/1600/900.jpg"
                blob, ct = _download_bytes(fb)
                if blob:
                    headers["Content-Type"] = (ct or "image/jpeg")
                    resp = requests.post(api, headers=headers, data=blob, timeout=35)
        resp.raise_for_status()
        media = resp.json()
        print("[WP] media uploaded:", media.get("id"), media.get("source_url"))
        return media
    except Exception as e:
        print("[WARN] upload_media_to_wp failed:", e)
        return None

def publish_blogger_with_image(blog_id, title, content, is_draft=False, hero_url: str | None = None):
    """Blogger: 본문 이미지 자동 fetch + 대표 이미지 유도"""
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    creds = Credentials.from_authorized_user_file("token.json", scopes=['https://www.googleapis.com/auth/blogger'])
    service = build('blogger', 'v3', credentials=creds, cache_discovery=False)
    body = {'kind': 'blogger#post', 'title': title, 'content': content}
    # Blogger는 content 내 이미지를 자동으로 긁어 저장하도록 fetchImages 옵션을 제공
    # hero_url이 있다면 content 맨 위에 <img> 한 번 더 보장해 주는 것도 도움이 됨(이미 있으면 중복 제거 루틴이 필터링)
    return service.posts().insert(
        blogId=blog_id, body=body, isDraft=is_draft, fetchImages=True
    ).execute()

def _wp_basic_auth_header(site_or_xmlrpc_url: str, username: str, app_password: str) -> tuple[str, dict]:
    # xmlrpc가 넘어오더라도 base URL로 정리
    base = site_or_xmlrpc_url or ""
    if base.endswith("/xmlrpc.php"):
        base = re.sub(r'/xmlrpc\.php$', '', base.rstrip('/'))
    headers = {
        "User-Agent": "BlogAutoPublisher/2 (+github-actions)",
        "Accept": "application/json",
    }
    token = base64.b64encode(f"{username}:{app_password}".encode()).decode()
    headers["Authorization"] = f"Basic {token}"
    return base, headers

def wp_upload_featured_image_from_url(base_url: str, username: str, app_password: str, img_url: str) -> int | None:
    """img_url을 워드프레스 media로 업로드하고 media ID 반환"""
    try:
        if not (base_url and username and app_password and img_url and img_url.startswith("http")):
            return None
        media_api = base_url.rstrip("/") + "/wp-json/wp/v2/media"
        auth = base64.b64encode(f"{username}:{app_password}".encode()).decode()
        headers = {"Authorization": f"Basic {auth}"}
        r = requests.get(img_url, timeout=25)
        r.raise_for_status()
        data = r.content
        filename = os.path.basename((img_url.split("?")[0] or "hero").rstrip("/")) or "hero"
        if "." not in filename:
            filename += ".jpg"
        up = requests.post(
            media_api,
            headers={**headers, "Content-Disposition": f'attachment; filename="{filename}"'},
            data=data,
            timeout=30,
        )
        up.raise_for_status()
        return up.json().get("id")
    except Exception as e:
        print("[WARN] WP media upload failed:", e)
        return None
                
def publish_wordpress_rest(site_or_xmlrpc_url: str, username: str, app_password: str, title: str,
    content_html: str, status: str = "publish", slug: str | None = None, *, 
    strip_scripts: bool = True, timeout: int = 30, featured_media: int | None = None):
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
    if featured_media is not None:                 # ← 여기!
        payload["featured_media"] = featured_media # ← 여기!

    resp = requests.post(api, headers=headers, json=payload, timeout=timeout)
    if resp.status_code == 406:
        raise RuntimeError("WP REST 406 Not Acceptable: body rejected (likely <script>).")
    if resp.status_code == 401:
        raise RuntimeError("WP REST 401 Unauthorized.")
    if resp.status_code == 403:
        raise RuntimeError("WP REST 403 Forbidden.")
    resp.raise_for_status()
    return resp.json()

def publish_blogger(blog_id, title, content, is_draft=False):
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    creds = Credentials.from_authorized_user_file("token.json", scopes=['https://www.googleapis.com/auth/blogger'])
    service = build('blogger', 'v3', credentials=creds, cache_discovery=False)
    body = {'kind': 'blogger#post', 'title': title, 'content': content}
    return service.posts().insert(blogId=blog_id, body=body, isDraft=is_draft).execute()

# ===== NAVER =====
def get_naver_access_token():
    url = "https://nid.naver.com/oauth2.0/token"
    params = {
        "grant_type": "refresh_token",
        "client_id": os.getenv("NAVER_CLIENT_ID"),
        "client_secret": os.getenv("NAVER_CLIENT_SECRET"),
        "refresh_token": os.getenv("NAVER_REFRESH_TOKEN"),
    }
    r = requests.get(url, params=params, timeout=10)
    r.raise_for_status()
    data = r.json()
    if "access_token" not in data:
        raise RuntimeError(f"Naver token refresh failed: {data}")
    return data["access_token"]

def publish_naver_blog(title, content_html, category_no=None):
    token = get_naver_access_token()
    headers = {"Authorization": f"Bearer {token}"}
    payload = {"title": title, "contents": _strip_scripts(content_html)}
    if category_no:
        payload["categoryNo"] = category_no
    res = requests.post(
        "https://openapi.naver.com/blog/writePost.json",
        headers=headers,
        data=payload,
        timeout=15
    )
    res.raise_for_status()
    out = res.json()
    print("[NAVER] Publish OK:", out)
    return out

def build_naver_html(ko_body: str, category: str, hero_url: str | None,
                     coupang_links: dict, notice_html: str) -> str:
    """네이버용: 한국어 전용 + 쿠팡 링크만 + 스크립트 제거"""
    # 대표 이미지(있으면 상단에)
    hero = f'<figure><img src="{hero_url}" alt="대표 이미지" style="width:100%;height:auto;border-radius:12px;"></figure>' if hero_url else ""
    # 쿠팡 링크 꼬리 (common + 카테고리별)
    tail = []
    if coupang_links:
        if category and category in coupang_links: tail += coupang_links.get(category, [])
        tail += coupang_links.get("common", [])
    affiliate_block = "<hr/>\n" + "\n".join(tail) if tail else ""

    html = "\n".join([
        notice_html or "",
        hero,
        ko_body,
        affiliate_block
    ])
    # 네이버는 <script> 금지
    return _strip_scripts(html)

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
    _create_clipboard_files(path, title)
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

# 함수 시그니처 (정정)
def process_generated_post(category, title, body, img_query, seed_kw, cfg, coupang_links, amazon_links, dry_run=True):
    # 1) 원본 본문에 온라인 이미지 삽입
    imgs = openverse_search(img_query, size=max(1, cfg["images"]["count"]), min_width=cfg["images"]["min_width"])
    html = inject_online_images(body, imgs) if imgs else body
    # ALT에 제목 반영되게 post_title을 넣어주려면 위에서 fig_from_image 호출부를 수정했을 경우 body 대신 아래처럼:
    # html = inject_online_images(body, imgs) if imgs else body
    # 2) hero 후보
    hero_url = imgs[0]["url"] if imgs else None
    print("[IMG] candidates:", [i.get("url") for i in (imgs or [])])

    # 3) Cloudinary 치환(가능 시)
    cld_cfg = cfg.get("cloudinary") or {}
    if cld_cfg.get("enabled") and cld_cfg.get("cloud_name") and cld_cfg.get("api_key") and cld_cfg.get("api_secret"):
        html = replace_imgs_to_cloudinary(html, cld_cfg)
        # Cloudinary로 교체된 첫 번째 이미지를 hero로 재설정
        m = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', html, flags=re.I)
        if m: hero_url = m.group(1)

    # 4) hero_url 안전화
    hero_url = _safe_hero_url(hero_url)


    # 3) (옵션) 한/영 병치
    if (cfg.get("bilingual") or {}).get("enabled", True):
        ko_title, ko_body = generate_post_text_ko(category, cfg["auto"])
        title, html_bi = build_bilingual_page(title, html, ko_title, ko_body, cfg)
        html = html_bi

    # 4) SEO + CTA + 히어로 보정
    html = inject_seo_meta(title, html, hero_url, keywords=seed_kw)
    html = inject_cta_box(html, category, title, after_n=-1)
    html = _ensure_hero_image(html, title, category, cfg)

    # 5) 광고/제휴 (채널별)
    # 기존: ads = cfg["ads"].get("adsense") or {}  ← NameError 원인(없었음)
    ads_cfg   = (cfg.get("ads") or {}).get("adsense") or {}
    # inject_adsense_balanced()에서 사용할 클라이언트/슬롯(없으면 ENV 폴백)
    ads_client = (cfg.get("adsense") or {}).get("client") or os.getenv("ADSENSE_CLIENT", "")
    ads_slot   = (cfg.get("adsense") or {}).get("slot")   or os.getenv("ADSENSE_SLOT", "")

    wp_ads_code = None                                  # WP는 당분간 광고 스크립트 끔
    bt_ads_code = ads_cfg.get("code") if ads_cfg.get("enabled") else None

    # 품질 시그널(내부링크+푸터+정리)
    html = strengthen_body_for_quality(html, category, title)

    html_wp = inject_ads_and_affiliates(
        html=html,
        adsense_code=wp_ads_code,
        notice_html=cfg["coupang_notice"]["notice_html"],
        category=category,
        affiliates_cfg=cfg["affiliates"],
        coupang_links=coupang_links,
        amazon_links=amazon_links,
        adsense_insert_after=ads_cfg.get("insert_after_paragraph", 3),
        affiliates_insert_at="end",
        adsense_marker=ads_cfg.get("marker"),
        notice_marker=cfg["coupang_notice"].get("marker"),
    )
    if cfg["wordpress"]["enabled"]:
        html_wp = wp_localize_content_images(
            cfg["wordpress"].get("site_url") or cfg["wordpress"].get("xmlrpc_url"),
            cfg["wordpress"]["username"],
            cfg["wordpress"]["app_password"],
            html_wp
        )

    html_bt = inject_ads_and_affiliates(
        html=html,
        adsense_code=bt_ads_code,
        notice_html=cfg["coupang_notice"]["notice_html"],
        category=category,
        affiliates_cfg=cfg["affiliates"],
        coupang_links=coupang_links,
        amazon_links=amazon_links,
        adsense_insert_after=ads_cfg.get("insert_after_paragraph", 3),
        affiliates_insert_at="end",
        adsense_marker=ads_cfg.get("marker"),
        notice_marker=cfg["coupang_notice"].get("marker"),
    )

    # Blogger/Tistory만 문단 분산형 광고 1~2개 추가
    html_bt = inject_adsense_balanced(html_bt, ads_client, ads_slot)

    # NAVER: 한국어 본문 + 쿠팡만
    naver_enabled = (cfg.get("naver") or {}).get("enabled", False)
    naver_cat = (cfg.get("naver") or {}).get("category_no", None)
    ko_title_only, ko_body_only = generate_post_text_ko(category, cfg["auto"])
    html_naver = build_naver_html(
        ko_body=ko_body_only,
        category=category,
        hero_url=hero_url,
        coupang_links=coupang_links,
        notice_html=cfg["coupang_notice"]["notice_html"]
    )

    slug = slugify(title)

    # --- WordPress 대표이미지 업로드 & 연결 ---
    wp_feat_id = None
    try:
        if cfg["wordpress"]["enabled"] and hero_url and hero_url.startswith("http"):
            base = (cfg["wordpress"].get("site_url") or cfg["wordpress"].get("xmlrpc_url") or "").rstrip("/")
            wp_feat_id = wp_upload_featured_image_from_url(base, cfg["wordpress"]["username"], cfg["wordpress"]["app_password"], hero_url)
            print("[WP] featured_media id:", wp_feat_id)
    except Exception as e:
        print("[WARN] WP featured upload error:", e)

    # 6) 퍼블리시
    # 6-1) WordPress (대표이미지 업로드 → featured_media 지정)
    if cfg["wordpress"]["enabled"]:
        featured_id = None
        if (not dry_run) and hero_url:
            media = upload_media_to_wp(
                cfg["wordpress"].get("site_url") or cfg["wordpress"].get("xmlrpc_url"),
                cfg["wordpress"]["username"],
                cfg["wordpress"]["app_password"],
                hero_url,
                filename_hint=title
            )
            if media:
                featured_id = media.get("id")
        if dry_run:
            print("[DRYRUN] WP(REST):", title, "| featured_media:", featured_id)
        else:
            try:
                res = publish_wordpress_rest(
                    cfg["wordpress"].get("site_url") or cfg["wordpress"].get("xmlrpc_url"),
                    cfg["wordpress"]["username"],
                    cfg["wordpress"]["app_password"],
                    title, html_wp,
                    status=cfg["wordpress"]["default_status"],
                    slug=slug,
                    featured_media=featured_id,              # ★ 핵심
                    strip_scripts=True,
                )
                print("WP(REST) OK:", res.get("link") or res.get("id"))
            except Exception as e:
                import traceback
                print("WP(REST) FAILED:", e)
                traceback.print_exc()

    # 6-2) Blogger (fetchImages=True로 썸네일/대표 유도)
    if cfg["blogger"]["enabled"]:
        if dry_run:
            print("[DRYRUN] Blogger:", title)
        else:
            post = publish_blogger_with_image(
                cfg["blogger"]["blog_id"], title, html_bt,
                is_draft=not cfg["blogger"]["publish"],
                hero_url=hero_url
            )
            print("Blogger OK:", post.get("url") or post.get("id"))

    # NAVER
    if naver_enabled:
        if dry_run:
            print("[DRYRUN] NAVER:", ko_title_only)
        else:
            try:
                publish_naver_blog(
                    title=ko_title_only,
                    content_html=html_naver,
                    category_no=naver_cat
                )
            except Exception as e:
                import traceback
                print("[NAVER] FAILED:", e)
                traceback.print_exc()

    # Tistory pack
    pack_path = build_tistory_pack(title, html_bt)
    print("Tistory pack:", pack_path)

    return {"category": category, "title": title, "slug": slug, "tistory_pack": pack_path}

def process_manual_file(path, cfg, coupang_links, amazon_links, dry):
    meta, html, slug, title, post_dir, category = simple_load(path)
    html = html or ""
    imgs = openverse_search(f"{title} {category}", size=cfg["images"]["count"], min_width=cfg["images"]["min_width"])
    # 이미지 주입 후 hero 잡기
    html_auto = inject_online_images(html, imgs, page_title=title) if imgs else html

    cld = cfg.get("cloudinary") or {}
    if cld.get("enabled") and cld.get("cloud_name") and cld.get("api_key") and cld.get("api_secret"):
        html_auto = replace_imgs_to_cloudinary(html_auto, cld)

    # 대표 이미지 추출 → 없으면 보정 삽입
    hero_url = get_first_image_src(html_auto)
    if not hero_url:
        html_auto = _ensure_hero_image(html_auto, title, category or "", cfg)
        hero_url = get_first_image_src(html_auto)
    
    # hero_url = None
    m = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', html_auto, flags=re.I)
    if m: hero_url = m.group(1)
    hero_url = _safe_hero_url(hero_url)


    html_auto = inject_seo_meta(title, html_auto, hero_url, keywords=None)
    html_auto = inject_cta_box(html_auto, category or "", title, after_n=-1)
    html_auto = _ensure_hero_image(html_auto, title, category or "", cfg)

    # ads = cfg["ads"].get("adsense") or {}
    # wp_ads_code = None
    # no_ads_code = None

    # 품질 시그널(내부링크+푸터+정리)
    html = strengthen_body_for_quality(html, category, title)

    # 채널 분기 전, 광고는 “Blogger/Tistory만” 분산 삽입 (WP는 406/스크립트 제거 이슈)
    ads = cfg["ads"].get("adsense") or {}
    ads_client = os.getenv("ADSENSE_CLIENT", "")
    ads_slot   = os.getenv("ADSENSE_SLOT", "")

    # WP용/BT용 본문 만들기
    html_wp = inject_ads_and_affiliates(
        html=html,
        adsense_code=None,  # ← WP는 스크립트 광고 안 넣음(REST에서 제거/406 이슈 회피)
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
    if cfg["wordpress"]["enabled"]:
        html_wp = wp_localize_content_images(
            cfg["wordpress"].get("site_url") or cfg["wordpress"].get("xmlrpc_url"),
            cfg["wordpress"]["username"],
            cfg["wordpress"]["app_password"],
            html_wp
        )

    html_bt = inject_ads_and_affiliates(
        html=html,
        adsense_code=None,  # ← 먼저 공지/제휴만 넣고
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
    # 그리고 Blogger/Tistory에만 애드센스 “상/중 2개” 분산 삽입
    html_bt = inject_adsense_balanced(html_bt, ads_client, ads_slot)

    slug = slugify(title)

    # WordPress
    if cfg["wordpress"]["enabled"]:
        if dry:
            print("[DRYRUN] WP(REST):", title)
        else:
            featured_id = None
            if hero_url:
                media = upload_media_to_wp(
                    cfg["wordpress"].get("site_url") or cfg["wordpress"].get("xmlrpc_url"),
                    cfg["wordpress"]["username"],
                    cfg["wordpress"]["app_password"],
                    hero_url,
                    filename_hint=title
                )
                if media:
                    featured_id = media.get("id")
            try:
                res = publish_wordpress_rest(
                    cfg["wordpress"].get("site_url") or cfg["wordpress"].get("xmlrpc_url"),
                    cfg["wordpress"]["username"],
                    cfg["wordpress"]["app_password"],
                    title, html_wp,
                    status=cfg["wordpress"]["default_status"],
                    slug=slug,
                    featured_media=featured_id,    # ★ 핵심
                    strip_scripts=True,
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
                post = publish_blogger_with_image(
                    cfg["blogger"]["blog_id"], title, html_bt,
                    is_draft=not cfg["blogger"]["publish"],
                    hero_url=hero_url
                )
                print("Blogger OK:", post.get("url") or post.get("id"))
            except Exception as e:
                print("[WARN] Blogger publish failed:", e)

    pack_path = build_tistory_pack(title, html_bt)
    print("Tistory pack:", pack_path)
    return {"category": category, "title": title, "slug": slug, "tistory_pack": pack_path}

def main():
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()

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
        "| Blogger enabled:", cfg["blogger"]["enabled"], "publish:", cfg["blogger"]["publish"],
        "| Naver enabled:", (cfg.get("naver") or {}).get("enabled", False)
    )

    # example.md 자동 포스팅 차단: 파일은 처리하되 퍼블리시는 됨(요구시 아래에서 skip)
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
        base = os.path.basename(path).lower()
        if base.startswith("example"):   # ★ 예시글 배제
            print("[SKIP] example post:", path); continue
        # 400단어 미만 문서도 스킵(저품질 방지)
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                raw = f.read()
            if _word_count(raw) < 400:
                print("[SKIP] too short manual post:", path); continue
        except Exception:
            pass

        print("Manual post found:", path)
        processed.append(process_manual_file(path, cfg, coupang_links, amazon_links, dry))

    # 2) 자동 생성 1건
    category = pick_next_category(cfg["auto"])
    title, body, img_query, seed_kw = generate_post(category, cfg["auto"])
    result = process_generated_post(category, title, body, img_query, seed_kw,
                                    cfg, coupang_links, amazon_links, dry_run=dry)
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
