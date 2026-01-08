import os
import requests
from xmlrpc.client import ServerProxy, Error


def send_telegram_message(token, chat_id, message):
    """Sends a message to a Telegram chat."""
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


def create_and_save_content(category):
    """
    Generates HTML content for a given category and saves it to a file.
    """
    print(f"[INFO] Generating content for category '{category}'.")
    try:
        content = f"<html><body><h1>Post for {category}</h1><p>Generated content for {category}.</p></body></html>"
        output_dir = "out"
        os.makedirs(output_dir, exist_ok=True)  # Ensure the output directory exists
        output_file = f"{output_dir}/post_{category}.html"
        with open(output_file, "w", encoding="utf-8") as file:
            file.write(content)
        print(f"[INFO] Content saved to {output_file}.")
        return output_file
    except Exception as e:
        error_message = f"Failed to create/save content: {e}"
        print(f"[ERROR] {error_message}")
        return None


def post_to_wordpress(title, content_path, site_url, username, app_password):
    """
    Posts content to WordPress using the XML-RPC API.
    """
    print("[INFO] Attempting to post to WordPress...")
    if not os.path.exists(content_path):
        error_message = f"Content file not found at: {content_path}"
        print(f"[ERROR] {error_message}")
        return False, error_message

    try:
        with open(content_path, "r", encoding="utf-8") as file:
            content = file.read()
    except Exception as e:
        error_message = f"Failed to read content file: {e}"
        print(f"[ERROR] {error_message}")
        return False, error_message

    rpc_url = f"{site_url}/xmlrpc.php"
    try:
        blog = ServerProxy(rpc_url)
        post_data = {
            "title": title,
            "description": content,
            "categories": ["Auto"],
            "post_status": "publish"
        }
        print(f"[DEBUG] Sending XML-RPC data to {rpc_url}: {post_data}")
        post_id = blog.metaWeblog.newPost("", username, app_password, post_data, True)
        print(f"[INFO] WordPress post successful: ID {post_id}")
        return True, post_id
    except Error as e:
        error_message = f"WordPress XML-RPC Error: {e}"
        print(f"[ERROR] {error_message}")
        return False, error_message


def main():
    """
    Main deployment flow with environment variable validation, content creation, and posting logic.
    """
    category = "auto"

    # Load environment variables
    wp_site_url = os.getenv("WP_SITE_URL")
    wp_username = os.getenv("WP_USERNAME")
    wp_app_password = os.getenv("WP_APP_PASSWORD")
    tg_token = os.getenv("TELEGRAM_BOT_TOKEN")
    tg_chat_id = os.getenv("TELEGRAM_CHAT_ID")

    # Step 1: Validate environment variables
    missing_vars = []
    for var in ["WP_SITE_URL", "WP_USERNAME", "WP_APP_PASSWORD", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"]:
        if os.getenv(var) is None:
            missing_vars.append(var)
    if missing_vars:
        error_message = f"Missing required environment variables: {', '.join(missing_vars)}"
        print(f"[ERROR] {error_message}")
        send_telegram_message(tg_token, tg_chat_id, f"**❌ Deployment failed:**\n{error_message}")
        return

    # Step 2: Generate and save HTML content
    content_file = create_and_save_content(category)
    if not content_file:
        error_message = "**❌ Deployment failed:** Unable to create content file."
        send_telegram_message(tg_token, tg_chat_id, error_message)
        return

    # Step 3: Post to WordPress
    title = f"Test Post for {category}"
    wp_success, wp_response = post_to_wordpress(title, content_file, wp_site_url, wp_username, wp_app_password)

    # Step 4: Send final Telegram message
    message = "**Deployment Results:**\n"
    message += f"- WordPress: {'✅ Success' if wp_success else '❌ Failed'}\n"
    if not wp_success:
        message += f"  Error: {wp_response}"
    send_telegram_message(tg_token, tg_chat_id, message)


if __name__ == "__main__":
    main()
