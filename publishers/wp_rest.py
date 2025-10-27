# auto_post_daily/publishers/wp_rest.py
import requests

class WPPostError(Exception):
    pass

def publish(url: str, user: str, app_password: str, title: str, html: str, status: str = "publish") -> dict:
    api = f"{url.rstrip('/')}/wp-json/wp/v2/posts"
    auth = requests.auth.HTTPBasicAuth(user, app_password)
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json; charset=utf-8",
        "User-Agent": "AutoPoster/1.0 (+WP REST)",
    }
    payload = {"title": title, "status": status, "content": html}
    r = requests.post(api, json=payload, headers=headers, auth=auth, timeout=25)
    if r.status_code >= 400:
        raise WPPostError(f"{r.status_code} {r.text[:300]}")
    return r.json()
