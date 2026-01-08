import os
import requests

def create_content_for_post(category):
    """
    Generates HTML content for a given category.
    """
    # 카테고리 기반으로 콘텐츠 생성
    return f"<html><body><h1>Post for category: {category}</h1><p>This is your auto-generated post.</p></body></html>"

def save_html_content(category):
    """
    Generates and saves HTML content to a file.
    """
    print(f"[INFO] Generating content for category: {category}")
    generated_content = create_content_for_post(category)
    output_dir = "out"  # 콘텐츠를 저장할 디렉토리
    output_file = f"{output_dir}/post_{category}.html"  # 저장될 HTML 파일 이름
    os.makedirs(output_dir, exist_ok=True)  # 경로가 없으면 생성
    try:
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(generated_content)
        print(f"[INFO] HTML content saved successfully at {output_file}")
    except Exception as e:
        print(f"[ERROR] Failed to save HTML content: {e}")
        output_file = None
    return output_file

def post_to_blogger(blog_id, title, content_path, token):
    """
    Posts the generated HTML content to Blogger using its API.
    """
    print(f"[INFO] Preparing to post content from {content_path} to Blogger.")
    
    # HTML 파일 읽기
    if not os.path.exists(content_path):
        print(f"[ERROR] Content file not found at {content_path}. Cannot post to Blogger.")
        return

    try:
        with open(content_path, 'r', encoding='utf-8') as f:
            content = f.read()  # 파일 내용 읽기
    except Exception as e:
        print(f"[ERROR] Failed to read HTML content from {content_path}: {e}")
        return

    # Blogger API endpoint와 요청 데이터 구성
    url = f"https://www.googleapis.com/blogger/v3/blogs/{blog_id}/posts/"
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json'
    }
    data = {
        "kind": "blogger#post",
        "blog": {"id": blog_id},
        "title": title,
        "content": content
    }

    # HTTP 요청 전송 (포스팅)
    try:
        response = requests.post(url, json=data, headers=headers)
        if response.status_code == 200:
            print(f"[INFO] Successfully posted to Blogger: {response.json()['id']}")
        else:
            print(f"[ERROR] Failed to post to Blogger. Status Code: {response.status_code}, Response: {response.text}")
    except Exception as e:
        print(f"[ERROR] An error occurred while posting to Blogger: {e}")

def main():
    """
    Main workflow for generating content, saving it as HTML, and posting it to Blogger.
    """
    # 카테고리 및 블로거 API 관련 정보
    category = "auto"  # 샘플 카테고리 설정
    blog_id = os.getenv("BLOGGER_BLOG_ID")  # 환경 변수에서 Blogger Blog ID 가져오기
    token = os.getenv("BLOGGER_REFRESH_TOKEN")  # 환경 변수에서 Blogger 인증 토큰 가져오기

    if not blog_id or not token:
        print("[ERROR] Missing required Blogger credentials (BLOGGER_BLOG_ID or BLOGGER_REFRESH_TOKEN). Exiting.")
        return

    # HTML 콘텐츠 생성 및 저장
    content_file = save_html_content(category)
    if content_file:
        post_to_blogger(blog_id, f"Auto Post for {category}", content_file, token)

if __name__ == "__main__":
    main()
