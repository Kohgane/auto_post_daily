import requests
from requests.auth import HTTPBasicAuth

def publish_wordpress(site_url, username, app_password, title, content, status='draft', slug=None):
    api = f"{site_url.rstrip('/')}/wp-json/wp/v2/posts"
    data = {"title": title, "content": content, "status": status}
    if slug:
        data['slug'] = slug
    resp = requests.post(api, json=data, auth=HTTPBasicAuth(username, app_password), timeout=30)
    resp.raise_for_status()
    return resp.json()
