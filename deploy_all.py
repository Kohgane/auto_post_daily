# -*- coding: utf-8 -*-
"""
Auto Post Daily - 메인 실행 파일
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
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("deploy_all")

# 프로젝트 루트 추가
sys.path.insert(0, os. path.dirname(os.path.abspath(__file__)))


def get_today_topic() -> str:
    """오늘의 주제 선택"""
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


def create_content(topic: str) -> tuple: 
    """콘텐츠 생성"""
    today = datetime.now().strftime("%Y-%m-%d")
    title = f"{topic. replace('-', ' ').title()} Daily Update - {today}"
    
    html = f"""
    <article>
        <h1>{title}</h1>
        <p>Today's comprehensive coverage of {topic} trends and insights.</p>
        
        <h2>Overview</h2>
        <p>This is an automatically generated post covering the latest in {topic}.</p>
        
        <h2>Key Highlights</h2>
        <ul>
            <li>Latest trends in {topic}</li>
            <li>Expert analysis and insights</li>
            <li>Recommended products and services</li>
        </ul>
        
        <h2>한글 요약</h2>
        <p>{topic}에 대한 오늘의 종합 리포트입니다.</p>
        
        <hr>
        <p><em>Generated on {today}</em></p>
    </article>
    """
    return title, html


def post_to_wordpress(title, html):
    """WordPress REST API 포스팅"""
    site_url = os. getenv("WP_SITE_URL", "").strip()
    username = os.getenv("WP_USERNAME", "").strip()
    app_password = os. getenv("WP_APP_PASSWORD", "").strip()
    
    if not all([site_url, username, app_password]):
        missing = []
        if not site_url:  missing.append("WP_SITE_URL")
        if not username: missing. append("WP_USERNAME")
        if not app_password:  missing.append("WP_APP_PASSWORD")
        return False, f"Missing:  {', '.join(missing)}", None
    
    try:
        api_url = f"{site_url. rstrip('/')}/wp-json/wp/v2/posts"
        payload = {
            "title": title,
            "content": html,
            "status": os.getenv("WP_POST_STATUS", "publish"),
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
            return True, "Success", data. get("link")
        else:
            return False, f"HTTP {resp.status_code}:  {resp.text[: 200]}", None
    except Exception as e: 
        return False, str(e), None


def post_to_blogger(title, html):
    """Blogger API 포스팅"""
    blog_id = os.getenv("BLOGGER_BLOG_ID", "").strip()
    client_id = os. getenv("BLOGGER_CLIENT_ID", "").strip()
    client_secret = os.getenv("BLOGGER_CLIENT_SECRET", "").strip()
    refresh_token = os. getenv("BLOGGER_REFRESH_TOKEN", "").strip()
    
    if not all([blog_id, client_id, client_secret, refresh_token]):
        missing = []
        if not blog_id: missing.append("BLOGGER_BLOG_ID")
        if not client_id: missing.append("BLOGGER_CLIENT_ID")
        if not client_secret: missing.append("BLOGGER_CLIENT_SECRET")
        if not refresh_token:  missing.append("BLOGGER_REFRESH_TOKEN")
        return False, f"Missing: {', '.join(missing)}", None
    
    try:
        # Access Token 획득
        token_resp = requests.post(
            "https://oauth2.googleapis.com/token",
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token"
            },
            timeout=10
        )
        
        if token_resp.status_code != 200:
            return False, f"Token error: {token_resp.text[: 200]}", None
        
        access_token = token_resp.json().get("access_token")
        if not access_token: 
            return False, "No access token in response", None
        
        # 포스트 작성
        resp = requests.post(
            f"https://www.googleapis.com/blogger/v3/blogs/{blog_id}/posts/",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type":  "application/json"
            },
            json={"title": title, "content": html},
            timeout=30
        )
        
        if resp. status_code in (200, 201):
            data = resp.json()
            return True, "Success", data.get("url")
        else:
            return False, f"HTTP {resp.status_code}:  {resp.text[: 200]}", None
    except Exception as e:
        return False, str(e), None


def send_notification(status: str, results: dict):
    """Telegram + Slack 알림"""
    telegram_token = os. getenv("TELEGRAM_BOT_TOKEN", "")
    telegram_chat_id = os.getenv("TELEGRAM_CHAT_ID", "")
    slack_webhook = os. getenv("SLACK_WEBHOOK_URL", "")
    
    icon = "✅" if status == "success" else "❌"
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    lines = [
        f"{icon} Auto Post Daily - {status.upper()}",
        f"📅 {timestamp}",
        f"📌 주제: {results. get('topic', 'N/A')}",
        "",
    ]
    
    wp = results.get("wordpress", {})
    lines.append(f"• WordPress: {'✅' if wp.get('success') else '❌'} {wp.get('message', '')}")
    if wp.get("url"):
        lines.append(f"  → {wp['url']}")
    
    bl = results. get("blogger", {})
    lines.append(f"• Blogger: {'✅' if bl. get('success') else '❌'} {bl.get('message', '')}")
    if bl.get("url"):
        lines.append(f"  → {bl['url']}")
    
    if results.get("error"):
        lines.append(f"\n❗ Error: {str(results['error'])[: 200]}")
    
    lines.append(f"\n⏱ Duration: {results.get('duration', 0):.1f}s")
    
    repo = os.getenv("GITHUB_REPOSITORY")
    run_id = os. getenv("GITHUB_RUN_ID")
    if repo and run_id: 
        lines.append(f"🔗 https://github.com/{repo}/actions/runs/{run_id}")
    
    message = "\n".join(lines)
    
    # Telegram
    if telegram_token and telegram_chat_id:
        try:
            requests.post(
                f"https://api.telegram.org/bot{telegram_token}/sendMessage",
                json={"chat_id":  telegram_chat_id, "text": message},
                timeout=10
            )
            logger.info("Telegram sent")
        except Exception as e:
            logger.error(f"Telegram error:  {e}")
    
    # Slack
    if slack_webhook:
        try:
            requests. post(
                slack_webhook,
                json={"text":  message},
                timeout=10
            )
            logger.info("Slack sent")
        except Exception as e:
            logger.error(f"Slack error: {e}")


def main():
    """메인 실행"""
    start_time = time.time()
    load_dotenv()
    
    results = {
        "topic":  None,
        "wordpress": {"success": False, "message": "", "url": None},
        "blogger":  {"success": False, "message": "", "url": None},
        "error": None,
        "duration": 0
    }
    
    final_status = "error"
    
    try:
        # 1. 주제 선택
        topic = get_today_topic()
        results["topic"] = topic
        logger.info(f"📌 Topic: {topic}")
        
        # 2. 콘텐츠 생성
        title, html = create_content(topic)
        logger.info(f"📝 Content:  {title}")
        
        # 3. WordPress
        wp_success, wp_msg, wp_url = post_to_wordpress(title, html)
        results["wordpress"] = {"success": wp_success, "message":  wp_msg, "url": wp_url}
        logger. info(f"WordPress: {'✅' if wp_success else '❌'} {wp_msg}")
        
        # 4. Blogger
        bl_success, bl_msg, bl_url = post_to_blogger(title, html)
        results["blogger"] = {"success": bl_success, "message": bl_msg, "url": bl_url}
        logger.info(f"Blogger: {'✅' if bl_success else '❌'} {bl_msg}")
        
        # 성공 여부
        if wp_success or bl_success: 
            final_status = "success"
    
    except Exception as e:
        logger.exception(f"Fatal error: {e}")
        results["error"] = str(e)
    
    finally:
        results["duration"] = time.time() - start_time
        logger.info(f"⏱ Duration: {results['duration']:.1f}s")
        
        send_notification(final_status, results)
        
        if final_status == "success":
            logger. info("🎉 Deployment completed!")
        else: 
            logger.error("💥 Deployment failed!")
            sys.exit(1)


if __name__ == "__main__":
    main()
