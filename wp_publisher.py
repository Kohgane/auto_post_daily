import requests
from requests.auth import HTTPBasicAuth
import logging
from urllib.parse import urlparse

def _is_wordpress_com(site_url: str) -> bool:
    host = urlparse(site_url).hostname or ""
    return host.endswith(".wordpress.com")

def publish_wordpress(site_url, username, app_password, title, content, status='publish', slug=None):
    """
    site_url: https://your-site.com (no trailing slash)
    username: 워드프레스 사용자명 (WordPress.com이면 WP.com 계정명)
    app_password: Application Password
    """
    # 기본: 자체 사이트 REST
    api = f"{site_url.rstrip('/')}/wp-json/wp/v2/posts"

    # 워드프레스닷컴 블로그면 public-api 사용
    if _is_wordpress_com(site_url):
        # WordPress.com REST: https://public-api.wordpress.com/wp/v2/sites/{site}/posts
        parsed = urlparse(site_url)
        site_host = parsed.hostname  # ex) kohganes.wordpress.com
        api = f"https://public-api.wordpress.com/wp/v2/sites/{site_host}/posts"

    data = {
        "title": title,
        "content": content,
        "status": status
    }
    if slug:
        data["slug"] = slug

    # Application Password로 Basic Auth
    auth = HTTPBasicAuth(username, app_password)

    resp = requests.post(api, json=data, auth=auth, timeout=30)
    if resp.status_code not in (200, 201):
        logging.error("WP publish failed: %s %s", resp.status_code, resp.text)
        raise requests.HTTPError(f"WP publish failed: {resp.status_code} {resp.text}", response=resp)
    return resp.json()
