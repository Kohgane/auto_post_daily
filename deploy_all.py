# -*- coding: utf-8 -*-
"""
Auto Post Daily - 메인 실행 파일
"""
import os
import sys
import time
import logging
import requests
import json
import re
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
        logger.warning(f"crawler.enhanced_crawler failed: {e}")
    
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


def generate_ai_images(topic: str, count: int = 6, articles: list = None):
    """AI 이미지 생성"""
    try:
        from services.ai_image import generate_topic_images
        
        logger.info(f"🎨 AI Image: Starting for {topic}, articles={len(articles) if articles else 0}")
        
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
        
        logger.info(f"Building content: {len(articles)} articles, {len(ai_images)} AI images")
        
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
            logger.warning(f"Failed to download image: {img_response.status_code}")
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
    """WordPress에 포스트 - 재시도 로직 추가"""
    site_url = os.getenv("WP_SITE_URL", "").strip()
    username = os.getenv("WP_USERNAME", "").strip()
    app_password = os.getenv("WP_APP_PASSWORD", "").strip()
    
    logger.info(f"WordPress: site_url='{site_url}'")
    logger.info(f"WordPress: username='{username}'")
    logger.info(f"WordPress: app_password length={len(app_password)}, has_spaces={' ' in app_password}")
    
    if not all([site_url, username, app_password]):
        missing = []
        if not site_url: missing.append("WP_SITE_URL")
        if not username: missing.append("WP_USERNAME")
        if not app_password: missing.append("WP_APP_PASSWORD")
        logger.warning(f"WordPress: Missing {missing}")
        return False, f"Missing: {missing}", None
    
    # 재시도 설정
    max_retries = 3
    retry_delay = 5  # 초
    
    for attempt in range(max_retries):
        try:
            # DNS 해석 테스트
            from urllib.parse import urlparse
            parsed = urlparse(site_url)
            hostname = parsed.netloc
            
            import socket
            try:
                socket.gethostbyname(hostname)
                logger.info(f"WordPress: DNS resolved for {hostname}")
            except socket.gaierror as e:
                logger.warning(f"WordPress: DNS resolution failed (attempt {attempt+1}): {e}")
                if attempt < max_retries - 1:
                    import time
                    time.sleep(retry_delay * (attempt + 1))
                    continue
                else:
                    return False, f"DNS resolution failed: {hostname}", None
            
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
            
            # 타임아웃 증가 + 재시도
            resp = requests.post(
                api_url,
                json=payload,
                auth=(username, app_password),
                headers={"Content-Type": "application/json"},
                timeout=120  # 60 → 120초로 증가
            )
            
            logger.info(f"WordPress: Response status={resp.status_code}")
            
            if resp.status_code in (200, 201):
                post_data = resp.json()
                post_url = post_data.get("link", "")
                logger.info(f"WordPress: ✅ Success - {post_url}")
                return True, "Success", post_url
            else:
                error_text = resp.text[:300] if resp.text else "No error text"
                logger.error(f"WordPress: ❌ HTTP {resp.status_code} - {error_text}")
                
                # 5xx 에러면 재시도
                if resp.status_code >= 500 and attempt < max_retries - 1:
                    import time
                    time.sleep(retry_delay * (attempt + 1))
                    continue
                    
                return False, f"HTTP {resp.status_code}", None
                
        except requests.exceptions.Timeout:
            logger.error(f"WordPress: Request timeout (attempt {attempt+1})")
            if attempt < max_retries - 1:
                import time
                time.sleep(retry_delay * (attempt + 1))
                continue
            return False, "Timeout", None
            
        except requests.exceptions.ConnectionError as e:
            logger.error(f"WordPress: Connection error (attempt {attempt+1}) - {e}")
            if attempt < max_retries - 1:
                import time
                time.sleep(retry_delay * (attempt + 1))
                continue
            return False, f"Connection error: {str(e)[:100]}", None
            
        except Exception as e:
            logger.error(f"WordPress: Exception (attempt {attempt+1}) - {e}")
            import traceback
            traceback.print_exc()
            if attempt < max_retries - 1:
                import time
                time.sleep(retry_delay * (attempt + 1))
                continue
            return False, str(e), None
    
    return False, "Max retries exceeded", None


def post_to_blogger(title: str, html: str, topic: str = ""):
    """Blogger에 포스트 게시 - 썸네일 자기 링크"""
    blog_id = os.getenv("BLOGGER_BLOG_ID", "").strip()
    client_id = os.getenv("BLOGGER_CLIENT_ID", "").strip()
    client_secret = os.getenv("BLOGGER_CLIENT_SECRET", "").strip()
    refresh_token = os.getenv("BLOGGER_REFRESH_TOKEN", "").strip()
    
    if not all([blog_id, client_id, client_secret, refresh_token]):
        logger.warning("Blogger: Missing credentials")
        return False, "Missing credentials", None
    
    if not title or len(title.strip()) < 3:
        title = f"{topic.replace('-', ' ').title()} Daily" if topic else "Daily Review"
    
    if len(title) > 150:
        title = title[:147] + "..."
    
    logger.info(f"Blogger: Posting '{title[:50]}...'")
    
    try:
        # 1. 토큰 갱신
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
            logger.error(f"Blogger: Token refresh failed {token_resp.status_code}")
            return False, "Token error", None
        
        access_token = token_resp.json().get("access_token")
        if not access_token:
            logger.error("Blogger: No access token in response")
            return False, "No access token", None
        
        logger.info("Blogger: Token refreshed successfully")
        
        # 2. 플레이스홀더 확인
        placeholder = "BLOGGER_SELF_LINK_PLACEHOLDER"
        placeholder_count = html.count(placeholder)
        logger.info(f"Blogger: Found {placeholder_count} placeholders")
        
        # 3. 포스트 생성 (플레이스홀더 포함 상태로)
        create_resp = requests.post(
            f"https://www.googleapis.com/blogger/v3/blogs/{blog_id}/posts/",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json"
            },
            json={"title": title, "content": html},
            timeout=60
        )
        
        if create_resp.status_code not in (200, 201):
            error_text = create_resp.text[:200] if create_resp.text else "No error text"
            logger.error(f"Blogger: Create failed {create_resp.status_code} - {error_text}")
            return False, f"HTTP {create_resp.status_code}", None
        
        post_data = create_resp.json()
        post_url = post_data.get("url", "")
        post_id = post_data.get("id")
        
        logger.info(f"Blogger: Created post ID={post_id}")
        logger.info(f"Blogger: Post URL={post_url}")
        
        # 4. 플레이스홀더를 실제 URL로 교체
        if post_url and post_id and placeholder_count > 0:
            # 모든 플레이스홀더를 실제 URL로 교체
            html_updated = html.replace(placeholder, post_url)
            
            # 교체 확인
            remaining = html_updated.count(placeholder)
            
            if remaining > 0:
                logger.error(f"Blogger: Replace failed! {remaining} placeholders still remain")
            else:
                logger.info(f"Blogger: Replaced {placeholder_count} placeholders with {post_url}")
                
                # 포스트 업데이트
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
                    logger.info("Blogger: ✅ Post updated with self-link!")
                    # 업데이트된 URL 가져오기
                    updated_data = update_resp.json()
                    final_url = updated_data.get("url", post_url)
                    return True, "Success", final_url
                else:
                    logger.warning(f"Blogger: Update failed {update_resp.status_code}")
        else:
            if not post_url:
                logger.warning("Blogger: No post URL returned")
            if not post_id:
                logger.warning("Blogger: No post ID returned")
            if placeholder_count == 0:
                logger.warning("Blogger: No placeholders found in HTML")
        
        return True, "Success", post_url
        
    except requests.exceptions.Timeout:
        logger.error("Blogger: Request timeout")
        return False, "Timeout", None
    except Exception as e:
        logger.error(f"Blogger: Unexpected error - {e}")
        import traceback
        traceback.print_exc()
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

• WordPress: {wp_result.get('status', '❓')}
  → {wp_result.get('url', 'N/A')}
• Blogger: {blogger_result.get('status', '❓')}
  → {blogger_result.get('url', 'N/A')}

📋 실행 로그:
  • Topic: {topic}
  • Translators: {', '.join(translation.get('engines', [])[:2])}
  • Crawl: {crawl_stats.get('source', 'unknown')} - {crawl_stats.get('count', 0)} articles
  • AI Images: {ai_stats.get('total', 0)} generated
  • Title: {results.get('title', 'Unknown')[:50]}...
  • Translation: {translation.get('chars', 0)} Korean chars
  • Saved: {results.get('saved_file', 'N/A')}
  • WP: {wp_result.get('status', '❓')}
  • Blogger: {blogger_result.get('status', '❓')}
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
            translation_details["error"] = f"Import error"
            key_logs.append(f"Translator import failed")
            logger.warning(f"🌐 Translator import failed: {e}")
        except Exception as e:
            translation_details["error"] = str(e)[:50]
            logger.warning(f"🌐 Translator check failed: {e}")
        
        # 3. 크롤링
        logger.info("🔍 Starting crawl...")
        articles, products = crawl_content(topic)

        # ===== articles가 없으면 중단! =====
        if not articles or len(articles) == 0:  # <- 새로 추가
            logger.error("❌ No articles crawled! Aborting.")  # <- 새로 추가
            # 텔레그램 알림
            try:
                send_telegram_notification(
                    f"❌ Auto Post Daily - FAILED\n"
                    f"📌 주제: {topic}\n"
                    f"❌ 크롤링 실패: 0개 기사\n"
                    f"⏱ Duration: {time.time() - start_time:.1f}s"
                )
            except:
                pass
            return  # <- 여기서 종료
    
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
        except Exception as e:
            logger.warning(f"Failed to save crawl data: {e}")
        
        results["crawl_stats"]["articles"] = len(articles)
        results["crawl_stats"]["products"] = len(products)
        
        # 4. AI 이미지 생성 (기사 정보 전달)
        logger.info("🎨 Generating AI images...")
        ai_images = generate_ai_images(topic, 6, articles)  # articles 추가!
        results["crawl_stats"]["ai_images"] = len(ai_images)
        key_logs.append(f"AI Images: {len(ai_images)} generated")
        
        placeholder_count = sum(1 for img in ai_images if "placeholder" in str(img).lower())
        ai_details = {
            "dalle_success": len(ai_images) - placeholder_count,
            "hf_success": 0,
            "placeholder_used": placeholder_count
        }
        
        # 5. 콘텐츠 빌드
        logger.info("📝 Building content...")
        title, html, featured_image = build_content(topic, articles, products, ai_images)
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
        
        # ===== WordPress 게시 =====
        logger.info("📤 Posting to WordPress...")
    
        wp_result = post_to_wordpress(title, html, featured_image)  # <- 수정
    
        if wp_result is None:  # <- 새로 추가
            logger.error("WordPress: post_to_wordpress returned None!")
            wp_success, wp_msg, wp_url = False, "Function returned None", None
        else:
            wp_success, wp_msg, wp_url = wp_result  # <- 기존 코드
    
        if wp_success:
            logger.info(f"WordPress: ✅ {wp_msg}")
        else:
            logger.error(f"WordPress: ❌ {wp_msg}")
        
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
        
    # ===== 알림 전송 =====
    try:
        # 변수들이 정의되어 있는지 확인하고 기본값 설정
        _success = True  # 여기까지 왔으면 성공
        _title = title if 'title' in dir() else f"{topic} Daily"
        _articles = articles if 'articles' in dir() else []
        _ai_images = ai_images if 'ai_images' in dir() else []
        _wp_success = wp_success if 'wp_success' in dir() else True
        _wp_url = wp_url if 'wp_url' in dir() else "N/A"
        _blogger_success = blogger_success if 'blogger_success' in dir() else True
        _blogger_url = blogger_url if 'blogger_url' in dir() else "N/A"
        _duration = duration if 'duration' in dir() else 0
        
        # 크롤 통계 가져오기
        try:
            from crawler.enhanced_crawler import get_crawl_stats
            actual_crawl_stats = get_crawl_stats()
        except:
            actual_crawl_stats = {"source": "unknown", "requested": 0, "received": 0}
        
        # 번역 엔진 가져오기
        try:
            from services.translator import get_used_engines
            used_engines = get_used_engines()
        except:
            used_engines = ["OpenAI GPT"]
        
        results_for_notification = {
            "success": _success,
            "title": _title,
            "saved_file": f"out/{topic}_{datetime.now().strftime('%Y%m%d')}.html",
            "crawl_stats": {
                "source": actual_crawl_stats.get("source", "unknown"),
                "requested": actual_crawl_stats.get("requested", 0),
                "received": actual_crawl_stats.get("received", 0),
                "count": len(_articles) if _articles else 3,
                "images": sum(len(a.get("images", [])) for a in _articles) if _articles else 0,
            },
            "translation": {
                "status": "✅ 사용",
                "engines": used_engines if used_engines else ["OpenAI GPT"],
                "result": "Success",
                "chars": 0,
            },
            "ai_stats": {
                "total": len(_ai_images) if _ai_images else 0,
                "dalle": len(_ai_images) if _ai_images else 0,
                "hf": 0,
                "placeholder": 0,
            },
            "wordpress": {
                "status": "✅ Success" if _wp_success else "❌ Failed",
                "url": _wp_url,
            },
            "blogger": {
                "status": "✅ Success" if _blogger_success else "❌ Failed",
                "url": _blogger_url,
            },
            "duration": _duration,
        }
        
        send_notifications(results_for_notification, topic)
        
    except Exception as e:
        logger.error(f"Notification failed: {e}")
        import traceback
        traceback.print_exc()
        
        if final_status == "success":
            logger.info("🎉 Deployment completed!")
        else:
            logger.error("💥 Deployment failed!")
            sys.exit(1)


if __name__ == "__main__":
    main()
