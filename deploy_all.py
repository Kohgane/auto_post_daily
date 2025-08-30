# -*- coding: utf-8 -*-
"""
AUTO CONTENT + ONLINE IMAGES + MULTI-PUBLISH
- 매 실행: 주제 로테이션에 따라 글 자동 생성(900~1100 words 목표)
- Openverse(무키)로 이미지 3장 검색/삽입(대표 1 + 본문 2)
- AdSense/제휴 고지/쿠팡·아마존 링크 삽입(있을 때)
- WordPress(XML-RPC) / Blogger(API) 게시, Tistory 반자동 HTML 팩 생성
- 상태 파일(schedule_state.json)로 다음 실행 주제 기억
- posts/ 폴더가 비어 있어도 동작
필요 패키지: requests, python-frontmatter, markdown, python-wordpress-xmlrpc,
            google-api-python-client, google-auth, google-auth-oauthlib
"""

import os, json, glob, re, sys, random
from datetime import datetime
import requests
import markdown

# ========================= 설정(ENV 기반) =========================
def env_cfg():
    return {
        "posts_dir": os.getenv("POSTS_DIR", "posts"),

        # 자동 생성 설정
        "auto": {
            # 순환 주제(원하는 순서로 더/빼기 가능)
            "rotation": [
                "fashion", "travel", "self-improvement", "photography",
                "koreanbeauty", "coffee", "music", "movies"
            ],
            # 카테고리별 SEO 키워드 후보 (없으면 기본 템플릿 사용)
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
            # 카테고리별 서브주제 Bank (문단 아이디어 뽑기용)
            "subtopic_bank": {
                "fashion": ["Emerging Korean streetwear labels to watch","Indie upcycling labels and small-batch drops","From Dongmyo to Instagram drops: where trends start","Eco-minded small-batch streetwear","Where to discover new K-labels (Musinsa/29CM/Zigzag/Instagram)","How K-brands mix heritage with street culture","Affordable-but-hip indie startups to try first","Local pop-ups, showrooms, and limited capsules"],
                "travel": ["2-day city template", "how to pick a neighborhood", "packing for 4 seasons"],
                "self-improvement": ["30-minute daily routine", "reduce decision fatigue", "focus sprints"],
                "photography": ["shooting in low light", "framing with foreground", "post-process in 10 min"],
                "koreanbeauty": ["AM routine in 5 steps", "SPF myths", "hydration layering"],
                "coffee": ["V60 beginner recipe", "Korean cafés to note", "freshness & grind size"],
                "music": ["using playlists to learn", "mix flow", "finding deep cuts"],
                "movies": ["review template", "themes & motifs", "how to log films"]
            },
            # 영어 톤(친절·전문·초보자 대상)
            "tone": "friendly, expert, beginner-friendly, concise and practical",
            # 목표 길이
            "target_words": 1000
        },

        "ads": {
            "adsense": {
                "enabled": bool(os.getenv("ADSENSE_CLIENT")),
                "insert_after_paragraph": int(os.getenv("ADSENSE_INSERT_AFTER", "2")),
                "code": (
                    f'<ins class="adsbygoogle" style="display:block" '
                    f'data-ad-client="{os.getenv("ADSENSE_CLIENT","")}" '
                    f'data-ad-slot="{os.getenv("ADSENSE_SLOT","")}" '
                    f'data-ad-format="auto" data-full-width-responsive="true"></ins>'
                    f'<script>(adsbygoogle=window.adsbygoogle||[]).push({{}});</script>'
                ) if os.getenv("ADSENSE_CLIENT") else ""
            }
        },

        "coupang_notice": {
            "enabled": True,
            "notice_html": (
                "<p>※ 본 글에는 제휴 링크가 포함되어 있습니다. "
                "이 링크를 통해 구매 시, 작성자는 일정 수수료를 받을 수 있습니다.</p>"
            ),
            "common_links_enabled": True,
            "common_key": "common",
        },

        "affiliates": {
            "exclude_categories": ["music", "movies"],   # 음악/영화엔 제휴링크 제외
            "providers": {"coupang": True, "amazon": True},
        },

        # ====== WordPress(XML-RPC) ======
        "wordpress": {
            "enabled": bool(os.getenv("WP_XMLRPC_URL")),
            "xmlrpc_url": os.getenv("WP_XMLRPC_URL", ""),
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

        # ====== 자동 이미지 수집 ======
        "images": {
            "provider": "openverse",
            "count": 3,                  # 대표 1 + 본문 2
            "min_width": 1200,
            "query_from": "meta_title_category",
        }
    }


# ========================= 텍스트 유틸/생성기 =========================
def slugify(s: str) -> str:
    s = s.lower()
    s = re.sub(r'[^a-z0-9\-]+', '-', s)
    s = re.sub(r'-+', '-', s).strip('-')
    return s or 'post'

def _sentence(txt):
    txt = txt.strip()
    if not txt.endswith(('.', '!', '?')):
        txt += '.'
    return txt

def generate_post_text(category, cfg_auto):
    """
    간단한 규칙 기반(비LLM) 자동 글 생성기
    - 카테고리별 키워드/서브주제 뽑아 1000단어 전후의 실용형 글 생성
    - 헤더/소제목/리스트/요약 박스 포함
    """
    tone = cfg_auto["tone"]
    target = cfg_auto["target_words"]
    kw_pool = cfg_auto["keyword_bank"].get(category, [])
    sub_pool = cfg_auto["subtopic_bank"].get(category, [])

    # 타이틀/키워드/소주제 뽑기
    seed_kw = random.sample(kw_pool, k=min(3, len(kw_pool))) if kw_pool else []
    subs = random.sample(sub_pool, k=min(3, len(sub_pool))) if sub_pool else []

    # 제목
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

    # 인트로
    intro = (
        f"<p>This guide is written in a {tone}. If you’ve been meaning to start with "
        f"<b>{category}</b> but felt overwhelmed, use this as a simple checklist you can repeat.</p>"
    )

    # 핵심 섹션들
    sections = []
    for s in subs:
        sections.append(
            f"<h2>{s.title()}</h2>\n"
            f"<p>{_sentence('Why it matters for beginners')} {_sentence('What to do in 10 minutes')} "
            f"{_sentence('Common mistake and how to avoid it')}</p>\n"
            f"<ul>"
            f"<li>{_sentence('Start with the minimum viable step')}</li>"
            f"<li>{_sentence('Measure once, improve once')}</li>"
            f"<li>{_sentence('Leave a note for your next session')}</li>"
            f"</ul>"
        )

    # 빠른 체크리스트
    checklist = (
        "<h2>Quick Checklist</h2>\n"
        "<ul>"
        "<li>Set a 20–30 minute block</li>"
        "<li>Work through one subsection only</li>"
        "<li>Save progress and one tiny next step</li>"
        "</ul>"
    )

    # 키워드 박스
    if seed_kw:
        kw_html = "<p><em>SEO keywords:</em> " + ", ".join(seed_kw) + "</p>"
    else:
        kw_html = ""

    # 요약
    summary = (
        "<h2>Summary</h2>\n"
        "<p>Pick a small slice, repeat daily, and keep a written trail. "
        "Your beginner-friendly system grows by doing, not by planning.</p>"
    )

    # 본문 조립
    body = "\n".join([intro] + sections + [checklist, kw_html, summary])

    # 단어 길이를 넉넉히 만든다(간단한 확장)
    if len(re.findall(r'\w+', body)) < target:
        filler = []
        while len(re.findall(r'\w+', body + "".join(filler))) < target:
            filler.append(
                "<p>Tip: keep friction low—prepare tools the night before, "
                "use a repeatable setup, and stop while it still feels easy.</p>"
            )
        body += "\n" + "\n".join(filler[:5])  # 몇 개만 추가

    return title, body, seed_kw


# ========================= 이미지 (Openverse) =========================
def openverse_search(query: str, size=3, min_width=1200):
    url = "https://api.openverse.engineering/v1/images"
    params = {
        "q": query,
        "size": size * 2,
        "format": "json",
        "license_type": "all",
        "openverse_api": "true",
    }
    try:
        r = requests.get(url, params=params, timeout=20)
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
                "width": w,
                "height": item.get("height") or 0,
            })
            if len(out) >= size:
                break
        return out
    except Exception as e:
        print("[WARN] Openverse search failed:", e)
        return []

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

def fig_from_image(img):
    cap_parts = []
    if img.get("creator"):
        cap_parts.append(f'© {img["creator"]}')
    if img.get("source"):
        cap_parts.append(f'<a href="{img["source"]}" target="_blank" rel="noopener">source</a>')
    cap = " · ".join(cap_parts)
    cap_html = f"<figcaption>{cap}</figcaption>" if cap else ""
    alt = (img.get("title") or "image").replace('"','&quot;')
    return f'<figure><img src="{img["url"]}" alt="{alt}"/>{cap_html}</figure>'

def inject_online_images(html: str, images: list):
    if not images:
        return html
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
        if category and category in coupang_links:
            out += coupang_links.get(category, [])
        out += coupang_links.get("common", [])
    if providers.get("amazon") and amazon_links:
        if category and category in amazon_links:
            out += amazon_links.get(category, [])
        out += amazon_links.get("common", [])
    seen = set(); dedup = []
    for h in out:
        if h not in seen:
            seen.add(h); dedup.append(h)
    return dedup

def inject_ads_and_affiliates(
    html,
    adsense_code=None,
    notice_html="",
    category="",
    affiliates_cfg=None,
    coupang_links=None,
    amazon_links=None,
    adsense_insert_after=2,
    affiliates_insert_at="end"
):
    out = html
    if adsense_code:
        out = _insert_after_paragraph(out, adsense_code, after_n=adsense_insert_after)
    if notice_html:
        out = (notice_html + "\n") + out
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
def publish_wordpress_xmlrpc(xmlrpc_url, username, app_password, title, content, status="publish", slug=None):
    from wordpress_xmlrpc import Client
    from wordpress_xmlrpc.methods.posts import NewPost
    from wordpress_xmlrpc import WordPressPost
    client = Client(xmlrpc_url, username, app_password)
    post = WordPressPost()
    post.title = title
    post.content = content
    post.post_status = status
    if slug:
        post.slug = slug
    post_id = client.call(NewPost(post))
    return {"id": post_id}

def publish_blogger(blog_id, title, content, is_draft=False):
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    import os, json
    # === 방어 코드 (4칸 indent) ===
    if not os.path.exists("token.json") or os.path.getsize("token.json") < 50:
        raise RuntimeError("token.json is missing or too small. Check GCP_TOKEN_JSON_B64 secret.")
    try:
        json.load(open("token.json","r",encoding="utf-8"))
    except Exception as e:
        raise RuntimeError(f"token.json JSON parse error: {e}")
    # ==============================
    creds = Credentials.from_authorized_user_file("token.json", scopes=['https://www.googleapis.com/auth/blogger'])
    service = build('blogger', 'v3', credentials=creds, cache_discovery=False)
    body = {'kind': 'blogger#post', 'title': title, 'content': content}
    return service.posts().insert(blogId=blog_id, body=body, isDraft=is_draft).execute()

def build_tistory_pack(title, html):
    os.makedirs("tistory_out", exist_ok=True)
    safe = re.sub(r'[^가-힣A-Za-z0-9_]+','_', title)
    fname = datetime.now().strftime("%Y%m%d_%H%M_") + safe + ".html"
    path = os.path.join("tistory_out", fname)
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    return path


# ========================= 상태/JSON 헬퍼 =========================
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
    # 이미지 쿼리 = 제목 + 카테고리 + 키워드
    img_query = f"{title} {category} " + " ".join(seed_kw or [])
    return title, body, img_query

def process_generated_post(category, title, body, img_query, cfg, coupang_links, amazon_links, dry_run=True):
    # 이미지
    want = max(1, cfg["images"]["count"])
    imgs = openverse_search(img_query, size=want, min_width=cfg["images"]["min_width"])
    html = inject_online_images(body, imgs) if imgs else body

    # 광고/제휴/공지
    ads = cfg["ads"].get("adsense") or {}
    adsense_code = ads.get("code") if ads.get("enabled") else None
    html_ready = inject_ads_and_affiliates(
        html=html,
        adsense_code=adsense_code,
        notice_html=cfg["coupang_notice"]["notice_html"],
        category=category,
        affiliates_cfg=cfg["affiliates"],
        coupang_links=coupang_links,
        amazon_links=amazon_links,
        adsense_insert_after=cfg["ads"]["adsense"]["insert_after_paragraph"],
        affiliates_insert_at="end",
    )

    slug = slugify(title)

    # 워드프레스
    if cfg["wordpress"]["enabled"]:
        if dry_run:
            print("[DRYRUN] WP:", title)
        else:
            res = publish_wordpress_xmlrpc(
                cfg["wordpress"]["xmlrpc_url"],
                cfg["wordpress"]["username"],
                cfg["wordpress"]["app_password"],
                title, html_ready,
                status=cfg["wordpress"]["default_status"],
                slug=slug
            )
            print("WP OK:", res)

    # 블로거
    if cfg["blogger"]["enabled"]:
        if dry_run:
            print("[DRYRUN] Blogger:", title)
        else:
            post = publish_blogger(
                cfg["blogger"]["blog_id"],
                title, html_ready,
                is_draft=not cfg["blogger"]["publish"]
            )
            print("Blogger OK:", post.get("url") or post.get("id"))

    # 티스토리(반자동 팩)
    pack_path = build_tistory_pack(title, html_ready)
    print("Tistory pack:", pack_path)
    return {"category": category, "title": title, "slug": slug, "tistory_pack": pack_path}


def main():
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    dry = not a.apply

    cfg = env_cfg()
    auto_cfg = cfg["auto"]

    # 제휴 JSON 1회 로드
    coupang_links = load_json_if_exists("coupang_links.json")
    amazon_links  = load_json_if_exists("amazon_links.json")

    # 1) posts/ 폴더에 파일이 있으면: 수동 글 먼저 처리(선택)
    posts_dir = cfg.get("posts_dir", "posts")
    patterns = [os.path.join(posts_dir, "**", "*.md"),
                os.path.join(posts_dir, "**", "*.markdown"),
                os.path.join(posts_dir, "**", "*.html")]
    files = []
    for pat in patterns:
        files.extend(glob.glob(pat, recursive=True))
    processed = []

    for path in files:
        # 수동 글 처리(이미지 온라인 치환은 안 함 → 수동 글엔 자체 이미지/링크가 있다고 가정)
        # 필요하면 여기도 Openverse 삽입 호출 가능
        print("Manual post found:", path)
        # 간단 로더 (frontmatter 없는 .html도 허용)
        fm, html, slug, title, post_dir, category = simple_load(path)
        # 이미지 자동 삽입
        imgs = openverse_search(f"{title} {category}", size=cfg["images"]["count"], min_width=cfg["images"]["min_width"])
        html_auto = inject_online_images(html, imgs) if imgs else html
        # 광고/제휴
        ads = cfg["ads"].get("adsense") or {}
        adsense_code = ads.get("code") if ads.get("enabled") else None
        html_ready = inject_ads_and_affiliates(
            html=html_auto,
            adsense_code=adsense_code,
            notice_html=cfg["coupang_notice"]["notice_html"],
            category=category or "",
            affiliates_cfg=cfg["affiliates"],
            coupang_links=coupang_links,
            amazon_links=amazon_links,
            adsense_insert_after=cfg["ads"]["adsense"]["insert_after_paragraph"],
            affiliates_insert_at="end",
        )
        # 게시
        slug = slugify(title)
        if cfg["wordpress"]["enabled"]:
            if dry:
                print("[DRYRUN] WP:", title)
            else:
                res = publish_wordpress_xmlrpc(
                    cfg["wordpress"]["xmlrpc_url"],
                    cfg["wordpress"]["username"],
                    cfg["wordpress"]["app_password"],
                    title, html_ready,
                    status=cfg["wordpress"]["default_status"],
                    slug=slug
                )
                print("WP OK:", res)
        if cfg["blogger"]["enabled"]:
            if dry:
                print("[DRYRUN] Blogger:", title)
            else:
                post = publish_blogger(cfg["blogger"]["blog_id"], title, html_ready, is_draft=not cfg["blogger"]["publish"])
                print("Blogger OK:", post.get("url") or post.get("id"))
        pack_path = build_tistory_pack(title, html_ready)
        print("Tistory pack:", pack_path)
        processed.append({"category": category, "title": title, "slug": slug, "tistory_pack": pack_path})

    # 2) 자동 글 생성 (매 실행 1개)
    category = pick_next_category(auto_cfg)
    title, body, img_query = generate_post(category, auto_cfg)
    result = process_generated_post(category, title, body, img_query, cfg, coupang_links, amazon_links, dry_run=dry)
    processed.append(result)

    # 리포트
    os.makedirs("out", exist_ok=True)
    report_path = "out/last_run_report.json"
    with open(report_path, "w", encoding="utf-8") as fp:
        fp.write(json.dumps({"ok": True, "generated": processed}, ensure_ascii=False))
    gh_output = os.environ.get("GITHUB_OUTPUT")
    if gh_output:
        with open(gh_output, "a", encoding="utf-8") as fp:
            fp.write(f"report={report_path}\n")
    print("REPORT_PATH:", report_path)

def simple_load(path):
    # frontmatter가 없어도 동작하는 간단 로더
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
        # 순수 HTML 파일일 경우
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            html = f.read()
        title = os.path.splitext(os.path.basename(path))[0]
        slug = slugify(title)
        return {}, html, slug, title, os.path.dirname(path) or '.', ''

if __name__ == "__main__":
    main()
