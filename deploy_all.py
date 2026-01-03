import os
import yaml
from dotenv import load_dotenv
import traceback
import requests
import html
from datetime import datetime
import deepl
from openai import OpenAI
from bs4 import BeautifulSoup
from urllib.parse import quote
import boto3
from botocore.exceptions import NoCredentialsError
from wordpress_xmlrpc import Client, WordPressPost
from wordpress_xmlrpc.methods.posts import NewPost
from pytrends.request import TrendReq # pytrends 라이브러리 직접 사용

# .env 파일 로드
load_dotenv()

# ==============================================================================
# 1. 최종 보고 및 알림 기능
# ==============================================================================

def escape_html(text):
    return html.escape(str(text))

def send_telegram_message(bot_token, chat_id, message):
    if not bot_token or not chat_id:
        print("텔레그램 설정이 없어 알림을 건너뜁니다.")
        return

    max_len = 4096
    if len(message) > max_len:
        message = message[:max_len - 20] + "\n...(로그 잘림)..."

    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {'chat_id': chat_id, 'text': message, 'parse_mode': 'HTML'}
    
    try:
        requests.post(url, json=payload).raise_for_status()
    except requests.exceptions.RequestException as e:
        print(f"텔레그램 메시지 전송 실패: {e}")

# ==============================================================================
# 2. 포스팅에 필요한 모든 유틸리티 함수
# ==============================================================================

# --- 트렌드 가져오기 ---
def get_latest_topic():
    print("   - Google Trends에서 최신 주제 가져오는 중...")
    pytrends = TrendReq(hl='ko-KR', tz=540)
    trending_searches_df = pytrends.trending_searches(pn='south_korea')
    latest_topic = trending_searches_df.iloc[0, 0]
    if not latest_topic:
        raise Exception("Google Trends에서 주제를 가져오지 못했습니다.")
    return latest_topic

# --- OpenAI 관련 ---
def generate_title_and_keywords(api_key, topic):
    client = OpenAI(api_key=api_key)
    prompt = (f"'{topic}' 주제 블로그 포스트의 제목/키워드 생성. 형식: Title: [영문 제목]\nMain Keyword: [핵심 키워드 1개]\nSub Keywords: [서브 키워드 5개, 쉼표 구분]")
    response = client.chat.completions.create(model="gpt-4-turbo", messages=[{"role": "user", "content": prompt}], temperature=0.7)
    lines = response.choices[0].message.content.strip().split('\n')
    return (lines[0].replace('Title: ', '').strip(), lines[1].replace('Main Keyword: ', '').strip(), [kw.strip() for kw in lines[2].replace('Sub Keywords: ', '').split(',')])

def generate_blog_content(api_key, topic, main_keyword, sub_keywords):
    client = OpenAI(api_key=api_key)
    prompt = (f"'{topic}'에 대한 SEO 최적화된 상세 블로그 포스트 작성 (언어: 한국어). 구조: 서론(1-2문단), 본론(h2 제목의 소주제 3개 이상, 각 2-3문단), 결론(1-2문단). 총 1500자 이상, HTML 형식.")
    response = client.chat.completions.create(model="gpt-4-turbo", messages=[{"role": "system", "content": "You are a professional SEO blog writer."}, {"role": "user", "content": prompt}], temperature=0.7, max_tokens=4000)
    return response.choices[0].message.content

def generate_image_with_dalle(api_key, prompt):
    client = OpenAI(api_key=api_key)
    response = client.images.generate(model="dall-e-3", prompt=f"A visually stunning blog post image about '{prompt}'. Cinematic, high detail.", size="1024x1024", quality="standard", n=1)
    return response.data[0].url

# --- 기타 유틸리티 ---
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
# 3. 메인 실행 로직
# ==============================================================================

def main():
    log_body = []
    is_successful = False
    
    try:
        # --- 설정 및 환경 변수 로드 ---
        log_body.append("✅ 1. 설정 로드")
        workspace = os.getenv("GITHUB_WORKSPACE", ".")
        with open(os.path.join(workspace, 'config.yaml'), 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        
        openai_api_key = os.getenv("OPENAI_API_KEY")
        s3_bucket = os.getenv("S3_BUCKET_NAME")
        s3_region = os.getenv("S3_REGION")
        
        # --- 주제 선정 (직접 실행) ---
        log_body.append("✅ 2. 주제 선정")
        topic = get_latest_topic()
        log_body.append(f"   - 주제: {topic}")

        # --- 콘텐츠 생성 및 포스팅 ---
        log_body.append("✅ 3. 콘텐츠 생성 및 포스팅 시작")
        title_en, main_keyword, sub_keywords = generate_title_and_keywords(openai_api_key, topic)
        log_body.append(f"   - 키워드 생성 완료: {main_keyword}")
        
        body_html = generate_blog_content(openai_api_key, topic, main_keyword, sub_keywords)
        log_body.append("   - 본문 생성 완료")
        
        featured_image_url = generate_image_with_dalle(openai_api_key, title_en)
        log_body.append("   - 대표 이미지 생성 완료")
        
        s3_image_url = upload_image_to_s3(featured_image_url, s3_bucket, f"featured_images/{datetime.now().strftime('%Y%m%d%H%M%S')}.png", s3_region)
        if not s3_image_url: raise Exception("S3 이미지 업로드 실패")
        log_body.append("   - S3 업로드 완료")

        # HTML 조립
        final_html = f"<h1>{topic}</h1><p><img src='{s3_image_url}' alt='{topic}' style='max-width:100%;'/></p><hr>{body_html}"
        log_body.append("   - 최종 HTML 조립 완료")

        # 워드프레스 포스팅
        wp_conf = config.get('wordpress', {})
        if wp_conf.get('enabled'):
            wp_url = post_to_wordpress(wp_conf['site_url'], os.getenv("WORDPRESS_USER"), os.getenv("WORDPRESS_PASSWORD"), topic, final_html)
            log_body.append(f"   - 워드프레스 포스팅 성공: {wp_url}")
        
        is_successful = True

    except Exception as e:
        log_body.append(f"🚨 <b>오류 발생:</b>\n<pre>{escape_html(traceback.format_exc())}</pre>")
        is_successful = False
    
    finally:
        # --- 최종 보고 ---
        if is_successful:
            header = "🎉 <b>Deploy posts</b> ✅ 성공"
        else:
            header = "🚨 <b>Deploy posts</b> ❌ 실패"

        try:
            version = config.get('blog_version', 'N/A')
        except NameError:
            version = "N/A"
            
        run_id, repo = os.getenv('GITHUB_RUN_ID'), os.getenv('GITHUB_REPOSITORY')
        info_line = f"<i>V{version}</i> | <a href='https://github.com/{repo}/actions/runs/{run_id}'>Actions 로그</a>" if repo and run_id else f"<i>V{version}</i>"

        final_report = f"{header}\n{info_line}\n\n" + "\n".join(log_body)
        
        print("\n--- 최종 작업 보고서 ---\n" + final_report + "\n--------------------")
        send_telegram_message(os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID"), final_report)

        if not is_successful:
            exit(1)

if __name__ == "__main__":
    main()
