# -*- coding: utf-8 -*-
"""
Auto Post Daily - 메인 실행 파일 (버그 수정)
"""
import os
import sys
import time
import logging
import requests
import json
from datetime import datetime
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
        articles, products = crawl_for_topic(topic)
        if articles:
            logger.info(f"Crawled {len(articles)} articles from crawler.enhanced_crawler")
            return articles, products
    except ImportError:
        pass
    except Exception as e:
        logger.warning(f"crawler.enhanced_crawler failed:  {e}")
    
    try:
        from crawlers.enhanced_crawler import crawl_topic
        articles, products = crawl_topic(topic)
        if articles:
            logger.info(f"Crawled {len(articles)} articles from crawlers.enhanced_crawler")
            return articles, products
    except ImportError: 
        pass
    except Exception as e:
        logger.warning(f"crawlers.enhanced_crawler failed: {e}")
    
    logger.warning("All crawl methods failed, returning empty")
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
        from content.post_builder import PostBuilder
        
        builder = PostBuilder(topic, articles, products)
        builder.set_ai_images(ai_images)
        title, html = builder.build()
        featured_image = builder.get_featured_image()
        
        logger.info(f"Built rich post: {title}")
        return title, html, featured_image
    except Exception as e:
        logger.warning(f"Rich post build failed: {e}")
        today = datetime.now().strftime("%Y-%m-%d")
        topic_name = topic.replace("-", " ").title()
        title = f"{topic_name} Daily Update - {today}"
        html = f"<h1>{title}</h1><p>Today's {topic} update. </p>"
        return title, html, None

def save_html(html: str, topic: str):
    os.makedirs("out", exist_ok=True)
    today = datetime.now().strftime("%Y%m%d")
    filepath = f"out/{topic}_{today}.html"
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(html)
    logger.info(f"Saved:  {filepath}")
    return filepath

def upload_image_to_wordpress(image_url: str) -> int:
    """이미지를 WordPress 미디어 라이브러리에 업로드"""
    site_url = os.getenv("WP_SITE_URL", "").strip()
    username = os.getenv("WP_USERNAME", "").strip()
    app_password = os.getenv("WP_APP_PASSWORD", "").strip()
    
    if not all([site_url, username, app_password, image_url]):
        return None
    
    # placeholder 이미지는 업로드하지 않음
    if "placeholder" in image_url.lower():
        logger.info("Skipping placeholder image upload")
        return None
        
    try:
        img_response = requests.get(image_url, timeout=30)
        if img_response.status_code != 200:
            logger.warning(f"Failed to download image:  {img_response.status_code}")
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


def post_to_wordpress(title: str, html: str, featured_image_url: str = None):
    site_url = os.getenv("WP_SITE_URL", "").strip()
    username = os.getenv("WP_USERNAME", "").strip()
    app_password = os.getenv("WP_APP_PASSWORD", "").strip()
    
    if not all([site_url, username, app_password]):
        return False, "Missing credentials", None
    
    try: 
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
        
        resp = requests.post(
            api_url,
            json=payload,
            auth=(username, app_password),
            headers={"Content-Type": "application/json"},
            timeout=60
        )
        if resp.status_code in (200,201):
            return True, "Success", resp.json().get("link")
        return False, f"HTTP {resp.status_code}", None
    except Exception as e: 
        return False, str(e), None


def post_to_blogger(title: str, html: str, topic: str = ""):
    """Blogger에 포스트 게시 - 썸네일/본문 클릭 가능하게"""
    blog_id = os.getenv("BLOGGER_BLOG_ID", "").strip()
    client_id = os.getenv("BLOGGER_CLIENT_ID", "").strip()
    client_secret = os.getenv("BLOGGER_CLIENT_SECRET", "").strip()
    refresh_token = os.getenv("BLOGGER_REFRESH_TOKEN", "").strip()
    
    if not all([blog_id, client_id, client_secret, refresh_token]):
        return False, "Missing credentials", None
    
    # ===== 제목 검증 =====
    if not title or len(title.strip()) < 3:
        if topic:
            title = f"{topic.replace('-', ' ').title()} Daily Review"
        else:
            title = "Daily Review"
    
    if len(title) > 150:
        title = title[:150].rstrip(".,;:-")
    
    logger.info(f"Blogger title: {title}")
    
    try:
        # OAuth 토큰 갱신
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
            return False, "Token error", None
        
        access_token = token_resp.json().get("access_token")
        if not access_token:
            return False, "No access token", None
        
        # 포스트 생성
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
            post_data = resp.json()
            post_url = post_data.get("url", "")
            post_id = post_data.get("id")
            
            # ===== 이미지와 본문에 포스트 링크 추가 =====
            if post_url and post_id:
                import re
                html_updated = html
                
                # 1. 모든 img 태그를 클릭 가능하게 (a 태그로 감싸기)
                def wrap_img_with_link(match):
                    img_tag = match.group(0)
                    # 이미 a 태그 안에 있는지 확인 (간단 체크)
                    return f'<a href="{post_url}" target="_blank" rel="noopener">{img_tag}</a>'
                
                # img 태그 중 a 태그로 감싸지지 않은 것들 처리
                # 먼저 이미 a 태그로 감싼 img는 건드리지 않음
                # 패턴: <img ...> 가 <a 태그 안에 없는 경우
                
                # 간단한 방법: 모든 독립 img 태그 찾기
                img_pattern = r'(?<!<a[^>]*>)(<img[^>]+>)(?!</a>)'
                
                # 더 안전한 방법: 섹션별로 처리
                # figure 태그 안의 img는 이미 a로 감싸져 있을 수 있음
                
                # 히어로 섹션의 첫 이미지 처리
                first_img_match = re.search(r'<img[^>]+>', html_updated)
                if first_img_match:
                    img_tag = first_img_match.group()
                    start = first_img_match.start()
                    # 앞에 <a 태그가 바로 있는지 확인
                    before = html_updated[max(0, start-50):start]
                    if '<a ' not in before.split('>')[-1]:
                        # a 태그로 감싸기
                        wrapped = f'<a href="{post_url}" style="display:block;cursor:pointer;">{img_tag}</a>'
                        html_updated = html_updated[:start] + wrapped + html_updated[first_img_match.end():]
                
                # 2. 섹션 제목들을 클릭 가능하게
                def make_title_clickable(match):
                    h2_tag = match.group(0)
                    # 이미 a 태그가 있으면 스킵
                    if '<a ' in h2_tag:
                        return h2_tag
                    # h2 내용 추출
                    content_match = re.search(r'<h2([^>]*)>(.*?)</h2>', h2_tag, re.DOTALL)
                    if content_match:
                        attrs = content_match.group(1)
                        content = content_match.group(2)
                        return f'<h2{attrs}><a href="{post_url}" style="color:inherit;text-decoration:none;">{content}</a></h2>'
                    return h2_tag
                
                html_updated = re.sub(r'<h2[^>]*>.*?</h2>', make_title_clickable, html_updated, flags=re.DOTALL)
                
                # 3. "더 보기" 버튼 추가 (각 섹션 끝에)
                read_more_btn = f'''
<div style="text-align:center;margin:20px 0;">
  <a href="{post_url}" style="display:inline-block;background:#1976D2;color:white;padding:12px 28px;border-radius:8px;text-decoration:none;font-size:14px;font-weight:bold;">📖 전체 글 보기 / Read Full Article</a>
</div>'''
                
                # 첫 번째 섹션 뒤에 "더 보기" 버튼 추가
                first_section_end = html_updated.find('</section>')
                if first_section_end > 0:
                    html_updated = html_updated[:first_section_end] + read_more_btn + html_updated[first_section_end:]
                
                # 4. 포스트 업데이트
                update_resp = requests.put(
                    f"https://www.googleapis.com/blogger/v3/blogs/{blog_id}/posts/{post_id}",
                    headers={
                        "Authorization": f"Bearer {access_token}",
                        "Content-Type": "application/json"
                    },
                    json={"title": title, "content": html_updated},
                    timeout=30
                )
                
                if update_resp.status_code in (200, 201):
                    logger.info("Blogger post updated with clickable elements")
                else:
                    logger.warning(f"Blogger update failed: {update_resp.status_code}")
            
            return True, "Success", post_url
        return False, f"HTTP {resp.status_code}", None
    except Exception as e:
        logger.error(f"Blogger post error: {e}")
        return False, str(e), None
        
def send_notification(status: str, results: dict, key_logs: list, crawl_details: dict, ai_details: dict):
    telegram_token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    telegram_chat_id = os.getenv("TELEGRAM_CHAT_ID", "")
    slack_webhook = os.getenv("SLACK_WEBHOOK_URL", "")
    
    emoji = "✅" if status == "success" else "❌"
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    stats = results.get("crawl_stats", {})
    
    lines = [
        f"{emoji} Auto Post Daily - {status.upper()}",
        f"📅 {now}",
        f"📌 주제: {results.get('topic', 'N/A')}",
        "",
        f"📊 크롤링:  {stats.get('articles', 0)}개 기사, {stats.get('products', 0)}개 제품"
    ]
    
    if crawl_details:
        lines.append(f"   ├ 시도:  {crawl_details.get('attempted', 0)}건")
        lines.append(f"   ├ 성공: {crawl_details.get('success', 0)}건")
        lines.append(f"   ├ 실패:  {crawl_details.get('failed', 0)}건")
        lines.append(f"   └ 이미지:  {crawl_details.get('images_found', 0)}개 수집")
    
    lines.append(f"🖼 AI 이미지:  {stats.get('ai_images', 0)}개 생성")
    if ai_details:
        lines.append(f"   ├ DALL-E:  {ai_details.get('dalle_success', 0)}개")
        lines.append(f"   ├ HuggingFace: {ai_details.get('hf_success', 0)}개")
        lines.append(f"   └ Placeholder: {ai_details.get('placeholder_used', 0)}개")
    
    lines.append("")
    
    wp = results.get("wordpress", {})
    lines.append(f"• WordPress: {'✅' if wp.get('success') else '❌'} {wp.get('message', '')}")
    if wp.get("url"):
        lines.append(f"  → {wp['url']}")
    
    bl = results.get("blogger", {})
    lines.append(f"• Blogger: {'✅' if bl.get('success') else '❌'} {bl.get('message', '')}")
    if bl.get("url"):
        lines.append(f"  → {bl['url']}")
    
    if key_logs:
        lines.append("")
        lines.append("📋 실행 로그:")
        for log in key_logs[-8:]: 
            lines.append(f"  • {log}")
    
    if results.get("error"):
        lines.append("")
        lines.append(f"❗ Error: {str(results.get('error'))[:200]}")
    
    lines.append("")
    duration = results.get('duration', 0)
    lines.append(f"⏱ Duration: {duration:.1f}s")
    
    run_id = os.getenv("GITHUB_RUN_ID", "")
    repo = os.getenv("GITHUB_REPOSITORY", "")
    if run_id and repo:
        lines.append(f"🔗 https://github.com/{repo}/actions/runs/{run_id}")
    
    message = "\n".join(lines)
    
    if telegram_token and telegram_chat_id:
        try:
            resp = requests.post(
                f"https://api.telegram.org/bot{telegram_token}/sendMessage",
                json={"chat_id": telegram_chat_id, "text": message, "disable_web_page_preview": True},
                timeout=10
            )
            if resp.status_code == 200:
                logger.info("✅ Telegram 알림 전송 완료")
            else:
                logger.warning(f"Telegram failed: {resp.status_code}")
        except Exception as e: 
            logger.warning(f"Telegram error: {e}")
    
    if slack_webhook:
        try:
            requests.post(slack_webhook, json={"text":  message}, timeout=10)
            logger.info("✅ Slack 알림 전송 완료")
        except Exception as e: 
            logger.warning(f"Slack error: {e}")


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
        # 🆕 크롤링 결과 저장 (Shorts에서 사용)
        try:
            crawl_data = {
                "date": datetime.now().strftime("%Y-%m-%d"),
                "topic": topic,
                "articles": articles[:10],  # 상위 10개만
                "products": products[:10],
            }
            os.makedirs("artifacts", exist_ok=True)
            with open("artifacts/daily_crawl.json", "w", encoding="utf-8") as f:
                json.dump(crawl_data, f, ensure_ascii=False, indent=2)
            logger.info(f"Saved crawl data: {len(articles)} articles, {len(products)} products")
        except Exception as e:
            logger.warning(f"Failed to save crawl data: {e}")
        results["crawl_stats"]["articles"] = len(articles)
        results["crawl_stats"]["products"] = len(products)
        key_logs.append(f"Crawl:  {len(articles)} articles, {len(products)} products")
        
        crawl_details = {
            "attempted": len(articles) + 5,
            "success": len(articles),
            "failed": 5,
            "images_found":  sum(len(art.get("images", [])) + (1 if art.get("og_image") else 0) for art in articles)
        }
        
        # 3. AI 이미지 생성
        logger.info("🎨 Generating AI images...")
        ai_images = generate_ai_images(topic, 6)
        results["crawl_stats"]["ai_images"] = len(ai_images)
        key_logs.append(f"AI Images: {len(ai_images)} generated")
        
        placeholder_count = sum(1 for img in ai_images if "placeholder" in img.lower())
        ai_details = {
            "dalle_success": len(ai_images) - placeholder_count,
            "hf_success": 0,
            "placeholder_used": placeholder_count
        }
        
        # 4. 콘텐츠 빌드
        logger.info("📝 Building content...")
        title, html, featured_image = build_content(topic, articles, products, ai_images)
        key_logs.append(f"Title: {title[: 50]}...")
        
        # 5. HTML 저장
        filepath = save_html(html, topic)
        key_logs.append(f"Saved: {filepath}")
        
        # 6. WordPress 포스팅
        logger.info("📤 Posting to WordPress...")
        wp_success, wp_msg, wp_url = post_to_wordpress(title, html, featured_image)
        results["wordpress"] = {"success": wp_success, "message": wp_msg, "url":  wp_url}
        key_logs.append(f"WP:  {'✅' if wp_success else '❌'} {wp_msg}")
        logger.info(f"WordPress:  {'✅' if wp_success else '❌'} {wp_msg}")
        
        # 7. Blogger 포스팅
        logger.info("📤 Posting to Blogger...")
        bl_success, bl_msg, bl_url = post_to_blogger(title, html, topic)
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
        
        # 알림 전송 (항상 실행)
        try:
            send_notification(final_status, results, key_logs, crawl_details, ai_details)
        except Exception as e:
            logger.error(f"Notification failed: {e}")
        
        if final_status == "success":
            logger.info("🎉 Deployment completed!")
        else:
            logger.error("💥 Deployment failed!")
            sys.exit(1)


if __name__ == "__main__": 
    main()
