# -*- coding: utf-8 -*-
"""
번역 모듈 - 여러 API 순차 시도 + 전문 분야 심층 번역
"""
import os
import re
import logging
import requests
import random


logger = logging.getLogger(__name__)

# 사용된 엔진 기록 (전역)
_used_engines = []


def get_available_translators() -> list:
    """사용 가능한 번역기 목록 - 키 존재 여부 로깅"""
    available = []
    
    # DeepL
    deepl_key = os.getenv("DEEPL_API_KEY", "").strip()
    if deepl_key:
        available.append("DeepL")
        logger.info("✅ DeepL API key found")
    else:
        logger.debug("❌ DeepL API key not found")
    
    # Papago
    papago_id = os.getenv("PAPAGO_CLIENT_ID", "").strip()
    papago_secret = os.getenv("PAPAGO_CLIENT_SECRET", "").strip()
    if papago_id and papago_secret:
        available.append("Papago")
        logger.info("✅ Papago credentials found")
    else:
        logger.debug("❌ Papago credentials not found")
    
    # Azure
    azure_key = os.getenv("AZURE_TRANSLATOR_KEY", "").strip()
    if azure_key:
        available.append("Azure Translator")
        logger.info("✅ Azure Translator key found")
    else:
        logger.debug("❌ Azure Translator key not found")
    
    # AWS - 두 가지 이름 체크
    aws_access = os.getenv("AWS_TRANSLATE_ACCESS_KEY_ID", "").strip() or os.getenv("AWS_ACCESS_KEY_ID", "").strip()
    aws_secret = os.getenv("AWS_TRANSLATE_SECRET_ACCESS_KEY", "").strip() or os.getenv("AWS_SECRET_ACCESS_KEY", "").strip()
    if aws_access and aws_secret:
        available.append("AWS Translate")
        logger.info("✅ AWS Translate credentials found")
    else:
        logger.debug("❌ AWS Translate credentials not found")
    
    # OpenAI
    openai_key = os.getenv("OPENAI_API_KEY", "").strip()
    if openai_key:
        available.append("OpenAI GPT")
        logger.info("✅ OpenAI API key found")
    else:
        logger.debug("❌ OpenAI API key not found")
    
    logger.info(f"🌐 Available translators: {available}")
    return available


def get_used_engines() -> list:
    """사용된 번역 엔진 목록 반환"""
    return list(set(_used_engines))


def get_translation_prompt(text: str, topic: str = "", depth_info: dict = None) -> str:
    """주제별 + 깊이별 번역 프롬프트 생성"""
    topic_lower = topic.lower() if topic else ""
    
    # ===== 전문/학술 콘텐츠용 프롬프트 =====
    if depth_info and depth_info.get("requires_deep_review"):
        depth_level = depth_info.get("depth_level", "standard")
        multiplier = depth_info.get("suggested_length_multiplier", 2.0)
        
        if depth_level == "academic":
            return f"""다음 영문을 한글로 번역하되, **학술적 깊이**를 갖춘 분석으로 확장해주세요.

**요구사항:**
- 원문의 {multiplier}배 이상 분량으로 확장
- 전문 용어는 한글(영문) 형태로 표기 (예: 미장센(mise-en-scène))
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

한글 학술 분석 (원문의 3배 분량):"""

        elif depth_level == "professional":
            return f"""다음 영문을 한글로 번역하되, **전문가 수준**의 분석으로 확장해주세요.

**요구사항:**
- 원문의 {multiplier}배 이상 분량으로 확장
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

한글 전문가 분석 (원문의 2배 분량):"""

    # ===== 음악 주제 =====
    if "music" in topic_lower:
        return f"""다음 영문을 한글로 번역해주세요.

**스타일:** 음악 리뷰어/프로듀서처럼 전문적이면서 감정적으로
- "이 곡 진짜 미쳤다", "소름 돋았다" 같은 생생한 표현 OK
- 프로덕션, 믹싱, 마스터링, 사운드 디자인 등 전문 용어 포함
- 원문의 2배 이상으로 확장

**반드시 포함:**
- 프로덕션 분석: 녹음 방식, 악기 편성, 레이어링
- 사운드 분석: 주파수 밸런스, 스테레오 이미지, 다이나믹
- 아티스트 맥락: 디스코그래피에서의 위치, 영향
- 감정적 반응: "이 부분에서 숨이 멎었다" 같은 표현

영문:
{text}

한글 음악 분석 (원문의 2배 이상):"""

    # ===== 영화 주제 =====
    elif "movie" in topic_lower or "film" in topic_lower:
        return f"""다음 영문을 한글로 번역해주세요.

**스타일:** 영화 평론가처럼 전문적이면서 감정적으로
- "이 장면에서 숨이 멎었다", "감독이 미쳤다" 같은 표현 OK
- 미장센, 촬영, 편집, 사운드 디자인 등 전문 용어 포함
- 원문의 2배 이상으로 확장

**반드시 포함:**
- 미장센 분석: 프레임 구성, 색감, 조명의 의미
- 촬영 분석: 카메라 움직임, 렌즈 선택, 앵글
- 편집 분석: 컷의 리듬, 몽타주, 시간 구성
- 사운드 분석: OST, 음향 효과, 침묵의 사용
- 감정적 반응: "엔딩에서 자리에서 일어날 수 없었다"

영문:
{text}

한글 영화 분석 (원문의 2배 이상):"""

    # ===== 책 주제 =====
    elif "book" in topic_lower:
        return f"""다음 영문을 한글로 번역해주세요.

**스타일:** 문학 평론가처럼 전문적이면서 통찰력 있게
- 원문의 1.5배 이상으로 확장
- 저자 배경, 문학사적 맥락 포함

**반드시 포함:**
- 저자 분석: 배경, 이전 작품과의 연결
- 주제 분석: 핵심 메시지, 상징
- 문체 분석: 서술 방식, 언어 특징
- 독서 가치: 누구에게 추천하는지

영문:
{text}

한글 도서 분석:"""

    # ===== 기본 =====
    else:
        return f"""다음 영문을 자연스러운 한글로 번역해주세요.

**스타일:**
- 친근하지만 전문적인 블로그 톤
- 독자와 대화하는 느낌
- 원문의 1.5배 이상으로 확장
- 맥락과 추가 설명 포함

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
    logger.info(f"🌐 Starting translation: {len(text)} chars, topic={topic}")
    
    # ===== 1. DeepL 시도 =====
    logger.info("1️⃣ Trying DeepL...")
    result = _try_deepl(text)
    if result and re.search(r'[가-힣]', result):
        _used_engines.append("DeepL")
        logger.info(f"✅ DeepL SUCCESS: {len(result)} chars")
        return result
    else:
        logger.warning("❌ DeepL failed or no Korean text")
    
    # ===== 2. Papago 시도 =====
    logger.info("2️⃣ Trying Papago...")
    result = _try_papago(text)
    if result and re.search(r'[가-힣]', result):
        _used_engines.append("Papago")
        logger.info(f"✅ Papago SUCCESS: {len(result)} chars")
        return result
    else:
        logger.warning("❌ Papago failed or no Korean text")
    
    # ===== 3. Azure 시도 =====
    logger.info("3️⃣ Trying Azure...")
    result = _try_azure(text)
    if result and re.search(r'[가-힣]', result):
        _used_engines.append("Azure")
        logger.info(f"✅ Azure SUCCESS: {len(result)} chars")
        return result
    else:
        logger.warning("❌ Azure failed or no Korean text")
    
    # ===== 4. AWS 시도 =====
    logger.info("4️⃣ Trying AWS...")
    result = _try_aws(text)
    if result and re.search(r'[가-힣]', result):
        _used_engines.append("AWS")
        logger.info(f"✅ AWS SUCCESS: {len(result)} chars")
        return result
    else:
        logger.warning("❌ AWS failed or no Korean text")
    
    # ===== 5. OpenAI 시도 =====
    logger.info("5️⃣ Trying OpenAI...")
    prompt = get_translation_prompt(text, topic, depth_info)
    result = _try_openai(prompt, topic, depth_info)
    if result and re.search(r'[가-힣]', result):
        _used_engines.append("OpenAI GPT")
        logger.info(f"✅ OpenAI SUCCESS: {len(result)} chars")
        return result
    else:
        logger.warning("❌ OpenAI failed or no Korean text")
    
    # ===== 모두 실패 =====
    logger.error("❌❌❌ ALL translation APIs failed!")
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
                "text": text[:5000],
                "target_lang": "KO",
            },
            timeout=30
        )
        
        if resp.status_code == 200:
            data = resp.json()
            translated = data.get("translations", [{}])[0].get("text", "")
            if translated:
                return translated
        else:
            logger.warning(f"DeepL failed: {resp.status_code}")
            
    except Exception as e:
        logger.warning(f"DeepL error: {e}")
    
    return ""


def _try_papago(text: str) -> str:
    """Papago 번역"""
    client_id = os.getenv("PAPAGO_CLIENT_ID", "").strip()
    client_secret = os.getenv("PAPAGO_CLIENT_SECRET", "").strip()
    
    # 키 존재 여부 상세 로그
    logger.info(f"Papago: client_id exists={bool(client_id)}, length={len(client_id) if client_id else 0}")
    logger.info(f"Papago: client_secret exists={bool(client_secret)}, length={len(client_secret) if client_secret else 0}")
    
    if not client_id:
        logger.warning("Papago: PAPAGO_CLIENT_ID is empty or not set")
        return ""
    if not client_secret:
        logger.warning("Papago: PAPAGO_CLIENT_SECRET is empty or not set")
        return ""
    
    logger.info(f"Papago: Making request with text length={len(text)}")
    
    try:
        url = "https://openapi.naver.com/v1/papago/n2mt"
        headers = {
            "X-Naver-Client-Id": client_id,
            "X-Naver-Client-Secret": client_secret,
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"
        }
        data = {
            "source": "en",
            "target": "ko",
            "text": text[:5000]
        }
        
        resp = requests.post(url, headers=headers, data=data, timeout=30)
        
        logger.info(f"Papago: Response status={resp.status_code}")
        
        if resp.status_code == 200:
            result = resp.json()
            translated = result.get("message", {}).get("result", {}).get("translatedText", "")
            if translated:
                logger.info(f"Papago: Success, got {len(translated)} chars")
                return translated
            else:
                logger.warning(f"Papago: Empty translation, response={result}")
        else:
            logger.warning(f"Papago: Failed {resp.status_code} - {resp.text[:200]}")
            
    except requests.exceptions.Timeout:
        logger.warning("Papago: Request timeout")
    except Exception as e:
        logger.warning(f"Papago: Exception - {e}")
    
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
            if translated:
                return translated
        else:
            logger.warning(f"Azure failed: {resp.status_code}")
            
    except Exception as e:
        logger.warning(f"Azure error: {e}")
    
    return ""


def _try_aws(text: str) -> str:
    """AWS Translate"""
    # 네 GitHub Secrets 이름에 맞춤
    access_key = os.getenv("AWS_TRANSLATE_ACCESS_KEY_ID", "").strip()
    secret_key = os.getenv("AWS_TRANSLATE_SECRET_ACCESS_KEY", "").strip()
    region = os.getenv("AWS_TRANSLATE_REGION", "").strip() or os.getenv("REGION", "ap-northeast-2").strip()
    
    # 없으면 일반 AWS 키 시도
    if not access_key:
        access_key = os.getenv("AWS_ACCESS_KEY_ID", "").strip()
    if not secret_key:
        secret_key = os.getenv("AWS_SECRET_ACCESS_KEY", "").strip()
    
    if not access_key or not secret_key:
        logger.debug("AWS: No credentials")
        return ""
    
    logger.info(f"AWS: Trying with region={region}")
    
    try:
        import boto3
        
        client = boto3.client(
            'translate',
            region_name=region,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
        )
        
        response = client.translate_text(
            Text=text[:4500],
            SourceLanguageCode="en",
            TargetLanguageCode="ko"
        )
        
        translated = response.get("TranslatedText", "")
        if translated:
            logger.info(f"AWS: Success, {len(translated)} chars")
            return translated
            
    except ImportError:
        logger.warning("AWS: boto3 not installed")
    except Exception as e:
        logger.warning(f"AWS error: {e}")
    
    return ""

def _try_openai(prompt: str, topic: str = "", depth_info: dict = None) -> str:
    """OpenAI 번역 - 창의적 확장 가능"""
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        logger.debug("OpenAI: No API key")
        return ""
    
    try:
        import openai
        client = openai.OpenAI(api_key=api_key)
        
        # 전문 콘텐츠는 더 긴 응답
        topic_lower = topic.lower() if topic else ""
        
        if depth_info and depth_info.get("requires_deep_review"):
            max_tokens = 4000
            temperature = 0.8
        elif "music" in topic_lower or "movie" in topic_lower:
            max_tokens = 3000
            temperature = 0.8
        else:
            max_tokens = 2000
            temperature = 0.7
        
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system", 
                    "content": "당신은 전문 번역가이자 콘텐츠 전문가입니다. 원문을 번역하되, 요청에 따라 전문적 분석과 감정을 추가하여 확장합니다. 한국어로만 답변합니다."
                },
                {"role": "user", "content": prompt}
            ],
            temperature=temperature,
            max_tokens=max_tokens,
        )
        
        result = response.choices[0].message.content.strip()
        return result
            
    except Exception as e:
        logger.warning(f"OpenAI error: {e}")
    
    return ""


def translate_title(title: str) -> str:
    """제목 번역 - 간단하게"""
    if not title or len(title.strip()) < 3:
        return title
    
    # 이미 한글이면 그대로
    if re.search(r'[가-힣]', title):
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
                {"role": "system", "content": "영문 제목을 자연스러운 한글로 번역해주세요. 간결하게, 제목만 답변."},
                {"role": "user", "content": title}
            ],
            temperature=0.3,
            max_tokens=100,
        )
        
        result = response.choices[0].message.content.strip()
        if result and re.search(r'[가-힣]', result):
            _used_engines.append("OpenAI GPT")
            return result
            
    except Exception as e:
        logger.warning(f"Title translation failed: {e}")
    
    return title
