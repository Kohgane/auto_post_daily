# -*- coding: utf-8 -*-
"""
Production-ready translation pipeline with multi-engine fallback.
Prioritizes low-cost solutions: DeepL -> HuggingFace -> Google -> OpenAI -> Azure -> AWS -> Fallback
"""
import os
import json
import base64
import logging
from typing import Optional

logger = logging.getLogger("translate_pipeline")
logger.setLevel(os.getenv("LOG_LEVEL", "INFO"))


def translate_ko(text: str) -> str:
    """
    Translate text to Korean using multi-engine fallback prioritizing low cost.
    
    Fallback order:
    1. DeepL (free/paid keys) - lowest cost, high quality
    2. HuggingFace Inference - free tier available
    3. Google Cloud Translate - existing integration
    4. OpenAI GPT-4o-mini - cap tokens for cost control
    5. Azure Translator - optional
    6. AWS Translate - optional
    7. Fallback - guaranteed output with Korean prefix
    
    Args:
        text: Text to translate to Korean
        
    Returns:
        Translated Korean text or fallback with Korean prefix
    """
    text = (text or "").strip()
    if not text:
        return ""
    
    # Truncate very long texts to control costs (max ~5000 chars)
    if len(text) > 5000:
        text = text[:5000]
    
    # 1. DeepL
    result = _try_deepl(text)
    if result:
        return result
    
    # 2. HuggingFace Inference
    result = _try_huggingface(text)
    if result:
        return result
    
    # 3. Google Cloud Translate
    result = _try_google(text)
    if result:
        return result
    
    # 4. OpenAI GPT-4o-mini
    result = _try_openai(text)
    if result:
        return result
    
    # 5. Azure Translator
    result = _try_azure(text)
    if result:
        return result
    
    # 6. AWS Translate
    result = _try_aws(text)
    if result:
        return result
    
    # 7. Final fallback - guaranteed output
    return _fallback(text)


def _try_deepl(text: str) -> Optional[str]:
    """Try DeepL translation (free/paid keys both work)"""
    api_key = os.getenv("DEEPL_API_KEY", "").strip()
    if not api_key:
        return None
    
    try:
        import requests
        
        # Determine endpoint based on key type (free vs paid)
        # Free keys end with ":fx"
        endpoint = "https://api-free.deepl.com/v2/translate" if api_key.endswith(":fx") else "https://api.deepl.com/v2/translate"
        
        response = requests.post(
            endpoint,
            headers={"Authorization": f"DeepL-Auth-Key {api_key}"},
            data={
                "text": text,
                "target_lang": "KO",
                "source_lang": "EN"
            },
            timeout=int(os.getenv("TRANSLATE_TIMEOUT", "12"))
        )
        response.raise_for_status()
        
        data = response.json()
        translations = data.get("translations", [])
        if translations and translations[0].get("text"):
            logger.info("[TRANS] DeepL success")
            return translations[0]["text"]
    except Exception as e:
        logger.info(f"[TRANS] DeepL failed: {e}")
    
    return None


def _try_huggingface(text: str) -> Optional[str]:
    """Try HuggingFace Inference API translation"""
    api_token = os.getenv("HUGGINGFACE_API_TOKEN", "").strip()
    model = os.getenv("HUGGINGFACE_MODEL", "facebook/nllb-200-distilled-600M").strip()
    
    if not api_token:
        return None
    
    try:
        import requests
        
        # For NLLB models, use specific language codes
        # eng_Latn -> kor_Hang
        api_url = f"https://api-inference.huggingface.co/models/{model}"
        
        headers = {"Authorization": f"Bearer {api_token}"}
        payload = {
            "inputs": text,
            "parameters": {
                "src_lang": "eng_Latn",
                "tgt_lang": "kor_Hang"
            }
        }
        
        response = requests.post(
            api_url,
            headers=headers,
            json=payload,
            timeout=int(os.getenv("TRANSLATE_TIMEOUT", "12"))
        )
        response.raise_for_status()
        
        result = response.json()
        # Handle different response formats
        if isinstance(result, list) and len(result) > 0:
            translated = result[0].get("translation_text") or result[0].get("generated_text", "")
            if translated:
                logger.info("[TRANS] HuggingFace success")
                return translated
        elif isinstance(result, dict):
            translated = result.get("translation_text") or result.get("generated_text", "")
            if translated:
                logger.info("[TRANS] HuggingFace success")
                return translated
    except Exception as e:
        logger.info(f"[TRANS] HuggingFace failed: {e}")
    
    return None


def _try_google(text: str) -> Optional[str]:
    """Try Google Cloud Translate (existing integration)"""
    try:
        from google.cloud import translate_v2 as translate
        from google.oauth2 import service_account
        
        b64 = os.getenv("GCP_CREDENTIALS_JSON_B64", "").strip()
        if not b64:
            return None
        
        data = json.loads(base64.b64decode(b64))
        creds = service_account.Credentials.from_service_account_info(data)
        client = translate.Client(credentials=creds)
        
        result = client.translate(text, target_language="ko")
        translated = result.get("translatedText", "")
        if translated:
            logger.info("[TRANS] Google success")
            return translated
    except Exception as e:
        logger.info(f"[TRANS] Google failed: {e}")
    
    return None


def _try_openai(text: str) -> Optional[str]:
    """Try OpenAI GPT-4o-mini translation with token cap"""
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        return None
    
    try:
        import requests
        
        # Limit input tokens for cost control (roughly 4 chars per token)
        max_chars = 2000
        truncated_text = text[:max_chars] if len(text) > max_chars else text
        
        response = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            },
            json={
                "model": "gpt-4o-mini",
                "messages": [
                    {
                        "role": "system",
                        "content": "You are a professional translator. Translate the following English text to Korean. Only output the translation, no explanations."
                    },
                    {
                        "role": "user",
                        "content": truncated_text
                    }
                ],
                "max_tokens": 1000,  # Cap output tokens
                "temperature": 0.3
            },
            timeout=int(os.getenv("TRANSLATE_TIMEOUT", "12"))
        )
        response.raise_for_status()
        
        data = response.json()
        translated = data.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
        if translated:
            logger.info("[TRANS] OpenAI success")
            return translated
    except Exception as e:
        logger.info(f"[TRANS] OpenAI failed: {e}")
    
    return None


def _try_azure(text: str) -> Optional[str]:
    """Try Azure Translator"""
    api_key = os.getenv("AZURE_TRANSLATOR_KEY", "").strip()
    region = os.getenv("AZURE_TRANSLATOR_REGION", "").strip()
    
    if not api_key:
        return None
    
    try:
        import requests
        import uuid
        
        endpoint = "https://api.cognitive.microsofttranslator.com"
        path = "/translate"
        constructed_url = endpoint + path
        
        params = {
            "api-version": "3.0",
            "from": "en",
            "to": "ko"
        }
        
        headers = {
            "Ocp-Apim-Subscription-Key": api_key,
            "Ocp-Apim-Subscription-Region": region,
            "Content-type": "application/json",
            "X-ClientTraceId": str(uuid.uuid4())
        }
        
        body = [{"text": text}]
        
        response = requests.post(
            constructed_url,
            params=params,
            headers=headers,
            json=body,
            timeout=int(os.getenv("TRANSLATE_TIMEOUT", "12"))
        )
        response.raise_for_status()
        
        data = response.json()
        if data and len(data) > 0:
            translations = data[0].get("translations", [])
            if translations and translations[0].get("text"):
                logger.info("[TRANS] Azure success")
                return translations[0]["text"]
    except Exception as e:
        logger.info(f"[TRANS] Azure failed: {e}")
    
    return None


def _try_aws(text: str) -> Optional[str]:
    """Try AWS Translate"""
    access_key = os.getenv("AWS_TRANSLATE_ACCESS_KEY_ID", "").strip()
    secret_key = os.getenv("AWS_TRANSLATE_SECRET_ACCESS_KEY", "").strip()
    region = os.getenv("AWS_TRANSLATE_REGION", "us-east-1").strip()
    
    if not (access_key and secret_key):
        return None
    
    try:
        import boto3
        
        client = boto3.client(
            "translate",
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name=region
        )
        
        result = client.translate_text(
            Text=text,
            SourceLanguageCode="en",
            TargetLanguageCode="ko"
        )
        
        translated = result.get("TranslatedText", "")
        if translated:
            logger.info("[TRANS] AWS success")
            return translated
    except Exception as e:
        logger.info(f"[TRANS] AWS failed: {e}")
    
    return None


def _fallback(text: str) -> str:
    """Final fallback - guaranteed output with Korean prefix"""
    # Truncate to reasonable length
    base = text[:720] if text else ""
    if base:
        return f"자동 한글 요약: {base}…"
    else:
        return "자동 한글 요약: (원문이 충분하지 않습니다.)"
