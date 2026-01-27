#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
공통 주제 생성기 - 크롤링 데이터 기반 + 강화된 Fallback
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
                print(f"[TOPIC] 로드 실패: {e}")
    
    return {}


def extract_product_context_from_articles(articles: list) -> dict:
    """기사에서 제품 정보 + 컨텍스트 추출"""
    if not articles:
        return {}
    
    all_text = ""
    all_titles = []
    
    for article in articles[:5]:
        title = article.get("title", "")
        text = article.get("text", "") or article.get("description", "") or ""
        all_titles.append(title)
        all_text += f" {title} {text}"
    
    all_text_lower = all_text.lower()
    
    # 제품명 추출
    product_name = None
    patterns = [
        r'["\']([A-Z][a-zA-Z0-9\s\-]+)["\']',
        r'Best\s+([A-Z][a-zA-Z0-9\s]+?)(?:\s+for|\s+in|\s+of|$)',
        r'([A-Z][a-zA-Z0-9\s\-]+?)\s+Review',
        r'Top\s+\d+\s+([A-Z][a-zA-Z0-9\s]+)',
    ]
    
    for title in all_titles:
        for pattern in patterns:
            matches = re.findall(pattern, title)
            for match in matches:
                if 3 < len(match) < 40:
                    product_name = match.strip()
                    break
            if product_name:
                break
        if product_name:
            break
    
    # 특징 추출
    features = []
    feature_patterns = [
        r'(wireless|bluetooth|portable|rechargeable|waterproof|compact|lightweight)',
        r'(fast[\s\-]?charging|long[\s\-]?battery|noise[\s\-]?canceling)',
        r'(premium|luxury|professional|ergonomic|sleek|modern)',
    ]
    
    for pattern in feature_patterns:
        matches = re.findall(pattern, all_text_lower, re.IGNORECASE)
        features.extend([m.strip() for m in matches if m])
    
    features = list(set(features))[:5]
    
    # 시나리오 추출
    scenarios = []
    scenario_keywords = {
        "travel": ["airport", "flight", "trip", "travel", "luggage"],
        "office": ["office", "work", "desk", "professional"],
        "outdoor": ["outdoor", "hiking", "camping", "adventure"],
        "gym": ["gym", "workout", "fitness", "exercise"],
        "home": ["home", "living room", "bedroom", "cozy"],
    }
    
    for scenario, keywords in scenario_keywords.items():
        if any(kw in all_text_lower for kw in keywords):
            scenarios.append(scenario)
    
    return {
        "product_name": product_name,
        "features": features,
        "scenarios": scenarios[:2],
    }


def build_cinematic_visual(product_context: dict, topic: str) -> str:
    """영화급 시각 설명 생성"""
    name = product_context.get("product_name", "product")
    features = product_context.get("features", [])
    scenarios = product_context.get("scenarios", [])
    
    scene_settings = {
        "travel": "at luxury airport lounge, sunrise through floor-to-ceiling windows, golden light",
        "office": "on minimalist executive desk, city skyline view, morning light",
        "outdoor": "on mountain overlook, epic landscape, golden hour",
        "gym": "in premium fitness studio, dramatic lighting, energy",
        "home": "in Scandinavian living room, soft natural light, cozy",
        "cafe": "at artisan coffee shop, steam rising, warm ambiance",
    }
    
    scene = "on elegant surface with soft studio lighting, premium atmosphere"
    if scenarios:
        scene = scene_settings.get(scenarios[0], scene)
    
    feature_desc = ""
    if features:
        feature_desc = f", featuring {' and '.join(features[:2])}"
    
    return f"{name}{feature_desc}, {scene}"


# 강화된 Fallback 제품
FALLBACK_PRODUCTS = {
    "it-tech": ("Wireless Bluetooth Earbuds", ["wireless", "bluetooth"], "tech"),
    "tech": ("Smart Fitness Watch", ["smartwatch", "fitness"], "tech"),
    "travel": ("Carry-on Spinner Luggage", ["lightweight", "durable"], "travel"),
    "health": ("Smart Fitness Tracker Band", ["heart rate", "sleep tracking"], "gym"),
    "fitness": ("Smart Fitness Tracker Band", ["workout", "calories"], "gym"),
    "k-beauty": ("Korean Skincare Serum Set", ["hydrating", "brightening"], "home"),
    "beauty": ("Skincare Essentials Set", ["moisturizing", "anti-aging"], "home"),
    "fashion": ("Leather Crossbody Bag", ["genuine leather", "compact"], "travel"),
    "coffee": ("Pour Over Coffee Maker Set", ["manual brew", "ceramic"], "cafe"),
    "k-cafe": ("Artisan Coffee Dripper", ["hand drip", "design"], "cafe"),
    "book": ("Bestseller Novel Hardcover", ["fiction", "award-winning"], "home"),
    "living": ("Minimalist LED Desk Lamp", ["dimmable", "USB charging"], "office"),
    "music": ("Portable Bluetooth Speaker", ["360 sound", "waterproof"], "outdoor"),
    "movie": ("4K HDR Streaming Device", ["HDR", "voice control"], "home"),
    "photo": ("Mirrorless Camera Kit", ["4K video", "compact"], "outdoor"),
    "parenting": ("Smart Baby Monitor Camera", ["night vision", "two-way audio"], "home"),
    "self-improvement": ("Daily Productivity Planner", ["goal tracking", "habit"], "office"),
    "blockchain": ("Hardware Crypto Wallet", ["secure", "offline storage"], "office"),
    "economy": ("Investment Guide Book", ["stocks", "passive income"], "office"),
}


def generate_shared_topic() -> dict:
    """블로그 + Shorts 공통 주제 생성"""
    
    blog_topic = get_blog_topic()
    crawl_data = load_crawl_data()
    
    product_context = {}
    source = "fallback"
    
    # 크롤링 데이터에서 추출 시도
    if crawl_data:
        articles = crawl_data.get("articles", [])
        products = crawl_data.get("products", [])
        
        if articles:
            product_context = extract_product_context_from_articles(articles)
            if product_context.get("product_name"):
                source = "crawl_articles"
        
        if products and not product_context.get("product_name"):
            for p in products[:3]:
                name = p.get("name") or p.get("title") or p.get("product")
                if name and len(name) > 2:
                    product_context["product_name"] = name
                    source = "crawl_products"
                    break
    
    # Fallback - 구체적인 제품명 사용
    if not product_context.get("product_name"):
        topic_key = blog_topic.lower().replace(" ", "-").replace("_", "-")
        
        fallback = None
        for key, value in FALLBACK_PRODUCTS.items():
            if key in topic_key or topic_key in key:
                fallback = value
                break
        
        if fallback:
            name, features, scenario = fallback
            product_context["product_name"] = name
            product_context["features"] = features
            product_context["scenarios"] = [scenario]
        else:
            # 주제명 기반 제품명
            topic_name = blog_topic.replace("-", " ").replace("_", " ").title()
            product_context["product_name"] = f"{topic_name} Essential Kit"
            product_context["features"] = ["premium quality", "best seller"]
            product_context["scenarios"] = ["home"]
        
        source = "fallback"
    
    # 시각 설명 생성
    visual = build_cinematic_visual(product_context, blog_topic)
    
    print(f"[TOPIC] {blog_topic} → {product_context.get('product_name')} (source: {source})")
    
    return {
        "date": datetime.now().strftime("%Y-%m-%d"),
        "blog_topic": blog_topic,
        "product_name": product_context.get("product_name"),
        "shorts_visual": visual,
        "product_context": product_context,
        "source": source,
    }

def load_shared_topic() -> dict:
    return generate_shared_topic()

if __name__ == "__main__":
    topic = generate_shared_topic()
    print(f"\n📅 날짜: {topic['date']}")
    print(f"📝 블로그: {topic['blog_topic']}")
    print(f"📦 제품: {topic['product_name']}")
    print(f"🎥 Visual: {topic['shorts_visual']}")
    print(f"📊 소스: {topic['source']}")
