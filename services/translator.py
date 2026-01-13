# -*- coding: utf-8 -*-
"""
번역 서비스 - DeepL → Google → 자체 번역 페일오버
"""
import os
import re
import logging
import requests
from typing import Optional

logger = logging.getLogger("translator")


class Translator:
    """다중 번역 서비스 with 페일오버"""
    
    def __init__(self):
        self.deepl_key = os.getenv("DEEPL_API_KEY", "")
        self.google_key = os. getenv("GCP_CREDENTIALS_JSON_B64", "")
        self.azure_key = os. getenv("AZURE_TRANSLATOR_KEY", "")
        self.azure_region = os. getenv("AZURE_TRANSLATOR_REGION", "koreacentral")
        
        self.stats = {
            "deepl_success": 0,
            "google_success": 0,
            "azure_success": 0,
            "fallback_used": 0
        }
    
    def translate_deepl(self, text: str, target_lang: str = "KO") -> Optional[str]:
        """DeepL 번역"""
        if not self.deepl_key or not text:
            return None
        
        try: 
            resp = requests.post(
                "https://api-free.deepl.com/v2/translate",
                data={
                    "auth_key": self. deepl_key,
                    "text": text[: 5000],
                    "target_lang": target_lang
                },
                timeout=30
            )
            if resp.status_code == 200:
                data = resp. json()
                if data.get("translations"):
                    self.stats["deepl_success"] += 1
                    return data["translations"][0]["text"]
            logger.debug(f"DeepL failed: {resp.status_code}")
        except Exception as e: 
            logger.debug(f"DeepL error: {e}")
        return None
    
    def translate_azure(self, text:  str, target_lang: str = "ko") -> Optional[str]:
        """Azure Translator"""
        if not self.azure_key or not text:
            return None
        
        try:
            headers = {
                "Ocp-Apim-Subscription-Key": self.azure_key,
                "Ocp-Apim-Subscription-Region": self. azure_region,
                "Content-Type": "application/json"
            }
            resp = requests.post(
                f"https://api.cognitive.microsofttranslator.com/translate? api-version=3.0&to={target_lang}",
                headers=headers,
                json=[{"text": text[: 5000]}],
                timeout=30
            )
            if resp.status_code == 200:
                data = resp.json()
                if data and data[0].get("translations"):
                    self.stats["azure_success"] += 1
                    return data[0]["translations"][0]["text"]
            logger.debug(f"Azure failed:  {resp.status_code}")
        except Exception as e: 
            logger.debug(f"Azure error:  {e}")
        return None
    
    def simple_translate(self, text: str) -> str:
        """간단한 자체 번역 (페일오버용)"""
        self.stats["fallback_used"] += 1
        
        replacements = {
            "The": "그",
            "This":  "이",
            "Best": "최고의",
            "Top": "최고",
            "New": "새로운",
            "Latest": "최신",
            "Guide": "가이드",
            "Review": "리뷰",
            "Tips": "팁",
            "How to": "방법",
            "What is": "무엇인가",
            "Why": "왜",
            "Fashion": "패션",
            "Beauty": "뷰티",
            "Travel": "여행",
            "Food":  "음식",
            "Tech": "테크",
            "Living": "리빙",
            "Health": "건강",
            "Music": "음악",
            "Movie": "영화",
            "Book":  "책",
            "Coffee": "커피",
            "Photo": "사진",
        }
        
        result = text
        for eng, kor in replacements. items():
            result = re.sub(rf'\b{eng}\b', kor, result, flags=re. IGNORECASE)
        
        return result
    
    def translate(self, text: str, target_lang:  str = "ko") -> str:
        """번역 (페일오버 체인)"""
        if not text or len(text. strip()) < 3:
            return text
        
        # 1. DeepL
        result = self.translate_deepl(text, "KO" if target_lang == "ko" else target_lang. upper())
        if result:
            return result
        
        # 2. Azure
        result = self. translate_azure(text, target_lang)
        if result: 
            return result
        
        # 3. 자체 번역
        return self.simple_translate(text)
    
    def translate_title(self, title:  str) -> str:
        """제목 번역 (영/한)"""
        korean = self.translate(title, "ko")
        if korean and korean != title:
            return f"{title} | {korean}"
        return title
    
    def get_stats(self):
        return self.stats


# 싱글톤 인스턴스
_translator = None

def get_translator() -> Translator:
    global _translator
    if _translator is None: 
        _translator = Translator()
    return _translator


def translate_text(text: str, target_lang: str = "ko") -> str:
    """텍스트 번역 헬퍼"""
    return get_translator().translate(text, target_lang)


def translate_title_bilingual(title: str) -> str:
    """제목 영/한 번역 헬퍼"""
    return get_translator().translate_title(title)
