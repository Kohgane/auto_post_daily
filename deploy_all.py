import os
import requests
from xmlrpc.client import ServerProxy, Error


def send_telegram_message(token, chat_id, message):
    """ Sends a message to a Telegram chat."""
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    data = {"chat_id": chat_id, "text": message, "parse_mode": "Markdown"}
    try:
        response = requests.post(url, data=data)
        if response.status_code == 200:
            print("[INFO] Telegram message sent successfully.")
        else:
            print(f"[ERROR] Telegram message failed: HTTP Status {response.status_code}, {response.json()}")
    except Exception as e:
        print(f"[ERROR] Exception during Telegram message: {e}")


def post_to_wordpress(title, content_path, site_url, username, app_password):
    """ Posts content to WordPress via XML-RPC."""
    print("[INFO] Attempting to post to WordPress...")
    if not os.path.exists(content_path):
        error_message = "Content file not found."
        print(f"[ERROR] {error_message}")
        return False, error_message

    # Read content from file
    try:
        with open(content_path, "r", encoding="utf-8") as file:
            content = file.read()
    except Exception as e:
        error_message = f"Failed to read content file: {e}"
        print(f"[ERROR] {error_message}")
        return False, error_message

    # XML-RPC details
    rpc_url = f"{site_url}/xmlrpc.php"
    try:
        blog = ServerProxy(rpc_url)
        post_data = {
            "title": title,
            "description": content,
            "categories": ["Auto"],
            "post_status": "publish"
        }
        print(f"[DEBUG] Sending XML-RPC post data to {rpc_url}: {post_data}")
        post_id = blog.metaWeblog.newPost("", username, app_password, post_data, True)
        print(f"[INFO] WordPress post successful: ID {post_id}")
        return True, post_id
    except Error as e:
        print(f"[ERROR] WordPress XML-RPC Error: {e}")
        return False, str(e)


def main():
    """ Main deployment flow."""
    # Retrieve environment variables
    wp_site_url = os.getenv("WP_SITE_URL")
    wp_username = os.getenv("WP_USERNAME")
    wp_app_password = os.getenv("WP_APP_PASSWORD")
    tg_token = os.getenv("TELEGRAM_BOT_TOKEN")
    tg_chat_id = os.getenv("TELEGRAM_CHAT_ID")

    # Validate credentials
    if not all([wp_site_url, wp_username, wp_app_password, tg_token, tg_chat_id]):
        print("[ERROR] Missing required credentials.")
        return

    # Test WordPress posting
    content_file = "out/post_auto.html"
    wp_result, wp_debug = post_to_wordpress(
        title="Test Post", content_path=content_file, 
        site_url=wp_site_url, username=wp_username, 
        app_password=wp_app_password
    )

    # Send Telegram message with debug info
    message = f"**WordPress Deployment Result:**\nSuccess: {wp_result}\nDetails: {wp_debug}"
    send_telegram_message(tg_token, tg_chat_id, message)


if __name__ == "__main__":
    main()
