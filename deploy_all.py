import os
import yaml
import traceback
from datetime import datetime
from dotenv import load_dotenv
import requests
import deepl
from openai import OpenAI
from bs4 import BeautifulSoup
from urllib.parse import quote
import boto3
from wordpress_xmlrpc import Client, WordPressPost
from wordpress_xmlrpc.methods.posts import NewPost
import feedparser

# .env 파일 로드
load_dotenv()

# ==============================================================================
# UTILS: 모든 유틸리티 함수
# ==============================================================================

def load_config():
    workspace = os.getenv("GITHUB_WORKSPACE", ".")
    config_path = os.path.join(workspace, 'config.yaml')
    with open(config_path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)

def get_latest_topic_from_rss():
    url = "https://trends.google.com/trends/trendingsearches/daily/rss?geo=KR"
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3'}
    try:
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
        feed = feedparser.parse(response.content)
        if feed.entries:
            print(f"   - Google Trends 주제 가져오기 성공: {feed.entries[0].title}")
            return feed.entries[0].title
        else:
            raise ValueError("RSS 피드가 비어있습니다.")
    except Exception as e:
        print(f"   - ⚠️ Google Trends 주제 가져오기 실패: {e}")
        print(f"   - 대체 주제를 사용합니다: 최신 AI 기술 동향")
        return "최신 AI 기술 동향"

def generate_text_with_openai(api_key, model, prompt, max_tokens=None):
    client = OpenAI(api_key=api_key)
    messages = [{"role": "user", "content": prompt}]
    response = client.chat.completions.create(model=model, messages=messages, temperature=0.7, max_tokens=max_tokens)
    return response.choices[0].message.content

def generate_image_with_dalle(api_key, prompt):
    client = OpenAI(api_key=api_key)
    response = client.images.generate(model="dall-e-3", prompt=f"A visually stunning blog post image about '{prompt}'. Cinematic, high detail.", size="1024x1024", quality="standard", n=1)
    return response.data[0].url

def upload_image_to_s3(image_url, bucket_name, object_name, region_name):
    s3_client = boto3.client('s3', aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"), aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"), region_name=region_name)
    response = requests.get(image_url, stream=True)
    response.raise_for_status()
    s3_client.upload_fileobj(response.raw, bucket_name, object_name, ExtraArgs={'ContentType': 'image/png'})
    return f"https://{bucket_name}.s3.{region_name}.amazonaws.com/{object_name}"

def post_to_wordpress(site_url, user, pw, title, content):
    client = Client(f"{site_url}/xmlrpc.php", user, pw)
    post = WordPressPost()
    post.title, post.content, post.post_status = title, content, 'publish'
    post.id = client.call(NewPost(post))
    return f"{site_url}/?p={post.id}"

# ==============================================================================
# MAIN LOGIC (알림 기능 없음)
# ==============================================================================

def main():
    try:
        print("✅ 1. 설정 로드")
        config = load_config()
        openai_api_key = os.getenv("OPENAI_API_KEY")
        openai_model = config.get("openai_model", "gpt-3.5-turbo")
        print(f"   - 사용할 OpenAI 모델: {openai_model}")
        
        s3_bucket = os.getenv("S3_BUCKET_NAME")
        s3_region = os.getenv("S3_REGION")
        
        print("✅ 2. 주제 선정")
        topic = get_latest_topic_from_rss()

        print("✅ 3. 콘텐츠 생성")
        keyword_prompt = (f"'{topic}' 주제 블로그 포스트의 제목/키워드 생성. 형식: Title: [영문 제목]\nMain Keyword: [핵심 키워드 1개]")
        keyword_response = generate_text_with_openai(openai_api_key, openai_model, keyword_prompt)
        lines = keyword_response.strip().split('\n')
        title_en = lines[0].replace('Title: ', '').strip()
        main_keyword = lines[1].replace('Main Keyword: ', '').strip()
        print(f"   - 키워드 생성 완료: {main_keyword}")
        
        content_prompt = (f"'{topic}'에 대한 SEO 최적화된 상세 블로그 포스트 작성 (언어: 한국어). 구조: 서론(1-2문단), 본론(h2 제목의 소주제 3개 이상, 각 2-3문단), 결론(1-2문단). 총 1500자 이상, HTML 형식.")
        body_html = generate_text_with_openai(openai_api_key, openai_model, content_prompt, max_tokens=4000)
        print("   - 본문 생성 완료")
        
        print("✅ 4. 대표 이미지 처리")
        featured_image_url = generate_image_with_dalle(openai_api_key, topic)
        s3_image_url = upload_image_to_s3(featured_image_url, s3_bucket, f"featured_images/{datetime.now().strftime('%Y%m%d%H%M%S')}.png", s3_region)
        if not s3_image_url: raise Exception("S3 이미지 업로드 실패")
        print("   - 이미지 S3 업로드 완료")

        print("✅ 5. 최종 HTML 조립")
        final_html = f"<h1>{topic}</h1><p><img src='{s3_image_url}' alt='{topic}' style='max-width:100%;'/></p><hr>{body_html}"
        
        print("✅ 6. 블로그 포스팅")
        wp_conf = config.get('wordpress', {})
        wp_url = "#"
        if wp_conf.get('enabled'):
            wp_url = post_to_wordpress(wp_conf['site_url'], os.getenv("WORDPRESS_USER"), os.getenv("WORDPRESS_PASSWORD"), topic, final_html)
        print(f"   - WP URL: {wp_url}")
        
        print("\n🎉 모든 작업이 성공적으로 완료되었습니다.")

    except Exception:
        print("\n🚨 스크립트 실행 중 오류가 발생했습니다.")
        traceback.print_exc()
        exit(1) # 실패 시 0이 아닌 코드로 종료하여 GitHub Actions에 실패를 알림

if __name__ == "__main__":
    main()
