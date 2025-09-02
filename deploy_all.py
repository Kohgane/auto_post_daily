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

import os, json, glob, re, sys, random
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

import tempfile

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
    # 첫 번째만 남기고 나머지 marker 제거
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
        # 이 marker는 건너뛴다
        i = j + len(marker)
    return "".join(out)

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
def generate_post_text(category, cfg_auto):
    tone = cfg_auto["tone"]; target = cfg_auto["target_words"]
    kw_pool = cfg_auto["keyword_bank"].get(category, [])
    sub_pool = cfg_auto["subtopic_bank"].get(category, [])
    seed_kw = random.sample(kw_pool, k=min(3, len(kw_pool))) if kw_pool else []
    subs = random.sample(sub_pool, k=min(4, len(sub_pool))) if sub_pool else []

    title = {
        "fashion": "Build a Beginner-Friendly Capsule Wardrobe in 7 Steps",
        "travel": "A Practical 2-Day City Template You Can Reuse Anywhere",
        "self-improvement": "The Small-But-Serious Routine for Busy Beginners",
        "photography": "Natural Light Photography: A Quick-Start Guide",
        "koreanbeauty": "K-Beauty Morning Routine: Hydrated, Protected, Simple",
        "coffee": "A No-Stress Pour-Over Recipe for Korean Café Lovers",
        "music": "Curating Playlists that Actually Teach Your Ears",
        "movies": "How to Log Films and Learn Cinematography from Watching"
    }.get(category, f"Starter Guide to {category.title()}")

    intro = (
        f"<p>This guide is written in a {tone}. If you’ve been meaning to start with "
        f"<b>{category}</b> but felt overwhelmed, use this as a simple checklist you can repeat.</p>"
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
    kw_html = "<p><em>SEO keywords:</em> " + ", ".join(seed_kw) + "</p>" if seed_kw else ""
    summary = (
        "<h2>Summary</h2>\n"
        "<p>Pick a small slice, repeat daily, and keep a written trail. "
        "Your beginner-friendly system grows by doing, not by planning.</p>"
    )

    body = "\n".join([intro] + sections + [checklist, kw_html, summary])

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

# ========================= 이미지(Openverse) =========================
def openverse_search(query: str, size=3, min_width=1200):
    url = "https://api.openverse.engineering/v1/images"
    params = {"q": query, "size": size * 2, "format": "json", "license_type": "all", "openverse_api": "true"}
    try:
        r = requests.get(url, params=params, timeout=20); r.raise_for_status()
        data = r.json(); out = []
        for item in (data.get("results") or []):
            w = item.get("width") or 0
            if w and w < min_width: continue
            out.append({
                "url": item.get("url"),
                "title": item.get("title") or "", "creator": item.get("creator") or "",
                "source": item.get("foreign_landing_url") or "", "thumbnail": item.get("thumbnail"),
                "width": w, "height": item.get("height") or 0,
            })
            if len(out) >= size: break
        return out
    except Exception as e:
        print("[WARN] Openverse search failed:", e); return []

def fig_from_image(img):
    cap_parts = []
    if img.get("creator"): cap_parts.append(f'© {img["creator"]}')
    if img.get("source"):  cap_parts.append(f'<a href="{img["source"]}" target="_blank" rel="noopener">source</a>')
    cap = " · ".join(cap_parts); cap_html = f"<figcaption>{cap}</figcaption>" if cap else ""
    alt = (img.get("title") or "image").replace('"','&quot;')
    return f'<figure><img src="{img["url"]}" alt="{alt}"/>{cap_html}</figure>'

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
    return title, body, img_query

def process_generated_post(category, title, body, img_query, cfg, coupang_links, amazon_links, dry_run=True):
    # 이미지
    imgs = openverse_search(img_query, size=max(1, cfg["images"]["count"]), min_width=cfg["images"]["min_width"])
    html = inject_online_images(body, imgs) if imgs else body

    # 2) Cloudinary 치환(시크릿/설정이 있을 때만)
    cld_cfg = None
    if cfg.get("cloudinary") and cfg["cloudinary"].get("enabled"):
        # env_cfg()로 쓰는 구성이라면 cfg["cloudinary"] 대신 env에서 읽었다면 맞춰주세요
        # (지금은 config.yaml 대신 env_cfg() 기반이라면 아래처럼 바꿔야 할 수도 있음)
        env_cloud = {
            "cloud_name": os.getenv("CLOUDINARY_CLOUD_NAME", ""),
            "api_key":    os.getenv("CLOUDINARY_API_KEY", ""),
            "api_secret": os.getenv("CLOUDINARY_API_SECRET", ""),
            "folder":     "blog_uploads"
        }
        # 둘 중 하나 사용: cfg["cloudinary"] 우선, 없으면 env_cloud
        cld_cfg = cfg.get("cloudinary") if cfg["cloudinary"].get("api_key") else env_cloud

    if cld_cfg and cld_cfg.get("cloud_name") and cld_cfg.get("api_key") and cld_cfg.get("api_secret"):
        html = replace_imgs_to_cloudinary(html, cld_cfg)

    # 광고/제휴
    ads = cfg["ads"].get("adsense") or {}
    wp_ads_code = ads.get("code") if ads.get("enabled") else None     # WP만 사용
    no_ads_code = None                                                 # Blogger/Tistory는 스크립트 금지
    html_ready = inject_ads_and_affiliates(
        html=html,
        adsense_code=ads.get("code") if ads.get("enabled") else None,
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
                    title,html_ready,
                    status=cfg["wordpress"]["default_status"],
                    slug=slug,
                    strip_scripts=True,  # REST 보낼 때만 <script> 제거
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
                cfg["blogger"]["blog_id"], title, html_ready,
                is_draft=not cfg["blogger"]["publish"]
            )
            print("Blogger OK:", post.get("url") or post.get("id"))

    # Tistory pack
    pack_path = build_tistory_pack(title, html_ready)
    print("Tistory pack:", pack_path)

    return {"category": category, "title": title, "slug": slug, "tistory_pack": pack_path}

def process_manual_file(path, cfg, coupang_links, amazon_links, dry):
    meta, html, slug, title, post_dir, category = simple_load(path)
    imgs = openverse_search(f"{title} {category}", size=cfg["images"]["count"], min_width=cfg["images"]["min_width"])
    html_auto = inject_online_images(html, imgs) if imgs else html

    ads = cfg["ads"].get("adsense") or {}
    # 3-1) WP용 본문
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
    # 3-2) Blogger/Tistory용 본문
    html_bt = inject_ads_and_affiliates(
        html=html,
        adsense_code=no_ads_code,  # ★중요: 스크립트 금지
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
                import traceback
                print("WP(REST) FAILED:", e)
                traceback.print_exc()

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
                import traceback
                print("Blogger FAILED:", e)
                traceback.print_exc()

    # Tistory pack (항상 실행; 위 블록과 같은 들여쓰기 레벨)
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
    title, body, img_query = generate_post(category, cfg["auto"])
    result = process_generated_post(category, title, body, img_query, cfg, coupang_links, amazon_links, dry_run=dry)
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
