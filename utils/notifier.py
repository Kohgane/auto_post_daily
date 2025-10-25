# utils/notifier.py
# Robust Telegram notifier: retries, GET fallback, proxy support, verbose logs.
import os, urllib.parse, urllib.request, time

def _send_post(token: str, chat_id: str, text: str) -> tuple[bool, str]:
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
        return False, f"POST failed: {e}"

def _send_get(token: str, chat_id: str, text: str) -> tuple[bool, str]:
    api = f"https://api.telegram.org/bot{token}/sendMessage?" + urllib.parse.urlencode({
        "chat_id": chat_id,
        "text": text[:3900],
        "disable_web_page_preview": True,
        "parse_mode": "HTML",
    })
    req = urllib.request.Request(api, headers={"User-Agent": "AutoPoster/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            return True, resp.read().decode("utf-8")
    except Exception as e:
        return False, f"GET failed: {e}"

def _enabled():
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat = os.environ.get("TELEGRAM_CHAT_ID")
    return bool(token and chat), token, chat

def _with_proxy():
    # If HTTPS_PROXY/https_proxy is set in Actions, urllib will respect it.
    return os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy") or None

def _notify(text: str):
    on, token, chat = _enabled()
    if not on:
        print("[Notify] SKIP telegram (missing TELEGRAM_BOT_TOKEN/CHAT_ID)")
        return
    # retries with backoff, try POST then GET
    last_err = ""
    for i in range(3):
        ok, msg = _send_post(token, chat, text)
        if ok:
            print("[Notify] Telegram POST ok")
            return
        last_err = msg
        time.sleep(1 + i)
    print(f"[Notify] POST failed after retries: {last_err}. Trying GET...")
    for i in range(2):
        ok, msg = _send_get(token, chat, text)
        if ok:
            print("[Notify] Telegram GET ok")
            return
        last_err = msg
        time.sleep(1 + i)
    print(f"[Notify] FAIL telegram: {last_err}")

def notify_start(category: str, apply: str):
    _notify(f"🚀 <b>AutoPoster</b> run started\nCategory: <b>{category}</b>  APPLY: <b>{apply}</b>")

def notify_success(summary_lines: list[str]):
    body = "\n".join(summary_lines)
    _notify(f"✅ <b>AutoPoster Success</b>\n{body}")

def notify_failure(error_title: str, details: str = ""):
    details = (details or "")[:1500]
    _notify(f"❌ <b>AutoPoster Failed</b>\n<b>{error_title}</b>\n<pre>{details}</pre>")
