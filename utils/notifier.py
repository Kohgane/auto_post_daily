# -*- coding: utf-8 -*-
"""
Simple notifier for success/failure via Slack Webhook or Telegram.
If no credentials, falls back to console print.
"""
import os, json, textwrap, requests, time

def _to_text(lines: list[str]) -> str:
    return "\n".join(lines)

def notify_success(lines: list[str]):
    _send("success", lines)

def notify_error(lines: list[str]):
    _send("error", lines)

def _send(level: str, lines: list[str], max_retries: int = 2):
    text = _to_text(lines)
    sent = False

    # Slack
    slack_url = os.getenv("SLACK_WEBHOOK_URL") or os.getenv("NOTIFY_SLACK_WEBHOOK")
    if slack_url:
        for attempt in range(max_retries + 1):
            try:
                payload = {"text": text}
                r = requests.post(slack_url, data=json.dumps(payload), headers={"Content-Type":"application/json"}, timeout=10)
                r.raise_for_status()
                sent = True
                print(f"[Notify:Slack] Sent successfully (attempt {attempt + 1})")
                break
            except Exception as e:
                print(f"[Notify:Slack] Attempt {attempt + 1} failed: {e}")
                if attempt < max_retries:
                    time.sleep(2 ** attempt)  # Exponential backoff
    else:
        print("[Notify:Slack] No SLACK_WEBHOOK_URL configured, skipping Slack notification")

    # Telegram
    tg_token = os.getenv("TELEGRAM_BOT_TOKEN")
    tg_chat  = os.getenv("TELEGRAM_CHAT_ID")
    if tg_token and tg_chat:
        for attempt in range(max_retries + 1):
            try:
                url = f"https://api.telegram.org/bot{tg_token}/sendMessage"
                r = requests.post(url, data={"chat_id": tg_chat, "text": text}, timeout=10)
                r.raise_for_status()
                sent = True
                print(f"[Notify:Telegram] Sent successfully (attempt {attempt + 1})")
                break
            except Exception as e:
                print(f"[Notify:Telegram] Attempt {attempt + 1} failed: {e}")
                if attempt < max_retries:
                    time.sleep(2 ** attempt)  # Exponential backoff
    else:
        print("[Notify:Telegram] No TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID configured, skipping Telegram notification")

    if not sent:
        print("[Notify:FALLBACK] No notification service configured or all attempts failed")
        print("[Notify:FALLBACK]\n" + text)
