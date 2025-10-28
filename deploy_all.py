# auto_post_daily/deploy_all.py
# -*- coding: utf-8 -*-
import os
# --- 가장 상단 import 구역에 추가/교체 ---
try:
    from publishers.blogger_v3 import publish as blogger_publish
    _BLOGGER_IMPORT_ERR = None
except Exception as _e:
    blogger_publish = None
    _BLOGGER_IMPORT_ERR = _e
# ===== Helpers (함수 밖: 정의만, 실행 X) =====
DEBUG = os.environ.get("DEBUG", "true").lower() == "true"
FINAL_GUARD_STRICT = os.environ.get("FINAL_GUARD_STRICT", "true").lower() == "true"

def dbg(*a):
    if DEBUG:
        print("[DBG]", *a)

def _text_len(html):
    try:
        from bs4 import BeautifulSoup as BS
        return len(BS(html or "", "html.parser").get_text(" ", strip=True))
    except Exception:
        return len(html or "")

# =============================================

def main():
    import sys, traceback
    from datetime import datetime
    # 외부 모듈 임포트는 main 안에서 (툴킷 불일치로 인한 import 에러가 상단에서 막히는 걸 방지)
    from content.generators import build_post
    try:
        from utils.category import resolve_category
    except Exception:
        resolve_category = None

    # ---- 입력/환경 ----
    raw_category = os.environ.get("CATEGORY", "auto")
    category = resolve_category(raw_category) if resolve_category else (raw_category or "tech")
    APPLY = os.environ.get("APPLY", "false").lower() == "true"

    # ---- 알림 (선택) ----
    try:
        from utils.notifier import notify_start
        notify_start(category, str(APPLY).lower())
    except Exception:
        pass

    # ---- 안전 초기화 (중요!) ----
    post = None          # dict
    html_out = None      # str
    wp_link = None
    blogger_link = None
    errors = []

    # ---- 출력 경로 ----
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    OUT_DIR = os.path.join(BASE_DIR, "out")
    os.makedirs(OUT_DIR, exist_ok=True)
    date_str = datetime.now().strftime("%Y-%m-%d")

    # ---- 빌드 ----
    try:
        cfg = {}
        post = build_post(category, cfg)
        dbg("post_built?", bool(post))
        if post:
            html_out = post.get("html")
            if not isinstance(html_out, str):
                html_out = str(html_out)
            dbg("title", post.get("title"))
            dbg("slug", post.get("slug"))
            dbg("html_len", len(html_out or ""))
            dbg("html_head", (html_out or "")[:180].replace("\n", " "))
    except Exception as e:
        errors.append(f"BUILD: {e}")
        print("[ERR] BUILD", e, file=sys.stderr)
        print(traceback.format_exc(), file=sys.stderr)
        post, html_out = None, None

    # ---- 저장 ----
    try:
        if post and html_out:
            slug = (post.get("slug") or "post").strip()
            out_path = os.path.join(OUT_DIR, f"{date_str}-{slug}.html")
            with open(out_path, "w", encoding="utf-8") as f:
                f.write(html_out)
            print("[OK] Generated:", out_path, f"(category={category})")
        else:
            errors.append("WRITE: No HTML output to save")
            dbg("skip_save_because", {"post": bool(post), "html_out": bool(html_out)})
    except Exception as e:
        errors.append(f"WRITE: {e}")

    # ---- 최종 가드 (저장 다음, 게시 이전) ----
    dbg("pre_guard_APPLY", APPLY)
    publish_ok = True if APPLY else False  # <- 원래 요청값 유지, 실제 게시 여부만 이 변수로 조절
    guard_len = _text_len(html_out) if html_out else 0
    dbg("guard_len", guard_len)

    if FINAL_GUARD_STRICT and guard_len < 200:
        errors.append("FINAL_GUARD: Empty or too short HTML — publish blocked")
        publish_ok = False
        dbg("final_guard_block", {"html_len": guard_len})
    dbg("pre_publish_state", {"publish_ok": publish_ok, "APPLY": APPLY, "post": bool(post), "html_out": bool(html_out)})

    from utils.html_sanitize import strip_scripts, replace_adsense_with_shortcode

    html_out_blogger = html_out  # Blogger는 스크립트 허용
    html_out_wp = replace_adsense_with_shortcode(strip_scripts(html_out))

    # === 게시 (WP + Blogger) ===
    publish_ok = True if APPLY else False  # 최종 가드에서만 내려야 함

    # === WordPress 게시 ===
    wp_link = None
    try:
        wp_url  = os.environ.get("WP_SITE_URL")
        wp_user = os.environ.get("WP_USERNAME")
        wp_app  = os.environ.get("WP_APP_PASSWORD")
        wp_cat  = os.environ.get("WP_CATEGORY_ID")  # 정수 ID 문자열
        categories = [int(wp_cat)] if wp_cat and wp_cat.isdigit() else None

        if publish_ok and post and html_out_wp and wp_url and wp_user and wp_app:
            from publishers.wp_rest import publish as wp_publish
            payload_html = html_out_wp
            # 카테고리/태그 확장
            # (REST payload 커스텀하려면 wp_rest.publish 내부 바꾸는 대신 여기서 수행)
            import requests
            api = f"{wp_url.rstrip('/')}/wp-json/wp/v2/posts"
            auth = requests.auth.HTTPBasicAuth(wp_user, wp_app)
            headers = {"Accept":"application/json","Content-Type":"application/json; charset=utf-8","User-Agent":"AutoPoster/1.0 (+WP REST)"}
            body = {"title": post["title"], "status": "publish", "content": payload_html}
            if categories: body["categories"] = categories
            r = requests.post(api, json=body, headers=headers, auth=auth, timeout=25)
            r.raise_for_status()
            j = r.json()
            wp_link = (j.get("link") or j.get("url") or "").strip() or None
            print("[WP] Posted:", wp_link or "(no link)")
        else:
            dbg("skip_wp", {"publish_ok": publish_ok, "has_creds": bool(wp_url and wp_user and wp_app)})
    except Exception as e:
        errors.append(f"WP: {e}")
        print("[WP] ERROR", e)

    # === Blogger 게시 (라벨 적용) ===
    blogger_link = None
    try:
        use_blogger = os.environ.get("BLOGGER_PUBLISH","true").lower()=="true"
        blog_id = os.environ.get("BLOGGER_BLOG_ID")

        if not blogger_publish:
            raise RuntimeError(f"Blogger import failed: {_BLOGGER_IMPORT_ERR!r}")

        if publish_ok and post and html_out_blogger and use_blogger and blog_id:
            labels = post.get("labels") if isinstance(post, dict) else None
            resb = blogger_publish(blog_id, post["title"], html_out_blogger, is_draft=False, labels=labels)
            blogger_link = (resb.get("url") or resb.get("selfLink") or "").strip() or None
            print("[Blogger] Posted:", blogger_link or "(no link)")
        else:
            dbg("skip_blogger", {"publish_ok": publish_ok, "use": use_blogger, "has_blog_id": bool(blog_id)})
    except Exception as e:
        errors.append(f"Blogger: {e}")
        print("[Blogger] ERROR", e)
        
    # blogger 게시 부분에서:
    labels = post.get("labels") if isinstance(post, dict) else None
    resb = blogger_publish(blog_id, post["title"], html_out_blogger, is_draft=False, labels=labels)
    
    # ---- 요약/알림 ----
    title_safe = (post or {}).get("title") or "(no title)"
    # --- 마지막 부분 요약/알림 처리 ---
    summary_lines = [
        f"Category: {category}",
    ]
    if post:
        summary_lines.append(f"Title: {post.get('title', '-')}")
    summary_lines.append(f"WP: {wp_link or 'ERROR' if any('WP:' in x for x in errors) else (wp_link or '-')}")
    summary_lines.append(f"Blogger: {blogger_link or 'ERROR' if any('Blogger:' in x for x in errors) else (blogger_link or '-')}")

    if errors:
        summary_lines.append("Errors:")
        for e in errors:
            summary_lines.append(f" - {e}")

    # 성공/실패 알림 모두 보장
    try:
        if errors:
            notify_failure("\n".join(summary_lines))
        else:
            notify_success(summary_lines)
    except Exception as _nerr:
        print("[Notify] ERROR", _nerr)

if __name__ == "__main__":
    main()
