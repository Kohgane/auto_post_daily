# -*- coding: utf-8 -*-
"""
Auto Post Daily - 메인 실행 파일 (풍성한 콘텐츠 + 핵심 로그 알림)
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


def crawl_content(topic: str):
    """크롤링 수행"""
    try:
        from crawler.enhanced_crawler import crawl_for_topic
        articles, products = crawl_for_topic(topic)
        logger.info(f"Crawled {len(articles)} articles, {len(products)} products")
        return articles, products
    except Exception as e: 
        logger.warning(f"Crawling failed: {e}")
        return [], []


def generate_ai_images(topic: str, count: int = 6):
    """AI 이미지 생성"""
    try:
        from services.ai_image import generate_topic_images
        keywords = [topic, "trending", "featured", "best", "review", "guide"]
        images = generate_topic_images(topic, keywords, count)
        logger.info(f"Generated {len(images)} AI images")
        return images
    except Exception as e:
        logger. warning(f"AI image generation failed: {e}")
        return []


def build_content(topic: str, articles: list, products: list, ai_images: list):
    """콘텐츠 빌드"""
    try:
        from content.post_builder import build_rich_post
        title, html = build_rich_post(topic, articles, products, ai_images)
        logger.info(f"Built rich post: {title}")
        return title, html
    except Exception as e:
        logger.warning(f"Rich post build failed, using fallback: {e}")
        today = datetime.now().strftime("%Y-%m-%d")
        topic_name = topic. replace("-", " ").title()
        title = f"{topic_name} Daily Update - {today}"
        html = f"""
        <article>
            <h1>{title}</h1>
            <p>Today's {topic} update. </p>
            <h2>한글 요약</h2>
            <p>{topic}에 대한 오늘의 리포트입니다. </p>
        </article>
        """
        return title, html


def save_html(html: str, topic: str):
    """HTML 파일 저장"""
    os.makedirs("out", exist_ok=True)
    today = datetime.now().strftime("%Y%m%d")
    filepath = f"out/{topic}_{today}. html"
    with open(filepath, "w", encoding="utf-8") as f:
        f. write(html)
    logger.info(f"Saved:  {filepath}")
    return filepath


def post_to_wordpress(title: str, html: str):
    """WordPress 포스팅"""
    site_url = os.getenv("WP_SITE_URL", "").strip()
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
            timeout=60
        )
        
        if resp. status_code in (200, 201):
            data = resp.json()
            return True, "Success", data. get("link")
        else:
            return False, f"HTTP {resp.status_code}:  {resp.text[: 200]}", None
    except Exception as e:
        return False, str(e), None


def post_to_blogger(title: str, html: str):
    """Blogger 포스팅"""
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
        # Access Token
        token_resp = requests.post(
            "https://oauth2.googleapis.com/token",
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "refresh_token":  refresh_token,
                "grant_type": "refresh_token"
            },
            timeout=15
        )
        
        if token_resp.status_code != 200:
            return False, f"Token error: {token_resp.text[: 200]}", None
        
        access_token = token_resp.json().get("access_token")
        if not access_token: 
            return False, "No access token", None
        
        # Post
        resp = requests.post(
            f"https://www.googleapis.com/blogger/v3/blogs/{blog_id}/posts/",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type":  "application/json"
            },
            json={"title": title, "content": html},
            timeout=60
        )
        
        if resp. status_code in (200, 201):
            data = resp.json()
            return True, "Success", data.get("url")
        else:
            return False, f"HTTP {resp.status_code}:  {resp.text[: 200]}", None
    except Exception as e:
        return False, str(e), None


def send_notification(status: str, results: dict, logs: list):
    """알림 전송 (핵심 로그 포함)"""
    telegram_token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    telegram_chat_id = os.getenv("TELEGRAM_CHAT_ID", "")
    slack_webhook = os.getenv("SLACK_WEBHOOK_URL", "")
    
    icon = "✅" if status == "success" else "❌"
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    lines = [
        f"{icon} Auto Post Daily - {status.upper()}",
        f"📅 {timestamp}",
        f"📌 주제: {results.get('topic', 'N/A')}",
        "",
    ]
    
    # 크롤링 통계
    stats = results.get("crawl_stats", {})
    lines.append(f"📊 크롤링:  {stats.get('articles', 0)}개 기사, {stats.get('products', 0)}개 제품")
    lines.append(f"🖼 AI 이미지:  {stats.get('ai_images', 0)}개 생성")
    lines.append("")
    
    # WordPress 결과
    wp = results.get("wordpress", {})
    wp_icon = "✅" if wp.get("success") else "❌"
    lines.append(f"• WordPress: {wp_icon} {wp.get('message', '')}")
    if wp.get("url"):
        lines.append(f"  → {wp['url']}")
    
    # Blogger 결과
    bl = results.get("blogger", {})
    bl_icon = "✅" if bl.get("success") else "❌"
    lines.append(f"• Blogger: {bl_icon} {bl.get('message', '')}")
    if bl.get("url"):
        lines.append(f"  → {bl['url']}")
    
    # 핵심 로그 추가
    if logs:
        lines.append("")
        lines.append("📋 핵심 로그:")
        for log in logs[-10:]: 
            lines.append(f"  • {log}")
    
    # 에러
    if results.get("error"):
        lines.append("")
        lines.append(f"❗ Error: {str(results['error'])[: 200]}")
    
    # 실행 시간
    duration = results.get('duration', 0)
    lines.append("")
    lines.append(f"⏱ Duration: {duration:.1f}s")
    
    # GitHub Actions 링크
    repo = os.getenv("GITHUB_REPOSITORY")
    run_id = os.getenv("GITHUB_RUN_ID")
    if repo and run_id: 
        lines.append(f"🔗 https://github.com/{repo}/actions/runs/{run_id}")
    
    message = "\n".join(lines)
    
    # Telegram
    if telegram_token and telegram_chat_id:
        try: 
            requests.post(
                f"https://api.telegram.org/bot{telegram_token}/sendMessage",
                json={
                    "chat_id": telegram_chat_id,
                    "text": message,
                    "disable_web_page_preview":  True
                },
                timeout=10
            )
            logger.info("Telegram sent")
        except Exception as e:
            logger.error(f"Telegram error:  {e}")
    
    # Slack
    if slack_webhook:
        try:
            requests.post(slack_webhook, json={"text": message}, timeout=10)
            logger.info("Slack sent")
        except Exception as e:
            logger.error(f"Slack error: {e}")


def main():
    """메인 실행"""
    start_time = time.time()
    load_dotenv()
    
    # 핵심 로그 수집
    key_logs = []
    
    results = {
        "topic": None,
        "crawl_stats": {"articles": 0, "products": 0, "ai_images":  0},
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
        key_logs.append(f"Topic: {topic}")
        logger.info(f"📌 Topic: {topic}")
        
        # 2. 크롤링
        logger.info("🔍 Starting crawl...")
        articles, products = crawl_content(topic)
        results["crawl_stats"]["articles"] = len(articles)
        results["crawl_stats"]["products"] = len(products)
        key_logs.append(f"Crawl: {len(articles)} articles, {len(products)} products")
        
        # 3. AI 이미지 생성
        logger.info("🎨 Generating AI images...")
        ai_images = generate_ai_images(topic, count=6)
        results["crawl_stats"]["ai_images"] = len(ai_images)
        key_logs.append(f"AI Images: {len(ai_images)} generated")
        
        # 4. 콘텐츠 빌드
        logger.info("📝 Building content...")
        title, html = build_content(topic, articles, products, ai_images)
        key_logs.append(f"Title: {title[:50]}...")
        
        # 5. HTML 저장
        filepath = save_html(html, topic)
        key_logs.append(f"Saved: {filepath}")
        
        # 6. WordPress 포스팅
        logger.info("📤 Posting to WordPress...")
        wp_success, wp_msg, wp_url = post_to_wordpress(title, html)
        results["wordpress"] = {"success": wp_success, "message": wp_msg, "url": wp_url}
        key_logs.append(f"WP: {'✅' if wp_success else '❌'} {wp_msg}")
        logger.info(f"WordPress: {'✅' if wp_success else '❌'} {wp_msg}")
        
        # 7. Blogger 포스팅
        logger.info("📤 Posting to Blogger...")
        bl_success, bl_msg, bl_url = post_to_blogger(title, html)
        results["blogger"] = {"success": bl_success, "message": bl_msg, "url": bl_url}
        key_logs.append(f"Blogger: {'✅' if bl_success else '❌'} {bl_msg}")
        logger.info(f"Blogger: {'✅' if bl_success else '❌'} {bl_msg}")
        
        # 성공 여부
        if wp_success or bl_success:
            final_status = "success"
    
    except Exception as e:
        logger.exception(f"Fatal error: {e}")
        results["error"] = str(e)
        key_logs.append(f"ERROR: {str(e)[:100]}")
    
    finally:
        # 실행 시간 계산
        duration = time.time() - start_time
        results["duration"] = duration
        key_logs.append(f"Duration: {duration:.1f}s")
        logger.info(f"⏱ Duration: {duration:.1f}s")
        
        # 핵심 로그 포함 알림 전송 (성공이든 실패든)
        send_notification(final_status, results, key_logs)
        
        if final_status == "success":
            logger.info("🎉 Deployment completed!")
        else: 
            logger.error("💥 Deployment failed!")
            sys.exit(1)


if __name__ == "__main__": 
    main()
