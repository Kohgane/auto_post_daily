# blogger_publisher.py
import os
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

SCOPES = ['https://www.googleapis.com/auth/blogger']

def get_blogger_service(token_file, client_secrets_file):
    # token.json만 사용 (token.json은 blogger_oauth.py로 생성)
    if not os.path.exists(token_file):
        raise FileNotFoundError("token file not found. Run blogger_oauth.py to create it.")
    creds = Credentials.from_authorized_user_file(token_file, scopes=SCOPES)
    service = build('blogger', 'v3', credentials=creds, cache_discovery=False)
    return service

def publish_blogger(blog_id: str,
                    title: str,
                    content: str,
                    token_file: str,
                    client_secrets_file: str,
                    publish: bool = True,
                    labels: list[str] | None = None) -> dict:
    """
    publish=True  -> 즉시 발행
    publish=False -> 임시저장(draft)
    ※ Google Blogger API는 insert(..., isDraft=bool) 로 제어
    """
    service = get_blogger_service(token_file, client_secrets_file)
    body = {
        'kind': 'blogger#post',
        'title': title,
        'content': content
    }
    if labels:
        body['labels'] = labels

    post = service.posts().insert(
        blogId=blog_id,
        body=body,
        isDraft=not publish
    ).execute()
    return post
