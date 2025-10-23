# publishers/wordpress_rest.py
import os, io, re, requests, datetime
from bs4 import BeautifulSoup

def _sanitize_for_wp(html: str) -> str:
    soup = BeautifulSoup(html or "", "html.parser")
    body = soup.body
    frag = body.decode_contents() if body else str(soup)
    soup2 = BeautifulSoup(frag, "html.parser")
    for s in soup2.find_all("script"):
        s.decompose()
    for tag in soup2.find_all(["html","head","body"]):
        tag.unwrap()
    return str(soup2)

def _first_image_src(html: str) -> str|None:
    s = BeautifulSoup(html or "", "html.parser")
    img = s.find("img")
    return img.get("src") if img else None

def _plain_excerpt(html: str, max_len: int = 220) -> str:
    s = BeautifulSoup(html or "", "html.parser")
    text = s.get_text(" ", strip=True)
    return (text[:max_len] + "…") if len(text) > max_len else text

def _upload_featured_image(site_url: str, auth: tuple[str,str], img_url: str):
    try:
        r = requests.get(img_url, timeout=25)
        r.raise_for_status()
        data = r.content
        filename = img_url.split("?")[0].split("/")[-1] or "image.jpg"
        if not re.search(r"\.(jpe?g|png|webp|gif)$", filename, re.I):
            filename += ".jpg"
        media_api = site_url.rstrip("/") + "/wp-json/wp/v2/media"
        headers = {"Content-Disposition": f'attachment; filename="{filename}"'}
        up = requests.post(media_api, auth=auth, data=data, headers=headers, timeout=40)
        up.raise_for_status()
        return up.json().get("id")
    except Exception:
        return None

def publish(site_url: str, username: str, app_password: str,
            title: str, content_html: str, status: str = "publish"):
    api = site_url.rstrip("/") + "/wp-json/wp/v2/posts"
    auth = (username, app_password)

    clean = _sanitize_for_wp(content_html)
    date_gmt = datetime.datetime.utcnow().isoformat() + "Z"
    cat_id = os.environ.get("WP_CATEGORY_ID")
    sticky = os.environ.get("WP_STICKY","false").lower() == "true"

    data = {
        "title": title,
        "content": clean,
        "status": status,
        "date_gmt": date_gmt,
        "excerpt": _plain_excerpt(clean),
    }
    if cat_id:
        try: data["categories"] = [int(cat_id)]
        except Exception: pass
    if sticky:
        data["sticky"] = True

    # 1) Try to upload first image as featured image
    first_img = _first_image_src(clean)
    if first_img:
        fid = _upload_featured_image(site_url, auth, first_img)
        if fid:
            data["featured_media"] = fid

    r = requests.post(api, auth=auth, json=data, timeout=45, headers={
        "Accept":"application/json","Content-Type":"application/json","User-Agent":"AutoPoster/1.0"
    })
    r.raise_for_status()
    return r.json()
