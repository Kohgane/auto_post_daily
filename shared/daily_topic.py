#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
공통 주제 생성기 v2.2 - 시각적 설명 강화
"""

import os
import sys
import json
import re
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

_log_buffer = []

def log(msg: str) -> None:
    print(msg)
    _log_buffer.append(msg)

def get_log_buffer() -> list:
    return _log_buffer

def get_blog_topic() -> str:
    # 환경변수 CATEGORY가 있으면 우선 사용
    category = os.getenv("CATEGORY", "").strip()
    if category and category != "auto":
        log(f"[TOPIC] Using CATEGORY env: {category}")
        return category
    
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
        r'(wireless|bluetooth|portable|rechargeable|waterproof|compact)',
        r'(noise[\s\-]?canceling|long[\s\-]?battery)',
        r'(premium|luxury|professional|sleek|modern)',
    ]
    
    for pattern in feature_patterns:
        matches = re.findall(pattern, all_text_lower, re.IGNORECASE)
        features.extend([m.strip() for m in matches if m])
    
    return {
        "product_name": product_name,
        "features": list(set(features))[:5],
    }


# 주제별 Fallback 제품 (이름, 특징, 시나리오, 시각적 설명)
FALLBACK_PRODUCTS = {
    # IT/테크
    "it-tech": (
        "Wireless Bluetooth Earbuds",
        ["wireless", "bluetooth"],
        "office",
        "true wireless earbuds in white charging case, small bluetooth earphones, modern minimalist design"
    ),
    "tech": (
        "Smart Fitness Watch",
        ["smartwatch", "fitness"],
        "office",
        "smartwatch on human wrist showing digital display, round smart watch with health data on screen"
    ),
    
    # 건강/운동
    "health": (
        "Smart Fitness Tracker Band",
        ["heart rate", "sleep tracking"],
        "gym",
        "slim fitness band on human wrist, activity tracker with small LED display showing heart rate"
    ),
    "fitness": (
        "Smart Fitness Tracker Band",
        ["workout", "calories"],
        "gym",
        "fitness tracker band on athletic wrist, slim black band with digital display, gym environment"
    ),
    
    # 음악
    "music": (
        "Wireless Over-Ear Headphones",
        ["noise canceling", "hi-fi audio"],
        "studio",
        "large over-ear headphones with cushioned earpads on human head, premium black headphones, person listening to music eyes closed"
    ),
    
    # 영화
    "movie": (
        "4K Streaming Device",
        ["HDR", "voice control"],
        "home",
        "small black streaming stick plugged into TV HDMI port, remote control nearby, living room TV setup"
    ),
    
    # 여행
    "travel": (
        "Carry-on Spinner Luggage",
        ["lightweight", "durable"],
        "travel",
        "hardshell rolling suitcase at airport terminal, carry-on luggage with extended handle, travel scene"
    ),
    
    # 뷰티
    "k-beauty": (
        "Korean Skincare Serum Set",
        ["hydrating", "brightening"],
        "home",
        "glass dropper serum bottle with golden liquid, skincare product on marble surface, soft pink lighting"
    ),
    "beauty": (
        "Skincare Essentials Set",
        ["moisturizing", "anti-aging"],
        "home",
        "skincare bottles and jars arranged on bathroom counter, cream and serum products, spa atmosphere"
    ),
    
    # 패션
    "fashion": (
        "Leather Crossbody Bag",
        ["genuine leather", "compact"],
        "travel",
        "small leather crossbody bag on shoulder, brown leather purse with strap, urban street style"
    ),
    
    # 커피
    "coffee": (
        "Pour Over Coffee Maker Set",
        ["manual brew", "ceramic"],
        "cafe",
        "ceramic pour over dripper with coffee dripping into glass carafe, steam rising, morning light"
    ),
    "k-cafe": (
        "Artisan Coffee Dripper",
        ["hand drip", "design"],
        "cafe",
        "aesthetic coffee dripper on wooden stand, hot water pouring over coffee grounds, cafe setting"
    ),
    
    # 책
    "book": (
        "Bestseller Novel Hardcover",
        ["fiction", "award-winning"],
        "home",
        "hardcover book with beautiful cover in cozy reading nook, book next to warm tea cup, soft lamp light"
    ),
    
    # 리빙
    "living": (
        "Minimalist LED Desk Lamp",
        ["dimmable", "USB charging"],
        "office",
        "sleek modern desk lamp illuminating workspace, adjustable LED lamp on clean desk, warm light"
    ),
    
    # 사진
    "photo": (
        "Mirrorless Camera Kit",
        ["4K video", "compact"],
        "outdoor",
        "mirrorless camera with lens, photographer holding camera, capturing beautiful landscape"
    ),
    
    # 육아
    "parenting": (
        "Smart Baby Monitor Camera",
        ["night vision", "two-way audio"],
        "home",
        "baby monitor camera on shelf overlooking crib, small white camera with lens, nursery room"
    ),
    
    # 자기계발
    "self-improvement": (
        "Daily Productivity Planner",
        ["goal tracking", "habit"],
        "office",
        "open planner notebook on desk with pen, organized daily schedule pages, morning planning routine"
    ),
    
    # 블록체인
    "blockchain": (
        "Hardware Crypto Wallet",
        ["secure", "offline storage"],
        "office",
        "small hardware wallet device similar to USB drive, crypto cold storage device on desk"
    ),
    
    # 경제
    "economy": (
        "Investment Guide Book",
        ["stocks", "passive income"],
        "office",
        "finance book on executive desk, investment guide next to laptop, professional office setting"
    ),
    
    # 반려동물
    "pets": (
        "Smart Pet Feeder",
        ["automatic", "app control"],
        "home",
        "automatic pet food dispenser, white smart feeder with food bowl, cat or dog approaching"
    ),
    
    # 국제
    "international-affairs": (
        "World News Digest Book",
        ["global", "analysis"],
        "office",
        "world affairs book on desk with globe nearby, international news publication"
    ),
}


def build_cinematic_visual(product_context: dict, topic: str, visual_desc: str = "") -> str:
    """시각적 설명 생성"""
    name = product_context.get("product_name", "product")
    features = product_context.get("features", [])
    
    # visual_desc가 있으면 그대로 사용
    if visual_desc:
        return visual_desc
    
    # 없으면 기본 생성
    feature_desc = ""
    if features:
        feature_desc = f", {' and '.join(features[:2])}"
    
    return f"{name}{feature_desc}, premium product photography, soft studio lighting"


def generate_shared_topic() -> dict:
    log("[TOPIC] === 주제 생성 시작 ===")
    
    blog_topic = get_blog_topic()
    crawl_data = load_crawl_data()
    
    product_context = {}
    visual_desc = ""
    source = "fallback"
    
    # 크롤링 데이터에서 추출 시도
    if crawl_data:
        crawl_topic = crawl_data.get("topic", "").lower().replace(" ", "-")
        current_topic = blog_topic.lower().replace(" ", "-")
        
        if crawl_topic == current_topic:
            log(f"[TOPIC] ✓ 주제 일치!")
            articles = crawl_data.get("articles", [])
            if articles:
                product_context = extract_product_context_from_articles(articles)
                if product_context.get("product_name"):
                    source = "crawl_articles"
                    log(f"[TOPIC] 기사추출: {product_context.get('product_name')}")
        else:
            log(f"[TOPIC] ✗ 주제 불일치: {crawl_topic} vs {current_topic}")
    
    # Fallback
    if not product_context.get("product_name"):
        topic_key = blog_topic.lower().replace(" ", "-").replace("_", "-")
        log(f"[FALLBACK] topic_key: '{topic_key}'")
        
        fallback = None
        
        # 정확한 매칭
        if topic_key in FALLBACK_PRODUCTS:
            fallback = FALLBACK_PRODUCTS[topic_key]
            log(f"[FALLBACK] ✓ Exact: {topic_key}")
        
        # 부분 매칭
        if not fallback:
            for key, value in FALLBACK_PRODUCTS.items():
                if key in topic_key or topic_key in key:
                    fallback = value
                    log(f"[FALLBACK] ✓ Partial: {key}")
                    break
        
        if fallback:
            # 4개 요소: (이름, 특징, 시나리오, 시각적설명)
            if len(fallback) >= 4:
                name, features, scenario, visual_desc = fallback
            else:
                name, features, scenario = fallback
                visual_desc = ""
            
            product_context["product_name"] = name
            product_context["features"] = features
            product_context["scenarios"] = [scenario]
            log(f"[FALLBACK] Result: {name}")
        else:
            topic_name = blog_topic.replace("-", " ").title()
            product_context["product_name"] = f"{topic_name} Essential Kit"
            product_context["features"] = ["premium", "bestseller"]
            log(f"[FALLBACK] No match: {product_context['product_name']}")
        
        source = "fallback"
    
    # 시각적 설명 생성
    visual = build_cinematic_visual(product_context, blog_topic, visual_desc)
    
    log(f"[TOPIC] 최종: {blog_topic} → {product_context.get('product_name')} ({source})")
    log(f"[TOPIC] Visual: {visual[:50]}...")
    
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
