import os, requests, base64

def publish(site_url:str, username:str, app_password:str, title:str, content_html:str, status="publish"):
    # WordPress REST API: /wp-json/wp/v2/posts
    api = site_url.rstrip("/") + "/wp-json/wp/v2/posts"
    auth = (username, app_password)
    data = {"title": title, "content": content_html, "status": status}
    r = requests.post(api, auth=auth, json=data, timeout=30)
    r.raise_for_status()
    return r.json()
