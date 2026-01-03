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
from botocore.exceptions import NoCredentialsError
from wordpress_xmlrpc import Client, WordPressPost
from wordpress_xmlrpc.methods.posts import NewPost

# .env 파일에서 환경 변수 로드
load_dotenv()

# --- GitHub Actions 환경을 위한 경로 설정 ---
# 스크립트가 실행되는 위치를 기준으로 절대 경로를 만듭니다.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, 'config.yaml')
TRENDS_PATH = os.path.join(BASE_DIR, 'trends.yaml')


# ==============================================================================
# UTILS: 모든 유틸리티 함수를 이 파일 안에 직접 정의
# ==============================================================================

def load_config():
    with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)

def get_latest_topic():
    with open(TRENDS_PATH, 'r', encoding='utf-8') as f:
        trends = yaml.safe_load(f)
    return sorted(trends, key=lambda x: x['date'], reverse=True)[0]['topic']

# (이하 나머지 모든 유틸리티 함수는 이전과 동일하게 유지됩니다)
def generate_title_and_keywords(api_key, topic, model="gpt-4-turbo"):
    client = OpenAI(api_key=api_key)
    prompt = (f"'{topic}' 주제 블로그 포스트의 제목/키워드 생성. 형식: Title: [영문 제목]\nMain Keyword: [핵심 키워드 1개]\nSub Keywords: [서브 키워드 5개, 쉼표 구분]")
    response = client.chat.completions.create(model=model, messages=[{"role": "user", "content": prompt}], temperature=0.7)
    lines = response.choices[0].message.content.strip().split('\n')
    return (lines[0].replace('Title: ', '').strip(), 
            lines[1].replace('Main Keyword: ', '').strip(), 
            [kw.strip() for kw in lines[2].replace('Sub Keywords: ', '').split(',')])

def generate_refined_title(api_key, text_content, model="gpt-4-turbo"):
    client = OpenAI(api_key=api_key)
    prompt = f"다음 본문을 요약하여 SEO에 최적화된 제목을 '영문 제목 — 한글 제목' 형식으로 만들어줘.\n\n--- 본문 ---\n{text_content[:3000]}"
    response = client.chat.completions.create(model=model, messages=[{"role": "user", "content": prompt}], max_tokens=200, temperature=0.8)
    refined_title = response.choices[0].message.content.strip()
    return [t.strip() for t in refined_title.split('—', 1)] if '—' in refined_title else (refined_title, translate_text(os.getenv("DEEPL_API_KEY"), refined_title, "KO"))

def generate_blog_content(api_key, topic, main_keyword, sub_keywords, model="gpt-4-turbo", max_tokens=4000):
    client = OpenAI(api_key=api_key)
    prompt = (f"'{topic}'에 대한 SEO 최적화된 상세 블로그 포스트 작성 (언어: 한국어). 구조: 서론(1-2문단), 본론(h2 제목의 소주제 3개 이상, 각 2-3문단), 결론(1-2문단). 총 1500자 이상, HTML 형식.")
    response = client.chat.completions.create(model=model, messages=[{"role": "system", "content": "You are a professional SEO blog writer."}, {"role": "user", "content": prompt}], temperature=0.7, max_tokens=max_tokens)
    return response.choices[0].message.content

def generate_final_summary(api_key, text_content, topic, model="gpt-4-turbo"):
    client = OpenAI(api_key=api_key)
    prompt = f"'{topic}' 본문을 바탕으로 'AI와 인간의 협업' 관점에서 창의적인 최종 결론 작성. HTML 형식, `<h2>당신과 AI의 새로운 관점` 제목 포함.\n\n--- 본문 ---\n{text_content[:3000]}"
    response = client.chat.completions.create(model=model, messages=[{"role": "user", "content": prompt}], max_tokens=1000, temperature=0.8)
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

def translate_text(api_key, text, target_language="KO"):
    if not api_key: return text
    try:
        translator = deepl.Translator(api_key)
        formality_option = "more" if target_language.upper() in ["KO", "DE", "FR", "IT", "JA", "ES", "NL", "PL", "PT-PT", "PT-BR", "RU"] else "default"
        return translator.translate_text(text, target_lang=target_language, formality=formality_option).text
    except Exception: return text

def get_affiliate_link(keyword, store, tracking_id):
    encoded_keyword = quote(keyword)
    if store == "coupang": return f"https://www.coupang.com/np/search?q={encoded_keyword}&channel=user&sorter=salePriceAsc&listSize=36&rightsUrl=https://link.coupang.com/a/{tracking_id}"
    if store == "amazon": return f"https://www.amazon.com/s?k={encoded_keyword}&tag={tracking_id}"
    return ""

def generate_and_insert_images_for_body(api_key, body_html):
    soup = BeautifulSoup(body_html, 'html.parser')
    for h2 in soup.find_all('h2'):
        try:
            prompt = h2.get_text()
            image_url = generate_image_with_dalle(api_key, prompt)
            img_tag = soup.new_tag('img', src=image_url, alt=prompt, style="max-width:100%; height:auto; margin:15px 0; border-radius:10px;")
            h2.insert_after(img_tag)
        except Exception as e: print(f"Image insertion error: {e}")
    return str(soup)

def create_affiliate_image_links(links):
    if not links: return ""
    html = "<div style='display:flex; flex-wrap:wrap; justify-content:space-around; margin-top:20px;'>"
    for store, data in links.items():
        html += f"<div style='text-align:center; margin:10px;'><a href='{data['url']}' target='_blank' rel='noopener sponsored'><img src='https://via.placeholder.com/150x150.png?text={store}+{quote(data['keyword'])}' alt='{data['keyword']}' style='width:150px; height:150px; border:1px solid #ddd; border-radius:8px;'><p>{data['keyword']} ({store.capitalize()})</p></a></div>"
    html += "</div><p style='font-size:0.7em; text-align:center; color:#999;'>이 포스팅은 제휴 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.</p>"
    return html

def assemble_html(title, body, featured_img, affiliate_links, ads_code, summary, insert_para=2):
    soup = BeautifulSoup(body, 'html.parser')
    if ads_code:
        paras = soup.find_all('p')
        if len(paras) > insert_para: paras[insert_para].insert_after(BeautifulSoup(f"<div>{ads_code}</div>", 'html.parser'))
    affiliate_html = create_affiliate_image_links(affiliate_links)
    return f"<h1>{title}</h1><p><img src='{featured_img}' alt='{title}' style='max-width:100%;'/></p><hr>{str(soup)}<hr>{summary}<hr><h2>관련 상품 추천</h2>{affiliate_html}"

def post_to_wordpress(site_url, user, pw, title, content):
    client = Client(f"{site_url}/xmlrpc.php", user, pw)
    post = WordPressPost()
    post.title, post.content, post.post_status = title, content, 'publish'
    post.id = client.call(NewPost(post))
    return f"{site_url}/?p={post.id}"

def post_to_blogger(blog_id, title, content):
    print(f"Blogger posting for '{title}' (placeholder).")
    return f"https://placeholder-blog.blogspot.com/posted/{quote(title)}"

# ==============================================================================
# MAIN LOGIC (알림 기능 제거됨)
# ==============================================================================

def main():
    try:
        print("✅ 1. 설정 로드")
        config = load_config()
        openai_api_key = os.getenv("OPENAI_API_KEY")
        s3_bucket, s3_region = os.getenv("S3_BUCKET_NAME"), os.getenv("S3_REGION")
        
        print("✅ 2. 주제 선정")
        topic = get_latest_topic()
        print(f"   - 주제: {topic}")

        print("✅ 3. 콘텐츠 생성")
        _, main_keyword, sub_keywords = generate_title_and_keywords(openai_api_key, topic)
        body_html = generate_blog_content(openai_api_key, topic, main_keyword, sub_keywords)

        print("✅ 4. 콘텐츠 개선")
        soup = BeautifulSoup(body_html, 'html.parser')
        title_en, title_ko = generate_refined_title(openai_api_key, soup.get_text())
        print(f"   - 최종 제목: {title_ko}")
        body_html_with_images = generate_and_insert_images_for_body(openai_api_key, body_html)
        final_summary_html = generate_final_summary(openai_api_key, soup.get_text(), topic)
        
        print("✅ 5. 대표 이미지 처리")
        featured_image_url = generate_image_with_dalle(openai_api_key, title_en)
        s3_image_url = upload_image_to_s3(featured_image_url, s3_bucket, f"featured_images/{datetime.now().strftime('%Y%m%d%H%M%S')}.png", s3_region)
        if not s3_image_url: raise Exception("S3 이미지 업로드 실패")
        
        print("✅ 6. 제휴 링크 생성")
        aff_ids = config.get('affiliate_ids', {})
        aff_links = {}
        if aff_ids.get('coupang'): aff_links['coupang'] = {'keyword': main_keyword, 'url': get_affiliate_link(main_keyword, "coupang", aff_ids['coupang'])}
        if aff_ids.get('amazon') and sub_keywords: aff_links['amazon'] = {'keyword': sub_keywords[0], 'url': get_affiliate_link(sub_keywords[0], "amazon", aff_ids['amazon'])}

        print("✅ 7. 최종 HTML 조립")
        final_html = assemble_html(title_ko, body_html_with_images, s3_image_url, aff_links, config.get('adsense_code', ''), final_summary_html)

        print("✅ 8. 블로그 포스팅")
        wp_conf, bl_conf = config.get('wordpress', {}), config.get('blogger', {})
        wp_url = post_to_wordpress(wp_conf['site_url'], os.getenv("WORDPRESS_USER"), os.getenv("WORDPRESS_PASSWORD"), title_ko, final_html) if wp_conf.get('enabled') else "#"
        bl_url = post_to_blogger(bl_conf['blog_id'], title_ko, final_html) if bl_conf.get('enabled') else "#"
        
        # 성공 로그를 표준 출력으로 명확하게 전달
        print("\n🎉 [SUCCESS] Deploy posts successful!")
        print(f"V{config.get('blog_version', 'N/A')} - {topic}")
        print(f"WP: {wp_url}\nBlog: {bl_url}")

    except Exception as e:
        # 실패 시 에러를 출력하고 sys.exit(1)을 통해 deploy_all.py에 실패를 명확히 전달
        print(f"\n🚨 [ERROR] Deploy posts failed!")
        print(f"Error details: {e}")
        traceback.print_exc()
        exit(1)

if __name__ == "__main__":
    main()
