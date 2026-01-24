#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
공통 주제 생성기 - 블로그 & Shorts 연동
"""

import os
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

# 블로그 주제 → Shorts 카테고리 매핑
TOPIC_MAPPING = {
    "k-beauty": {
        "category": "뷰티 스킨케어",
        "keywords": ["스킨케어", "뷰티", "화장품", "크림"],
        "visual": "spa aesthetic, water droplets, dewy skin, soft pink light, beauty products"
    },
    "fashion": {
        "category": "패션 아이템",
        "keywords": ["가방", "신발", "악세서리", "스타일"],
        "visual": "high fashion runway, elegant accessories, stylish outfit, luxury"
    },
    "it-tech": {
        "category": "스마트 기기",
        "keywords": ["스마트워치", "이어폰", "가젯", "테크"],
        "visual": "futuristic tech, sleek metallic surface, blue LED glow, modern device"
    },
    "tech": {
        "category": "스마트 기기",
        "keywords": ["스마트워치", "이어폰", "가젯", "테크"],
        "visual": "futuristic tech, sleek metallic surface, blue LED glow, modern device"
    },
    "travel": {
        "category": "여행 용품",
        "keywords": ["여행", "캐리어", "백팩", "트래블"],
        "visual": "adventure travel, beautiful landscape, sunset, wanderlust journey"
    },
    "health": {
        "category": "헬스케어",
        "keywords": ["건강", "피트니스", "웰니스", "운동"],
        "visual": "healthy lifestyle, fitness motivation, fresh energy, wellness"
    },
    "book": {
        "category": "독서 용품",
        "keywords": ["책", "독서", "노트", "문구"],
        "visual": "cozy reading corner, warm lamp light, peaceful study, books"
    },
    "music": {
        "category": "음향 기기",
        "keywords": ["스피커", "헤드폰", "음악", "오디오"],
        "visual": "music studio, sound waves visualization, artistic musical vibes"
    },
    "movie": {
        "category": "홈시어터",
        "keywords": ["프로젝터", "홈시어터", "영화"],
        "visual": "cinematic experience, home theater setup, immersive entertainment"
    },
    "coffee": {
        "category": "커피 용품",
        "keywords": ["커피", "원두", "드립", "카페"],
        "visual": "artisan coffee brewing, cozy cafe atmosphere, warm steam rising"
    },
    "k-cafe": {
        "category": "카페 용품",
        "keywords": ["카페", "디저트", "브런치"],
        "visual": "korean cafe aesthetic, beautiful dessert, cozy interior design"
    },
    "living": {
        "category": "홈 인테리어",
        "keywords": ["인테리어", "홈데코", "가구"],
        "visual": "modern minimalist interior, cozy home, natural sunlight, clean design"
    },
    "photo": {
        "category": "카메라 장비",
        "keywords": ["카메라", "렌즈", "사진"],
        "visual": "professional camera gear, photography art, creative shooting"
    },
    "self-improvement": {
        "category": "자기계발 도구",
        "keywords": ["플래너", "다이어리", "목표"],
        "visual": "productivity workspace, planning, goal achievement, inspiration"
    },
    "blockchain": {
        "category": "디지털 라이프",
        "keywords": ["테크", "디지털", "미래"],
        "visual": "futuristic digital world, modern tech lifestyle, innovation"
    },
    "economy": {
        "category": "스마트 오피스",
        "keywords": ["오피스", "비즈니스", "스마트"],
        "visual": "modern office space, productivity tools, professional environment"
    },
}

DEFAULT_CATEGORY = {
    "category": "라이프스타일",
    "keywords": ["라이프", "일상", "추천"],
    "visual": "elegant lifestyle, premium quality, soft natural lighting, aspirational"
}


def get_blog_topic() -> str:
    """오늘의 블로그 주제 가져오기"""
    try:
        from config.topics import get_today_topic
        return get_today_topic()
    except Exception as e:
        print(f"[TOPIC] config.topics 로드 실패: {e}")
        topics = ["k-beauty", "fashion", "it-tech", "travel", "health", "book", "coffee"]
        idx = datetime.now().timetuple().tm_yday % len(topics)
        return topics[idx]

def get_shorts_info(blog_topic: str) -> dict:
    """블로그 주제에 맞는 Shorts 정보 반환"""
    key = blog_topic.lower().replace(" ", "-")
    return TOPIC_MAPPING.get(key, DEFAULT_CATEGORY)


def generate_shared_topic() -> dict:
    """블로그 + Shorts 공통 주제 생성"""
    blog_topic = get_blog_topic()
    shorts_info = get_shorts_info(blog_topic)
    
    return {
        "date": datetime.now().strftime("%Y-%m-%d"),
        "blog_topic": blog_topic,
        "shorts_category": shorts_info["category"],
        "shorts_keywords": shorts_info["keywords"],
        "shorts_visual": shorts_info["visual"],
    }


def load_shared_topic() -> dict:
    """공통 주제 불러오기"""
    return generate_shared_topic()


if __name__ == "__main__":
    topic = generate_shared_topic()
    print(f"📅 날짜: {topic['date']}")
    print(f"📝 블로그: {topic['blog_topic']}")
    print(f"🎬 Shorts: {topic['shorts_category']}")
    print(f"🔑 키워드: {topic['shorts_keywords']}")
