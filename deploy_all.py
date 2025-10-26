# -*- coding: utf-8 -*-
import os, sys, json, pathlib, traceback
from datetime import datetime, timezone, timedelta

from content.generators import build_post
from utils.cloudinary_uploader import init_from_env
from publishers.wordpress_rest import publish as wp_publish
from publishers.blogger_v3 import publish as blogger_publish
from utils.rotator import pick_rotating_category
from utils.notifier import notify_telegram, notify_email  # 반드시 존재해야 함
from utils.notifier import notify_start, notify_success, notify_failure, notify_telegram
from utils.category import resolve_category

DEBUG = os.environ.get("DEBUG", "true").lower() == "true"
def dbg(*a):
    if DEBUG: print("[DBG]", *a)
        
raw_category = os.environ.get("CATEGORY", "auto")
category = resolve_category(raw_category)

BASE = pathlib.Path(__file__).parent

wp_url: str | None = None
blog_url: str | None = None

def load_categories():
    import yaml
    p = BASE/'config'/'categories.yml'
    with open(p, 'r', encoding='utf-8') as f:
        return {'categories': yaml.safe_load(f)}

def get_today_slug():
    kst = timezone(timedelta(hours=9))
    return datetime.now(kst).strftime("%Y-%m-%d")

def main():
    import os, sys, traceback
    from datetime import datetime
    from utils.notifier import notify_start, notify_success, notify_failure, notify_telegram

    category = os.environ.get("CATEGORY", "auto")
    APPLY = str(os.environ.get("APPLY", "false")).lower() == "true"

    # --- 텔레그램 시작 알림 ---
    notify_start(category, str(APPLY).lower())

    # --- 안전 초기화 ---
    post = None
    wp_link = None
    blogger_link = None
    errors = []

    # --- 경로/출력 설정 ---
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    OUT_DIR = os.path.join(BASE_DIR, "out")
    os.makedirs(OUT_DIR, exist_ok=True)
    date_str = datetime.now().strftime("%Y-%m-%d")

    # --- 포스트 생성 ---
    try:
        cfg = {}  # 필요 시 카테고리별 오버라이드
        post = build_post(category, cfg)
    except Exception as e:
        tb = traceback.format_exc()
        errors.append(f"BUILD: {e}")
        notify_failure("❌ Build failed", tb)
        post = None

    # build 이후
    html_out = None
    if post:
        html_out = post.get("html")
        if not isinstance(html_out, str):
            html_out = str(html_out)

    # 저장
    if html_out:
        out_path = os.path.join(OUT_DIR, f"{date_str}-{(post.get('slug') or 'post')}.html")
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(html_out)

    # WP 게시
    if APPLY and html_out and wp_url and wp_user and wp_app:
        try:
            res = wp_publish(wp_url, wp_user, wp_app, post["title"], html_out, status="publish")
            wp_link = (res.get("link") or res.get("url") or "").strip() or None
        except Exception as e:
            errors.append(f"WP: {e}")

    # Blogger 게시
    if APPLY and html_out and BLOGGER_PUBLISH and blog_id and has_blogger_oauth:
        try:
            res = blogger_publish(blog_id, post["title"], html_out, is_draft=False)
            blogger_link = (res.get("url") or res.get("link") or "").strip() or None
        except Exception as e:
            errors.append(f"Blogger: {e}")

    # --- 포스트 저장 ---
    try:
        if post and isinstance(post.get("html"), (str, bytes)):
            slug = (post.get("slug") or "post").strip()
            html_out = post.get("html")
            if not isinstance(html_out, str):
                html_out = str(html_out)
            out_path = os.path.join(OUT_DIR, f"{date_str}-{slug}.html")
            with open(out_path, "w", encoding="utf-8") as f:
                f.write(html_out)
            print("[OK] Generated:", out_path, f" (category={category})")
        else:
            errors.append("Post build failed: No HTML output")
    except Exception as e:
        tb = traceback.format_exc()
        errors.append(f"WRITE: {e}")
        notify_failure("❌ Write failed", tb)

    # --- 게시 (WordPress/Blogger 등) ---
    if APPLY and post:
        try:
            # 실제 게시 로직은 여기 (wp_publish 등)
            pass
        except Exception as e:
            errors.append(f"PUBLISH: {e}")
            notify_failure("❌ Publish failed", traceback.format_exc())

    dbg("built?", bool(post))
    if post:
        dbg("title", post.get("title"))
        html_preview = post.get("html") or ""
        dbg("html_len", len(html_preview))

    # --- 요약 알림 (항상 전송) ---
    title_safe = (post or {}).get("title") or "(no title)"
    summary = [
        f"Category: {category}",
        f"Title: {title_safe}",
        f"WP: {wp_link or '-'}",
        f"Blogger: {blogger_link or '-'}",
    ]
    if errors:
        summary.append("Errors:")
        summary += [f" - {e}" for e in errors]

    try:
        if errors:
            notify_failure("❌ AutoPoster FAILED", "\n".join(summary))
        else:
            notify_success(summary)
    except Exception as e:
        print("[Notify] ERROR", e, file=sys.stderr)

    print("[DONE] AutoPoster complete")

    # ----------- 기본 env/플래그 -----------
    BLOGGER_PUBLISH = os.environ.get("BLOGGER_PUBLISH","false").lower() == "true"

    arg_cat = (sys.argv[1] if len(sys.argv)>1 else "").lower()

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

        try:
            post = build_post(category, cfg)
        except Exception as e:
            errors.append(f"BUILD: {e}")
            notify_failure("❌ Build failed", traceback.format_exc())
            post = None
        out_dir = BASE/"out"
        out_dir.mkdir(exist_ok=True, parents=True)
        html_path = out_dir/f"{get_today_slug()}-{post['slug']}.html"
        
        out_path = os.path.join(OUT_DIR, f"{date_str}-{post['slug']}.html")
        html_out = post.get("html")

        if not isinstance(html_out, str):
            html_out = str(html_out)

        with open(out_path, "w", encoding="utf-8") as f:
            f.write(html_out)
        print("[OK] Generated:", out_path, f" (category={category})")

        # ----------- 게시 -----------
        if not APPLY:
            print("[Publish] SKIP: APPLY=false")
        else:
            # ---------------- WordPress ----------------
            if wp_url and wp_user and wp_app:
                try:
                    res = wp_publish(
                        wp_url, wp_user, wp_app,
                        post["title"], post["html"],
                        status="publish"
                    )
                    # 응답 형식에 따라 link 또는 url 사용
                    wp_link = (res.get("link") or res.get("url") or "").strip() or None
                    print("[WP] Posted:", wp_link or "(no link)")
                except Exception as e:
                    err = f"WP: {e}"
                    errors.append(err)
                    print("[WP] ERROR", e, file=sys.stderr)
            else:
                print("[WP] SKIP: missing WP credentials (WP_SITE_URL/USER/APP_PASSWORD)")

            # ---------------- Blogger ----------------
            if BLOGGER_PUBLISH:
                # OAuth 세팅 확인 (너 레포의 사용 변수 기준)
                has_blogger_oauth = (
                    os.environ.get("BLOGGER_CLIENT_ID")
                    and os.environ.get("BLOGGER_CLIENT_SECRET")
                    and (
                        os.environ.get("BLOGGER_REFRESH_TOKEN")
                        or os.environ.get("GCP_TOKEN_JSON_B64")
                        or os.environ.get("GCP_CREDENTIALS_JSON_B64")
                    )
                )
                if blog_id and has_blogger_oauth:
                    try:
                        res = blogger_publish(
                            blog_id,
                            post["title"],
                            post["html"],
                            is_draft=False
                        )
                        blogger_link = (res.get("url") or res.get("link") or "").strip() or None
                        print("[Blogger] Posted:", blogger_link or "(no link)")
                    except Exception as e:
                        err = f"Blogger: {e}"
                        errors.append(err)
                        print("[Blogger] ERROR", e, file=sys.stderr)
                else:
                    # OAuth 없거나 blog_id 비었으면 건너뜀(에러로 치지 않음)
                    print("[Blogger] SKIP: OAuth secrets missing or BLOGGER_BLOG_ID empty")
            else:
                print("[Blogger] SKIP: BLOGGER_PUBLISH=false")

    except Exception:
        import traceback
        notify_failure("Pipeline error", traceback.format_exc())
        traceback.print_exc()
        errors.append("TOPLEVEL: " + traceback.format_exc())
    notify_success([f"Category: {category}", f"Title: {post['title']}", f"WP: {wp_url or '-'}", f"Blogger: {blog_url or '-'}"])

def _text_len(html):
    try:
        from bs4 import BeautifulSoup as BS
        return len(BS(html or "", "html.parser").get_text(" ", strip=True))
    except Exception:
        return len(html or "")

if not html_out or _text_len(html_out) < 200:
    errors.append("FINAL_GUARD: Empty or too short HTML")
    notify_failure("❌ Final guard tripped", "HTML length too short — post blocked")
    APPLY = False  # 게시 차단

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
