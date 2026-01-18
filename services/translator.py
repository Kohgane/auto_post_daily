# -*- coding:  utf-8 -*-
"""
번역 서비스 - 자연스럽고 친근한 한글 번역
"""
import os
import re
import logging
from typing import Optional

logger = logging.getLogger("translator")


def translate_text(text: str, target_lang: str = "ko") -> str:
    """
    텍스트 번역 - 자연스럽고 친근하며 전문적인 톤
    """
    if not text or len(text.strip()) < 5:
        return text
    
    # 이미 한글이 많으면 번역 불필요
    korean_chars = len(re.findall(r'[가-힣]', text))
    if korean_chars > len(text) * 0.3:
        return text
    
    # 1. OpenAI GPT 번역 시도 (가장 자연스러움)
    result = _translate_with_openai(text)
    if result and result != text:
        return result
    
    # 2. Google Cloud Translation 시도
    result = _translate_with_google(text)
    if result and result != text:
        return result
    
    # 3. DeepL 시도
    result = _translate_with_deepl(text)
    if result and result != text: 
        return result
    
    return text


def _translate_with_openai(text: str) -> Optional[str]:
    """OpenAI GPT로 자연스러운 번역"""
    api_key = os.getenv("OPENAI_API_KEY", "")
    if not api_key: 
        return None
    
    try:
        import openai
        client = openai.OpenAI(api_key=api_key)
        
        prompt = f"""다음 영문을 한국어로 번역해주세요. 

번역 스타일 가이드:
- 자연스럽고 친근한 말투 (딱딱하지 않게)
- 전문적이면서도 읽기 쉽게
- 직역보다는 의역 선호 (자연스러운 한국어 표현)
- 어색한 번역체 피하기
- 적절한 이모지 사용 가능
- "~입니다", "~해요" 혼용 가능

예시:
- "The coffee was amazing" → "커피가 정말 맛있었어요"
- "This place is known for..." → "이곳은 ~로 유명한데요"
- "You should definitely try" → "꼭 한번 드셔보세요"

원문: 
{text}

번역:"""

        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role":  "system", "content": "당신은 자연스럽고 친근한 한국어 번역 전문가입니다. 번역체가 아닌, 원래 한국어로 쓴 것처럼 자연스럽게 번역합니다."},
                {"role": "user", "content":  prompt}
            ],
            max_tokens=2000,
            temperature=0.3
        )
        
        result = response.choices[0].message.content.strip()
        
        # "번역:" 등의 접두어 제거
        result = re.sub(r'^(번역|Translation|한국어)[:\s]*', '', result, flags=re.IGNORECASE)
        
        return result.strip()
        
    except Exception as e:
        logger.warning(f"OpenAI translation failed: {e}")
        return None


def _translate_with_google(text: str) -> Optional[str]:
    """Google Cloud Translation"""
    try: 
        from google.cloud import translate_v2 as translate
        
        client = translate.Client()
        result = client.translate(text, target_language="ko")
        
        translated = result.get("translatedText", "")
        
        # HTML 엔티티 디코딩
        import html
        translated = html.unescape(translated)
        
        return translated
        
    except Exception as e:
        logger.debug(f"Google translation failed: {e}")
        return None


def _translate_with_deepl(text: str) -> Optional[str]:
    """DeepL 번역"""
    api_key = os.getenv("DEEPL_API_KEY", "")
    if not api_key:
        return None
    
    try:
        import requests
        
        url = "https://api-free.deepl.com/v2/translate"
        if "api.deepl.com" in api_key: 
            url = "https://api.deepl.com/v2/translate"
        
        response = requests.post(
            url,
            data={
                "auth_key": api_key,
                "text": text,
                "target_lang": "KO"
            },
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            return result["translations"][0]["text"]
        
        return None
        
    except Exception as e:
        logger.debug(f"DeepL translation failed:  {e}")
        return None


def translate_title(text: str) -> str:
    """제목 전용 번역 - 더 간결하게"""
    if not text or len(text.strip()) < 3:
        return text
    
    korean_chars = len(re.findall(r'[가-힣]', text))
    if korean_chars > len(text) * 0.3:
        return text
    
    api_key = os.getenv("OPENAI_API_KEY", "")
    if not api_key:
        return translate_text(text)
    
    try:
        import openai
        client = openai.OpenAI(api_key=api_key)
        
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "제목을 간결하고 임팩트 있는 한국어로 번역하세요. 번역체 피하고 자연스럽게. "},
                {"role": "user", "content": f"제목 번역: {text}"}
            ],
            max_tokens=100,
            temperature=0.2
        )
        
        result = response.choices[0].message.content.strip()
        result = re.sub(r'^(제목|번역)[:\s]*', '', result, flags=re.IGNORECASE)
        
        return result.strip()
        
    except Exception as e: 
        logger.warning(f"Title translation failed: {e}")
        return translate_text(text)
