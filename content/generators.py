# -*- coding: utf-8 -*-
import os, re, logging, random, base64, json, urllib.parse
from datetime import datetime
from typing import List, Dict, Tuple
from bs4 import BeautifulSoup as BS
from jinja2 import Environment, FileSystemLoader

# Import enhanced modules
from utils.summarize_enhanced import generate_summary_with_fallback, enrich_content_sections
from utils.images_enhanced import select_hero_image, extract_content_images
from utils.products_enhanced import generate_product_recommendations

TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), "templates")
env = Environment(loader=FileSystemLoader(TEMPLATE_DIR))
logger = logging.getLogger("generators")
logger.setLevel(os.getenv("LOG_LEVEL", "INFO"))

def _textify(html):
    try: return BS(html or "", "html.parser").get_text(" ", strip=True)
    except Exception: return html or ""


def extract_keywords(crawled_items: list, max_keywords: int = 8) -> list:
    """Extract relevant keywords from crawled content."""
    all_text = " ".join([
        item.get("title", "") + " " + (item.get("text", "") or "")[:500]
        for item in crawled_items
    ])
    
    # Simple keyword extraction
    words = re.findall(r'\b[A-Za-z]{4,}\b', all_text.lower())
    
    # Stop words to exclude
    stop_words = set(['this', 'that', 'with', 'from', 'have', 'more', 'will', 'been', 'said', 'they'])
    
    # Count word frequency
    word_freq = {}
    for word in words:
        if word not in stop_words:
            word_freq[word] = word_freq.get(word, 0) + 1
    
    # Sort by frequency and return top keywords
    sorted_words = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)
    keywords = [word for word, _ in sorted_words[:max_keywords]]
    
    logger.debug(f"[KEYWORDS] Extracted: {keywords}")
    return keywords

def build_cards(crawled: list, limit: int = 6) -> list:
    """
    Build recommendation cards from crawled items.
    Returns list of card dicts with guaranteed minimum of 'limit' cards.
    """
    cards = []
    product_count = 0
    article_count = 0
    source_count = 0
    
    for it in crawled:
        title = it.get("product") or it.get("title") or "추천 항목"
        image = it.get("image") or it.get("og_image") or "https://via.placeholder.com/220x160?text=No+Image"
        url = it.get("url")
        
        # Ensure image has valid URL
        if not image or not (image.startswith("http://") or image.startswith("https://")):
            image = "https://via.placeholder.com/220x160?text=No+Image"
        
        btn_text = classify_link(url)
        
        # Count by type
        if btn_text == "구매하기":
            product_count += 1
        elif btn_text == "기사보기":
            article_count += 1
        else:
            source_count += 1
        
        # Extract review text (first 90 chars)
        review_text = it.get("product_desc") or it.get("text") or it.get("html") or ""
        review = _textify(review_text)[:90]
        
        cards.append({
            "title": title[:100],  # Limit title length
            "image": image,
            "url": url,
            "btn_text": btn_text,
            "review": review
        })
    
    # Ensure minimum cards with placeholders
    while len(cards) < limit:
        cards.append({
            "title": "추천 콘텐츠",
            "image": "https://via.placeholder.com/220x160?text=Content",
            "url": None,
            "btn_text": "기사보기",
            "review": ""
        })
        article_count += 1
    
    logger.info(f"[CARDS] Total={len(cards[:limit])}, Product={product_count}, Article={article_count}, Source={source_count}")
    
    return cards[:limit]

def build_sections(crawled: list, min_chars: int = 1200) -> tuple:
    """
    Build content sections with guaranteed minimum character count.
    Returns (sections_html, total_chars, enrichment_log) tuple.
    """
    all_texts = []
    for it in crawled:
        text = _textify(it.get("text") or it.get("html") or "")
        if text:
            all_texts.append(text)
    
    all_text = "\n\n".join(all_texts)
    total_chars = len(all_text)
    enrichment_log = []
    
    if FEATURE_ENRICH_SECTIONS and total_chars < min_chars:
        enrichment_log.append(f"Initial chars: {total_chars}, target: {min_chars}")
        
        # Augment by repeating bullet summaries
        attempts = 0
        while total_chars < min_chars and attempts < 3:
            for it in crawled[:5]:  # Use first 5 items
                text = _textify(it.get("text") or it.get("html") or "")
                if text:
                    bullet = f"• {text[:200]}...\n"
                    all_text += "\n" + bullet
                    total_chars = len(all_text)
                    if total_chars >= min_chars:
                        break
            attempts += 1
        
        enrichment_log.append(f"After enrichment: {total_chars} chars, attempts: {attempts}")
    
    return (all_text, total_chars, enrichment_log)

def build_post(category: str, cfg: dict):
    """
    Build a comprehensive blog post with enhanced features:
    - Guaranteed Korean summary
    - Rich content sections (1200+ chars each)
    - Intelligent product recommendations (minimum 6)
    - Proper hero image selection
    - Comprehensive logging
    """
    cat = (category or "auto").strip().lower()
    logger.info(f"[BUILD_POST] ========== Starting build for category: {cat} ==========")
    
    try:
        from crawler.generic_crawler import crawl_sources as _crawl  # type: ignore
    except Exception:
        def _crawl(x): return []
    
    # Crawl sources
    crawled = _crawl(cat) or []
    logger.info(f"[BUILD_POST] Crawled {len(crawled)} sources")
    
    if not crawled:
        logger.warning("[BUILD_POST] No crawled content available, using fallback")
        crawled = [{
            "title": f"Latest {cat.title()} News",
            "text": f"Explore the latest developments in {cat}.",
            "url": "#",
            "image": f"https://source.unsplash.com/1600x900/?{cat}"
        }]
    
    # Extract main title
    main_title = crawled[0].get("title") if crawled else f"뉴스 기사: {cat.title()}"
    logger.info(f"[BUILD_POST] Main title: {main_title}")
    
    # Generate summaries with guaranteed Korean output
    summary_en, summary_kr = generate_summary_with_fallback(
        crawled, 
        min_chars=1200, 
        target_sentences=8
    )
    logger.info(f"[BUILD_POST] Summary EN: {len(summary_en)} chars")
    logger.info(f"[BUILD_POST] Summary KR: {len(summary_kr)} chars")
    logger.info(f"[BUILD_POST] Summary KR preview: {summary_kr[:100]}...")
    
    # Create rich content sections
    content_sections = enrich_content_sections(crawled, min_sections=3)
    total_content_chars = sum(s.get("char_count", 0) for s in content_sections)
    logger.info(f"[BUILD_POST] Created {len(content_sections)} content sections, total {total_content_chars} chars")
    
    # Extract keywords for image selection
    keywords = extract_keywords(crawled, max_keywords=8)
    
    # Select hero image with proper fallback
    hero_image_url = select_hero_image(crawled, category=cat, keywords=keywords)
    logger.info(f"[BUILD_POST] Hero image: {hero_image_url}")
    
    # Generate product recommendations
    product_cards = generate_product_recommendations(
        crawled,
        category=cat,
        min_count=6,
        max_count=6
    )
    logger.info(f"[BUILD_POST] Generated {len(product_cards)} product recommendations")
    for idx, card in enumerate(product_cards[:3]):
        logger.info(f"[BUILD_POST]   Card {idx+1}: {card['title'][:40]} -> {card['btn_text']}")
    
    # Extract content images
    content_images = extract_content_images(crawled, max_images=5)
    logger.info(f"[BUILD_POST] Extracted {len(content_images)} content images")
    
    # Render template
    post_url = (cfg or {}).get("post_url")
    hero_click = os.getenv("WP_HERO_CLICK", "true").lower() == "true"

    html_out = env.get_template("base.html").render(
        title=main_title,
        category=cat,
        date_str=datetime.now().strftime("%Y-%m-%d"),
        hero_image_url=hero_url,
        hero_click=hero_click,
        summary_en=summary_en,
        summary_kr=summary_kr,
        content_sections=content_sections,
        product_cards=product_cards,
        content_images=content_images,
        post_url=post_url
    )
    
    logger.info(f"[BUILD_POST] ========== Build complete ==========")
    logger.info(f"[BUILD_POST] Final stats:")
    logger.info(f"[BUILD_POST]   - Title: {main_title}")
    logger.info(f"[BUILD_POST]   - Hero image: {hero_image_url[:60]}...")
    logger.info(f"[BUILD_POST]   - Summary EN: {len(summary_en)} chars")
    logger.info(f"[BUILD_POST]   - Summary KR: {len(summary_kr)} chars")
    logger.info(f"[BUILD_POST]   - Content sections: {len(content_sections)}")
    logger.info(f"[BUILD_POST]   - Total content: {total_content_chars} chars")
    logger.info(f"[BUILD_POST]   - Product cards: {len(product_cards)}")
    logger.info(f"[BUILD_POST]   - Content images: {len(content_images)}")
    
    return {
        "title": main_title,
        "html": html_out,
        "hero_image_url": hero_url,
        "product_cards": cards,
        "summary_en": summary_en,
        "summary_kr": summary_kr,
        "content_sections": content_sections,
        "content_images": content_images,
        "post_url": post_url,
        "stats": {
            "crawled_count": len(crawled),
            "summary_en_length": len(summary_en),
            "summary_kr_length": len(summary_kr),
            "content_sections": len(content_sections),
            "total_content_chars": total_content_chars,
            "product_count": len(product_cards),
            "content_images_count": len(content_images),
        }
    }
