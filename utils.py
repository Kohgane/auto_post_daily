import os
import requests
import deepl
import yaml
from openai import OpenAI
from bs4 import BeautifulSoup
from urllib.parse import quote
import boto3
from botocore.exceptions import NoCredentialsError
from wordpress_xmlrpc import Client, WordPressPost
from wordpress_xmlrpc.methods.posts import NewPost

# --- 함수 정의 ---

def load_config():
    """config.yaml 파일을 로드합니다."""
    with open('config.yaml', 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)

def get_latest_topic():
    """trends.yaml 파일에서 가장 최근 주제를 가져옵니다."""
    with open('trends.yaml', 'r', encoding='utf-8') as f:
        trends = yaml.safe_load(f)
    latest_trend = sorted(trends, key=lambda x: x['date'], reverse=True)[0]
    return latest_trend['topic']

def generate_title_and_keywords(api_key, topic, model="gpt-4-turbo"):
    """주제에 대한 제목, 메인 키워드, 서브 키워드를 생성합니다."""
    client = OpenAI(api_key=api_key)
    prompt = (
        f"'{topic}'을 주제로 하는 블로그 포스트의 제목과 키워드를 생성해 줘. 다음 형식에 맞춰서 응답해 줘:\n"
        "Title: [주제를 잘 나타내는 영어 제목]\n"
        "Main Keyword: [가장 중요한 핵심 키워드 1개]\n"
        "Sub Keywords: [관련 서브 키워드 5개, 쉼표로 구분]"
    )
    response = client.chat.completions.create(model=model, messages=[{"role": "user", "content": prompt}], temperature=0.7)
    content = response.choices[0].message.content
    lines = content.strip().split('\n')
    title_en = lines[0].replace('Title: ', '').strip()
    main_keyword = lines[1].replace('Main Keyword: ', '').strip()
    sub_keywords = [kw.strip() for kw in lines[2].replace('Sub Keywords: ', '').split(',')]
    return title_en, main_keyword, sub_keywords

def generate_refined_title(api_key, main_content_html, model="gpt-4-turbo"):
    """생성된 본문을 기반으로 더 매력적이고 함축적인 최종 제목을 생성합니다."""
    client = OpenAI(api_key=api_key)
    soup = BeautifulSoup(main_content_html, 'html.parser')
    text_content = soup.get_text(separator='\n', strip=True)
    prompt = (
        f"다음 블로그 본문을 요약하여, SEO에 최적화된 가장 매력적인 제목을 '영문 제목 — 한글 제목' 형식으로 만들어줘.\n\n"
        f"--- 본문 내용 ---\n{text_content[:3000]}"
    )
    response = client.chat.completions.create(model=model, messages=[{"role": "user", "content": prompt}], max_tokens=200, temperature=0.8)
    refined_title = response.choices[0].message.content.strip()
    if '—' in refined_title:
        title_en, title_ko = [t.strip() for t in refined_title.split('—', 1)]
    else:
        title_en = refined_title
        title_ko = translate_text(os.getenv("DEEPL_API_KEY"), refined_title, "KO")
    return title_en, title_ko

def generate_blog_content(api_key, topic, main_keyword, sub_keywords, model="gpt-4-turbo", max_tokens=4000):
    """주어진 주제, 키워드로 구조화된 블로그 포스트의 HTML 콘텐츠를 생성합니다."""
    client = OpenAI(api_key=api_key)
    prompt = f"""
    Please write a high-quality, detailed, and SEO-optimized blog post on the following topic.
    **Topic:** "{topic}"
    **Main Keyword:** "{main_keyword}"
    **Sub Keywords:** "{', '.join(sub_keywords)}"
    **Language:** "Korean"
    **The post MUST follow this structure strictly:**
    1.  **Introduction (1-2 paragraphs):** Briefly introduce the topic and explain its importance.
    2.  **Main Body (at least 3 distinct sub-sections):**
        *   Each sub-section must start with an `<h2>` heading.
        *   Each sub-section should explore a different aspect of the topic, using the provided sub-keywords.
        *   Provide in-depth information, detailed explanations, or practical examples within each sub-section. Each should be at least 2-3 paragraphs long.
    3.  **Conclusion (1-2 paragraphs):** Summarize the key points and provide a concluding thought.
    **Formatting Rules:**
    *   Use HTML tags for formatting (e.g., `<h2>`, `<p>`, `<strong>`).
    *   Ensure the entire article is well-organized, coherent, and provides real value to the reader.
    *   The total length should be substantial, aiming for over 1500 words.
    *   The final output must be only the HTML content of the post, without any other text or explanation.
    """
    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "system", "content": "You are a professional blog post writer who is an expert in SEO."}, {"role": "user", "content": prompt}],
        temperature=0.7,
        max_tokens=max_tokens,
    )
    return response.choices[0].message.content

def generate_final_summary(api_key, main_content_html, topic, model="gpt-4-turbo"):
    """본문 내용을 기반으로 AI와 블로거의 공동 관점에서 독특한 최종 요약을 생성합니다."""
    client = OpenAI(api_key=api_key)
    soup = BeautifulSoup(main_content_html, 'html.parser')
    text_content = soup.get_text(separator='\n', strip=True)
    prompt = (
        f"'{topic}'에 대한 다음 블로그 본문을 바탕으로, 'AI와 인간 블로거의 협업'이라는 독특한 관점에서 작성된 창의적인 최종 결론 섹션을 작성해 줘. "
        f"이 결론은 독자에게 깊은 인상을 남기고 새로운 생각을 유도해야 해. HTML 형식으로 `<h2>당신과 AI의 새로운 관점`이라는 제목을 포함해서 작성해줘.\n\n"
        f"--- 본문 내용 ---\n{text_content[:3000]}"
    )
    response = client.chat.completions.create(model=model, messages=[{"role": "user", "content": prompt}], max_tokens=1000, temperature=0.8)
    return response.choices[0].message.content

def generate_image_with_dalle(api_key, prompt, size="1024x1024", quality="standard", n=1):
    """DALL-E 3를 사용하여 이미지를 생성하고 URL을 반환합니다."""
    client = OpenAI(api_key=api_key)
    response = client.images.generate(model="dall-e-3", prompt=f"A visually stunning and professional blog post image about '{prompt}'. Cinematic, high detail.", size=size, quality=quality, n=n)
    return response.data[0].url

def upload_image_to_s3(image_url, bucket_name, object_name, region_name):
    """이미지 URL에서 이미지를 다운로드하여 S3에 업로드하고, S3 URL을 반환합니다."""
    s3_client = boto3.client('s3', aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"), aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"), region_name=region_name)
    try:
        response = requests.get(image_url, stream=True)
        response.raise_for_status()
        s3_client.upload_fileobj(response.raw, bucket_name, object_name, ExtraArgs={'ContentType': 'image/png'})
        s3_url = f"https://{bucket_name}.s3.{region_name}.amazonaws.com/{object_name}"
        return s3_url
    except NoCredentialsError:
        print("S3 credentials not available.")
        return None
    except Exception as e:
        print(f"Error uploading image to S3: {e}")
        return None

def translate_text(api_key, text, target_language="KO"):
    """DeepL API를 사용하여 텍스트를 번역합니다. 'formality' 옵션을 'more'로 설정합니다."""
    if not api_key:
        print("DeepL API key is not set. Skipping translation.")
        return text
    try:
        translator = deepl.Translator(api_key)
        if target_language.upper() in ["KO", "DE", "FR", "IT", "JA", "ES", "NL", "PL", "PT-PT", "PT-BR", "RU"]:
            result = translator.translate_text(text, target_lang=target_language, formality="more")
        else:
            result = translator.translate_text(text, target_lang=target_language)
        return result.text
    except Exception as e:
        print(f"DeepL translation error: {e}")
        return text

def get_affiliate_link(keyword, store, tracking_id):
    """쿠팡/아마존 제휴 링크를 생성합니다."""
    encoded_keyword = quote(keyword)
    if store == "coupang":
        return f"https://www.coupang.com/np/search?q={encoded_keyword}&channel=user&sorter=salePriceAsc&listSize=36&brand=&offerCondition=&rating=0&page=1&rocketAll=false&searchIndexingToken=&backgroundColor=&component=&shoeSize=false&screenSize=false&rightsUrl=https://link.coupang.com/a/{tracking_id}"
    elif store == "amazon":
        return f"https://www.amazon.com/s?k={encoded_keyword}&tag={tracking_id}"
    return ""

def generate_and_insert_images_for_body(api_key, body_html):
    """HTML 본문을 파싱하여 각 h2 태그에 맞는 이미지를 생성하고 삽입합니다."""
    soup = BeautifulSoup(body_html, 'html.parser')
    h2_tags = soup.find_all('h2')
    for h2 in h2_tags:
        image_prompt = h2.get_text()
        try:
            image_url = generate_image_with_dalle(api_key, image_prompt)
            new_img_tag = soup.new_tag('img', src=image_url, alt=image_prompt, style="max-width:100%; height:auto; margin-top:15px; margin-bottom:15px; border-radius:10px;")
            h2.insert_after(new_img_tag)
            source_p = soup.new_tag('p', style="font-size:0.8em; color:#888; text-align:center;")
            source_p.string = f"Image for '{image_prompt}'"
            new_img_tag.insert_after(source_p)
        except Exception as e:
            print(f"Error generating/inserting image for '{image_prompt}': {e}")
    return str(soup)

def create_affiliate_image_links(affiliate_links):
    """제휴 링크 딕셔너리를 받아 이미지 기반의 HTML 링크 문자열을 생성합니다."""
    if not affiliate_links: return ""
    html = "<div style='display:flex; flex-wrap:wrap; justify-content:space-around; margin-top:20px;'>"
    for store, data in affiliate_links.items():
        keyword, url = data['keyword'], data['url']
        image_src = f"https://via.placeholder.com/150x150.png?text={store}+{quote(keyword)}"
        html += f"""
        <div style='text-align:center; margin:10px;'>
            <a href='{url}' target='_blank' rel='noopener sponsored'>
                <img src='{image_src}' alt='{keyword}' style='width:150px; height:150px; border:1px solid #ddd; border-radius:8px;'>
                <p style='font-size:0.9em; margin-top:5px;'>{keyword} ({store.capitalize()})</p>
            </a>
        </div>
        """
    html += "</div><p style='font-size:0.7em; text-align:center; color:#999;'>이 포스팅은 제휴 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.</p>"
    return html

def assemble_html(title, body_html, featured_image_url, affiliate_links, adsense_code, final_summary_html, insert_after_paragraph=2):
    """모든 구성 요소를 조립하여 최종 HTML을 생성합니다."""
    soup = BeautifulSoup(body_html, 'html.parser')
    if adsense_code:
        paragraphs = soup.find_all('p')
        if len(paragraphs) > insert_after_paragraph:
            adsense_soup = BeautifulSoup(f"<div>{adsense_code}</div>", 'html.parser')
            paragraphs[insert_after_paragraph].insert_after(adsense_soup)
    affiliate_html = create_affiliate_image_links(affiliate_links)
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

def post_to_wordpress(site_url, username, password, title, content):
    """워드프레스에 포스트를 발행합니다."""
    client = Client(f"{site_url}/xmlrpc.php", username, password)
    post = WordPressPost()
    post.title = title
    post.content = content
    post.post_status = 'publish'
    post.id = client.call(NewPost(post))
    return f"{site_url}/?p={post.id}"

def post_to_blogger(blog_id, title, content, is_draft=False):
    """블로거에 포스트를 발행합니다. (기존 로직을 따라야 함 - 여기서는 플레이스홀더)"""
    print(f"Blogger posting for '{title}' (placeholder). Implement with Google API client.")
    # 사용자의 기존 blogger 포스팅 로직이 여기에 와야 합니다.
    # from googleapiclient.discovery import build
    # credentials = ... (load credentials)
    # service = build('blogger', 'v3', credentials=credentials)
    # body = {'title': title, 'content': content}
    # posts = service.posts()
    # result = posts.insert(blogId=blog_id, body=body, isDraft=is_draft).execute()
    # return result['url']
    return f"https://placeholder-blog.blogspot.com/posted/{quote(title)}"

def send_telegram_message(bot_token, chat_id, message):
    """텔레그램으로 메시지를 보냅니다."""
    if not bot_token or not chat_id:
        print("Telegram Bot Token or Chat ID is not set. Skipping notification.")
        return
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    # 텔레그램 메시지 최대 길이(4096자)에 맞게 자르기
    max_len = 4096
    if len(message) > max_len:
        message = message[:max_len - 15] + "\n... (로그 잘림)"
    payload = {'chat_id': chat_id, 'text': message, 'parse_mode': 'HTML'}
    try:
        response = requests.post(url, json=payload)
        response.raise_for_status()
        print("Telegram message sent successfully.")
    except requests.exceptions.RequestException as e:
        print(f"Failed to send Telegram message: {e}")
