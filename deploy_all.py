# -*- coding: utf-8 -*-
import os, sys, json, pathlib, traceback
from datetime import datetime, timezone, timedelta

from content.generators import build_post
from utils.cloudinary_uploader import init_from_env
from publishers.wordpress_rest import publish as wp_publish
from publishers.blogger_v3 import publish as blogger_publish
from utils.rotator import pick_rotating_category
from utils.notifier import notify_telegram, notify_email  # 반드시 존재해야 함
from utils.notifier import notify_start, notify_success, notify_failure


BASE = pathlib.Path(__file__).parent

def load_categories():
    import yaml
    p = BASE/'config'/'categories.yml'
    with open(p, 'r', encoding='utf-8') as f:
        return {'categories': yaml.safe_load(f)}

def get_today_slug():
    kst = timezone(timedelta(hours=9))
    return datetime.now(kst).strftime("%Y-%m-%d")

def main():
    # ----------- 기본 env/플래그 -----------
    APPLY = os.environ.get("APPLY","false").lower() == "true"
    BLOGGER_PUBLISH = os.environ.get("BLOGGER_PUBLISH","false").lower() == "true"
    notify_start(os.environ.get("CATEGORY","auto"), os.environ.get("APPLY","false"))

    arg_cat = (sys.argv[1] if len(sys.argv)>1 else "").lower()
    category = pick_rotating_category() if (not arg_cat or arg_cat == "auto") else arg_cat

    # 미리 초기화(예외 나도 아래서 안전하게 참조)
    wp_url = os.environ.get("WP_SITE_URL") or ""
    wp_user = os.environ.get("WP_USERNAME") or ""
    wp_app  = os.environ.get("WP_APP_PASSWORD") or ""
    blog_id = os.environ.get("BLOGGER_BLOG_ID") or ""
    blogger_link = None
    wp_link = None
    errors = []

    try:
        # ----------- 생성 -----------
        init_from_env()
        cfg = load_categories()
        cfg["map_query"] = os.environ.get("MAP_QUERY") or ""
        cfg["url_hint"] = os.environ.get("URL_HINT") or ""

        prod_json = os.environ.get("PRODUCTS")
        if prod_json:
            try:
                cfg["products"] = json.loads(prod_json)
            except Exception:
                cfg["products"] = []

        post = build_post(category, cfg)

        out_dir = BASE/"out"
        out_dir.mkdir(exist_ok=True, parents=True)
        html_path = out_dir/f"{get_today_slug()}-{post['slug']}.html"
        with open(html_path, "w", encoding='utf-8') as f:
            f.write(post["html"])
        print(f"[OK] Generated: {html_path}  (category={category})")

        # ----------- 게시 -----------
        if APPLY:
            # WordPress
            if wp_url and wp_user and wp_app:
                try:
                    res = wp_publish(wp_url, wp_user, wp_app, post["title"], post["html"], status="publish")
                    wp_link = res.get("link")
                    print("[WP] Posted:", wp_link)
                except Exception as e:
                    errors.append(f"WP: {e}")
                    print("[WP] ERROR", e, file=sys.stderr)

            # Blogger
            if blog_id and BLOGGER_PUBLISH:
                try:
                    res = blogger_publish(blog_id, post["title"], post["html"], is_draft=False)
                    blogger_link = res.get("url")
                    print("[Blogger] Posted:", blogger_link)
                except Exception as e:
                    # OAuth 세팅 없으면 건너뜀
                    msg = str(e)
                    if "BLOGGER_OAUTH_MISSING" in msg or "Missing Blogger OAuth2" in msg:
                        print("[Blogger] SKIPPED: OAuth secrets missing")
                        errors.append("Blogger: OAuth secrets missing (CLIENT_ID/SECRET/REFRESH_TOKEN)")
                    else:
                        errors.append(f"Blogger: {msg}")
                        print("[Blogger] ERROR", e, file=sys.stderr)

    except Exception:
        import traceback
        notify_failure("Pipeline error", traceback.format_exc())
        traceback.print_exc()
        errors.append("TOPLEVEL: " + traceback.format_exc())
    notify_success([f"Category: {category}", f"Title: {post['title']}", f"WP: {wp_url or '-'}", f"Blogger: {blog_url or '-'}"])


    # ----------- 알림(성공/실패 모두) -----------
    summary_lines = [
        f"Category: {category}",
        f"Title: {post['title'] if 'post' in locals() else '(generation failed)'}",
        f"WP: {wp_link or ('SKIPPED' if not APPLY or not (wp_url and wp_user and wp_app) else 'ERROR')}",
        f"Blogger: {('SKIPPED' if (not APPLY or not blog_id or not BLOGGER_PUBLISH) else (blogger_link or ('SKIPPED (OAuth missing)' if 'BLOGGER_REFRESH_TOKEN' not in os.environ else 'ERROR')))}",
    ]
    if errors:
        summary_lines.append("Errors:")
        summary_lines += [" - " + e for e in errors]

    body = "\n".join(summary_lines)
    ok = bool(wp_link or blogger_link)

    try:
        notify_telegram(("✅ AutoPoster OK\n" if ok else "❌ AutoPoster FAILED\n") + body)
        notify_email(("AutoPoster OK" if ok else "AutoPoster FAILED"), body)
    except Exception as e:
        print("[Notify] ERROR", e, file=sys.stderr)

    # 실패면 종료 코드 비정상으로
    if errors and not ok:
        sys.exit(1)

if __name__ == "__main__":
    main()
