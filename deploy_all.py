# -*- coding: utf-8 -*-
import os, sys, traceback
from bs4 import BeautifulSoup as BS

# --- HTML utils ---
from utils.html_sanitize import strip_scripts, replace_adsense_with_shortcode, text_len

# --- Notifier ---
from utils.notifier import notify_success, notify_error

# --- Publishers ---
from publishers.wordpress_rest import publish as wp_publish, update_post as wp_update_post
from publishers.blogger_v3 import publish as blogger_publish, update_post, absolutize_anchors

def _text_len(html: str) -> int:
    try:
        return len(BS(html or "", "html.parser").get_text(" ", strip=True))
    except Exception:
        return 0

def main():
    errors: list[str] = []

    post = {}
    category = (os.environ.get("CATEGORY") or "auto").strip()
    APPLY = str(os.environ.get("APPLY") or "false").lower() == "true"

    wp_link = "-"
    blogger_link = "-"
    wp_len = 0
    blog_len = 0
    wp_post_id = None

    html_out_wp = ""
    html_out_blogger = ""

    try:
        print(f"[RUN] APPLY={APPLY}  CATEGORY={category}")

        # 카테고리 auto 회전
        if category == "auto":
            rot = [c.strip() for c in (os.getenv("ROTATE_CATEGORIES") or "").split(",") if c.strip()]
            if rot:
                from datetime import datetime
                category = rot[datetime.now().weekday() % len(rot)]
                print(f"[DBG] auto-rotated category => {category}")

        # 본문 생성 (초기 렌더, post_url 없음)
        from content.generators import build_post
        post = build_post(category, {}) or {}
        if "html" not in post or not post["html"]:
            raise RuntimeError("BUILD_RETURN_EMPTY")

        html_raw = post["html"]

        # 채널별 전처리
        html_out_wp = replace_adsense_with_shortcode(strip_scripts(html_raw))
        html_out_blogger = strip_scripts(html_raw)

        # 최소 길이 가드
        min_len = int(os.environ.get("MIN_HTML_TEXT_LEN") or 900)
        wp_len = text_len(html_out_wp)
        blog_len = text_len(html_out_blogger)
        print(f"[LenGuard] wp={wp_len} / blogger={blog_len} (min={min_len})")
        if wp_len < min_len:
            errors.append(f"LEN_GUARD: wp_text_len={wp_len} < {min_len}")
        if blog_len < min_len:
            errors.append(f"LEN_GUARD: blogger_text_len={blog_len} < {min_len}")

        if not APPLY:
            print("[DBG] APPLY=false → publish skipped")
        else:
            # --------- 워드프레스 자동화 ---------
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
                        hero_image_url=post.get("hero_image_url")
                    )
                    wp_link = (res_wp or {}).get("link") or "-"
                    wp_post_id = (res_wp or {}).get("id")
                    print("[WP] Posted:", wp_link)
                    wp_len = _text_len(html_out_wp)
                    # 재렌더링해서 post_url을 워드프레스 링크로 주입
                    if wp_link and wp_post_id:
                        new_post = build_post(category, {"post_url": wp_link}) or {}
                        new_html_wp = replace_adsense_with_shortcode(strip_scripts(new_post.get("html") or html_out_wp))
                        # 워드프레스의 update_post REST API가 available 해야 동작함!
                        try:
                            up_res = wp_update_post(
                                wp_site,
                                wp_user,
                                wp_app,
                                wp_post_id,
                                post["title"],
                                new_html_wp
                            )
                            print("[WP] Updated: ", (up_res or {}).get("link", wp_link))
                        except Exception as e:
                            print("[WP] update_post failed:", e)
                            errors.append(f"WP update_post: {e}")
                else:
                    errors.append("WP: missing credentials (WP_SITE_URL/USERNAME/APP_PASSWORD)")
            except Exception as e:
                print("[WP] ERROR", e)
                errors.append(f"WP: {e}")

            # --------- 블로거 자동화 ---------
            try:
                blog_id = os.environ.get("BLOGGER_BLOG_ID")
                blogger_publish_flag = (os.environ.get("BLOGGER_PUBLISH","true").lower() == "true")
                if blog_id and blogger_publish_flag:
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
                    blogger_link = blog_url or "-"
                    print("[Blogger] Posted:", blog_url, " id:", blog_post_id)

                    if not blog_url and blog_post_id:
                        from publishers.blogger_v3 import _service
                        svc = _service()
                        for i in range(3):
                            try:
                                got = svc.posts().get(blogId=blog_id, postId=blog_post_id, fetchImages=False).execute()
                                blog_url = (got or {}).get("url") or blog_url
                                if blog_url:
                                    break
                            except Exception:
                                pass
                        blogger_link = blog_url or blogger_link
                        print("[Blogger] Fetched URL after get():", blog_url)

                    # 재렌더+앵커 절대링크 적용된 본문을 update
                    if blog_url and blog_post_id:
                        try:
                            new_post = build_post(category, {"post_url": blog_url}) or {}
                            new_html_blogger = strip_scripts(new_post.get("html") or html_out_blogger)
                            fixed_html = absolutize_anchors(new_html_blogger, blog_url)
                            up = update_post(blog_id, blog_post_id, fixed_html, title=post["title"], labels=[category] if category else None)
                            blog_url = (up or {}).get("url") or blog_url
                            blogger_link = blog_url or blogger_link
                            print("[Blogger] Updated (anchors absolute):", blog_url)
                        except Exception as e:
                            print("[Blogger] Post-update ERROR", e)
                            errors.append(f"Blogger update: {e}")
                else:
                    if not blog_id:
                        errors.append("Blogger: BLOGGER_BLOG_ID missing")
                    elif not blogger_publish_flag:
                        errors.append("Blogger: BLOGGER_PUBLISH=false")
            except Exception as e:
                print("[Blogger] ERROR", e)
                errors.append(f"Blogger: {e}")

    except Exception:
        errors.append("TOPLEVEL:\n" + traceback.format_exc())
    finally:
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
        try:
            if ok:
                print("[Notify] ✅ AutoPoster Success")
                notify_success(lines)
            else:
                print("[Notify] ❌ AutoPoster FAILED")
                notify_error(lines)
        except Exception as ne:
            print("[Notify] ERROR", ne, file=sys.stderr)
        sys.exit(0 if ok else 1)

if __name__ == "__main__":
    try:
        main()
    except Exception:
        notify_error([f"TOPLEVEL:\n{traceback.format_exc()}"])
        raise
