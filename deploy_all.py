# -*- coding: utf-8 -*-
"""
온라인 이미지(키 불필요, Openverse API) 자동 검색 → 대표 1 + 본문 2 삽입
광고(AdSense), 제휴(쿠팡/아마존) 삽입
워드프레스(XML-RPC)/블로거(API) 게시 + 티스토리(반자동 HTML 팩) 생성
- config.yaml 없이도 ENV(Secrets)로 동작 (env_cfg)
- --dry-run / --apply 지원
보고서 out/last_run_report.json 작성 + REPORT_PATH 로그/GITHUB_OUTPUT 기록
"""

import os, json, glob, re, sys
from datetime import datetime

import requests
import frontmatter
import markdown

# ========================= 설정(ENV 기반) =========================
def env_cfg():
    """
    GitHub Secrets/ENV에서 읽어 런타임 설정 구성.
    넣으면 쓰고 없으면 비활성로 안전하게 동작.
    """
    return {
        "posts_dir": os.getenv("POSTS_DIR", "posts"),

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
            "exclude_categories": ["music", "movies"],   # 이 카테고리는 제휴 링크 제외
            "providers": {"coupang": True, "amazon": True},
        },

        # ====== WordPress(XML-RPC) ======
        "wordpress": {
            "enabled": bool(os.getenv("WP_XMLRPC_URL")),
            "xmlrpc_url": os.getenv("WP_XMLRPC_URL", ""),
            "username": os.getenv("WP_USERNAME", ""),
            "app_password": os.getenv("WP_APP_PASSWORD", ""),
            "default_status": os.getenv("WP_STATUS", "publish"),  # draft/publish
        },

        # ====== Blogger ======
        "blogger": {
            "enabled": bool(os.getenv("BLOGGER_BLOG_ID")),
            "blog_id": os.getenv("BLOGGER_BLOG_ID", ""),
            "publish": os.getenv("BLOGGER_PUBLISH", "false").lower() == "true",
            # credentials.json / token.json 은 워크플로 스텝에서 복원
            "client_secrets_file": "credentials.json",
            "token_file": "token.json",
        },

        # ====== 자동 이미지 수집 ======
        "images": {
            "provider": os.getenv("IMAGE_PROVIDER", "openverse"),  # 현재 openverse 고정
            "count": int(os.getenv("IMAGE_COUNT", "3")),           # 총 3개(대표 1 + 본문 2)
            "min_width": int(os.getenv("IMAGE_MIN_WIDTH", "1200")),
            "query_from": os.getenv("IMAGE_QUERY_FROM", "meta_title_category"),  # title/keywords/category 조합
        }
    }


# ========================= 파일/포스트 유틸 =========================
def slugify(s: str) -> str:
    s = s.lower()
    s = re.sub(r'[^a-z0-9\-]+', '-', s)
    s = re.sub(r'-+', '-', s).strip('-')
    return s or 'post'

def find_img_srcs(html: str):
    return re.findall(r'<img[^>]+src=["\']([^"\']+)["\']', html, flags=re.I)

def load_post(path):
    """
    반환 6개: (meta, html, slug, title, post_dir, category)
    - frontmatter의 title/slug/category 사용
    - .md/.markdown 은 markdown 렌더링
    """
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


# ========================= 온라인 이미지(Openverse) =========================
def openverse_search(query: str, size=3, min_width=1200):
    """
    Openverse 이미지 검색 (무키, CC 라이선스 이미지)
    https://api.openverse.engineering/v1/images?q=...
    반환: [{url, title, creator, source, thumbnail, width, height}, ...]
    """
    url = "https://api.openverse.engineering/v1/images"
    params = {
        "q": query,
        "size": size * 2,   # 여유 있게 받아 필터링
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

def build_image_query(meta, title, category, mode="meta_title_category"):
    """
    이미지 검색용 쿼리 문자열 구성
    - 프론트매터에 image_query 가 있으면 우선
    - 없으면 title + category + (meta.keywords) 조합
    """
    q = meta.get("image_query")
    if q:
        return q
    parts = []
    if title:
        parts.append(title)
    if category:
        parts.append(category)
    kws = meta.get("keywords") or meta.get("tags")
    if isinstance(kws, list):
        parts.extend(kws[:3])
    elif isinstance(kws, str):
        parts.append(kws)
    return " ".join([p for p in parts if p]).strip() or "blog post"

def inject_online_images(html: str, images: list):
    """
    images: [{url, title, creator, source}, ...]
    - 첫 번째: 대표 이미지(맨 앞에 figure)
    - 나머지: 본문 2곳에 분산 삽입 (2번째/4번째 문단 뒤)
    - 간단한 출처 표기(creator/source) 캡션
    """
    if not images:
        return html

    def fig(img):
        cap_parts = []
        if img.get("creator"):
            cap_parts.append(f'© {img["creator"]}')
        if img.get("source"):
            cap_parts.append(f'<a href="{img["source"]}" target="_blank" rel="noopener">source</a>')
        cap = " · ".join(cap_parts)
        cap_html = f"<figcaption>{cap}</figcaption>" if cap else ""
        alt = (img.get("title") or "image").replace('"','&quot;')
        return (
            f'<figure>'
            f'<img src="{img["url"]}" alt="{alt}"/>'
            f'{cap_html}'
            f'</figure>'
        )

    out = html
    # 대표 이미지: 맨 앞 삽입
    lead = fig(images[0])
    out = lead + "\n" + out

    # 본문 분산: 2/4번째 문단 뒤
    for i, idx in enumerate([2, 4], start=1):
        if i < len(images):
            out = _insert_after_paragraph(out, fig(images[i]), after_n=idx)

    return out


# ========================= 광고/제휴 삽입 =========================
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
    # 1) AdSense
    out = html
    if adsense_code:
        out = _insert_after_paragraph(out, adsense_code, after_n=adsense_insert_after)
    # 2) 고지문
    if notice_html:
        out = (notice_html + "\n") + out
    # 3) 제휴 링크
    ex = set((affiliates_cfg or {}).get("exclude_categories", []))
    use_aff = (category not in ex)
    if use_aff:
        tail = _gather_affiliate_snippets(category, affiliates_cfg, coupang_links, amazon_links)
        if tail:
            block = "<hr/>\n" + "\n".join(tail)
            if isinstance(affiliates_insert_at, int):
                out = _insert_after_paragraph(out, block, after_n=max(1, affiliates_insert_at))
            else:
                out = out + "\n" + block
    return out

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
    # dedup
    seen = set(); dedup = []
    for h in out:
        if h not in seen:
            seen.add(h); dedup.append(h)
    return dedup


# ========================= 퍼블리셔 (WP/블로거/티스토리팩) =========================
# --- WordPress XML-RPC ---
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

# --- Blogger API ---
def publish_blogger(blog_id, title, content, is_draft=False):
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    # token.json 은 워크플로에서 복원됨
    creds = Credentials.from_authorized_user_file("token.json", scopes=['https://www.googleapis.com/auth/blogger'])
    service = build('blogger', 'v3', credentials=creds, cache_discovery=False)
    body = {'kind': 'blogger#post', 'title': title, 'content': content}
    return service.posts().insert(blogId=blog_id, body=body, isDraft=is_draft).execute()

# --- Tistory 반자동 팩 ---
def build_tistory_pack(title, html):
    os.makedirs("tistory_out", exist_ok=True)
    safe = re.sub(r'[^가-힣A-Za-z0-9_]+','_', title)
    fname = datetime.now().strftime("%Y%m%d_%H%M_") + safe + ".html"
    path = os.path.join("tistory_out", fname)
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    return path


# ========================= JSON 로드(제휴 링크) =========================
def load_json_if_exists(path):
    if os.path.exists(path):
        try:
            return json.load(open(path, "r", encoding="utf-8"))
        except Exception as e:
            print(f"[WARN] JSON parse failed {path}: {e}")
    return {}


# ========================= 메인 파이프라인 =========================
def process_post(path, cfg, coupang_links, amazon_links, dry_run=True):
    # load post
    meta, html, slug, title, post_dir, category = load_post(path)
    print("Processing:", title)

    # 1) 온라인 이미지 자동 수집 → 본문 삽입
    img_query = build_image_query(meta, title, category, cfg["images"]["query_from"])
    want = max(1, cfg["images"]["count"])
    imgs = openverse_search(img_query, size=want, min_width=cfg["images"]["min_width"])
    html_with_imgs = inject_online_images(html, imgs) if imgs else html

    # 2) 광고/제휴 삽입
    ads = cfg["ads"].get("adsense") or {}
    adsense_code = ads.get("code") if ads.get("enabled") else None
    html_ready = inject_ads_and_affiliates(
        html=html_with_imgs,
        adsense_code=adsense_code,
        notice_html=cfg["coupang_notice"]["notice_html"],
        category=category,
        affiliates_cfg=cfg["affiliates"],
        coupang_links=coupang_links,
        amazon_links=amazon_links,
        adsense_insert_after=cfg["ads"]["adsense"]["insert_after_paragraph"],
        affiliates_insert_at="end",
    )

    # 3) 퍼블리싱
    # WordPress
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

    # Blogger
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

    # Tistory: 반자동 팩 생성
    pack_path = build_tistory_pack(title, html_ready)
    print("Tistory pack:", pack_path)


def main():
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    dry = not a.apply

    cfg = env_cfg()

    # 제휴 JSON 1회 로드
    coupang_links = load_json_if_exists("coupang_links.json")
    amazon_links  = load_json_if_exists("amazon_links.json")

    # 포스트 수집
    posts_dir = cfg.get("posts_dir", "posts")
    patterns = [
        os.path.join(posts_dir, "**", "*.md"),
        os.path.join(posts_dir, "**", "*.markdown"),
        os.path.join(posts_dir, "**", "*.html"),
    ]
    files = []
    for pat in patterns:
        files.extend(glob.glob(pat, recursive=True))

    if not files:
        print("No posts found under", posts_dir)

    for f in files:
        process_post(f, cfg, coupang_links, amazon_links, dry_run=dry)

    # 리포트 + GHA 출력
    os.makedirs("out", exist_ok=True)
    report_path = "out/last_run_report.json"
    with open(report_path, "w", encoding="utf-8") as fp:
        fp.write(json.dumps({"ok": True, "count_posts": len(files)}, ensure_ascii=False))

    gh_output = os.environ.get("GITHUB_OUTPUT")
    if gh_output:
        with open(gh_output, "a", encoding="utf-8") as fp:
            fp.write(f"report={report_path}\n")

    print("REPORT_PATH:", report_path)


if __name__ == "__main__":
    main()
