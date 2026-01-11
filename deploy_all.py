import os
import requests
from dotenv import load_dotenv

def send_telegram_message(token, chat_id, message):
    """
    Send a notification message to a Telegram chat using a bot.
    (1회만 호출되도록 개선)
    """
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    data = {"chat_id": chat_id, "text": message, "parse_mode": "Markdown"}
    try:
        response = requests.post(url, json=data)
        if response.status_code == 200:
            print("[INFO] Telegram message sent successfully.")
        else:
            print(f"[ERROR] Telegram message failed: HTTP {response.status_code}, {response.json()}")
    except Exception as e:
        print(f"[ERROR] Exception while sending Telegram message: {e}")

def create_and_save_content(category):
    """
    Generates HTML content for the specified category and saves it to a file.
    """
    print(f"[INFO] Generating content for category '{category}'.")
    try:
        content = f"<html><body><h1>Post for {category}</h1><p>Generated content for {category}.</p></body></html>"
        output_dir = "out"
        os.makedirs(output_dir, exist_ok=True)
        output_file = f"{output_dir}/post_{category}.html"
        with open(output_file, "w", encoding="utf-8") as file:
            file.write(content)
        print(f"[INFO] Content saved to {output_file}.")
        return output_file
    except Exception as e:
        print(f"[ERROR] Failed to create/save content: {e}")
        return None

def post_to_wordpress(title, content_path, site_url, username, app_password):
    """
    Posts content to WordPress using the REST API.
    """
    print("[INFO] Attempting to post to WordPress...")
    if not site_url:
        return False, "WordPress site URL is not defined. Check WP_SITE_URL in environment variables."

    if not os.path.exists(content_path):
        error_message = f"Content file not found at path: {content_path}"
        print(f"[ERROR] {error_message}")
        return False, error_message

    wp_api_url = f"{site_url}/wp-json/wp/v2/posts"
    headers = {"Content-Type": "application/json"}
    try:
        with open(content_path, "r", encoding="utf-8") as file:
            content = file.read()
        payload = {"title": title, "content": content, "status": "publish"}
        response = requests.post(wp_api_url, headers=headers, json=payload, auth=(username, app_password))
        if response.status_code == 201:
            print("[INFO] WordPress post successful.")
            return True, response.json()
        else:
            print(f"[ERROR] WordPress API Error: {response.json()}")
            return False, response.json()
    except Exception as e:
        print(f"[ERROR] Exception during WordPress post: {e}")
        return False, {"error": str(e)}

def get_blogger_access_token(client_id, client_secret, refresh_token):
    """
    Uses the stored refresh token to get a new access token for Blogger API.
    """
    print("[INFO] Requesting Blogger access token from Google OAuth endpoint...")
    url = "https://oauth2.googleapis.com/token"
    data = {
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "grant_type": "refresh_token"
    }
    try:
        response = requests.post(url, data=data)
        result = response.json()
        if "access_token" in result:
            print("[INFO] Obtained Blogger access token.")
            return result["access_token"]
        else:
            print(f"[ERROR] Access token error: {result}")
            return None
    except Exception as e:
        print(f"[ERROR] Exception while getting Blogger access token: {e}")
        return None

def post_to_blogger(title, content, blog_id, client_id, client_secret, refresh_token):
    """
    Posts content to Blogger. Handles OAuth2 refresh/access token grant.
    """
    print("[INFO] Attempting to post to Blogger...")

    access_token = get_blogger_access_token(client_id, client_secret, refresh_token)
    if not access_token:
        return False, "Failed to retrieve Blogger access token. Check OAuth credentials."

    url = f"https://www.googleapis.com/blogger/v3/blogs/{blog_id}/posts/"
    headers = {"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"}
    data = {"title": title, "content": content}

    try:
        response = requests.post(url, json=data, headers=headers)
        if response.status_code in (200, 201):
            print("[INFO] Blogger post successful.")
            return True, response.json()
        else:
            print(f"[ERROR] Blogger API Error: {response.json()}")
            return False, response.json()
    except Exception as e:
        print(f"[ERROR] Exception while posting to Blogger: {e}")
        return False, {"error": str(e)}

def main():
    """
    Main workflow including WordPress and Blogger posting with Telegram notifications.
    """
    load_dotenv()

    # 환경변수 불러오기
    wp_site_url = os.getenv("WP_SITE_URL")
    wp_username = os.getenv("WP_USERNAME")
    wp_app_password = os.getenv("WP_APP_PASSWORD")
    blogger_blog_id = os.getenv("BLOGGER_BLOG_ID")
    blogger_client_id = os.getenv("BLOGGER_CLIENT_ID")
    blogger_client_secret = os.getenv("BLOGGER_CLIENT_SECRET")
    blogger_refresh_token = os.getenv("BLOGGER_REFRESH_TOKEN")
    telegram_token = os.getenv("TELEGRAM_BOT_TOKEN")
    telegram_chat_id = os.getenv("TELEGRAM_CHAT_ID")

    category = "auto"
    content_file = create_and_save_content(category)

    # WordPress Posting
    wp_success, wp_response = post_to_wordpress(
        "Test Title", content_file, wp_site_url, wp_username, wp_app_password
    )

    # Blogger Posting (OAuth2 Access Token 선 발급 → Bearer로 사용)
    blogger_success, blogger_response = post_to_blogger(
        "Test Title", f"<html>Generated content for Blogger ({category})</html>",
        blogger_blog_id, blogger_client_id, blogger_client_secret, blogger_refresh_token
    )

    # 단일 Telegram Notification
    message = (
        f"Deployment Results:\n"
        f"- WordPress: {'✅ Success' if wp_success else '❌ Failed - ' + str(wp_response)}\n"
        f"- Blogger: {'✅ Success' if blogger_success else '❌ Failed - ' + str(blogger_response)}"
    )
    send_telegram_message(telegram_token, telegram_chat_id, message)

if __name__ == "__main__":
    main()
