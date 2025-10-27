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
# ===== Helpers (상단에 추가) =====
import os

DEBUG = os.environ.get("DEBUG", "true").lower() == "true"

def dbg(*a):
    """디버그 출력: DEBUG=true 일 때만 찍음"""
    if DEBUG:
        print("[DBG]", *a)

def _text_len(html):
    """HTML의 실제 텍스트 길이(태그 제거 후)를 대략 계산"""
    try:
        from bs4 import BeautifulSoup as BS
        return len(BS(html or "", "html.parser").get_text(" ", strip=True))
    except Exception:
        return len(html or "")
# =================================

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
    import sys, traceback
    from datetime import datetime
    from content.generators import build_post
    try:
        from utils.category import resolve_category
    except Exception:
        resolve_category = None

    # ---- 입력 ----
    raw_category = os.environ.get("CATEGORY", "auto")
    category = resolve_category(raw_category) if resolve_category else (raw_category or "tech")
    APPLY = os.environ.get("APPLY", "false").lower() == "true"
    FINAL_GUARD_STRICT = os.environ.get("FINAL_GUARD_STRICT", "true").lower() == "true"

    # ---- 안전 초기화 (여기 중요) ----
    post = None          # dict
    html_out = None      # str
    wp_link = None
    blogger_link = None
    errors = []

    # ---- 출력 폴더/파일명 ----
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
            dbg("html_head", (html_out or "")[:180].replace("\n"," "))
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

    # ---- 최종 가드 (빈 글 업로드 차단) ----
    try:
        if FINAL_GUARD_STRICT and (not html_out or _text_len(html_out) < 200):
            errors.append("FINAL_GUARD: Empty or too short HTML — publish blocked")
            APPLY = False
            dbg("final_guard_block", {"html_len": len(html_out or "")})
    except Exception as e:
        errors.append(f"GUARD: {e}")

    # ---- 게시 (WP/Blogger) ----
    if APPLY and post and html_out:
        try:
            # TODO: 실제 퍼블리셔 호출 (content에 html_out 전달!)
            # wp_link = ...
            # blogger_link = ...
            pass
        except Exception as e:
            errors.append(f"PUBLISH: {e}")
    else:
        dbg("skip_publish_because", {"APPLY": APPLY, "post": bool(post), "html_out": bool(html_out)})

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

    # 알림 함수 호출부 (성공/실패 텔/메일)
    try:
        from utils.notifier import notify_start, notify_success, notify_failure
        # 시작 알림은 main() 맨 처음에 두고 싶으면 이동 가능
        if errors:
            notify_failure("❌ AutoPoster FAILED", "\n".join(summary))
        else:
            notify_success(summary)
    except Exception as e:
        print("[Notify] ERROR", e, file=sys.stderr)

    print("[DONE] AutoPoster complete")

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
