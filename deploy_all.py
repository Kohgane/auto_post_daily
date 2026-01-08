import os
import yaml
import traceback
from datetime import datetime
from dotenv import load_dotenv
import requests
import boto3
from openai import OpenAI
from bs4 import BeautifulSoup
from urllib.parse import quote
from wordpress_xmlrpc import Client, WordPressPost
from wordpress_xmlrpc.methods.posts import NewPost
import feedparser

# .env 파일 로드
load_dotenv()

# ==============================================================================
# 유틸리티 함수
# ==============================================================================

import os
import yaml

def load_config():
    """Load the configuration file if it exists, otherwise create it with default values."""
    config_path = "./config.yaml"  # config.yaml 파일 경로

    # 기본 설정값
    default_config = {
        "posts_dir": "posts",
        "cloudinary": {
            "enabled": False,
            "cloud_name": "",
            "api_key": "",
            "api_secret": "",
            "folder": "blog_uploads"
        },
        "ads": {
            "adsense": {
                "enabled": True,
                "insert_after_paragraph": 2,
                "code": "<!-- Google AdSense -->"
            }
        },
        "coupang_notice": {
            "enabled": True,
            "notice_html": "<p>※ 본 글에는 제휴 링크가 포함되어 있습니다...</p>",
            "common_links_enabled": True,
            "common_key": "common",
        },
        "affiliates": {
            "exclude_categories": ["music", "movies"],
            "providers": {
                "coupang": True,
                "amazon": True
            }
        },
        "openai_model": "gpt-3.5-turbo",
        "wordpress": {
            "enabled": True,
            "method": "xmlrpc",
            "site_url": "https://your-wordpress.com",
            "xmlrpc_url": "https://your-wordpress.com/xmlrpc.php",
            "username": "USERNAME",
            "app_password": "APP_PASSWORD",
            "default_status": "publish"
        },
        "tistory": {
            "enabled": True,
            "method": "semi",
            "blog_name": "origination"
        },
        "blogger": {
            "enabled": True,
            "client_secrets_file": "credentials.json",
            "token_file": "token.json",
            "blog_id": "5496336964962791240",
            "publish": False
        },
        "telegram": {
            "enabled": True,
            "bot_token": "YOUR_BOT_TOKEN",
            "chat_id": "YOUR_CHAT_ID"
        }
    }

    # 파일이 없을 경우 생성
    if not os.path.exists(config_path):
        with open(config_path, 'w', encoding='utf-8') as config_file:
            yaml.dump(default_config, config_file, allow_unicode=True, default_flow_style=False)
        print(f"[INFO] Default config.yaml created at {config_path}.")

    # 파일 읽기
    with open(config_path, 'r', encoding='utf-8') as config_file:
        return yaml.safe_load(config_file)

def log_debug_env():
    # 디버깅용 환경 변수 상태 출력
    for var in ["AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "S3_REGION", "S3_BUCKET_NAME"]:
        value = os.getenv(var)
        print(f"[DEBUG] {var}: {'SET' if value else 'NOT SET'} (length: {len(value) if value else 0})")
    print()

def upload_image_to_s3(image_url, bucket_name, object_name, region_name):
    # 환경 변수 상태 출력
    log_debug_env()

    # 환경 변수 체크
    if not all([os.getenv("AWS_ACCESS_KEY_ID"), os.getenv("AWS_SECRET_ACCESS_KEY"), bucket_name, region_name]):
        raise EnvironmentError("S3 업로드에 필요한 환경 변수가 누락되었습니다.")

    try:
        # S3 클라이언트 초기화
        s3_client = boto3.client(
            's3',
            aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
            aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
            region_name=region_name
        )
        print(f"[INFO] Uploading image to S3: Bucket={bucket_name}, Object={object_name}")

        # 이미지 다운로드
        response = requests.get(image_url, stream=True)
        response.raise_for_status()

        # 업로드 실행
        s3_client.upload_fileobj(response.raw, bucket_name, object_name, ExtraArgs={'ContentType': 'image/png'})
        print("[INFO] S3 업로드 성공")
        return f"https://{bucket_name}.s3.{region_name}.amazonaws.com/{object_name}"
    except requests.exceptions.RequestException as e:
        print(f"[ERROR] 이미지 다운로드 실패: {e}")
        raise
    except boto3.exceptions.S3UploadFailedError as e:
        print(f"[ERROR] S3 업로드 실패: {e}")
        raise
    except Exception as e:
        print(f"[ERROR] 일반적인 오류 발생: {e}")
        raise

# ==============================================================================
# 메인 로직
# ==============================================================================

def main():
    try:
        print("✅ 1. 설정 로드")
        config = load_config()
        openai_api_key = os.getenv("OPENAI_API_KEY")
        s3_bucket = os.getenv("S3_BUCKET_NAME")
        s3_region = os.getenv("S3_REGION")
        
        print("✅ 2. 주제 선정")
        topic = "예제 주제"

        print("✅ 3. 콘텐츠 생성")
        content = "<p>예제 콘텐츠입니다</p>"

        print("✅ 4. 대표 이미지 업로드")
        featured_image_url = "https://via.placeholder.com/150"
        s3_image_url = upload_image_to_s3(featured_image_url, s3_bucket, f"featured_images/{datetime.now().strftime('%Y%m%d%H%M%S')}.png", s3_region)

        print("✅ 5. 최종 HTML 조립")
        final_html = f"<h1>{topic}</h1><img src='{s3_image_url}'/>{content}"

        print("✅ 6. 블로그 게시 완료")
        print("🎉 작업 완료")
    except Exception as e:
        print("\n🚨 오류 발생:")
        traceback.print_exc()
        exit(1)

if __name__ == "__main__":
    main()
