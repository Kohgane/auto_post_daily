"""Translation service with multiple providers"""
import os
import re
import logging
import random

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
# 위치: services/translator.py
# 찾기: safe_translate 함수 또는 번역 프롬프트 부분
# 작업: 주제별 톤 조절 + 양 확장
# ========================================

def get_translation_prompt(text: str, topic: str = "") -> str:
    """주제별 번역 프롬프트 생성"""
    
    topic_lower = topic.lower() if topic else ""
    
    # 음악/영화는 감정적 + 전문적
    if "music" in topic_lower or "movie" in topic_lower or "film" in topic_lower:
        return f"""다음 영문을 한글로 번역해주세요.

**번역 스타일:**
- 개인적이고 감정적인 톤 (마치 친구에게 추천하듯)
- "이거 진짜 미쳤어", "소름 돋았어", "심장이 멎는 줄" 같은 생생한 표현 OK
- 하지만 과장은 하지 말고 진정성 있게
- 전문적 용어 포함 (음향, 프로덕션, 미장센, 촬영, 편집 등)
- 뒷이야기, 제작 비화, 아티스트 일화 언급
- 왜 이게 특별한지 감정과 논리 모두 설명

**분량:**
- 원문의 2배 이상으로 확장
- 추가 정보, 맥락, 개인적 감상 포함
- 단순 번역이 아닌 해설/리뷰 느낌

**피해야 할 것:**
- 딱딱한 기사체
- 감정 없는 나열
- "~했다", "~이다" 반복

**예시 톤:**
"이 곡을 처음 들었을 때, 솔직히 멍해졌다. 인트로부터 심장을 움켜쥐는 그 느낌... 이게 음악이 가진 힘이구나 싶었다."

영문:
{text}

한글 번역 (확장):"""

    # 일반 주제
    else:
        return f"""다음 영문을 자연스러운 한글로 번역해주세요.
친근하지만 전문적인 톤으로, 블로그 글처럼 작성해주세요.
원문 분량의 1.5배 이상으로 확장하고, 맥락과 설명을 추가해주세요.

영문:
{text}

한글 번역:"""


def safe_translate(text: str, max_length: int = 3000, topic: str = "") -> str:
    """안전한 번역 - 주제별 톤 적용"""
    if not text or len(text.strip()) < 10:
        return text
    
    # 텍스트 길이 제한
    text = text[:max_length]
    
    # 주제별 프롬프트
    prompt = get_translation_prompt(text, topic)
    
    # OpenAI로 번역
    try:
        import openai
        client = openai.OpenAI()
        
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "당신은 전문 번역가입니다. 감정과 뉘앙스를 살려 번역합니다."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.7,
            max_tokens=2000,
        )
        
        result = response.choices[0].message.content.strip()
        logger.info("OpenAI translation success")
        return result
        
    except Exception as e:
        logger.warning(f"OpenAI translation failed: {e}")
        return text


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
