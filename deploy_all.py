import os
import requests
from dotenv import load_dotenv


def send_telegram_message(token, chat_id, message):
    """
    Sends a notification message to a specified Telegram chat using a bot.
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


def post_to_blogger(title, content, blog_id, access_token):
    """
    Posts content to Blogger using the Blogger API.
    """
    print("[INFO] Attempting to post to Blogger...")
    if not blog_id or not access_token:
        return False, "Blogger credentials are not defined. Check BLOGGER_BLOG_ID and BLOGGER_REFRESH_TOKEN."

    url = f"https://www.googleapis.com/blogger/v3/blogs/{blog_id}/posts/"
    headers = {"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"}
    data = {"title": title, "content": content}
    try:
        response = requests.post(url, json=data, headers=headers)
        if response.status_code == 200:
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

    # Load environment variables
    wp_site_url = os.getenv("WP_SITE_URL")
    wp_username = os.getenv("WP_USERNAME")
    wp_app_password = os.getenv("WP_APP_PASSWORD")
    blogger_blog_id = os.getenv("BLOGGER_BLOG_ID")
    blogger_refresh_token = os.getenv("BLOGGER_REFRESH_TOKEN")
    telegram_token = os.getenv("TELEGRAM_BOT_TOKEN")
    telegram_chat_id = os.getenv("TELEGRAM_CHAT_ID")

    category = "auto"
    content_file = create_and_save_content(category)

    # WordPress Posting
    wp_success, wp_response = post_to_wordpress("Test Title", content_file, wp_site_url, wp_username, wp_app_password)

    # Blogger Posting
    blogger_success, blogger_response = post_to_blogger(
        "Test Title", "<html>Generated content for Blogger</html>", blogger_blog_id, blogger_refresh_token
    )

    # Single Telegram Notification
    message = (
        f"Deployment Results:\n"
        f"- WordPress: {'✅ Success' if wp_success else '❌ Failed - ' + str(wp_response)}\n"
        f"- Blogger: {'✅ Success' if blogger_success else '❌ Failed - ' + str(blogger_response)}"
    )
    send_telegram_message(telegram_token, telegram_chat_id, message)


if __name__ == "__main__":
    main()
