# -*- coding: utf-8 -*-
"""
AI 이미지 생성 서비스 - 크롤링 이미지 우선 사용
DALL-E 없어도 작동하도록 개선
"""
import os
import re
import random
import logging
import requests
from typing import List, Dict, Optional, Any
from urllib.parse import quote_plus

logger = logging.getLogger(__name__)

# API 키
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
HUGGINGFACE_API_KEY = os.getenv("HUGGINGFACE_API_KEY", "")

class AIImageGenerator:
    def __init__(self):
        self.openai_key = os.getenv("OPENAI_API_KEY", "")
        self.hf_token = os.getenv("HUGGINGFACE_API_TOKEN", "")
        self.hf_model = os.getenv("HUGGINGFACE_MODEL", "black-forest-labs/FLUX. 1-schnell")
        
        self.stats = {
            "dalle_success": 0,
            "hf_success": 0,
            "placeholder_used": 0,
        }
    
    def generate_dalle(self, prompt: str, size: str = "1792x1024") -> Optional[str]:
        if not self.openai_key:
            logger.debug("OpenAI key not configured")
            return None
        
        try:
            headers = {
                "Authorization": f"Bearer {self.openai_key}",
                "Content-Type": "application/json"
            }
            payload = {
                "model": "dall-e-3",
                "prompt": prompt,
                "n": 1,
                "size": size,
                "quality": "standard"
            }
            resp = requests.post(
                "https://api.openai.com/v1/images/generations",
                headers=headers,
                json=payload,
                timeout=60
            )
            if resp.status_code == 200:
                data = resp.json()
                if data.get("data") and len(data["data"]) > 0:
                    self.stats["dalle_success"] += 1
                    logger.info("DALL-E image generated")
                    return data["data"][0].get("url")
            logger.warning(f"DALL-E failed:{resp.status_code}")
        except Exception as e:
            logger.error(f"DALL-E error: {e}")
        return None
    
    def generate_huggingface(self, prompt:str) -> Optional[str]: 
        if not self.hf_token:
            logger.debug("HuggingFace token not configured")
            return None
        
        models = [
            self.hf_model,
            "stabilityai/stable-diffusion-3-medium-diffusers",
            "CompVis/stable-diffusion-v1-4",
        ]
        
        for model in models: 
            try:
                headers = {
                    "Authorization": f"Bearer {self.hf_token}",
                    "Content-Type": "application/json"
                }
                resp = requests.post(
                    f"https://api-inference.huggingface.com/models/{model}",
                    headers=headers,
                    json={"inputs": prompt},
                    timeout=60  # 타임아웃 줄임
                )
                if resp. status_code == 200:
                    image_bytes = resp.content
                    if image_bytes and len(image_bytes) > 1000:
                        b64 = base64.b64encode(image_bytes).decode()
                        self.stats["hf_success"] += 1
                        logger.info(f"HuggingFace image generated with {model}")
                        return f"data:image/png;base64,{b64}"
                logger.debug(f"HuggingFace {model} failed: {resp.status_code}")
            except Exception as e: 
                logger.debug(f"HuggingFace {model} error: {e}")
                continue
        
        return None
    
    def generate_placeholder(self, topic: str, width: int = 800, height: int = 400) -> str:
        self.stats["placeholder_used"] += 1
        colors = {
            "tech": "4A90D9", "fashion": "E91E63", "travel": "4CAF50",
            "food": "FF9800", "music": "9C27B0", "movie": "F44336",
            "crypto": "FFC107", "health": "00BCD4", "photo": "795548",
            "k-beauty": "FF69B4", "coffee": "6F4E37", "book": "8B4513",
            "blockchain": "FFD700", "economy": "2E8B57", "it-tech":  "1E90FF",
            "living": "DDA0DD", "self-improvement": "20B2AA"
        }
        color = colors.get(topic.lower().split("-")[0], "607D8B")
        text = topic.replace("-", "+").title()
        return f"https://via.placeholder.com/{width}x{height}/{color}/FFFFFF?text={text}"
    
    def generate(self, prompt: str, topic: str = "general") -> str:
        # 1. DALL-E 시도 (설정된 경우에만)
        if self.openai_key: 
            url = self.generate_dalle(prompt)
            if url: 
                return url
        
        # 2. HuggingFace 시도 (설정된 경우에만)
        if self.hf_token:
            url = self.generate_huggingface(prompt)
            if url:
                return url
        
        # 3. Placeholder (항상 성공)
        return self.generate_placeholder(topic)
    
    def get_stats(self):
        return self.stats

# ========================================
# 위치: services/ai_image.py
# 찾기: "def generate_topic_images" 함수
# 작업: 함수 전체 교체 (에러 수정 + 기사 매칭)
# ========================================

def generate_topic_images(topic: str, keywords: List[str] = None, count: int = 6, articles: List[Dict] = None) -> List[str]:
    """
    주제별 AI 이미지 생성 - 기사 내용 반영
    
    Args:
        topic: 주제 (예: "fashion", "movie")
        keywords: 키워드 리스트 (선택)
        count: 생성할 이미지 수
        articles: 기사 리스트 (이미지 프롬프트에 반영)
    """
    images = []
    
    # 기본 키워드 설정
    if not keywords:
        keywords = [topic, "trending", "featured", "best", "review", "guide"]
    
    for i in range(count):
        try:
            # 기사에서 컨텍스트 추출
            article_context = ""
            if articles and i < len(articles):
                article = articles[i]
                title = article.get("title", "")
                
                # 주제별 키워드 추출
                article_context = extract_article_context(topic, article)
            
            # 키워드 선택
            keyword = keywords[i % len(keywords)] if keywords else topic
            
            # 프롬프트 생성
            prompt = generate_prompt_for_topic(topic, keyword, article_context)
            
            # DALL-E로 이미지 생성
            image_url = generate_dalle_image(prompt)
            
            if image_url:
                images.append(image_url)
                logger.info(f"DALL-E image generated: {i+1}/{count}")
            else:
                # DALL-E 실패 시 HuggingFace 시도
                image_url = generate_hf_image(prompt)
                if image_url:
                    images.append(image_url)
                    logger.info(f"HuggingFace image generated: {i+1}/{count}")
                    
        except Exception as e:
            logger.warning(f"Image generation failed for {i+1}: {e}")
            continue
    
    logger.info(f"Generated {len(images)} images for {topic}")
    return images


def extract_article_context(topic: str, article: dict) -> str:
    """기사에서 이미지 프롬프트용 컨텍스트 추출"""
    context = ""
    title = article.get("title", "")
    enriched = article.get("enriched", {})
    
    topic_lower = topic.lower()
    
    try:
        if "fashion" in topic_lower:
            brands = enriched.get("brands", [])
            items = enriched.get("items", [])
            colors = enriched.get("colors", [])
            if brands:
                context += f", {brands[0]} inspired"
            if items:
                item = items[0].get("en", items[0]) if isinstance(items[0], dict) else items[0]
                context += f", {item}"
            if colors:
                color = colors[0].get("en", colors[0]) if isinstance(colors[0], dict) else colors[0]
                context += f", {color} tones"
                
        elif "movie" in topic_lower:
            movie_title = article.get("movie_title_en", "") or article.get("title", "")
            genres = article.get("genres", "")
            if "thriller" in genres.lower() or "horror" in genres.lower():
                context += ", dark suspenseful atmosphere, cinematic"
            elif "comedy" in genres.lower():
                context += ", bright cheerful mood, fun"
            elif "drama" in genres.lower():
                context += ", emotional cinematic feeling"
            elif "action" in genres.lower():
                context += ", dynamic action scene, explosive"
            else:
                context += ", cinematic movie poster style"
                
        elif "music" in topic_lower:
            artist = article.get("artist", "")
            if artist:
                context += f", music artist aesthetic"
            context += ", album cover art style"
            
        elif "coffee" in topic_lower or "cafe" in topic_lower:
            origins = enriched.get("origins", [])
            methods = enriched.get("methods", [])
            if origins:
                origin = origins[0].get("en", origins[0]) if isinstance(origins[0], dict) else origins[0]
                context += f", {origin} coffee"
            if methods:
                method = methods[0].get("en", methods[0]) if isinstance(methods[0], dict) else methods[0]
                context += f", {method}"
                
        elif "tech" in topic_lower or "it" in topic_lower:
            products = enriched.get("products", [])
            brands = enriched.get("brands", [])
            if products:
                product = products[0].get("en", products[0]) if isinstance(products[0], dict) else products[0]
                context += f", {product}"
            if brands:
                context += f", modern tech design"
                
        elif "gaming" in topic_lower or "game" in topic_lower:
            genres = enriched.get("genres", [])
            platforms = enriched.get("platforms", [])
            if genres:
                genre = genres[0].get("en", genres[0]) if isinstance(genres[0], dict) else genres[0]
                context += f", {genre} game"
            context += ", epic gaming scene"
            
        else:
            # 기타: 제목에서 키워드
            if title:
                words = title.split()[:2]
                context += f", {' '.join(words)}"
                
    except Exception as e:
        logger.debug(f"Context extraction error: {e}")
    
    return context


def generate_prompt_for_topic(topic: str, keyword: str, article_context: str = "") -> str:
    """주제별 DALL-E 프롬프트 생성"""
    
    topic_lower = topic.lower()
    
    base_prompts = {
        "fashion": f"High fashion photography, stylish {keyword}, professional studio lighting, vogue magazine style{article_context}, elegant modern aesthetic, 4k quality",
        "movie": f"Cinematic movie scene, dramatic lighting, {keyword}{article_context}, film poster aesthetic, professional photography, 4k",
        "music": f"Music album cover art, artistic creative design, {keyword}{article_context}, vinyl record aesthetic, professional, 4k",
        "coffee": f"Artisan coffee photography, warm cozy cafe atmosphere, {keyword}{article_context}, professional food photography, 4k",
        "k-cafe": f"Korean cafe interior, aesthetic trendy, {keyword}{article_context}, Instagram-worthy, natural lighting, 4k",
        "k-beauty": f"Korean skincare product photography, clean minimal aesthetic, {keyword}{article_context}, soft lighting, dewy skin, 4k",
        "it-tech": f"Modern technology product, sleek futuristic design, {keyword}{article_context}, minimalist, professional tech photography, 4k",
        "blockchain": f"Futuristic digital finance visualization, cryptocurrency, {keyword}{article_context}, neon cyber aesthetic, 4k",
        "fitness": f"Dynamic fitness photography, athletic powerful, {keyword}{article_context}, gym motivation, professional, 4k",
        "travel": f"Beautiful travel destination, wanderlust, {keyword}{article_context}, golden hour, scenic landscape, 4k",
        "food": f"Professional food photography, appetizing delicious, {keyword}{article_context}, rustic styling, 4k",
        "gaming": f"Epic gaming scene, dynamic action, {keyword}{article_context}, neon RGB lighting, futuristic, 4k",
        "book": f"Cozy reading atmosphere, book lover aesthetic, {keyword}{article_context}, warm library lighting, 4k",
        "health": f"Wellness healthy lifestyle, fresh vibrant, {keyword}{article_context}, natural elements, peaceful, 4k",
        "pets": f"Adorable pet photography, cute heartwarming, {keyword}{article_context}, natural lighting, 4k",
        "parenting": f"Warm family moment, nurturing, {keyword}{article_context}, soft natural lighting, emotional, 4k",
        "economy": f"Financial business concept, professional, {keyword}{article_context}, modern office, clean design, 4k",
    }
    
    # 주제 매칭
    for key, prompt in base_prompts.items():
        if key in topic_lower:
            return prompt
    
    # 기본 프롬프트
    return f"Professional photography of {keyword}{article_context}, high quality, beautiful lighting, artistic composition, 4k"
