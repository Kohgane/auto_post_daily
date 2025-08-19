from wordpress_xmlrpc import Client, WordPressPost
from wordpress_xmlrpc.methods.posts import NewPost, GetPost

def publish_wordpress_xmlrpc(
    xmlrpc_url: str,
    username: str,
    app_password: str,
    title: str,
    content: str,
    status: str = "publish",
    slug: str | None = None,
    tags: list[str] | None = None,
    categories: list[str] | None = None,
):
    client = Client(xmlrpc_url, username, app_password)
    post = WordPressPost()
    post.title = title
    post.content = content
    post.post_status = status
    if slug:
        post.slug = slug
    if tags:
        post.terms_names = post.terms_names or {}
        post.terms_names["post_tag"] = tags
    if categories:
        post.terms_names = post.terms_names or {}
        post.terms_names["category"] = categories

    post_id = client.call(NewPost(post))
    # URL 재조회
    try:
        wp_post = client.call(GetPost(post_id))
        link = getattr(wp_post, "link", None)
    except Exception:
        link = None
    return {"post_id": post_id, "url": link}
