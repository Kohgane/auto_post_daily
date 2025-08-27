# deploy_all.py  —  통합본 v3 (WP/Tistory/Blogger + 광고 주입 + URL/광고체크 + 이메일 알림 + 리포트 저장)
# --- add this near the top of deploy_all.py ---
import os

def env_cfg():
    """
    ENV(또는 GitHub Secrets에서 env로 전달)로부터 런타임 설정을 구성합니다.
    config.yaml 없이도 동작하도록 기본값을 제공합니다.
    """
    return {
        "cloudinary": {
            "enabled": bool(os.getenv("CLOUDINARY_CLOUD_NAME")),
            "folder": "blog_uploads",
        },
        "ads": {
            "adsense": {
                "enabled": bool(os.getenv("ADSENSE_CLIENT")),
                "insert_after_paragraph": 2,
                "code": (
                    f'<ins class="adsbygoogle" style="display:block" '
                    f'data-ad-client="{os.getenv("ADSENSE_CLIENT","")}" '
                    f'data-ad-slot="{os.getenv("ADSENSE_SLOT","")}" '
                    f'data-ad-format="auto" data-full-width-responsive="true"></ins>'
                    f'<script>(adsbygoogle=window.adsbygoogle||[]).push({{}});</script>'
                ) if os.getenv("ADSENSE_CLIENT") else ""
            }
        },
        "coupang_notice": {
            "enabled": True,
            "notice_html": (
                "<p>※ 본 글에는 제휴 링크가 포함되어 있습니다. "
                "이 링크를 통해 구매 시, 작성자는 일정 수수료를 받을 수 있습니다.</p>"
            ),
        },
        "affiliates": {
            "exclude_categories": ["music", "movies"],
            "providers": {"coupang": True, "amazon": True},
        },
        "wordpress": {
            "enabled": bool(os.getenv("WP_XMLRPC_URL")),
            "xmlrpc_url": os.getenv("WP_XMLRPC_URL", ""),
            "username": os.getenv("WP_USERNAME", ""),
            "app_password": os.getenv("WP_APP_PASSWORD", ""),
            "default_status": "publish",
        },
        "blogger": {
            "enabled": bool(os.getenv("BLOGGER_BLOG_ID")),
            "blog_id": os.getenv("BLOGGER_BLOG_ID", ""),
            "publish": False,  # True면 즉시 발행
        },
        "posts_dir": "posts",
    }

import glob
import yaml
import argparse
import json
import random
import datetime
import requests
from typing import Dict, Any, List
import socket
from urllib.parse import urlparse
import requests

def preflight_xmlrpc(xmlrpc_url: str) -> None:
    """XML-RPC URL의 호스트가 DNS로 해석되는지, 엔드포인트가 응답하는지 빠르게 점검."""
    parsed = urlparse(xmlrpc_url)
    host = parsed.hostname
    if not host:
        raise ValueError(f"Invalid xmlrpc_url (no host): {xmlrpc_url!r}")

    # DNS 해석 확인
    try:
        socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)
    except Exception as e:
        raise OSError(f"DNS resolution failed for host {host!r}: {e}")

    # 가벼운 HEAD 요청 (차단될 수 있으므로 실패해도 치명적이진 않게)
    try:
        r = requests.head(xmlrpc_url, timeout=10, allow_redirects=True, headers={"User-Agent": "Mozilla/5.0"})
        print(f"XML-RPC HEAD {xmlrpc_url} -> {r.status_code}")
    except Exception as e:
        print(f"[WARN] HEAD request to XML-RPC failed (may be normal if blocked): {e}")

# 파일 상단 import 아래 쪽에 추가
from urllib.parse import urlparse

def normalize_xmlrpc_url(site_url: str | None, xmlrpc_url: str | None) -> str:
    """
    - 공백 제거
    - 스킴 없으면 https:// 붙임
    - xmlrpc_url가 비어있으면 site_url + /xmlrpc.php
    - 끝이 /xmlrpc.php 아니면 강제로 /xmlrpc.php 붙임
    """
    def _add_scheme(u: str) -> str:
        u = (u or "").strip().strip('"').strip("'")
        if not u:
            return u
        if not (u.startswith("http://") or u.startswith("https://")):
            u = "https://" + u
        return u

    xml = (xmlrpc_url or "").strip()
    site = (site_url or "").strip()

    if xml:
        xml = _add_scheme(xml)
        if xml.endswith("/"):
            xml = xml[:-1]
        if not xml.lower().endswith("/xmlrpc.php"):
            parsed = urlparse(xml)
            if not parsed.path.lower().endswith("/xmlrpc.php"):
                xml = xml.rstrip("/") + "/xmlrpc.php"
        return xml

    site = _add_scheme(site).rstrip("/")
    return site + "/xmlrpc.php"


    if xml:
        xml = _add_scheme(xml)
        # trailing slash 정리
        if xml.endswith("/"):
            xml = xml[:-1]
        # /xmlrpc.php로 끝나지 않으면 보정
        if not xml.lower().endswith("/xmlrpc.php"):
            # 혹시 이미 포함되어 있는데 쿼리 등이 붙은 케이스는 그대로 둠
            parsed = urlparse(xml)
            if parsed.path.lower().endswith("/xmlrpc.php"):
                return xml
            xml = xml.rstrip("/") + "/xmlrpc.php"
        return xml

    # xmlrpc_url 미지정 → site_url 기준 생성
    site = _add_scheme(site).rstrip("/")
    return site + "/xmlrpc.php"


from utils import load_post, find_img_srcs, inject_ads   # inject_ads는 기존 utils에 있던 함수 사용
from cloudinary_uploader import init_cloudinary, upload_local_image
from wp_publisher_xmlrpc import publish_wordpress_xmlrpc
from wp_publisher import publish_wordpress               # (REST 백업용; 기본은 xmlrpc)
from tistory_publisher_semi import build_tistory_pack, inject_ads_and_affiliates
from blogger_publisher import publish_blogger

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RUN_REPORT: List[Dict[str, Any]] = []  # 실행 결과 누적(이메일/아티팩트용)


# -------------------------------
# 공통 유틸
# -------------------------------
def _read_text_multi(path: str) -> str:
    for enc in ("utf-8-sig", "utf-8", "utf-16", "cp949", "latin-1"):
        try:
            with open(path, "r", encoding=enc) as f:
                return f.read()
        except Exception:
            continue
    with open(path, "rb") as f:
        return f.read().decode("latin-1", errors="ignore")


def load_config(path: str = "config.yaml") -> dict:
    with open(os.path.join(BASE_DIR, path), "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_json_file(file_name: str) -> dict:
    p = os.path.join(BASE_DIR, file_name)
    if not os.path.exists(p):
        return {}
    try:
        return json.loads(_read_text_multi(p))
    except Exception as e:
        print(f"[JSON 로드 오류] {file_name}: {e}")
        return {}


def replace_images_with_cloudinary(html: str, post_dir: str, cloud_cfg: dict) -> str:
    init_cloudinary(cloud_cfg)
    imgs = find_img_srcs(html)
    replaced = html
    for src in imgs:
        if src.startswith("http://") or src.startswith("https://"):
            continue
        local_path = os.path.normpath(os.path.join(post_dir, src))
        if not os.path.exists(local_path):
            print("[이미지 없음]", local_path)
            continue
        url = upload_local_image(local_path, folder=cloud_cfg.get("folder"))
        replaced = replaced.replace(src, url)
    return replaced


def detect_ads_and_affiliates(url: str) -> dict:
    """
    페이지 HTML에 코드가 '들어갔는지'만 간단 체크 (실제 렌더링은 JS/봇차단 때문에 100% 판별 불가)
    - AdSense: 'adsbygoogle' 또는 'data-ad-client'
    - Coupang: 'link.coupang.com'
    - Amazon:  'amzn.to' 또는 'amazon.'
    """
    out = {"adsense": False, "coupang": False, "amazon": False}
    if not url:
        return out
    try:
        r = requests.get(url, timeout=15, headers={"User-Agent": "Mozilla/5.0"})
        html = r.text.lower()
        if "adsbygoogle" in html or "data-ad-client" in html:
            out["adsense"] = True
        if "link.coupang.com" in html:
            out["coupang"] = True
        if "amzn.to" in html or "amazon." in html:
            out["amazon"] = True
    except Exception:
        pass
    return out
    # --- replace this whole function in deploy_all.py ---

import re

def _insert_after_paragraph(html: str, snippet: str, after_n: int = 2) -> str:
    """</p> 기준 N번째 단락 뒤에 snippet 삽입 (단락이 부족하면 뒤에 붙임)"""
    try:
        parts = re.split(r'(</p>)', html, flags=re.I)
        if len(parts) < 2:
            return snippet + html  # 단락 구조가 없으면 앞에 붙임
        idx = len(parts)
        close_count = 0
        for i, token in enumerate(parts):
            if token.lower() == '</p>':
                close_count += 1
                if close_count == max(1, int(after_n)):
                    idx = i + 1
                    break
        if close_count < max(1, int(after_n)):
            return html + snippet
        return "".join(parts[:idx] + [snippet] + parts[idx:])
    except Exception:
        return html + snippet

def inject_ads(html: str, ads_cfg: dict, platform: str = None) -> str:
    """
    ads_cfg 예시:
      ads:
        adsense:
          enabled: true
          insert_after_paragraph: 2
          code: "<ins ...>...</ins><script>...</script>"
    platform 인자는 하위 호환용(무시). wp / blogger 등 구분이 필요하면 여기서 분기 가능.
    """
    if not ads_cfg:
        return html

    adsense = (ads_cfg.get('adsense') or {})
    if not adsense.get('enabled'):
        return html

    code = (adsense.get('code') or '').strip()
    if not code:
        return html

    after_n = int(adsense.get('insert_after_paragraph', 2))
    return _insert_after_paragraph(html, code, after_n=after_n)



# -------------------------------
# 이메일 알림(SMTP) — config.yaml > notifications.email 사용
# -------------------------------
def send_email_if_enabled(cfg: dict, subject: str, body_html: str) -> None:
    email_cfg = ((cfg.get("notifications") or {}).get("email") or {})
    if not email_cfg.get("enabled"):
        return

    import smtplib
    from email.mime.text import MIMEText
    from email.utils import formataddr

    host = email_cfg.get("smtp_host")
    port = int(email_cfg.get("smtp_port", 587))
    use_tls = bool(email_cfg.get("use_tls", True))
    sender = email_cfg.get("from")
    username = email_cfg.get("username") or sender
    password = email_cfg.get("password")
    tos = email_cfg.get("to") or []
    if isinstance(tos, str):
        tos = [tos]

    msg = MIMEText(body_html, "html", "utf-8")
    msg["Subject"] = subject
    msg["From"] = formataddr(("Blog Auto Publisher", sender))
    msg["To"] = ", ".join(tos)

    if use_tls and port == 587:
        server = smtplib.SMTP(host, port, timeout=30)
        server.ehlo()
        server.starttls()
        server.login(username, password)
    elif port == 465:
        server = smtplib.SMTP_SSL(host, port, timeout=30)
        server.login(username, password)
    else:
        server = smtplib.SMTP(host, port, timeout=30)
        server.login(username, password)

    server.sendmail(sender, tos, msg.as_string())
    server.quit()


# -------------------------------
# 본문 후처리(광고/링크 삽입)
# -------------------------------
def append_links_by_category(html: str, category: str, links_dict: dict) -> str:
    if not links_dict:
        return html
    cat = (category or "").strip().lower()
    picks = links_dict.get(cat) or []
    if picks:
        html += "\n\n" + random.choice(picks)
    return html


def append_notice_and_common(html: str, cfg: dict, links_dict: dict) -> str:
    out = html
    notice = (cfg.get("coupang_notice") or {})
    if notice.get("enabled"):
        out += "\n\n" + (notice.get("notice_html") or "")
    if notice.get("common_links_enabled"):
        key = notice.get("common_key", "common")
        commons = (links_dict or {}).get(key, [])
        if commons:
            out += "\n\n" + random.choice(commons)
    return out


# -------------------------------
# 티스토리 반자동 팩(HTML) 생성
# -------------------------------
def write_tistory_pack(title: str, html_content: str) -> str:
    out_dir = os.path.join(BASE_DIR, "tistory_out")
    os.makedirs(out_dir, exist_ok=True)
    safe = (
        title.replace(" ", "_").replace("/", "_").replace("\\", "_").replace(":", "_")
    )
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    fname = f"{ts}_{safe}.html"
    out_path = os.path.join(out_dir, fname)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html_content)
    print("Tistory(반자동) 팩 생성:", out_path)
    return out_path


# -------------------------------
# 메인 처리
# -------------------------------
def process_post(path: str, cfg: dict, coupang_links: dict, amazon_links: dict, dry_run=True) -> None:
    # 원문/메타 로드
    meta, html, slug, title, post_dir = load_post(path)

    # 1) 클라우디너리 이미지 업로드/치환
    if (cfg.get("cloudinary") or {}).get("enabled"):
        html = replace_images_with_cloudinary(html, post_dir, cfg["cloudinary"])

    # 2) 광고 삽입 (플랫폼별)
    ads_cfg = cfg.get("ads", {}) or {}
    html_wp = inject_ads(html, ads_cfg, platform="wp")
    html_blog = inject_ads(html, ads_cfg, platform="blogger")
    html_tis = inject_ads(html, ads_cfg, platform="tistory")

    # 3) 제휴 링크 + 고지문
    category = (meta.get("category") or "").strip().lower()
    aff_cfg = cfg.get("affiliates", {}) or {}
    exclude = set(aff_cfg.get("exclude_categories", []))
    providers = aff_cfg.get("providers", {})
    use_cp = bool(providers.get("coupang", True))
    use_amz = bool(providers.get("amazon", True))
    skip_aff = category in exclude

    if not skip_aff:
        if use_cp:
            html_wp = append_links_by_category(html_wp, category, coupang_links)
            html_blog = append_links_by_category(html_blog, category, coupang_links)
            html_tis = append_links_by_category(html_tis, category, coupang_links)
        if use_amz:
            html_wp = append_links_by_category(html_wp, category, amazon_links)
            html_blog = append_links_by_category(html_blog, category, amazon_links)
            html_tis = append_links_by_category(html_tis, category, amazon_links)

    html_wp = append_notice_and_common(html_wp, cfg, coupang_links)
    html_blog = append_notice_and_common(html_blog, cfg, coupang_links)
    html_tis = append_notice_and_common(html_tis, cfg, coupang_links)
    html_wp = append_notice_and_common(html_wp, cfg, amazon_links)
    html_blog = append_notice_and_common(html_blog, cfg, amazon_links)
    html_tis = append_notice_and_common(html_tis, cfg, amazon_links)

    print("처리:", title)

    # ---------------------------
    # WordPress 업로드
    # ---------------------------
    if (cfg.get("wordpress") or {}).get("enabled"):
        if dry_run:
            print("[DRYRUN] WordPress 준비:", title)
        else:
            wp_cfg = cfg["wordpress"]
            method = (wp_cfg.get("method") or "xmlrpc").lower()
            status = wp_cfg.get("default_status", "publish")

            if method == "xmlrpc":
                xmlrpc_url = normalize_xmlrpc_url(
                    wp_cfg.get("site_url"),
                    wp_cfg.get("xmlrpc_url"),
                )
                print("DEBUG xmlrpc_url:", repr(xmlrpc_url))
                preflight_xmlrpc(xmlrpc_url)
                
                password = wp_cfg.get("password") or wp_cfg.get("app_password")  # ← 이 줄 추가
                res = publish_wordpress_xmlrpc(
                    xmlrpc_url=xmlrpc_url,
                    username=wp_cfg["username"],
                    app_password=wp_cfg["app_password"],
                    title=title,
                    content=html_wp,
                    status=status,
                    slug=slug,
                    tags=meta.get("tags"),
                    categories=[category] if category else None,
                )
                wp_url = res.get("url") or (wp_cfg["site_url"].rstrip("/") + f"/?p={res.get('post_id')}")
                print("WP 업로드 완료(XML-RPC):", res.get("post_id"), wp_url)
                checks = detect_ads_and_affiliates(wp_url)
                RUN_REPORT.append({"platform": "wordpress", "title": title, "url": wp_url, "checks": checks})

            elif method == "rest":
                res = publish_wordpress(
                    wp_cfg["site_url"], wp_cfg["username"], wp_cfg["app_password"],
                    title, html_wp, status=status, slug=slug
                )
                wp_url = res.get("link") or res.get("guid") or (wp_cfg["site_url"].rstrip("/") + f"/?p={res.get('id')}")
                print("WP 업로드 완료(REST):", wp_url)
                checks = detect_ads_and_affiliates(wp_url)
                RUN_REPORT.append({"platform": "wordpress", "title": title, "url": wp_url, "checks": checks})
            else:
                raise ValueError(f"Unsupported WordPress method: {method}")

    # ---------------------------
    # Tistory (semi 또는 API)
    # ---------------------------
    if (cfg.get("tistory") or {}).get("enabled"):
        tcfg = cfg["tistory"]
        mode = (tcfg.get("method") or "semi").lower()
        if mode == "semi" or not tcfg.get("access_token"):
            pack_path = write_tistory_pack(title, html_tis)
            RUN_REPORT.append({
                "platform": "tistory",
                "title": title,
                "url": None,
                "tistory_pack": pack_path,
                "checks": {"adsense": False, "coupang": False, "amazon": False},
            })
        else:
            if dry_run:
                print("[DRYRUN] Tistory 준비:", title)
            else:
                res = publish_tistory(
                    tcfg["access_token"], tcfg["blog_name"], title, html_tis,
                    visibility=tcfg.get("visibility", 3), category_id=tcfg.get("category_id", 0)
                )
                print("Tistory 업로드 완료:", res)

    # ---------------------------
    # Blogger
    # ---------------------------
    if (cfg.get("blogger") or {}).get("enabled"):
        if dry_run:
            print("[DRYRUN] Blogger 준비:", title)
        else:
            bcfg = cfg["blogger"]
            post = publish_blogger(
                blog_id=bcfg["blog_id"],
                title=title,
                content=html_blog,
                token_file=bcfg["token_file"],
                client_secrets_file=bcfg["client_secrets_file"],
                publish=bool(bcfg.get("publish", False)),
                labels=meta.get("tags"),
            )
            blog_url = post.get("url") or f"https://www.blogger.com/blog/posts/{bcfg['blog_id']}"
            print("Blogger 업로드 완료:", blog_url)
            checks = detect_ads_and_affiliates(blog_url)
            RUN_REPORT.append({"platform": "blogger", "title": title, "url": blog_url, "checks": checks})

def main() -> None:
    ap = argparse.ArgumentParser(description="Deploy posts to WP / Tistory / Blogger")
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    cfg = load_config(args.config)
    coupang_links = load_json_file("coupang_links.json")
    amazon_links = load_json_file("amazon_links.json")

    posts_dir = cfg.get("posts_dir", "posts")
    patterns = ["*.md", "*.markdown", "*.html"]
    files = []
    for pat in patterns:
        files.extend(glob.glob(os.path.join(posts_dir, pat)))
    if not files:
        print("posts/ 폴더에 글을 넣어주세요.")
        return

    dry = not args.apply
    for f in files:
        process_post(f, cfg, coupang_links, amazon_links, dry_run=dry)

    # 리포트 저장(액션/알림용)
    out_dir = os.path.join(BASE_DIR, "out")
    os.makedirs(out_dir, exist_ok=True)
    report_path = os.path.join(out_dir, "last_run_report.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(RUN_REPORT, f, ensure_ascii=False, indent=2)
    print("REPORT_PATH:", report_path)

    # 로컬 실행 시 이메일 알림(옵션)
    if ((cfg.get("notifications") or {}).get("email") or {}).get("enabled"):
        # 간단한 HTML 본문 구성
        lines = ["<h3>배포 결과</h3>", "<ol>"]
        for item in RUN_REPORT:
            p = item.get("platform")
            t = item.get("title")
            u = item.get("url")
            c = item.get("checks", {})
            if u:
                lines.append(f"<li><b>{p}</b> — {t}<br>URL: <a href='{u}'>{u}</a><br>AdSense:{'✅' if c.get('adsense') else '❌'} "
                             f"Coupang:{'✅' if c.get('coupang') else '❌'} Amazon:{'✅' if c.get('amazon') else '❌'}</li>")
            else:
                lines.append(f"<li><b>{p}</b> — {t} (Tistory 반자동 팩 생성)</li>")
        lines.append("</ol>")
        send_email_if_enabled(cfg, f"[BlogAuto] {'DRY-RUN' if dry else 'PUBLISHED'} - {len(RUN_REPORT)} item(s)", "\n".join(lines))
        # ... 기존 배포/드라이런 처리 로직 ...
    os.makedirs("out", exist_ok=True)
    with open("out/last_run_report.json", "w", encoding="utf-8") as f:
        f.write('{"ok": true, "msg": "dummy report for workflow"}')
    print("REPORT_PATH: out/last_run_report.json")

def main():
    import argparse, os, glob, json

    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    dry = not a.apply

    cfg = env_cfg()

    # ✅ 링크 JSON을 한 번만 로드해서 재사용
    def load_json_if_exists(path):
        try:
            return json.load(open(path, "r", encoding="utf-8")) if os.path.exists(path) else {}
        except Exception as e:
            print(f"[WARN] JSON parse failed {path}: {e}")
            return {}

    coupang_links = load_json_if_exists("coupang_links.json")
    amazon_links  = load_json_if_exists("amazon_links.json")

    posts_dir = cfg.get("posts_dir","posts")
    patterns = [
        os.path.join(posts_dir, "**", "*.md"),
        os.path.join(posts_dir, "**", "*.markdown"),
        os.path.join(posts_dir, "**", "*.html"),
    ]
    files=[]
    for pat in patterns:
        files.extend(glob.glob(pat, recursive=True))

    if not files:
        print("No posts found under", posts_dir)

    # ✅ 호출 시 링크 2개를 함께 전달
    for f in files:
        process_post(f, cfg, coupang_links, amazon_links, dry_run=dry)

    # (리포트 출력은 기존대로)
    os.makedirs("out", exist_ok=True)
    report_path = "out/last_run_report.json"
    with open(report_path, "w", encoding="utf-8") as fp:
        fp.write(json.dumps({"ok": True, "count_posts": len(files)}, ensure_ascii=False))
    gh_output = os.environ.get("GITHUB_OUTPUT")
    if gh_output:
        with open(gh_output, "a", encoding="utf-8") as fp:
            fp.write(f"report={report_path}\n")
    print("REPORT_PATH:", report_path)

if __name__ == "__main__":
    main()
