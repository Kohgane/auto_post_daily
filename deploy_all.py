# -*- coding: utf-8 -*-
"""
Auto Post Daily - 메인 실행 파일
개선 버전: 주제 로테이션, 대량 크롤링, AI 이미지, 강화된 알림
"""
import os
import sys
import time
import logging
from datetime import datetime
from dotenv import load_dotenv

# 로깅 설정
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("deploy_all")

# 프로젝트 루트 추가
sys.path.insert(0, os. path.dirname(os.path.abspath(__file__)))


def main():
    """
    메인 워크플로우
    """
    start_time = time. time()
    load_dotenv()
    
    # 결과 추적
    results = {
        "topic":  None,
        "wordpress": {"success": False, "message": "", "url": None},
        "blogger":  {"success": False, "message": "", "url": None},
        "crawl_stats": {"articles":  0, "products": 0, "images": 0},
        "ai_image_stats":  {"kling": 0, "dalle":  0, "placeholder": 0},
        "error": None,
        "duration":  0
    }
    
    try:
        # 1. 오늘의 주제 선택
        from config.topics import get_today_topic, get_topic_metadata
        
        # 환경변수로 주제 오버라이드 가능
        topic = os.getenv("CATEGORY", "").strip() or get_today_topic()
        results["topic"] = topic
        
        topic_meta = get_topic_metadata(topic)
        logger.info(f"📌 Today's topic: {topic}")
        logger.info(f"📋 Metadata: {topic_meta}")
        
        # 2. 크롤링 수행
        from crawler.enhanced_crawler import crawl_for_topic
        
        articles, products = crawl_for_topic(topic)
        results["crawl_stats"]["articles"] = len(articles)
        results["crawl_stats"]["products"] = len(products)
        
        # 이미지 수 계산
        total_images = sum(len(a. get("images", [])) for a in articles)
        results["crawl_stats"]["images"] = total_images
        
        logger.info(f"📊 Crawled:  {len(articles)} articles, {len(products)} products, {total_images} images")
        
        # 3. AI 이미지 생성 (본문용 5-6개)
        from services.ai_image import generate_topic_images
        
        # 키워드 추출
        keywords = []
        for art in articles[: 6]: 
            title = art.get("title", "")
            if title: 
                keywords.append(title. split()[0] if title. split() else topic)
        
        if len(keywords) < 5:
            keywords. extend([topic] * (5 - len(keywords)))
        
        ai_images = generate_topic_images(topic, keywords, count=6)
        logger.info(f"🎨 Generated {len(ai_images)} AI images")
        
        # 4. 콘텐츠 생성
        from content.generators import build_post
        
        # 크롤링 데이터 통합
        crawled_data = articles + products
        
        post_data = build_post(
            category=topic,
            cfg=None,
            enrich=True
        )
        
        if not post_data or not post_data.get("html"):
            raise ValueError("Failed to generate post content")
        
        title = post_data. get("title", f"{topic. title()} Daily Update")
        html_content = post_data. get("html", "")
        
        # AI 이미지 삽입
        for i, img_url in enumerate(ai_images):
            placeholder = f"https://via.placeholder.com"
            if placeholder in html_content:
                html_content = html_content.replace(placeholder, img_url, 1)
        
        logger.info(f"📝 Post generated: {title}")
        
        # 5. WordPress 포스팅
        wp_site_url = os.getenv("WP_SITE_URL")
        wp_username = os.getenv("WP_USERNAME")
        wp_app_password = os. getenv("WP_APP_PASSWORD")
        
        if wp_site_url and wp_username and wp_app_password: 
            try:
                import requests
                
                wp_api_url = f"{wp_site_url. rstrip('/')}/wp-json/wp/v2/posts"
                
                wp_payload = {
                    "title": title,
                    "content": html_content,
                    "status": os.getenv("WP_POST_STATUS", "publish"),
                    "categories": [int(os.getenv("WP_CATEGORY_ID", "1"))]
                }
                
                wp_resp = requests. post(
                    wp_api_url,
                    json=wp_payload,
                    auth=(wp_username, wp_app_password),
                    headers={"Content-Type": "application/json"},
                    timeout=30
                )
                
                if wp_resp.status_code in (200, 201):
                    wp_data = wp_resp.json()
                    results["wordpress"]["success"] = True
                    results["wordpress"]["message"] = "Posted successfully"
                    results["wordpress"]["url"] = wp_data.get("link")
                    logger.info(f"✅ WordPress:  {results['wordpress']['url']}")
                else: 
                    results["wordpress"]["message"] = f"HTTP {wp_resp. status_code}:  {wp_resp. text[: 200]}"
                    logger.error(f"❌ WordPress failed: {results['wordpress']['message']}")
            except Exception as e: 
                results["wordpress"]["message"] = str(e)
                logger.error(f"❌ WordPress error: {e}")
        else:
            results["wordpress"]["message"] = "WordPress credentials not configured"
            logger.warning("⚠️ WordPress:  Credentials missing")
        
        # 6. Blogger 포스팅
        blogger_blog_id = os.getenv("BLOGGER_BLOG_ID")
        blogger_client_id = os. getenv("BLOGGER_CLIENT_ID")
        blogger_client_secret = os. getenv("BLOGGER_CLIENT_SECRET")
        blogger_refresh_token = os. getenv("BLOGGER_REFRESH_TOKEN")
        
        if all([blogger_blog_id, blogger_client_id, blogger_client_secret, blogger_refresh_token]):
            try: 
                import requests
                
                # Access Token 획득
                token_resp = requests.post(
                    "https://oauth2.googleapis.com/token",
                    data={
                        "client_id": blogger_client_id,
                        "client_secret": blogger_client_secret,
                        "refresh_token": blogger_refresh_token,
                        "grant_type":  "refresh_token"
                    },
                    timeout=10
                )
                
                if token_resp.status_code == 200:
                    access_token = token_resp.json().get("access_token")
                    
                    # 포스트 작성
                    blogger_resp = requests.post(
                        f"https://www.googleapis.com/blogger/v3/blogs/{blogger_blog_id}/posts/",
                        headers={
                            "Authorization": f"Bearer {access_token}",
                            "Content-Type": "application/json"
                        },
                        json={
                            "title": title,
                            "content": html_content
                        },
                        timeout=30
                    )
                    
                    if blogger_resp.status_code in (200, 201):
                        blogger_data = blogger_resp.json()
                        results["blogger"]["success"] = True
                        results["blogger"]["message"] = "Posted successfully"
                        results["blogger"]["url"] = blogger_data.get("url")
                        
