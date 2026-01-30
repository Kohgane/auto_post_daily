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

def generate_topic_images(topic: str, keywords: List[str], count: int = 6, articles: List[Dict] = None) -> List[str]:
    """
    주제별 AI 이미지 생성 - 기사 내용 반영
    
    Args:
        topic: 주제 (예: "fashion", "movie")
        keywords: 키워드 리스트
        count: 생성할 이미지 수
        articles: 기사 리스트 (이미지 프롬프트에 반영)
    """
    images = []
    
    for i in range(count):
        # 기사 내용에서 프롬프트 키워드 추출
        article_context = ""
        if articles and i < len(articles):
            article = articles[i]
            title = article.get("title", "")
            
            # 주요 키워드 추출
            if "fashion" in topic.lower():
                # 패션: 브랜드, 아이템, 색상 추출
                brands = article.get("enriched", {}).get("brands", [])
                items = article.get("enriched", {}).get("items", [])
                colors = article.get("enriched", {}).get("colors", [])
                
                if brands:
                    article_context += f", {brands[0]} style"
                if items:
                    article_context += f", {items[0]}"
                if colors:
                    article_context += f", {colors[0]} color scheme"
                    
            elif "movie" in topic.lower():
                # 영화: 제목, 장르, 분위기
                movie_title = article.get("movie_title", "") or title
                genres = article.get("genres", "")
                
                if movie_title:
                    article_context += f", inspired by '{movie_title}'"
                if "thriller" in genres.lower():
                    article_context += ", dark suspenseful atmosphere"
                elif "comedy" in genres.lower():
                    article_context += ", bright cheerful mood"
                elif "drama" in genres.lower():
                    article_context += ", emotional cinematic feeling"
                    
            elif "music" in topic.lower():
                # 음악: 아티스트, 장르
                artist = article.get("artist", "")
                song = article.get("song_title", "")
                
                if artist:
                    article_context += f", music by {artist}"
                if song:
                    article_context += f", song '{song}'"
                    
            elif "coffee" in topic.lower() or "cafe" in topic.lower():
                # 커피: 원산지, 추출법
                origins = article.get("enriched", {}).get("origins", [])
                methods = article.get("enriched", {}).get("methods", [])
                
                if origins:
                    article_context += f", {origins[0].get('en', '')} coffee beans"
                if methods:
                    article_context += f", {methods[0].get('en', '')} brewing"
                    
            elif "tech" in topic.lower() or "it" in topic.lower():
                # 테크: 제품, 브랜드
                products = article.get("enriched", {}).get("products", [])
                brands = article.get("enriched", {}).get("brands", [])
                
                if products:
                    article_context += f", {products[0].get('en', '')} device"
                if brands:
                    article_context += f", {brands[0]} style"
            
            else:
                # 기타: 제목에서 키워드 추출
                if title:
                    # 제목에서 주요 단어 추출 (영어 기준)
                    import re
                    words = re.findall(r'\b[A-Z][a-z]+\b', title)
                    if words:
                        article_context += f", featuring {' '.join(words[:3])}"
        
        # 기존 키워드와 결합
        keyword = keywords[i % len(keywords)] if keywords else topic
        
        # 최종 프롬프�� 생성
        prompt = generate_prompt_for_topic(topic, keyword, article_context)
        
        # 이미지 생성
        image_url = generate_single_image(prompt)
        if image_url:
            images.append(image_url)
    
    return images


def generate_prompt_for_topic(topic: str, keyword: str, article_context: str = "") -> str:
    """주제별 DALL-E 프롬프트 생성"""
    
    topic_lower = topic.lower()
    
    base_prompts = {
        "fashion": f"High fashion photography, stylish {keyword}, professional studio lighting, vogue magazine style{article_context}, elegant and modern",
        "movie": f"Cinematic movie poster style, dramatic lighting, {keyword}{article_context}, film noir aesthetic, professional photography",
        "music": f"Music album cover art, artistic and creative, {keyword}{article_context}, vinyl record aesthetic, professional design",
        "coffee": f"Artisan coffee photography, warm cozy atmosphere, {keyword}{article_context}, cafe aesthetic, professional food photography",
        "k-cafe": f"Korean cafe interior, aesthetic and trendy, {keyword}{article_context}, Instagram-worthy, natural lighting",
        "k-beauty": f"Korean skincare product photography, clean minimal aesthetic, {keyword}{article_context}, soft lighting, dewy skin texture",
        "it-tech": f"Modern technology product photography, sleek design, {keyword}{article_context}, minimalist background, professional tech review style",
        "blockchain": f"Futuristic digital finance visualization, cryptocurrency theme, {keyword}{article_context}, neon lights, cyber aesthetic",
        "fitness": f"Dynamic fitness photography, athletic and powerful, {keyword}{article_context}, gym environment, motivational",
        "travel": f"Beautiful travel destination photography, wanderlust aesthetic, {keyword}{article_context}, golden hour lighting, scenic view",
        "food": f"Professional food photography, appetizing and delicious, {keyword}{article_context}, rustic styling, natural lighting",
        "gaming": f"Epic gaming scene, dynamic action, {keyword}{article_context}, neon lighting, futuristic aesthetic",
        "book": f"Cozy reading atmosphere, book lover aesthetic, {keyword}{article_context}, warm lighting, literary feeling",
        "health": f"Wellness and healthy lifestyle, fresh and vibrant, {keyword}{article_context}, natural elements, peaceful atmosphere",
        "pets": f"Adorable pet photography, cute and heartwarming, {keyword}{article_context}, natural lighting, emotional connection",
        "parenting": f"Warm family moment, nurturing atmosphere, {keyword}{article_context}, soft natural lighting, emotional",
    }
    
    # 주제 매칭
    for key, prompt in base_prompts.items():
        if key in topic_lower:
            return prompt
    
    # 기본 프롬프트
    return f"Professional photography of {keyword}{article_context}, high quality, beautiful lighting, artistic composition"
