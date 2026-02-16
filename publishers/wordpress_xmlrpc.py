import xmlrpc.client


def publish(xmlrpc_url, username, password, title, html):
    """
    워드프레스 XML-RPC API로 포스트 게시
    """
    server = xmlrpc.client.ServerProxy(xmlrpc_url)
    post = {
        'title': title,
        'description': html,
        'post_type': 'post',
        'post_status': 'publish',
    }
    post_id = server.metaWeblog.newPost('', username, password, post, True)
    # 만약 글 링크 필요시 getPost 호출해서 받아도 됨
    post_data = server.metaWeblog.getPost(post_id, username, password)
    return post_data
