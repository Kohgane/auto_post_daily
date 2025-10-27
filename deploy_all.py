# auto_post_daily/deploy_all.py
# -*- coding: utf-8 -*-
import os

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
    publish_ok = APPLY  # <- 원래 요청값 유지, 실제 게시 여부만 이 변수로 조절
    guard_len = _text_len(html_out) if html_out else 0
    dbg("guard_len", guard_len)

    if FINAL_GUARD_STRICT and guard_len < 200:
        errors.append("FINAL_GUARD: Empty or too short HTML — publish blocked")
        publish_ok = False
        dbg("final_guard_block", {"html_len": guard_len})
    dbg("pre_publish_state", {"publish_ok": publish_ok, "APPLY": APPLY, "post": bool(post), "html_out": bool(html_out)})

    # ---- 게시 (WP/Blogger) ----
    if publish_ok and post and html_out:
        try:
            # 실제 퍼블리셔 호출은 여기서:
            # from publishers.wp import wp_publish
            # res = wp_publish(WP_SITE_URL, WP_USERNAME, WP_APP_PASSWORD, post["title"], html_out, status="publish")
            # wp_link = (res.get("link") or res.get("url") or "").strip() or None

            # from publishers.blogger import blogger_publish, get_access_token
            # access_token = get_access_token(...)
            # res2 = blogger_publish(BLOGGER_BLOG_ID, post["title"], html_out, access_token, is_draft=False)
            # blogger_link = (res2.get("url") or res2.get("link") or "").strip() or None
            pass
        except Exception as e:
            errors.append(f"PUBLISH: {e}")
    else:
        dbg("skip_publish_because", {"publish_ok": publish_ok, "APPLY": APPLY, "post": bool(post), "html_out": bool(html_out)})

    # ---- 요약/알림 ----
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
        from utils.notifier import notify_success, notify_failure
        if errors:
            notify_failure("❌ AutoPoster FAILED", "\n".join(summary))
        else:
            notify_success(summary)
    except Exception:
        pass

    print("[DONE] AutoPoster complete")

if __name__ == "__main__":
    main()
