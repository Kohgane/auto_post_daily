#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
공통 주제 생성기 - 크롤링 데이터 기반 + 강화된 제품 추출
"""

import os
import sys
import json
import random
import re
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))


# 주제별 기본 제품 (Fallback용)
TOPIC_DEFAULT_PRODUCTS = {
    "k-beauty": [
        ("Hydrating Serum", "luxury glass serum bottle with water droplets, soft pink lighting"),
        ("Sheet Mask", "sheet mask on marble surface, spa atmosphere, relaxing"),
        ("Sunscreen SPF50", "sunscreen tube on beach sand, summer vibes"),
    ],
    "fashion": [
        ("Designer Handbag", "luxury leather handbag on marble table, soft spotlight"),
        ("White Sneakers", "clean white sneakers on floor, urban style"),
        ("Sunglasses", "designer sunglasses reflecting sunset, summer fashion"),
    ],
    "it-tech": [
        ("Wireless Earbuds", "wireless earbuds in charging case, sleek white design, minimal"),
        ("Smartwatch", "smartwatch on wrist showing health data, morning jog"),
        ("Portable Charger", "portable charger powering phone, travel scene"),
    ],
    "tech": [
        ("Wireless Earbuds", "wireless earbuds in charging case, futuristic"),
        ("Smartwatch", "smartwatch displaying notifications, modern desk"),
        ("Laptop Stand", "laptop on ergonomic stand, clean workspace"),
    ],
    "travel": [
        ("Carry-on Suitcase", "sleek hardshell suitcase at airport terminal, sunrise"),
        ("Travel Backpack", "travel backpack on mountain viewpoint, adventure"),
        ("Passport Holder", "leather passport holder with boarding pass, lounge"),
    ],
    "health": [
        ("Fitness Tracker", "fitness tracker on wrist, workout session, gym"),
        ("Massage Gun", "massage gun on athletic body, recovery"),
        ("Water Bottle", "insulated water bottle at gym, hydration"),
    ],
    "coffee": [
        ("Pour Over Set", "pour over coffee dripping into cup, morning light"),
        ("Espresso Machine", "espresso machine brewing, steam rising"),
        ("Travel Tumbler", "insulated tumbler with hot coffee, commute"),
    ],
    "book": [
        ("Bestseller Novel", "book in cozy nook, warm blanket, tea nearby"),
        ("E-Reader", "e-reader displaying book, cafe window, peaceful"),
        ("Book Stand", "wooden book stand holding open book, lamp light"),
    ],
    "music": [
        ("Bluetooth Speaker", "portable speaker at beach party, sunset"),
        ("Over-ear Headphones", "headphones, person lost in music, studio"),
        ("Vinyl Turntable", "vinyl record spinning, warm living room"),
    ],
    "movie": [
        ("4K Projector", "projector showing movie on wall, cinema experience"),
        ("Soundbar", "soundbar under TV, immersive audio, living room"),
        ("Streaming Device", "streaming device connected to TV, cozy couch"),
    ],
    "living": [
        ("Mood Lamp", "warm mood lamp in cozy bedroom, evening"),
        ("Reed Diffuser", "reed diffuser with elegant bottle, fresh scent"),
        ("Indoor Plant", "indoor plant in minimalist pot, natural light"),
    ],
    "photo": [
        ("Mirrorless Camera", "mirrorless camera capturing sunset, photographer"),
        ("Camera Tripod", "tripod holding camera at night, city lights"),
        ("Camera Lens", "camera lens with bokeh background, professional"),
    ],
    "self-improvement": [
        ("Daily Planner", "planner open on desk, productivity, goal setting"),
        ("Smart Notebook", "smart notebook syncing to tablet, digital notes"),
        ("Focus Timer", "focus timer on desk, deep work session"),
    ],
    "blockchain": [
        ("Hardware Wallet", "crypto hardware wallet, secure digital assets"),
    ],
    "economy": [
        ("Wireless Charging Pad", "wireless charging pad on desk, phone charging"),
        ("Monitor Stand", "monitor on ergonomic stand, organized desk"),
    ],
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
                
                # 오늘 날짜 데이터인지 확인 (하루 이내면 OK)
                data_date = data.get("date", "")
                today = datetime.now().strftime("%Y-%m-%d")
                
                if data_date == today:
                    print(f"[TOPIC] 크롤링 데이터 로드: {crawl_file}")
                    return data
                else:
                    print(f"[TOPIC] 크롤링 데이터 날짜 불일치: {data_date} vs {today}")
            except Exception as e:
                print(f"[TOPIC] 크롤링 데이터 로드 실패: {e}")
    
    return {}


def extract_product_from_articles(articles: list, topic: str) -> tuple:
    """기사에서 제품명과 시각적 설명 추출 - 강화된 버전"""
    
    if not articles:
        return None, None
    
    product_keywords = []
    
    for article in articles[:5]:
        title = article.get("title", "")
        text = article.get("text", "") or article.get("description", "") or ""
        combined = f"{title} {text}"
        
        # 패턴 1: "Best X", "Top X Review" 등
        patterns = [
            r"Best\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)",
            r"Top\s+\d+\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)",
            r"([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\s+Review",
            r"New\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)",
            r"([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\s+Guide",
            r"([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\s+Recommendation",
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, title)
            for match in matches:
                if len(match) > 3 and match.lower() not in ["the", "and", "for", "how", "why", "what"]:
                    product_keywords.append(match)
        
        # 패턴 2: 따옴표 안의 제품명
        quoted = re.findall(r'"([^"]+)"', title)
        for q in quoted:
            if 3 < len(q) < 50:
                product_keywords.append(q)
        
        # 패턴 3: 브랜드명 + 제품
        brand_product = re.findall(r"([A-Z][a-z]+)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)", title)
        for bp in brand_product:
            product_keywords.append(f"{bp[0]} {bp[1]}")
    
    # 중복 제거하고 랜덤 선택
    unique_products = list(set(product_keywords))
    
    if unique_products:
        product_name = random.choice(unique_products[:10])
        visual = generate_visual_description(product_name, topic)
        return product_name, visual
    
    return None, None


def extract_product_from_products(products: list, topic: str) -> tuple:
    """products 리스트에서 제품 추출"""
    if not products:
        return None, None
    
    for product in products[:5]:
        name = (
            product.get("name") or 
            product.get("title") or 
            product.get("product") or
            product.get("productName")
        )
        if name and len(name) > 2:
            visual = generate_visual_description(name, topic)
            return name, visual
    
    return None, None


def generate_visual_description(product_name: str, topic: str) -> str:
    """제품명과 주제에 맞는 시각적 설명 생성"""
    
    topic_visuals = {
        "travel": "at airport terminal, sunrise through windows, wanderlust feeling",
        "k-beauty": "on marble surface, water droplets, soft pink studio lighting, spa atmosphere",
        "beauty": "with soft lighting, elegant display, skincare aesthetic",
        "fashion": "on elegant display, soft spotlight, luxury boutique feel",
        "it-tech": "on minimalist desk, blue LED glow, futuristic tech setting",
        "tech": "on clean desk, modern office, sleek design",
        "health": "in gym setting, natural light, fitness motivation",
        "fitness": "workout environment, energy, athletic",
        "book": "in cozy reading corner, warm lamp light, peaceful atmosphere",
        "music": "in studio setting, artistic vibes, sound waves",
        "movie": "home theater setting, dramatic lighting, cinematic feel",
        "coffee": "on cafe table, steam rising, morning light, aromatic",
        "k-cafe": "korean cafe aesthetic, beautiful presentation, cozy interior",
        "living": "in modern living room, natural sunlight, minimalist design",
        "photo": "professional photography setup, creative lighting, artistic",
        "self-improvement": "on organized desk, morning light, productivity vibes",
        "blockchain": "futuristic digital setting, secure, innovative",
        "economy": "professional office, city skyline, business aesthetic",
    }
    
    topic_key = topic.lower().replace(" ", "-").replace("_", "-")
    scene = topic_visuals.get(topic_key, "on elegant white background, soft studio lighting, premium quality")
    
    return f"{product_name} {scene}, high-end commercial style, aspirational"


def get_fallback_product(topic: str) -> tuple:
    """Fallback 제품 가져오기"""
    topic_key = topic.lower().replace(" ", "-").replace("_", "-")
    
    products = TOPIC_DEFAULT_PRODUCTS.get(topic_key, TOPIC_DEFAULT_PRODUCTS.get("it-tech"))
    
    if products:
        product_name, visual = random.choice(products)
        return product_name, visual
    
    return "Premium Product", "elegant product on white background, soft lighting, premium quality"


def generate_shared_topic() -> dict:
    """블로그 + Shorts 공통 주제 생성 (크롤링 기반)"""
    
    blog_topic = get_blog_topic()
    crawl_data = load_crawl_data()
    
    product_name = None
    visual = None
    source = "fallback"
    
    # 1순위: crawl_data의 products 리스트
    if crawl_data:
        products = crawl_data.get("products", [])
        product_name, visual = extract_product_from_products(products, blog_topic)
        if product_name:
            source = "crawl_products"
    
    # 2순위: crawl_data의 articles에서 추출
    if not product_name and crawl_data:
        articles = crawl_data.get("articles", [])
        product_name, visual = extract_product_from_articles(articles, blog_topic)
        if product_name:
            source = "crawl_articles"
    
    # 3순위: 주제별 기본 제품
    if not product_name:
        product_name, visual = get_fallback_product(blog_topic)
        source = "fallback"
    
    print(f"[TOPIC] {blog_topic} → {product_name} (source: {source})")
    
    return {
        "date": datetime.now().strftime("%Y-%m-%d"),
        "blog_topic": blog_topic,
        "product_name": product_name,
        "shorts_visual": visual,
        "source": source,
    }


def load_shared_topic() -> dict:
    """공통 주제 불러오기"""
    return generate_shared_topic()


if __name__ == "__main__":
    topic = generate_shared_topic()
    print(f"📅 날짜: {topic['date']}")
    print(f"📝 블로그: {topic['blog_topic']}")
    print(f"📦 제품: {topic['product_name']}")
    print(f"🎥 Visual: {topic['shorts_visual']}")
    print(f"📊 소스: {topic['source']}")
