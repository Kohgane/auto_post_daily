import os
import requests
from openai import OpenAI
from bs4 import BeautifulSoup
from urllib.parse import quote
import boto3
from botocore.exceptions import NoCredentialsError

# --- 환경 변수 및 클라이언트 초기화 ---
# (기존 초기화 코드 부분)
# ...

def generate_blog_content(api_key, topic, model="gpt-4-turbo", max_tokens=4000):
    """
    주어진 주제에 대해 블로그 포스트 본문을 생성합니다.
    구조(서론, 본론 3개 이상, 결론)와 길이를 명시하여 품질을 높입니다.
    """
    client = OpenAI(api_key=api_key)
    prompt = (
        f"'{topic}'에 대한 전문적이고 상세한 블로그 포스트를 작성해 줘. 다음 요구사항을 반드시 지켜줘:\n"
        "1. **구조**: '서론', '본론', '결론'의 명확한 구조를 가져야 해.\n"
        "2. **본론**: 최소 3개 이상의 구체적인 소주제를 다루고, 각 소주제는 `<h2>` 태그로 시작해야 해.\n"
        "3. **분량**: 각 소주제에 대해 최소 2~3문단 이상 상세하게 설명하여, 전체 글자 수가 2000자 이상이 되도록 해줘.\n"
        "4. **형식**: HTML 형식으로 작성해 줘. (예: `<p>`, `<h2>`, `<ul>`, `<li>` 등)\n"
        "5. **언어**: 한국어로 작성해줘."
    )
    
    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=max_tokens,
        temperature=0.7,
    )
    return response.choices[0].message.content

def generate_image_with_dalle(api_key, prompt, size="1024x1024", quality="standard", n=1):
    """DALL-E 3를 사용하여 이미지를 생성하고 URL을 반환합니다."""
    client = OpenAI(api_key=api_key)
    response = client.images.generate(
        model="dall-e-3",
        prompt=prompt,
        size=size,
        quality=quality,
        n=n,
    )
    return response.data[0].url

def upload_image_to_s3(image_url, bucket_name, object_name):
    """이미지 URL에서 이미지를 다운로드하여 S3에 업로드하고, S3 URL을 반환합니다."""
    # (기존 함수 내용)
    # ...
    return s3_url

def translate_text(api_key, text, target_language="KO"):
    # (기존 함수 내용)
    # ...
    return translated_text

def get_affiliate_link(keyword, store, tracking_id):
    # (기존 함수 내용)
    # ...
    return link

# --- 신규 함수 ---
def generate_and_insert_images_for_body(api_key, body_html):
    """
    HTML 본문을 파싱하여 각 h2 태그에 맞는 이미지를 생성하고 삽입합니다.
    """
    soup = BeautifulSoup(body_html, 'html.parser')
    h2_tags = soup.find_all('h2')

    for h2 in h2_tags:
        # h2 태그의 텍스트를 이미지 생성 프롬프트로 사용
        image_prompt = f"'{h2.get_text()}' 주제에 맞는 전문적이고 시각적으로 뛰어난 블로그 이미지"
        try:
            # DALL-E로 이미지 생성
            image_url = generate_image_with_dalle(api_key, image_prompt)
            
            # 새 이미지 태그 생성
            new_img_tag = soup.new_tag('img', src=image_url, alt=h2.get_text(), style="max-width:100%; height:auto; margin-top:15px; margin-bottom:15px;")
            
            # h2 태그 바로 다음에 이미지 삽입
            h2.insert_after(new_img_tag)
            
            # 이미지 출처 추가
            source_p = soup.new_tag('p', style="font-size:0.8em; color:#888; text-align:center;")
            source_p.string = f"Image created by DALL-E 3 for '{h2.get_text()}'"
            new_img_tag.insert_after(source_p)

        except Exception as e:
            print(f"Error generating or inserting image for '{h2.get_text()}': {e}")

    return str(soup)

# --- 신규 함수 ---
def create_affiliate_image_links(affiliate_links):
    """
    제휴 링크 딕셔너리를 받아 이미지 기반의 HTML 링크 문자열을 생성합니다.
    (실제 구현에서는 상품 이미지 API를 호출해야 하지만, 여기서는 플레이스홀더를 사용합니다)
    """
    html = "<div style='display:flex; justify-content:space-around; margin-top:20px;'>"
    for store, data in affiliate_links.items():
        keyword = data['keyword']
        url = data['url']
        
        # 실제로는 각 스토어의 상품 검색 API를 호출하여 이미지 URL을 가져와야 합니다.
        # 예시: image_src = get_product_image_from_api(store, keyword)
        # 여기서는 플레이스홀더 이미지를 사용합니다.
        image_src = f"https://via.placeholder.com/150x150.png?text={store}+{quote(keyword)}"
        
        html += f"""
        <div style='text-align:center;'>
            <a href='{url}' target='_blank' rel='noopener sponsored'>
                <img src='{image_src}' alt='{keyword}' style='width:150px; height:150px; border:1px solid #ddd;'>
                <p style='font-size:0.9em; margin-top:5px;'>{keyword} ({store.capitalize()})</p>
            </a>
        </div>
        """
    html += "</div><p style='font-size:0.7em; text-align:center; color:#999;'>이 포스팅은 제휴 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.</p>"
    return html

def assemble_html(title, body_html, featured_image_url, affiliate_links, adsense_code, insert_after_paragraph=2):
    """
    모든 구성 요소를 조립하여 최종 HTML을 생성합니다.
    """
    soup = BeautifulSoup(body_html, 'html.parser')

    # 1. 본문 내 h2 태그에 이미지 자동 삽입 (신규 기능)
    # (이 기능은 enhanced_auto_post.py에서 미리 처리되므로 여기서는 호출하지 않습니다)

    # 2. 애드센스 코드 삽입
    if adsense_code:
        paragraphs = soup.find_all('p')
        if len(paragraphs) > insert_after_paragraph:
            adsense_soup = BeautifulSoup(f"<div>{adsense_code}</div>", 'html.parser')
            paragraphs[insert_after_paragraph].insert_after(adsense_soup)

    # 3. 제휴 링크 이미지 HTML 생성 (신규 기능)
    affiliate_html = create_affiliate_image_links(affiliate_links)

    # 4. 전체 HTML 구조 조립
    final_html = f"""
    <h1>{title}</h1>
    <p><img src="{featured_image_url}" alt="{title}" style="max-width:100%; height:auto;"/></p>
    <hr>
    {str(soup)}
    <hr>
    <h2>관련 상품 추천</h2>
    {affiliate_html}
    """
    return final_html

# ... (나머지 기존 함수들은 그대로 유지) ...
