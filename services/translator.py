# -*- coding: utf-8 -*-
"""
번역 서비스 - 페일오버 체인
DeepL → AWS Translate → Azure → Google → 원문 유지
"""
import os
import json
import base64
import logging
import requests
from typing import Optional

logger = logging.getLogger("translator")


class Translator:
    """다중 번역 서비스 with 페일오버"""
    
    def __init__(self):
        self.deepl_key = os.getenv("DEEPL_API_KEY", "")
        self.aws_access_key = os.getenv("AWS_TRANSLATE_ACCESS_KEY_ID", "")
        self.aws_secret_key = os.getenv("AWS_TRANSLATE_SECRET_ACCESS_KEY", "")
        self.aws_region = os.getenv("AWS_TRANSLATE_REGION", "us-east-1")
        self.azure_key = os.getenv("AZURE_TRANSLATOR_KEY", "")
        self.azure_region = os.getenv("AZURE_TRANSLATOR_REGION", "koreacentral")
        
        self.stats = {
            "deepl": 0,
            "aws": 0,
            "azure": 0,
            "google": 0,
            "failed": 0
        }
    
    def translate_deepl(self, text: str, target: str = "KO") -> Optional[str]:
        """DeepL 번역"""
        if not self.deepl_key:
            return None
        
        try: 
            # Free API vs Pro API
            if ":fx" in self.deepl_key:
                url = "https://api-free.deepl.com/v2/translate"
            else:
                url = "https://api.deepl.com/v2/translate"
            
            resp = requests.post(
                url,
                data={
                    "auth_key": self.deepl_key,
                    "text": text,
                    "target_lang": target
                },
                timeout=30
            )
            
            if resp.status_code == 200:
                result = resp.json()
                if result.get("translations"):
                    self.stats["deepl"] += 1
                    return result["translations"][0]["text"]
            logger.debug(f"DeepL failed: {resp.status_code}")
        except Exception as e: 
            logger.debug(f"DeepL error: {e}")
        return None
    
    def translate_aws(self, text: str, target: str = "ko") -> Optional[str]:
        """AWS Translate"""
        if not (self.aws_access_key and self.aws_secret_key):
            return None
        
        try:
            import boto3
            
            client = boto3.client(
                'translate',
                aws_access_key_id=self.aws_access_key,
                aws_secret_access_key=self.aws_secret_key,
                region_name=self.aws_region
            )
            
            result = client.translate_text(
                Text=text[:5000],  # AWS 제한
                SourceLanguageCode='auto',
                TargetLanguageCode=target
            )
            
            if result.get("TranslatedText"):
                self.stats["aws"] += 1
                return result["TranslatedText"]
        except ImportError:
            logger.debug("boto3 not installed")
        except Exception as e:
            logger.debug(f"AWS Translate error: {e}")
        return None
    
    def translate_azure(self, text: str, target: str = "ko") -> Optional[str]:
        """Azure Translator"""
        if not self.azure_key:
            return None
        
        try: 
            url = "https://api.cognitive.microsofttranslator.com/translate"
            params = {
                "api-version":"3.0",
                "to": target
            }
            headers = {
                "Ocp-Apim-Subscription-Key": self.azure_key,
                "Ocp-Apim-Subscription-Region": self.azure_region,
                "Content-Type": "application/json"
            }
            body = [{"text": text[: 5000]}]
            
            resp = requests.post(url, params=params, headers=headers, json=body, timeout=30)
            
            if resp.status_code == 200:
                result = resp.json()
                if result and result[0].get("translations"):
                    self.stats["azure"] += 1
                    return result[0]["translations"][0]["text"]
            logger.debug(f"Azure failed:{resp.status_code}")
        except Exception as e: 
            logger.debug(f"Azure error: {e}")
        return None
    
    def translate_google(self, text:  str, target: str = "ko") -> Optional[str]: 
        """Google Cloud Translation (GCP credentials 사용)"""
        gcp_creds = os.getenv("GCP_CREDENTIALS_JSON_B64", "")
        if not gcp_creds:
            return None
        
        try:
            from google.cloud import translate_v2 as translate
            
            # Base64 디코딩하여 credentials 파일 생성
            creds_json = base64.b64decode(gcp_creds).decode('utf-8')
            creds_path = "/tmp/gcp_creds.json"
            with open(creds_path, 'w') as f:
                f.write(creds_json)
            
            os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = creds_path
            
            client = translate.Client()
            result = client.translate(text[: 5000], target_language=target)
            
            if result.get("translatedText"):
                self.stats["google"] += 1
                return result["translatedText"]
        except ImportError: 
            logger.debug("google-cloud-translate not installed")
        except Exception as e: 
            logger.debug(f"Google Translate error: {e}")
        return None
    
    def translate(self, text: str, target: str = "ko") -> str:
        """페일오버 체인으로 번역"""
        if not text or len(text.strip()) < 10:
            return text
        
        # 이미 한글이면 스킵
        korean_chars = sum(1 for c in text if '\uac00' <= c <= '\ud7a3')
        if korean_chars > len(text) * 0.3:
            return text
        
        # 1. DeepL
        result = self.translate_deepl(text, "KO")
        if result:
            return result
        
        # 2. AWS Translate
        result = self.translate_aws(text, "ko")
        if result:
            return result
        
        # 3. Azure
        result = self.translate_azure(text, "ko")
        if result: 
            return result
        
        # 4. Google
        result = self.translate_google(text, "ko")
        if result: 
            return result
        
        # 실패시 원문 반환
        self.stats["failed"] += 1
        logger.warning("All translation services failed, returning original text")
        return text
    
    def get_stats(self):
        return self.stats


# 싱글톤 인스턴스
_translator = None

def get_translator() -> Translator: 
    global _translator
    if _translator is None:
        _translator = Translator()
    return _translator


def translate_text(text: str, target: str = "ko") -> str:
    """번역 헬퍼 함수"""
    return get_translator().translate(text, target)


def translate_list(texts: list, target: str = "ko") -> list:
    """여러 텍스트 번역"""
    translator = get_translator()
    return [translator.translate(t, target) for t in texts]
