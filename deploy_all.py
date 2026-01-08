import os
import requests

def get_access_token(refresh_token, client_id, client_secret):
    """
    Uses the refresh token to get a new access token.
    Google OAuth2.0 token endpoint is used for this purpose.
    """
    url = "https://oauth2.googleapis.com/token"
    data = {
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "grant_type": "refresh_token"
    }
    try:
        response = requests.post(url, data=data)
        if response.status_code == 200:
            token_data = response.json()
            access_token = token_data.get("access_token")
            print("[INFO] Successfully obtained new access token.")
            return access_token
        else:
            print(f"[ERROR] Failed to refresh access token. Status Code: {response.status_code}, Response: {response.text}")
    except Exception as e:
        print(f"[ERROR] Exception occurred while refreshing access token: {e}")
    
    return None

def create_content_for_post(category):
    """
    Generates HTML content for a given category.
    """
    return f"<html><body><h1>Post for category: {category}</h1><p>This is an auto-generated post.</p></body></html>"

def save_html_content(category):
    """
    Generates and saves HTML content to a file.
    """
    print(f"[INFO] Generating content for category: {category}")
    generated_content = create_content_for_post(category)
    output_dir = "out"
    output_file = f"{output_dir}/post_{category}.html"
    os.makedirs(output_dir, exist_ok=True)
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
    
    # Read the HTML content from the saved file
    if not os.path.exists(content_path):
        print(f"[ERROR] Content file not found at {content_path}. Cannot post to Blogger.")
        return

    try:
        with open(content_path, 'r', encoding='utf-8') as f:
            content = f.read()
    except Exception as e:
        print(f"[ERROR] Failed to read HTML content from {content_path}: {e}")
        return

    # Blogger API endpoint and request data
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

    # Send HTTP request to post the content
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
    # Load required environment variables
    category = "auto"
    blog_id = os.getenv("BLOGGER_BLOG_ID")
    client_id = os.getenv("BLOGGER_CLIENT_ID")
    client_secret = os.getenv("BLOGGER_CLIENT_SECRET")
    refresh_token = os.getenv("BLOGGER_REFRESH_TOKEN")

    # Validate Blogger credentials
    if not blog_id or not client_id or not client_secret or not refresh_token:
        print("[ERROR] Missing required Blogger credentials (BLOGGER_BLOG_ID, BLOGGER_CLIENT_ID, BLOGGER_CLIENT_SECRET, BLOGGER_REFRESH_TOKEN). Exiting.")
        return

    # Obtain a new access token using the refresh token
    access_token = get_access_token(refresh_token, client_id, client_secret)
    if not access_token:
        print("[ERROR] Failed to obtain a new access token. Exiting.")
        return

    # Generate and save HTML content
    content_file = save_html_content(category)
    if content_file:
        # Post to Blogger
        post_to_blogger(blog_id, f"Auto Post for {category}", content_file, access_token)

if __name__ == "__main__":
    main()
