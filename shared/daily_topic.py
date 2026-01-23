#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
공통 주제 생성기 - 블로그 & Shorts 통합
"""

import os
import json
from datetime import datetime
from pathlib import Path

# 블로그 주제 → Shorts 제품 카테고리 매핑
TOPIC_TO_SHORTS_CATEGORY = {
    "k-beauty": {
        "category": "뷰티 디바이스",
        "keywords": ["스킨케어", "뷰티", "화장품", "크림", "세럼"],
        "visual":  "spa aesthetic, water droplets, dewy skin, soft pink"
    },
    "fashion": {
        "category": "패션 액세서리",
        "keywords": ["가방", "신발", "악세서리", "스타일"],
        "visual": "high fashion, runway style, elegant accessories"
    },
    "tech": {
        "category":  "스마트 기기",
        "keywords": ["스마트", "전자", "워치", "이어폰", "가젯"],
        "visual": "futuristic, holographic, sleek metallic, blue LED"
    },
    "it-tech": {
        "category":  "스마트 기기",
        "keywords": ["스마트", "전자", "워치", "이어폰", "가젯"],
        "visual": "futuristic, holographic, sleek metallic, blue LED"
    },
    "travel": {
        "category":  "여행 액세서리",
        "keywords": ["여행", "캐리어", "백팩", "트래블"],
        "visual": "adventure travel, beautiful landscape, sunset"
    },
    "health": {
        "category": "건강 관리 제품",
        "keywords":  ["건강", "영양", "피트니스", "웰니스"],
        "visual": "healthy lifestyle, fitness, wellness, fresh"
    },
    "blockchain":  {
        "category": "스마트 기기",
        "keywords": ["테크", "디지털", "스마트"],
        "visual": "futuristic digital, tech aesthetic, modern"
    },
    "book": {
        "category": "학습 도구",
        "keywords": ["책", "독서", "노트", "문구"],
        "visual": "cozy reading nook, warm lamp, books, peaceful"
    },
    "music": {
        "category": "음악 장비",
        "keywords": ["음악", "스피커", "헤드폰", "오디오"],
        "visual": "music studio, sound waves, artistic atmosphere"
    },
    "movie": {
        "category": "홈 엔터테인먼트",
        "keywords": ["영화", "홈시어터", "프로젝터"],
        "visual": "cinematic, home theater, immersive entertainment"
    },
    "coffee": {
        "category": "커피 용품",
        "keywords": ["커피", "카페", "원두", "드립"],
        "visual": "artisan coffee, cafe atmosphere, warm cozy"
    },
    "k-cafe": {
        "category": "커피 용품",
        "keywords": ["커피", "카페", "디저트"],
        "visual": "korean cafe aesthetic, dessert, cozy interior"
    },
    "living": {
        "category": "홈 인테리어",
        "keywords": ["인테리어", "홈데코", "가구", "리빙"],
        "visual":  "modern interior, minimalist design, cozy home"
    },
    "photo": {
        "category": "카메라 장비",
        "keywords": ["카메라", "사진", "렌즈"],
        "visual": "professional photography, camera gear, artistic"
    },
    "self-improvement": {
        "category": "자기계발 도구",
        "keywords":  ["플래너", "다이어리", "목표", "습관"],
        "visual": "productivity, planning, goal setting, inspiration"
    },
}

# 기본값
DEFAULT_SHORTS_CATEGORY = {
    "category": "스마트 라이프",
    "keywords": ["스마트", "라이프", "제품"],
    "visual": "elegant product showcase, premium quality, soft lighting"
}


def get_blog_topic() -> str:
    """블로그 주제 가져오기 (기존 로직)"""
    try:
        from config.topics import get_today_topic
        return get_today_topic()
    except:
        # Fallback
        topics = ["k-beauty", "fashion", "tech", "travel", "health"]
        idx = datetime.now().timetuple().tm_yday % len(topics)
        return topics[idx]


def get_shorts_category(blog_topic: str) -> dict:
    """블로그 주제에 맞는 Shorts 카테고리 반환"""
    return TOPIC_TO_SHORTS_CATEGORY.get(
        blog_topic.lower().replace(" ", "-"),
        DEFAULT_SHORTS_CATEGORY
    )


def generate_daily_topic() -> dict:
    """오늘의 공통 주제 생성"""
    blog_topic = get_blog_topic()
    shorts_info = get_shorts_category(blog_topic)
    
    result = {
        "date": datetime.now().strftime("%Y-%m-%d"),
        "blog_topic": blog_topic,
        "shorts_category": shorts_info["category"],
        "shorts_keywords": shorts_info["keywords"],
        "shorts_visual": shorts_info["visual"],
        "created_at": datetime.now().isoformat()
    }
    
    return result


def save_daily_topic(output_dir: str = "artifacts") -> dict:
    """주제를 JSON 파일로 저장"""
    Path(output_dir).mkdir(exist_ok=True)
    
    topic = generate_daily_topic()
    
    filepath = Path(output_dir) / "daily_topic.json"
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(topic, f, ensure_ascii=False, indent=2)
    
    print(f"[TOPIC] Saved: {filepath}")
    print(f"[TOPIC] Blog: {topic['blog_topic']}")
    print(f"[TOPIC] Shorts: {topic['shorts_category']}")
    
    return topic


def load_daily_topic(input_dir: str = "artifacts") -> dict:
    """저장된 주제 불러오기"""
    filepath = Path(input_dir) / "daily_topic.json"
    
    if filepath.exists():
        with open(filepath, "r", encoding="utf-8") as f:
            topic = json.load(f)
        
        # 오늘 날짜인지 확인
        if topic.get("date") == datetime.now().strftime("%Y-%m-%d"):
            return topic
    
    # 없거나 날짜 다르면 새로 생성
    return generate_daily_topic()


if __name__ == "__main__": 
    topic = save_daily_topic()
    print(json.dumps(topic, ensure_ascii=False, indent=2))
