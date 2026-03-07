import xmlrpc.client


def publish(xmlrpc_url, username, password, title, html, timeout=180):
    """
    워드프레스 XML-RPC API로 포스트 게시

    :param xmlrpc_url: WordPress XML-RPC 엔드포인트 (예: https://example.com/xmlrpc.php)
    :param username: WordPress 사용자명
    :param password: 앱 비밀번호 또는 XML-RPC 비밀번호
    :param title: 포스트 제목
    :param html: 포스트 본문 (HTML)
    :param timeout: 요청 타임아웃 (초, 기본값 180)
    """
    # xmlrpc.client 자체적으로 socket timeout 지원
    import socket
    original_timeout = socket.getdefaulttimeout()
    socket.setdefaulttimeout(timeout)
    try:
        server = xmlrpc.client.ServerProxy(xmlrpc_url, allow_none=True)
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
    finally:
        socket.setdefaulttimeout(original_timeout)
