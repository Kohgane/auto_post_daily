import os
import yaml
import traceback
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
    telegram_bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
    telegram_chat_id = os.getenv("TELEGRAM_CHAT_ID")
    
    try:
        # --- 1. 설정 및 환경 변수 로드 ---
        log_messages.append("✅ 1. 설정 로드")
        config = load_config()
        openai_api_key = os.getenv("OPENAI_API_KEY")
        s3_bucket_name = os.getenv("S3_BUCKET_NAME")
        s3_region = os.getenv("S3_REGION")
        BLOG_VERSION = config.get('blog_version', '15.0')
        log_messages.append(f"   - 버전: V{BLOG_VERSION}")

        # --- 2. 주제 선정 ---
        topic = get_latest_topic()
        log_messages.append(f"✅ 2. 주제 선정: {topic}")

        # --- 3. 내용 생성 (1차) ---
        log_messages.append("✅ 3. 콘텐츠 생성")
        _, main_keyword, sub_keywords = generate_title_and_keywords(openai_api_key, topic)
        log_messages.append("   - 1차 키워드 생성 완료")
        body_html = generate_blog_content(openai_api_key, topic, main_keyword, sub_keywords)
        log_messages.append("   - 본문 생성 완료")

        # --- 4. 내용 개선 및 풍부화 ---
        log_messages.append("✅ 4. 콘텐츠 개선")
        title_en, title_ko = generate_refined_title(openai_api_key, body_html)
        log_messages.append(f"   - 최종 제목 생성: {title_ko}")
        body_html_with_images = generate_and_insert_images_for_body(openai_api_key, body_html)
        log_messages.append("   - 본문 내 이미지 삽입 완료")
        final_summary_html = generate_final_summary(openai_api_key, body_html_with_images, topic)
        log_messages.append("   - 최종 요약 섹션 생성 완료")

        # --- 5. 대표 이미지 ---
        log_messages.append("✅ 5. 대표 이미지 처리")
        featured_image_prompt = f"A captivating featured image for a blog post titled '{title_en}'"
        featured_image_url = generate_image_with_dalle(openai_api_key, featured_image_prompt)
        log_messages.append("   - 대표 이미지 생성 완료")
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        s3_image_object_name = f"featured_images/{timestamp}.png"
        s3_image_url = upload_image_to_s3(featured_image_url, s3_bucket_name, s3_image_object_name, s3_region)
        if not s3_image_url: raise Exception("S3 이미지 업로드 실패")
        log_messages.append("   - S3 업로드 완료")

        # --- 6. 제휴 링크 ---
        log_messages.append("✅ 6. 제휴 링크 생성")
        affiliate_links = {}
        # ... (기존 제휴 링크 로직) ...

        # --- 7. 최종 HTML 조립 ---
        log_messages.append("✅ 7. 최종 HTML 조립 완료")
        final_html = assemble_html(title_ko, body_html_with_images, s3_image_url, affiliate_links, config.get('adsense_code', ''), final_summary_html)

        # --- 8. 블로그 포스팅 ---
        log_messages.append("✅ 8. 블로그 포스팅")
        wordpress_url, blogger_url = "#", "#"
        wp_config = config.get('wordpress', {})
        if wp_config.get('enabled', False):
            wordpress_url = post_to_wordpress(wp_config['site_url'], os.getenv("WORDPRESS_USER"), os.getenv("WORDPRESS_PASSWORD"), title_ko, final_html)
            log_messages.append(f"   - 워드프레스 포스팅 성공: {wordpress_url}")
        blogger_config = config.get('blogger', {})
        if blogger_config.get('enabled', False):
            blogger_url = post_to_blogger(blogger_config['blog_id'], title_ko, final_html)
            log_messages.append(f"   - 블로거 포스팅 성공: {blogger_url}")
        
        log_messages.insert(0, f"🎉 *Deploy posts* ✅ 성공\n*V{BLOG_VERSION}* - {topic}")

    except Exception as e:
        # 에러 발생 시 로그 기록
        print(f"An error occurred: {e}")
        # traceback 모듈을 사용해 더 상세한 에러 정보를 기록
        detailed_error = traceback.format_exc()
        print(detailed_error)
        log_messages.insert(0, f"🚨 *Deploy posts* ❌ 실패\n*V{config.get('blog_version', 'unknown')}*")
        log_messages.append(f"\n*ERROR DETAILS:*\n`{detailed_error}`")

    finally:
        # --- 9. 최종 알림 ---
        if log_messages:
            final_report = "\n".join(log_messages)
            print("\n--- 최종 작업 보고서 ---\n" + final_report + "\n--------------------")
            send_telegram_message(telegram_bot_token, telegram_chat_id, final_report)

if __name__ == "__main__":
    main()
