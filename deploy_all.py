# -*- coding: utf-8 -*-
import os, sys, traceback
from bs4 import BeautifulSoup as BS

from utils.html_sanitize import strip_scripts, replace_adsense_with_shortcode, text_len
from utils.notifier import notify_success, notify_error
from publishers.wordpress_rest import publish as wp_publish, update_post as wp_update_post
from publishers.wordpress_xmlrpc import publish as wp_xmlrpc_publish
from publishers.blogger_v3 import publish as blogger_publish, update_post as blogger_update, absolutize_anchors

def _text_len(html: str) -> int:
    try:
        return len(BS(html or "", "html.parser").get_text(" ", strip=True))
    except Exception:
        return 0

def main():
    errors: list[str] = []
    logs: list[str] = []
    post = {}
    category = os.getenv("CATEGORY", "auto").strip()
    APPLY = str(os.getenv("APPLY", "false")).lower() == "true"
    wp_link = "-"
    blogger_link = "-"
    wp_len = 0
    blog_len = 0

    html_out_wp = ""
    html_out_blogger = ""
    wp_post_id = None

    try:
        logs.append(f"[RUN] APPLY={APPLY} CATEGORY={category}")

        if category == "auto":
            rot = [c.strip() for c in os.getenv("CRAWL_WHITELIST", "").split(",") if c.strip()]
            if rot:
                from datetime import datetime
                category = rot[datetime.now().weekday() % len(rot)]
                logs.append(f"[DBG] auto-rotated category => {category}")

        from content.generators import build_post
        post = build_post(category, {}) or {}
        if "html" not in post or not post["html"]:
            logs.append("[ERROR] build_post returned empty")
            raise RuntimeError("BUILD_RETURN_EMPTY")

        # Log structured data
        logs.append(f"[HERO] {post.get('hero_image_url', 'N/A')}")
        logs.append(f"[SUMMARY_EN_LEN] {len(post.get('summary_en', ''))}")
        logs.append(f"[SUMMARY_KR_LEN] {len(post.get('summary_kr', ''))}")
        logs.append(f"[SECTIONS_TOTAL_LEN] {post.get('sections_total_len', 0)}")

        html_raw = post["html"]
        html_out_wp = replace_adsense_with_shortcode(strip_scripts(html_raw))
        html_out_blogger = strip_scripts(html_raw)

        min_len = int(os.getenv("CRAWL_MIN_CHARS", 800))
        wp_len = text_len(html_out_wp)
        blog_len = text_len(html_out_blogger)
        logs.append(f"[LenGuard] wp={wp_len} / blogger={blog_len} (min={min_len})")

        if wp_len < min_len: errors.append(f"LEN_GUARD: wp_text_len={wp_len} < {min_len}")
        if blog_len < min_len: errors.append(f"LEN_GUARD: blogger_text_len={blog_len} < {min_len}")

        meta = post.get("meta") or {}
        if meta:
            logs.append(f"[META] HERO={meta.get('HERO')} ({meta.get('HERO_SRC')})")
            logs.append(f"[META] SUMMARY_EN_LEN={meta.get('SUMMARY_EN_LEN')} SUMMARY_KR_LEN={meta.get('SUMMARY_KR_LEN')}")
            logs.append(f"[META] SECTIONS_TOTAL_LEN={meta.get('SECTIONS_TOTAL_LEN')}")
            cs = meta.get("CARDS_STATS") or {}
            logs.append(f"[META] CARDS(product/article/source)={cs.get('product',0)}/{cs.get('article',0)}/{cs.get('source',0)}")

        if not APPLY:
            logs.append("[DBG] APPLY=false → publish skipped")
        else:
            # WordPress publish (default: publish)
            try:
                wp_site = os.getenv("WP_SITE_URL")
                wp_user = os.getenv("WP_USERNAME")
                wp_app  = os.getenv("WP_APP_PASSWORD")
                wp_xmlrpc = os.getenv("WP_XMLRPC_URL") or os.getenv("WP_XMLRPC_ENDPOINT")
                wp_pass = os.getenv("WP_PASSWORD")
                wp_status = os.getenv("WP_POST_STATUS", "publish").strip().lower()

                rest_success = False
                if wp_site and wp_user and wp_app:
                    try:
                        res_wp = wp_publish(
                            wp_site, wp_user, wp_app, post["title"],
                            html_out_wp, hero_image_url=post.get("hero_image_url")
                        )
                        wp_link = (res_wp or {}).get("link") or "-"
                        wp_post_id = (res_wp or {}).get("id")
                        logs.append(f"[WP] Posted via REST (status={wp_status}): {wp_link}")
                        rest_success = True
                        wp_len = _text_len(html_out_wp)

                        if wp_link and wp_post_id:
                            new_post = build_post(category, {"post_url": wp_link}) or {}
                            new_html_wp = replace_adsense_with_shortcode(strip_scripts(new_post.get("html") or html_out_wp))
                            try:
                                wp_update_post(wp_site, wp_user, wp_app, wp_post_id, post["title"], new_html_wp)
                                logs.append(f"[WP] Updated post with absolute anchors: {wp_link}")
                            except Exception as ue:
                                logs.append(f"[WP update error] {ue}")

                    except Exception as e:
                        logs.append(f"[WP REST API ERROR] {e}")
                        if "Not Acceptable" in str(e) or "406" in str(e) or "403" in str(e) or not rest_success:
                            logs.append("[WP] REST failed, falling back to XML-RPC (draft status may not be enforced)")
                            if wp_xmlrpc and wp_user and wp_pass:
                                try:
                                    res_rpc = wp_xmlrpc_publish(
                                        wp_xmlrpc, wp_user, wp_pass, post["title"], html_out_wp
                                    )
                                    wp_link = getattr(res_rpc, "link", "-")
                                    logs.append("[WP] Posted via XML-RPC (draft status may not be enforced)")
                                except Exception as ee:
                                    logs.append(f"[WP XML-RPC ERROR] {ee}")
                                    errors.append(f"WP XML-RPC: {ee}")
                            else:
                                errors.append("WP XML-RPC env missing (WP_XMLRPC_URL/WP_USERNAME/WP_PASSWORD)")
                        else:
                            errors.append(f"WP: {e}")

                else:
                    errors.append("WP env missing (WP_SITE_URL/WP_USERNAME/WP_APP_PASSWORD)")
            except Exception as e:
                logs.append(f"[WP global error] {e}")
                errors.append(f"WP: {e}")

            # Blogger publish (default: publish)
            try:
                blogger_client_id = os.getenv("BLOGGER_CLIENT_ID")
                blogger_client_secret = os.getenv("BLOGGER_CLIENT_SECRET")
                blogger_refresh_token = os.getenv("BLOGGER_REFRESH_TOKEN")
                blog_id = os.getenv("BLOGGER_BLOG_ID")
                blogger_publish_flag = (os.getenv("BLOGGER_PUBLISH", "true").lower() == "true")
                blogger_draft = os.getenv("BLOGGER_DRAFT", "false").lower() == "true"
                logs.append(f"[DBG] BLOGGER_REFRESH_TOKEN length: {len(blogger_refresh_token) if blogger_refresh_token else '0'}")

                if blog_id and blogger_publish_flag:
                    res_b = blogger_publish(
                        blog_id, post["title"], html_out_blogger,
                        labels=[category] if category else None
                    )
                    blog_post_id = (res_b or {}).get("id")
                    blog_url = (res_b or {}).get("url") or (res_b or {}).get("selfLink") or None
                    blog_len = _text_len(html_out_blogger)
                    blogger_link = blog_url or "-"
                    logs.append(f"[Blogger] Posted (draft={blogger_draft}): {blog_url} id:{blog_post_id}")

                    if not blog_url and blog_post_id:
                        from publishers.blogger_v3 import _service
                        svc = _service()
                        for i in range(3):
                            try:
                                got = svc.posts().get(blogId=blog_id, postId=blog_post_id, fetchImages=False).execute()
                                blog_url = (got or {}).get("url") or blog_url
                                if blog_url: break
                            except Exception: pass
                        blogger_link = blog_url or blogger_link
                        logs.append(f"[Blogger] Fetched URL after get(): {blog_url}")

                else:
                    if not blog_id: errors.append("Blogger: BLOGGER_BLOG_ID missing")
                    elif not blogger_publish_flag: errors.append("Blogger: BLOGGER_PUBLISH=false")
            except Exception as e:
                logs.append(f"[Blogger] ERROR {e}")
                errors.append(f"Blogger: {e}")

    except Exception:
        logs.append(f"TOPLEVEL:\n{traceback.format_exc()}")
        errors.append("TOPLEVEL:\n" + traceback.format_exc())

    finally:
        ok = (len(errors) == 0)
        header = "✅ AutoPoster Success" if ok else "❌ AutoPoster FAILED"
        lines = [
            header,
            f"Category: {category}",
            f"Title: {post.get('title','-')}",
            f"WP (status={os.getenv('WP_POST_STATUS','publish')}): {wp_link}",
            f"Blogger (draft={os.getenv('BLOGGER_DRAFT','false')}): {blogger_link}",
            f"[Len] WP={wp_len} / Blogger={blog_len}",
        ]
        if logs:
            lines.append("ConsoleLog:")
            lines += logs[-20:]
        if errors:
            lines.append("Errors:")
            lines += [f" - {e}" for e in errors]

        try:
            if ok:
                print("[Notify] ✅ AutoPoster Success (publish mode)")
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
