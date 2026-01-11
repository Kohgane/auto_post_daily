# -*- coding:  utf-8 -*-
"""
강화된 알림 시스템 - Telegram + Slack 핵심 로그 포함
"""
import os
import json
import logging
import requests
from typing import Dict, Optional, List
from datetime import datetime

logger = logging.getLogger("notifier")
logger.setLevel(os.getenv("LOG_LEVEL", "INFO"))


class Notifier:
    """
    Telegram + Slack 통합 알림 시스템
    """
    
    def __init__(self):
        self.telegram_token = os.getenv("TELEGRAM_BOT_TOKEN", "")
        self.telegram_chat_id = os.getenv("TELEGRAM_CHAT_ID", "")
        self.slack_webhook = os.getenv("SLACK_WEBHOOK_URL", "")
    
    def _format_message(self, status: str, details: Dict) -> str:
        """
        핵심 로그 포함한 메시지 포맷
        """
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S KST")
        icon = "✅" if status == "success" else "❌" if status == "error" else "⚠️"
        
        # 기본 정보
        lines = [
            f"{icon} *Auto Post Daily - {status. upper()}*",
            f"📅 {timestamp}",
            ""
        ]
        
        # 주제/카테고리
        if details.get("topic"):
            lines.append(f"📌 주제: `{details['topic']}`")
        
        # 플랫폼별 결과
        if details.get("wordpress"):
            wp = details["wordpress"]
            wp_icon = "✅" if wp. get("success") else "❌"
            lines. append(f"• WordPress: {wp_icon} {wp. get('message', '')}")
            if wp.get("url"):
                lines.append(f"  → {wp['url']}")
        
        if details. get("blogger"):
            bl = details["blogger"]
            bl_icon = "✅" if bl.get("success") else "❌"
            lines.append(f"• Blogger: {bl_icon} {bl.get('message', '')}")
            if bl.get("url"):
                lines.append(f"  → {bl['url']}")
        
        # 크롤링 통계
        if details.get("crawl_stats"):
            stats = details["crawl_stats"]
            lines.append("")
            lines.append(f"📊 크롤링:  {stats.get('articles', 0)}개 기사, {stats.get('products', 0)}개 제품")
            lines.append(f"🖼 이미지: {stats.get('images', 0)}개 수집")
        
        # AI 이미지 생성 통계
        if details. get("ai_image_stats"):
            ai = details["ai_image_stats"]
            lines.append(f"🎨 AI 이미지:  Kling({ai.get('kling', 0)}) / DALL-E({ai.get('dalle', 0)}) / Placeholder({ai.get('placeholder', 0)})")
        
        # 에러 상세
        if details.get("error"):
            lines.append("")
            lines.append(f"❗ 에러:  `{details['error'][: 200]}`")
        
        # 실행 시간
        if details.get("duration"):
            lines. append("")
            lines.append(f"⏱ 실행 시간: {details['duration']:.1f}초")
        
        # GitHub Actions 링크
        if os.getenv("GITHUB_REPOSITORY") and os.getenv("GITHUB_RUN_ID"):
            repo = os.getenv("GITHUB_REPOSITORY")
            run_id = os.getenv("GITHUB_RUN_ID")
            lines.append("")
            lines.append(f"🔗 [GitHub Actions 로그](https://github.com/{repo}/actions/runs/{run_id})")
        
        return "\n". join(lines)
    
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
                "disable_web_page_preview": True
            }
            
            resp = requests.post(url, json=payload, timeout=10)
            
            if resp.status_code == 200:
                logger.info("Telegram notification sent successfully")
                return True
            else: 
                logger.error(f"Telegram failed: {resp.status_code} {resp.text}")
                return False
        except Exception as e:
            logger. error(f"Telegram error: {e}")
            return False
    
    def send_slack(self, status: str, details: Dict) -> bool:
        """Slack 알림 전송"""
        if not self.slack_webhook:
            logger.warning("Slack webhook not configured")
            return False
        
        try:
            # Slack 블록 포맷
            color = "#36a64f" if status == "success" else "#ff0000" if status == "error" else "#ffcc00"
            
            blocks = [
                {
                    "type": "header",
                    "text": {
                        "type": "plain_text",
                        "text":  f"{'✅' if status == 'success' else '❌'} Auto Post Daily - {status.upper()}"
                    }
                },
                {
                    "type": "section",
                    "fields": []
                }
            ]
            
            # 필드 추가
            fields = blocks[1]["fields"]
            
            if details.get("topic"):
                fields. append({"type": "mrkdwn", "text": f"*주제:*\n{details['topic']}"})
            
            if details.get("wordpress"):
                wp = details["wordpress"]
                wp_status = "✅ 성공" if wp.get("success") else f"❌ 실패:  {wp.get('message', '')}"
                fields.append({"type": "mrkdwn", "text": f"*WordPress:*\n{wp_status}"})
            
            if details. get("blogger"):
                bl = details["blogger"]
                bl_status = "✅ 성공" if bl.get("success") else f"❌ 실패: {bl.get('message', '')}"
                fields.append({"type": "mrkdwn", "text": f"*Blogger:*\n{bl_status}"})
            
            if details.get("crawl_stats"):
                stats = details["crawl_stats"]
                fields. append({
                    "type": "mrkdwn",
                    "text": f"*크롤링: *\n기사 {stats.get('articles', 0)}개 / 제품 {stats.get('products', 0)}개"
                })
            
            if details.get("error"):
                blocks.append({
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": f"*에러:*\n```{details['error'][:500]}```"}
                })
            
            payload = {
                "attachments": [{
                    "color": color,
                    "blocks": blocks
                }]
            }
            
            resp = requests. post(self.slack_webhook, json=payload, timeout=10)
            
            if resp.status_code == 200:
                logger.info("Slack notification sent successfully")
                return True
            else: 
                logger.error(f"Slack failed: {resp. status_code}")
                return False
        except Exception as e:
            logger. error(f"Slack error: {e}")
            return False
    
    def notify(self, status: str, details: Dict) -> Dict[str, bool]: 
        """
        모든 채널로 알림 전송
        """
        results = {
            "telegram": self.send_telegram(status, details),
            "slack": self.send_slack(status, details)
        }
        
        logger.info(f"Notification results: {results}")
        return results


def notify_deployment(status: str, **kwargs) -> Dict[str, bool]: 
    """
    배포 결과 알림 (간편 함수)
    """
    notifier = Notifier()
    return notifier. notify(status, kwargs)
