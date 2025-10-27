# publishers/blogger_v3.py
import os
from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request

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

def publish(blog_id: str, title: str, content_html: str, is_draft: bool=False):
    creds = _creds_from_env()
    if not creds:
        raise RuntimeError("BLOGGER_OAUTH_MISSING")  # 상위에서 감지해 알림으로 안내
    service = build("blogger", "v3", credentials=creds, cache_discovery=False)
    body = {"kind": "blogger#post", "title": title, "content": content_html}
    return service.posts().insert(blogId=blog_id, isDraft=is_draft, body=body).execute()
