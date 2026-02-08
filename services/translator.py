# -*- coding: utf-8 -*-
"""
번역 모듈 - 여러 API 로테이션 + 무료 API 추가
순서: DeepL → Papago → Azure → AWS → MyMemory → Lingva → OpenAI
"""
import os
import re
import logging
import requests
import random

logger = logging.getLogger(__name__)

# 사용된 엔진 기록
_used_engines = []


def translate_title(title: str, translators: list) -> str:
    """제목 번역 - 잘린 제목 방지"""
    
    # 🔥 번역 전에 완전한 문장인지 확인
    # 끝이 이상하게 잘렸으면 정리
    if title.endswith(("...", "…", "-", "—", ":")):
        # 마지막 완전한 단어까지만 사용
        title = title.rstrip(".-:—…").strip()
    
    # 번역 실행
    translated = translate_text(title, translators)
    
    return translated

def get_used_engines() -> list:
    """사용된 번역 엔진 목록 반환"""
    return list(set(_used_engines))


def safe_translate(text: str, max_length: int = 4000, topic: str = "", depth_info: dict = None) -> str:
    """안전한 번역 - 9개 API 순차 시도"""
    global _used_engines
    
    if not text or len(text.strip()) < 10:
        return text
    
    text = text[:max_length]
    logger.info(f"🌐 Starting translation: {len(text)} chars, topic={topic}")
    
    # 9개 번역기 순서
    translators = [
        ("DeepL", _try_deepl),
        ("Papago", _try_papago),
        ("Azure", _try_azure),
        ("Google Cloud", _try_google_cloud),
        ("AWS", _try_aws),
        ("MyMemory", _try_mymemory),
        ("Lingva", _try_lingva),
        ("LibreTranslate", _try_libretranslate),
    ]
    
    for i, (name, func) in enumerate(translators):
        logger.info(f"{i+1}️⃣ Trying {name}...")
        try:
            result = func(text)
            if result and re.search(r'[가-힣]', result):
                _used_engines.append(name)
                logger.info(f"✅ {name} SUCCESS: {len(result)} chars")
                return result
            else:
                logger.warning(f"❌ {name} failed or no Korean text")
        except Exception as e:
            logger.warning(f"❌ {name} error: {e}")
    
    # 마지막: OpenAI
    logger.info("9️⃣ Trying OpenAI (fallback)...")
    try:
        prompt = get_translation_prompt(text, topic, depth_info)
        result = _try_openai(prompt, topic, depth_info)
        if result and re.search(r'[가-힣]', result):
            _used_engines.append("OpenAI GPT")
            logger.info(f"✅ OpenAI SUCCESS: {len(result)} chars")
            return result
    except Exception as e:
        logger.error(f"❌ OpenAI error: {e}")
    
    logger.error("❌❌❌ ALL translation APIs failed!")
    return text


def get_available_translators() -> list:
    """사용 가능한 번역기 목록"""
    available = []
    
    if os.getenv("DEEPL_API_KEY", "").strip():
        available.append("DeepL")
        logger.info("✅ DeepL API key found")
    
    if os.getenv("PAPAGO_CLIENT_ID", "").strip() and os.getenv("PAPAGO_CLIENT_SECRET", "").strip():
        available.append("Papago")
        logger.info("✅ Papago credentials found")
    
    if os.getenv("AZURE_TRANSLATOR_KEY", "").strip():
        available.append("Azure Translator")
        logger.info("✅ Azure Translator key found")
    
    if os.getenv("GOOGLE_TRANSLATE_API_KEY", "").strip() or os.getenv("GCP_CREDENTIALS_JSON_B64", "").strip():
        available.append("Google Cloud")
        logger.info("✅ Google Cloud credentials found")
    
    aws_access = os.getenv("AWS_TRANSLATE_ACCESS_KEY_ID", "").strip() or os.getenv("AWS_ACCESS_KEY_ID", "").strip()
    aws_secret = os.getenv("AWS_TRANSLATE_SECRET_ACCESS_KEY", "").strip() or os.getenv("AWS_SECRET_ACCESS_KEY", "").strip()
    if aws_access and aws_secret:
        available.append("AWS Translate")
        logger.info("✅ AWS Translate credentials found")
    
    # 무료 API는 항상 사용 가능
    available.extend(["MyMemory", "Lingva", "LibreTranslate"])
    
    if os.getenv("OPENAI_API_KEY", "").strip():
        available.append("OpenAI GPT")
        logger.info("✅ OpenAI API key found")
    
    logger.info(f"🌐 Available translators: {available}")
    return available


def _try_deepl(text: str) -> str:
    """DeepL 번역 - 헤더 인증 방식"""
    api_key = os.getenv("DEEPL_API_KEY", "").strip()
    if not api_key:
        logger.debug("DeepL: No API key")
        return ""
    
    try:
        # Free API vs Pro API
        if ":fx" in api_key:
            url = "https://api-free.deepl.com/v2/translate"
        else:
            url = "https://api.deepl.com/v2/translate"
        
        # 헤더 인증 방식으로 변경!
        headers = {
            "Authorization": f"DeepL-Auth-Key {api_key}",
            "Content-Type": "application/json",
        }
        
        payload = {
            "text": [text[:5000]],
            "target_lang": "KO",
        }
        
        resp = requests.post(url, headers=headers, json=payload, timeout=30)
        
        logger.info(f"DeepL: Response status={resp.status_code}")
        
        if resp.status_code == 200:
            data = resp.json()
            translated = data.get("translations", [{}])[0].get("text", "")
            return translated
        else:
            logger.warning(f"DeepL failed: {resp.status_code} - {resp.text[:100]}")
            
    except Exception as e:
        logger.warning(f"DeepL error: {e}")
    
    return ""

def _try_papago(text: str) -> str:
    """Papago 번역 (네이버 클라우드 플랫폼)"""
    client_id = os.getenv("PAPAGO_CLIENT_ID", "").strip()
    client_secret = os.getenv("PAPAGO_CLIENT_SECRET", "").strip()
    
    if not client_id or not client_secret:
        logger.debug("Papago: No credentials")
        return ""
    
    try:
        # 새 API 엔드포인트 (2024년 이후)
        url = "https://naveropenapi.apigw.ntruss.com/nmt/v1/translation"
        
        headers = {
            "X-NCP-APIGW-API-KEY-ID": client_id,
            "X-NCP-APIGW-API-KEY": client_secret,
            "Content-Type": "application/json",
        }
        
        payload = {
            "source": "en",
            "target": "ko",
            "text": text[:5000]
        }
        
        resp = requests.post(url, headers=headers, json=payload, timeout=30)
        
        logger.info(f"Papago: Response status={resp.status_code}")
        
        if resp.status_code == 200:
            result = resp.json()
            translated = result.get("message", {}).get("result", {}).get("translatedText", "")
            if translated:
                return translated
            # 새 API 응답 형식
            translated = result.get("translatedText", "")
            return translated
        else:
            logger.warning(f"Papago failed: {resp.status_code} - {resp.text[:100]}")
            
    except Exception as e:
        logger.warning(f"Papago error: {e}")
    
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
        
        logger.info(f"Azure: Response status={resp.status_code}, region={region}")
        
        if resp.status_code == 200:
            data = resp.json()
            translated = data[0].get("translations", [{}])[0].get("text", "")
            return translated
        else:
            logger.warning(f"Azure failed: {resp.status_code} - {resp.text[:100]}")
            
    except Exception as e:
        logger.warning(f"Azure error: {e}")
    
    return ""


def _try_aws(text: str) -> str:
    """AWS Translate"""
    access_key = os.getenv("AWS_TRANSLATE_ACCESS_KEY_ID", "").strip() or os.getenv("AWS_ACCESS_KEY_ID", "").strip()
    secret_key = os.getenv("AWS_TRANSLATE_SECRET_ACCESS_KEY", "").strip() or os.getenv("AWS_SECRET_ACCESS_KEY", "").strip()
    region = os.getenv("AWS_TRANSLATE_REGION", "").strip() or os.getenv("REGION", "").strip() or "ap-northeast-2"
    
    if not access_key or not secret_key:
        logger.debug("AWS: No credentials")
        return ""
    
    logger.info(f"AWS: Using region={region}")
    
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
        logger.info(f"AWS: Success, {len(translated)} chars")
        return translated
            
    except ImportError:
        logger.warning("AWS: boto3 not installed")
    except Exception as e:
        logger.warning(f"AWS error: {e}")
    
    return ""


def _try_mymemory(text: str) -> str:
    """MyMemory 번역 (무료, 가입 불필요)"""
    try:
        # 텍스트가 너무 길면 나눠서 번역
        chunk_size = 500
        if len(text) <= chunk_size:
            chunks = [text]
        else:
            # 문장 단위로 나누기
            chunks = []
            current = ""
            for sent in text.split(". "):
                if len(current) + len(sent) < chunk_size:
                    current += sent + ". "
                else:
                    if current:
                        chunks.append(current.strip())
                    current = sent + ". "
            if current:
                chunks.append(current.strip())
        
        translated_parts = []
        
        for chunk in chunks[:5]:  # 최대 5청크
            url = "https://api.mymemory.translated.net/get"
            params = {
                "q": chunk,
                "langpair": "en|ko",
            }
            
            resp = requests.get(url, params=params, timeout=15)
            
            if resp.status_code == 200:
                data = resp.json()
                status = data.get("responseStatus", 0)
                if status == 200:
                    part = data.get("responseData", {}).get("translatedText", "")
                    if part:
                        translated_parts.append(part)
                else:
                    logger.warning(f"MyMemory: Status {status}")
                    break
            else:
                logger.warning(f"MyMemory: HTTP {resp.status_code}")
                break
        
        if translated_parts:
            result = " ".join(translated_parts)
            logger.info(f"MyMemory: Success, {len(result)} chars from {len(translated_parts)} chunks")
            return result
            
    except Exception as e:
        logger.warning(f"MyMemory error: {e}")
    
    return ""


def _try_lingva(text: str) -> str:
    """Lingva Translate (무료 오픈소스 프록시)"""
    # 여러 Lingva 인스턴스 시도
    instances = [
        "https://lingva.ml",
        "https://translate.plausibility.cloud",
        "https://lingva.pussthecat.org",
    ]
    
    for instance in instances:
        try:
            # 텍스트가 길면 자르기
            chunk = text[:1000]
            
            url = f"{instance}/api/v1/en/ko/{requests.utils.quote(chunk)}"
            
            resp = requests.get(url, timeout=15)
            
            if resp.status_code == 200:
                data = resp.json()
                translated = data.get("translation", "")
                if translated:
                    logger.info(f"Lingva ({instance}): Success, {len(translated)} chars")
                    return translated
            else:
                logger.debug(f"Lingva ({instance}): HTTP {resp.status_code}")
                
        except Exception as e:
            logger.debug(f"Lingva ({instance}) error: {e}")
            continue
    
    logger.warning("Lingva: All instances failed")
    return ""

def _try_google_cloud(text: str) -> str:
    """Google Cloud Translation (무료 50만자/월)"""
    # 방법 1: API 키 사용
    api_key = os.getenv("GOOGLE_TRANSLATE_API_KEY", "").strip()
    
    if api_key:
        try:
            url = "https://translation.googleapis.com/language/translate/v2"
            params = {
                "key": api_key,
                "q": text[:5000],
                "source": "en",
                "target": "ko",
            }
            
            resp = requests.post(url, data=params, timeout=30)
            
            logger.info(f"Google Cloud: Response status={resp.status_code}")
            
            if resp.status_code == 200:
                data = resp.json()
                translated = data.get("data", {}).get("translations", [{}])[0].get("translatedText", "")
                if translated:
                    return translated
            else:
                logger.warning(f"Google Cloud failed: {resp.status_code} - {resp.text[:100]}")
                
        except Exception as e:
            logger.warning(f"Google Cloud error: {e}")
    
    # 방법 2: 서비스 계정 사용 (GCP_CREDENTIALS_JSON_B64)
    creds_b64 = os.getenv("GCP_CREDENTIALS_JSON_B64", "").strip()
    if creds_b64:
        try:
            import base64
            import json
            from google.cloud import translate_v2 as translate
            from google.oauth2 import service_account
            
            creds_json = base64.b64decode(creds_b64).decode()
            creds_dict = json.loads(creds_json)
            credentials = service_account.Credentials.from_service_account_info(creds_dict)
            
            client = translate.Client(credentials=credentials)
            result = client.translate(text[:5000], target_language="ko", source_language="en")
            
            translated = result.get("translatedText", "")
            if translated:
                logger.info(f"Google Cloud (service account): Success, {len(translated)} chars")
                return translated
                
        except ImportError:
            logger.debug("Google Cloud: google-cloud-translate not installed")
        except Exception as e:
            logger.warning(f"Google Cloud (service account) error: {e}")
    
    return ""


def _try_libretranslate(text: str) -> str:
    """LibreTranslate (오픈소스, 여러 인스턴스)"""
    instances = [
        "https://libretranslate.com",
        "https://translate.argosopentech.com",
        "https://libretranslate.de",
    ]
    
    for instance in instances:
        try:
            url = f"{instance}/translate"
            data = {
                "q": text[:1000],
                "source": "en",
                "target": "ko",
            }
            
            resp = requests.post(url, json=data, timeout=15)
            
            if resp.status_code == 200:
                result = resp.json()
                translated = result.get("translatedText", "")
                if translated:
                    logger.info(f"LibreTranslate ({instance}): Success, {len(translated)} chars")
                    return translated
            else:
                logger.debug(f"LibreTranslate ({instance}): HTTP {resp.status_code}")
                
        except Exception as e:
            logger.debug(f"LibreTranslate ({instance}) error: {e}")
            continue
    
    logger.warning("LibreTranslate: All instances failed")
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
                    "content": "당신은 전문 번역가입니다. 영문을 자연스러운 한국어로 번역합니다. 한국어로만 답변합니다."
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

def translate_content(text: str, target_lang: str = "ko") -> str:
    """콘텐츠 번역 - 길이 검증 포함"""
    if not text:
        return ""
    
    original_len = len(text)
    translated = _do_translate(text, target_lang)  # 기존 번역 로직
    translated_len = len(translated)
    
    # 🔥 번역 결과가 원본의 30% 미만이면 경고
    if translated_len < original_len * 0.8:
        logger.warning(f"Translation too short: {translated_len}/{original_len} ({translated_len/original_len*100:.1f}%)")
        
        # 청크 단위로 재번역 시도
        translated = _translate_in_chunks(text, target_lang, chunk_size=2000)
    
    return translated


def _translate_in_chunks(text: str, target_lang: str, chunk_size: int = 2000) -> str:
    """긴 텍스트를 청크로 나눠서 번역"""
    if len(text) <= chunk_size:
        return _do_translate(text, target_lang)
    
    # 문단 단위로 분리
    paragraphs = text.split("\n\n")
    translated_parts = []
    current_chunk = ""
    
    for para in paragraphs:
        if len(current_chunk) + len(para) < chunk_size:
            current_chunk += para + "\n\n"
        else:
            if current_chunk:
                translated_parts.append(_do_translate(current_chunk, target_lang))
            current_chunk = para + "\n\n"
    
    if current_chunk:
        translated_parts.append(_do_translate(current_chunk, target_lang))
    
    return "\n\n".join(translated_parts)


def get_translation_prompt(text: str, topic: str = "", depth_info: dict = None) -> str:
    """번역 프롬프트 생성"""
    topic_lower = topic.lower() if topic else ""
    
    # 전문 콘텐츠
    if depth_info and depth_info.get("requires_deep_review"):
        return f"""다음 영문을 한글로 번역하되, 전문적 분석을 포함해 확장해주세요.
원문의 2배 이상 분량으로, 전문 용어는 한글(영문) 형태로 표기.

영문:
{text}

한글 전문 분석:"""

    # 음악/영화
    if "music" in topic_lower or "movie" in topic_lower:
        return f"""다음 영문을 한글로 번역해주세요.
전문적이면서 감정적인 표현으로, 원문의 1.5배 이상 분량.

영문:
{text}

한글 번역:"""

    # 기본
    return f"""다음 영문을 자연스러운 한글로 번역해주세요.

영문:
{text}

한글 번역:"""


def translate_title(title: str) -> str:
    """제목 번역"""
    if not title or len(title.strip()) < 3:
        return title
    
    if re.search(r'[가-힣]', title):
        return title
    
    # 간단한 제목은 MyMemory나 Lingva로
    result = _try_mymemory(title)
    if result and re.search(r'[가-힣]', result):
        _used_engines.append("MyMemory")
        return result
    
    result = _try_lingva(title)
    if result and re.search(r'[가-힣]', result):
        _used_engines.append("Lingva")
        return result
    
    # 실패 시 OpenAI
    api_key = os.getenv("OPENAI_API_KEY", "")
    if api_key:
        try:
            import openai
            client = openai.OpenAI(api_key=api_key)
            
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": "영문 제목을 자연스러운 한글로 번역. 간결하게 제목만."},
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
