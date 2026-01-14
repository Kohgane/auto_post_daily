# -*- coding: utf-8 -*-
"""
AI 이미지 생성 서비스 - 크롤링 이미지 우선 사용
DALL-E 없어도 작동하도록 개선
"""
import os
import base64
import logging
import requests
from typing import Optional, List

logger = logging.getLogger("ai_image")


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


def generate_topic_images(topic: str, keywords: List[str], count: int = 6) -> List[str]:
    generator = AIImageGenerator()
    
    prompts = {
        "k-beauty": "Korean beauty products, skincare, minimalist aesthetic, soft lighting",
        "fashion": "High fashion editorial, runway style, professional photography",
        "tech": "Futuristic technology, clean product shot, minimalist design",
        "travel": "Beautiful travel destination, scenic landscape, golden hour",
        "photo": "Professional photography, camera equipment, artistic composition",
        "movie": "Cinematic scene, dramatic lighting, film production",
        "music": "Live concert, musical instruments, artistic album cover",
        "blockchain": "Futuristic digital currency, blockchain visualization",
        "coffee": "Artisan coffee, cafe atmosphere, latte art",
        "book": "Cozy reading corner, bookshelf, literary aesthetic",
        "living": "Modern interior design, cozy home decor, minimalist living space",
        "health": "Healthy lifestyle, fitness, wellness concept",
    }
    base = prompts.get(topic.lower().replace("-", ""), f"Professional {topic} photography, high quality")
    
    images = []
    for i, kw in enumerate(keywords[: count]):
        prompt = f"{base}, featuring{kw}, 4K quality, detailed"
        img = generator.generate(prompt, topic)
        images.append(img)
    
    while len(images) < count:
        images.append(generator.generate(base, topic))
    
    logger.info(f"Generated {len(images)} images for {topic}: {generator.get_stats()}")
    return images[: count]
