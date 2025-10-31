# publishers/blogger_v3.py
import os, re, time
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request

SCOPE = ["https://www.googleapis.com/auth/blogger"]

def _creds_from_env():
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
        scopes=SCOPE,
    )
    if not creds.valid or creds.expired:
        creds.refresh(Request())
    return creds

def _service():
    creds = _creds_from_env()
    if not creds:
        raise RuntimeError("BLOGGER_OAUTH_MISSING")
    return build("blogger", "v3", credentials=creds, cache_discovery=False)

def publish(blog_id: str, title: str, content_html: str, is_draft: bool=False, labels=None):
    """insert with retries; returns {'id','url','raw'}"""
    svc = _service()
    body = {"kind": "blogger#post", "title": title, "content": content_html}
    if labels:
        body["labels"] = labels

    last_err = None
    for i in range(3):
        try:
            res = svc.posts().insert(
                blogId=blog_id,
                isDraft=is_draft,
                fetchImages=True,  # 이미지 재가공 허용
                body=body
            ).execute()
            return {
                "id": (res or {}).get("id"),
                "url": (res or {}).get("url") or (res or {}).get("selfLink") or "",
                "raw": res
            }
        except HttpError as e:
            last_err = e
            code = getattr(e, "status_code", None) or getattr(getattr(e, "resp", None), "status", None)
            # 401/403/5xx 재시도
            if code in (401, 403, 429, 500, 502, 503, 504):
                time.sleep(1.5 * (i + 1))
                continue
            break
        except Exception as e:
            last_err = e
            time.sleep(1.0 * (i + 1))
    raise last_err

def update_post(blog_id: str, post_id: str, content_html: str, labels=None):
    """after-insert content overwrite (anchors absolutized)"""
    svc = _service()
    body = {"kind": "blogger#post", "content": content_html}
    if labels:
        body["labels"] = labels

    last_err = None
    for i in range(3):
        try:
            return svc.posts().update(blogId=blog_id, postId=post_id, body=body).execute()
        except HttpError as e:
            last_err = e
            code = getattr(e, "status_code", None) or getattr(getattr(e, "resp", None), "status", None)
            if code in (401, 403, 429, 500, 502, 503, 504):
                time.sleep(1.5 * (i + 1))
                continue
            break
        except Exception as e:
            last_err = e
            time.sleep(1.0 * (i + 1))
    raise last_err

import re

def absolutize_anchors(html: str, base_url: str) -> str:
    """게시 후 최종 URL로 절대경로/클릭 강제 주입"""
    if not (html and base_url):
        return html or ""

    # 0) __POST_URL__ 토큰을 최종 URL로 치환 (히어로 div/on* 이벤트용)
    html = html.replace("__POST_URL__", base_url)

    # 1) href="#frag" → href="base#frag"
    html = re.sub(r'href="#([^"]+)"', lambda m: f'href="{base_url}#{m.group(1)}"', html)

    # 2) 이미지맵 area도 동일 변환
    html = re.sub(r'href="#([^"]+)"', lambda m: f'href="{base_url}#{m.group(1)}"', html)

    # 3) 모든 <a>에 손커서 보장
    def _ensure_cursor(m):
        tag = m.group(0)
        if 'style="' in tag:
            return tag if "cursor:" in tag else tag.replace('style="', 'style="cursor:pointer; ')
        else:
            return tag.replace("<a ", '<a style="cursor:pointer;" ')
    html = re.sub(r"<a\s+[^>]*?>", _ensure_cursor, html)

    # 4) 혹시 남아 있는 data-jump-href="__POST_URL__#..." 잔여 치환
    html = re.sub(r'data-jump-href="__POST_URL__#', f'data-jump-href="{base_url}#', html)

    return html

