# -*- coding: utf-8 -*-
import base64
import json
import requests

def publish(site_url: str,
            username: str,
            app_password: str,
            title: str,
            content_html: str,
            status: str = "publish"):
    """
    WordPress REST v2 /posts
    - 절대 전역 변수 'html'을 참조하지 않는다.
    - content_html 인자만 사용한다.
    """
    if not site_url:
        raise ValueError("site_url is empty")
    if not username or not app_password:
        raise ValueError("wordpress credentials missing")

    api = site_url.rstrip("/") + "/wp-json/wp/v2/posts"

    payload = {
        "title": title or "",
        "content": content_html or "",
        "status": status or "draft",
    }

    auth = base64.b64encode(f"{username}:{app_password}".encode("utf-8")).decode("ascii")
    headers = {
        "Authorization": f"Basic {auth}",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "auto_post_daily/wordpress_rest",
    }

    r = requests.post(api, headers=headers, data=json.dumps(payload), timeout=20)
    r.raise_for_status()
    return r.json()