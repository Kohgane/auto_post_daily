# -*- coding: utf-8 -*-
import os, json, requests
from typing import List, Optional, Dict, Any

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

def notify_success(lines, metrics: Optional[Dict[str, Any]] = None):
    """
    Send success notification with optional metrics
    
    Args:
        lines: List of message lines
        metrics: Optional dict with keys: title, sections, cards, hero, links, alerts
    """
    _send("success", lines, metrics)

def notify_error(lines, metrics: Optional[Dict[str, Any]] = None):
    """
    Send error notification with optional metrics
    
    Args:
        lines: List of message lines
        metrics: Optional dict with error details
    """
    _send("error", lines, metrics)

def _send(level, lines, metrics: Optional[Dict[str, Any]] = None):
    """
    Send notification with optional metrics
    
    Args:
        level: 'success' or 'error'
        lines: List of message lines
        metrics: Optional metrics dict with core log info
    """
    # Build message with metrics if provided
    message_lines = list(lines)
    
    if metrics:
        message_lines.append("")  # Empty line separator
        message_lines.append("--- Core Metrics ---")
        if "title" in metrics:
            message_lines.append(f"[TITLE] {metrics['title']}")
        if "sections" in metrics:
            message_lines.append(f"[SECTIONS] {metrics['sections']}")
        if "cards" in metrics:
            message_lines.append(f"[CARDS] {metrics['cards']}")
        if "hero" in metrics:
            message_lines.append(f"[HERO] {metrics['hero']}")
        if "links" in metrics:
            message_lines.append(f"[LINKS] {metrics['links']}")
        if "alerts" in metrics and metrics['alerts']:
            message_lines.append(f"[ALERT] {', '.join(metrics['alerts'])}")
    
    text = _to_text(message_lines)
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
