import os
import yaml
from datetime import datetime
from utils import (
    generate_blog_content,
    generate_final_summary, # 새로 임포트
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

def load_config():
    with open('config.yaml', 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)

def main():
    try:
        # --- 1. 설정 및 주제 로드 ---
        config = load_config()
        # ... (기존 설정 로드 코드) ...

        # --- 2. 제목 및 내용 생성 ---
        # ... (기존 제목 생성 코드) ...
        body_html = generate_blog_content(openai_api_key, topic)
        
        # --- 3. 본문 내 이미지 생성 및 삽입 ---
        print("Generating and inserting images into the post body...")
        body_html_with_images = generate_and_insert_images_for_body(openai_api_key, body_html)
        
        # --- 신규 단계: 최종 요약 생성 ---
        print("Generating final summary...")
        final_summary_html = generate_final_summary(openai_api_key, body_html_with_images)

        # --- 4. 대표 이미지 생성 및 업로드 ---
        # ... (기존 대표 이미지 생성 코드) ...

        # --- 5. 제휴 링크 생성 ---
        # ... (기존 제휴 링크 생성 코드) ...

        # --- 6. 최종 HTML 조립 ---
        final_html = assemble_html(
            title_ko,
            body_html_with_images,
            s3_image_url,
            affiliate_links,
            config.get('adsense_code', ''),
            final_summary_html, # 새로 추가
            config.get('insert_after_paragraph', 2)
        )

        # --- 7. 블로그 포스팅 ---
        # ... (기존 포스팅 코드) ...

        # --- 8. 결과 출력 및 알림 ---
        result_message = f"[SUCCESS] V{BLOG_VERSION}\n\nTopic: {topic}\nTitle: {title_ko}\nWP: {wordpress_url}\nBlog: {blogger_url}"
        print(result_message)

    except Exception as e:
        error_message = f"[ERROR] V{BLOG_VERSION} in enhanced_auto_post.py: {e}"
        print(error_message)

if __name__ == "__main__":
    main()
