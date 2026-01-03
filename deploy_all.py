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
import html

# .env 파일 로드
load_dotenv()

# ==============================================================================
# UTILS: 모든 유틸리티 함수
# ==============================================================================

def escape_html(text):
    return html.escape(str(text))

def send_telegram_message(bot_token, chat_id, message):
    if not bot_token or not chat_id:
        print("텔레그램 설정이 없어 알림을 건너뜁니다.")
        return
    max_len, url = 4096, f"https://api.telegram.org/bot{bot_token}/sendMessage"
    if len(message) > max_len: message = message[:max_len - 20] + "\n...(로그 잘림)..."
    payload = {'chat_id': chat_id, 'text': message, 'parse_mode': 'HTML'}
    try:
        requests.post(url, json=payload).raise_for_status()
        print("최종 텔레그램 보고서 전송 성공.")
    except requests.exceptions.RequestException as e:
        print(f"텔레그램 보고서 전송 실패: {e}")

def load_config():
    workspace = os.getenv("GITHUB_WORKSPACE", ".")
    config_path = os.path.join(workspace, 'config.yaml')
    with open(config_path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)

def get_latest_topic_from_rss():
    """
    User-Agent를 추가하고, 실패 시 대체 주제를 사용하여 Google Trends 토픽을 가져옵니다.
    """
    log_messages = []
    url = "https://trends.google.com/trends/trendingsearches/daily/rss?geo=KR"
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }
    fallback_topic = "최신 AI 기술 동향"
    
    try:
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
        feed = feedparser.parse(response.content)
        if feed.entries:
            latest_topic = feed.entries[0].title
            log_messages.append(f"   - Google Trends 주제 가져오기 성공: {latest_topic}")
            return latest_topic, log_messages
        else:
            raise ValueError("RSS 피드가 비어있습니다.")
    except Exception as e:
        log_messages.append(f"   - ⚠️ Google Trends 주제 가져오기 실패: {e}")
        log_messages.append(f"   - 대체 주제를 사용합니다: {fallback_topic}")
        return fallback_topic, log_messages

# (이하 포스팅 유틸리티 함수들은 이전과 동일)
def generate_title_and_keywords(api_key, topic, model="gpt-4-turbo"):
    client = OpenAI(api_key=api_key)
    prompt = (f"'{topic}' 주제 블로그 포스트의 제목/키워드 생성. 형식: Title: [영문 제목]\nMain Keyword: [핵심 키워드 1개]\nSub Keywords: [서브 키워드 5개, 쉼표 구분]")
    response = client.chat.completions.create(model=model, messages=[{"role": "user", "content": prompt}], temperature=0.7)
    lines = response.choices[0].message.content.strip().split('\n')
    return (lines[0].replace('Title: ', '').strip(), lines[1].replace('Main Keyword: ', '').strip(), [kw.strip() for kw in lines[2].replace('Sub Keywords: ', '').split(',')])

def generate_blog_content(api_key, topic, main_keyword, sub_keywords, model="gpt-4-turbo", max_tokens=4000):
    client = OpenAI(api_key=api_key)
    prompt = (f"'{topic}'에 대한 SEO 최적화된 상세 블로그 포스트 작성 (언어: 한국어). 구조: 서론(1-2문단), 본론(h2 제목의 소주제 3개 이상, 각 2-3문단), 결론(1-2문단). 총 1500자 이상, HTML 형식.")
    response = client.chat.completions.create(model=model, messages=[{"role": "system", "content": "You are a professional SEO blog writer."}, {"role": "user", "content": prompt}], temperature=0.7, max_tokens=max_tokens)
    return response.choices[0].message.content

def generate_image_with_dalle(api_key, prompt, size="1024x1024", quality="standard"):
    client = OpenAI(api_key=api_key)
    response = client.images.generate(model="dall-e-3", prompt=f"A visually stunning and professional blog post image about '{prompt}'. Cinematic, high detail.", size=size, quality=quality, n=1)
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
# MAIN LOGIC
# ==============================================================================

def main():
    log_messages = []
    is_successful = False
    config = {}
    
    try:
        log_messages.append("✅ 1. 설정 로드")
        config = load_config()
        openai_api_key = os.getenv("OPENAI_API_KEY")
        s3_bucket, s3_region = os.getenv("S3_BUCKET_NAME"), os.getenv("S3_REGION")
        
        log_messages.append("✅ 2. 주제 선정 (from Google Trends RSS)")
        topic, topic_logs = get_latest_topic_from_rss()
        log_messages.extend(topic_logs)

        log_messages.append("✅ 3. 콘텐츠 생성")
        _, main_keyword, _ = generate_title_and_keywords(openai_api_key, topic)
        body_html = generate_blog_content(openai_api_key, topic, main_keyword, [])
        log_messages.append(f"   - 본문 생성 완료 (주제: {main_keyword})")
        
        log_messages.append("✅ 4. 대표 이미지 처리")
        featured_image_url = generate_image_with_dalle(openai_api_key, topic)
        s3_image_url = upload_image_to_s3(featured_image_url, s3_bucket, f"featured_images/{datetime.now().strftime('%Y%m%d%H%M%S')}.png", s3_region)
        if not s3_image_url: raise Exception("S3 이미지 업로드 실패")
        log_messages.append("   - 이미지 S3 업로드 완료")

        log_messages.append("✅ 5. 최종 HTML 조립")
        final_html = f"<h1>{topic}</h1><p><img src='{s3_image_url}' alt='{topic}' style='max-width:100%;'/></p><hr>{body_html}"
        
        log_messages.append("✅ 6. 블로그 포스팅")
        wp_conf = config.get('wordpress', {})
        wp_url = "#"
        if wp_conf.get('enabled'):
            wp_url = post_to_wordpress(wp_conf['site_url'], os.getenv("WORDPRESS_USER"), os.getenv("WORDPRESS_PASSWORD"), topic, final_html)
        log_messages.append(f"   - WP URL: {wp_url}")
        
        is_successful = True

    except Exception:
        # 실패 시 전체 트레이스백을 로그에 추가
        log_messages.append(f"\n🚨 <b>스크립트 실행 중 오류 발생:</b>\n<pre>{escape_html(traceback.format_exc())}</pre>")
        is_successful = False
    
    finally:
        # --- 최종 알림 전송 (단 한번만 실행됨) ---
        header = "🎉 <b>Deploy posts</b> ✅ 성공" if is_successful else "🚨 <b>Deploy posts</b> ❌ 실패"
        
        version = config.get('blog_version', 'N/A') if config else "N/A"
        
        run_id, repo = os.getenv('GITHUB_RUN_ID'), os.getenv('GITHUB_REPOSITORY')
        info_line = f"<i>V{version}</i>"
        if repo and run_id:
            info_line += f" | <a href='https://github.com/{repo}/actions/runs/{run_id}'>Actions 로그</a>"

        # 최종 보고서 조합
        log_body = "\n".join(log_messages)
        final_report = f"{header}\n{info_line}\n\n<pre>{log_body}</pre>"
        
        print("\n--- 최종 작업 보고서 ---\n" + final_report + "\n--------------------")
        send_telegram_message(os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID"), final_report)

        if not is_successful:
            exit(1)

if __name__ == "__main__":
    main()
