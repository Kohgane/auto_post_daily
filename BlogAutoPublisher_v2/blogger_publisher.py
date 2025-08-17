import os
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

SCOPES = ['https://www.googleapis.com/auth/blogger']

def _service(token_file):
    if not os.path.exists(token_file):
        raise FileNotFoundError("token.json not found. Run blogger_oauth.py first.")
    creds = Credentials.from_authorized_user_file(token_file, scopes=SCOPES)
    return build('blogger', 'v3', credentials=creds, cache_discovery=False)

def publish_blogger(blog_id, title, content, token_file, is_draft=False):
    service = _service(token_file)
    body = {'kind': 'blogger#post', 'title': title, 'content': content}
    post = service.posts().insert(blogId=blog_id, body=body, isDraft=is_draft).execute()
    return post
