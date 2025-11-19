# -*- coding: utf-8 -*-
import os, json, requests

def _to_text(lines):
    return "\n".join(lines)

def _retry_once(req_func):
    try:
        r = req_func()
        if r.status_code >= 500:
            return req_func()
        return r
    except Exception as e:
        raise e

def notify_success(lines):
    _send("success", lines)

def notify_error(lines):
    _send("error", lines)

def _send(level, lines):
    text = _to_text(lines)
    slack_url = os.getenv("SLACK_WEBHOOK_URL") or os.getenv("NOTIFY_SLACK_WEBHOOK")
    tg_token = os.getenv("TELEGRAM_BOT_TOKEN")
    tg_chat = os.getenv("TELEGRAM_CHAT_ID")
    notion_token = os.getenv("NOTION_TOKEN")
    notion_page = os.getenv("NOTION_PAGE_ID")

    print(f"[Notify] Slack={'enabled' if slack_url else 'disabled'} "
          f"Telegram={'enabled' if tg_token and tg_chat else 'disabled'} "
          f"Notion={'enabled' if notion_token and notion_page else 'disabled'}")

    sent = False

    # Slack
    if slack_url:
        try:
            def _call():
                return requests.post(slack_url, data=json.dumps({"text": text}),
                                     headers={"Content-Type":"application/json"}, timeout=10)
            r = _retry_once(_call)
            if r.status_code < 300: sent = True
        except Exception as e:
            print(f"[Notify:Slack] {e}")

    # Telegram
    if tg_token and tg_chat:
        try:
            def _call():
                return requests.post(f"https://api.telegram.org/bot{tg_token}/sendMessage",
                                     data={"chat_id": tg_chat, "text": text}, timeout=10)
            r = _retry_once(_call)
            if r.status_code < 300: sent = True
        except Exception as e:
            print(f"[Notify:Telegram] {e}")

    # Notion (append paragraph under a page block)
    if notion_token and notion_page:
        try:
            headers = {
                "Authorization": f"Bearer {notion_token}",
                "Notion-Version": "2022-06-28",
                "Content-Type": "application/json",
            }
            payload = {
                "children": [{
                    "object": "block",
                    "type": "paragraph",
                    "paragraph": {"rich_text": [{"type": "text", "text": {"content": text[:1800]}}]}
                }]
            }
            r = requests.patch(f"https://api.notion.com/v1/blocks/{notion_page}/children",
                               headers=headers, data=json.dumps(payload), timeout=12)
            if r.status_code < 300: sent = True
        except Exception as e:
            print(f"[Notify:Notion] {e}")

    if not sent and not (slack_url or (tg_token and tg_chat) or (notion_token and notion_page)):
        print("[NOTIFY] no_slack_or_telegram_config")
        print(text)
