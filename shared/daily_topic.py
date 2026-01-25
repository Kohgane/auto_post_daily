#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
공통 주제 생성기 - 크롤링 데이터 기반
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
    crawl_file = Path("artifacts/daily_crawl.json")
    
    if crawl_file.exists():
        try:
            with open(crawl_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            
            # 오늘 날짜 데이터인지 확인
            if data.get("date") == datetime.now().strftime("%Y-%m-%d"):
                print(f"[TOPIC] 크롤링 데이터 로드: {len(data.get('articles', []))} articles")
                return data
        except Exception as e:
            print(f"[TOPIC] 크롤링 데이터 로드 실패: {e}")
    
    return {}

def extract_product_from_articles(articles: list, topic: str) -> tuple:
    """기사에서 제품명과 시각적 설명 추출"""
    
    if not articles:
        return None, None
    
    # 기사 제목들에서 제품 키워드 추출
    product_keywords = []
    
    for article in articles[:5]:
        title = article.get("title", "")
        text = article.get("text", "") or article.get("description", "")
        
        # 제품명 패턴 추출 (영어)
        # "Best X", "Top X", "New X", "X Review" 등
        patterns = [
            r"Best\s+(\w+(?:\s+\w+)?)",
            r"Top\s+\d+\s+(\w+(?:\s+\w+)?)",
            r"New\s+(\w+(?:\s+\w+)?)",
            r"(\w+(?:\s+\w+)?)\s+Review",
            r"(\w+(?:\s+\w+)?)\s+Guide",
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, title, re.IGNORECASE)
            product_keywords.extend(matches)
    
    # 중복 제거하고 랜덤 선택
    if product_keywords:
        product_name = random.choice(list(set(product_keywords)))
    else:
        # Fallback: 첫 번째 기사 제목에서 핵심 단어 추출
        first_title = articles[0].get("title", "product")
        words = first_title.split()[:3]
        product_name = " ".join(words)
    
    # 시각적 설명 생성
    visual = generate_visual_description(product_name, topic)
    
    return product_name, visual

def generate_visual_description(product_name: str, topic: str) -> str:
    """제품명과 주제에 맞는 시각적 설명 생성"""
    
    topic_visuals = {
        "travel": "at airport terminal, sunrise through windows, wanderlust feeling",
        "k-beauty": "on marble surface, water droplets, soft pink studio lighting",
        "fashion": "on elegant display, soft spotlight, luxury boutique",
        "it-tech": "on minimalist desk, blue LED glow, futuristic setting",
        "health": "in gym setting, natural light, fitness motivation",
        "book": "in cozy reading corner, warm lamp light, peaceful",
        "music": "in studio setting, sound waves, artistic vibes",
        "movie": "home theater setting, dramatic lighting, cinematic",
        "coffee": "on cafe table, steam rising, morning light",
        "living": "in modern living room, natural sunlight, minimalist",
        "photo": "professional photography setup, creative lighting",
    }
    
    topic_key = topic.lower().replace(" ", "-").replace("_", "-")
    scene = topic_visuals.get(topic_key, "on elegant white background, soft studio lighting")
    
    return f"{product_name} {scene}, premium quality, high-end commercial style"


def generate_shared_topic() -> dict:
    """블로그 + Shorts 공통 주제 생성 (크롤링 기반)"""
    
    blog_topic = get_blog_topic()
    crawl_data = load_crawl_data()
    
    # 크롤링 데이터에서 제품 추출
    articles = crawl_data.get("articles", [])
    products = crawl_data.get("products", [])
    
    product_name = None
    visual = None
    
    # 1순위: products 리스트에서 추출
    if products:
        product = random.choice(products[:5])
        product_name = product.get("name") or product.get("title") or product.get("product")
        if product_name:
            visual = generate_visual_description(product_name, blog_topic)
    
    # 2순위: articles에서 제품 키워드 추출
    if not product_name and articles:
        product_name, visual = extract_product_from_articles(articles, blog_topic)
    
    # 3순위: 기본값
    if not product_name:
        fallback_products = {
            "travel": "Travel Backpack",
            "k-beauty": "Skincare Serum",
            "fashion": "Designer Bag",
            "it-tech": "Wireless Earbuds",
            "health": "Fitness Tracker",
            "book": "Bestseller Book",
            "music": "Bluetooth Speaker",
            "coffee": "Coffee Maker",
        }
        topic_key = blog_topic.lower().replace(" ", "-")
        product_name = fallback_products.get(topic_key, "Premium Product")
        visual = generate_visual_description(product_name, blog_topic)
    
    return {
        "date": datetime.now().strftime("%Y-%m-%d"),
        "blog_topic": blog_topic,
        "product_name": product_name,
        "shorts_visual": visual,
        "source": "crawl" if crawl_data else "fallback",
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
