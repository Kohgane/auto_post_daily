# ========================================
# 파일: services/translator.py
# 📍 작업: 전체 파일 교체 - 번역기 순차 시도 + 로깅 강화
# ========================================

# -*- coding: utf-8 -*-
"""
번역 모듈 - 여러 API 순차 시도
"""
import os
import re
import logging
import random
import requests  # ← 이거 추가!

# API 키 상태 확인
def _check_api_keys():
    """API 키 상태 확인 및 로깅"""
    keys_status = []
    
    if os.getenv("DEEPL_API_KEY", "").strip():
        keys_status.append("DeepL")
    if os.getenv("AZURE_TRANSLATOR_KEY", "").strip():
        keys_status.append("Azure")
    if os.getenv("AWS_ACCESS_KEY_ID", "").strip() and os.getenv("AWS_SECRET_ACCESS_KEY", "").strip():
        keys_status.append("AWS")
    if os.getenv("OPENAI_API_KEY", "").strip():
        keys_status.append("OpenAI")
    
    logger.info(f"Available translation APIs: {keys_status if keys_status else 'NONE!'}")
    return keys_status

# 모듈 로드 시 확인
_available_apis = _check_api_keys()

logger = logging.getLogger(__name__)

# 사용된 엔진 기록 (전역)
_used_engines = []

# 블로그 스타일 로드
BLOG_STYLE = ""
try:
    style_path = os.path.join(os.path.dirname(__file__), "..", "config", "blog_style.txt")
    if os.path.exists(style_path):
        with open(style_path, "r", encoding="utf-8") as f:
            BLOG_STYLE = f.read()
        logger.info("Loaded blog style from config/blog_style.txt")
except:
    pass


def get_used_engines() -> list:
    """사용된 번역 엔진 목록 반환"""
    return list(set(_used_engines))  # 중복 제거


def get_translation_prompt(text: str, topic: str = "", depth_info: Dict = None) -> str:
    """주제별 + 깊이별 번역 프롬프트 생성"""
    topic_lower = topic.lower() if topic else ""
    
    # 심층 분석이 필요한 경우
    if depth_info and depth_info.get("requires_deep_review"):
        depth_level = depth_info.get("depth_level", "standard")
        multiplier = depth_info.get("suggested_length_multiplier", 2.0)
        
        if depth_level == "academic":
            return f"""다음 영문을 한글로 번역하되, **학술적 깊이**를 갖춘 분석으로 확장해주세요.

**요구사항:**
- 원문의 {multiplier}배 이상 분량
- 전문 용어는 한글(영문) 형태로 표기
- 주요 주장에 대해 [저자, 연도] 형식으로 가상의 인용 표기
- 학술적이면서도 일반 독자가 이해할 수 있는 톤
- 이론적 배경, 방법론, 비판적 분석 포함

**포함해야 할 요소:**
1. 저자/창작자의 학문적/전문적 배경
2. 핵심 이론과 개념 설명
3. 기존 연구/작품과의 비교
4. 비판적 분석 (강점/약점)
5. 해당 분야에 미치는 영향

영문:
{text}

한글 학술 분석:"""

        elif depth_level == "professional":
            return f"""다음 영문을 한글로 번역하되, **전문가 수준**의 분석으로 확장해주세요.

**요구사항:**
- 원문의 {multiplier}배 이상 분량
- 업계 전문 용어 활용
- 실무 적용 관점 포함
- 구체적 사례와 데이터 언급

**포함해야 할 요소:**
1. 실무 적용 가능성
2. 업계 동향과의 연결
3. 전문가 관점에서의 평가
4. 구체적 적용 사례
5. 개선점 및 보완 사항

영문:
{text}

한글 전문가 분석:"""

    # 기존 주제별 프롬프트
    if "music" in topic_lower:
        return f"""다음 영문을 한글로 번역해주세요.

**스타일:** 음악 리뷰어처럼 감정적이고 전문적으로
- "이 곡 진짜 미쳤다", "소름 돋았다" 같은 생생한 표현 OK
- 프로덕션, 믹싱, 사운드 등 전문 용어 포함
- 원문의 2배 이상으로 확장

영문:
{text}

한글 번역:"""

    elif "movie" in topic_lower or "film" in topic_lower:
        return f"""다음 영문을 한글로 번역해주세요.

**스타일:** 영화 평론가처럼 감정적이고 전문적으로
- "이 장면에서 숨이 멎었다", "감독이 미쳤다" 같은 표현 OK
- 미장센, 촬영, 편집 등 전문 용어 포함
- 원문의 2배 이상으로 확장

영문:
{text}

한글 번역:"""

    else:
        return f"""다음 영문을 자연스러운 한글로 번역해주세요.
친근하지만 전문적인 블로그 톤으로, 원문의 1.5배 이상으로 확장해주세요.

영문:
{text}

한글 번역:"""


def safe_translate(text: str, max_length: int = 4000, topic: str = "", depth_info: dict = None) -> str:
    """안전한 번역 - 여러 API 순차 시도"""
    global _used_engines
    
    if not text or len(text.strip()) < 10:
        logger.warning(f"safe_translate: Text too short ({len(text) if text else 0} chars)")
        return text
    
    text = text[:max_length]
    logger.info(f"safe_translate: Starting translation, {len(text)} chars, topic={topic}")
    
    # ===== 1. DeepL 시도 =====
    logger.info("Trying DeepL...")
    result = _try_deepl(text)
    if result and re.search(r'[가-힣]', result):
        _used_engines.append("DeepL")
        logger.info(f"✅ DeepL success: {len(result)} chars")
        return result
    
    # ===== 2. Azure 시도 =====
    logger.info("Trying Azure...")
    result = _try_azure(text)
    if result and re.search(r'[가-힣]', result):
        _used_engines.append("Azure")
        logger.info(f"✅ Azure success: {len(result)} chars")
        return result
    
    # ===== 3. AWS 시도 =====
    logger.info("Trying AWS...")
    result = _try_aws(text)
    if result and re.search(r'[가-힣]', result):
        _used_engines.append("AWS")
        logger.info(f"✅ AWS success: {len(result)} chars")
        return result
    
    # ===== 4. OpenAI 시도 =====
    logger.info("Trying OpenAI...")
    prompt = get_translation_prompt(text, topic)
    result = _try_openai(prompt, topic)
    if result and re.search(r'[가-힣]', result):
        _used_engines.append("OpenAI GPT")
        logger.info(f"✅ OpenAI success: {len(result)} chars")
        return result
    
    # ===== 모두 실패 =====
    logger.error("❌ All translation APIs failed!")
    return text

def _try_deepl(text: str) -> str:
    """DeepL 번역"""
    api_key = os.getenv("DEEPL_API_KEY", "").strip()
    if not api_key:
        logger.debug("DeepL: No API key")
        return ""
    
    try:
        # Free API vs Pro API
        if api_key.endswith(":fx"):
            url = "https://api-free.deepl.com/v2/translate"
        else:
            url = "https://api.deepl.com/v2/translate"
        
        resp = requests.post(
            url,
            data={
                "auth_key": api_key,
                "text": text[:5000],  # DeepL 제한
                "target_lang": "KO",
            },
            timeout=30
        )
        
        if resp.status_code == 200:
            data = resp.json()
            translated = data.get("translations", [{}])[0].get("text", "")
            if translated and re.search(r'[가-힣]', translated):
                return translated
            else:
                logger.warning("DeepL: No Korean in result")
        else:
            logger.warning(f"DeepL failed: {resp.status_code} - {resp.text[:100]}")
            
    except Exception as e:
        logger.warning(f"DeepL error: {e}")
    
    return ""


def _try_azure(text: str) -> str:
    """Azure Translator"""
    api_key = os.getenv("AZURE_TRANSLATOR_KEY", "").strip()
    region = os.getenv("AZURE_TRANSLATOR_REGION", "koreacentral").strip()
    
    if not api_key:
        logger.debug("Azure: No API key")
        return ""
    
    try:
        url = "https://api.cognitive.microsofttranslator.com/translate"
        params = {"api-version": "3.0", "to": "ko"}
        headers = {
            "Ocp-Apim-Subscription-Key": api_key,
            "Ocp-Apim-Subscription-Region": region,
            "Content-Type": "application/json"
        }
        body = [{"text": text[:5000]}]
        
        resp = requests.post(url, params=params, headers=headers, json=body, timeout=30)
        
        if resp.status_code == 200:
            data = resp.json()
            translated = data[0].get("translations", [{}])[0].get("text", "")
            if translated and re.search(r'[가-힣]', translated):
                return translated
            else:
                logger.warning("Azure: No Korean in result")
        else:
            logger.warning(f"Azure failed: {resp.status_code} - {resp.text[:100]}")
            
    except Exception as e:
        logger.warning(f"Azure error: {e}")
    
    return ""


def _try_aws(text: str) -> str:
    """AWS Translate"""
    access_key = os.getenv("AWS_ACCESS_KEY_ID", "").strip()
    secret_key = os.getenv("AWS_SECRET_ACCESS_KEY", "").strip()
    region = os.getenv("AWS_REGION", "ap-northeast-2").strip()
    
    if not access_key or not secret_key:
        logger.debug("AWS: No credentials")
        return ""
    
    try:
        import boto3
        
        client = boto3.client(
            'translate',
            region_name=region,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
        )
        
        # AWS는 5000바이트 제한
        response = client.translate_text(
            Text=text[:4500],
            SourceLanguageCode="en",
            TargetLanguageCode="ko"
        )
        
        translated = response.get("TranslatedText", "")
        if translated and re.search(r'[가-힣]', translated):
            return translated
        else:
            logger.warning("AWS: No Korean in result")
            
    except ImportError:
        logger.debug("AWS: boto3 not installed")
    except Exception as e:
        logger.warning(f"AWS error: {e}")
    
    return ""


def _try_openai(prompt: str, topic: str = "") -> str:
    """OpenAI 번역"""
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        logger.debug("OpenAI: No API key")
        return ""
    
    try:
        import openai
        client = openai.OpenAI(api_key=api_key)
        
        # 음악/영화는 더 창의적으로
        topic_lower = topic.lower() if topic else ""
        if "music" in topic_lower or "movie" in topic_lower:
            max_tokens = 3000
            temperature = 0.8
        else:
            max_tokens = 2000
            temperature = 0.7
        
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "당신은 전문 번역가입니다. 자연스러운 한글로 번역합니다."},
                {"role": "user", "content": prompt}
            ],
            temperature=temperature,
            max_tokens=max_tokens,
        )
        
        result = response.choices[0].message.content.strip()
        if result and re.search(r'[가-힣]', result):
            return result
        else:
            logger.warning("OpenAI: No Korean in result")
            
    except Exception as e:
        logger.warning(f"OpenAI error: {e}")
    
    return ""


def translate_title(title: str) -> str:
    """제목 번역"""
    if not title or len(title.strip()) < 3:
        return title
    
    # OpenAI로 간단히 번역
    api_key = os.getenv("OPENAI_API_KEY", "")
    if not api_key:
        return title
    
    try:
        import openai
        client = openai.OpenAI(api_key=api_key)
        
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "영문 제목을 자연스러운 한글로 번역해주세요. 간결하게."},
                {"role": "user", "content": title}
            ],
            temperature=0.3,
            max_tokens=100,
        )
        
        result = response.choices[0].message.content.strip()
        if result and re.search(r'[가-힣]', result):
            return result
            
    except Exception as e:
        logger.warning(f"Title translation failed: {e}")
    
    return title
