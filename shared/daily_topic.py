#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
공통 주제 생성기 v2.1 - print → log 통합
"""

import os
import sys
import json
import re
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

# 로그 버퍼 (shorts/run_daily.py와 공유)
_log_buffer = []

def log(msg: str) -> None:
    """로그 출력 + 버퍼 저장"""
    print(msg)
    _log_buffer.append(msg)

def get_log_buffer() -> list:
    """로그 버퍼 반환"""
    return _log_buffer

def get_blog_topic() -> str:
    try:
        from config.topics import get_today_topic
        topic = get_today_topic()
        log(f"[TOPIC] get_today_topic(): '{topic}'")
        return topic
    except Exception as e:
        log(f"[TOPIC] config.topics 실패: {e}")
        topics = ["k-beauty", "fashion", "it-tech", "travel", "health", "book", "coffee", "music"]
        idx = datetime.now().timetuple().tm_yday % len(topics)
        return topics[idx]

def load_crawl_data() -> dict:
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
                log(f"[TOPIC] 크롤링 로드: {crawl_file.name}")
                log(f"[TOPIC] 크롤링 주제: {data.get('topic', 'unknown')}")
                return data
            except Exception as e:
                log(f"[TOPIC] 로드 실패: {e}")
    
    log("[TOPIC] 크롤링 데이터 없음")
    return {}

def extract_product_context_from_articles(articles: list) -> dict:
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
    
    scenarios = []
    scenario_keywords = {
        "travel": ["airport", "flight", "trip", "travel", "luggage"],
        "office": ["office", "work", "desk", "professional"],
        "outdoor": ["outdoor", "hiking", "camping", "adventure"],
        "gym": ["gym", "workout", "fitness", "exercise"],
        "home": ["home", "living room", "bedroom", "cozy"],
        "studio": ["studio", "music", "audio", "recording"],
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
    name = product_context.get("product_name", "product")
    features = product_context.get("features", [])
    scenarios = product_context.get("scenarios", [])
    
    scene_settings = {
        "travel": "at luxury airport lounge, sunrise through windows, golden light",
        "office": "on minimalist desk, city skyline, morning light",
        "outdoor": "on mountain overlook, epic landscape, golden hour",
        "gym": "in premium fitness studio, dramatic lighting",
        "home": "in Scandinavian living room, soft natural light",
        "cafe": "at artisan coffee shop, steam rising, warm",
        "studio": "in professional music studio, neon lights, artistic",
    }
    
    scene = "on elegant surface with soft studio lighting"
    if scenarios:
        scene = scene_settings.get(scenarios[0], scene)
    
    feature_desc = ""
    if features:
        feature_desc = f", featuring {' and '.join(features[:2])}"
    
    return f"{name}{feature_desc}, {scene}"

# 주제별 Fallback 제품
FALLBACK_PRODUCTS = {
    "it-tech": ("Wireless Bluetooth Earbuds", ["wireless", "bluetooth"], "office"),
    "tech": ("Smart Fitness Watch", ["smartwatch", "fitness"], "office"),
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
    "music": ("Wireless Over-Ear Headphones", ["noise canceling", "hi-fi audio"], "studio"),
    "movie": ("4K HDR Streaming Device", ["HDR", "voice control"], "home"),
    "photo": ("Mirrorless Camera Kit", ["4K video", "compact"], "outdoor"),
    "parenting": ("Smart Baby Monitor Camera", ["night vision", "two-way audio"], "home"),
    "self-improvement": ("Daily Productivity Planner", ["goal tracking", "habit"], "office"),
    "blockchain": ("Hardware Crypto Wallet", ["secure", "offline storage"], "office"),
    "economy": ("Investment Guide Book", ["stocks", "passive income"], "office"),
    "international-affairs": ("World News Digest Book", ["global", "analysis"], "office"),
    "pets": ("Smart Pet Feeder", ["automatic", "app control"], "home"),
}

def generate_shared_topic() -> dict:
    log("[TOPIC] === 주제 생성 시작 ===")
    
    blog_topic = get_blog_topic()
    crawl_data = load_crawl_data()
    
    product_context = {}
    source = "fallback"
    
    # 크롤링 데이터 주제 확인
    if crawl_data:
        crawl_topic = crawl_data.get("topic", "").lower().replace(" ", "-")
        current_topic = blog_topic.lower().replace(" ", "-")
        
        log(f"[TOPIC] 비교: crawl='{crawl_topic}' vs current='{current_topic}'")
        
        # 주제가 일치할 때만 크롤링 데이터 사용
        if crawl_topic == current_topic or crawl_topic in current_topic or current_topic in crawl_topic:
            log(f"[TOPIC] ✓ 주제 일치!")
            articles = crawl_data.get("articles", [])
            products = crawl_data.get("products", [])
            
            if articles:
                product_context = extract_product_context_from_articles(articles)
                if product_context.get("product_name"):
                    source = "crawl_articles"
                    log(f"[TOPIC] 기사추출: {product_context.get('product_name')}")
            
            if products and not product_context.get("product_name"):
                for p in products[:3]:
                    name = p.get("name") or p.get("title") or p.get("product")
                    if name and len(name) > 2:
                        product_context["product_name"] = name
                        source = "crawl_products"
                        log(f"[TOPIC] 제품추출: {name}")
                        break
        else:
            log(f"[TOPIC] ✗ 주제 불일치! Fallback 사용")
    
    # Fallback - 정확한 주제 매칭
    if not product_context.get("product_name"):
        topic_key = blog_topic.lower().replace(" ", "-").replace("_", "-")
        log(f"[FALLBACK] topic_key: '{topic_key}'")
        
        fallback = None
        
        # 1. 정확한 매칭
        if topic_key in FALLBACK_PRODUCTS:
            fallback = FALLBACK_PRODUCTS[topic_key]
            log(f"[FALLBACK] ✓ Exact: {topic_key}")
        
        # 2. 부분 매칭
        if not fallback:
            for key, value in FALLBACK_PRODUCTS.items():
                if key == topic_key:
                    fallback = value
                    log(f"[FALLBACK] ✓ Match: {key}")
                    break
                elif key in topic_key:
                    fallback = value
                    log(f"[FALLBACK] ✓ Partial: {key} in {topic_key}")
                    break
                elif topic_key in key:
                    fallback = value
                    log(f"[FALLBACK] ✓ Partial: {topic_key} in {key}")
                    break
        
        if fallback:
            name, features, scenario = fallback
            product_context["product_name"] = name
            product_context["features"] = features
            product_context["scenarios"] = [scenario]
            log(f"[FALLBACK] Result: {name}")
        else:
            topic_name = blog_topic.replace("-", " ").replace("_", " ").title()
            product_context["product_name"] = f"{topic_name} Essential Kit"
            product_context["features"] = ["premium quality", "best seller"]
            product_context["scenarios"] = ["home"]
            log(f"[FALLBACK] No match: {product_context['product_name']}")
        
        source = "fallback"
    
    visual = build_cinematic_visual(product_context, blog_topic)
    
    log(f"[TOPIC] 최종: {blog_topic} → {product_context.get('product_name')} ({source})")
    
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
