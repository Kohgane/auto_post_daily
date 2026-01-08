import os
import requests
from xmlrpc.client import ServerProxy, Error

def send_telegram_message(token, chat_id, message):
    """
    Sends a message to a Telegram chat.
    """
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    data = {
        "chat_id": chat_id,
        "text": message,
        "parse_mode": "Markdown"
    }
    try:
        response = requests.post(url, data=data)
        if response.status_code == 200:
            print("[INFO] Telegram message sent successfully.")
        else:
            print(f"[ERROR] Failed to send Telegram message. Status Code: {response.status_code}, Response: {response.text}")
    except Exception as e:
        print(f"[ERROR] Exception occurred while sending Telegram message: {e}")

def get_access_token(refresh_token, client_id, client_secret):
    """
    Refresh token for Blogger API.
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
    return f"<html><body><h1>Post for category: {category}</h1><p>This is an auto-generated post with category: {category}.</p></body></html>"

def save_html_content(category):
    """
    Generates and saves HTML content to a file.
    """
    print(f"[INFO] Generating content for category: {category}")
    content = create_content_for_post(category)
    output_dir = "out"
    output_file = f"{output_dir}/post_{category}.html"
    os.makedirs(output_dir, exist_ok=True)
    try:
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"[INFO] HTML content saved at {output_file}")
        return output_file
    except Exception as e:
        print(f"[ERROR] Failed to save HTML content: {e}")
        return None

def post_to_blogger(blog_id, title, content_path, token):
    """
    Posts generated HTML content to Blogger.
    """
    print(f"[INFO] Trying to post content from {content_path} to Blogger.")
    if not os.path.exists(content_path):
        print(f"[ERROR] Blogger: Content file not found at {content_path}")
        return False

    try:
        with open(content_path, "r", encoding="utf-8") as f:
            content = f.read()
    except Exception as e:
        print(f"[ERROR] Blogger: Failed to read content: {e}")
        return False

    url = f"https://www.googleapis.com/blogger/v3/blogs/{blog_id}/posts/"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    data = {
        "kind": "blogger#post",
        "blog": {"id": blog_id},
        "title": title,
        "content": content
    }
    try:
        response = requests.post(url, json=data, headers=headers)
        if response.status_code == 200 and response.json().get("id"):
            print(f"[INFO] Successfully posted to Blogger: {response.json().get('id')}")
            return True
        else:
            print(f"[ERROR] Blogger: API Response: {response.status_code}, {response.text}")
    except Exception as e:
        print(f"[ERROR] Blogger Exception: {e}")
    return False

def post_to_wordpress(title, content_path, site_url, username, app_password):
    """
    Posts generated HTML content to WordPress.
    """
    print(f"[INFO] Trying to post content from {content_path} to WordPress.")
    if not os.path.exists(content_path):
        print(f"[ERROR] WordPress: File not found at {content_path}")
        return False

    try:
        with open(content_path, "r", encoding="utf-8") as f:
            content = f.read()
    except Exception as e:
        print(f"[ERROR] WordPress: Failed to read content: {e}")
        return False

    rpc_url = f"{site_url}/xmlrpc.php"
    try:
        blog = ServerProxy(rpc_url)
        post_data = {
            "title": title,
            "description": content,
            "categories": ["Auto"],
            "post_status": "publish"
        }
        post_id = blog.metaWeblog.newPost("", username, app_password, post_data, True)
        print(f"[INFO] Successfully posted to WordPress: {post_id}")
        return True
    except Error as e:
        print(f"[ERROR] WordPress Exception: {e}")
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
    tg_token = os.getenv("TELEGRAM_BOT_TOKEN")
    tg_chat_id = os.getenv("TELEGRAM_CHAT_ID")

    # Validate credentials
    blogger_valid = all([blog_id, client_id, client_secret, refresh_token])
    wordpress_valid = all([wp_site_url, wp_username, wp_app_password])

    if not blogger_valid or not wordpress_valid:
        message = f"**❌ Deployment failed:**\nMissing required credentials for Blogger or WordPress."
        send_telegram_message(tg_token, tg_chat_id, message)
        return

    # Get new Blogger access token
    access_token = get_access_token(refresh_token, client_id, client_secret)
    if not access_token:
        message = f"**❌ Deployment failed:**\nCould not refresh Blogger access token."
        send_telegram_message(tg_token, tg_chat_id, message)
        return

    # Generate content
    content_file = save_html_content(category)
    if not content_file:
        message = f"**❌ Deployment failed:**\nFailed to generate content file."
        send_telegram_message(tg_token, tg_chat_id, message)
        return

    # Post to Blogger
    post_title = f"Auto Post - {category}"
    blogger_result = post_to_blogger(blog_id, post_title, content_file, access_token)

    # Post to WordPress
    wordpress_result = post_to_wordpress(post_title, content_file, wp_site_url, wp_username, wp_app_password)

    # Prepare Telegram message
    if blogger_result and wordpress_result:
        message = f"**✅ Deployment succeeded:**\n- Blogger: Success\n- WordPress: Success"
    else:
        message = f"**❌ Deployment failed:**\n- Blogger: {'Success' if blogger_result else 'Failed'}\n- WordPress: {'Success' if wordpress_result else 'Failed'}"

    # Send Telegram message once
    send_telegram_message(tg_token, tg_chat_id, message)

if __name__ == "__main__":
    main()
