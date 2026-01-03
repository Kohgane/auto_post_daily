import os
import yaml
from datetime import datetime
from dotenv import load_dotenv
from utils import (
    load_config,
    get_latest_topic,
    generate_title_and_keywords,
    generate_refined_title,
    generate_blog_content,
    generate_final_summary,
    generate_image_with_dalle,
    upload_image_to_s3,
    translate_text,
    get_affiliate_link,
    assemble_html,
    post_to_wordpress,
    post_to_blogger,
    send_telegram_message,
    generate_and_insert_images_for_body
)

# .env 파일에서 환경 변수 로드
load_dotenv()

def main():
    log_messages = []
    try:
        # --- 1. 설정 및 환경 변수 로드 ---
        log_messages.append("작업 시작: 설정 및 환경 변수 로드 중...")
        config = load_config()
        openai_api_key = os.getenv("OPENAI_API_KEY")
        deepl_api_key = os.getenv("DEEPL_API_KEY")
        s3_bucket_name = os.getenv("S3_BUCKET_NAME")
        s3_region = os.getenv("S3_REGION")
        telegram_bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
        telegram_chat_id = os.getenv("TELEGRAM_CHAT_ID")
        
        BLOG_VERSION = config.get('blog_version', '14.0')
        log_messages.append(f"블로그 버전: V{BLOG_VERSION}")

        # --- 2. 주제 선정 ---
        topic = get_latest_topic()
        log_messages.append(f"선정된 주제: {topic}")

        # --- 3. 내용 생성 (1차) ---
        log_messages.append("1차 제목 및 키워드 생성 중...")
        _, main_keyword, sub_keywords = generate_title_and_keywords(openai_api_key, topic)
        
        log_messages.append("블로그 본문 생성 중...")
        body_html = generate_blog_content(openai_api_key, topic, main_keyword, sub_keywords)

        # --- 4. 내용 개선 및 풍부화 ---
        log_messages.append("본문 기반 최종 제목 생성 중...")
        title_en, title_ko = generate_refined_title(openai_api_key, body_html)
        
        log_messages.append("본문 내 이미지 생성 및 삽입 중...")
        body_html_with_images = generate_and_insert_images_for_body(openai_api_key, body_html)
        
        log_messages.append("최종 요약 섹션 생성 중...")
        final_summary_html = generate_final_summary(openai_api_key, body_html_with_images, topic)

        # --- 5. 대표 이미지 생성 및 업로드 ---
        log_messages.append("대표 이미지 생성 중...")
        featured_image_prompt = f"A captivating and professional featured image for a blog post about '{title_en}'"
        featured_image_url = generate_image_with_dalle(openai_api_key, featured_image_prompt)
        
        log_messages.append("대표 이미지 S3 업로드 중...")
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        s3_image_object_name = f"featured_images/{timestamp}_{topic.replace(' ', '_')}.png"
        s3_image_url = upload_image_to_s3(featured_image_url, s3_bucket_name, s3_image_object_name, s3_region)
        if not s3_image_url:
            raise Exception("S3 이미지 업로드 실패")

        # --- 6. 제휴 링크 생성 ---
        affiliate_links = {}
        coupang_tracking_id = config.get('affiliate_ids', {}).get('coupang')
        amazon_tracking_id = config.get('affiliate_ids', {}).get('amazon')

        if coupang_tracking_id:
            affiliate_links['coupang'] = {
                'keyword': main_keyword,
                'url': get_affiliate_link(main_keyword, "coupang", coupang_tracking_id)
            }
        if amazon_tracking_id and sub_keywords:
            affiliate_links['amazon'] = {
                'keyword': sub_keywords[0],
                'url': get_affiliate_link(sub_keywords[0], "amazon", amazon_tracking_id)
            }

        # --- 7. 최종 HTML 조립 ---
        log_messages.append("최종 HTML 조립 중...")
        final_html = assemble_html(
            title_ko,
            body_html_with_images,
            s3_image_url,
            affiliate_links,
            config.get('adsense_code', ''),
            final_summary_html,
            config.get('insert_after_paragraph', 2)
        )

        # --- 8. 블로그 포스팅 ---
        wordpress_url, blogger_url = "#", "#" # 초기화
        
        # 워드프레스
        wp_config = config.get('wordpress', {})
        if wp_config.get('enabled', False):
            log_messages.append("워드프레스에 포스팅 중...")
            wordpress_url = post_to_wordpress(
                wp_config['site_url'],
                os.getenv("WORDPRESS_USER"),
                os.getenv("WORDPRESS_PASSWORD"),
                title_ko,
                final_html
            )

        # 블로거
        blogger_config = config.get('blogger', {})
        if blogger_config.get('enabled', False):
            log_messages.append("블로거에 포스팅 중...")
            blogger_url = post_to_blogger(
                blogger_config['blog_id'],
                title_ko,
                final_html
            )
        
        log_messages.append("\n[SUCCESS]")
        log_messages.append(f"V{BLOG_VERSION} - {topic}")
        log_messages.append(f"Title: {title_ko}")
        log_messages.append(f"WP: {wordpress_url}")
        log_messages.append(f"Blog: {blogger_url}")

    except Exception as e:
        # 에러 발생 시 로그 기록
        error_message = f"[ERROR] V{BLOG_VERSION}: {e}"
        log_messages.append(error_message)
        print(error_message)

    finally:
        # --- 9. 최종 알림 ---
        # 모든 로그를 하나의 메시지로 합쳐 마지막에 한 번만 보냄
        if log_messages:
            final_report = "\n".join(log_messages)
            print("\n--- 최종 작업 보고서 ---")
            print(final_report)
            print("--------------------")
            send_telegram_message(telegram_bot_token, telegram_chat_id, final_report)

if __name__ == "__main__":
    main()
