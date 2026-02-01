"""Translation service with multiple providers"""
import os
import re
import logging
import random
import requests  # ← 이거 추가!


logger = logging.getLogger(__name__)

_style_prompt = ""
_style_loaded = False


def _load_style():
    """블로그 스타일 로드"""
    global _style_prompt, _style_loaded
    
    if _style_loaded:
        return
    
    _style_loaded = True
    
    style_file = os.getenv("BLOG_STYLE_FILE", "config/blog_style.txt")
    
    if os.path.exists(style_file):
        try:
            with open(style_file, "r", encoding="utf-8") as f:
                _style_prompt = f.read().strip()
            logger.info(f"Loaded blog style from {style_file}")
        except Exception as e:
            logger.warning(f"Failed to load style file: {e}")


# ===== 번역 프로바이더들 =====

def _translate_deepl(text: str, target_lang: str = "KO") -> str:
    """DeepL 번역"""
    api_key = os.getenv("DEEPL_API_KEY", "").strip()
    if not api_key:
        return ""
    
    try:
        import requests
        
        # Free API vs Pro API
        if api_key.endswith(":fx"):
            url = "https://api-free.deepl.com/v2/translate"
        else:
            url = "https://api.deepl.com/v2/translate"
        
        resp = requests.post(
            url,
            data={
                "auth_key": api_key,
                "text": text,
                "target_lang": target_lang,
            },
            timeout=30
        )
        
        if resp.status_code == 200:
            result = resp.json()
            translated = result.get("translations", [{}])[0].get("text", "")
            if translated:
                logger.info("DeepL translation success")
                return translated
        else:
            logger.warning(f"DeepL failed: {resp.status_code}")
            
    except Exception as e:
        logger.warning(f"DeepL error: {e}")
    
    return ""


def _translate_papago(text: str) -> str:
    """네이버 파파고 번역"""
    client_id = os.getenv("PAPAGO_CLIENT_ID", "").strip()
    client_secret = os.getenv("PAPAGO_CLIENT_SECRET", "").strip()
    
    if not client_id or not client_secret:
        return ""
    
    try:
        import requests
        
        resp = requests.post(
            "https://openapi.naver.com/v1/papago/n2mt",
            headers={
                "X-Naver-Client-Id": client_id,
                "X-Naver-Client-Secret": client_secret,
                "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"
            },
            data={
                "source": "en",
                "target": "ko",
                "text": text
            },
            timeout=30
        )
        
        if resp.status_code == 200:
            result = resp.json()
            translated = result.get("message", {}).get("result", {}).get("translatedText", "")
            if translated:
                logger.info("Papago translation success")
                return translated
        else:
            logger.warning(f"Papago failed: {resp.status_code}")
            
    except Exception as e:
        logger.warning(f"Papago error: {e}")
    
    return ""


def _translate_aws(text: str) -> str:
    """AWS Translate 번역"""
    access_key = os.getenv("AWS_TRANSLATE_ACCESS_KEY_ID", "").strip()
    secret_key = os.getenv("AWS_TRANSLATE_SECRET_ACCESS_KEY", "").strip()
    region = os.getenv("AWS_TRANSLATE_REGION", "us-east-1").strip()
    
    if not access_key or not secret_key:
        return ""
    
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
            logger.info("AWS Translate success")
            return translated
            
    except Exception as e:
        logger.warning(f"AWS Translate error: {e}")
    
    return ""


def _translate_azure(text: str) -> str:
    """Azure Translator 번역"""
    api_key = os.getenv("AZURE_TRANSLATOR_KEY", "").strip()
    region = os.getenv("AZURE_TRANSLATOR_REGION", "").strip()
    
    if not api_key:
        return ""
    
    try:
        import requests
        import uuid
        
        endpoint = "https://api.cognitive.microsofttranslator.com"
        path = "/translate"
        url = endpoint + path
        
        headers = {
            "Ocp-Apim-Subscription-Key": api_key,
            "Ocp-Apim-Subscription-Region": region,
            "Content-type": "application/json",
            "X-ClientTraceId": str(uuid.uuid4())
        }
        
        params = {
            "api-version": "3.0",
            "from": "en",
            "to": "ko"
        }
        
        body = [{"text": text}]
        
        resp = requests.post(url, params=params, headers=headers, json=body, timeout=30)
        
        if resp.status_code == 200:
            result = resp.json()
            translated = result[0].get("translations", [{}])[0].get("text", "")
            if translated:
                logger.info("Azure Translator success")
                return translated
        else:
            logger.warning(f"Azure failed: {resp.status_code}")
            
    except Exception as e:
        logger.warning(f"Azure error: {e}")
    
    return ""


def _translate_openai(text: str, is_title: bool = False) -> str:
    """OpenAI GPT 번역 (스타일 적용)"""
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        return ""
    
    _load_style()
    
    try:
        import openai
        client = openai.OpenAI(api_key=api_key)
        
        style_instruction = _style_prompt if _style_prompt else ""
        
        if is_title:
            base_instruction = """영화/음악 제목을 광고 카피처럼 만들어.

규칙:
- 영화/아티스트 이름은 한글로 표기
- 호기심 자극하는 짧은 문구 추가
- 15-25자 사이"""
        else:
            base_instruction = """넌 한국 블로거야. 영어를 자연스러운 한국어로 번역해.

번역체 금지:
- ~하는 것입니다, ~라고 할 수 있습니다
- ~에 대해서, ~의 관점에서

자연스러운 표현:
- ~해, ~야, ~거든, ~잖아, ~네
- 진짜, 완전, 좀, 되게

아티스트/영화 이름은 그대로 유지.
문장은 짧게."""
        
        full_instruction = f"{base_instruction}\n\n{style_instruction}" if style_instruction else base_instruction
        
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": full_instruction},
                {"role": "user", "content": f"번역해줘:\n\n{text}"}
            ],
            temperature=0.5 if is_title else 0.4,
            max_tokens=150 if is_title else 2500
        )
        
        result = response.choices[0].message.content.strip()
        
        if is_title:
            result = re.sub(r'^["\']|["\']$', '', result)
            result = re.sub(r'^(제목|번역)[:\s]*', '', result, flags=re.IGNORECASE)
        
        logger.info("OpenAI translation success")
        return result.strip()
        
    except Exception as e:
        logger.warning(f"OpenAI error: {e}")
    
    return ""


def _refine_with_openai(text: str) -> str:
    """번역된 텍스트를 OpenAI로 다듬기"""
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        return text
    
    _load_style()
    
    try:
        import openai
        client = openai.OpenAI(api_key=api_key)
        
        style_instruction = _style_prompt if _style_prompt else ""
        
        instruction = """이 한국어 텍스트를 더 자연스럽게 다듬어줘.

규칙:
- 번역체 표현을 자연스러운 표현으로 바꿔
- ~하는 것입니다 → ~해
- ~라고 할 수 있습니다 → ~야, ~거든
- ~에 대해서 → 그냥 생략하거나 짧게
- 과한 수식어 줄이기 (훌륭한, 놀라운 → 진짜 좋은)
- 문장 짧게 끊기
- 아티스트/영화 이름은 그대로 유지"""
        
        if style_instruction:
            instruction += f"\n\n{style_instruction}"
        
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": instruction},
                {"role": "user", "content": f"다듬어줘:\n\n{text}"}
            ],
            temperature=0.3,
            max_tokens=2500
        )
        
        result = response.choices[0].message.content.strip()
        logger.info("OpenAI refinement success")
        return result
        
    except Exception as e:
        logger.warning(f"OpenAI refinement error: {e}")
    
    return text

# ===== 메인 번역 함수들 =====

# ========================================
# 파일: services/translator.py
# 
# 📍 위치: get_translation_prompt 함수
# 📍 작업: 함수 전체 교체
# ========================================

def get_translation_prompt(text: str, topic: str = "") -> str:
    """주제별 번역 프롬프트 생성 - 부기영화 스타일"""
    
    topic_lower = topic.lower() if topic else ""
    
    # ===== 영화 주제 - 부기영화 웹툰 스타일 =====
    if "movie" in topic_lower or "film" in topic_lower:
        return f"""다음 영문을 한글로 번역하되, '부기영화' 웹툰 스타일의 영화 리뷰/분석으로 재창작해주세요.

**부기영화 스타일 핵심:**
1. 숏 바이 숏 분석 - "이 장면에서 카메라가 왜 이렇게 움직이는지 보셨어요?"
2. 감독의 주제의식 해석 - "감독이 여기서 정말 하고 싶은 말은..."
3. 시각 언어 설명 - "조명 보세요. 왜 얼굴 반만 비추는지 아시겠죠?"
4. 가볍고 무거움의 공존 - 유머러스하지만 핵심은 진지하게
5. 독자와 대화하듯 - "여러분도 이 장면에서 뭔가 느끼셨죠?"

**포함해야 할 전문적 분석:**
- 미장센: 프레임 구성, 인물 배치, 공간 활용
- 촬영: 카메라 움직임의 의미 (팬, 틸트, 트래킹, 핸드헬드 등)
- 조명: 하이키/로우키, 그림자의 의미
- 편집: 컷 리듬, 몽타주, 점프컷 등
- 색감: 컬러 그레이딩의 감정적 효과
- 사운드: 다이제틱/논다이제틱, 침묵의 사용

**톤 예시:**
"자, 이 장면 보세요. 카메라가 슬로우로 주인공 얼굴을 따라가잖아요? 
근데 주목할 건 조명이에요. 얼굴 절반만 비추죠. 
이게 뭘 뜻하냐면... 이 캐릭터가 아직 자기 자신도 모르는 어둠이 있다는 거예요.
감독 완전 계산하고 찍은 거거든요. 소름 돋지 않아요?"

**분량:** 원문의 2-3배로 확장
**피해야 할 것:** 딱딱한 학술적 톤, 감정 없는 나열

영문:
{text}

한글 영화 분석 (부기영화 스타일):"""

    # ===== 음악 주제 - 부기영화 스타일 음악 분석 =====
    elif "music" in topic_lower:
        return f"""다음 영문을 한글로 번역하되, '부기영화' 웹툰처럼 음악을 깊이 있게 분석해주세요.

**분석 스타일 핵심:**
1. 사운드 바이 사운드 - "이 부분에서 베이스가 갑자기 빠지잖아요? 왜 그런지 아세요?"
2. 프로듀서/아티스트의 의도 해석 - "여기서 이렇게 믹싱한 이유가..."
3. 음악적 언어 설명 - "코드 진행 들어보세요. 일부러 불안하게 만든 거예요"
4. 가볍고 무거움의 공존 - 전문적이지만 재미있게
5. 청자와 대화하듯 - "이 부분에서 소름 안 돋으셨어요?"

**포함해야 할 전문적 분석:**
- 프로덕션: 녹음 방식, 악기 선택, 레이어링
- 믹싱: 스테레오 배치, 주파수 밸런스, 공간감
- 마스터링: 다이나믹 레인지, 라우드니스
- 편곡: 악기 편성, 브릿지 구조, 훅의 배치
- 가사: 라임 스킴, 메타포, 스토리텔링
- 보컬: 발성법, 애드리브, 하모니

**톤 예시:**
"자, 2분 30초쯤 들어보세요. 드럼이 갑자기 빠지면서 보컬만 남잖아요?
이게 그냥 편곡 아니에요. 프로듀서가 '여기서 가사 제대로 들어라'고 강제하는 거예요.
그리고 드럼 다시 들어올 때 그 임팩트... 계산된 거거든요.
이런 디테일 알면 음악이 다르게 들려요, 진짜로."

**분량:** 원문의 2-3배로 확장
**피해야 할 것:** 딱딱한 평론가 톤, 감정 없는 기술 나열

영문:
{text}

한글 음악 분석 (부기영화 스타일):"""

    # ===== 일반 주제 =====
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


# 사용된 엔진 기록 (전역)
_used_engines = []

def get_used_engines() -> list:
    """사용된 번역 엔진 목록 반환"""
    return _used_engines.copy()

def safe_translate(text: str, max_length: int = 4000, topic: str = "") -> str:
    """안전한 번역 - 여러 API 순차 시도"""
    global _used_engines
    
    if not text or len(text.strip()) < 10:
        return text
    
    text = text[:max_length]
    
    # 주제별 프롬프트 (OpenAI용)
    prompt = get_translation_prompt(text, topic)
    
    # ===== 1. DeepL 시도 (가장 품질 좋음) =====
    result = _try_deepl(text)
    if result:
        _used_engines.append("DeepL")
        logger.info("DeepL translation success")
        return result
    
    # ===== 2. OpenAI 시도 (창의적 번역) =====
    result = _try_openai(prompt, topic)
    if result:
        _used_engines.append("OpenAI GPT")
        logger.info("OpenAI translation success")
        return result
    
    # ===== 3. Azure 시도 =====
    result = _try_azure(text)
    if result:
        _used_engines.append("Azure Translator")
        logger.info("Azure translation success")
        return result
    
    # ===== 4. AWS 시도 =====
    result = _try_aws(text)
    if result:
        _used_engines.append("AWS Translate")
        logger.info("AWS translation success")
        return result
    
    # ===== 5. 모두 실패 - 원문 반환 =====
    logger.warning("All translation APIs failed, returning original")
    return text


def _try_deepl(text: str) -> str:
    """DeepL 번역 시도"""
    api_key = os.getenv("DEEPL_API_KEY", "")
    if not api_key:
        return ""
    
    try:
        # DeepL Free API
        url = "https://api-free.deepl.com/v2/translate"
        if ":" in api_key:  # Pro API
            url = "https://api.deepl.com/v2/translate"
        
        resp = requests.post(
            url,
            data={
                "auth_key": api_key,
                "text": text,
                "target_lang": "KO",
            },
            timeout=30
        )
        
        if resp.status_code == 200:
            result = resp.json()
            translated = result.get("translations", [{}])[0].get("text", "")
            if translated and re.search(r'[가-힣]', translated):
                return translated
        else:
            logger.warning(f"DeepL failed: {resp.status_code}")
            
    except Exception as e:
        logger.warning(f"DeepL error: {e}")
    
    return ""


def _try_openai(prompt: str, topic: str = "") -> str:
    """OpenAI 번역 시도"""
    api_key = os.getenv("OPENAI_API_KEY", "")
    if not api_key:
        return ""
    
    try:
        import openai
        client = openai.OpenAI(api_key=api_key)
        
        # 음악/영화는 더 긴 응답, 더 창의적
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
                {
                    "role": "system",
                    "content": "당신은 전문 번역가이자 리뷰어입니다. 감정과 뉘앙스를 살려 번역하고, 전문적 지식을 추가합니다."
                },
                {"role": "user", "content": prompt}
            ],
            temperature=temperature,
            max_tokens=max_tokens,
        )
        
        result = response.choices[0].message.content.strip()
        if result and re.search(r'[가-힣]', result):
            return result
            
    except Exception as e:
        logger.warning(f"OpenAI error: {e}")
    
    return ""


def _try_azure(text: str) -> str:
    """Azure Translator 시도"""
    api_key = os.getenv("AZURE_TRANSLATOR_KEY", "")
    region = os.getenv("AZURE_TRANSLATOR_REGION", "koreacentral")
    
    if not api_key:
        return ""
    
    try:
        url = "https://api.cognitive.microsofttranslator.com/translate"
        params = {
            "api-version": "3.0",
            "to": "ko"
        }
        headers = {
            "Ocp-Apim-Subscription-Key": api_key,
            "Ocp-Apim-Subscription-Region": region,
            "Content-Type": "application/json"
        }
        body = [{"text": text}]
        
        resp = requests.post(url, params=params, headers=headers, json=body, timeout=30)
        
        if resp.status_code == 200:
            result = resp.json()
            translated = result[0].get("translations", [{}])[0].get("text", "")
            if translated and re.search(r'[가-힣]', translated):
                return translated
        else:
            logger.warning(f"Azure failed: {resp.status_code}")
            
    except Exception as e:
        logger.warning(f"Azure error: {e}")
    
    return ""


def _try_aws(text: str) -> str:
    """AWS Translate 시도"""
    try:
        import boto3
        
        client = boto3.client(
            'translate',
            region_name=os.getenv("AWS_REGION", "ap-northeast-2"),
            aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID", ""),
            aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY", ""),
        )
        
        # AWS는 5000바이트 제한
        text_chunk = text[:4500]
        
        response = client.translate_text(
            Text=text_chunk,
            SourceLanguageCode="en",
            TargetLanguageCode="ko"
        )
        
        translated = response.get("TranslatedText", "")
        if translated and re.search(r'[가-힣]', translated):
            return translated
            
    except Exception as e:
        logger.warning(f"AWS Translate error: {e}")
    
    return ""

def _refine_with_style(text: str) -> str:
    """번역된 텍스트를 블로그 말투로 다듬기"""
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        return text
    
    _load_style()
    
    try:
        import openai
        client = openai.OpenAI(api_key=api_key)
        
        # 스타일 파일 내용 사용
        style_instruction = _style_prompt if _style_prompt else ""
        
        instruction = f"""이 한국어 텍스트를 더 자연스러운 블로그 말투로 다듬어줘.

핵심 규칙:
1. 번역체 표현 → 자연스러운 표현
   - "~하는 것입니다" → "~해"
   - "~라고 할 수 있습니다" → "~야", "~거든"
   - "~에 대해서" → 생략하거나 짧게
   - "훌륭한/놀라운" → "진짜 좋은", "완전"

2. 말투 예시:
   - "음 나쁘지 않아"
   - "이거 진짜 좋아"
   - "완전 추천해"
   - "근데 중요한 건"
   - "~거든", "~잖아", "~네"

3. 문장 짧게 끊기
4. 아티스트/영화 이름 그대로 유지

{style_instruction}"""
        
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": instruction},
                {"role": "user", "content": f"다듬어줘:\n\n{text}"}
            ],
            temperature=0.4,
            max_tokens=2500
        )
        
        result = response.choices[0].message.content.strip()
        logger.info("Style refinement success")
        return result
        
    except Exception as e:
        logger.warning(f"Style refinement failed: {e}")
    
    return text

def translate_title(title: str) -> str:
    """제목 번역"""
    if not title or len(title.strip()) < 3:
        return title
    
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
        if re.search(r'[가-힣]', result):
            logger.info("OpenAI translation success")
            return result
            
    except Exception as e:
        logger.warning(f"Title translation failed: {e}")
    
    return title


def translate_batch(texts: list, max_length: int = 500) -> list:
    """여러 텍스트 일괄 번역"""
    results = []
    for text in texts:
        translated = safe_translate(text, max_length)
        results.append(translated)
    return results


def get_available_translators() -> list:
    """사용 가능한 번역기 목록"""
    available = []
    
    if os.getenv("DEEPL_API_KEY"):
        available.append("DeepL")
    if os.getenv("PAPAGO_CLIENT_ID") and os.getenv("PAPAGO_CLIENT_SECRET"):
        available.append("Papago")
    if os.getenv("AWS_TRANSLATE_ACCESS_KEY_ID"):
        available.append("AWS Translate")
    if os.getenv("AZURE_TRANSLATOR_KEY"):
        available.append("Azure Translator")
    if os.getenv("OPENAI_API_KEY"):
        available.append("OpenAI GPT")
    
    return available
