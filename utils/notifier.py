# -*- coding: utf-8 -*-
import os, requests, traceback

def _send(text: str):
    bot = os.getenv("TELEGRAM_BOT_TOKEN")
    chat = os.getenv("TELEGRAM_CHAT_ID")
    if not (bot and chat): return
    try:
        requests.post(
            f"https://api.telegram.org/bot{bot}/sendMessage",
            json={"chat_id": chat, "text": text[:4096], "disable_web_page_preview": True},
            timeout=8
        )
    except Exception as e:
        print("[Notify] Telegram POST failed:", e)

def notify_success(lines):
    msg = "✅ AutoPoster Success\n" + "\n".join(lines)
    msg += f"\n\n[Len] WP={os.getenv('LAST_WP_LEN','?')} / Blogger={os.getenv('LAST_BLOGGER_LEN','?')}"
    _send(msg)

def notify_error(lines):
    if os.getenv("NOTIFY_SENT") == "1":
        return
    os.environ["NOTIFY_SENT"] = "1"
    msg = "❌ AutoPoster FAILED\n" + "\n".join(lines[-40:])
    _send(msg)