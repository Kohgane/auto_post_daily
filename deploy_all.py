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
    from utils.category import resolve_category  # 없다면 주석 처리
    from utils.notifier import notify_start, notify_success, notify_failure, notify_telegram
    # build_post 임포트는 파일 상단이나 여기에서
    from content.generators import build_post

    # ----- 0) 입력/환경 -----
    raw_category = os.environ.get("CATEGORY", "auto")
    category = resolve_category(raw_category) if "resolve_category" in globals() or "resolve_category" in locals() else (raw_category or "tech")
    APPLY = str(os.environ.get("APPLY", "false")).lower() == "true"

    # ----- 1) 시작 알림 -----
    notify_start(category, str(APPLY).lower())

    # ----- 2) 공용 변수 안전 초기화 (여기가 중요) -----
    post = None               # 빌드 결과 dict
    html_out = None           # 최종 게시/저장에 사용할 HTML 문자열
    wp_link = None            # WP 최종 링크
    blogger_link = None       # Blogger 최종 링크
    errors = []               # 오류 모음

    # ----- 3) 경로/출력 폴더 -----
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    OUT_DIR = os.path.join(BASE_DIR, "out")
    os.makedirs(OUT_DIR, exist_ok=True)
    date_str = datetime.now().strftime("%Y-%m-%d")

    # ----- 4) 포스트 빌드 -----
    try:
        cfg = {}  # 필요 시 카테고리별 오버라이드
        post = build_post(category, cfg)
        # === build_post() 호출 직후 ===
        dbg("post_built?", bool(post))
        if post:
            dbg("title", post.get("title"))
            dbg("slug", post.get("slug"))
            # html_out 준비 (여기서 반드시 문자열로)
            html_out = post.get("html")
            if not isinstance(html_out, str):
                html_out = str(html_out)
            dbg("html_len", len(html_out or ""))
            dbg("html_head", (html_out or "")[:200].replace("\n", " "))
    except Exception as e:
        errors.append(f"BUILD: {e}")
        notify_failure("❌ Build failed", traceback.format_exc())
        post = None
        html_out = None  # 보수적으로 비움

    # ----- 5) 저장 (post/html_out 둘 다 있어야 진행) -----
    try:
        if post and html_out:
            slug = (post.get("slug") or "post").strip()
            out_path = os.path.join(OUT_DIR, f"{date_str}-{slug}.html")
            with open(out_path, "w", encoding="utf-8") as f:
                f.write(html_out)
            print("[OK] Generated:", out_path, f" (category={category})")
        else:
            errors.append("WRITE: No HTML output to save")
            dbg("skip_save_because", {"post": bool(post), "html_out": bool(html_out)})
    except Exception as e:
        errors.append(f"WRITE: {e}")
        notify_failure("❌ Write failed", traceback.format_exc())

    # ----- 6) 최종 가드 (빈 글 업로드 차단) -----
    try:
        if not html_out or _text_len(html_out) < 200:
            errors.append("FINAL_GUARD: Empty or too short HTML")
            notify_failure("❌ Final guard tripped", "HTML length too short — publish blocked")
            APPLY = False  # 게시 차단
            dbg("final_guard_block", {"html_len": len(html_out or "")})
    except Exception as e:
        errors.append(f"GUARD: {e}")

    # ----- 7) 게시 (WP/Blogger) -----
    if APPLY and post and html_out:
        try:
            # 여기에 실제 퍼블리셔 함수 호출 (예: wp_publish / blogger_publish)
            # from publishers.wp import wp_publish
            # res = wp_publish(wp_url, wp_user, wp_app, post["title"], html_out, status="publish")
            # wp_link = (res.get("link") or res.get("url") or "").strip() or None
            pass
        except Exception as e:
            errors.append(f"PUBLISH: {e}")
            notify_failure("❌ Publish failed", traceback.format_exc())
    else:
        dbg("skip_publish_because", {"APPLY": APPLY, "post": bool(post), "html_out": bool(html_out)})

    # ----- 8) 요약 알림 (항상 전송) -----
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
