# utils/notifier.py
import os, urllib.parse, urllib.request

def _tg_send(token: str, chat_id: str, text: str) -> tuple[bool, str]:
    api = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text[:3900],
        "disable_web_page_preview": True,
        "parse_mode": "HTML",
    }
    data = urllib.parse.urlencode(payload).encode("utf-8")
    req = urllib.request.Request(api, data=data, headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            return True, resp.read().decode("utf-8")
    except Exception as e:
        return False, str(e)

def _enabled():
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat = os.environ.get("TELEGRAM_CHAT_ID")
    return bool(token and chat), token, chat

def notify_start(category: str, apply: str):
    on, token, chat = _enabled()
    if not on: 
        print("[Notify] SKIP telegram (missing TELEGRAM_BOT_TOKEN/CHAT_ID)")
        return
    _tg_send(token, chat, f"🚀 <b>AutoPoster</b> run started\nCategory: <b>{category}</b>  APPLY: <b>{apply}</b>")

def notify_success(summary_lines: list[str]):
    on, token, chat = _enabled()
    if not on: 
        print("[Notify] SKIP telegram (missing TELEGRAM_BOT_TOKEN/CHAT_ID)")
        return
    body = "\n".join(summary_lines)
    _tg_send(token, chat, f"✅ <b>AutoPoster Success</b>\n{body}")

def notify_failure(error_title: str, details: str = ""):
    on, token, chat = _enabled()
    if not on: 
        print("[Notify] SKIP telegram (missing TELEGRAM_BOT_TOKEN/CHAT_ID)")
        return
    details = (details or "")[:1500]
    _tg_send(token, chat, f"❌ <b>AutoPoster Failed</b>\n<b>{error_title}</b>\n<pre>{details}</pre>")
