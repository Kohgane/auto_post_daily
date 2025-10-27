# publishers/blogger_oauth.py
import os, requests

TOKEN_URL = "https://oauth2.googleapis.com/token"

class BloggerOAuthError(Exception): pass

def get_access_token():
    cid = os.environ.get("BLOGGER_CLIENT_ID")
    cs  = os.environ.get("BLOGGER_CLIENT_SECRET")
    rt  = os.environ.get("BLOGGER_REFRESH_TOKEN")
    if not (cid and cs and rt):
        raise BloggerOAuthError("BLOGGER_OAUTH_MISSING")

    data = {
        "client_id": cid,
        "client_secret": cs,
        "refresh_token": rt,
        "grant_type": "refresh_token",
    }
    r = requests.post(TOKEN_URL, data=data, timeout=20)
    try:
        j = r.json()
    except Exception:
        j = {}
    if r.status_code != 200 or "access_token" not in j:
        raise BloggerOAuthError(f"OAUTH_FAIL {r.status_code} {j}")
    return j["access_token"]
