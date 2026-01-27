#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
공통 주제 생성기 - 크롤링 데이터 기반 + GPT 추출
"""

import os
import sys
import json
import random
import re
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))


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


def load_crawl_data() -> dict:
    """블로그에서 저장한 크롤링 데이터 불러오기"""
    crawl_paths = [
        Path("artifacts/daily_crawl.json"),
        Path("out/daily_crawl.json"),
        Path("daily_crawl.json"),
    ]
    
    for crawl_file in crawl_paths:
        if crawl_file.exists():
            try:
                with open(crawl_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                print(f"[TOPIC] 크롤링 데이터 로드: {crawl_file}")
                return data
            except Exception as e:
                print(f"[TOPIC] 크롤링 데이터 로드 실패: {e}")
    
    return {}


def extract_product_context_from_articles(articles: list) -> dict:
    """
    기사에서 제품 정보 + 컨텍스트 추출
    GPT 없이 규칙 기반으로 추출
    """
    if not articles:
        return {}
    
    # 모든 기사 텍스트 합치기
    all_text = ""
    all_titles = []
    
    for article in articles[:5]:
        title = article.get("title", "")
        text = article.get("text", "") or article.get("description", "") or ""
        all_titles.append(title)
        all_text += f" {title} {text}"
    
    all_text_lower = all_text.lower()
    
    # 1. 제품명 추출 (패턴 매칭)
    product_name = None
    
    # 패턴들: "Best X", "X Review", 따옴표 안 제품명 등
    patterns = [
        r'["\']([A-Z][a-zA-Z0-9\s\-]+)["\']',  # 따옴표 안
        r'Best\s+([A-Z][a-zA-Z0-9\s]+?)(?:\s+for|\s+in|\s+of|$)',
        r'([A-Z][a-zA-Z0-9\s\-]+?)\s+Review',
        r'Top\s+\d+\s+([A-Z][a-zA-Z0-9\s]+)',
        r'New\s+([A-Z][a-zA-Z0-9\s]+?)(?:\s+for|\s+in|$)',
    ]
    
    for title in all_titles:
        for pattern in patterns:
            matches = re.findall(pattern, title)
            for match in matches:
                if 3 < len(match) < 40 and match.lower() not in ["the", "and", "for", "best", "top", "new"]:
                    product_name = match.strip()
                    break
            if product_name:
                break
        if product_name:
            break
    
    # Fallback: 첫 기사 제목에서 추출
    if not product_name and all_titles:
        words = all_titles[0].split()[:4]
        product_name = " ".join(words)
    
    # 2. 제품 특징 추출 (형용사, 기능 키워드)
    features = []
    
    feature_patterns = [
        r'(wireless|bluetooth|portable|rechargeable|waterproof|compact|lightweight|durable)',
        r'(fast[\s\-]?charging|long[\s\-]?battery|noise[\s\-]?canceling|touch[\s\-]?screen)',
        r'(premium|luxury|professional|ergonomic|sleek|modern|minimalist)',
        r'(USB[\s\-]?C|LED|LCD|OLED|HD|4K)',
        r'(\d+[\s\-]?mAh|\d+[\s\-]?hour|\d+[\s\-]?watt)',
    ]
    
    for pattern in feature_patterns:
        matches = re.findall(pattern, all_text_lower, re.IGNORECASE)
        features.extend([m.strip() for m in matches if m])
    
    features = list(set(features))[:5]  # 중복 제거, 최대 5개
    
    # 3. 사용 시나리오 추출
    scenarios = []
    
    scenario_keywords = {
        "travel": ["airport", "flight", "trip", "vacation", "travel", "luggage"],
        "office": ["office", "work", "desk", "meeting", "professional", "business"],
        "outdoor": ["outdoor", "hiking", "camping", "adventure", "nature", "beach"],
        "gym": ["gym", "workout", "fitness", "exercise", "training", "sport"],
        "home": ["home", "living room", "bedroom", "kitchen", "cozy", "relaxing"],
        "cafe": ["cafe", "coffee", "morning", "breakfast", "brunch"],
        "commute": ["commute", "subway", "train", "bus", "walk", "everyday"],
    }
    
    for scenario, keywords in scenario_keywords.items():
        if any(kw in all_text_lower for kw in keywords):
            scenarios.append(scenario)
    
    # 4. 타겟 사용자 추출
    target_users = []
    
    user_keywords = {
        "professional": ["professional", "business", "executive", "entrepreneur"],
        "student": ["student", "college", "university", "study"],
        "traveler": ["traveler", "tourist", "nomad", "explorer"],
        "athlete": ["athlete", "runner", "cyclist", "fitness enthusiast"],
        "creative": ["creative", "designer", "artist", "photographer"],
        "parent": ["parent", "family", "kid", "child", "baby"],
    }
    
    for user_type, keywords in user_keywords.items():
        if any(kw in all_text_lower for kw in keywords):
            target_users.append(user_type)
    
    # 5. 컬러/디자인 추출
    colors = []
    color_patterns = r'(black|white|silver|gold|rose gold|blue|red|green|gray|grey|matte|glossy)'
    color_matches = re.findall(color_patterns, all_text_lower)
    colors = list(set(color_matches))[:3]
    
    return {
        "product_name": product_name,
        "features": features,
        "scenarios": scenarios[:2],
        "target_users": target_users[:2],
        "colors": colors,
        "raw_context": all_text[:500],  # 원본 텍스트 일부
    }


def build_cinematic_visual(product_context: dict, topic: str) -> str:
    """
    추출된 컨텍스트로 영화급 시각 설명 생성
    """
    name = product_context.get("product_name", "product")
    features = product_context.get("features", [])
    scenarios = product_context.get("scenarios", [])
    colors = product_context.get("colors", [])
    
    # 기본 씬 설정
    scene_settings = {
        "travel": "at luxury airport lounge, sunrise through floor-to-ceiling windows, warm golden light",
        "office": "on minimalist executive desk, floor-to-ceiling city view, morning light streaming in",
        "outdoor": "on rocky mountain overlook, epic landscape, golden hour cinematic lighting",
        "gym": "in high-end fitness studio, dramatic side lighting, sweat and determination",
        "home": "in Scandinavian-designed living room, soft natural window light, cozy atmosphere",
        "cafe": "at artisan coffee shop by window, steam rising, warm morning ambiance",
        "commute": "in modern city setting, urban lifestyle, dynamic street scene",
    }
    
    # 시나리오 기반 씬 선택
    scene = "on elegant surface with soft studio lighting, premium atmosphere"
    if scenarios:
        scene = scene_settings.get(scenarios[0], scene)
    
    # 색상 반영
    color_desc = ""
    if colors:
        color_desc = f", {colors[0]} finish"
    
    # 특징 반영
    feature_desc = ""
    if features:
        feature_desc = f", featuring {' and '.join(features[:2])}"
    
    # 최종 시각 설명 조합
    visual = f"{name}{color_desc}{feature_desc}, {scene}"
    
    return visual


def generate_shared_topic() -> dict:
    """블로그 + Shorts 공통 주제 생성 (크롤링 기반)"""
    
    blog_topic = get_blog_topic()
    crawl_data = load_crawl_data()
    
    product_context = {}
    source = "fallback"
    
    # 크롤링 데이터에서 제품 컨텍스트 추출
    if crawl_data:
        articles = crawl_data.get("articles", [])
        products = crawl_data.get("products", [])
        
        # 기사에서 컨텍스트 추출
        if articles:
            product_context = extract_product_context_from_articles(articles)
            if product_context.get("product_name"):
                source = "crawl_articles"
        
        # products에 직접 제품명이 있으면 우선 사용
        if products and not product_context.get("product_name"):
            for p in products[:3]:
                name = p.get("name") or p.get("title") or p.get("product")
                if name and len(name) > 2:
                    product_context["product_name"] = name
                    source = "crawl_products"
                    break
    
    # Fallback
    if not product_context.get("product_name"):
        fallback_products = {
            "it-tech": "Wireless Earbuds",
            "travel": "Travel Backpack",
            "health": "Fitness Tracker",
            "k-beauty": "Hydrating Serum",
            "fashion": "Designer Bag",
            "coffee": "Pour Over Set",
            "book": "Bestseller Novel",
        }
        topic_key = blog_topic.lower().replace(" ", "-")
        product_context["product_name"] = fallback_products.get(topic_key, "Premium Product")
        product_context["scenarios"] = [topic_key.split("-")[0]]
        source = "fallback"
    
    # 시각 설명 생성
    visual = build_cinematic_visual(product_context, blog_topic)
    
    print(f"[TOPIC] {blog_topic} → {product_context.get('product_name')} (source: {source})")
    if product_context.get("features"):
        print(f"[TOPIC] Features: {product_context.get('features')}")
    if product_context.get("scenarios"):
        print(f"[TOPIC] Scenarios: {product_context.get('scenarios')}")
    
    return {
        "date": datetime.now().strftime("%Y-%m-%d"),
        "blog_topic": blog_topic,
        "product_name": product_context.get("product_name"),
        "shorts_visual": visual,
        "product_context": product_context,
        "source": source,
    }


def load_shared_topic() -> dict:
    """공통 주제 불러오기"""
    return generate_shared_topic()


if __name__ == "__main__":
    topic = generate_shared_topic()
    print(f"\n📅 날짜: {topic['date']}")
    print(f"📝 블로그: {topic['blog_topic']}")
    print(f"📦 제품: {topic['product_name']}")
    print(f"🎥 Visual: {topic['shorts_visual']}")
    print(f"📊 소스: {topic['source']}")
    print(f"🔍 Context: {topic.get('product_context', {})}")
