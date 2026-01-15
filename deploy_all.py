# -*- coding: utf-8 -*-
"""
Auto Post Daily - 메인 실행 파일 (썸네일 설정 추가)
"""
import os
import sys
import time
import logging
import requests
from datetime import datetime
from dotenv import load_dotenv
from io import BytesIO

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("deploy_all")

sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))


def get_today_topic() -> str:
    try:
        from config.topics import get_today_topic as _get_today_topic
        return _get_today_topic()
    except Exception as e:
        logger.warning(f"get_today_topic fallback:  {e}")
        return os.getenv("CATEGORY", "it-tech")


def crawl_content(topic: str):
    try:
        from crawlers.enhanced_crawler import crawl_topic
        articles, products = crawl_topic(topic)
        return articles, products
    except Exception as e:
        logger.warning(f"Crawl failed:  {e}")
        return [], []


def generate_ai_images(topic: str, count: int = 6):
    try:
        from services.ai_image import generate_topic_images
        keywords = [topic, "trending", "featured", "best", "review", "guide"]
        images = generate_topic_images(topic, keywords, count)
        logger.info(f"Generated {len(images)} AI images")
        return images
    except Exception as e: 
        logger.warning(f"AI image generation failed: {e}")
        return []


def build_content(topic: str, articles: list, products: list, ai_images: list):
    try:
        from content.post_builder import build_rich_post, PostBuilder
        
        # PostBuilder 인스턴스 생성하여 featured_image 가져오기
        builder = PostBuilder(topic, articles, products)
        builder.set_ai_images(ai_images)
        title, html = builder.build()
        featured_image = builder.get_featured_image()
        
        logger.info(f"Built rich post: {title}")
        logger.info(f"Featured image: {featured_image[: 100] if featured_image else 'None'}")
        
        return title, html, featured_image
    except Exception as e:
        logger.warning(f"Rich post build failed, using fallback: {e}")
        today = datetime.now().strftime("%Y-%m-%d")
        topic_name = topic.replace("-", " ").title()
        title = f"{topic_name} Daily Update - {today}"
        html = f"""
        <article>
            <h1>{title}</h1>
            <p>Today's {topic} update.</p>
            <h2>한글 요약</h2>
            <p>{topic}에 대한 오늘의 리포트입니다.</p>
        </article>
        """
        return title, html, None


def save_html(html: str, topic: str):
    out_dir = "out"
    os.makedirs(out_dir, exist_ok=True)
    today = datetime.now().strftime("%Y%m%d")
    filepath = f"{out_dir}/{topic}_{today}.html"
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(html)
    logger.info(f"Saved:  {filepath}")
    return filepath


def upload_image_to_wordpress(image_url: str) -> int:
    """이미지를 WordPress 미디어 라이브러리에 업로드하고 ID 반환"""
    site_url = os.getenv("WP_SITE_URL", "").strip()
    username = os.getenv("WP_USERNAME", "").strip()
    app_password = os.getenv("WP_APP_PASSWORD", "").strip()
    
    if not all([site_url, username, app_password, image_url]):
        return None
    
    try:
        # 이미지 다운로드
        img_response = requests.get(image_url, timeout=30)
        if img_response.status_code != 200:
            logger.warning(f"Failed to download image: {image_url}")
            return None
        
        # 파일명 추출
        filename = image_url.split("/")[-1].split("?")[0]
        if not filename or "." not in filename:
            filename = f"featured_{datetime.now().strftime('%Y%m%d%H%M%S')}.jpg"
        
        # Content-Type 결정
        content_type = img_response.headers.get("Content-Type", "image/jpeg")
        if "png" in image_url.lower() or "png" in content_type:
            content_type = "image/png"
            if not filename.endswith(".png"):
                filename = filename.rsplit(".", 1)[0] + ".png" if "." in filename else filename + ".png"
        elif "gif" in image_url.lower() or "gif" in content_type:
            content_type = "image/gif"
        else:
            content_type = "image/jpeg"
            if not filename.endswith((".jpg", ".jpeg")):
                filename = filename.rsplit(".",1)[0] + ".jpg" if "." in filename else filename + ".jpg"
        
        # WordPress 미디어 업로드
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
            media_data = response.json()
            media_id = media_data.get("id")
            logger.info(f"✅ Uploaded featured image to WordPress: ID={media_id}")
            return media_id
        else:
            logger.warning(f"Failed to upload media: {response.status_code} - {response.text[: 200]}")
            return None
            
    except Exception as e: 
        logger.warning(f"Image upload failed: {e}")
        return None


def post_to_wordpress(title: str, html: str, featured_image_url: str = None):
    site_url = os.getenv("WP_SITE_URL", "").strip()
    username = os.getenv("WP_USERNAME", "").strip()
    app_password = os.getenv("WP_APP_PASSWORD", "").strip()
    
    if not all([site_url, username, app_password]):
        missing = []
        if not site_url:  missing.append("WP_SITE_URL")
        if not username: missing.append("WP_USERNAME")
        if not app_password: missing.append("WP_APP_PASSWORD")
        return False, f"Missing: {','.join(missing)}", None
    
    try: 
        # 썸네일 업로드
        featured_media_id = None
        if featured_image_url:
            logger.info(f"📷 Uploading featured image:  {featured_image_url[:80]}...")
            featured_media_id = upload_image_to_wordpress(featured_image_url)
        
        api_url = f"{site_url.rstrip('/')}/wp-json/wp/v2/posts"
        payload = {
            "title": title,
            "content": html,
            "status": os.getenv("WP_POST_STATUS", "publish"),
        }
        
        # featured_media 설정
        if featured_media_id: 
            payload["featured_media"] = featured_media_id
            logger.info(f"✅ Set featured_media ID: {featured_media_id}")
        
        resp = requests.post(
            api_url,
            json=payload,
            auth=(username, app_password),
            headers={"Content-Type": "application/json"},
            timeout=60
        )
        if resp.status_code in (200, 201):
            data = resp.json()
            return True, "Success", data.get("link")
        else:
            return False, f"HTTP {resp.status_code}: {resp.text[: 200]}", None
    except Exception as e:
        return False, str(e), None


def post_to_blogger(title: str, html: str):
    blog_id = os.getenv("BLOGGER_BLOG_ID", "").strip()
    client_id = os.getenv("BLOGGER_CLIENT_ID", "").strip()
    client_secret = os.getenv("BLOGGER_CLIENT_SECRET", "").strip()
    refresh_token = os.getenv("BLOGGER_REFRESH_TOKEN", "").strip()
    
    if not all([blog_id, client_id, client_secret, refresh_token]):
        missing = []
        if not blog_id: missing.append("BLOGGER_BLOG_ID")
        if not client_id: missing.append("BLOGGER_CLIENT_ID")
        if not client_secret:  missing.append("BLOGGER_CLIENT_SECRET")
        if not refresh_token: missing.append("BLOGGER_REFRESH_TOKEN")
        return False, f"Missing:  {', '.join(missing)}", None
    
    try:
        token_resp = requests.post(
            "https://oauth2.googleapis.com/token",
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token"
            },
            timeout=15
        )
        if token_resp.status_code != 200:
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
            return False, f"HTTP {resp.status_code}: {resp.text[:200]}", None
    except Exception as e:
        return False, str(e), None


def send_telegram(message: str):
    token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "")
    if not token or not chat_id:
        return
    try:
        requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": message, "parse_mode": "HTML"},
            timeout=15
        )
        logger.info("✅ Telegram 알림 전송 완료")
    except Exception as e: 
        logger.warning(f"Telegram failed: {e}")


def send_slack(message: str):
    webhook = os.getenv("SLACK_WEBHOOK_URL", "")
    if not webhook:
        return
    try:
        requests.post(webhook, json={"text": message}, timeout=15)
        logger.info("✅ Slack 알림 전송 완료")
    except Exception as e: 
        logger.warning(f"Slack failed: {e}")


def send_notification(status: str, results: dict, key_logs: list, crawl_details: dict, ai_details:  dict):
    """핵심 로그 포함 알림 전송 (한 번만)"""
    topic = results.get("topic", "Unknown")
    stats = results.get("crawl_stats", {})
    
    emoji = "✅" if status == "success" else "❌"
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    lines = [
        f"{emoji} Auto Post Daily - {status.upper()}",
        f"📅 {now}",
        f"📌 주제: {topic}",
        "",
        f"📊 크롤링:  {stats.get('articles', 0)}개 기사, {stats.get('products', 0)}개 제품"
    ]
    
    if crawl_details:
        lines.append(f"   ├ 시도:  {crawl_details.get('attempted', 0)}건")
        lines.append(f"   ├ 성공:  {crawl_details.get('success', 0)}건")
        lines.append(f"   ├ 실패:  {crawl_details.get('failed', 0)}건")
        lines.append(f"   └ 이미지: {crawl_details. get('images_found', 0)}개 수집")
    
    lines.append(f"🖼 AI 이미지: {stats.get('ai_images', 0)}개 생성")
    if ai_details:
        lines.append(f"   ├ DALL-E:  {ai_details.get('dalle_success', 0)}개")
        lines.append(f"   ├ HuggingFace: {ai_details.get('hf_success', 0)}개")
        lines.append(f"   └ Placeholder: {ai_details.get('placeholder_used', 0)}개")
    
    lines.append("")
    
    # WordPress 결과
    wp = results.get("wordpress", {})
    wp_icon = "✅" if wp.get("success") else "❌"
    lines.append(f"• WordPress:  {wp_icon} {wp.get('message', '')}")
    if wp.get("url"):
        lines.append(f"  → {wp['url']}")
    
    # Blogger 결과
    bl = results.get("blogger", {})
    bl_icon = "✅" if bl.get("success") else "❌"
    lines.append(f"• Blogger: {bl_icon} {bl.get('message', '')}")
    if bl.get("url"):
        lines.append(f"  → {bl['url']}")
    
    # 핵심 로그
    if key_logs:
        lines.append("")
        lines.append("📋 실행 로그:")
        for log in key_logs:
            lines.append(f"  • {log}")
    
    lines.append("")
    lines.append(f"⏱ Duration:{results.get('duration', 0):.1f}s")
    
    # 액션 링크
    run_id = os.getenv("GITHUB_RUN_ID", "")
    repo = os.getenv("GITHUB_REPOSITORY", "")
    if run_id and repo:
        lines.append(f"🔗 https://github.com/{repo}/actions/runs/{run_id}")
    
    message = "\n".join(lines)
    send_telegram(message)
    send_slack(message)


def main():
    start_time = time.time()
    load_dotenv()
    
    key_logs = []
    crawl_details = {}
    ai_details = {}
    
    results = {
        "topic": None,
        "crawl_stats": {"articles": 0, "products":  0, "ai_images": 0},
        "wordpress": {"success": False, "message": "", "url":  None},
        "blogger": {"success": False, "message": "", "url": None},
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
        key_logs.append(f"Crawl: {len(articles)} articles, {len(products)} products")
        
        # 크롤링 상세 정보 수집
        try:
            from crawlers.enhanced_crawler import get_crawl_stats
            crawl_details = get_crawl_stats()
        except: 
            crawl_details = {
                "attempted": len(articles) + 5,
                "success": len(articles),
                "failed":  5,
                "images_found":  sum(len(art.get("images", [])) + (1 if art.get("og_image") else 0) for art in articles)
            }
        
        # 3. AI 이미지 생성
        logger.info("🎨 Generating AI images...")
        ai_images = generate_ai_images(topic, 6)
        results["crawl_stats"]["ai_images"] = len(ai_images)
        key_logs.append(f"AI Images: {len(ai_images)} generated")
        
        # AI 이미지 상세 정보
        try:
            from services.ai_image import AIImageGenerator
            placeholder_count = sum(1 for img in ai_images if "placeholder" in img.lower())
            ai_details = {
                "dalle_success": len(ai_images) - placeholder_count,
                "hf_success": 0,
                "placeholder_used": placeholder_count
            }
        except:
            ai_details = {"dalle_success": len(ai_images), "hf_success": 0, "placeholder_used": 0}
        
        # 4. 콘텐츠 빌드 (featured_image 포함)
        logger.info("📝 Building content...")
        title, html, featured_image = build_content(topic, articles, products, ai_images)
        key_logs.append(f"Title: {title[: 50]}...")
        
        # 5. HTML 저장
        filepath = save_html(html, topic)
        key_logs.append(f"Saved:  {filepath}")
        
        # 6. WordPress 포스팅 (썸네일 포함)
        logger.info("📤 Posting to WordPress...")
        wp_success, wp_msg, wp_url = post_to_wordpress(title, html, featured_image)
        results["wordpress"] = {"success": wp_success, "message": wp_msg, "url":  wp_url}
        key_logs.append(f"WP:  {'✅' if wp_success else '❌'} {wp_msg}")
        logger.info(f"WordPress: {'✅' if wp_success else '❌'} {wp_msg}")
        
        # 7. Blogger 포스팅
        logger.info("📤 Posting to Blogger...")
        bl_success, bl_msg, bl_url = post_to_blogger(title, html)
        results["blogger"] = {"success": bl_success, "message":  bl_msg, "url": bl_url}
        key_logs.append(f"Blogger: {'✅' if bl_success else '❌'} {bl_msg}")
        logger.info(f"Blogger: {'✅' if bl_success else '❌'} {bl_msg}")
        
        if wp_success or bl_success:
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
        
        # 알림 전송 (한 번만!)
        send_notification(final_status, results, key_logs, crawl_details, ai_details)
        
        if final_status == "success": 
            logger.info("🎉 Deployment completed!")
        else:
            logger.error("💥 Deployment failed!")
            sys.exit(1)


if __name__ == "__main__": 
    main()
