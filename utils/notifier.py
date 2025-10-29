# auto_post_daily/utils/notifier.py
import os, json, textwrap, smtplib
from email.mime.text import MIMEText
import requests

_TELEGRAM_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
_TELEGRAM_CHAT  = os.environ.get("TELEGRAM_CHAT_ID")
_SMTP_HOST = os.environ.get("SMTP_HOST")
_SMTP_PORT = int(os.environ.get("SMTP_PORT") or 0) or 587
_SMTP_USER = os.environ.get("SMTP_USERNAME")
_SMTP_PASS = os.environ.get("SMTP_PASSWORD")
_EMAIL_TO  = os.environ.get("EMAIL_TO")

# 내부 버퍼: 로그/라인들 쌓고 마지막에 한 번만 전송
_buf_lines = []

def log_line(s: str):
    # 디버그 로그를 메시지에 첨부하기 위한 버퍼
    if s is None: return
    _buf_lines.append(str(s)[:2000])   # 너무 긴 줄 방지

# -*- coding: utf-8 -*-
import os, requests, traceback

def _send_telegram(text: str):
    bot = os.getenv("TELEGRAM_BOT_TOKEN")
    chat = os.getenv("TELEGRAM_CHAT_ID")
    if not (bot and chat): 
        return
    try:
        requests.post(f"https://api.telegram.org/bot{bot}/sendMessage",
                      json={"chat_id": chat, "text": text[:4096], "disable_web_page_preview": True},
                      timeout=8)
    except Exception as e:
        print("[Notify] Telegram POST failed:", e)

def notify_success(lines: list):
    msg = "✅ AutoPoster Success\n" + "\n".join(lines)
    # 길이 요약(환경변수로 주입되게 해둠)
    wp_len = os.getenv("LAST_WP_LEN", "?")
    bl_len = os.getenv("LAST_BLOGGER_LEN", "?")
    msg += f"\n\n[Len] WP={wp_len} / Blogger={bl_len}"
    _send_telegram(msg)

def notify_error(lines: list):
    # 중복 방지: 한 번만
    if os.getenv("NOTIFY_SENT") == "1":
        return
    os.environ["NOTIFY_SENT"] = "1"
    msg = "❌ AutoPoster FAILED\n" + "\n".join(lines[-40:])
    _send_telegram(msg)

def _send_email(subject: str, body: str):
    if not (_SMTP_HOST and _SMTP_USER and _SMTP_PASS and _EMAIL_TO):
        return
    msg = MIMEText(body, _charset="utf-8")
    msg["Subject"] = subject
    msg["From"] = _SMTP_USER
    msg["To"] = _EMAIL_TO
    with smtplib.SMTP(_SMTP_HOST, _SMTP_PORT) as s:
        s.starttls()
        s.login(_SMTP_USER, _SMTP_PASS)
        s.sendmail(_SMTP_USER, [_EMAIL_TO], msg.as_string())

def notify_flush(success: bool, summary_lines: list, include_logs: bool=True, tail: int=40):
    """
    success=True => 성공 메시지
    success=False => 실패 메시지
    summary_lines: 핵심 정보 줄 배열
    include_logs: 최근 로그 tail줄 첨부
    """
    status = "✅ AutoPoster Success" if success else "❌ AutoPoster FAILED"
    core = "\n".join(summary_lines or [])
    logs = ""
    if include_logs and _buf_lines:
        logs = "\n\n[Logs]\n" + "\n".join(_buf_lines[-tail:])

    text = f"{status}\n{core}{logs}"
    _send_telegram(text)
    subj = status.replace("✅ ","").replace("❌ ","")
    _send_email(subj, text)
    
# 하위호환 API
def notify_success(summary_lines):
    if isinstance(summary_lines, (list, tuple)):
        lines = list(summary_lines)
    else:
        lines = [str(summary_lines)]
    notify_flush(True, lines)

def notify_failure(text_or_lines):
    if isinstance(text_or_lines, (list, tuple)):
        lines = list(text_or_lines)
    else:
        lines = [str(text_or_lines)]
    notify_flush(False, lines)

def notify_info(line: str):
    # 중간중간 찍어두면 마지막에 묶여서 전송됨
    log_line(line)