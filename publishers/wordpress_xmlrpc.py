import logging
import socket
import xmlrpc.client

logger = logging.getLogger(__name__)


def publish(xmlrpc_url, username, password, title, html, timeout=180):
    """
    워드프레스 XML-RPC API로 포스트 게시.

    wp.newPost (WordPress native API) 를 먼저 시도하고,
    실패하면 metaWeblog.newPost 로 폴백합니다.
    getPost 가 실패해도 post_id 기반의 결과를 반환합니다.

    :param xmlrpc_url: WordPress XML-RPC 엔드포인트 (예: https://example.com/xmlrpc.php)
    :param username: WordPress 사용자명
    :param password: 앱 비밀번호 또는 XML-RPC 비밀번호
    :param title: 포스트 제목
    :param html: 포스트 본문 (HTML)
    :param timeout: 요청 타임아웃 (초, 기본값 180)
    """
    original_timeout = socket.getdefaulttimeout()
    socket.setdefaulttimeout(timeout)
    try:
        server = xmlrpc.client.ServerProxy(xmlrpc_url, allow_none=True)
        post_id = None

        # 1차 시도: wp.newPost (WordPress 3.4+ native API)
        try:
            wp_post = {
                'post_title': title,
                'post_content': html,
                'post_type': 'post',
                'post_status': 'publish',
            }
            post_id = server.wp.newPost('', username, password, wp_post)
            logger.info(f"WordPress XML-RPC (wp.newPost): ✅ post_id={post_id}")
        except xmlrpc.client.Fault as wp_fault:
            logger.warning(
                f"WordPress XML-RPC wp.newPost failed (faultCode={wp_fault.faultCode}): "
                f"{wp_fault.faultString} — trying metaWeblog.newPost fallback")
        except Exception as wp_err:
            logger.warning(
                f"WordPress XML-RPC wp.newPost error: {wp_err} — trying metaWeblog.newPost fallback")

        # 2차 시도: metaWeblog.newPost (older API)
        if post_id is None:
            meta_post = {
                'title': title,
                'description': html,
                'post_type': 'post',
                'post_status': 'publish',
            }
            post_id = server.metaWeblog.newPost('', username, password, meta_post, True)
            logger.info(f"WordPress XML-RPC (metaWeblog.newPost): ✅ post_id={post_id}")

        # getPost로 URL 확보 (실패해도 post_id 기반 결과 반환)
        try:
            post_data = server.metaWeblog.getPost(post_id, username, password)
            return post_data
        except Exception as get_err:
            logger.warning(
                f"WordPress XML-RPC getPost failed: {get_err} — returning post_id only")
            return {"id": post_id, "link": "", "permaLink": ""}

    except xmlrpc.client.Fault as fault:
        logger.error(
            f"WordPress XML-RPC fault: faultCode={fault.faultCode}, "
            f"faultString={fault.faultString}")
        raise
    except Exception as e:
        logger.error(f"WordPress XML-RPC unexpected error: {e}")
        raise
    finally:
        socket.setdefaulttimeout(original_timeout)
