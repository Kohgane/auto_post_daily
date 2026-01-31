import re
import random
from typing import List, Dict, Optional, Any
from urllib.parse import quote_plus
# ========================================
# 위치: services/ai_image.py
# 작업: 파일 전체를 이 코드로 교체
# ========================================

# -*- coding: utf-8 -*-
"""
AI 이미지 생성 모듈 - DALL-E
"""
import os
import logging
import requests

logger = logging.getLogger(__name__)

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")


def generate_dalle_image(prompt: str) -> Optional[str]:
    """DALL-E로 단일 이미지 생성"""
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
                "size": "1024x1024",
                "quality": "standard",
            },
            timeout=60
        )
        
        if resp.status_code == 200:
            data = resp.json()
            url = data.get("data", [{}])[0].get("url", "")
            if url:
                logger.info("DALL-E image generated successfully")
                return url
        else:
            logger.warning(f"DALL-E API error: {resp.status_code} - {resp.text[:200]}")
            
    except Exception as e:
        logger.warning(f"DALL-E exception: {e}")
    
    return None


def generate_topic_images(topic: str, keywords: List[str] = None, count: int = 6, articles: List[Dict] = None) -> List[str]:
    """주제별 AI 이미지 생성"""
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
            
            # 프롬프트 생성
            prompt = get_prompt_for_topic(topic, keyword, context)
            
            # 이미지 생성
            image_url = generate_dalle_image(prompt)
            
            if image_url:
                images.append(image_url)
                logger.info(f"AI Image: {i+1}/{count} generated")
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
