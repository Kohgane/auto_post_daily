import requests

class Notifier:
    """
    Unified notification handler for Slack and Telegram.
    """
    @staticmethod
    def send_slack(webhook_url, message):
        payload = {"text": message}
        response = requests.post(webhook_url, json=payload)
        response.raise_for_status()

    @staticmethod
    def send_telegram(bot_token, chat_id, message):
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        payload = {"chat_id": chat_id, "text": message}
        response = requests.post(url, json=payload)
        response.raise_for_status()
