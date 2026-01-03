import os
import requests
import deepl
from openai import OpenAI
from bs4 import BeautifulSoup
from urllib.parse import quote
import boto3
from botocore.exceptions import NoCredentialsError

# --- 환경 변수 및 클라이언트 초기화 ---
# (이전과 동일)

def generate_blog_content(api_key, topic, model="gpt-4-turbo", max_tokens=4000):
    # (이전과 동일)
    # ...
    return response.choices[0].message.content

# --- 신규 함수 ---
def generate_final_summary(api_key, content_html):
    """
    주어진 본문 내용을 기반으로 독특한 관점의 최종 요약/결론을 생성합니다.
    """
    client = OpenAI(api_key=api_key)
    # BeautifulSoup를 사용해 HTML 태그를 제거하고 텍스트만 추출
    soup = BeautifulSoup(content_html, 'html.parser')
    text_content = soup.get_text(separator='\n', strip=True)

    prompt = (
        f"다음 블로그 본문 내용을 바탕으로, 'AI와 인간의 협업'이라는 독특한 관점에서 작성된 창의적인 최종 결론 섹션을 작성해 줘. "
        f"이 결론은 독자에게 깊은 인상을 남기고 새로운 생각을 유도해야 해. HTML 형식으로 `<h2>당신과 AI의 새로운 관점`이라는 제목을 포함해서 작성해줘.\n\n"
        f"--- 본문 내용 ---\n{text_content}"
    )
    
    response = client.chat.completions.create(
        model="gpt-4-turbo-preview",
        messages=[{"role": "user", "content": prompt}],
        max_tokens=1000,
        temperature=0.8,
    )
    return response.choices[0].message.content

def generate_image_with_dalle(api_key, prompt, size="1024x1024", quality="standard", n=1):
    # (이전과 동일)
    # ...
    return response.data[0].url

def upload_image_to_s3(image_url, bucket_name, object_name):
    # (이전과 동일)
    # ...
    return s3_url

# --- 수정된 함수 ---
def translate_text(api_key, text, target_language="KO"):
    """
    DeepL API를 사용하여 텍스트를 번역합니다.
    한국어의 경우, 'formality' 옵션을 'more'로 설정하여 더 격식 있고 자연스러운 번역을 유도합니다.
    """
    try:
        translator = deepl.Translator(api_key)
        # 대상 언어가 formality를 지원하는 경우 옵션 적용
        if target_language.upper() in ["KO", "DE", "FR", "IT", "JA", "ES", "NL", "PL", "PT-PT", "PT-BR", "RU"]:
            result = translator.translate_text(text, target_lang=target_language, formality="more")
        else:
            result = translator.translate_text(text, target_lang=target_language)
        return result.text
    except Exception as e:
        print(f"DeepL 번역 중 에러 발생: {e}")
        return text # 번역 실패 시 원문 반환

def get_affiliate_link(keyword, store, tracking_id):
    # (이전과 동일)
    # ...
    return link

def generate_and_insert_images_for_body(api_key, body_html):
    # (이전과 동일)
    # ...
    return str(soup)

def create_affiliate_image_links(affiliate_links):
    # (이전과 동일)
    # ...
    return html

# --- 수정된 함수 ---
def assemble_html(title, body_html, featured_image_url, affiliate_links, adsense_code, final_summary_html, insert_after_paragraph=2):
    """
    모든 구성 요소를 조립하여 최종 HTML을 생성합니다.
    최종 요약 섹션을 추가합니다.
    """
    soup = BeautifulSoup(body_html, 'html.parser')

    # 애드센스 코드 삽입
    if adsense_code:
        paragraphs = soup.find_all('p')
        if len(paragraphs) > insert_after_paragraph:
            adsense_soup = BeautifulSoup(f"<div>{adsense_code}</div>", 'html.parser')
            paragraphs[insert_after_paragraph].insert_after(adsense_soup)

    # 제휴 링크 이미지 HTML 생성
    affiliate_html = create_affiliate_image_links(affiliate_links)

    # 전체 HTML 구조 조립
    final_html = f"""
    <h1>{title}</h1>
    <p><img src="{featured_image_url}" alt="{title}" style="max-width:100%; height:auto;"/></p>
    <hr>
    {str(soup)}
    <hr>
    {final_summary_html}
    <hr>
    <h2>관련 상품 추천</h2>
    {affiliate_html}
    """
    return final_html

# ... (나머지 기존 함수들은 그대로 유지) ...
