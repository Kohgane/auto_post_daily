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
            print(f"[ERROR] Failed to send Telegram message. HTTP Status: {response.status_code}, Response: {response.text}")
    except Exception as e:
        print(f"[ERROR] Exception occurred while sending Telegram message: {e}")


def get_access_token(refresh_token, client_id, client_secret):
    """
    Retrieves a new access token for Blogger through the token refresh process.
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
            print("[INFO] Successfully retrieved new access token.")
            return token_data.get("access_token")
        else:
            print(f"[ERROR] Failed to refresh access token: {response.json()}")
    except Exception as e:
        print(f"[ERROR] Exception occurred while refreshing access token: {e}")
    return None


def create_and_save_content(category):
    """
    Generates HTML content for a given category and saves it to a file.
    """
    print(f"[INFO] Generating content for category '{category}'.")
    try:
        content = f"<html><body><h1>Post for {category}</h1><p>Generated content for {category}.</p></body></html>"
        output_dir = "out"
        output_file = f"{output_dir}/post_{category}.html"
        os.makedirs(output_dir, exist_ok=True)
        with open(output_file, "w", encoding="utf-8") as file:
            file.write(content)
        print(f"[INFO] Content saved to {output_file}.")
        return output_file
    except Exception as e:
        print(f"[ERROR] Failed to create and save content: {e}")
        return None


def post_to_blogger(blog_id, title, content_path, token):
    """
    Posts content to Blogger using the Blogger API.
    """
    print("[INFO] Preparing to post to Blogger.")
    if not os.path.exists(content_path):
        print(f"[ERROR] Blogger: Content path does not exist: {content_path}")
        return False, "Content file not found"

    try:
        with open(content_path, "r", encoding="utf-8") as file:
            content = file.read()
    except Exception as e:
        print(f"[ERROR] Blogger: Failed to read content: {e}")
        return False, str(e)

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
        if response.status_code == 200 and "id" in response.json():
            print(f"[INFO] Blogger post successful: {response.json().get('id')}")
            return True, response.json().get('id')
        else:
            print(f"[ERROR] Blogger API error. Response: {response.json()}")
            return False, response.json().get("error")
    except Exception as e:
        print(f"[ERROR] Blogger Exception: {e}")
        return False, str(e)


def post_to_wordpress(title, content_path, site_url, username, app_password):
    """
    Posts content to WordPress using the WordPress XML-RPC API.
    """
    print("[INFO] Trying to post to WordPress.")
    if not os.path.exists(content_path):
        print(f"[ERROR] WordPress: Content file not found: {content_path}")
        return False, "Content file not found"

    try:
        with open(content_path, "r", encoding="utf-8") as file:
            content = file.read()
    except Exception as e:
        print(f"[ERROR] WordPress: Failed to read content: {e}")
        return False, str(e)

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
        print(f"[INFO] WordPress post successful: {post_id}")
        return True, post_id
    except Error as e:
        print(f"[ERROR] WordPress Exception: {e}")
        return False, str(e)


def main():
    """
    Main entry point for the deployment workflow.
    """
    category = "auto"

    # Environment Variables
    blog_id = os.getenv("BLOGGER_BLOG_ID")
    client_id = os.getenv("BLOGGER_CLIENT_ID")
    client_secret = os.getenv("BLOGGER_CLIENT_SECRET")
    refresh_token = os.getenv("BLOGGER_REFRESH_TOKEN")
    wp_site_url = os.getenv("WP_SITE_URL")
    wp_username = os.getenv("WP_USERNAME")
    wp_app_password = os.getenv("WP_APP_PASSWORD")
    tg_token = os.getenv("TELEGRAM_BOT_TOKEN")
    tg_chat_id = os.getenv("TELEGRAM_CHAT_ID")

    # Validate Blogger and WordPress credentials
    if not all([blog_id, client_id, client_secret, refresh_token, wp_site_url, wp_username, wp_app_password]):
        send_telegram_message(
            tg_token,
            tg_chat_id,
            "**❌ Deployment failed:** Missing Blogger or WordPress credentials."
        )
        return

    # Refresh Blogger Access Token
    access_token = get_access_token(refresh_token, client_id, client_secret)
    if not access_token:
        send_telegram_message(
            tg_token,
            tg_chat_id,
            "**❌ Deployment failed:** Failed to retrieve Blogger access token."
        )
        return

    # Create and save content
    content_file = create_and_save_content(category)
    if not content_file:
        send_telegram_message(
            tg_token,
            tg_chat_id,
            "**❌ Deployment failed:** Unable to create content file."
        )
        return

    # Post to Blogger
    blogger_success, blogger_result = post_to_blogger(blog_id, f"Auto Post - {category}", content_file, access_token)

    # Post to WordPress
    wordpress_success, wordpress_result = post_to_wordpress(f"Auto Post - {category}", content_file, wp_site_url, wp_username, wp_app_password)

    # Send final Telegram message
    message = f"**Deployment Results:**\n"
    message += f"- Blogger: {'✅ Success' if blogger_success else f'❌ Failed - {blogger_result}'}\n"
    message += f"- WordPress: {'✅ Success' if wordpress_success else f'❌ Failed - {wordpress_result}'}"
    send_telegram_message(tg_token, tg_chat_id, message)


if __name__ == "__main__":
    main()
