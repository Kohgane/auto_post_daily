# -*- coding: utf-8 -*-
import os, glob, json
from utils import load_post, find_img_srcs
from cloudinary_uploader import upload_local_image
from wp_publisher_xmlrpc import publish_wordpress_xmlrpc
from blogger_publisher import publish_blogger
# ===== Inline Tistory helpers to avoid circular imports =====
import re
from datetime import datetime

NOTICE_HTML_DEFAULT = "<p>※ 본 글에는 제휴 링크가 포함되어 있습니다. 이 링크를 통해 구매 시, 작성자는 일정 수수료를 받을 수 있습니다.</p>"

def _gather_affiliate_snippets(category, affiliates_cfg, coupang_links, amazon_links):
    out = []
    providers = (affiliates_cfg or {}).get("providers", {})
    # Coupang
    if providers.get("coupang") and coupang_links:
        if category and category in coupang_links:
            out += coupang_links.get(category, [])
        out += coupang_links.get("common", [])
    # Amazon
    if providers.get("amazon") and amazon_links:
        if category and category in amazon_links:
            out += amazon_links.get(category, [])
        out += amazon_links.get("common", [])
    # dedup preserving order
    seen = set(); dedup = []
    for html in out:
        if html not in seen:
            seen.add(html); dedup.append(html)
    return dedup

def _insert_after_paragraph(html, snippet, after_n=2):
    try:
        parts = re.split(r'(</p>)', html, flags=re.I)
        if len(parts) < 2:
            return snippet + html
        idx = len(parts); close_count = 0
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
    notice_html=NOTICE_HTML_DEFAULT,
    category="",
    affiliates_cfg=None,
    coupang_links=None,
    amazon_links=None,
    adsense_insert_after=2,
    affiliates_insert_at="end"
):
    ex = set((affiliates_cfg or {}).get("exclude_categories", []))
    use_affiliates = (category not in ex)
    out = html
    # 1) AdSense
    if adsense_code:
        out = _insert_after_paragraph(out, adsense_code, after_n=adsense_insert_after)
    # 2) 고지문(맨 앞)
    if notice_html:
        out = (notice_html + "\n") + out
    # 3) 제휴 링크
    if use_affiliates:
        tail = _gather_affiliate_snippets(category, affiliates_cfg, coupang_links, amazon_links)
        if tail:
            block = "<hr/>\n" + "\n".join(tail)
            if isinstance(affiliates_insert_at, int):
                out = _insert_after_paragraph(out, block, after_n=max(1, affiliates_insert_at))
            else:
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
# ===== end inline helpers =====

#from tistory_publisher_semi import inject_ads_and_affiliates, build_tistory_pack

# --------- 런타임 설정 (Secrets/ENV에서 읽어 동작) ----------
def env_cfg():
    """
    ENV(또는 GitHub Secrets에서 env로 전달)로부터 런타임 설정 구성.
    config.yaml 없이도 동작하도록 기본값 제공.
    """
    return {
        "cloudinary": {
            "enabled": bool(os.getenv("CLOUDINARY_CLOUD_NAME")),
            "folder": "blog_uploads",
        },
        "ads": {
            "adsense": {
                "enabled": bool(os.getenv("ADSENSE_CLIENT")),
                "insert_after_paragraph": 2,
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
        },
        "affiliates": {
            "exclude_categories": ["music", "movies"],
            "providers": {"coupang": True, "amazon": True},
        },
        "wordpress": {
            "enabled": bool(os.getenv("WP_XMLRPC_URL")),
            "xmlrpc_url": os.getenv("WP_XMLRPC_URL", ""),
            "username": os.getenv("WP_USERNAME", ""),
            "app_password": os.getenv("WP_APP_PASSWORD", ""),
            "default_status": "publish",
        },
        "blogger": {
            "enabled": bool(os.getenv("BLOGGER_BLOG_ID")),
            "blog_id": os.getenv("BLOGGER_BLOG_ID", ""),
            "publish": False,  # True면 즉시 발행
        },
        "posts_dir": "posts",
    }

# --------- 유틸 ---------
def load_json_if_exists(path):
    if os.path.exists(path):
        try:
            return json.load(open(path, "r", encoding="utf-8"))
        except Exception as e:
            print(f"[WARN] JSON parse failed {path}: {e}")
    return {}

def replace_local_images_with_cloudinary(html, post_dir, cloud_folder="blog_uploads"):
    """
    본문 내 로컬 이미지(src가 http/https가 아닌 경우)를 Cloudinary에 업로드 후 URL로 치환
    """
    out = html
    for src in find_img_srcs(html):
        if src.startswith("http://") or src.startswith("https://"):
            continue
        local = os.path.normpath(os.path.join(post_dir, src))
        if os.path.exists(local):
            try:
                url = upload_local_image(local, folder=cloud_folder)
                out = out.replace(src, url)
            except Exception as e:
                print("[WARN] cloudinary upload failed:", e)
        else:
            print("[WARN] image not found:", local)
    return out

# 하위 호환을 위해 platform 인자를 받는 inject_ads 더미 제공 (현재는 adsense만 삽입)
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

def inject_ads(html: str, ads_cfg: dict, platform: str = None) -> str:
    """
    과거 코드 호환용. platform 인자는 무시. adsense만 삽입.
    """
    if not ads_cfg:
        return html
    adsense = (ads_cfg.get('adsense') or {})
    if not adsense.get('enabled'):
        return html
    code = (adsense.get('code') or '').strip()
    if not code:
        return html
    after_n = int(adsense.get('insert_after_paragraph', 2))
    return _insert_after_paragraph(html, code, after_n=after_n)

# --------- 메인 처리 ---------
def process_post(path, cfg, coupang_links, amazon_links, dry_run=True):
    # 기존 (깨짐)
    # meta, html, slug, title, post_dir, category = load_post(path)

# 교체 (5개/6개 모두 호환)
res = load_post(path)
if len(res) == 6:
    meta, html, slug, title, post_dir, category = res
else:
    meta, html, slug, title, post_dir = res
    category = meta.get('category') or meta.get('categories') or ''
    if isinstance(category, list):
        category = category[0] if category else ''

    # 이미지 치환
    if cfg["cloudinary"]["enabled"]:
        html = replace_local_images_with_cloudinary(html, post_dir, cfg["cloudinary"]["folder"])

    # 광고 + 제휴 삽입 (AdSense + 공지 + 쿠팡/아마존)
    adsense_code = cfg["ads"]["adsense"]["code"] if cfg["ads"]["adsense"]["enabled"] else None
    html_wad = inject_ads_and_affiliates(
        html=html,
        adsense_code=adsense_code,
        notice_html=cfg["coupang_notice"]["notice_html"],
        category=category,
        affiliates_cfg=cfg["affiliates"],
        coupang_links=coupang_links,
        amazon_links=amazon_links,
        adsense_insert_after=2,
        affiliates_insert_at="end"
    )

    # WordPress (XML-RPC)
    if cfg["wordpress"]["enabled"]:
        if dry_run:
            print("[DRYRUN] WP:", title)
        else:
            res = publish_wordpress_xmlrpc(
                cfg["wordpress"]["xmlrpc_url"],
                cfg["wordpress"]["username"],
                cfg["wordpress"]["app_password"],
                title, html_wad,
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
                title, html_wad,
                is_draft=not cfg["blogger"]["publish"]
            )
            print("Blogger OK:", post.get("url") or post.get("id"))

    # Tistory (반자동: 팩 파일 생성)
    pack_path = build_tistory_pack(title, html_wad)
    print("Tistory pack:", pack_path)

def main():
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    dry = not a.apply

    cfg = env_cfg()

    # 제휴 링크 JSON은 한 번만 로드해서 재사용
    coupang_links = load_json_if_exists("coupang_links.json")
    amazon_links  = load_json_if_exists("amazon_links.json")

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

    # 리포트 생성 + GitHub Actions 출력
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
