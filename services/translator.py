# -*- coding: utf-8 -*-
"""
번역 모듈 - PHASE 2 개선 + 말투 커스텀
- 청크 분할 개선 (문단 단위, 문맥 유지)
- 번역 결과 검증 강화
- OpenAI 프롬프트 고도화 + 네이버 블로그 말투 70~80% 반영
- 순서: DeepL → Papago → Azure → Google Cloud → AWS → MyMemory → Lingva → LibreTranslate → OpenAI
"""
import os
import re
import logging
import requests
import random
import time

logger = logging.getLogger(__name__)

# 사용된 엔진 기록
_used_engines = []


def get_used_engines() -> list:
    """사용된 번역 엔진 목록 반환"""
    return list(set(_used_engines))


def _validate_korean_translation(original: str, translated: str) -> bool:
    """번역 결과 품질 검증"""
    if not translated:
        return False
    
    # 한글이 있는지
    korean_chars = len(re.findall(r'[가-힣]', translated))
    if korean_chars < 5:
        return False
    
    # 원문이 그대로 반환된 건 아닌지
    if translated.strip() == original.strip():
        return False
    
    # 번역 결과가 원문의 20% 미만이면 잘린 것
    if len(translated) < len(original) * 0.2:
        logger.warning(f"Translation too short: {len(translated)}/{len(original)}")
        return False
    
    # "MYMEMORY WARNING" 등 에러 메시지 포함 체크
    error_markers = [
        "MYMEMORY WARNING",
        "PLEASE CONTACT",
        "QUERY LENGTH LIMIT",
        "YOU USED ALL AVAILABLE",
        "QUOTA EXCEEDED",
    ]
    for marker in error_markers:
        if marker in translated.upper():
            logger.warning(f"Translation contains error marker: {marker}")
            return False
    
    return True


def _smart_split_text(text: str, max_chunk_size: int = 450) -> list:
    """텍스트를 문단/문장 단위로 지능적으로 분할 (문맥 유지)"""
    if len(text) <= max_chunk_size:
        return [text]
    
    chunks = []
    
    # 1차: 문단 단위로 분리 (\n\n)
    paragraphs = text.split("\n\n")
    current_chunk = ""
    
    for para in paragraphs:
        para = para.strip()
        if not para:
            continue
        
        # 현재 청크에 추가해도 제한 이내면 합치기
        if len(current_chunk) + len(para) + 2 <= max_chunk_size:
            current_chunk += ("\n\n" if current_chunk else "") + para
        else:
            # 현재 청크 저장
            if current_chunk:
                chunks.append(current_chunk.strip())
            
            # 문단 자체가 제한 초과면 문장 단위로 분리
            if len(para) > max_chunk_size:
                sentences = re.split(r'(?<=[.!?])\s+', para)
                current_chunk = ""
                for sent in sentences:
                    if len(current_chunk) + len(sent) + 1 <= max_chunk_size:
                        current_chunk += (" " if current_chunk else "") + sent
                    else:
                        if current_chunk:
                            chunks.append(current_chunk.strip())
                        current_chunk = sent
            else:
                current_chunk = para
    
    if current_chunk.strip():
        chunks.append(current_chunk.strip())
    
    # 빈 청크 제거, 너무 짧은 청크는 이전 청크에 합치기
    merged = []
    for chunk in chunks:
        if not chunk.strip():
            continue
        if merged and len(chunk) < 50 and len(merged[-1]) + len(chunk) < max_chunk_size:
            merged[-1] += " " + chunk
        else:
            merged.append(chunk)
    
    return merged if merged else [text[:max_chunk_size]]


def safe_translate(text: str, max_length: int = 5000, topic: str = "", depth_info: dict = None) -> str:
    """안전한 번역 - 청크 분할 + 다중 API + 결과 검증"""
    global _used_engines
    
    if not text or len(text.strip()) < 10:
        return text
    
    text = text[:max_length]
    logger.info(f"🌐 Starting translation: {len(text)} chars, topic={topic}")
    
    # 번역기 목록 (API 키가 있는 것만 필터링하여 우선 시도)
    translators = _get_ordered_translators()
    
    # 텍스트가 짧으면 한 번에 번역
    if len(text) <= 500:
        result = _translate_with_fallback(text, translators, topic, depth_info)
        if _validate_korean_translation(text, result):
            return result
        # 실패하면 OpenAI로
        return _translate_with_openai_full(text, topic, depth_info)
    
    # 텍스트가 길면 청크 분할하여 번역
    chunks = _smart_split_text(text, max_chunk_size=450)
    logger.info(f"Split into {len(chunks)} chunks")
    
    translated_chunks = []
    failed_chunks = []
    
    for i, chunk in enumerate(chunks):
        logger.info(f"Translating chunk {i+1}/{len(chunks)}: {len(chunk)} chars")
        
        result = _translate_with_fallback(chunk, translators, topic, depth_info)
        
        if _validate_korean_translation(chunk, result):
            translated_chunks.append(result)
        else:
            logger.warning(f"Chunk {i+1} translation failed, will retry with OpenAI")
            failed_chunks.append((i, chunk))
            translated_chunks.append(None)  # placeholder
    
    # 실패한 청크는 OpenAI로 재시도
    if failed_chunks:
        for idx, chunk in failed_chunks:
            result = _translate_with_openai_full(chunk, topic, depth_info)
            if _validate_korean_translation(chunk, result):
                translated_chunks[idx] = result
            else:
                # 최종 실패: 기본 메시지
                topic_ko = _get_topic_korean(topic)
                translated_chunks[idx] = f"이 부분은 {topic_ko} 관련 내용을 다루고 있습니다."
    
    # 합치기
    final = "\n\n".join([c for c in translated_chunks if c])
    
    # 최종 검증
    korean_ratio = len(re.findall(r'[가-힣]', final)) / max(len(final), 1)
    logger.info(f"Translation complete: {len(final)} chars, Korean ratio: {korean_ratio:.1%}")
    
    if korean_ratio < 0.1:
        logger.warning("Final translation has too little Korean, using OpenAI for full text")
        return _translate_with_openai_full(text[:4000], topic, depth_info)
    
    return final


def _get_ordered_translators() -> list:
    """API 키가 있는 번역기를 우선 정렬"""
    available = []
    fallback = []
    
    if os.getenv("DEEPL_API_KEY", "").strip():
        available.append(("DeepL", _try_deepl))
    
    if os.getenv("PAPAGO_CLIENT_ID", "").strip() and os.getenv("PAPAGO_CLIENT_SECRET", "").strip():
        available.append(("Papago", _try_papago))
    
    if os.getenv("AZURE_TRANSLATOR_KEY", "").strip():
        available.append(("Azure", _try_azure))
    
    if os.getenv("GOOGLE_TRANSLATE_API_KEY", "").strip() or os.getenv("GCP_CREDENTIALS_JSON_B64", "").strip():
        available.append(("Google Cloud", _try_google_cloud))
    
    aws_access = os.getenv("AWS_TRANSLATE_ACCESS_KEY_ID", "").strip() or os.getenv("AWS_ACCESS_KEY_ID", "").strip()
    aws_secret = os.getenv("AWS_TRANSLATE_SECRET_ACCESS_KEY", "").strip() or os.getenv("AWS_SECRET_ACCESS_KEY", "").strip()
    if aws_access and aws_secret:
        available.append(("AWS", _try_aws))
    
    # 무료 API는 항상 폴백으로
    fallback.append(("MyMemory", _try_mymemory))
    fallback.append(("Lingva", _try_lingva))
    fallback.append(("LibreTranslate", _try_libretranslate))
    
    return available + fallback


def _translate_with_fallback(text: str, translators: list, topic: str = "", depth_info: dict = None) -> str:
    """번역기 순차 시도"""
    global _used_engines
    
    for name, func in translators:
        try:
            result = func(text)
            if _validate_korean_translation(text, result):
                if name not in _used_engines:
                    _used_engines.append(name)
                logger.info(f"✅ {name} success: {len(result)} chars")
                return result
            else:
                logger.debug(f"❌ {name}: invalid result")
        except Exception as e:
            logger.debug(f"❌ {name} error: {e}")
    
    return ""


def _translate_with_openai_full(text: str, topic: str = "", depth_info: dict = None) -> str:
    """OpenAI로 전체 번역 (최종 폴백) - 네이버 블로그 말투 반영"""
    global _used_engines
    
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        return ""
    
    try:
        import openai
        client = openai.OpenAI(api_key=api_key)
        
        topic_ko = _get_topic_korean(topic)
        topic_name = topic.replace("-", " ").title() if topic else ""
        
        # 주제별 번역 스타일 지정
        style_guide = _get_translation_style(topic)
        
        system_prompt = f"""당신은 전문 한영 번역가이자 블로그 에디터입니다. 다음 규칙을 반드시 지켜주세요:

1. 영문을 자연스러운 한국어로 완전히 번역하세요. 절대 중간에 끊지 마세요. 원문 끝까지 빠짐없이.
2. 원문의 모든 내용을 빠짐없이 번역하세요. 요약하지 마세요.
3. 고유명사(브랜드명, 인명, 지명)는 원문 그대로 유지하거나 한글(영문) 형식으로 표기하세요.
4. 번역 외 설명, 주석, 메타 코멘트는 절대 추가하지 마세요.
5. {style_guide}
6. 마크다운 형식(#, ##, **, - 등)은 그대로 유지하세요.
7. 말투 가이드: 전체 톤의 70~80%는 친근하고 편안한 블로그 말투(~거든요, ~인데요, ~더라고요, ~같아요, ~해보세요, ~입니다 혼용), 나머지 20~30%는 전문적이고 객관적인 매거진 톤. 딱딱하지 않되 신뢰감 있게. 후쯔파스럽고 생생한 현장감을 살려주세요.
8. 절대 번역을 중간에 끊거나 "..."으로 생략하지 마세요."""

        user_prompt = f"""다음 영문을 한국어로 번역해주세요. 끝까지 완전히 번역하세요.
주제: {topic_name} ({topic_ko})

---
{text[:4500]}
---

한국어 번역:"""

        # 토큰 설정 - 넉넉하게
        if depth_info and depth_info.get("requires_deep_review"):
            max_tokens = 4096
            temperature = 0.6
        else:
            max_tokens = min(4096, max(len(text) * 2, 1500))
            temperature = 0.55
        
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=temperature,
            max_tokens=max_tokens,
        )
        
        result = response.choices[0].message.content.strip()
        
        # 번역 결과에서 불필요한 프리앰블 제거
        result = _clean_translation_result(result)
        
        if _validate_korean_translation(text, result):
            if "OpenAI GPT" not in _used_engines:
                _used_engines.append("OpenAI GPT")
            logger.info(f"✅ OpenAI translation: {len(result)} chars")
            return result
        
    except Exception as e:
        logger.error(f"OpenAI translation error: {e}")
    
    return ""


def _get_translation_style(topic: str) -> str:
    """주제별 번역 스타일 가이드 - 전문적/리뷰형 구분"""
    topic_lower = topic.lower() if topic else ""
    
    # 전문적 주제 (전문성 80~90%)
    professional_styles = {
        "economy": "경제 뉴스 톤으로 번역하세요. 금융 용어를 정확하게 사용하고, 수치는 그대로 유지하세요. 전문성 90%.",
        "blockchain": "테크/금융 톤으로 번역하세요. 블록체인, 암호화폐 전문 용어를 정확하게 사용하세요. 전문성 85%.",
        "it-tech": "IT 전문 매체 톤으로 번역하세요. 기술 용어는 한글(영문) 형식으로 표기하세요. 전문성 85%.",
        "international-affairs": "국제 뉴스 톤으로 번역하세요. 외교, 정치 용어를 정확하게 사용하세요. 전문성 90%.",
        "world-news": "세계 뉴스 톤으로 번역하세요. 국제 이슈를 객관적이고 명확하게 전달하세요. 전문성 85%.",
        "science": "과학 매거진 톤으로 번역하세요. 연구 결과, 학술 용어를 정확하게 전달하되 일반 독자도 이해할 수 있게. 전문성 85%.",
        "politics": "정치 뉴스 톤으로 번역하세요. 정책, 입법, 선거 용어를 정확하게 사용하세요. 전문성 85%.",
        "business": "비즈니스 매거진 톤으로 번역하세요. 경영, 전략, 스타트업 용어를 전문적으로. 전문성 80%.",
        "education": "교육 전문지 톤으로 번역하세요. 교육 정책, 학습법을 명확하고 신뢰감 있게. 전문성 80%.",
        "health": "건강/의학 정�� 톤으로 번역하세요. 정확하고 신뢰할 수 있는 표현을 사용하세요. 전문성 85%.",
        "environment": "환경/기후 전문지 톤으로 번역하세요. 지속가능성, 탄소, 에너지 용어를 정확하게. 전문성 80%.",
    }
    
    # 리뷰형 주제 (전문성 60~70%, 감성적+생생함 30~40%)
    review_styles = {
        "movie": "영화 리뷰 톤으로 번역하세요. 미장센, 연출, 연기 등 전문 용어를 자연스럽게 사용하되, 실제로 영화를 본 것처럼 생생하게. 전문성 70%, 감성 30%.",
        "music": "음악 리뷰 톤으로 번역하세요. 사운드, 프로덕션, 가사 분석 등 전문적이면서 감성적으로 표현하세요. 전문성 65%, 감성 35%.",
        "fashion": "패션 매거진 톤으로 번역하세요. 스타일, 트렌드, 소재 관련 전문 용어를 사용하되 트렌디하고 생생하게. 전문성 65%, 감성 35%.",
        "book": "서평/북리뷰 톤으로 번역하세요. 문학적 표현과 저자의 의도를 정확히 전달하세요. 전문성 70%, 감성 30%.",
        "travel": "여행 매거진 톤으로 번역하세요. 생생하고 현장감 있게, 실용적 정보를 강조하세요. 전문성 60%, 생생함 40%.",
        "food": "푸드 매거진 톤으로 번역하세요. 맛, 식감, 조리법을 생생하게 표현하세요. 전문성 60%, 생생함 40%.",
        "coffee": "카페/커피 전문 매거진 톤으로 번역하세요. 원두, 추출, 로스팅 등 전문 용어를 사용하되 카페 탐방 느낌으로 생생하게. 전문성 65%, 감성 35%.",
        "k-cafe": "카페 리뷰 톤으로 번역하세요. 분위기, 인테리어, 메뉴를 생생하고 감각적으���. 전문성 60%, 감성 40%.",
        "k-beauty": "뷰티 매거진 톤으로 번역하세요. 성분, 텍스처, 효과를 전문적이면서도 친근하게. 전문성 65%, 감성 35%.",
        "gaming": "게임 매체 톤으로 번역하세요. 게임 용어를 자연스럽게 사용하고 흥미진진하게. 전문성 65%, 재미 35%.",
        "self-improvement": "자기계발 매거진 톤으로 번역하세요. 동기부여와 실용적 조언을 균형 있게. 친근하되 깊이감 있게. 전문성 65%, 동기부여 35%.",
        "photo": "사진/카메라 매거진 톤으로 번역하세요. 렌즈, 조리개, 구도 등 전문 용어와 작품 감상을 균형 있게. 전문성 70%, 감성 30%.",
        "living": "리빙/인테리어 매거진 톤으로 번역하세요. 공간, 소재, 디자인을 감각적이고 실용적으로. 전문성 60%, 감성 40%.",
        "interior": "인테리어 전문지 톤으로 번역하세요. 공간 디자인, 소재, 트렌드를 전문적이면서 감각적으로. 전문성 65%, 감성 35%.",
        "automotive": "자동차 매거진 톤으로 번역하세요. 성능, 디자인, 주행감을 생생하고 전문적으로. 전문성 70%, 생생함 30%.",
        "sports": "스포츠 매거진 톤으로 번역하세요. 경기, 선수, 전술을 흥미진진하고 역동적으로. 전문성 65%, 생동감 35%.",
        "art": "아트/문화 매거진 톤으로 번역하세요. 작품 분석, 미학을 전문적이면서 감성적으로. 전문성 70%, 감성 30%.",
        "fitness": "피트니스 매거진 톤으로 번역하세요. 운동법, 루틴을 전문적이면서 동기부여 되게. 전문성 65%, 동기부여 35%.",
        "pets": "반려동물 매거진 톤으로 번역하세요. 건강, 케어를 전문적이면서 따뜻하게. 전문성 60%, 따뜻함 40%.",
        "parenting": "육아 매거진 톤으로 ���역하세요. 발달, 교육을 전문적이면서 공감하는 톤으로. 전문성 60%, 공감 40%.",
    }
    
    for key, style in professional_styles.items():
        if key in topic_lower:
            return style
    
    for key, style in review_styles.items():
        if key in topic_lower:
            return style
    
    return "뉴스/매거진 톤으로 자연스럽게 번역하세요. 친근하되 신뢰감 있게."


def _clean_translation_result(text: str) -> str:
    """번역 결과에서 불필요한 프리앰블/후미 제거"""
    if not text:
        return ""
    
    # "한국어 번역:" 같은 헤더 제거
    prefixes_to_remove = [
        "한국어 번역:", "한국어 번역", "번역:", "번역 결과:",
        "다음은 번역입니다:", "아래는 번역입니다:",
        "Korean translation:", "Translation:",
    ]
    
    for prefix in prefixes_to_remove:
        if text.startswith(prefix):
            text = text[len(prefix):].strip()
    
    # "---" 구분선 이후가 번역인 경우
    if text.startswith("---"):
        text = text[3:].strip()
    
    return text.strip()


def _get_topic_korean(topic: str) -> str:
    """주제 한글명"""
    topic_korean = {
        "k-beauty": "K뷰티", "k-cafe": "K카페", "fashion": "패션",
        "book": "도서", "music": "음악", "movie": "영화",
        "blockchain": "블록체인", "economy": "경제", "it-tech": "IT/테크",
        "international-affairs": "국제정세", "coffee": "커피",
        "photo": "사진", "travel": "여행", "living": "리빙",
        "health": "건강", "self-improvement": "자기계발",
        "food": "음식", "gaming": "게임", "sports": "스포츠",
        "science": "과학", "art": "예술", "education": "교육",
        "interior": "인테리어", "automotive": "자동차",
        "environment": "환경", "politics": "정치", "business": "비즈니스",
        "pets": "반려동물", "parenting": "육아", "fitness": "피트니스",
        "world-news": "세계뉴스",
    }
    key = topic.lower().replace(" ", "-") if topic else ""
    return topic_korean.get(key, topic.replace("-", " ").title() if topic else "")


# ===== 개별 번역 엔진 =====

def _try_deepl(text: str) -> str:
    """DeepL 번역"""
    api_key = os.getenv("DEEPL_API_KEY", "").strip()
    if not api_key:
        return ""
    
    try:
        if ":fx" in api_key:
            url = "https://api-free.deepl.com/v2/translate"
        else:
            url = "https://api.deepl.com/v2/translate"
        
        headers = {
            "Authorization": f"DeepL-Auth-Key {api_key}",
            "Content-Type": "application/json",
        }
        
        payload = {
            "text": [text[:5000]],
            "target_lang": "KO",
        }
        
        resp = requests.post(url, headers=headers, json=payload, timeout=30)
        
        if resp.status_code == 200:
            data = resp.json()
            return data.get("translations", [{}])[0].get("text", "")
        else:
            logger.debug(f"DeepL: {resp.status_code}")
            
    except Exception as e:
        logger.debug(f"DeepL error: {e}")
    
    return ""


def _try_papago(text: str) -> str:
    """Papago 번역"""
    client_id = os.getenv("PAPAGO_CLIENT_ID", "").strip()
    client_secret = os.getenv("PAPAGO_CLIENT_SECRET", "").strip()
    
    if not client_id or not client_secret:
        return ""
    
    try:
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
        
        if resp.status_code == 200:
            result = resp.json()
            translated = result.get("message", {}).get("result", {}).get("translatedText", "")
            if translated:
                return translated
            return result.get("translatedText", "")
        else:
            logger.debug(f"Papago: {resp.status_code}")
            
    except Exception as e:
        logger.debug(f"Papago error: {e}")
    
    return ""


def _try_azure(text: str) -> str:
    """Azure Translator"""
    api_key = os.getenv("AZURE_TRANSLATOR_KEY", "").strip()
    region = os.getenv("AZURE_TRANSLATOR_REGION", "koreacentral").strip()
    
    if not api_key:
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
            return data[0].get("translations", [{}])[0].get("text", "")
        else:
            logger.debug(f"Azure: {resp.status_code}")
            
    except Exception as e:
        logger.debug(f"Azure error: {e}")
    
    return ""


def _try_google_cloud(text: str) -> str:
    """Google Cloud Translation"""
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
            
            if resp.status_code == 200:
                data = resp.json()
                translated = data.get("data", {}).get("translations", [{}])[0].get("translatedText", "")
                if translated:
                    import html as html_module
                    return html_module.unescape(translated)
            else:
                logger.debug(f"Google Cloud: {resp.status_code}")
                
        except Exception as e:
            logger.debug(f"Google Cloud error: {e}")
    
    # 서비스 계정 방식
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
                import html as html_module
                return html_module.unescape(translated)
                
        except ImportError:
            logger.debug("Google Cloud: google-cloud-translate not installed")
        except Exception as e:
            logger.debug(f"Google Cloud (SA) error: {e}")
    
    return ""


def _try_aws(text: str) -> str:
    """AWS Translate"""
    access_key = os.getenv("AWS_TRANSLATE_ACCESS_KEY_ID", "").strip() or os.getenv("AWS_ACCESS_KEY_ID", "").strip()
    secret_key = os.getenv("AWS_TRANSLATE_SECRET_ACCESS_KEY", "").strip() or os.getenv("AWS_SECRET_ACCESS_KEY", "").strip()
    region = os.getenv("AWS_TRANSLATE_REGION", "").strip() or os.getenv("REGION", "").strip() or "ap-northeast-2"
    
    if not access_key or not secret_key:
        return ""
    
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
        
        return response.get("TranslatedText", "")
            
    except ImportError:
        logger.debug("AWS: boto3 not installed")
    except Exception as e:
        logger.debug(f"AWS error: {e}")
    
    return ""


def _try_mymemory(text: str) -> str:
    """MyMemory 번역 - 청크 분할 개선"""
    try:
        # MyMemory는 500자 제한이 엄격하므로 더 작게 분할
        chunks = _smart_split_text(text, max_chunk_size=400)
        translated_parts = []
        
        for i, chunk in enumerate(chunks[:8]):  # 최대 8청크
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
                    
                    # 에러 메시지 체크
                    if part and "MYMEMORY WARNING" not in part.upper():
                        translated_parts.append(part)
                    else:
                        logger.debug(f"MyMemory chunk {i+1}: error in response")
                        break
                elif status == 429:
                    logger.debug("MyMemory: Rate limited")
                    break
                else:
                    logger.debug(f"MyMemory: Status {status}")
                    break
            else:
                break
            
            # Rate limit 방지
            if i < len(chunks) - 1:
                time.sleep(0.5)
        
        if translated_parts:
            return " ".join(translated_parts)
            
    except Exception as e:
        logger.debug(f"MyMemory error: {e}")
    
    return ""


def _try_lingva(text: str) -> str:
    """Lingva Translate"""
    instances = [
        "https://lingva.ml",
        "https://translate.plausibility.cloud",
        "https://lingva.pussthecat.org",
    ]
    
    for instance in instances:
        try:
            chunk = text[:1000]
            url = f"{instance}/api/v1/en/ko/{requests.utils.quote(chunk)}"
            
            resp = requests.get(url, timeout=15)
            
            if resp.status_code == 200:
                data = resp.json()
                translated = data.get("translation", "")
                if translated:
                    return translated
                
        except Exception as e:
            logger.debug(f"Lingva ({instance}) error: {e}")
            continue
    
    return ""


def _try_libretranslate(text: str) -> str:
    """LibreTranslate"""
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
                    return translated
                
        except Exception as e:
            logger.debug(f"LibreTranslate ({instance}) error: {e}")
            continue
    
    return ""


# ===== 하위 호환성 함수들 =====

def translate_title(title: str) -> str:
    """제목 번역"""
    if not title or len(title.strip()) < 3:
        return title
    
    if re.search(r'[가-힣]', title):
        return title
    
    # 잘린 제목 정리
    if title.endswith(("...", "…", "-", "—", ":")):
        title = title.rstrip(".-:—…").strip()
    
    # 유료 API 우선
    translators = _get_ordered_translators()
    
    for name, func in translators[:3]:  # 상위 3개만 시도
        try:
            result = func(title)
            if result and re.search(r'[가-힣]', result):
                if name not in _used_engines:
                    _used_engines.append(name)
                return result
        except:
            continue
    
    # OpenAI 폴백
    api_key = os.getenv("OPENAI_API_KEY", "")
    if api_key:
        try:
            import openai
            client = openai.OpenAI(api_key=api_key)
            
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": "영문 제목을 자연스러운 한글로 번역하세요. 제목만 출력하세요. 설명하지 마세요."},
                    {"role": "user", "content": title}
                ],
                temperature=0.3,
                max_tokens=100,
            )
            
            result = response.choices[0].message.content.strip()
            if result and re.search(r'[가-힣]', result):
                if "OpenAI GPT" not in _used_engines:
                    _used_engines.append("OpenAI GPT")
                return result
                
        except Exception as e:
            logger.debug(f"Title translation failed: {e}")
    
    return title


def get_translation_prompt(text: str, topic: str = "", depth_info: dict = None) -> str:
    """번역 프롬프트 생성 (하위 호환성)"""
    return f"다음 영문을 한국어로 번역해주세요:\n\n{text}"


def get_available_translators() -> list:
    """사용 가능한 번역기 목록"""
    available = []
    
    if os.getenv("DEEPL_API_KEY", "").strip():
        available.append("DeepL")
    if os.getenv("PAPAGO_CLIENT_ID", "").strip():
        available.append("Papago")
    if os.getenv("AZURE_TRANSLATOR_KEY", "").strip():
        available.append("Azure Translator")
    if os.getenv("GOOGLE_TRANSLATE_API_KEY", "").strip() or os.getenv("GCP_CREDENTIALS_JSON_B64", "").strip():
        available.append("Google Cloud")
    
    aws_access = os.getenv("AWS_TRANSLATE_ACCESS_KEY_ID", "").strip() or os.getenv("AWS_ACCESS_KEY_ID", "").strip()
    aws_secret = os.getenv("AWS_TRANSLATE_SECRET_ACCESS_KEY", "").strip() or os.getenv("AWS_SECRET_ACCESS_KEY", "").strip()
    if aws_access and aws_secret:
        available.append("AWS Translate")
    
    available.extend(["MyMemory", "Lingva", "LibreTranslate"])
    
    if os.getenv("OPENAI_API_KEY", "").strip():
        available.append("OpenAI GPT")
    
    return available
