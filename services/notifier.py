# -*- coding: utf-8 -*-
"""
강화된 알림 시스템 - Telegram + Slack 핵심 로그 포함
"""
import os
import logging
import requests
from datetime import datetime
from typing import Dict

logger = logging.getLogger("notifier")


class Notifier:
    """Telegram + Slack 통합 알림 시스템"""
    
    def __init__(self):
        self.telegram_token = os.getenv("TELEGRAM_BOT_TOKEN", "")
        self.telegram_chat_id = os.getenv("TELEGRAM_CHAT_ID", "")
        self.slack_webhook = os.getenv("SLACK_WEBHOOK_URL", "")
    
    def _format_message(self, status: str, details: Dict) -> str:
        """핵심 로그 포함한 메시지 포맷"""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        icon = "✅" if status == "success" else "❌" if status == "error" else "⚠️"
        
        lines = [
            f"{icon} *Auto Post Daily - {status. upper()}*",
            f"📅 {timestamp}",
            "",
        ]
        
        if details. get("topic"):
            lines. append(f"📌 주제: `{details['topic']}`")
        
        wp = details.get("wordpress", {})
        wp_icon = "✅" if wp. get("success") else "❌"
        lines.append(f"• WordPress: {wp_icon} {wp.get('message', 'N/A')}")
        if wp.get("url"):
            lines. append(f"  → {wp['url']}")
        
        bl = details.get("blogger", {})
        bl_icon = "✅" if bl.get("success") else "❌"
        lines. append(f"• Blogger: {bl_icon} {bl.get('message', 'N/A')}")
        if bl.get("url"):
            lines. append(f"  → {bl['url']}")
        
        stats = details.get("crawl_stats", {})
        if stats: 
            lines.append("")
            lines.append(f"📊 크롤링:  {stats.get('articles', 0)}개 기사, {stats.get('products', 0)}개 제품")
        
        if details.get("error"):
            lines. append("")
            lines.append(f"❗ 에러:  `{str(details['error'])[: 200]}`")
        
        lines.append("")
        lines.append(f"⏱ 실행 시간:  {details.get('duration', 0):.1f}초")
        
        repo = os.getenv("GITHUB_REPOSITORY")
        run_id = os. getenv("GITHUB_RUN_ID")
        if repo and run_id: 
            lines.append(f"🔗 https://github.com/{repo}/actions/runs/{run_id}")
        
        return "\n".join(lines)
    
    def send_telegram(self, status: str, details:  Dict) -> bool:
        """Telegram 알림 전송"""
        if not (self.telegram_token and self.telegram_chat_id):
            logger.warning("Telegram credentials not configured")
            return False
        
        try:
            message = self._format_message(status, details)
            url = f"https://api.telegram.org/bot{self. telegram_token}/sendMessage"
            payload = {
                "chat_id": self.telegram_chat_id,
                "text": message,
                "parse_mode": "Markdown",
                "disable_web_page_preview":  True
            }
            resp = requests.post(url, json=payload, timeout=10)
            if resp.status_code == 200:
                logger.info("Telegram notification sent")
                return True
            logger.error(f"Telegram failed: {resp.status_code}")
        except Exception as e: 
            logger.error(f"Telegram error: {e}")
        return False
    
    def send_slack(self, status: str, details: Dict) -> bool:
        """Slack 알림 전송"""
        if not self.slack_webhook:
            logger.warning("Slack webhook not configured")
            return False
        
        try:
            message = self._format_message(status, details)
            color = "#36a64f" if status == "success" else "#ff0000"
            payload = {
                "attachments": [{
                    "color": color,
                    "text": message. replace("*", "").replace("`", ""),
                    "footer": "Auto Post Daily"
                }]
            }
            resp = requests.post(self.slack_webhook, json=payload, timeout=10)
            if resp.status_code == 200:
                logger. info("Slack notification sent")
                return True
            logger. error(f"Slack failed: {resp.status_code}")
        except Exception as e:
            logger.error(f"Slack error: {e}")
        return False
    
    def notify(self, status: str, details: Dict) -> Dict[str, bool]: 
        """모든 채널로 알림 전송"""
        return {
            "telegram": self.send_telegram(status, details),
            "slack": self.send_slack(status, details)
        }


def notify_deployment(status: str, **kwargs) -> Dict[str, bool]: 
    """배포 결과 알림 (간편 함수)"""
    notifier = Notifier()
    return notifier.notify(status, kwargs)
