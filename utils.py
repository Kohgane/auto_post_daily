import requests

def send_notification(method, **kwargs):
    if method == 'slack':
        webhook = kwargs.get('webhook')
        message = kwargs.get('message')
        payload = {"text": message}
        resp = requests.post(webhook, json=payload)
        resp.raise_for_status()
    elif method == 'telegram':
        bot_token = kwargs.get('bot_token')
        chat_id = kwargs.get('chat_id')
        message = kwargs.get('message')
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        payload = {"chat_id": chat_id, "text": message}
        resp = requests.post(url, json=payload)
        resp.raise_for_status()
