# -*- coding: utf-8 -*-
import os, glob, json, yaml
from utils import load_post, replace_local_images_with_cloudinary, insert_after_paragraph
from cloudinary_uploader import upload_local_image
from wp_publisher_xmlrpc import publish_wordpress_xmlrpc as publish_wordpress  # optional
from blogger_publisher import publish_blogger  # optional
from tistory_publisher_semi import publish_tistory

NOTICE_HTML_DEFAULT = "<p>※ 본 글에는 제휴 링크가 포함되어 있습니다. 이 링크를 통해 구매 시, 작성자는 일정 수수료를 받을 수 있습니다.</p>"

def read_yaml(path: str):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except FileNotFoundError:
        return {}
    except Exception:
        return {}

def gather_affiliate_snippets(category: str, affiliates_cfg: dict, coupang_links: dict, amazon_links: dict):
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
    # dedup while preserving order
    seen, dedup = set(), []
    for html in out:
        if html not in seen:
            seen.add(html); dedup.append(html)
    return dedup

def inject_adsense(html: str, adsense_cfg: dict) -> str:
    if not adsense_cfg:
        return html
    enabled = bool(adsense_cfg.get("enabled"))
    code = (adsense_cfg.get("code") or "").strip()
    if not code and enabled:
        # build from env if available
        client = os.getenv("ADSENSE_CLIENT", "")
        slot = os.getenv("ADSENSE_SLOT", "")
        if client and slot:
            code = (
                f'<ins class="adsbygoogle" style="display:block" '
                f'data-ad-client="{client}" data-ad-slot="{slot}" '
                f'data-ad-format="auto" data-full-width-responsive="true"></ins>'
                f'<script>(adsbygoogle=window.adsbygoogle||[]).push({{}});</script>'
            )
    if not (enabled and code):
        return html
    after_n = int(adsense_cfg.get("insert_after_paragraph", 2))
    return insert_after_paragraph(html, code, after_n=after_n)

def inject_notice_affiliates(html: str, category: str, cfg: dict, coupang_links: dict, amazon_links: dict) -> str:
    notice_html = (cfg.get("coupang_notice", {}) or {}).get("notice_html") or NOTICE_HTML_DEFAULT
    out = html
    if notice_html:
        out = notice_html + "\n" + out
    if (cfg.get("affiliates", {}) or {}).get("enabled"):
        blocks = gather_affiliate_snippets(category, cfg.get("affiliates", {}), coupang_links, amazon_links)
        if blocks:
            out = out + "\n" + "\n".join([f"<div class='affiliate-block'>{b}</div>" for b in blocks])
    return out

def process_post(path: str, cfg: dict, coupang_links: dict, amazon_links: dict, dry_run: bool = True) -> dict:
    meta, html, slug, title, post_dir, category = load_post(path)
    # Cloudinary replacement
    if (cfg.get("cloudinary") or {}).get("enabled"):
        html = replace_local_images_with_cloudinary(
            html, post_dir, upload_local_image, folder=(cfg["cloudinary"].get("folder") or None)
        )
    # Ads & affiliates for platforms that need inline ads
    html_wp = inject_adsense(html, (cfg.get("ads", {}) or {}).get("adsense", {}))
    html_wp = inject_notice_affiliates(html_wp, category, cfg, coupang_links, amazon_links)
    html_blogger = html_wp  # same treatment
    html_tistory = inject_notice_affiliates(html, category, cfg, coupang_links, amazon_links)  # no AdSense inline

    results = {"title": title, "slug": slug, "category": category, "links": {}}

    # Tistory (semi)
    if (cfg.get("tistory") or {}).get("enabled"):
        r = publish_tistory(None, cfg["tistory"].get("blog_name"), title, html_tistory)
        results["links"]["tistory_pack"] = r.get("tistory", {}).get("pack_path")

    # WordPress
    wp = cfg.get("wordpress") or {}
    if wp.get("enabled") and not dry_run:
        try:
            r = publish_wordpress(
                xmlrpc_url=wp["xmlrpc_url"],
                username=wp["username"],
                app_password=wp["app_password"],
                title=title,
                content=html_wp,
                status="draft" if meta.get("draft", True) else "publish",
                slug=slug,
                tags=meta.get("tags") or [],
                categories=[category] if category else []
            )
            results["links"]["wordpress"] = r.get("url") or None
        except Exception as e:
            results["links"]["wordpress_error"] = str(e)

    # Blogger
    bl = cfg.get("blogger") or {}
    if bl.get("enabled") and not dry_run:
        try:
            r = publish_blogger(
                blog_id=bl["blog_id"],
                client_secrets_file=bl["client_secrets_file"],
                token_file=bl["token_file"],
                title=title,
                content=html_blogger,
                labels=[category] if category else [],
                publish=bool(bl.get("publish", False))
            )
            results["links"]["blogger"] = r.get("url") or r.get("selfLink")
        except Exception as e:
            results["links"]["blogger_error"] = str(e)

    return results

def main():
    cfg = read_yaml("config.yaml")
    posts_dir = cfg.get("posts_dir", "posts")
    coupang_links = {}
    amazon_links = {}
    for pth, var in (("coupang_links.json", "coupang_links"), ("amazon_links.json", "amazon_links")):
        try:
            with open(pth, "r", encoding="utf-8") as f:
                locals()[var] = json.load(f)
        except Exception:
            locals()[var] = {}

    files = []
    for pat in ("*.md", "*.markdown", "*.html"):
        files += glob.glob(os.path.join(posts_dir, pat))
    files = sorted(files)

    dry_env = (os.getenv("APPLY", "false").lower() != "true")
    dry = dry_env

    results = []
    for f in files:
        res = process_post(f, cfg, coupang_links, amazon_links, dry_run=dry)
        results.append(res)

    # Report file
    os.makedirs("out", exist_ok=True)
    report_path = "out/last_run_report.json"
    with open(report_path, "w", encoding="utf-8") as fp:
        fp.write(json.dumps({"ok": True, "count_posts": len(files), "results": results}, ensure_ascii=False))

    gh_output = os.environ.get("GITHUB_OUTPUT")
    if gh_output:
        with open(gh_output, "a", encoding="utf-8") as fp:
            fp.write(f"report={report_path}\n")

    print("REPORT_PATH:", report_path)

if __name__ == "__main__":
    main()
