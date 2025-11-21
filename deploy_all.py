# -*- coding: utf-8 -*-
import os, sys, traceback
from bs4 import BeautifulSoup as BS
from utils.html_sanitize import strip_scripts, replace_adsense_with_shortcode, insert_adsense_between_sections, text_len
from utils.notifier import notify_success, notify_error
from publishers.wordpress_rest import publish as wp_publish
from publishers.wordpress_xmlrpc import publish as wp_xmlrpc_publish
from publishers.blogger_v3 import publish as blogger_publish

def _text_len(html):
    try:
        return len(BS(html or "", "html.parser").get_text(" ", strip=True))
    except Exception:
        return 0

def main():
    errors, logs = [], []
    wp_link, blogger_link = "-", "-"
    wp_len, blog_len = 0, 0
    category = os.getenv("CATEGORY","auto").strip()
    APPLY = os.getenv("APPLY","false").lower() == "true"

    try:
        logs.append(f"[RUN] APPLY={APPLY} CATEGORY={category}")
        if category == "auto":
            rot = [c.strip() for c in os.getenv("CRAWL_WHITELIST","").split(",") if c.strip()]
            if rot:
                from datetime import datetime
                category = rot[datetime.now().weekday() % len(rot)]
                logs.append(f"[DBG] auto-rotated category => {category}")

        from content.generators import build_post
        post = build_post(category, {}) or {}
        html_raw = post.get("html") or ""
        # Insert adsense between sections, then replace existing adsense tags
        html_with_ads = insert_adsense_between_sections(html_raw, interval=3)
        html_out_wp = replace_adsense_with_shortcode(strip_scripts(html_with_ads))
        html_out_blogger = strip_scripts(html_with_ads)

        min_len = int(os.getenv("CRAWL_MIN_CHARS","800"))
        wp_len = text_len(html_out_wp); blog_len = text_len(html_out_blogger)
        logs.append(f"[LenGuard] wp={wp_len} / blogger={blog_len} (min={min_len})")

        # Enrichment second pass if too short
        if wp_len < min_len or blog_len < min_len:
            logs.append(f"[ENRICH] pass1_len=wp:{wp_len} blog:{blog_len}")
            post2 = build_post(category, {}, enrich=True) or {}
            html2 = post2.get("html") or ""
            html2_with_ads = insert_adsense_between_sections(html2, interval=3)
            html2_wp = replace_adsense_with_shortcode(strip_scripts(html2_with_ads))
            html2_b = strip_scripts(html2_with_ads)
            wp2 = text_len(html2_wp); b2 = text_len(html2_b)
            logs.append(f"[ENRICH] pass2_len=wp:{wp2} blog:{b2}")
            if wp2 + b2 > wp_len + blog_len:
                post, html_out_wp, html_out_blogger = post2, html2_wp, html2_b
                wp_len, blog_len = wp2, b2

        # Meta logs
        meta = post.get("meta") or {}
        if meta:
            logs.append(f"[HERO] {meta.get('HERO')} ({meta.get('HERO_SRC')})")
            logs.append(f"[SUMMARY_EN_LEN] {meta.get('SUMMARY_EN_LEN')}")
            logs.append(f"[SUMMARY_KR_LEN] {meta.get('SUMMARY_KR_LEN')}")
            logs.append(f"[SECTIONS_TOTAL_LEN] {meta.get('SECTIONS_TOTAL_LEN')}")
            cs = meta.get("CARDS_STATS") or {}
            logs.append(f"[META] CARDS(product/article/source)={cs.get('product',0)}/{cs.get('article',0)}/{cs.get('source',0)}")

        if not APPLY:
            logs.append("[DBG] APPLY=false → publish skipped")
        else:
            # WordPress (REST → fallback XML-RPC)
            try:
                wp_site = os.getenv("WP_SITE_URL"); wp_user = os.getenv("WP_USERNAME")
                wp_app = os.getenv("WP_APP_PASSWORD"); wp_xmlrpc = os.getenv("WP_XMLRPC_URL") or os.getenv("WP_XMLRPC_ENDPOINT")
                wp_pass = os.getenv("WP_PASSWORD"); wp_status = os.getenv("WP_POST_STATUS","publish").strip().lower()
                if wp_site and wp_user and wp_app:
                    res_wp = wp_publish(wp_site, wp_user, wp_app, post.get("title","-"), html_out_wp, status=wp_status, hero_image_url=post.get("hero_image_url"))
                    wp_link = (res_wp or {}).get("link") or "-"
                    logs.append(f"[WP] Posted via REST (status={wp_status}): {wp_link}")
                elif wp_xmlrpc and wp_user and wp_pass:
                    res_rpc = wp_xmlrpc_publish(wp_xmlrpc, wp_user, wp_pass, post.get("title","-"), html_out_wp)
                    wp_link = getattr(res_rpc, "link", "-")
                    logs.append("[WP] Posted via XML-RPC")
                else:
                    errors.append("WP env missing")
            except Exception as e:
                logs.append(f"[WP ERROR] {e}"); errors.append(str(e))

            # Blogger
            try:
                blog_id = os.getenv("BLOGGER_BLOG_ID")
                blogger_publish_flag = os.getenv("BLOGGER_PUBLISH","true").lower()=="true"
                blogger_draft = os.getenv("BLOGGER_DRAFT","false").lower()=="true"
                logs.append(f"[DBG] BLOGGER_REFRESH_TOKEN length: {len(os.getenv('BLOGGER_REFRESH_TOKEN') or '')}")
                if blog_id and blogger_publish_flag:
                    res_b = blogger_publish(blog_id, post.get("title","-"), html_out_blogger, is_draft=blogger_draft, labels=[category] if category else None)
                    blogger_link = (res_b or {}).get("url") or (res_b or {}).get("selfLink") or "-"
                    logs.append(f"[Blogger] Posted (draft={blogger_draft}): {blogger_link}")
                else:
                    errors.append("Blogger disabled or BLOGGER_BLOG_ID missing")
            except Exception as e:
                logs.append(f"[Blogger ERROR] {e}"); errors.append(str(e))

    except Exception:
        logs.append(f"TOPLEVEL:\n{traceback.format_exc()}")
        errors.append("TOPLEVEL:\n" + traceback.format_exc())
    finally:
        ok = (len(errors) == 0)
        header = "✅ AutoPoster Success" if ok else "❌ AutoPoster FAILED"
        lines = [
            header,
            f"Category: {category}",
            f"Title: {post.get('title','-') if isinstance(post,dict) else '-'}",
            f"WP (status={os.getenv('WP_POST_STATUS','publish')}): {wp_link}",
            f"Blogger (draft={os.getenv('BLOGGER_DRAFT','false')}): {blogger_link}",
            f"[Len] WP={wp_len} / Blogger={blog_len}",
            "ConsoleLog:",
            *logs[-50:]
        ]
        if errors:
            lines.append("Errors:"); lines += [f" - {e}" for e in errors]
        try:
            notify_success(lines) if ok else notify_error(lines)
        except Exception as ne:
            print("[Notify] ERROR", ne, file=sys.stderr)
        sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
