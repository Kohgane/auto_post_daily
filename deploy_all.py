# -*- coding: utf-8 -*-
import os, sys, traceback
from bs4 import BeautifulSoup as BS

# --- HTML utils (이미 너 레포에 있는 것 기준) ---
from utils.html_sanitize import strip_scripts, replace_adsense_with_shortcode, text_len

# --- Notifier ---
from utils.notifier import notify_success, notify_error

# --- Publishers (정확한 임포트 경로) ---
from publishers.wordpress_rest import publish as wp_publish
from publishers.blogger_v3 import publish as blogger_publish


# -------------------------------
# 공용 유틸(모듈 레벨에 1회 정의)
# -------------------------------
def _text_len(html: str) -> int:
    try:
        return len(BS(html or "", "html.parser").get_text(" ", strip=True))
    except Exception:
        return 0


def main():
    errors: list[str] = []

    # 미리 전역 요약용 변수 초기화(구조 오류 방지)
    post = {}
    category = (os.environ.get("CATEGORY") or "auto").strip()
    APPLY = str(os.environ.get("APPLY") or "false").lower() == "true"

    # 게시물 링크/길이도 선초기화
    wp_link = "-"
    blogger_link = "-"
    wp_len = 0
    blog_len = 0

    # 전송본도 선초기화(예외 시 finally에서 안전)
    html_out_wp = ""
    html_out_blogger = ""

    try:
        print(f"[RUN] APPLY={APPLY}  CATEGORY={category}")

        # --- 카테고리 auto 회전 (환경변수 ROTATE_CATEGORIES 지원) ---
        if category == "auto":
            rot = [c.strip() for c in (os.getenv("ROTATE_CATEGORIES") or "").split(",") if c.strip()]
            if rot:
                from datetime import datetime
                category = rot[datetime.now().weekday() % len(rot)]
                print(f"[DBG] auto-rotated category => {category}")

        # --- 본문 생성 ---
        from content.generators import build_post  # 여기서 import해서 에러도 캐치
        post = build_post(category, {}) or {}
        if "html" not in post or not post["html"]:
            raise RuntimeError("BUILD_RETURN_EMPTY")

        html_raw = post["html"]

        # --- 채널별 전처리 ---
        # WP: 스크립트 제거 + 애드센스 숏코드 치환
        html_out_wp = replace_adsense_with_shortcode(strip_scripts(html_raw))
        # Blogger: 스크립트 제거(필요 시 유지해도 됨. 지금은 안전하게 strip)
        html_out_blogger = strip_scripts(html_raw)

        # --- 최소 길이 가드(생성물 자체 검증) ---
        min_len = int(os.environ.get("MIN_HTML_TEXT_LEN") or 900)
        wp_len = text_len(html_out_wp)          # utils.text_len 사용
        blog_len = text_len(html_out_blogger)
        print(f"[LenGuard] wp={wp_len} / blogger={blog_len} (min={min_len})")
        if wp_len < min_len:
            errors.append(f"LEN_GUARD: wp_text_len={wp_len} < {min_len}")
        if blog_len < min_len:
            errors.append(f"LEN_GUARD: blogger_text_len={blog_len} < {min_len}")

        # --- APPLY=false면 생성만 하고 게시 스킵 ---
        if not APPLY:
            print("[DBG] APPLY=false → publish skipped")
        else:
            # -------------------
            # WordPress 게시
            # -------------------
            try:
                wp_site = os.environ.get("WP_SITE_URL")
                wp_user = os.environ.get("WP_USERNAME")
                wp_app  = os.environ.get("WP_APP_PASSWORD")
                if wp_site and wp_user and wp_app:
                    res_wp = wp_publish(
                        wp_site,
                        wp_user,
                        wp_app,
                        post["title"],
                        html_out_wp,
                        status="publish",
                        hero_image_url=post.get("hero_image_url")  # ★ 추가
                    )
                    wp_link = (res_wp or {}).get("link") or "-"
                    print("[WP] Posted:", wp_link)
                    # 전송본 기준 길이 확정(보고용)
                    wp_len = _text_len(html_out_wp)
                else:
                    errors.append("WP: missing credentials (WP_SITE_URL/USERNAME/APP_PASSWORD)")
            except Exception as e:
                print("[WP] ERROR", e)
                errors.append(f"WP: {e}")

            # -------------------
            # 2) Blogger 게시 (플래그/자격 체크)
            # -------------------
            try:
                blog_id = os.environ.get("BLOGGER_BLOG_ID")
                blogger_publish_flag = (os.environ.get("BLOGGER_PUBLISH","true").lower() == "true")

                if blog_id and blogger_publish_flag:
                    # 2-1) insert
                    res_b = blogger_publish(
                        blog_id,
                        post["title"],
                        html_out_blogger,
                        is_draft=False,
                        labels=[category] if category else None
                    )
                    blog_post_id = (res_b or {}).get("id")
                    blog_url = (res_b or {}).get("url") or (res_b or {}).get("selfLink") or None
                    blog_len = _text_len(html_out_blogger)
                    blogger_link = blog_url or "-"   # ★ blogger_link 갱신
                    print("[Blogger] Posted:", blog_url, " id:", blog_post_id)

                    # 2-2) URL 누락 시 get()으로 재조회 (최대 3회)
                    if not blog_url and blog_post_id:
                        from publishers.blogger_v3 import _service
                        svc = _service()
                        import time
                        for i in range(3):
                            try:
                                got = svc.posts().get(blogId=blog_id, postId=blog_post_id, fetchImages=False).execute()
                                blog_url = (got or {}).get("url") or blog_url
                                if blog_url:
                                    break
                            except Exception:
                                pass
                            time.sleep(1.2 * (i+1))
                        blogger_link = blog_url or blogger_link
                        print("[Blogger] Fetched URL after get():", blog_url)

                    # 2-3) 절대경로 치환 후 update(히어로 클릭 확정)
                    if blog_url and blog_post_id:
                        from publishers.blogger_v3 import update_post, absolutize_anchors
                        fixed_html = absolutize_anchors(html_out_blogger, blog_url)
                        up = update_post(blog_id, blog_post_id, fixed_html, labels=[category] if category else None)
                        blog_url = (up or {}).get("url") or blog_url
                        blogger_link = blog_url or blogger_link
                        print("[Blogger] Updated (anchors absolute):", blog_url)

                else:
                    if not blog_id:
                        errors.append("Blogger: BLOGGER_BLOG_ID missing")
                    elif not blogger_publish_flag:
                        errors.append("Blogger: BLOGGER_PUBLISH=false")
            except Exception as e:
                print("[Blogger] ERROR", e)
                errors.append(f"Blogger: {e}")
    except Exception:
        # 어떤 예외든 모두 회수해서 실패 알림에 포함
        errors.append("TOPLEVEL:\n" + traceback.format_exc())

    finally:
        # -------------------
        # 단 한 번만 결과 요약/알림
        # -------------------
        ok = (len(errors) == 0)
        header = "✅ AutoPoster Success" if ok else "❌ AutoPoster FAILED"

        lines = [
            header,
            f"Category: {category}",
            f"Title: {post.get('title','-')}",
            f"WP: {wp_link}",
            f"Blogger: {blogger_link}",
            f"[Len] WP={wp_len} / Blogger={blog_len}",
        ]
        if errors:
            lines.append("Errors:")
            lines += [f" - {e}" for e in errors]

        msg = "\n".join(lines)
        try:
            if ok:
                print("[Notify] ✅ AutoPoster Success")
                notify_success(lines)
            else:
                print("[Notify] ❌ AutoPoster FAILED")
                notify_error(lines)
        except Exception as ne:
            print("[Notify] ERROR", ne, file=sys.stderr)

        # CI 상태코드
        sys.exit(0 if ok else 1)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        notify_error([f"TOPLEVEL:\n{traceback.format_exc()}"])
        raise
