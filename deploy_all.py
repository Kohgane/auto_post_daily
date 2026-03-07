# -*- coding: utf-8 -*-
"""
Auto Post Daily - 메인 실행 파일
"""
import json
import logging
import os
import re
import sys
import time
from datetime import datetime

import requests
from dotenv import load_dotenv

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("deploy_all")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def get_today_topic() -> str:
    try:
        from config.topics import get_today_topic as _get_today_topic
        return _get_today_topic()
    except:
        pass

    topics = [
        "k-beauty", "k-cafe", "fashion", "book", "music", "movie",
        "blockchain", "economy", "it-tech", "international-affairs",
        "coffee", "photo", "travel", "living", "health", "self-improvement"
    ]
    env_topic = os.getenv("CATEGORY", "").strip()
    if env_topic and env_topic != "auto":
        return env_topic
    day_of_year = datetime.now().timetuple().tm_yday
    return topics[day_of_year % len(topics)]


def crawl_content(topic: str):
    """크롤링 - 여러 경로 시도"""
    try:
        from crawler.enhanced_crawler import crawl_for_topic
        logger.debug(f"Calling crawl_for_topic for {topic}")
        result = crawl_for_topic(topic)
        logger.debug(f"crawl_for_topic returned: {type(result)}")
        if result is not None and isinstance(result, tuple) and len(result) == 2:
            articles, products = result
            if articles:
                logger.info(
                    f"Crawled {len(articles)} articles from crawler.enhanced_crawler")
                return articles, products
        else:
            logger.warning(
                f"crawl_for_topic returned invalid result: {type(result)}, value: {result}")
    except ImportError as ie:
        logger.error(f"Import error: {ie}")
    except Exception as e:
        logger.error(f"crawler.enhanced_crawler failed: {e}")
        import traceback
        traceback.print_exc()
    try:
        from crawlers.enhanced_crawler import crawl_topic
        result = crawl_topic(topic)
        if result is not None and isinstance(result, tuple) and len(result) == 2:
            articles, products = result
            if articles:
                logger.info(
                    f"Crawled {len(articles)} articles from crawlers.enhanced_crawler")
                return articles, products
        else:
            logger.warning(
                f"crawl_topic returned invalid result: {type(result)}")
    except ImportError:
        pass
    except Exception as e:
        logger.warning(f"crawlers.enhanced_crawler failed: {e}")

    logger.warning("All crawl methods failed, returning empty")
    return [], []


def generate_ai_images(topic: str, count: int = 6, articles: list = None):
    """AI 이미지 생성"""
    try:
        from services.ai_image import generate_topic_images

        logger.info(
            f"🎨 AI Image: Starting for {topic}, articles={len(articles) if articles else 0}")

        # 키워드 생성
        keywords = []
        if articles:
            for article in articles[:count]:
                title = article.get("title", "")
                if title:
                    words = title.split()[:2]
                    keywords.append(" ".join(words))

        while len(keywords) < count:
            keywords.append(topic.replace("-", " "))

        # 이미지 생성
        images = generate_topic_images(topic, keywords, count, articles)

        logger.info(f"🎨 AI Image: Generated {len(images)} images")
        return images

    except Exception as e:
        logger.error(f"🎨 AI Image error: {e}")
        import traceback
        traceback.print_exc()
        return []


def build_content(topic: str, articles: list, products: list, ai_images: list):
    """콘텐츠 빌드 - PostBuilder 사용"""
    try:
        from content.post_builder import PostBuilder

        logger.info(
            f"Building content: {len(articles)} articles, {len(ai_images)} AI images")

        if not articles:
            logger.warning("No articles to build!")
            title = f"{topic.replace('-', ' ').title()} Daily"
            html = f"<h1>{title}</h1><p>No content available today.</p>"
            return title, html, ""

        # PostBuilder에 ai_images도 함께 전달
        builder = PostBuilder(topic, articles, products, ai_images)
        title, html = builder.build()
        featured_image = builder.get_featured_image()

        logger.info(f"Built post: {title[:50]}...")
        return title, html, featured_image

    except Exception as e:
        logger.error(f"Build content error: {e}")
        import traceback
        traceback.print_exc()

        title = f"{topic.replace('-', ' ').title()} Daily"
        html = f"<h1>{title}</h1><p>Content generation failed.</p>"
        return title, html, ""


def save_html(html: str, topic: str):
    os.makedirs("out", exist_ok=True)
    today = datetime.now().strftime("%Y%m%d")
    filepath = f"out/{topic}_{today}.html"
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(html)
    logger.info(f"Saved: {filepath}")
    return filepath


def upload_image_to_wordpress(image_url: str) -> int:
    """이미지를 WordPress 미디어 라이브러리에 업로드"""
    site_url = os.getenv("WP_SITE_URL", "").strip()
    username = os.getenv("WP_USERNAME", "").strip()
    app_password = os.getenv("WP_APP_PASSWORD", "").strip()

    if not all([site_url, username, app_password, image_url]):
        return None

    if "placeholder" in image_url.lower():
        logger.info("Skipping placeholder image upload")
        return None

    try:
        img_response = requests.get(image_url, timeout=30)
        if img_response.status_code != 200:
            logger.warning(
                f"Failed to download image: {img_response.status_code}")
            return None

        filename = image_url.split("/")[-1].split("?")[0]
        if not filename or "." not in filename:
            filename = f"featured_{datetime.now().strftime('%Y%m%d%H%M%S')}.jpg"

        content_type = "image/jpeg"
        if "png" in image_url.lower():
            content_type = "image/png"

        media_url = f"{site_url.rstrip('/')}/wp-json/wp/v2/media"

        response = requests.post(
            media_url,
            auth=(username, app_password),
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Content-Type": content_type
            },
            data=img_response.content,
            timeout=60
        )

        if response.status_code in (200, 201):
            media_id = response.json().get("id")
            logger.info(f"✅ Uploaded featured image: ID={media_id}")
            return media_id
        else:
            logger.warning(f"Media upload failed: {response.status_code}")
        return None
    except Exception as e:
        logger.warning(f"Image upload failed: {e}")
        return None


def _optimize_html_payload(html: str) -> str:
    """HTML 페이로드 최적화 - 크기 초과 시 자동 압축

    1. base64 인라인 이미지 완전 제거 (매우 큰 크기 절약)
    2. onerror / 이벤트 핸들러 완전 제거
    3. 인라인 CSS의 연속 공백 제거
    4. 기사 수가 9개 초과면 6개로 줄이기
    5. 이미지가 너무 많으면 기사당 최대 1개로 제한
    6. 불필요한 공백 제거
    """
    # 1. base64 인라인 이미지 제거 — src="data:image/...;base64,..." 완전 제거
    # 이 패턴은 수십~수백 KB를 차지할 수 있어 가장 먼저 처리
    html = re.sub(
        r'<img\b[^>]*\bsrc="data:image/[^"]*"[^>]*>',
        '',
        html,
        flags=re.IGNORECASE,
    )
    # srcset에 base64가 포함된 경우도 제거
    html = re.sub(
        r'\bsrcset="data:[^"]*"',
        '',
        html,
        flags=re.IGNORECASE,
    )

    # 2. onerror/onload/이벤트 핸들러 완전 제거 (크기 절약 + 보안)
    html = re.sub(r'\s*onerror="[^"]*"', '', html)
    html = re.sub(r'\s*onload="[^"]*"', '', html)
    html = re.sub(r'\s*onmouseover="[^"]*"', '', html)
    html = re.sub(r'\s*onmouseout="[^"]*"', '', html)
    html = re.sub(r'\s*onclick="[^"]*"', '', html)

    # 3. 인라인 style 속성에서 연속 공백/개행/탭 제거
    def _compress_style(m):
        s = m.group(0)
        s = re.sub(r'\s{2,}', ' ', s)
        s = s.replace("\n", "").replace("\t", "")
        return s

    html = re.sub(r'style="[^"]*"', _compress_style, html)

    # 4. HTML 내 불필요한 빈 줄/탭/연속 공백 제거
    html = re.sub(r'\n\s*\n', '\n', html)
    html = re.sub(r'\t', ' ', html)
    html = re.sub(r'  +', ' ', html)

    # 5. article_images 제한 - 기사당 img 태그 1개 초과분 삭제 (2→1)
    def _limit_images_in_section(m):
        block = m.group(0)
        imgs = list(re.finditer(r'<img\b[^>]*>', block, re.IGNORECASE))
        if len(imgs) <= 1:
            return block
        # 2번째 이후 img 태그를 빈 문자열로 교체 (역순으로 처리)
        for img_match in reversed(imgs[1:]):
            start, end = img_match.span()
            block = block[:start] + block[end:]
        return block

    html = re.sub(
        r'<section id="section-\d+".*?</section>',
        _limit_images_in_section,
        html,
        flags=re.DOTALL | re.IGNORECASE,
    )

    # 6. 기사 수가 9개 초과면 6개로 줄이기 (7번째 이후 section 제거)
    section_starts = [m.start() for m in re.finditer(
        r'<section id="section-\d+"', html, re.IGNORECASE)]
    if len(section_starts) > 9:
        html = html[:section_starts[6]]

    return html


def _rebuild_minimal_html(title: str, html: str) -> str:
    """400KB 초과 시 6개 기사 기반 단순 버전으로 재구성"""
    # section을 최대 6개로 제한
    section_starts = [m.start() for m in re.finditer(
        r'<section id="section-\d+"', html, re.IGNORECASE)]
    if len(section_starts) > 6:
        html = html[:section_starts[6]]
        logger.info(
            f"WordPress: Truncated to 6 articles, new size={len(html.encode('utf-8')):,} bytes")

    # 남은 이미지도 모두 제거 (section 내)
    def _remove_all_section_images(m):
        block = m.group(0)
        block = re.sub(r'<img\b[^>]*>', '', block, flags=re.IGNORECASE)
        block = re.sub(
            r'<figure[^>]*>.*?</figure>', '', block, flags=re.DOTALL | re.IGNORECASE)
        return block

    html = re.sub(
        r'<section id="section-\d+".*?</section>',
        _remove_all_section_images,
        html,
        flags=re.DOTALL | re.IGNORECASE,
    )

    return html


_WP_REQUEST_TIMEOUT = 180  # seconds — tunable via WP_TIMEOUT env var


def _build_ultra_minimal_html(title: str, html: str) -> str:
    """최후의 수단 - 텍스트와 기본 구조만 남기고 모든 이미지/스타일/스크립트 제거.

    결과 HTML이 50 KB 이하가 되도록 보장하며 기사는 최대 3개로 제한합니다.
    """
    # 1. 모든 <img> 태그 제거
    html = re.sub(r'<img\b[^>]*/?>', '', html, flags=re.IGNORECASE)

    # 2. <figure>...</figure> 블록 완전 제거
    html = re.sub(r'<figure[^>]*>.*?</figure>', '', html, flags=re.DOTALL | re.IGNORECASE)

    # 3. <style>...</style> 블록 완전 제거
    html = re.sub(r'<style[^>]*>.*?</style>', '', html, flags=re.DOTALL | re.IGNORECASE)

    # 4. <script>...</script> 블록 완전 제거
    html = re.sub(r'<script\b[^>]*>.*?</\s*script[^>]*>', '', html, flags=re.DOTALL | re.IGNORECASE)

    # 5. 모든 inline style 속성 제거
    html = re.sub(r'\s+style="[^"]*"', '', html, flags=re.IGNORECASE)

    # 6. 이벤트 핸들러 제거 (onerror, onload, onmouseover, onclick, …)
    html = re.sub(r'\s+on\w+="[^"]*"', '', html, flags=re.IGNORECASE)

    # 7. 기사 수를 최대 3개로 제한
    section_starts = [m.start() for m in re.finditer(
        r'<section\b', html, re.IGNORECASE)]
    if len(section_starts) > 3:
        html = html[:section_starts[3]]

    # 8. 연속 공백/빈 줄 정리
    html = re.sub(r'\n\s*\n', '\n', html)
    html = re.sub(r'  +', ' ', html)

    # 9. 50 KB 초과 시 강제 절단
    ULTRA_LIMIT = 50 * 1024
    encoded = html.encode("utf-8")
    if len(encoded) > ULTRA_LIMIT:
        html = encoded[:ULTRA_LIMIT].decode("utf-8", errors="ignore")
        logger.warning(
            f"WordPress ultra-minimal: truncated to {ULTRA_LIMIT // 1024} KB")

    logger.info(
        f"WordPress ultra-minimal: {len(html.encode('utf-8')):,} bytes ({len(html.encode('utf-8'))/1024:.1f} KB)")
    return html


def _wp_check_reachability(site_url: str, username: str, app_password: str,
                            timeout: int = 30) -> tuple:
    """WordPress 사이트 도달 가능 여부를 3단계로 확인.

    Returns (ok: bool, message: str)
    """
    from urllib.parse import urlparse
    import socket

    parsed = urlparse(site_url)
    hostname = parsed.netloc.split(":")[0]

    # 1단계: 시스템 DNS로 해석 시도
    resolved = False
    try:
        socket.gethostbyname(hostname)
        logger.info(f"WordPress: DNS resolved (system) for {hostname}")
        resolved = True
    except socket.gaierror as dns_err:
        logger.warning(f"WordPress: System DNS failed for {hostname}: {dns_err}")

    # 2단계: Google Public DNS (8.8.8.8) 폴백
    # TCP 포트 53으로 연결 가능한지 확인하여 네트워크 자체가 살아있는지 점검
    # (실제 DNS 해석은 수행하지 않지만, 네트워크 장애 vs DNS 설정 문제를 구분하는 데 도움)
    if not resolved:
        try:
            sock = socket.create_connection(("8.8.8.8", 53), timeout=3)
            sock.close()
            logger.info(f"WordPress: Network reachable (Google DNS 8.8.8.8 responded), proceeding despite local DNS failure")
            resolved = True
        except Exception as e2:
            logger.warning(f"WordPress: Network connectivity check to 8.8.8.8:53 also failed: {e2}")

    if not resolved:
        return False, f"DNS resolution failed for {hostname}"

    _browser_headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "en-US,en;q=0.9,ko;q=0.8",
        "Accept-Encoding": "gzip, deflate",
    }

    # 3단계: /wp-json/ GET으로 사이트 응답 확인
    health_url = f"{site_url.rstrip('/')}/wp-json/"
    try:
        r = requests.get(health_url, timeout=timeout, headers=_browser_headers)
        logger.info(f"WordPress: site health check → HTTP {r.status_code}")
        if r.status_code >= 500:
            return False, f"Site returned HTTP {r.status_code} on health check"
    except requests.exceptions.Timeout:
        logger.warning("WordPress: site health check timed out — proceeding anyway")
    except requests.exceptions.ConnectionError as ce:
        return False, f"Cannot reach {health_url}: {ce}"

    # 4단계: 인증 테스트 (wp-json/wp/v2/users/me)
    auth_url = f"{site_url.rstrip('/')}/wp-json/wp/v2/users/me"
    try:
        r = requests.get(auth_url, auth=(username, app_password), timeout=timeout,
                         headers=_browser_headers)
        logger.info(f"WordPress: auth check → HTTP {r.status_code}")
        if r.status_code in (401, 403):
            body_lower = r.text[:500].lower()
            is_cloudflare = any(kw in body_lower for kw in [
                "just a moment", "cloudflare", "cf-ray", "cf-chl",
                "__cf_chl", "challenge-platform"
            ])
            if is_cloudflare:
                logger.warning(
                    f"WordPress: Cloudflare challenge detected (HTTP {r.status_code}) "
                    "— will proceed and try posting directly"
                )
                return True, f"Cloudflare detected (HTTP {r.status_code}) — proceeding"
            else:
                return False, f"Auth failed (HTTP {r.status_code}): {r.text[:200]}"
    except Exception as auth_err:
        logger.warning(f"WordPress: auth check failed: {auth_err} — proceeding anyway")

    return True, "OK"


def post_to_wordpress(title: str, html: str, featured_image_url: str = None):
    """WordPress에 포스트 - REST API + XML-RPC 폴백, 재시도 로직 (413 자동 압축 포함)"""
    import random

    site_url = os.getenv("WP_SITE_URL", "").strip()
    username = os.getenv("WP_USERNAME", "").strip()
    app_password = os.getenv("WP_APP_PASSWORD", "").strip()

    logger.info(f"WordPress: site_url='{site_url}'")
    logger.info(f"WordPress: username='{username}'")
    logger.info(
        f"WordPress: app_password length={len(app_password)}, has_spaces={' ' in app_password}")

    if not all([site_url, username, app_password]):
        missing = []
        if not site_url:
            missing.append("WP_SITE_URL")
        if not username:
            missing.append("WP_USERNAME")
        if not app_password:
            missing.append("WP_APP_PASSWORD")
        logger.warning(f"WordPress: Missing {missing}")
        return False, f"Missing: {missing}", None

    # HTML 크기 로깅 및 사전 최적화 (항상 실행 — 크기 무관)
    html_bytes = len(html.encode("utf-8"))
    logger.info(f"WordPress: HTML size={html_bytes:,} bytes ({html_bytes/1024:.1f} KB)")
    logger.info("WordPress: Always optimizing HTML payload before posting...")
    html = _optimize_html_payload(html)
    new_bytes = len(html.encode("utf-8"))
    logger.info(
        f"WordPress: HTML after optimization={new_bytes:,} bytes ({new_bytes/1024:.1f} KB), "
        f"saved {(html_bytes - new_bytes)/1024:.1f} KB")

    # 2차 확인: 최적화 후에도 300KB 초과면 기사 수 줄이기
    HARD_LIMIT_BYTES = 300 * 1024  # 300 KB
    if new_bytes > HARD_LIMIT_BYTES:
        logger.warning(
            f"WordPress: Still too large ({new_bytes/1024:.1f} KB > {HARD_LIMIT_BYTES//1024} KB), rebuilding with 6 articles...")
        html = _rebuild_minimal_html(title, html)
        final_bytes = len(html.encode("utf-8"))
        logger.info(
            f"WordPress: After rebuild={final_bytes:,} bytes ({final_bytes/1024:.1f} KB)")

    # 사이트 도달 가능 여부 사전 확인
    wp_timeout = int(os.getenv("WP_TIMEOUT", _WP_REQUEST_TIMEOUT))
    reachable, reach_msg = _wp_check_reachability(site_url, username, app_password,
                                                   timeout=min(wp_timeout, 30))
    if not reachable:
        logger.error(f"WordPress: pre-flight reachability check FAILED: {reach_msg}")
        return False, f"Reachability check failed: {reach_msg}", None

    # 재시도 설정 (5회, exponential backoff with jitter)
    max_retries = 5
    base_delay = 5  # 초

    rest_api_error = None
    session = requests.Session()
    session.headers.update({
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "en-US,en;q=0.9,ko;q=0.8",
        "Accept-Encoding": "gzip, deflate",
    })

    featured_media_id = None
    if featured_image_url:
        featured_media_id = upload_image_to_wordpress(featured_image_url)

    api_url = f"{site_url.rstrip('/')}/wp-json/wp/v2/posts"
    payload = {
        "title": title,
        "content": html,
        "status": os.getenv("WP_POST_STATUS", "publish"),
    }
    if featured_media_id:
        payload["featured_media"] = featured_media_id

    for attempt in range(max_retries):
        try:
            # exponential backoff with jitter (첫 번째 시도는 대기 없음)
            if attempt > 0:
                delay = base_delay * (2 ** (attempt - 1)) + random.uniform(0, 2)
                logger.info(f"WordPress: waiting {delay:.1f}s before attempt {attempt+1}...")
                time.sleep(delay)

            # DNS 해석 확인 (각 재시도마다)
            from urllib.parse import urlparse
            import socket
            parsed = urlparse(site_url)
            hostname = parsed.netloc.split(":")[0]
            try:
                socket.gethostbyname(hostname)
                logger.info(f"WordPress: DNS resolved for {hostname}")
            except socket.gaierror as dns_err:
                logger.warning(
                    f"WordPress: DNS resolution failed (attempt {attempt+1}): {dns_err}")
                if attempt < max_retries - 1:
                    continue
                rest_api_error = f"DNS resolution failed: {hostname}"
                break

            logger.info(
                f"WordPress: POST attempt {attempt+1}/{max_retries}, "
                f"payload size={len(str(payload['content']).encode('utf-8')):,} bytes")

            resp = session.post(
                api_url,
                json=payload,
                auth=(username, app_password),
                timeout=wp_timeout,
            )

            logger.info(f"WordPress: Response status={resp.status_code}")

            if resp.status_code in (200, 201):
                post_data = resp.json()
                post_url = post_data.get("link", "")
                logger.info(f"WordPress: ✅ Success - {post_url}")
                return True, "Success", post_url

            # 상세 에러 로깅 (전체 응답 본문 포함)
            error_text = resp.text[:2000] if resp.text else "No error text"
            logger.error(
                f"WordPress: ❌ HTTP {resp.status_code} (attempt {attempt+1}/{max_retries})\n"
                f"  URL: {api_url}\n"
                f"  Response headers: {dict(resp.headers)}\n"
                f"  Response body: {error_text}")

            # 401/403 → 인증 문제이거나 Cloudflare 챌린지
            if resp.status_code in (401, 403):
                body_lower = resp.text[:500].lower()
                is_cloudflare = any(kw in body_lower for kw in [
                    "just a moment", "cloudflare", "cf-ray", "cf-chl",
                    "__cf_chl", "challenge-platform"
                ])
                if is_cloudflare:
                    logger.warning(
                        f"WordPress: Cloudflare challenge detected (HTTP {resp.status_code}) "
                        "— falling back to XML-RPC"
                    )
                    rest_api_error = f"Cloudflare blocked REST API (HTTP {resp.status_code})"
                    break
                logger.error(
                    f"WordPress: Authentication/authorization failure (HTTP {resp.status_code}). "
                    "Check WP_USERNAME and WP_APP_PASSWORD. Aborting retries.")
                rest_api_error = f"Auth failed: HTTP {resp.status_code}"
                break

            # 413 → 즉시 압축 후 재시도
            if resp.status_code == 413 and attempt < max_retries - 1:
                logger.warning(
                    "WordPress: 413 Payload Too Large – compressing HTML and retrying...")
                html = _optimize_html_payload(html)
                compressed_bytes = len(html.encode("utf-8"))
                logger.info(
                    f"WordPress: Compressed to {compressed_bytes:,} bytes ({compressed_bytes/1024:.1f} KB)")
                payload["content"] = html
                continue

            # 5xx → 재시도
            if resp.status_code >= 500 and attempt < max_retries - 1:
                continue

            rest_api_error = f"HTTP {resp.status_code}"
            break

        except requests.exceptions.Timeout:
            logger.error(
                f"WordPress: Request timeout (attempt {attempt+1}/{max_retries}), "
                f"timeout={wp_timeout}s")
            if attempt < max_retries - 1:
                continue
            rest_api_error = "Timeout"
            break

        except requests.exceptions.ConnectionError as e:
            logger.error(
                f"WordPress: Connection error (attempt {attempt+1}/{max_retries})\n"
                f"  Detail: {e}")
            if attempt < max_retries - 1:
                continue
            rest_api_error = f"Connection error: {str(e)[:200]}"
            break

        except Exception as e:
            logger.error(
                f"WordPress: Unexpected exception (attempt {attempt+1}/{max_retries}): {e}")
            import traceback
            traceback.print_exc()
            if attempt < max_retries - 1:
                continue
            rest_api_error = str(e)
            break

    # ===== XML-RPC 폴백: REST API 실패 시 자동 재시도 =====
    if rest_api_error:
        logger.warning(
            f"WordPress: REST API failed ({rest_api_error}), trying XML-RPC fallback...")
        try:
            from publishers.wordpress_xmlrpc import publish as xmlrpc_publish
            xmlrpc_url = f"{site_url.rstrip('/')}/xmlrpc.php"
            # XML-RPC 폴백에는 더 축소된 HTML 사용 (크기 문제 완화)
            xmlrpc_html = _rebuild_minimal_html(title, html)
            xmlrpc_timeout = int(os.getenv("WP_TIMEOUT", _WP_REQUEST_TIMEOUT))
            post_data = xmlrpc_publish(
                xmlrpc_url, username, app_password, title, xmlrpc_html,
                timeout=xmlrpc_timeout,
            )
            if post_data:
                post_url = post_data.get("permaLink", post_data.get("link", ""))
                logger.info(f"WordPress XML-RPC: ✅ Success - {post_url}")
                return True, "Success (XML-RPC)", post_url
            else:
                logger.error("WordPress XML-RPC: returned empty response")
        except Exception as xmlrpc_err:
            logger.error(f"WordPress XML-RPC fallback failed: {xmlrpc_err}")

        # 최후의 수단: ultra-minimal HTML로 REST API 1회 재시도
        logger.warning(
            "WordPress: XML-RPC also failed. Last resort — ultra-minimal HTML via REST API...")
        try:
            ultra_html = _build_ultra_minimal_html(title, html)
            ultra_payload = {
                "title": title,
                "content": ultra_html,
                "status": os.getenv("WP_POST_STATUS", "publish"),
            }
            resp = session.post(
                api_url,
                json=ultra_payload,
                auth=(username, app_password),
                timeout=wp_timeout,
            )
            logger.info(f"WordPress ultra-minimal: Response status={resp.status_code}")
            if resp.status_code in (200, 201):
                post_data = resp.json()
                post_url = post_data.get("link", "")
                logger.info(f"WordPress ultra-minimal: ✅ Success - {post_url}")
                return True, "Success (ultra-minimal)", post_url
            else:
                logger.error(
                    f"WordPress ultra-minimal: ❌ HTTP {resp.status_code} - {resp.text[:500]}")
        except Exception as ultra_err:
            logger.error(f"WordPress ultra-minimal last resort failed: {ultra_err}")

        return False, rest_api_error, None

    return False, "Max retries exceeded", None


def refresh_blogger_token() -> str:
    """Google OAuth2 리프레시 토큰으로 액세스 토큰 갱신"""
    client_id = os.getenv("BLOGGER_CLIENT_ID", "").strip()
    client_secret = os.getenv("BLOGGER_CLIENT_SECRET", "").strip()
    refresh_token = os.getenv("BLOGGER_REFRESH_TOKEN", "").strip()

    if not all([client_id, client_secret, refresh_token]):
        missing = []
        if not client_id:
            missing.append("BLOGGER_CLIENT_ID")
        if not client_secret:
            missing.append("BLOGGER_CLIENT_SECRET")
        if not refresh_token:
            missing.append("BLOGGER_REFRESH_TOKEN")
        logger.warning(f"Blogger: Missing credentials: {missing}")
        return None

    try:
        token_url = "https://oauth2.googleapis.com/token"
        payload = {
            "client_id": client_id,
            "client_secret": client_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        }

        resp = requests.post(token_url, data=payload, timeout=30)

        if resp.status_code == 200:
            data = resp.json()
            access_token = data.get("access_token")
            if access_token:
                logger.info("Blogger: Access token refreshed successfully")
                return access_token
            else:
                logger.error("Blogger: No access_token in response")
                return None
        else:
            error_text = resp.text[:300] if resp.text else "No error text"
            logger.error(
                f"Blogger: Token refresh failed - HTTP {resp.status_code} - {error_text}")
            return None

    except Exception as e:
        logger.error(f"Blogger: Token refresh exception - {e}")
        return None


def send_slack_notification(results: dict, topic: str):
    """슬랙 알림 (옵션)"""
    webhook_url = os.getenv("SLACK_WEBHOOK_URL", "").strip()

    if not webhook_url:
        logger.info("Slack: SLACK_WEBHOOK_URL not set, skipping")
        return

    try:
        status = "✅ SUCCESS" if results.get("success") else "❌ FAILED"

        message = {
            "text": f"{status} - Auto Post Daily",
            "blocks": [
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": f"*{status}*\n📌 Topic: {topic}\n⏱ Duration: {results.get('duration', 0):.1f}s"
                    }
                }
            ]
        }

        resp = requests.post(webhook_url, json=message, timeout=30)
        if resp.status_code == 200:
            logger.info("Slack: ✅ Notification sent")
        else:
            logger.warning(f"Slack: Failed - HTTP {resp.status_code}")

    except Exception as e:
        logger.warning(f"Slack: Exception - {e}")


def post_to_blogger(title: str, html: str):
    """Blogger에 포스팅"""
    blog_id = os.getenv("BLOGGER_BLOG_ID", "").strip()

    if not blog_id:
        logger.warning("Blogger: BLOGGER_BLOG_ID not set")
        return False, "Missing BLOGGER_BLOG_ID", None

    logger.info(f"Blogger: Posting '{title[:50]}...'")

    # placeholder 찾기
    placeholder = "BLOGGER_SELF_LINK_PLACEHOLDER"
    placeholder_count = html.count(placeholder)
    logger.info(f"Blogger: Found {placeholder_count} placeholders")

    try:
        # 토큰 갱신
        access_token = refresh_blogger_token()
        if not access_token:
            return False, "Token refresh failed", None

        logger.info("Blogger: Token refreshed successfully")

        # headers 정의 (이 부분이 누락된 것 같음)
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }

        # 포스트 생성
        url = f"https://www.googleapis.com/blogger/v3/blogs/{blog_id}/posts"
        payload = {
            "kind": "blogger#post",
            "title": title,
            "content": html,
        }

        resp = requests.post(url, headers=headers, json=payload, timeout=60)

        if resp.status_code in (200, 201):
            post_data = resp.json()
            post_id = post_data.get("id", "")
            post_url = post_data.get("url", "")

            logger.info(f"Blogger: Created post ID={post_id}")
            logger.info(f"Blogger: Post URL={post_url}")

            # placeholder 교체
            if placeholder_count > 0 and post_url:
                updated_html = html.replace(placeholder, post_url)
                logger.info(
                    f"Blogger: Replaced {placeholder_count} placeholders with {post_url}")

                # 포스트 업데이트
                update_url = f"https://www.googleapis.com/blogger/v3/blogs/{blog_id}/posts/{post_id}"
                update_payload = {
                    "kind": "blogger#post",
                    "id": post_id,
                    "title": title,
                    "content": updated_html,
                }

                update_resp = requests.put(
                    update_url, headers=headers, json=update_payload, timeout=60)

                if update_resp.status_code in (200, 201):
                    logger.info("Blogger: ✅ Post updated with self-link!")
                else:
                    logger.warning(
                        f"Blogger: Update failed - {update_resp.status_code}")

            logger.info("Blogger: ✅ Success")
            return True, "Success", post_url
        else:
            error_text = resp.text[:300] if resp.text else "No error text"
            logger.error(f"Blogger: ❌ HTTP {resp.status_code} - {error_text}")
            return False, f"HTTP {resp.status_code}", None

    except Exception as e:
        logger.error(f"Blogger: Exception - {e}")
        logger.info(f"Blogger: ❌ {e}")
        return False, str(e), None


def send_notifications(results: dict, topic: str):
    """텔레그램 + 슬랙 알림 전송"""
    try:
        send_telegram_notification(results, topic)
        logger.info("✅ Telegram 알림 전송 완료")
    except Exception as e:
        logger.error(f"Telegram failed: {e}")

    try:
        send_slack_notification(results, topic)
        logger.info("✅ Slack 알림 전송 완료")
    except Exception as e:
        logger.error(f"Slack failed: {e}")


def send_telegram_notification(results: dict, topic: str):
    """텔레그램 알림"""
    bot_token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "")

    if not bot_token or not chat_id:
        logger.warning("Telegram credentials not set")
        return

    # 결과 데이터 추출
    crawl_stats = results.get("crawl_stats", {})
    translation = results.get("translation", {})
    ai_stats = results.get("ai_stats", {})
    wp_result = results.get("wordpress", {})
    blogger_result = results.get("blogger", {})
    duration = results.get("duration", 0)

    # 상태 이모지
    status = "✅" if results.get("success", False) else "❌"
    status_text = "SUCCESS" if results.get("success", False) else "FAILED"

    wp_status = wp_result.get('status', '❓')
    wp_url_str = wp_result.get('url', 'N/A')
    wp_msg = wp_result.get('message', '')
    wp_detail = f"\n  ⚠️ 원인: {wp_msg[:200]}" if '❌' in str(wp_status) and wp_msg else ""

    bl_status = blogger_result.get('status', '❓')
    bl_url_str = blogger_result.get('url', 'N/A')
    bl_msg = blogger_result.get('message', '')
    bl_detail = f"\n  ⚠️ 원인: {bl_msg[:200]}" if '❌' in str(bl_status) and bl_msg else ""

    # 메시지 구성
    message = f"""{status} Auto Post Daily - {status_text}
📅 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
📌 주제: {topic}

📊 크롤링: {crawl_stats.get('count', 0)}개 기사, 0개 제품
   ├ 소스: {crawl_stats.get('source', 'unknown')}
   ├ 요청: {crawl_stats.get('requested', 0)}건
   ├ 수신: {crawl_stats.get('received', 0)}건
   ├ 사용: {crawl_stats.get('count', 0)}건
   └ 이미지: {crawl_stats.get('images', 0)}개

🌐 번역:
   ├ 상태: {translation.get('status', '❓')}
   ├ 엔진: {', '.join(translation.get('engines', []))}
   └ 결과: {translation.get('result', 'Unknown')}

🖼 AI 이미지: {ai_stats.get('total', 0)}개 생성
   ├ DALL-E: {ai_stats.get('dalle', 0)}개
   ├ HuggingFace: {ai_stats.get('hf', 0)}개
   └ Placeholder: {ai_stats.get('placeholder', 0)}개

• WordPress: {wp_status}
  → {wp_url_str}{wp_detail}
• Blogger: {bl_status}
  → {bl_url_str}{bl_detail}

📋 실행 로그:
  • Topic: {topic}
  • Translators: {', '.join(translation.get('engines', [])[:2])}
  • Crawl: {crawl_stats.get('source', 'unknown')} - {crawl_stats.get('count', 0)} articles
  • AI Images: {ai_stats.get('total', 0)} generated
  • Title: {results.get('title', 'Unknown')[:50]}...
  • Translation: {translation.get('chars', 0)} Korean chars
  • Saved: {results.get('saved_file', 'N/A')}
  • WP: {wp_status}{f" ({wp_msg[:100]})" if wp_msg else ""}
  • Blogger: {bl_status}{f" ({bl_msg[:100]})" if bl_msg else ""}
  • Duration: {duration:.1f}s

⏱ Duration: {duration:.1f}s
🔗 {os.getenv('GITHUB_SERVER_URL', 'https://github.com')}/{os.getenv('GITHUB_REPOSITORY', '')}/actions/runs/{os.getenv('GITHUB_RUN_ID', '')}"""

    # 전송
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    data = {
        "chat_id": chat_id,
        "text": message,
        "parse_mode": "HTML" if "<" in message else None,
    }

    resp = requests.post(url, data=data, timeout=30)
    if resp.status_code != 200:
        logger.warning(f"Telegram send failed: {resp.status_code}")


def save_shared_topic(topic: str, articles: list, products: list):
    """Shorts와 공유할 주제 정보 저장"""
    import json
    from pathlib import Path

    if not articles:
        return

    # 첫 번째 기사에서 제품 정보 추출
    article = articles[0]

    goods_kw = article.get("goods_keywords")
    if isinstance(goods_kw, (list, tuple)) and len(goods_kw) >= 2:
        product_name = str(goods_kw[1])[:50]
    elif isinstance(goods_kw, (list, tuple)) and len(goods_kw) == 1:
        product_name = str(goods_kw[0])[:50]
    elif isinstance(goods_kw, str):
        product_name = goods_kw[:50]
    else:
        product_name = ""

    shared_data = {
        "blog_topic": topic,
        "product_name": product_name,
        "search": article.get("goods_keywords", ("", ""))[1] if article.get("goods_keywords") else "",
        "source_url": article.get("url", ""),
        "source_domain": article.get("domain", ""),
        "crawled_at": datetime.now().isoformat(),
        "description": article.get("description", "")[:300] if article.get("description") else "",
        "text_preview": article.get("text_preview", "")[:300] if article.get("text_preview") else "",
        # 영상용 스토리 힌트
        "story_hint": {
            "title": article.get("title", ""),
            "description": article.get("description", "")[:200] if article.get("description") else "",
        }
    }

    # artifacts 폴더에 저장
    artifacts_dir = Path("artifacts")
    artifacts_dir.mkdir(exist_ok=True)

    shared_file = artifacts_dir / "shared_topic.json"
    with open(shared_file, "w", encoding="utf-8") as f:
        json.dump(shared_data, f, ensure_ascii=False, indent=2)

    logger.info(f"[SHARED] Saved: {shared_data['product_name']}")


def format_title(title: str, max_length: int = 250) -> str:
    """제목 포맷팅 - 최대한 자르지 않기"""
    if not title:
        return "Untitled"

    # 🔥 max_length 확대: 200 → 250
    # 이미 짧으면 그대로
    if len(title) <= max_length:
        return title

    # 🔥 자연스러운 위치에서 자르기
    # 우선순위: 콜론(:) > 대시(-) > 쉼표(,) > 공백
    cut_points = []

    for i, char in enumerate(title[:max_length]):
        if char in [':', '—', '–']:
            cut_points.append((i, 1))  # 우선순위 높음
        elif char == '-':
            cut_points.append((i, 2))
        elif char == ',':
            cut_points.append((i, 3))
        elif char == ' ' and i > 100:  # 🔥 최소 100자 이후의 공백 (기존 50 → 100)
            cut_points.append((i, 4))

    if cut_points:
        # 🔥 우선순위 높은 것 중 가장 뒤에 있는 것 선택
        # 최대한 긴 제목 유지
        cut_points.sort(key=lambda x: (x[1], -x[0]))
        best_cut = cut_points[0][0]

        # 🔥 너무 짧게 잘리면 다음 옵션 사용
        if best_cut < 80 and len(cut_points) > 1:
            # 더 긴 위치 찾기
            for pos, priority in cut_points:
                if pos >= 80:
                    best_cut = pos
                    break

        return title[:best_cut].strip()

    # 자를 곳이 없으면 단어 단위로 (최대한 길게)
    words = title[:max_length].split()
    return " ".join(words[:-1]) if len(words) > 1 else title[:max_length]


def format_bilingual_title(en_title: str, kr_title: str) -> str:
    """영문/한글 병기 제목 - 둘 다 최대한 유지"""

    # 🔥 전체 최대 길이 확대
    MAX_TOTAL = 300

    # 영문 먼저 (최대 180자)
    en_clean = format_title(en_title, max_length=180)

    # 한글 (최대 100자)
    kr_clean = format_title(kr_title, max_length=100)

    combined = f"{en_clean} / {kr_clean}"

    # 전체 길이 체크
    if len(combined) > MAX_TOTAL:
        # 한글 먼저 줄이기
        kr_clean = format_title(kr_title, max_length=80)
        combined = f"{en_clean} / {kr_clean}"

    return combined


def main():
    start_time = time.time()
    load_dotenv()

    key_logs = []
    crawl_details = {}
    ai_details = {}
    translation_details = {
        "used": False,
        "provider": "N/A",
        "result": "N/A",
        "error": None,
    }

    results = {
        "topic": None,
        "crawl_stats": {"articles": 0, "products": 0, "ai_images": 0},
        "wordpress": {"success": False, "message": "", "url": None},
        "blogger": {"success": False, "message": "", "url": None},
        "error": None,
        "duration": 0
    }

    final_status = "error"

    # 변수 초기화 (finally에서 사용하기 위해)
    topic = "unknown"
    articles = []
    products = []
    ai_images = []
    title = ""
    wp_success, wp_msg, wp_url = False, "Not attempted", None
    bl_success, bl_msg, bl_url = False, "Not attempted", None
    crawl_failed = False

    try:
        # 1. 주제 선택
        topic = get_today_topic()
        results["topic"] = topic
        key_logs.append(f"Topic: {topic}")
        logger.info(f"📌 Topic: {topic}")

        # 2. 번역기 상태 확인
        try:
            from services.translator import get_available_translators
            available_translators = get_available_translators()
            if available_translators:
                translation_details["used"] = True
                translation_details["provider"] = ", ".join(
                    available_translators[:3])
                translation_details["result"] = "Ready"
                key_logs.append(
                    f"Translators: {', '.join(available_translators[:2])}")
                logger.info(
                    f"🌐 Available translators: {available_translators}")
            else:
                translation_details["result"] = "No providers"
                key_logs.append("Translators: None available")
                logger.warning("🌐 No translators available!")
        except ImportError as e:
            translation_details["error"] = f"Import error"
            key_logs.append(f"Translator import failed")
            logger.warning(f"🌐 Translator import failed: {e}")
        except Exception as e:
            translation_details["error"] = str(e)[:50]
            logger.warning(f"🌐 Translator check failed: {e}")

        # 3. 크롤링
        logger.info("🔍 Starting crawl...")
        try:
            articles, products = crawl_content(topic)
        except Exception as e:
            logger.error(f"Crawl exception: {e}")
            import traceback
            traceback.print_exc()
            articles, products = [], []

        # 3-1. Phase 3: 주제별 데이터 보강 (API enrichment)
        if articles:
            try:
                from crawler.api_enrichment import enrich_articles
                articles = enrich_articles(topic, articles)
                logger.info(f"🔬 Phase 3 enrichment done: {len(articles)} articles")
            except ImportError:
                logger.debug("api_enrichment module not available, skipping")
            except Exception as e:
                logger.warning(f"Phase 3 enrichment failed (non-fatal): {e}")

        # ===== articles가 없으면 플래그 설정 (바로 return 하지 않음!) =====
        if not articles or len(articles) == 0:
            logger.error("❌ No articles crawled!")
            crawl_failed = True
            results["error"] = "No articles crawled"
            key_logs.append("Crawl: FAILED - 0 articles")
            # return 하지 않고 finally로 가서 알림 전송
        else:
            logger.info(f"Crawled {len(articles)} articles")

            # 크롤링 상세 정보
            try:
                from crawler.enhanced_crawler import get_crawl_stats
                crawl_stats = get_crawl_stats()
                crawl_details = {
                    "source": crawl_stats.get("source", "N/A"),
                    "requested": crawl_stats.get("requested", 0),
                    "received": crawl_stats.get("received", 0),
                    "used": len(articles),
                    "images_found": sum(len(art.get("images", [])) + (1 if art.get("og_image") else 0) for art in articles)
                }
            except:
                crawl_details = {
                    "source": "unknown",
                    "requested": 12,
                    "received": len(articles),
                    "used": len(articles),
                    "images_found": sum(len(art.get("images", [])) + (1 if art.get("og_image") else 0) for art in articles)
                }

            key_logs.append(
                f"Crawl: {crawl_details.get('source', 'unknown')} - {len(articles)} articles")
            logger.info(
                f"Crawled {len(articles)} articles from {crawl_details.get('source', 'unknown')}")

            # 크롤링 결과 저장
            try:
                crawl_data = {
                    "date": datetime.now().strftime("%Y-%m-%d"),
                    "topic": topic,
                    "articles": articles[:10],
                    "products": products[:10],
                }
                os.makedirs("artifacts", exist_ok=True)
                with open("artifacts/daily_crawl.json", "w", encoding="utf-8") as f:
                    json.dump(crawl_data, f, ensure_ascii=False, indent=2)
            except Exception as e:
                logger.warning(f"Failed to save crawl data: {e}")

            # 🆕 Shorts와 공유할 주제 정보 저장
            try:
                first_article = articles[0] if articles else {}
                goods_kw = first_article.get("goods_keywords", None)

                # goods_keywords 처리
                product_kr = ""
                product_en = ""

                # goods_keywords 처리 부분
                if goods_kw:
                    if isinstance(goods_kw, (list, tuple)) and len(goods_kw) >= 2:
                        product_kr, product_en = str(
                            goods_kw[0]), str(goods_kw[1])
                    elif isinstance(goods_kw, (list, tuple)) and len(goods_kw) == 1:
                        product_kr = product_en = str(goods_kw[0])
                    elif isinstance(goods_kw, str):
                        product_kr = product_en = goods_kw
                    else:
                        # 🆕 그 외 경우 문자열로 변환
                        product_kr = product_en = str(goods_kw)

                # final_product_name / final_search 초기화 (goods_keywords 결과 기반)
                final_product_name = product_en or product_kr
                final_search = product_en or product_kr

                # 🆕 최종 확인 - 튜플 문자열 제거
                if final_product_name.startswith("(") or final_product_name.startswith("["):
                    # 튜플/리스트 문자열이면 파싱
                    import ast
                    try:
                        parsed = ast.literal_eval(final_product_name)
                        if isinstance(parsed, (list, tuple)) and len(parsed) >= 2:
                            final_product_name = str(parsed[1])  # 영어 버전
                            final_search = str(parsed[1])
                        elif isinstance(parsed, (list, tuple)) and len(parsed) == 1:
                            final_product_name = str(parsed[0])
                            final_search = str(parsed[0])
                    except:
                        pass

                shared_topic = {
                    "date": datetime.now().strftime("%Y-%m-%d"),
                    "blog_topic": topic,
                    # 🆕 제품명 = goods_keywords!
                    "product_name": final_product_name,
                    "product_kr": product_kr,  # 한글 버전도 저장
                    "search": final_search,
                    # 기사 정보
                    "article_title": first_article.get("title", "")[:100],
                    "source_url": first_article.get("url", ""),
                    "source_domain": first_article.get("domain", ""),
                    "description": first_article.get("description", "")[:500] if first_article.get("description") else "",
                    "text_preview": first_article.get("text", "")[:800] if first_article.get("text") else "",
                    "author": first_article.get("author", ""),
                    "director": first_article.get("director", ""),
                    "genre": first_article.get("genre", ""),
                }

                with open("artifacts/shared_topic.json", "w", encoding="utf-8") as f:
                    json.dump(shared_topic, f, ensure_ascii=False, indent=2)

                logger.info(f"📦 Saved shared_topic:")
                logger.info(f"   - product_name: {final_product_name}")
                logger.info(f"   - search: {final_search}")
                logger.info(f"   - goods_keywords: {goods_kw}")
                logger.info(
                    f"   - article: {first_article.get('title', '')[:40]}...")

            except Exception as e:
                logger.warning(f"Failed to save shared_topic: {e}")
                import traceback
                traceback.print_exc()

            results["crawl_stats"]["articles"] = len(articles)
            results["crawl_stats"]["products"] = len(products)

            # 4. AI 이미지 생성 (기사 정보 전달)
            logger.info("🎨 Generating AI images...")
            ai_images = generate_ai_images(topic, 6, articles)
            results["crawl_stats"]["ai_images"] = len(ai_images)
            key_logs.append(f"AI Images: {len(ai_images)} generated")

            placeholder_count = sum(
                1 for img in ai_images if "placeholder" in str(img).lower())
            ai_details = {
                "dalle_success": len(ai_images) - placeholder_count,
                "hf_success": 0,
                "placeholder_used": placeholder_count
            }

            # 5. 콘텐츠 빌드
            logger.info("📝 Building content...")
            title, html, featured_image = build_content(
                topic, articles, products, ai_images)
            key_logs.append(f"Title: {title[:50]}...")

            # 번역 결과 확인
            korean_count = len(re.findall(r'[가-힣]', html))
            if korean_count > 100:
                translation_details["result"] = f"Success ({korean_count} chars)"
                key_logs.append(f"Translation: {korean_count} Korean chars")
            else:
                translation_details["result"] = f"Limited ({korean_count} chars)"
                key_logs.append(f"Translation: Limited - {korean_count} chars")

            # 6. HTML 저장
            filepath = save_html(html, topic)
            key_logs.append(f"Saved: {filepath}")

            # 7. WordPress 게시
            logger.info("📤 Posting to WordPress...")
            wp_result = post_to_wordpress(title, html, featured_image)

            if wp_result is None:
                logger.error("WordPress: post_to_wordpress returned None!")
                wp_success, wp_msg, wp_url = False, "Function returned None", None
            else:
                wp_success, wp_msg, wp_url = wp_result

            results["wordpress"] = {
                "success": wp_success, "message": wp_msg, "url": wp_url}
            key_logs.append(f"WP: {'✅' if wp_success else '❌'} {wp_msg}")

            if wp_success:
                logger.info(f"WordPress: ✅ {wp_msg}")
            else:
                logger.error(f"WordPress: ❌ {wp_msg}")

            # 8. Blogger 포스팅
            logger.info("📤 Posting to Blogger...")
            bl_success, bl_msg, bl_url = post_to_blogger(title, html)
            results["blogger"] = {"success": bl_success,
                                  "message": bl_msg, "url": bl_url}
            key_logs.append(f"Blogger: {'✅' if bl_success else '❌'} {bl_msg}")
            logger.info(f"Blogger: {'✅' if bl_success else '❌'} {bl_msg}")

            # 9. 네이버 카페 게시 (선택적 — 환경변수 설정 시에만)
            nc_success, nc_msg, nc_url = False, "Not attempted", None
            try:
                from publishers.naver_cafe import post_to_naver_cafe
                nc_success, nc_msg, nc_url = post_to_naver_cafe(title, html)
                results["naver_cafe"] = {"success": nc_success, "message": nc_msg, "url": nc_url}
                key_logs.append(f"NaverCafe: {'✅' if nc_success else '❌'} {nc_msg}")
                logger.info(f"NaverCafe: {'✅' if nc_success else '❌'} {nc_msg}")
            except ImportError:
                logger.debug("publishers.naver_cafe not available, skipping")
            except Exception as e:
                logger.warning(f"NaverCafe post failed (non-fatal): {e}")

            if wp_success or bl_success or nc_success:
                final_status = "success"

    except Exception as e:
        logger.exception(f"Fatal error: {e}")
        results["error"] = str(e)
        key_logs.append(f"ERROR: {str(e)[:100]}")

    finally:
        duration = time.time() - start_time
        results["duration"] = duration
        key_logs.append(f"Duration: {duration:.1f}s")
        logger.info(f"⏱ Duration: {duration:.1f}s")

        # ===== 알림 전송 (항상 실행!) =====
        try:
            # 크롤 통계 가져오기
            try:
                from crawler.enhanced_crawler import get_crawl_stats
                actual_crawl_stats = get_crawl_stats()
            except:
                actual_crawl_stats = {"source": "unknown",
                                      "requested": 0, "received": 0}

            # 번역 엔진 가져오기
            try:
                from services.translator import get_used_engines
                used_engines = get_used_engines()
            except:
                used_engines = ["N/A"]

            # 성공/실패 판단
            if crawl_failed:
                _success = False
                _title = f"❌ {topic} - Crawl Failed"
            else:
                _success = (wp_success or bl_success)
                _title = title if title else f"{topic} Daily"

            results_for_notification = {
                "success": _success,
                "title": _title,
                "saved_file": f"out/{topic}_{datetime.now().strftime('%Y%m%d')}.html",
                "crawl_stats": {
                    "source": actual_crawl_stats.get("source", "unknown"),
                    "requested": actual_crawl_stats.get("requested", 0),
                    "received": actual_crawl_stats.get("received", 0),
                    "count": len(articles),
                    "images": sum(len(a.get("images", [])) for a in articles) if articles else 0,
                },
                "translation": {
                    "status": "✅ 사용" if translation_details.get("used") else "❌ 미사용",
                    "engines": used_engines if used_engines else ["N/A"],
                    "result": translation_details.get("result", "N/A"),
                    "chars": 0,
                },
                "ai_stats": {
                    "total": len(ai_images),
                    "dalle": ai_details.get("dalle_success", len(ai_images)),
                    "hf": ai_details.get("hf_success", 0),
                    "placeholder": ai_details.get("placeholder_used", 0),
                },
                "wordpress": {
                    "status": "✅ Success" if wp_success else "❌ Failed",
                    "url": wp_url,
                    "message": wp_msg,
                },
                "blogger": {
                    "status": "✅ Success" if bl_success else "❌ Failed",
                    "url": bl_url,
                    "message": bl_msg,
                },
                "duration": duration,
                "error": results.get("error"),
            }

            # 크롤링 실패 시 특별 메시지 추가
            if crawl_failed:
                results_for_notification["crawl_stats"]["source"] = "FAILED"
                results_for_notification["crawl_stats"]["count"] = 0

            send_notifications(results_for_notification, topic)
            logger.info("✅ 알림 전송 완료")

        except Exception as e:
            logger.error(f"Notification failed: {e}")
            import traceback
            traceback.print_exc()

        # 최종 상태 출력
        if final_status == "success":
            logger.info("🎉 Deployment completed!")
        else:
            logger.error("💥 Deployment failed!")
            sys.exit(1)


if __name__ == "__main__":
    main()
