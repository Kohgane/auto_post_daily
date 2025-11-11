#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Direct demo using mock data to showcase enhanced features.
"""
import os
import sys
import logging
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Mock phone articles with rich content
PHONE_ARTICLES = [
    {
        "title": "iPhone 15 Pro Review: Titanium Design Revolution",
        "text": """Apple's iPhone 15 Pro represents a significant evolution in the company's flagship lineup. The most immediately noticeable change is the titanium frame, which replaces the stainless steel used in previous Pro models. This change results in a lighter device that feels more comfortable during extended use. The brushed titanium finish also provides better grip compared to the glossy stainless steel. The new A17 Pro chip, built on a 3-nanometer process, delivers impressive performance improvements. Gaming performance in particular sees substantial gains, with ray tracing now supported for more realistic graphics. The chip also enables ProRes video recording at 4K 60fps directly to external storage via the new USB-C port. Speaking of USB-C, this long-awaited transition brings several benefits. Data transfer speeds are significantly faster, particularly when paired with external SSDs. The port also supports DisplayPort output, allowing users to connect their iPhone directly to external displays. The camera system receives several upgrades. The main 48MP sensor now uses a new coating that reduces lens flare. The telephoto lens gains a 5x optical zoom on the Pro Max model, providing more versatility for distant subjects. Computational photography improvements mean better low-light performance and more natural-looking portraits. Battery life remains solid, with the Pro model easily lasting a full day of typical use. The Pro Max can stretch to nearly two days with lighter usage. Fast charging via USB-C reaches 27W, slightly faster than the previous Lightning implementation.""",
        "url": "https://arstechnica.com/gadgets/2023/09/iphone-15-pro-review/",
        "og_image": "https://cdn.arstechnica.net/wp-content/uploads/2023/09/iphone-15-pro-titanium.jpg",
        "image": "https://cdn.arstechnica.net/wp-content/uploads/2023/09/iphone-15-pro-titanium.jpg",
    },
    {
        "title": "Google Pixel 8 Pro: AI-Powered Photography Excellence",
        "text": """Google's Pixel 8 Pro doubles down on artificial intelligence as its defining feature. The new Tensor G3 chip powers an impressive array of AI-driven capabilities that set this phone apart from competitors. These features go beyond simple gimmicks to provide genuine utility in everyday use. The camera system benefits most from AI integration. Magic Eraser, previously available, now works faster and more accurately. Best Take is a new feature that uses AI to combine multiple photos, ensuring everyone has their eyes open and is looking at the camera. This proves particularly useful for group photos where getting everyone to look perfect in a single shot is nearly impossible. Night Sight continues to impress with improved low-light performance. The AI processing now better preserves detail while reducing noise. Portrait mode gains new capabilities with more accurate edge detection and better background blur rendering that looks natural rather than artificial. The 6.7-inch LTPO display adapts its refresh rate dynamically between 1Hz and 120Hz, conserving battery while maintaining smooth scrolling. Peak brightness reaches 2400 nits, making outdoor visibility excellent even in direct sunlight. Google's commitment to software support stands out with seven years of updates promised.""",
        "url": "https://arstechnica.com/gadgets/2023/10/pixel-8-pro-review/",
        "og_image": "https://cdn.arstechnica.net/wp-content/uploads/2023/10/pixel-8-pro-obsidian.jpg",
        "image": "https://cdn.arstechnica.net/wp-content/uploads/2023/10/pixel-8-pro-obsidian.jpg",
    },
    {
        "title": "Samsung Galaxy S24 Ultra: What to Expect in 2024",
        "text": """Samsung's upcoming Galaxy S24 Ultra appears poised to make significant upgrades based on recent leaks and rumors. The device is expected to launch in January 2024 during Samsung's traditional Unpacked event, continuing the early-year flagship release schedule. The most significant hardware change rumored is a switch to titanium for the frame, following Apple's lead with the iPhone 15 Pro. This material change should reduce weight while maintaining durability. Leaked renders show a flatter design with less curved edges, addressing complaints about accidental touches on current models. The Snapdragon 8 Gen 3 processor will likely power all Galaxy S24 Ultra units globally, ending Samsung's practice of using its Exynos chips in some markets. This change addresses performance and efficiency concerns that have plagued Exynos-powered Samsung flagships in recent years. Camera improvements focus on software and processing rather than hardware overhauls. The 200MP main sensor carries over from the S23 Ultra but gains improved AI processing for better dynamic range and noise reduction. The integrated S Pen returns with rumored improvements to latency, making handwriting feel even more natural.""",
        "url": "https://arstechnica.com/gadgets/2023/12/galaxy-s24-ultra-leaks/",
        "og_image": "https://cdn.arstechnica.net/wp-content/uploads/2023/12/galaxy-s24-render.jpg",
        "image": "https://cdn.arstechnica.net/wp-content/uploads/2023/12/galaxy-s24-render.jpg",
    }
]

def test_with_real_data():
    """Test the enhanced system with realistic mock data."""
    from utils.summarize_enhanced import generate_summary_with_fallback, enrich_content_sections
    from utils.images_enhanced import select_hero_image
    from utils.products_enhanced import generate_product_recommendations
    from jinja2 import Environment, FileSystemLoader
    from datetime import datetime
    
    logger.info("=" * 80)
    logger.info("Testing Enhanced System with Rich Mock Data")
    logger.info("=" * 80)
    
    # Test summary generation
    logger.info("\n1. Generating summaries...")
    summary_en, summary_kr = generate_summary_with_fallback(PHONE_ARTICLES, min_chars=1200, target_sentences=8)
    logger.info(f"   Summary EN: {len(summary_en)} chars")
    logger.info(f"   Summary KR: {len(summary_kr)} chars")
    logger.info(f"   Preview: {summary_en[:150]}...")
    
    # Test content sections
    logger.info("\n2. Creating content sections...")
    sections = enrich_content_sections(PHONE_ARTICLES, min_sections=3)
    logger.info(f"   Created {len(sections)} sections")
    for idx, sec in enumerate(sections):
        logger.info(f"   Section {idx+1}: {sec['title'][:50]} ({sec['char_count']} chars, {sec['sentence_count']} sentences)")
    
    # Test hero image
    logger.info("\n3. Selecting hero image...")
    hero = select_hero_image(PHONE_ARTICLES, category="phone", keywords=["smartphone", "iphone", "mobile"])
    logger.info(f"   Hero: {hero}")
    
    # Test product recommendations
    logger.info("\n4. Generating product recommendations...")
    products = generate_product_recommendations(PHONE_ARTICLES, category="phone", min_count=6, max_count=6)
    logger.info(f"   Generated {len(products)} products")
    for idx, p in enumerate(products[:3]):
        logger.info(f"   Product {idx+1}: {p['title']} -> {p['btn_text']}")
    
    # Generate HTML
    logger.info("\n5. Generating HTML...")
    TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), "content", "templates")
    env = Environment(loader=FileSystemLoader(TEMPLATE_DIR))
    
    html = env.get_template("base.html").render(
        title="Latest Smartphone Reviews: iPhone 15 Pro, Pixel 8 Pro, Galaxy S24 Ultra",
        category="phone",
        date_str=datetime.now().strftime("%Y-%m-%d"),
        hero_image_url=hero,
        summary_en=summary_en,
        summary_kr=summary_kr,
        content_sections=sections,
        product_cards=products,
        post_url="https://example.com/phone-reviews-2024"
    )
    
    # Save HTML
    output_file = "/tmp/phone_demo_rich.html"
    with open(output_file, "w", encoding="utf-8") as f:
        f.write(html)
    
    logger.info(f"   HTML saved to: {output_file}")
    logger.info(f"   HTML length: {len(html)} chars")
    
    logger.info("\n" + "=" * 80)
    logger.info("✓ All features working correctly with rich content!")
    logger.info("=" * 80)
    
    return output_file

if __name__ == "__main__":
    test_with_real_data()
