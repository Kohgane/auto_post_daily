# publishers/blogger_v3.py
import os
from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
import re

def absolutize_anchors(html: str, base_url: str) -> str:
    if not (html and base_url):
        return html or ""
    # href="#frag" → href="base_url#frag"
    html = re.sub(r'href="#([^"]+)"', lambda m: f'href="{base_url}#{m.group(1)}"', html)
    # 모든 <a>에 손커서 보장
    def _ensure_cursor(m):
        tag = m.group(0)
        if 'style="' in tag:
            return tag if "cursor:" in tag else tag.replace('style="', 'style="cursor:pointer; ')
        else:
            return tag.replace("<a ", '<a style="cursor:pointer;" ')
    html = re.sub(r"<a\s+[^>]*?>", _ensure_cursor, html)
    return html
    
def _creds_from_env():
    print("[DBG] BLOGGER_REFRESH_TOKEN (len):", len(os.environ.get("BLOGGER_REFRESH_TOKEN", "")))
    client_id = os.environ.get("BLOGGER_CLIENT_ID")
    client_secret = os.environ.get("BLOGGER_CLIENT_SECRET")
    refresh_token = os.environ.get("BLOGGER_REFRESH_TOKEN")
    if not (client_id and client_secret and refresh_token):
        return None
    creds = Credentials(
        None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
        scopes=["https://www.googleapis.com/auth/blogger"],
    )
    if not creds.valid or creds.expired:
        creds.refresh(Request())
    return creds

# ... 기존 코드 유지 ...
def publish(blog_id: str, title: str, content_html: str, is_draft: bool=False, labels=None):
    creds = _creds_from_env()
    if not creds:
        raise RuntimeError("BLOGGER_OAUTH_MISSING")
    service = build("blogger", "v3", credentials=creds, cache_discovery=False)
    body = {"kind": "blogger#post", "title": title, "content": content_html}
    if labels:
        body["labels"] = labels
    res = service.posts().insert(
        blogId=blog_id,
        isDraft=is_draft,
        fetchImages=True,   # ★ 중간에 이미지 재가공되어도 OK
        body=body
    ).execute()
    # url/id 안전 추출
    return {
        "id":   (res or {}).get("id"),
        "url":  (res or {}).get("url") or (res or {}).get("selfLink") or "",
        "raw":  res
    }
        
def update_post(blog_id: str, post_id: str, content_html: str, labels=None):
    """퍼블리시 후 콘텐츠 재기입 (앵커 절대경로화 / 손커서 강제 등)"""
    creds = _creds_from_env()
    if not creds:
        raise RuntimeError("BLOGGER_OAUTH_MISSING")
    service = build("blogger", "v3", credentials=creds, cache_discovery=False)
    body = {"kind": "blogger#post", "content": content_html}
    if labels:
        body["labels"] = labels
    return service.posts().update(blogId=blog_id, postId=post_id, body=body).execute()