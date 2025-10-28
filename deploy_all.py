# auto_post_daily/deploy_all.py
# -*- coding: utf-8 -*-
import os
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
    
    post = build_post(category, cfg)
    html_raw = post["html"]
    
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

    # 각 채널별 파이프라인
    html_out_wp = replace_adsense_with_shortcode(strip_scripts(html_raw))
    html_out_blogger = strip_scripts(html_raw)
    
    # 최소 길이 가드(짧은 날 방지)
    min_len = int(os.environ.get("MIN_HTML_TEXT_LEN") or 800)
    if text_len(html_out_wp) < min_len:
        errors.append(f"LEN_GUARD: wp_text_len={text_len(html_out_wp)} < {min_len}")
    if text_len(html_out_blogger) < min_len:
        errors.append(f"LEN_GUARD: blogger_text_len={text_len(html_out_blogger)} < {min_len}")

    dbg("html_len", len(html_raw))
    dbg("guard_len", text_len(html_raw))
    # === 게시 (WP + Blogger) ===
    publish_ok = True if APPLY else False  # 최종 가드에서만 내려야 함

    # === WordPress 게시 ===
    from datetime import datetime, timezone
    wp_link = None
    try:
        wp_url  = os.environ.get("WP_SITE_URL")
        wp_user = os.environ.get("WP_USERNAME")
        wp_app  = os.environ.get("WP_APP_PASSWORD")
        wp_cat  = os.environ.get("WP_CATEGORY_ID")
        categories = [int(wp_cat)] if wp_cat and wp_cat.isdigit() else None

        if publish_ok and post and html_out_wp and wp_url and wp_user and wp_app:
            import requests
            from publishers.wp_media import upload_media_from_url

            api = f"{wp_url.rstrip('/')}/wp-json/wp/v2/posts"
            auth = requests.auth.HTTPBasicAuth(wp_user, wp_app)
            headers = {"Accept":"application/json","Content-Type":"application/json; charset=utf-8","User-Agent":"AutoPoster/1.0 (+WP REST)"}

            feat_id = None
            hero = (post.get("hero") or "").strip()
            if hero:
                feat_id = upload_media_from_url(wp_url, auth, hero)
            print("[DBG] wp_featured_media_id", feat_id)  # ← tail 로그에 반드시 보이게

            now_local = datetime.now(timezone.utc).astimezone()
            body = {
                "title": post["title"],
                "status": "publish",
                "content": html_out_wp,
                "date": now_local.isoformat(),
                "format": "standard",
            }
            if categories: body["categories"] = categories
            if feat_id: body["featured_media"] = int(feat_id)
            meta_desc = post.get("meta_desc")
            if meta_desc: body["excerpt"] = meta_desc[:300]

            r = requests.post(api, json=body, headers=headers, auth=auth, timeout=25)
            try:
                r.raise_for_status()
            except Exception:
                errors.append(f"WP POST {r.status_code}: {r.text[:400]}")  # ← 실패 원인 텔에도 찍힘
                print("[WP] ERROR", r.status_code, r.text[:500])
                raise
            j = r.json()
            wp_link = (j.get("link") or j.get("url") or "").strip() or None
            print("[WP] Posted:", wp_link or "(no link)")
            dbg("wp_post_id", j.get("id"))
        else:
            dbg("skip_wp", {"publish_ok": publish_ok, "has_wp_creds": bool(wp_url and wp_user and wp_app)})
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
    summary = []
    # --- 요약 준비 ---
    summary = [f"Category: {category}"]
    if post:
        summary.append(f"Title: {post.get('title','-')}")
    summary.append(f"WP: {wp_link or '-'}")
    summary.append(f"Blogger: {blogger_link or '-'}")
    if errors:
        summary.append("Errors:")
        for e in errors:
            summary.append(f" - {e}")

    # --- 성공/실패 판단 ---
    # 최소 기준: 게시 시도 결과 링크가 하나도 없거나(errors 존재) -> 실패
    publish_links = [x for x in [wp_link, blogger_link] if x]
    success = (len(publish_links) > 0) and (not errors)

    # --- 알림(한 번만) + 종료코드 일치 ---
    try:
        if success:
            notify_success(summary)
        else:
            notify_failure(summary)  # 실패면 tail 로그 포함됨
    except Exception as _nerr:
        print("[Notify] ERROR", _nerr)

    import sys
    sys.exit(0 if success else 1)
    
if __name__ == "__main__":
    main()
