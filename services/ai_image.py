# -*- coding: utf-8 -*-
"""
AI 이미지 생성 서비스 - 페일오버 체인
DALL-E → Hugging Face → Placeholder
"""
import os
import base64
import logging
import requests
from typing import Optional, List

logger = logging.getLogger("ai_image")


class AIImageGenerator:
    """AI 이미지 생성 with 페일오버"""
    
    def __init__(self):
        self.openai_key = os.getenv("OPENAI_API_KEY", "")
        self.hf_token = os. getenv("HUGGINGFACE_API_TOKEN", "")
        self.hf_model = os.getenv("HUGGINGFACE_MODEL", "stabilityai/stable-diffusion-xl-base-1.0")
        
        self.stats = {
            "dalle_success": 0,
            "hf_success": 0,
            "placeholder_used": 0,
        }
    
    def generate_dalle(self, prompt: str, size: str = "1792x1024") -> Optional[str]:
        """OpenAI DALL-E 3 이미지 생성"""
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
                "https://api.openai. com/v1/images/generations",
                headers=headers,
                json=payload,
                timeout=60
            )
            if resp.status_code == 200:
                data = resp.json()
                if data. get("data") and len(data["data"]) > 0:
                    self.stats["dalle_success"] += 1
                    logger.info("DALL-E image generated")
                    return data["data"][0]. get("url")
            logger.warning(f"DALL-E failed: {resp.status_code} - {resp.text[: 200]}")
        except Exception as e: 
            logger.error(f"DALL-E error: {e}")
        return None
    
    def generate_huggingface(self, prompt: str) -> Optional[str]: 
        """Hugging Face Inference API"""
        if not self.hf_token:
            logger. debug("HuggingFace token not configured")
            return None
        
        try:
            headers = {
                "Authorization": f"Bearer {self.hf_token}",
                "Content-Type": "application/json"
            }
            resp = requests.post(
                f"https://api-inference.huggingface.co/models/{self.hf_model}",
                headers=headers,
                json={"inputs": prompt},
                timeout=120
            )
            if resp.status_code == 200:
                image_bytes = resp.content
                if image_bytes and len(image_bytes) > 1000:
                    b64 = base64.b64encode(image_bytes).decode()
                    self.stats["hf_success"] += 1
                    logger.info("HuggingFace image generated")
                    return f"data:image/png;base64,{b64}"
            logger.warning(f"HuggingFace failed: {resp.status_code}")
        except Exception as e:
            logger.error(f"HuggingFace error: {e}")
        return None
    
    def generate_placeholder(self, topic: str, width: int = 800, height: int = 400) -> str:
        """플레이스홀더 (최후 수단)"""
        self.stats["placeholder_used"] += 1
        colors = {
            "tech": "4A90D9", "fashion": "E91E63", "travel": "4CAF50",
            "food":  "FF9800", "music": "9C27B0", "movie": "F44336",
            "crypto": "FFC107", "health": "00BCD4", "photo": "795548",
            "k-beauty": "FF69B4", "coffee": "6F4E37", "book": "8B4513"
        }
        color = colors.get(topic.lower().split("-")[0], "607D8B")
        text = topic.replace("-", "+").title()
        return f"https://via.placeholder.com/{width}x{height}/{color}/FFFFFF?text={text}"
    
    def generate(self, prompt: str, topic: str = "general") -> str:
        """페일오버 체인으로 이미지 생성"""
        # 1. DALL-E
        url = self.generate_dalle(prompt)
        if url:
            return url
        
        # 2. HuggingFace
        url = self.generate_huggingface(prompt)
        if url: 
            return url
        
        # 3. Placeholder
        return self.generate_placeholder(topic)
    
    def get_stats(self):
        return self. stats


def generate_topic_images(topic:  str, keywords: List[str], count: int = 6) -> List[str]:
    """주제에 맞는 AI 이미지 생성"""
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
    }
    base = prompts.get(topic. lower().replace("-", ""), f"Professional {topic} photography, high quality")
    
    images = []
    for i, kw in enumerate(keywords[: count]):
        prompt = f"{base}, featuring {kw}, 4K quality, detailed"
        img = generator.generate(prompt, topic)
        images.append(img)
    
    # 부족하면 추가 생성
    while len(images) < count:
        images.append(generator.generate(base, topic))
    
    logger.info(f"Generated {len(images)} images for {topic}:  {generator.get_stats()}")
    return images[: count]
