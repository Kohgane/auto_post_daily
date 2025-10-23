import os
from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request

# BLOGGER_CLIENT_ID, BLOGGER_CLIENT_SECRET, BLOGGER_REFRESH_TOKEN required.
# Optional: BLOGGER_TOKEN_URI (default https://oauth2.googleapis.com/token)

def _creds_from_env():
    client_id = os.environ.get("BLOGGER_CLIENT_ID")
    client_secret = os.environ.get("BLOGGER_CLIENT_SECRET")
    refresh_token = os.environ.get("BLOGGER_REFRESH_TOKEN")
    token_uri = os.environ.get("BLOGGER_TOKEN_URI", "https://oauth2.googleapis.com/token")
    if not (client_id and client_secret and refresh_token):
        return None
    creds = Credentials(
        None,
        refresh_token=refresh_token,
        token_uri=token_uri,
        client_id=client_id,
        client_secret=client_secret,
        scopes=["https://www.googleapis.com/auth/blogger"]
    )
    if not creds.valid or creds.expired:
        creds.refresh(Request())
    return creds

def publish(blog_id:str, title:str, content_html:str, is_draft:bool=False):
    creds = _creds_from_env()
    if not creds:
        raise RuntimeError("Missing Blogger OAuth2 secrets. Set BLOGGER_CLIENT_ID/SECRET/REFRESH_TOKEN.")
    service = build("blogger", "v3", credentials=creds, cache_discovery=False)
    body = {"kind": "blogger#post", "title": title, "content": content_html}
    return service.posts().insert(blogId=blog_id, isDraft=is_draft, body=body).execute()
