# -*- coding: utf-8 -*-
import os, sys, traceback

from utils.html_sanitize import strip_scripts, replace_adsense_with_shortcode, text_len
from bs4 import BeautifulSoup as BS
from utils.notifier import notify_success, notify_error

# ========== 안전한 게시 + 길이 보고 + 알림 (DROP-IN REPLACEMENT) ==========
def _text_len(h: str) -> int:
    try:
        return len(BS(h or "", "html.parser").get_text(" ", strip=True))
    except Exception:
        return 0

def main():
    errors = []
    post = None
    wp_link = None
    blogger_link = None
    wp_len = 0
    blog_len = 0

    try:
        # ← 여기서 import 해야, import 에러도 우리가 잡아서 실패 텔을 보냄
        from content.generators import build_post

        # ① 환경
        category = (os.environ.get("CATEGORY") or "auto").strip()
        APPLY = str(os.environ.get("APPLY") or "false").lower() == "true"
        print(f"[RUN] APPLY={APPLY}  CATEGORY={category}")
        
        if category == "auto":
            rot = (os.getenv("ROTATE_CATEGORIES") or "").split(",")
            rot = [c.strip() for c in rot if c.strip()]
            if rot:
                from datetime import datetime
                category = rot[datetime.now().weekday() % len(rot)]

        # ② 본문 생성
        post = build_post(category, {})
        if not post or "html" not in post:
            raise RuntimeError("BUILD_RETURN_EMPTY")

        html_raw = post["html"]
        if not isinstance(html_raw, str) or len(html_raw.strip()) == 0:
            raise RuntimeError("HTML_EMPTY")

        # ③ 채널별 정제
        html_out_wp = replace_adsense_with_shortcode(strip_scripts(html_raw))
        html_out_blogger = strip_scripts(html_raw)

        # ④ 최소 길이 가드
        min_len = int(os.environ.get("MIN_HTML_TEXT_LEN") or 800)
        len_wp = text_len(html_out_wp)
        len_blogger = text_len(html_out_blogger)
        print(f"[DBG] len_wp={len_wp} len_blogger={len_blogger}")
        if len_wp < min_len:
            errors.append(f"LEN_GUARD: wp_text_len={len_wp} < {min_len}")
        if len_blogger < min_len:
            errors.append(f"LEN_GUARD: blogger_text_len={len_blogger} < {min_len}")

        # 1) WordPress 게시
        try:
            res_wp = wp_publish(
                os.environ.get("WP_SITE_URL"),
                os.environ.get("WP_USERNAME"),
                os.environ.get("WP_APP_PASSWORD"),
                post["title"],
                html_out_wp,              # WP에 실제로 보낸 본문
                status="publish",
                category_id=os.environ.get("WP_CATEGORY_ID"),
           )
            wp_url = (res_wp or {}).get("link")
            print("[WP] Posted:", wp_url)
            wp_len = _text_len(html_out_wp)
        except Exception as e:
            print("[WP] ERROR", e)
            errors.append(f"WP: {e}")

        # 2) Blogger 게시
        try:
            if (os.environ.get("BLOGGER_BLOG_ID")
                and (os.environ.get("BLOGGER_PUBLISH","true").lower() == "true")):
                res_b = blogger_publish(
                    os.environ.get("BLOGGER_BLOG_ID"),
                    post["title"],
                    html_out_blogger,
                    is_draft=False,
                    labels=[category] if category else None
                )
                blog_url = (res_b or {}).get("url")
                print("[Blogger] Posted:", blog_url)
                blog_len = _text_len(html_out_blogger)
        except Exception as e:
            print("[Blogger] ERROR", e)
            errors.append(f"Blogger: {e}")

        # 3) 성공 알림(길이 숫자 '직접' 삽입해서 전송)
        lines = [
            f"{'✅' if not errors else '❌'} AutoPoster {'Success' if not errors else 'FAILED'}",
            f"Category: {category}",
            f"Title: {post.get('title','-')}",
            f"WP: {wp_url or '-'}",
            f"Blogger: {blog_url or '-'}",
            f"[Len] WP={wp_len} / Blogger={blog_len}",
        ]

        if errors:
            summary_lines.append("Errors:")
            for er in errors:
                summary_lines.append(f" - {er}")

        try:
            # utils.notifier 가 있다면 이걸로
            notify_telegram("\n".join(summary_lines))
            notify_email("AutoPoster Result", "\n".join(summary_lines))
        except Exception as e:
            print("[Notify] WARN", e)
        # ========== /안전한 게시 + 길이 보고 + 알림 ==========

    except Exception:
        
        # import 에러를 포함한 모든 예외를 회수
        errors.append("TOPLEVEL:\n" + traceback.format_exc())
        from bs4 import BeautifulSoup as BS

        def _text_len(html):
            return len(BS(html or "", "html.parser").get_text(" ", strip=True))

        # ... (WP 게시 성공 후)
        os.environ["LAST_WP_LEN"] = str(_text_len(html_out_wp))

        # ... (Blogger 게시 성공 후)
        os.environ["LAST_BLOGGER_LEN"] = str(_text_len(html_out_blogger))
        
        notify_success([f"Category: {category}",
                        f"Title: {post['title']}",
                        f"WP: {wp_url or '-'}",
                        f"Blogger: {blog_url or '-'}"])
    
    finally:
        # 결과 요약 + 단 한 번만 알림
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

        try:
            if errors:
                print("[Notify] ❌ AutoPoster FAILED")
                notify_error(summary)
            else:
                print("[Notify] ✅ AutoPoster Success")
                notify_success(summary)
        except Exception as ne:
            print("[Notify] ERROR", ne, file=sys.stderr)

        sys.exit(1 if errors else 0)

try:
    main()
except Exception:
    import traceback
    notify_error([f"TOPLEVEL:\n{traceback.format_exc()}"])
    raise
    
if __name__ == "__main__":
    main()