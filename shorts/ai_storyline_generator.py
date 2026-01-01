#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI-Powered Storyline Generator for Product Videos
Uses OpenAI GPT-4 to generate compelling narratives with emotional connections
"""

import os
import json
import random
from typing import Dict, List, Optional, Tuple
from datetime import datetime


class AIStorylineGenerator:
    """Generate engaging product storylines using AI"""
    
    def __init__(self, openai_api_key: Optional[str] = None):
        self.openai_api_key = openai_api_key or os.getenv("OPENAI_API_KEY")
        
    def generate_daily_product_topic(self) -> Dict[str, any]:
        """
        Generate a random daily product topic with AI enhancement
        Returns a complete product concept with emotional narrative
        """
        # Diverse product categories
        categories = [
            "스마트 홈 기기", "건강 관리 제품", "요리 도구", "운동 기구",
            "뷰티 디바이스", "반려동물 용품", "학습 도구", "여행 액세서리",
            "환경친화 제품", "수면 개선 제품", "시간 관리 도구", "스트레스 해소 제품"
        ]
        
        # Emotional themes for narrative
        themes = [
            "시간 절약으로 가족과 더 많은 시간을",
            "건강한 삶을 위한 작은 시작",
            "일상의 불편함을 해결하는 혁신",
            "당신의 꿈을 지원하는 도구",
            "환경을 생각하는 현명한 선택",
            "더 나은 내일을 위한 투자"
        ]
        
        category = random.choice(categories)
        theme = random.choice(themes)
        
        if not self.openai_api_key:
            print("[AI_STORY] No OpenAI API key, using template-based generation")
            return self._generate_template_product(category, theme)
        
        try:
            from openai import OpenAI
            client = OpenAI(api_key=self.openai_api_key)
            
            prompt = f"""당신은 창의적인 마케팅 전문가입니다.

카테고리: {category}
감정 테마: {theme}

위 카테고리와 테마를 기반으로 실제 구매 욕구를 불러일으키는 제품 컨셉을 만들어주세요.

다음 JSON 형식으로 응답해주세요:
{{
    "product_name": "제품 이름 (15자 이내, 매력적인)",
    "tagline": "한 줄 태그라인 (25자 이내, 감성적)",
    "features": ["핵심 특징 1", "핵심 특징 2", "핵심 특징 3", "핵심 특징 4", "핵심 특징 5"],
    "emotional_hook": "시청자의 마음을 사로잡는 오프닝 메시지 (30자 이내)",
    "problem_statement": "이 제품이 해결하는 문제 (40자 이내)",
    "solution_benefit": "제공하는 가치와 변화 (40자 이내)",
    "price_range": "가격대 (예: ₩89,000 ~ ₩129,000)",
    "target_audience": "타겟 고객층 설명"
}}

JSON만 반환하고 추가 설명은 하지 마세요."""

            print("[AI_STORY] Generating AI-powered product concept...")
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": "You are a creative marketing expert specializing in emotional storytelling for product videos."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=800,
                temperature=0.9  # High creativity
            )
            
            content = response.choices[0].message.content.strip()
            # Extract JSON from response
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()
                
            product_data = json.loads(content)
            print(f"[AI_STORY] Generated: {product_data['product_name']}")
            
            return product_data
            
        except Exception as e:
            print(f"[AI_STORY] AI generation failed: {e}, using template")
            return self._generate_template_product(category, theme)
    
    def _generate_template_product(self, category: str, theme: str) -> Dict[str, any]:
        """Fallback template-based product generation"""
        templates = {
            "스마트 홈 기기": {
                "product_name": "SmartLife 컨트롤러",
                "tagline": "집 전체를 한 손으로",
                "features": ["음성 제어", "앱 연동", "에너지 절약", "자동화 스케줄", "보안 기능"],
                "emotional_hook": "집에 돌아오는 순간, 완벽한 환경이",
                "problem_statement": "복잡한 스마트홈 설정과 관리의 어려움",
                "solution_benefit": "단 5분 설치로 스마트한 일상의 시작",
                "price_range": "₩149,000",
                "target_audience": "바쁜 직장인, 테크 얼리어답터"
            },
            "건강 관리 제품": {
                "product_name": "HealthTrack 웨어러블",
                "tagline": "당신의 건강, 24시간 케어",
                "features": ["심박수 측정", "수면 분석", "운동 추적", "스트레스 관리", "건강 알림"],
                "emotional_hook": "건강한 내일은 오늘부터 시작됩니다",
                "problem_statement": "무심코 지나치는 건강 신호들",
                "solution_benefit": "데이터 기반 건강 관리로 더 나은 삶",
                "price_range": "₩89,000",
                "target_audience": "건강 관심층, 운동 애호가"
            }
        }
        
        template = templates.get(category, templates["스마트 홈 기기"])
        return template
    
    def generate_narrative_script(self, product_data: Dict[str, any]) -> Dict[str, str]:
        """
        Generate a complete narrative script for video sections
        Uses AI to create engaging storytelling flow
        """
        if not self.openai_api_key:
            print("[AI_STORY] No OpenAI API key, using template script")
            return self._generate_template_script(product_data)
        
        try:
            from openai import OpenAI
            client = OpenAI(api_key=self.openai_api_key)
            
            prompt = f"""다음 제품에 대한 감성적이고 몰입감 있는 쇼츠 영상 스크립트를 작성해주세요:

제품명: {product_data.get('product_name')}
태그라인: {product_data.get('tagline')}
감정 훅: {product_data.get('emotional_hook')}
문제: {product_data.get('problem_statement')}
솔루션: {product_data.get('solution_benefit')}
특징들: {', '.join(product_data.get('features', []))}

영상은 4개 섹션으로 구성됩니다:
1. 인트로 (3-4초): 감정을 자극하는 오프닝
2. 히어로 (4-5초): 제품의 핵심 가치
3. 특징 (8-10초): 5가지 주요 특징을 각각 짧게
4. 클로징 (4초): 행동 유도와 가격 안내

각 섹션은 짧고 강렬해야 하며, 시청자의 감정에 호소해야 합니다.

다음 JSON 형식으로 응답하세요:
{{
    "intro_narration": "인트로 내레이션 (20자 이내)",
    "hero_narration": "히어로 내레이션 (30자 이내)",
    "features_narrations": ["특징1 설명", "특징2 설명", "특징3 설명", "특징4 설명", "특징5 설명"],
    "closing_narration": "클로징 내레이션 (25자 이내)",
    "cta_text": "행동 유도 문구 (15자 이내)"
}}

JSON만 반환하세요."""

            print("[AI_STORY] Generating narrative script...")
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": "You are an expert video scriptwriter for short-form content."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=600,
                temperature=0.8
            )
            
            content = response.choices[0].message.content.strip()
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()
                
            script = json.loads(content)
            print(f"[AI_STORY] Script generated successfully")
            
            return script
            
        except Exception as e:
            print(f"[AI_STORY] Script generation failed: {e}, using template")
            return self._generate_template_script(product_data)
    
    def _generate_template_script(self, product_data: Dict[str, any]) -> Dict[str, str]:
        """Fallback template-based script generation"""
        return {
            "intro_narration": product_data.get('emotional_hook', '새로운 일상을 시작하세요'),
            "hero_narration": product_data.get('solution_benefit', '당신의 삶을 바꿀 혁신'),
            "features_narrations": product_data.get('features', [])[:5],
            "closing_narration": "지금 바로 경험해보세요",
            "cta_text": "지금 확인하기"
        }


def main():
    """Test the storyline generator"""
    generator = AIStorylineGenerator()
    
    print("\n=== Generating Daily Product Topic ===")
    product = generator.generate_daily_product_topic()
    print(json.dumps(product, ensure_ascii=False, indent=2))
    
    print("\n=== Generating Narrative Script ===")
    script = generator.generate_narrative_script(product)
    print(json.dumps(script, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
