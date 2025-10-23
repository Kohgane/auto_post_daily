# publishers/wordpress_rest.py
import requests

def _sanitize_for_wp(html: str) -> str:
    """WP REST에는 content fragment만 보내야 안전.
       - <html>/<head>/<body> 제거
       - 모든 <script> 제거 (WAF 406 방지)
    """
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html or "", "html.parser")

    # body 안쪽만 추출 (없으면 전체 사용)
    body = soup.body
    frag = body.decode_contents() if body else str(soup)

    # 다시 파싱해서 script 제거
    soup2 = BeautifulSoup(frag, "html.parser")
    for s in soup2.find_all("script"):
        s.decompose()

    # head/doctype 등 남아 있으면 제거
    for tag in soup2.find_all(["html","head","body"]):
        tag.unwrap()

    return str(soup2)

def publish(site_url: str, username: str, app_password: str,
            title: str, content_html: str, status: str = "publish"):
    api = site_url.rstrip("/") + "/wp-json/wp/v2/posts"
    clean = _sanitize_for_wp(content_html)

    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "User-Agent": "AutoPoster/1.0 (+GitHub Actions)"
    }
    auth = (username, app_password)
    data = {"title": title, "content": clean, "status": status}

    r = requests.post(api, auth=auth, json=data, headers=headers, timeout=40)
    r.raise_for_status()
    return r.json()
