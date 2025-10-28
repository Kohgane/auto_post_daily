# auto_post_daily/deploy_all.py
# -*- coding: utf-8 -*-
# deploy_all.py 상단에 없으면 추가
import os, sys, traceback
from utils.notifier import notify_success, notify_failure
from utils.html_sanitize import strip_scripts, replace_adsense_with_shortcode, text_len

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

# 상단
from utils.notifier import notify_success, notify_failure, notify_info, log_line
# 기존 dbg()가 있다면 내부에서 log_line도 호출하도록
def dbg(tag, obj=None):
    try:
        line = f"[DBG] {tag} {obj if obj is not None else ''}".strip()
        print(line)
        log_line(line)
    except Exception:
        pass

def _text_len(html):
    try:
        from bs4 import BeautifulSoup as BS
        return len(BS(html or "", "html.parser").get_text(" ", strip=True))
    except Exception:
        return len(html or "")

# =============================================
# -*- coding: utf-8 -*-
from content.generators import build_post  # ← 반드시 여기에 있어야 함

def main():
    errors = []
    post = None
    wp_link = None
    blogger_link = None

    try:
        # ① 기본 환경값 읽기
        category = (os.environ.get("CATEGORY") or "auto").strip()
        APPLY = str(os.environ.get("APPLY") or "false").lower() == "true"
        print(f"[RUN] APPLY={APPLY}  CATEGORY={category}")

        # ② 본문 생성
        post = build_post(category, {})
        if not post or "html" not in post:
            raise RuntimeError("BUILD_RETURN_EMPTY")

        html_raw = post["html"]
        if not isinstance(html_raw, str) or len(html_raw.strip()) == 0:
            raise RuntimeError("HTML_EMPTY")

        # ③ HTML 클린 파이프라인
        html_out_wp = replace_adsense_with_shortcode(strip_scripts(html_raw))
        html_out_blogger = strip_scripts(html_raw)

        # ④ 최소 길이 보장
        min_len = int(os.environ.get("MIN_HTML_TEXT_LEN") or 800)
        len_wp = text_len(html_out_wp)
        len_blogger = text_len(html_out_blogger)
        print(f"[DBG] len_wp={len_wp} len_blogger={len_blogger}")
        if len_wp < min_len:
            errors.append(f"LEN_GUARD: wp_text_len={len_wp} < {min_len}")
        if len_blogger < min_len:
            errors.append(f"LEN_GUARD: blogger_text_len={len_blogger} < {min_len}")

        # ⑤ 게시 (WP / Blogger)
        # WP
        try:
            from publishers.wp_rest import publish as wp_publish
            wp_url = os.environ.get("WP_SITE_URL")
            wp_user = os.environ.get("WP_USERNAME")
            wp_app = os.environ.get("WP_APP_PASSWORD")
            if APPLY and wp_url and wp_user and wp_app:
                res = wp_publish(wp_url, wp_user, wp_app, post["title"], html_out_wp, status="publish")
                wp_link = res.get("link")
                print("[WP] Posted:", wp_link)
            else:
                print("[WP] SKIPPED (APPLY=false or missing creds)")
        except Exception as e:
            errors.append(f"WP: {e}")
            print("[WP] ERROR", e, file=sys.stderr)

        # Blogger
        try:
            from publishers.blogger_v3 import publish as blogger_publish
            blog_id = os.environ.get("BLOGGER_BLOG_ID")
            if APPLY and blog_id:
                resb = blogger_publish(blog_id, post["title"], html_out_blogger, is_draft=False)
                blogger_link = resb.get("url")
                print("[Blogger] Posted:", blogger_link)
            else:
                print("[Blogger] SKIPPED (APPLY=false or missing BLOGGER_BLOG_ID)")
        except Exception as e:
            errors.append(f"Blogger: {e}")
            print("[Blogger] ERROR", e, file=sys.stderr)

    except Exception:
        errors.append("TOPLEVEL:\n" + traceback.format_exc())

    finally:
        # ⑥ 결과 요약
        summary = [
            f"Category: {(post or {}).get('category') or os.environ.get('CATEGORY') or 'auto'}",
            f"Title: {(post or {}).get('title') or '-'}",
            f"WP: {wp_link or '-'}",
            f"Blogger: {blogger_link or '-'}",
        ]
        if errors:
            summary.append("Errors:")
            for e in errors:
                summary.append(f" - {e}")

        # ⑦ 텔레그램/메일 알림 (성공/실패 구분)
        try:
            if errors:
                print("[Notify] ❌ AutoPoster FAILED")
                notify_failure(summary)
            else:
                print("[Notify] ✅ AutoPoster Success")
                notify_success(summary)
        except Exception as ne:
            print("[Notify] ERROR", ne, file=sys.stderr)

        # ⑧ 종료 코드: 깃허브와 텔레그램 상태 일치
        sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
