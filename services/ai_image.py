from typing import Dict, List, Optional

# ========================================
# 위치: services/ai_image.py
# 작업: 파일 전체를 이 코드로 교체
# ========================================

# -*- coding: utf-8 -*-
"""
AI 이미지 생성 모듈 - DALL-E
"""
import logging
import os

import requests

logger = logging.getLogger(__name__)

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")


def _upload_image_bytes_to_wordpress(image_bytes: bytes, filename: str, content_type: str = "image/jpeg") -> Optional[str]:
    """이미지 바이트를 WordPress 미디어 라이브러리에 업로드 → 영구 URL 반환"""
    site_url = os.getenv("WP_SITE_URL", "").strip()
    username = os.getenv("WP_USERNAME", "").strip()
    app_password = os.getenv("WP_APP_PASSWORD", "").strip()

    if not all([site_url, username, app_password, image_bytes]):
        return None

    try:
        media_url = f"{site_url.rstrip('/')}/wp-json/wp/v2/media"
        response = requests.post(
            media_url,
            auth=(username, app_password),
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Content-Type": content_type,
            },
            data=image_bytes,
            timeout=60,
        )
        if response.status_code in (200, 201):
            permanent_url = response.json().get("source_url", "")
            if permanent_url:
                logger.info(f"✅ WP media upload OK: {permanent_url[:60]}")
                return permanent_url
        else:
            logger.warning(f"WP media upload failed: {response.status_code}")
    except Exception as e:
        logger.warning(f"WP media upload exception: {e}")
    return None


def _upload_image_bytes_to_imgur(image_bytes: bytes) -> Optional[str]:
    """이미지 바이트를 Imgur에 익명 업로드 → 영구 URL 반환"""
    # Imgur 익명 업로드용 Client-ID (환경 변수로 재정의 가능)
    client_id = os.getenv("IMGUR_CLIENT_ID", "546c25a59c58ad7")
    try:
        import base64
        b64 = base64.b64encode(image_bytes).decode("utf-8")
        resp = requests.post(
            "https://api.imgur.com/3/image",
            headers={"Authorization": f"Client-ID {client_id}"},
            data={"image": b64, "type": "base64"},
            timeout=30,
        )
        if resp.status_code == 200:
            link = resp.json().get("data", {}).get("link", "")
            if link:
                logger.info(f"✅ Imgur upload OK: {link}")
                return link
        else:
            logger.warning(f"Imgur upload failed: {resp.status_code}")
    except Exception as e:
        logger.warning(f"Imgur upload exception: {e}")
    return None


def persist_image(temp_url: str) -> str:
    """임시 DALL-E URL을 영구 URL로 변환

    1. temp_url에서 이미지 다운로드
    2. WordPress 미디어 라이브러리에 업로드 → 영구 WP URL 반환
    3. WP 실패 시 Imgur 익명 업로드 → Imgur URL 반환
    4. 둘 다 실패 시 원본 temp_url 반환 (최후 수단)
    """
    if not temp_url or not temp_url.startswith("http"):
        return temp_url

    try:
        resp = requests.get(temp_url, timeout=30)
        if resp.status_code != 200:
            logger.warning(
                f"persist_image: download failed ({resp.status_code})")
            return temp_url
        image_bytes = resp.content
        content_type = resp.headers.get(
            "Content-Type", "image/jpeg").split(";")[0].strip()
        ext = "png" if "png" in content_type else "webp" if "webp" in content_type else "jpg"
        from datetime import datetime
        filename = f"dalle_{datetime.now().strftime('%Y%m%d%H%M%S')}.{ext}"
    except Exception as e:
        logger.warning(f"persist_image: download exception: {e}")
        return temp_url

    # 1. WordPress
    wp_url = _upload_image_bytes_to_wordpress(
        image_bytes, filename, content_type)
    if wp_url:
        return wp_url

    # 2. Imgur fallback
    imgur_url = _upload_image_bytes_to_imgur(image_bytes)
    if imgur_url:
        return imgur_url

    # 3. 원본 URL (만료될 수 있음)
    logger.warning(
        "persist_image: both WP and Imgur failed, returning temp URL")
    return temp_url


def generate_dalle_image(prompt: str, size: str = "1024x1024") -> Optional[str]:
    """DALL-E로 단일 이미지 생성 후 영구 URL로 변환"""
    if not OPENAI_API_KEY:
        logger.warning("OPENAI_API_KEY not set")
        return None

    try:
        resp = requests.post(
            "https://api.openai.com/v1/images/generations",
            headers={
                "Authorization": f"Bearer {OPENAI_API_KEY}",
                "Content-Type": "application/json"
            },
            json={
                "model": "dall-e-3",
                "prompt": prompt,
                "n": 1,
                "size": size,
                "quality": "standard",
            },
            timeout=60
        )

        if resp.status_code == 200:
            data = resp.json()
            temp_url = data.get("data", [{}])[0].get("url", "")
            if temp_url:
                logger.info(
                    "DALL-E image generated, persisting to permanent URL...")
                permanent_url = persist_image(temp_url)
                logger.info(f"DALL-E image URL: {permanent_url[:60]}...")
                return permanent_url
        else:
            logger.warning(
                f"DALL-E API error: {resp.status_code} - {resp.text[:200]}")

    except Exception as e:
        logger.warning(f"DALL-E exception: {e}")

    return None


# 이미지 스타일 배열 - 다양한 스타일로 AI 이미지를 생성
_IMAGE_STYLES = [
    "photo-realistic product shot, natural lighting, high detail",
    "flat lay arrangement, overhead view, minimal props, clean background",
    "lifestyle in-use shot, candid real-world setting, warm atmosphere",
    "close-up detail macro, shallow depth of field, textural focus",
    "minimalist editorial, clean white space, professional composition",
    "vibrant pop-art style, bold colors, dynamic composition",
]

# 이미지 크기 배열 - landscape(1792x1024)와 square(1024x1024)를 번갈아 사용 (약 50/50 비율)
_IMAGE_SIZES = ["1792x1024", "1024x1024"] * 3


def generate_topic_images(topic: str, keywords: List[str] = None, count: int = 6, articles: List[Dict] = None) -> List[str]:
    """주제별 AI 이미지 생성 - 다양한 스타일과 크기 적용"""
    images = []

    if not OPENAI_API_KEY:
        logger.warning("OPENAI_API_KEY not set - skipping AI images")
        return images

    # 기본 키워드
    if not keywords:
        keywords = [topic.replace("-", " ")]

    while len(keywords) < count:
        keywords.append(topic.replace("-", " "))

    logger.info(f"AI Image: generating {count} images for {topic}")

    for i in range(count):
        try:
            keyword = keywords[i % len(keywords)]

            # 기사에서 컨텍스트 추출
            context = ""
            if articles and i < len(articles):
                article = articles[i]
                title = article.get("title", "")
                if title:
                    # 제목에서 주요 단어 추출
                    words = [w for w in title.split()[:3] if len(w) > 2]
                    if words:
                        context = f", featuring {' '.join(words)}"

            # 다양한 스타일 키워드를 순환 적용
            style = _IMAGE_STYLES[i % len(_IMAGE_STYLES)]

            # 이미지 크기 순환 (landscape / square 혼합)
            size = _IMAGE_SIZES[i % len(_IMAGE_SIZES)]

            # 프롬프트 생성 (스타일 키워드 포함)
            base_prompt = get_prompt_for_topic(topic, keyword, context)
            prompt = f"{base_prompt}, {style}"

            # 이미지 생성
            image_url = generate_dalle_image(prompt, size=size)

            if image_url:
                images.append(image_url)
                logger.info(
                    f"AI Image: {i+1}/{count} generated (style: {style[:30]}, size: {size})")
            else:
                logger.warning(f"AI Image: {i+1}/{count} failed")

        except Exception as e:
            logger.warning(f"AI Image error {i+1}: {e}")
            continue

    logger.info(f"AI Image: total {len(images)} images generated")
    return images


def get_prompt_for_topic(topic: str, keyword: str, context: str = "") -> str:
    """주제별 프롬프트 생성"""
    topic_lower = topic.lower()

    prompts = {
        "fashion": f"High fashion photography, stylish {keyword}{context}, professional studio lighting, vogue magazine style, elegant modern, 4k quality",
        "movie": f"Cinematic movie scene, dramatic lighting, {keyword}{context}, film poster aesthetic, professional, 4k",
        "music": f"Music album cover art, artistic creative, {keyword}{context}, vinyl aesthetic, professional design, 4k",
        "coffee": f"Artisan coffee photography, cozy cafe, {keyword}{context}, professional food photography, 4k",
        "k-cafe": f"Korean cafe interior, aesthetic trendy, {keyword}{context}, Instagram-worthy, 4k",
        "k-beauty": f"Korean skincare product, clean minimal, {keyword}{context}, soft lighting, 4k",
        "it-tech": f"Modern technology product, sleek futuristic, {keyword}{context}, minimalist, 4k",
        "blockchain": f"Digital finance visualization, cryptocurrency, {keyword}{context}, neon cyber, 4k",
        "fitness": f"Dynamic fitness photography, athletic, {keyword}{context}, gym motivation, 4k",
        "travel": f"Beautiful travel destination, wanderlust, {keyword}{context}, golden hour, 4k",
        "food": f"Professional food photography, appetizing, {keyword}{context}, rustic styling, 4k",
        "gaming": f"Epic gaming scene, dynamic action, {keyword}{context}, neon RGB, 4k",
        "book": f"Cozy reading atmosphere, book lover, {keyword}{context}, warm library, 4k",
        "health": f"Wellness lifestyle, fresh vibrant, {keyword}{context}, peaceful, 4k",
        "pets": f"Adorable pet photography, cute, {keyword}{context}, natural lighting, 4k",
        "parenting": f"Warm family moment, nurturing, {keyword}{context}, soft lighting, 4k",
        "economy": f"Financial business concept, professional, {keyword}{context}, modern office, 4k",
    }

    for key, prompt in prompts.items():
        if key in topic_lower:
            return prompt

    return f"Professional photography of {keyword}{context}, high quality, artistic, 4k"


# 하위 호환성을 위한 별칭
def generate_images(topic: str, count: int = 6) -> List[str]:
    """이전 버전 호환용"""
    return generate_topic_images(topic, None, count, None)
