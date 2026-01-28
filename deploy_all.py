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
    """Blogger에 포스트 게시 - 썸네일을 포스트 본문으로 링크"""
    import re
    
    blog_id = os.getenv("BLOGGER_BLOG_ID", "").strip()
    client_id = os.getenv("BLOGGER_CLIENT_ID", "").strip()
    client_secret = os.getenv("BLOGGER_CLIENT_SECRET", "").strip()
    refresh_token = os.getenv("BLOGGER_REFRESH_TOKEN", "").strip()
    
    if not all([blog_id, client_id, client_secret, refresh_token]):
        return False, "Missing credentials", None
    
    if not title or len(title.strip()) < 3:
        title = f"{topic.replace('-', ' ').title()} Daily Review" if topic else "Daily Review"
    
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
        
        # ===== 히어로 섹션의 a 태그를 플레이스홀더로 교체 =====
        placeholder = "___BLOGGER_POST_URL___"
        html_modified = html
        
        # 방법 1: position:relative가 있는 첫 번째 div 안의 a href
        hero_pattern = r'(<div[^>]*position:\s*relative[^>]*>[\s\S]*?<a\s+href=")([^"]+)(")'
        hero_match = re.search(hero_pattern, html_modified)
        
        if hero_match:
            original_url = hero_match.group(2)
            logger.info(f"Blogger: found hero link (position:relative): {original_url[:60]}...")
            html_modified = html_modified[:hero_match.start()] + hero_match.group(1) + placeholder + hero_match.group(3) + html_modified[hero_match.end():]
        else:
            # 방법 2: 첫 번째 img 태그를 감싸는 a 태그
            img_link_pattern = r'(<a\s+href=")([^"]+)("[^>]*>[\s\S]*?<img[^>]+>)'
            img_match = re.search(img_link_pattern, html_modified)
            
            if img_match:
                original_url = img_match.group(2)
                logger.info(f"Blogger: found img link: {original_url[:60]}...")
                html_modified = html_modified[:img_match.start()] + img_match.group(1) + placeholder + img_match.group(3) + html_modified[img_match.end():]
            else:
                # 방법 3: 그냥 첫 번째 a href
                first_a_pattern = r'(<a\s+href=")([^"]+)(")'
                first_match = re.search(first_a_pattern, html_modified)
                
                if first_match:
                    original_url = first_match.group(2)
                    logger.info(f"Blogger: fallback first href: {original_url[:60]}...")
                    html_modified = html_modified[:first_match.start()] + first_match.group(1) + placeholder + first_match.group(3) + html_modified[first_match.end():]
                else:
                    logger.warning("Blogger: no <a href> found in HTML")
        
        # 포스트 생성
        resp = requests.post(
            f"https://www.googleapis.com/blogger/v3/blogs/{blog_id}/posts/",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json"
            },
            json={"title": title, "content": html_modified},
            timeout=60
        )
        
        if resp.status_code in (200, 201):
            post_data = resp.json()
            post_url = post_data.get("url", "")
            post_id = post_data.get("id")
            
            logger.info(f"Blogger post created: {post_url}")
            
            # ===== 플레이스홀더를 포스트 URL로 교체 =====
            if post_url and post_id and placeholder in html_modified:
                html_final = html_modified.replace(placeholder, post_url)
                logger.info(f"Blogger: replacing placeholder with {post_url}")
                
                # 포스트 업데이트
                update_resp = requests.put(
                    f"https://www.googleapis.com/blogger/v3/blogs/{blog_id}/posts/{post_id}",
                    headers={
                        "Authorization": f"Bearer {access_token}",
                        "Content-Type": "application/json"
                    },
                    json={"title": title, "content": html_final},
                    timeout=30
                )
                
                if update_resp.status_code in (200, 201):
                    logger.info("Blogger: thumbnail URL updated successfully")
                else:
                    logger.warning(f"Blogger update failed: {update_resp.status_code}")
            else:
                logger.warning("Blogger: placeholder not found, skipping update")
            
            return True, "Success", post_url
        
        logger.error(f"Blogger post failed: {resp.status_code}")
        return False, f"HTTP {resp.status_code}", None
        
    except Exception as e:
        logger.error(f"Blogger post error: {e}")
        import traceback
        traceback.print_exc()
        return False, str(e), None
        
def send_notification(status: str, results: dict, key_logs: list, crawl_details: dict, ai_details: dict, translation_details: dict = None):
    """알림 전송 - 번역 상태 포함"""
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
        lines.append(f"   ├ 소스: {crawl_details.get('source', 'N/A')}")
        lines.append(f"   ├ 요청: {crawl_details.get('requested', 0)}건")
        lines.append(f"   ├ 수신: {crawl_details.get('received', 0)}건")
        lines.append(f"   ├ 사용: {crawl_details.get('used', 0)}건")
        lines.append(f"   └ 이미지: {crawl_details.get('images_found', 0)}개")
    
    # 번역 상태 추가
    if translation_details:
        lines.append("")
        lines.append(f"🌐 번역:")
        lines.append(f"   ├ 상태: {'✅ 사용' if translation_details.get('used') else '❌ 미사용'}")
        lines.append(f"   ├ 엔진: {translation_details.get('provider', 'N/A')}")
        if translation_details.get('error'):
            lines.append(f"   └ 오류: {translation_details.get('error', '')[:50]}")
        else:
            lines.append(f"   └ 결과: {translation_details.get('result', 'N/A')}")
    
    lines.append("")
    lines.append(f"🖼 AI 이미지: {stats.get('ai_images', 0)}개 생성")
    if ai_details:
        lines.append(f"   ├ DALL-E: {ai_details.get('dalle_success', 0)}개")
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
        for log in key_logs[-10:]:  # 10개로 늘림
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
            requests.post(slack_webhook, json={"text": message}, timeout=10)
            logger.info("✅ Slack 알림 전송 완료")
        except Exception as e:
            logger.warning(f"Slack error: {e}")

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
                translation_details["provider"] = ", ".join(available_translators[:3])
                translation_details["result"] = "Ready"
                key_logs.append(f"Translators: {', '.join(available_translators[:2])}")
                logger.info(f"🌐 Available translators: {available_translators}")
            else:
                translation_details["result"] = "No providers"
                key_logs.append("Translators: None available")
                logger.warning("🌐 No translators available!")
        except ImportError as e:
            translation_details["error"] = f"Import error: {e}"
            key_logs.append(f"Translator import failed: {e}")
            logger.warning(f"🌐 Translator import failed: {e}")
        except Exception as e:
            translation_details["error"] = str(e)[:50]
            logger.warning(f"🌐 Translator check failed: {e}")
        
        # 3. 크롤링
        logger.info("🔍 Starting crawl...")
        articles, products = crawl_content(topic)
        
        # 크롤링 상세 정보 가져오기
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
        
        key_logs.append(f"Crawl: {crawl_details['source']} - {len(articles)} articles")
        logger.info(f"Crawled {len(articles)} articles from {crawl_details['source']}")
        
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
            logger.info(f"Saved crawl data: {len(articles)} articles, {len(products)} products")
        except Exception as e:
            logger.warning(f"Failed to save crawl data: {e}")
        
        results["crawl_stats"]["articles"] = len(articles)
        results["crawl_stats"]["products"] = len(products)
        
        # 4. AI 이미지 생성
        logger.info("🎨 Generating AI images...")
        ai_images = generate_ai_images(topic, 6)
        results["crawl_stats"]["ai_images"] = len(ai_images)
        key_logs.append(f"AI Images: {len(ai_images)} generated")
        
        placeholder_count = sum(1 for img in ai_images if "placeholder" in str(img).lower())
        ai_details = {
            "dalle_success": len(ai_images) - placeholder_count,
            "hf_success": 0,
            "placeholder_used": placeholder_count
        }
        
        # 5. 콘텐츠 빌드 (번역 포함)
        logger.info("📝 Building content...")
        title, html, featured_image = build_content(topic, articles, products, ai_images)
        key_logs.append(f"Title: {title[:50]}...")
        
        # 번역 결과 확인 (HTML에 한글이 있는지)
        import re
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
        
        # 7. WordPress 포스팅
        logger.info("📤 Posting to WordPress...")
        wp_success, wp_msg, wp_url = post_to_wordpress(title, html, featured_image)
        results["wordpress"] = {"success": wp_success, "message": wp_msg, "url": wp_url}
        key_logs.append(f"WP: {'✅' if wp_success else '❌'} {wp_msg}")
        logger.info(f"WordPress: {'✅' if wp_success else '❌'} {wp_msg}")
        
        # 8. Blogger 포스팅
        logger.info("📤 Posting to Blogger...")
        bl_success, bl_msg, bl_url = post_to_blogger(title, html, topic)
        results["blogger"] = {"success": bl_success, "message": bl_msg, "url": bl_url}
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
            send_notification(final_status, results, key_logs, crawl_details, ai_details, translation_details)
        except Exception as e:
            logger.error(f"Notification failed: {e}")
        
        if final_status == "success":
            logger.info("🎉 Deployment completed!")
        else:
            logger.error("💥 Deployment failed!")
            sys.exit(1)

if __name__ == "__main__": 
    main()
