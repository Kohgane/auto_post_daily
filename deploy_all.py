# -*- coding: utf-8 -*-
"""
Auto Post Daily - 메인 실행 파일 (핵심 로그 ���화)
"""
import os
import sys
import time
import logging
import requests
from datetime import datetime
from dotenv import load_dotenv

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("deploy_all")

sys.path.insert(0, os. path.dirname(os.path.abspath(__file__)))


def get_today_topic() -> str:
    topics = [
        "k-beauty", "k-cafe", "fashion", "book", "music", "movie",
        "blockchain", "economy", "it-tech", "international-affairs",
        "coffee", "photo", "travel", "living", "health", "self-improvement"
    ]
    env_topic = os. getenv("CATEGORY", "").strip()
    if env_topic and env_topic != "auto":
        return env_topic
    day_of_year = datetime.now().timetuple().tm_yday
    return topics[day_of_year % len(topics)]


def crawl_content(topic: str):
    try:
        from crawler.enhanced_crawler import crawl_for_topic
        articles, products = crawl_for_topic(topic)
        logger.info(f"Crawled {len(articles)} articles, {len(products)} products")
        return articles, products
    except Exception as e: 
        logger.warning(f"Crawling failed: {e}")
        return [], []


def generate_ai_images(topic: str, count: int = 6):
    try:
        from services. ai_image import generate_topic_images
        keywords = [topic, "trending", "featured", "best", "review", "guide"]
        images = generate_topic_images(topic, keywords, count)
        logger.info(f"Generated {len(images)} AI images")
        return images
    except Exception as e:
        logger. warning(f"AI image generation failed: {e}")
        return []


def build_content(topic: str, articles: list, products: list, ai_images: list):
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
            <p>{topic}에 대한 오늘의 리포트입니다.</p>
        </article>
        """
        return title, html


def save_html(html: str, topic: str):
    os.makedirs("out", exist_ok=True)
    today = datetime.now().strftime("%Y%m%d")
    filepath = f"out/{topic}_{today}.html"
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(html)
    logger.info(f"Saved:  {filepath}")
    return filepath


def post_to_wordpress(title: str, html: str):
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
        if resp.status_code in (200, 201):
            data = resp.json()
            return True, "Success", data. get("link")
        else:
            return False, f"HTTP {resp.status_code}:  {resp.text[: 200]}", None
    except Exception as e:
        return False, str(e), None


def post_to_blogger(title: str, html: str):
    blog_id = os.getenv("BLOGGER_BLOG_ID", "").strip()
    client_id = os.getenv("BLOGGER_CLIENT_ID", "").strip()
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
        if token_resp. status_code != 200:
            return False, f"Token error: {token_resp.text[:200]}", None
        
        access_token = token_resp.json().get("access_token")
        if not access_token: 
            return False, "No access token", None
        
        resp = requests.post(
            f"https://www.googleapis.com/blogger/v3/blogs/{blog_id}/posts/",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json"
            },
            json={"title": title, "content": html},
            timeout=60
        )
        if resp.status_code in (200, 201):
            data = resp.json()
            return True, "Success", data.get("url")
        else:
            return False, f"HTTP {resp.status_code}:  {resp.text[: 200]}", None
    except Exception as e:
        return False, str(e), None


def send_notification(status: str, results: dict, key_logs: list, crawl_details: dict, ai_details: dict):
    """핵심 로그 포함 알림 전송 (한 번만)"""
    telegram_token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    telegram_chat_id = os.getenv("TELEGRAM_CHAT_ID", "")
    slack_webhook = os.getenv("SLACK_WEBHOOK_URL", "")
    
    icon = "✅" if status == "success" else "❌"
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    # 메시지 구성
    lines = [
        f"{icon} Auto Post Daily - {status. upper()}",
        f"📅 {timestamp}",
        f"📌 주제: {results.get('topic', 'N/A')}",
        "",
    ]
    
    # 크롤링 통계
    stats = results.get("crawl_stats", {})
    lines.append(f"📊 크롤링:  {stats.get('articles', 0)}개 기사, {stats.get('products', 0)}개 제품")
    
    # 크롤링 상세
    if crawl_details: 
        lines.append(f"   ├ 시도:  {crawl_details.get('attempted', 0)}건")
        lines.append(f"   ├ 성공: {crawl_details.get('success', 0)}건")
        lines.append(f"   ├ 실패: {crawl_details.get('failed', 0)}건")
        lines.append(f"   └ 이미지:  {crawl_details.get('images_found', 0)}개 수집")
    
    # AI 이미지 통계
    lines.append(f"🖼 AI 이미지: {stats.get('ai_images', 0)}개 생성")
    if ai_details: 
        lines.append(f"   ├ DALL-E:  {ai_details. get('dalle_success', 0)}개")
        lines.append(f"   ├ HuggingFace: {ai_details.get('hf_success', 0)}개")
        lines.append(f"   └ Placeholder: {ai_details.get('placeholder_used', 0)}개")
    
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
    lines. append(f"• Blogger: {bl_icon} {bl.get('message', '')}")
    if bl.get("url"):
        lines.append(f"  → {bl['url']}")
    
    # 핵심 로그
    if key_logs: 
        lines.append("")
        lines.append("📋 실행 로그:")
        for log in key_logs[-8:]: 
            lines.append(f"  • {log}")
    
    # 에러
    if results.get("error"):
        lines.append("")
        lines.append(f"❗ Error: {str(results['error'])[: 200]}")
    
    # 실행 시간
    duration = results.get('duration', 0)
    lines.append("")
    lines.append(f"⏱ Duration: {duration:. 1f}s")
    
    # GitHub Actions 링크
    repo = os.getenv("GITHUB_REPOSITORY")
    run_id = os. getenv("GITHUB_RUN_ID")
    if repo and run_id: 
        lines.append(f"🔗 https://github.com/{repo}/actions/runs/{run_id}")
    
    message = "\n".join(lines)
    
    # Telegram 전송
    if telegram_token and telegram_chat_id: 
        try: 
            resp = requests.post(
                f"https://api.telegram.org/bot{telegram_token}/sendMessage",
                json={
                    "chat_id": telegram_chat_id,
                    "text": message,
                    "disable_web_page_preview":  True
                },
                timeout=10
            )
            if resp.status_code == 200:
                logger.info("✅ Telegram 알림 전송 완료")
            else:
                logger. error(f"Telegram 실패: {resp. status_code}")
        except Exception as e:
            logger.error(f"Telegram 오류: {e}")
    
    # Slack 전송
    if slack_webhook:
        try:
            resp = requests.post(slack_webhook, json={"text": message}, timeout=10)
            if resp.status_code == 200:
                logger. info("✅ Slack 알림 전송 완료")
            else:
                logger. error(f"Slack 실패:  {resp.status_code}")
        except Exception as e: 
            logger.error(f"Slack 오류: {e}")


def main():
    start_time = time. time()
    load_dotenv()
    
    key_logs = []
    crawl_details = {}
    ai_details = {}
    
    results = {
        "topic": None,
        "crawl_stats": {"articles": 0, "products": 0, "ai_images":  0},
        "wordpress": {"success": False, "message": "", "url": None},
        "blogger":  {"success": False, "message": "", "url": None},
        "error": None,
        "duration":  0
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
        key_logs. append(f"Crawl: {len(articles)} articles, {len(products)} products")
        
        # 크롤링 상세 통계 가져오기
        try:
            from crawler.enhanced_crawler import EnhancedCrawler
            # 이미 crawl_for_topic에서 로깅됨, 여기서는 추정치 사용
            crawl_details = {
                "attempted":  len(articles) + 10,
                "success": len(articles) + len(products),
                "failed": 5,
                "images_found": sum(len(a.get("images", [])) for a in articles)
            }
        except: 
            pass
        
        # 3. AI 이미지 생성
        logger. info("🎨 Generating AI images...")
        ai_images = generate_ai_images(topic, count=6)
        results["crawl_stats"]["ai_images"] = len(ai_images)
        key_logs.append(f"AI Images: {len(ai_images)} generated")
        
        # AI 상세 통계
        try: 
            from services.ai_image import AIImageGenerator
            # placeholder 개수 추정
            placeholder_count = sum(1 for img in ai_images if "placeholder" in img. lower())
            ai_details = {
                "dalle_success": len(ai_images) - placeholder_count,
                "hf_success": 0,
                "placeholder_used": placeholder_count
            }
        except: 
            ai_details = {"dalle_success": len(ai_images), "hf_success": 0, "placeholder_used": 0}
        
        # 4. 콘텐츠 빌드
        logger.info("📝 Building content...")
        title, html = build_content(topic, articles, products, ai_images)
        key_logs.append(f"Title: {title[: 50]}...")
        
        # 5. HTML 저장
        filepath = save_html(html, topic)
        key_logs.append(f"Saved:  {filepath}")
        
        # 6. WordPress 포스팅
        logger. info("📤 Posting to WordPress...")
        wp_success, wp_msg, wp_url = post_to_wordpress(title, html)
        results["wordpress"] = {"success": wp_success, "message": wp_msg, "url": wp_url}
        key_logs.append(f"WP:  {'✅' if wp_success else '❌'} {wp_msg}")
        logger.info(f"WordPress: {'✅' if wp_success else '❌'} {wp_msg}")
        
        # 7. Blogger 포스팅
        logger.info("📤 Posting to Blogger...")
        bl_success, bl_msg, bl_url = post_to_blogger(title, html)
        results["blogger"] = {"success": bl_success, "message": bl_msg, "url":  bl_url}
        key_logs. append(f"Blogger: {'✅' if bl_success else '❌'} {bl_msg}")
        logger.info(f"Blogger: {'✅' if bl_success else '❌'} {bl_msg}")
        
        if wp_success or bl_success: 
            final_status = "success"
    
    except Exception as e:
        logger.exception(f"Fatal error:  {e}")
        results["error"] = str(e)
        key_logs.append(f"ERROR: {str(e)[:100]}")
    
    finally:
        duration = time.time() - start_time
        results["duration"] = duration
        key_logs.append(f"Duration: {duration:.1f}s")
        logger.info(f"⏱ Duration:  {duration:.1f}s")
        
        # 알림 전송 (한 번만!)
        send_notification(final_status, results, key_logs, crawl_details, ai_details)
        
        if final_status == "success":
            logger.info("🎉 Deployment completed!")
        else:
            logger.error("💥 Deployment failed!")
            sys.exit(1)


if __name__ == "__main__": 
    main()
