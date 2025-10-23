# publishers/wordpress_rest.py
import os, requests, datetime
from bs4 import BeautifulSoup

def _sanitize_for_wp(html: str) -> str:
    """REST에는 fragment만: <script>, <html>/<head>/<body> 제거."""
    soup = BeautifulSoup(html or "", "html.parser")
    body = soup.body
    frag = body.decode_contents() if body else str(soup)
    soup2 = BeautifulSoup(frag, "html.parser")
    for s in soup2.find_all("script"):
        s.decompose()
    for tag in soup2.find_all(["html","head","body"]):
        tag.unwrap()
    return str(soup2)

def publish(site_url: str, username: str, app_password: str,
            title: str, content_html: str, status: str = "publish"):
    api = site_url.rstrip("/") + "/wp-json/wp/v2/posts"
    clean = _sanitize_for_wp(content_html)

    # 홈 노출 안정화: 미래시간 방지(UTC now), 카테고리, sticky(옵션)
    date_gmt = datetime.datetime.utcnow().isoformat() + "Z"
    cat_id = os.environ.get("WP_CATEGORY_ID")
    sticky = os.environ.get("WP_STICKY","false").lower() == "true"

    data = {
        "title": title,
        "content": clean,
        "status": status,          # publish
        "date_gmt": date_gmt,      # 미래예약 방지
    }
    if cat_id:
        try:
            data["categories"] = [int(cat_id)]
        except Exception:
            pass
    if sticky:
        data["sticky"] = True

    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "User-Agent": "AutoPoster/1.0 (+GitHub Actions)"
    }
    r = requests.post(api, auth=(username, app_password), json=data, headers=headers, timeout=45)
    r.raise_for_status()
    return r.json()
