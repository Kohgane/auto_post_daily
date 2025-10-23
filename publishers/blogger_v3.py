import os
from googleapiclient.discovery import build

def publish(blog_id:str, title:str, content_html:str, is_draft=False):
    service = build("blogger", "v3", developerKey=os.environ.get("GOOGLE_BOOKS_API_KEY"))
    posts = service.posts()
    body = {"kind": "blogger#post", "title": title, "content": content_html}
    res = posts.insert(blogId=blog_id, isDraft=is_draft, body=body).execute()
    return res
