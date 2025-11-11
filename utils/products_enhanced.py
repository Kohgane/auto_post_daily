# -*- coding: utf-8 -*-
"""
Enhanced product recommendation system with intelligent classification.
- Auto-classifies article type (phone, tech, travel, etc.)
- Extracts products from crawler/OG/keywords
- Auto-classifies buttons: "기사보기" for news, "구매하기" for products, "출처" for sources
- Ensures minimum 6 recommendations
"""
import os
import re
import logging
from typing import List, Dict, Optional
from urllib.parse import quote_plus

logger = logging.getLogger(__name__)


# Category-specific product keywords
CATEGORY_PRODUCTS = {
    "phone": ["iphone", "galaxy", "pixel", "oneplus", "xiaomi", "smartphone", "mobile phone", "5g phone"],
    "tech": ["laptop", "monitor", "keyboard", "mouse", "headphones", "ssd", "gpu", "processor", "webcam"],
    "crypto": ["hardware wallet", "ledger", "trezor", "cold wallet", "seed phrase steel"],
    "travel": ["backpack", "luggage", "travel adapter", "neck pillow", "packing cubes", "travel pouch"],
    "photo": ["camera", "lens", "tripod", "sd card", "camera bag", "filter", "gimbal"],
    "fashion": ["sneakers", "jacket", "jeans", "shirt", "watch", "belt", "sunglasses"],
    "kbeauty": ["sunscreen", "serum", "toner", "cream", "cleanser", "mask", "essence"],
    "books": ["book", "ebook reader", "book light", "bookmark", "book stand"],
    "coffee": ["coffee maker", "grinder", "french press", "espresso machine", "coffee beans"],
    "music": ["headphones", "earbuds", "speaker", "amplifier", "turntable", "microphone"],
}


def classify_article_type(crawled_items: List[dict], category: str) -> str:
    """
    Analyze crawled content to determine specific article type.
    E.g., "tech" category might be specifically about "phone", "laptop", etc.
    """
    if not crawled_items:
        return category.lower()
    
    # Combine titles and text for analysis
    combined_text = " ".join([
        item.get("title", "") + " " + (item.get("text", "") or "")[:500]
        for item in crawled_items[:3]
    ]).lower()
    
    # Check for specific product mentions
    product_scores = {}
    for article_type, keywords in CATEGORY_PRODUCTS.items():
        score = sum(1 for kw in keywords if kw in combined_text)
        if score > 0:
            product_scores[article_type] = score
    
    if product_scores:
        # Return the type with highest score
        best_type = max(product_scores, key=product_scores.get)
        logger.info(f"[ARTICLE_TYPE] Classified as '{best_type}' (category: {category})")
        return best_type
    
    logger.info(f"[ARTICLE_TYPE] Using default category '{category}'")
    return category.lower()


def classify_url_type(url: str) -> str:
    """
    Classify URL to determine button text.
    Returns: "기사보기", "구매하기", or "출처"
    """
    if not url:
        return "출처"
    
    url_lower = url.lower()
    
    # Product/shopping domains
    shopping_keywords = [
        "amazon", "coupang", "ebay", "aliexpress", "store", "shop", "buy",
        "product", "item", "/dp/", "/pd/", "cart", "checkout"
    ]
    if any(keyword in url_lower for keyword in shopping_keywords):
        return "구매하기"
    
    # News/article domains
    news_keywords = [
        "news", "article", "blog", "post", "arstechnica", "verge", "techcrunch",
        "wired", "engadget", "cnet", "medium", "blogger", "wordpress"
    ]
    if any(keyword in url_lower for keyword in news_keywords):
        return "기사보기"
    
    # Default
    return "출처"


def extract_product_from_item(item: dict, article_type: str) -> Optional[Dict]:
    """
    Extract product information from a crawled item.
    Returns dict with title, image, url, btn_text, review or None.
    """
    url = item.get("url")
    if not url:
        return None
    
    # Title: prefer product field, fallback to title
    title = item.get("product") or item.get("title") or "Recommended Item"
    
    # Clean title - remove unnecessary prefixes/suffixes
    title = re.sub(r'^(Check out|Read more about|Buy)\s+', '', title, flags=re.IGNORECASE)
    title = re.sub(r'\s*[-|]\s*$', '', title)
    title = title.strip()
    if len(title) > 80:
        title = title[:77] + "..."
    
    # Image
    image = (
        item.get("product_image") or 
        item.get("og_image") or 
        item.get("image") or 
        f"https://source.unsplash.com/640x400/?{quote_plus(article_type + ' ' + title[:30])}"
    )
    
    # Review/description
    review = ""
    if item.get("product_desc"):
        review = item.get("product_desc")[:120]
    elif item.get("text"):
        # Extract first meaningful sentence
        text = re.sub(r'<[^>]+>', '', item.get("text", ""))
        sentences = re.split(r'[.!?]\s+', text)
        for sent in sentences:
            if len(sent) > 30:
                review = sent[:120] + ("..." if len(sent) > 120 else "")
                break
    
    # Button text based on URL
    btn_text = classify_url_type(url)
    
    product_card = {
        "title": title,
        "image": image,
        "url": url,
        "btn_text": btn_text,
        "review": review
    }
    
    logger.debug(f"[PRODUCT_EXTRACT] '{title}' -> {btn_text}")
    return product_card


def generate_keyword_product(keyword: str, article_type: str, prefer_korean: bool = False) -> Dict:
    """
    Generate a product card from a keyword.
    Uses Amazon/Coupang search links.
    """
    # Determine shopping platform
    if prefer_korean or os.getenv("USER_REGION", "").upper() in ("KR", "KOREA"):
        # Coupang for Korean users
        url = f"https://www.coupang.com/np/search?q={quote_plus(keyword)}"
        platform = "Coupang"
    else:
        # Amazon for international users
        amazon_tag = os.getenv("AMAZON_ASSOC_TAG", "")
        tag_param = f"&tag={amazon_tag}" if amazon_tag else ""
        url = f"https://www.amazon.com/s?k={quote_plus(keyword)}{tag_param}"
        platform = "Amazon"
    
    title = keyword.title()
    image = f"https://source.unsplash.com/640x400/?{quote_plus(keyword + ' product')}"
    btn_text = "구매하기"
    review = f"{platform}에서 '{keyword}' 관련 제품을 찾아보세요." if prefer_korean else f"Find {keyword} on {platform}"
    
    return {
        "title": title,
        "image": image,
        "url": url,
        "btn_text": btn_text,
        "review": review
    }


def generate_product_recommendations(
    crawled_items: List[dict],
    category: str,
    min_count: int = 6,
    max_count: int = 6
) -> List[Dict]:
    """
    Generate comprehensive product recommendations.
    
    Strategy:
    1. Extract products from crawled items
    2. Add keyword-based products for the article type
    3. Ensure minimum count with source fallbacks
    4. Return exactly min_count to max_count items
    """
    recommendations = []
    
    # Determine article type
    article_type = classify_article_type(crawled_items, category)
    
    # Step 1: Extract from crawled items
    for item in crawled_items:
        if len(recommendations) >= max_count:
            break
        
        product = extract_product_from_item(item, article_type)
        if product:
            recommendations.append(product)
    
    logger.info(f"[PRODUCTS] Extracted {len(recommendations)} from crawled items")
    
    # Step 2: Add keyword-based products if needed
    if len(recommendations) < min_count:
        keywords = CATEGORY_PRODUCTS.get(article_type, CATEGORY_PRODUCTS.get(category, []))
        prefer_korean = os.getenv("USER_REGION", "").upper() in ("KR", "KOREA")
        
        # Shuffle keywords for variety
        import random
        shuffled = keywords.copy()
        random.shuffle(shuffled)
        
        for keyword in shuffled[:min_count]:
            if len(recommendations) >= max_count:
                break
            
            product = generate_keyword_product(keyword, article_type, prefer_korean)
            recommendations.append(product)
        
        logger.info(f"[PRODUCTS] Added {len(recommendations) - len([p for p in recommendations if p.get('url') in [i.get('url') for i in crawled_items]])} keyword-based products")
    
    # Step 3: Final check - ensure we have at least min_count
    while len(recommendations) < min_count:
        # Add generic fallback
        idx = len(recommendations) + 1
        recommendations.append({
            "title": f"Related Article {idx}",
            "image": f"https://source.unsplash.com/640x400/?{quote_plus(category + ' news')}",
            "url": crawled_items[0].get("url") if crawled_items else "#",
            "btn_text": "기사보기",
            "review": "관련 기사를 확인해보세요."
        })
    
    # Return exactly the requested count
    final_recommendations = recommendations[:max_count]
    
    logger.info(f"[PRODUCTS] Final count: {len(final_recommendations)} recommendations")
    logger.info(f"[PRODUCTS] Button types: " + ", ".join([f"{r['btn_text']}({r['title'][:20]})" for r in final_recommendations[:3]]))
    
    return final_recommendations
