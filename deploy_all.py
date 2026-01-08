import os
import requests
from xmlrpc.client import ServerProxy, Error
from dotenv import load_dotenv


def send_telegram_message(token, chat_id, message):
    """
    Sends a notification message to a specified Telegram chat using a bot.
    """
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    data = {"chat_id": chat_id, "text": message, "parse_mode": "Markdown"}
    try:
        response = requests.post(url, data=data)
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
    Posts content to a WordPress site using the XML-RPC API.
    """
    print("[INFO] Attempting to post to WordPress...")
    if not os.path.exists(content_path):
        error_message = f"Content file not found at path: {content_path}"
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
    Main deployment workflow with environment variable validation,
    content generation, posting logic, and Telegram notification.
    """
    # Load environment variables from .env file
    load_dotenv()

    category = "auto"

    # Load required environment variables
    wp_site_url = os.getenv("WP_SITE_URL")
    wp_username = os.getenv("WP_USERNAME")
    wp_app_password = os.getenv("WP_APP_PASSWORD")
    tg_token = os.getenv("TELEGRAM_BOT_TOKEN")
    tg_chat_id = os.getenv("TELEGRAM_CHAT_ID")

    # Step 1: Check for missing environment variables
    required_vars = {
        "WordPress Site URL": wp_site_url,
        "WordPress Username": wp_username,
        "WordPress Application Password": wp_app_password,
        "Telegram Bot Token": tg_token,
        "Telegram Chat ID": tg_chat_id
    }
    missing_vars = [var_name for var_name, value in required_vars.items() if not value]
    if missing_vars:
        error_message = f"Missing required environment variables: {', '.join(missing_vars)}"
        print(f"[ERROR] {error_message}")
        send_telegram_message(tg_token, tg_chat_id, f"**❌ Deployment failed:**\n{error_message}")
        return

    # Step 2: Generate and save content
    content_file = create_and_save_content(category)
    if not content_file:
        send_telegram_message(tg_token, tg_chat_id, "**❌ Deployment failed:** Unable to generate content file.")
        return

    # Step 3: Post to WordPress
    title = f"Test Post for {category}"
    wp_success, wp_response = post_to_wordpress(title, content_file, wp_site_url, wp_username, wp_app_password)

    # Step 4: Send Telegram message with results
    message = "**Deployment Results:**\n"
    message += f"- WordPress: {'✅ Success' if wp_success else f'❌ Failed - {wp_response}'}"
    send_telegram_message(tg_token, tg_chat_id, message)


if __name__ == "__main__":
    main()
