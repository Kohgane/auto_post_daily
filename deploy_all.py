# -*- coding: utf-8 -*-
import os, json, sys, pathlib, traceback
from datetime import datetime, timezone, timedelta

from content.generators import build_post
from utils.cloudinary_uploader import init_from_env
from publishers.wordpress_rest import publish as wp_publish
from publishers.blogger_v3 import publish as blogger_publish
from utils.rotator import pick_rotating_category
from utils.notifier import notify_telegram, notify_email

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
    APPLY = os.environ.get("APPLY","false").lower() == "true"
    BLOGGER_PUBLISH = os.environ.get("BLOGGER_PUBLISH","false").lower() == "true"
    arg_cat = (sys.argv[1] if len(sys.argv)>1 else "").lower()
    category = pick_rotating_category() if (not arg_cat or arg_cat == "auto") else arg_cat

    init_from_env()
    cfg = load_categories()
    cfg["map_query"] = os.environ.get("MAP_QUERY") or ""
    cfg["url_hint"] = os.environ.get("URL_HINT") or ""

    prod_json = os.environ.get("PRODUCTS")
    if prod_json:
        try: cfg["products"] = json.loads(prod_json)
        except Exception: cfg["products"] = []

    post = build_post(category, cfg)

    out_dir = BASE/"out"
    out_dir.mkdir(exist_ok=True, parents=True)
    html_path = out_dir/f"{get_today_slug()}-{post['slug']}.html"
    with open(html_path, "w", encoding='utf-8') as f:
        f.write(post["html"])

    print(f"[OK] Generated: {html_path}  (category={category})")

    if APPLY:
        # WordPress
        wp_url = os.environ.get("WP_SITE_URL")
        wp_user = os.environ.get("WP_USERNAME")
        wp_app = os.environ.get("WP_APP_PASSWORD")
        if wp_url and wp_user and wp_app:
            try:
                res = wp_publish(wp_url, wp_user, wp_app, post["title"], post["html"], status="publish")
                print("[WP] Posted:", res.get("link"))
            except Exception as e:
                print("[WP] ERROR", e, file=sys.stderr)

        # Blogger
        blog_id = os.environ.get("BLOGGER_BLOG_ID")
        if blog_id and BLOGGER_PUBLISH:
            try:
                res = blogger_publish(blog_id, post["title"], post["html"], is_draft=False)
                print("[Blogger] Posted:", res.get("url"))
            except Exception as e:
                print("[Blogger] ERROR", e, file=sys.stderr)

wp_link = None
blogger_link = None

# WordPress
try:
    res = wp_publish(wp_url, wp_user, wp_app, post["title"], post["html"], status="publish")
    wp_link = res.get("link")
    print("[WP] Posted:", wp_link)
except Exception as e:
    print("[WP] ERROR", e, file=sys.stderr)

# Blogger
try:
    res = blogger_publish(blog_id, post["title"], post["html"], is_draft=False)
    blogger_link = res.get("url")
    print("[Blogger] Posted:", blogger_link)
except Exception as e:
    # BLOGGER_OAUTH_MISSING 은 “건너뜀”으로 간주해 메시지로만 알림
    msg = str(e)
    if "BLOGGER_OAUTH_MISSING" in msg:
        print("[Blogger] SKIPPED: OAuth secrets missing")
    else:
        print("[Blogger] ERROR", e, file=sys.stderr)

# ---- 알림 보냄 (성공/실패 모두) ----
summary = [f"Category: {category}", f"Title: {post['title']}"]
summary.append(f"WP: {wp_link or 'ERROR'}")
summary.append(f"Blogger: {blogger_link or 'SKIPPED (OAuth missing)' if 'BLOGGER_REFRESH_TOKEN' not in os.environ else (blogger_link or 'ERROR')}")
body = "\n".join(summary)

notify_telegram("✅ AutoPoster Result\n" + body if wp_link or blogger_link else "❌ AutoPoster FAILED\n" + body)
notify_email(("AutoPoster OK" if (wp_link or blogger_link) else "AutoPoster FAILED"), body)

if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        sys.exit(1)
