# utils/notifier.py  (drop-in replacement; supports both old & new API)
import os, time, ssl, smtplib, urllib.parse, urllib.request
from email.message import EmailMessage

# ---------- Telegram ----------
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
        return False, f"POST failed: {e}"

def _tg_send_get(token: str, chat_id: str, text: str) -> tuple[bool, str]:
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

def _tg_enabled():
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat = os.environ.get("TELEGRAM_CHAT_ID")
    return bool(token and chat), token, chat

def _tg_notify(text: str):
    on, token, chat = _tg_enabled()
    if not on:
        print("[Notify] SKIP telegram (missing TELEGRAM_BOT_TOKEN/CHAT_ID)")
        return
    last_err = ""
    for i in range(3):  # retry POST
        ok, msg = _tg_send(token, chat, text)
        if ok:
            print("[Notify] Telegram POST ok")
            return
        last_err = msg
        time.sleep(1 + i)
    print(f"[Notify] POST failed: {last_err}; trying GET fallback…")
    for i in range(2):  # fallback GET
        ok, msg = _tg_send_get(token, chat, text)
        if ok:
            print("[Notify] Telegram GET ok")
            return
        last_err = msg
        time.sleep(1 + i)
    print(f"[Notify] FAIL telegram: {last_err}")

# ---------- Email ----------
def _smtp_env():
    host = os.environ.get("SMTP_HOST")
    port = int(os.environ.get("SMTP_PORT") or 587)
    user = os.environ.get("SMTP_USERNAME")
    pwd  = os.environ.get("SMTP_PASSWORD")
    to   = os.environ.get("EMAIL_TO")
    return host, port, user, pwd, to

def _send_email(subject: str, body: str) -> bool:
    host, port, user, pwd, to_addr = _smtp_env()
    if not all([host, port, user, pwd, to_addr]):
        print("[Notify] SKIP email (missing SMTP_* or EMAIL_TO)")
        return False

    msg = EmailMessage()
    msg["Subject"] = subject[:200]
    msg["From"] = user
    msg["To"] = to_addr
    # 본문은 텍스트 우선, HTML도 같이 보냄
    msg.set_content(body)
    msg.add_alternative(f"<pre>{body}</pre>", subtype="html")

    context = ssl.create_default_context()
    try:
        if port == 465:
            with smtplib.SMTP_SSL(host, port, context=context, timeout=12) as s:
                s.login(user, pwd); s.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=12) as s:
                s.starttls(context=context)
                s.login(user, pwd); s.send_message(msg)
        print("[Notify] Email sent")
        return True
    except Exception as e:
        print(f"[Notify] Email failed: {e}")
        return False

# ---------- New API (recommend) ----------
def notify_start(category: str, apply: str):
    _tg_notify(f"🚀 <b>AutoPoster</b> run started\nCategory: <b>{category}</b>  APPLY: <b>{apply}</b>")
    _send_email("AutoPoster START", f"Category={category}, APPLY={apply}")

def notify_success(lines: list[str]):
    body = "\n".join(lines)
    _tg_notify(f"✅ <b>AutoPoster Success</b>\n{body}")
    _send_email("AutoPoster SUCCESS", body)

def notify_failure(title: str, details: str = ""):
    details = (details or "")[:1500]
    _tg_notify(f"❌ <b>AutoPoster Failed</b>\n<b>{title}</b>\n<pre>{details}</pre>")
    _send_email(f"AutoPoster FAIL: {title}", details)

# ---------- Backward-compatible API (old code expects these) ----------
def notify_telegram(text: str):
    """구버전 호환: 단일 텍스트를 텔레그램으로 전송"""
    _tg_notify(text)

def notify_email(subject: str, body: str):
    """구버전 호환: 제목/본문 이메일 전송"""
    _send_email(subject, body)
