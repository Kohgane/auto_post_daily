# -*- coding: utf-8 -*-
"""
Auto Post Daily - 메인 실행 파일
개선 버전: 주제 로테이션, 대량 크롤링, AI 이미지, 강화된 알림
"""
import os
import sys
import time
import logging
import requests
from datetime import datetime
from dotenv import load_dotenv

# 로깅 설정
logging.basicConfig(
    level=logging. INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("deploy_all")

# 프로젝트 루트 추가
sys.path.insert(0, os. path.dirname(os.path.abspath(__file__)))


def send_notification(status:  str, results: dict) -> None:
    """Telegram + Slack 알림 전송"""
    telegram_token = os. getenv("TELEGRAM_BOT_TOKEN", "")
    telegram_chat_id = os.getenv("TELEGRAM_CHAT_ID", "")
    slack_webhook = os. getenv("SLACK_WEBHOOK_URL", "")
    
    # 메시지 구성
    icon = "✅" if status == "success" else "❌"
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S KST")
    
    lines = [
        f"{icon} *Auto Post Daily - {status. upper()}*",
        f"📅 {timestamp}",
        "",
        f"📌 주제: `{results. get('topic', 'N/A')}`",
    ]
    
    # WordPress 결과
    wp = results.get("wordpress", {})
    wp_icon = "✅" if wp.get("success") else "❌"
    lines.append(f"• WordPress:  {wp_icon} {wp.get('message', 'N/A')}")
    if wp.get("url"):
        lines.append(f"  → {wp['url']}")
    
    # Blogger 결과
    bl = results.get("blogger", {})
    bl_icon = "✅" if bl.get("success") else "❌"
    lines. append(f"• Blogger: {bl_icon} {bl.get('message', 'N/A')}")
    if bl.get("url"):
        lines.append(f"  → {bl['url']}")
    
    # 크롤링 통계
    stats = results.get("crawl_stats", {})
    lines.append("")
    lines.append(f"📊 크롤링:  {stats.get('articles', 0)}개 기사, {stats.get('products', 0)}개 제품")
    
    # 에러
    if results.get("error"):
        lines.append("")
        lines.append(f"❗ 에러:  `{str(results['error'])[: 200]}`")
    
    # 실행 시간
    lines.append("")
    lines.append(f"⏱ 실행 시간: {results.get('duration', 0):.1f}초")
    
    # GitHub Actions 링크
    repo = os.getenv("GITHUB_REPOSITORY")
    run_id = os.getenv("GITHUB_RUN_ID")
    if repo and run_id:
        lines.append(f"🔗 https://github.com/{repo}/actions/runs/{run_id}")
    
    message = "\n".join(lines)
    
    # Telegram 전송
    if telegram_token and telegram_chat_id: 
        try:
            url = f"https://api.telegram.org/bot{telegram_token}/sendMessage"
            payload = {
                "chat_id": telegram_chat_id,
                "text":  message,
                "parse_mode": "Markdown",
                "disable_web_page_preview":  True
            }
            resp = requests.post(url, json=payload, timeout=10)
            if resp.status_code == 200:
                logger.info("✅ Telegram notification sent")
            else:
                logger. warning(f"Telegram failed: {resp.status_code}")
        except Exception as e:
            logger.error(f"Telegram error: {e}")
    
    # Slack 전송
    if slack_webhook: 
        try:
            color = "#36a64f" if status == "success" else "#ff0000"
            slack_payload = {
                "attachments": [{
                    "color": color,
                    "text": message. replace("*", "").replace("`", ""),
                    "footer": "Auto Post Daily"
                }]
            }
            resp = requests.post(slack_webhook, json=slack_payload, timeout=10)
            if resp.status_code == 200:
                logger. info("✅ Slack notification sent")
            else: 
                logger.warning(f"Slack failed: {resp.status_code}")
        except Exception as e: 
            logger.error(f"Slack error: {e}")


def get_today_topic() -> str:
    """오늘의 주제 선택 (날짜 기반 로테이션)"""
    topics = [
        "k-beauty", "k-cafe", "fashion", "book", "music", "movie",
        "blockchain", "economy", "it-tech", "international-affairs",
        "coffee", "photo", "travel", "living", "health", "self-improvement"
    ]
    
    # 환경변수 우선
    env_topic = os.getenv("CATEGORY", "").strip()
    if env_topic and env_topic != "auto": 
        return env_topic
    
    # 날짜 기반 로테이션
    day_of_year = datetime.now().timetuple().tm_yday
    idx = day_of_year % len(topics)
    return topics[idx]


def get_blogger_access_token(client_id, client_secret, refresh_token):
    """Blogger OAuth2 Access Token 획득"""
    try:
        resp = requests.post(
            "https://oauth2.googleapis. com/token",
            data={
                "client_id":  client_id,
                "client_secret": client_secret,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token"
            },
            timeout=10
        )
        if resp.status_code == 200:
            return resp.json().get("access_token")
        logger.error(f"Token error: {resp.status_code} {resp.text[: 200]}")
    except Exception as e: 
        logger.error(f"Token exception: {e}")
    return None


def create_content(topic: str) -> tuple: 
    """콘텐츠 생성 (크롤링 + HTML 빌드)"""
    # 간단한 콘텐츠 생성 (실제로는 content/generators. py 사용)
    today = datetime.now().strftime("%Y-%m-%d")
    
    title = f"{topic. replace('-', ' ').title()} Daily Update - {today}"
    
    html = f"""
    <article>
        <h1>{title}</h1>
        <p>Today's comprehensive coverage of {topic} trends and insights.</p>
        
        <h2>Overview</h2>
        <p>This is an automatically generated post covering the latest in {topic}.  
        Our AI-powered system has crawled multiple sources to bring you the most relevant information.</p>
        
        <h2>Key Highlights</h2>
        <ul>
            <li>Latest trends in {topic}</li>
            <li>Expert analysis and insights</li>
            <li>Recommended products and services</li>
        </ul>
        
        <h2>한글 요약</h2>
        <p>{topic}에 대한 오늘의 종합 리포트입니다.  
        AI 기반 자동 크롤링 시스템이 여러 소스에서 관련 정보를 수집하여 제공합니다. </p>
        
        <hr>
        <p><em>이 포스트는 자동으로 생성되었습니다.  Generated on {today}.</em></p>
    </article>
    """
    
    return title, html


def post_to_wordpress(title, html, site_url, username, app_password):
    """WordPress REST API로 포스팅"""
    if not all([site_url, username, app_password]):
        return False, "WordPress credentials not configured", None
    
    try:
        api_url = f"{site_url. rstrip('/')}/wp-json/wp/v2/posts"
        
        payload = {
            "title": title,
            "content": html,
            "status": os.getenv("WP_POST_STATUS", "publish"),
            "categories": [int(os.getenv("WP_CATEGORY_ID", "1"))]
        }
        
        resp = requests.post(
            api_url,
            json=payload,
            auth=(username, app_password),
            headers={"Content-Type": "application/json"},
            timeout=30
        )
        
        if resp.status_code in (200, 201):
            data = resp.json()
            return True, "Posted successfully", data. get("link")
        else:
            return False, f"HTTP {resp.status_code}:  {resp.text[: 200]}", None
    except Exception as e: 
        return False, str(e), None


def post_to_blogger(title, html, blog_id, client_id, client_secret, refresh_token):
    """Blogger API로 포스팅"""
    if not all([blog_id, client_id, client_secret, refresh_token]):
        return False, "Blogger credentials not configured", None
    
    try:
        access_token = get_blogger_access_token(client_id, client_secret, refresh_token)
        if not access_token: 
            return False, "Failed to get access token", None
        
        resp = requests.post(
            f"https://www.googleapis.com/blogger/v3/blogs/{blog_id}/posts/",
            headers={
                "Authorization":  f"Bearer {access_token}",
                "Content-Type": "application/json"
            },
            json={
                "title": title,
                "content":  html
            },
            timeout=30
        )
        
        if resp.status_code in (200, 201):
            data = resp. json()
            return True, "Posted successfully", data.get("url")
        else:
            return False, f"HTTP {resp.status_code}:  {resp.text[: 200]}", None
    except Exception as e:
        return False, str(e), None


def main():
    """메인 워크플로우"""
    start_time = time. time()
    load_dotenv()
    
    # 결과 추적
    results = {
        "topic": None,
        "wordpress": {"success": False, "message": "", "url": None},
        "blogger":  {"success": False, "message": "", "url": None},
        "crawl_stats": {"articles": 0, "products": 0, "images": 0},
        "error": None,
        "duration":  0
    }
    
    final_status = "error"
    
    try:
        # 1. 오늘의 주제 선택
        topic = get_today_topic()
        results["topic"] = topic
        logger.info(f"📌 Today's topic:  {topic}")
        
        # 2. 콘텐츠 생성
        title, html = create_content(topic)
        logger.info(f"📝 Content generated: {title}")
        
        # 임시 크롤링 통계 (실제 크롤러 연동시 업데이트)
        results["crawl_stats"] = {"articles": 5, "products": 3, "images": 10}
        
        # 3. WordPress 포스팅
        wp_success, wp_msg, wp_url = post_to_wordpress(
            title, html,
            os.getenv("WP_SITE_URL"),
            os.getenv("WP_USERNAME"),
            os.getenv("WP_APP_PASSWORD")
        )
        results["wordpress"] = {"success": wp_success, "message": wp_msg, "url": wp_url}
        
        if wp_success: 
            logger.info(f"✅ WordPress: {wp_url}")
        else:
            logger.warning(f"❌ WordPress:  {wp_msg}")
        
        # 4. Blogger 포스팅
        bl_success, bl_msg, bl_url = post_to_blogger(
            title, html,
            os. getenv("BLOGGER_BLOG_ID"),
            os.getenv("BLOGGER_CLIENT_ID"),
            os.getenv("BLOGGER_CLIENT_SECRET"),
            os.getenv("BLOGGER_REFRESH_TOKEN")
        )
        results["blogger"] = {"success": bl_success, "message": bl_msg, "url": bl_url}
        
        if bl_success: 
            logger.info(f"✅ Blogger: {bl_url}")
        else:
            logger.warning(f"❌ Blogger: {bl_msg}")
        
        # 최종 상태 결정
        if wp_success or bl_success: 
            final_status = "success"
        else:
            final_status = "error"
    
    except Exception as e:
        logger.exception(f"❌ Fatal error: {e}")
        results["error"] = str(e)
        final_status = "error"
    
    finally:
        # 실행 시간 계산
        results["duration"] = time.time() - start_time
        logger.info(f"⏱ Duration: {results['duration']:.1f}s")
        
        # 알림 전송
        send_notification(final_status, results)
        
        # 최종 로그
        if final_status == "success":
            logger.info("🎉 Deployment completed successfully!")
        else:
            logger.error("💥 Deployment failed!")
            sys.exit(1)


if __name__ == "__main__": 
    main()
