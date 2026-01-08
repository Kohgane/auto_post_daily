import os
import requests
from xmlrpc.client import ServerProxy, Error

def get_access_token(refresh_token, client_id, client_secret):
    """
    Uses the refresh token to get a new access token.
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
    Posts the generated content to Blogger using its API.
    """
    print(f"[INFO] Preparing to post content from {content_path} to Blogger.")
    if not os.path.exists(content_path):
        print(f"[ERROR] Content file not found at {content_path}. Cannot post to Blogger.")
        return False

    try:
        with open(content_path, 'r', encoding='utf-8') as f:
            content = f.read()
    except Exception as e:
        print(f"[ERROR] Failed to read content from {content_path}: {e}")
        return False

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
    try:
        response = requests.post(url, json=data, headers=headers)
        if response.status_code == 200:
            print(f"[INFO] Successfully posted to Blogger: {response.json()['id']}")
            return True
        else:
            print(f"[ERROR] Failed to post to Blogger. Status Code: {response.status_code}, Response: {response.text}")
    except Exception as e:
        print(f"[ERROR] Exception occurred while posting to Blogger: {e}")
    return False

def post_to_wordpress(title, content_path, site_url, username, app_password):
    """
    Posts the generated content to WordPress using the XML-RPC API.
    """
    print(f"[INFO] Preparing to post content from {content_path} to WordPress.")
    if not os.path.exists(content_path):
        print(f"[ERROR] Content file not found at {content_path}. Cannot post to WordPress.")
        return False

    try:
        with open(content_path, 'r', encoding='utf-8') as f:
            content = f.read()
    except Exception as e:
        print(f"[ERROR] Failed to read content from {content_path}: {e}")
        return False

    rpc_url = f"{site_url}/xmlrpc.php"
    blog = ServerProxy(rpc_url)
    post_data = {
        "title": title,
        "description": content,
        "post_status": "publish",
        "terms_names": {
            "category": ["Auto"],
        }
    }
    try:
        post_id = blog.metaWeblog.newPost('', username, app_password, post_data, True)
        print(f"[INFO] Successfully posted to WordPress: {post_id}")
        return True
    except Error as e:
        print(f"[ERROR] Failed to post to WordPress: {e}")
    return False

def main():
    """
    Main workflow for generating content and posting to Blogger and WordPress.
    """
    category = "auto"
    blog_id = os.getenv("BLOGGER_BLOG_ID")
    client_id = os.getenv("BLOGGER_CLIENT_ID")
    client_secret = os.getenv("BLOGGER_CLIENT_SECRET")
    refresh_token = os.getenv("BLOGGER_REFRESH_TOKEN")
    wp_site_url = os.getenv("WP_SITE_URL")
    wp_username = os.getenv("WP_USERNAME")
    wp_app_password = os.getenv("WP_APP_PASSWORD")

    # Validate credentials
    blogger_valid = blog_id and client_id and client_secret and refresh_token
    wordpress_valid = wp_site_url and wp_username and wp_app_password
    if not blogger_valid or not wordpress_valid:
        print("[ERROR] Missing required credentials for posting. Exiting.")
        return

    # Refresh Blogger token
    access_token = get_access_token(refresh_token, client_id, client_secret)
    if not access_token:
        print("[ERROR] Could not obtain access token. Exiting.")
        return

    # Generate and save HTML content
    content_file = save_html_content(category)
    if not content_file:
        print("[ERROR] Failed to generate HTML content. Exiting.")
        return

    # Post to Blogger and WordPress
    post_title = f"Auto-Generated Post for {category}"
    post_to_blogger(blog_id, post_title, content_file, access_token)
    post_to_wordpress(post_title, content_file, wp_site_url, wp_username, wp_app_password)

if __name__ == "__main__":
    main()
