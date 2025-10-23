# utils/notifier.py
import os, smtplib, ssl, json, urllib.request

def notify_telegram(text: str):
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")
    if not (token and chat_id): return
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    data = json.dumps({"chat_id": chat_id, "text": text, "disable_web_page_preview": True}).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as _:
        pass

def notify_email(subject: str, body: str):
    host = os.environ.get("SMTP_HOST")
    port = int(os.environ.get("SMTP_PORT") or "0")
    user = os.environ.get("SMTP_USERNAME")
    pw   = os.environ.get("SMTP_PASSWORD")
    to   = os.environ.get("EMAIL_TO")
    if not (host and port and user and pw and to): return

    msg = f"From: AutoPoster <{user}>\r\nTo: {to}\r\nSubject: {subject}\r\nContent-Type: text/plain; charset=utf-8\r\n\r\n{body}"
    ctx = ssl.create_default_context()
    if port == 465:
        with smtplib.SMTP_SSL(host, port, context=ctx, timeout=25) as s:
            s.login(user, pw)
            s.sendmail(user, [to], msg.encode("utf-8", errors="ignore"))
    else:
        with smtplib.SMTP(host, port, timeout=25) as s:
            try:
                s.starttls(context=ctx)
            except Exception:
                pass
            s.login(user, pw)
            s.sendmail(user, [to], msg.encode("utf-8", errors="ignore"))
