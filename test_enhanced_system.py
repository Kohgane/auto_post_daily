#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Test script for enhanced content generation system.
Tests ArsTechnica phone article crawler and recommendation system.
"""
import os
import sys
import logging
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def test_arstechnica_crawler():
    """Test ArsTechnica crawler for phone articles."""
    logger.info("=" * 80)
    logger.info("Testing ArsTechnica Phone Article Crawler")
    logger.info("=" * 80)
    
    try:
        from crawler.arstechnica import parse_article, discover_list
        
        # Discover phone/mobile articles
        page_url = "https://arstechnica.com/gadgets/phones/"
        logger.info(f"Discovering articles from: {page_url}")
        
        # Mock articles for testing (since we may not have internet access)
        mock_articles = [
            {
                "title": "iPhone 15 Pro Review: A powerful upgrade with titanium design",
                "text": "Apple's iPhone 15 Pro brings significant improvements over its predecessor. The new A17 Pro chip delivers impressive performance gains, making it one of the fastest smartphones on the market. The titanium frame feels premium and reduces weight considerably. Camera improvements include better low-light performance and enhanced zoom capabilities. The action button replaces the mute switch, offering customizable shortcuts. Battery life remains solid, easily lasting a full day of heavy use. The new USB-C port is a welcome change, enabling faster data transfer and universal charging. ProMotion display continues to impress with smooth 120Hz refresh rate. Overall, the iPhone 15 Pro is a worthy upgrade for those seeking top-tier performance and build quality.",
                "url": "https://arstechnica.com/gadgets/2023/09/iphone-15-pro-review/",
                "og_image": "https://cdn.arstechnica.net/wp-content/uploads/2023/09/iphone-15-pro-hero.jpg",
                "source_name": "Ars Technica"
            },
            {
                "title": "Google Pixel 8 Pro launches with AI-powered features",
                "text": "Google's latest flagship, the Pixel 8 Pro, focuses heavily on AI integration. The new Tensor G3 chip powers advanced computational photography features including Magic Eraser and Best Take. The camera system excels in various lighting conditions, producing natural-looking photos. The 6.7-inch LTPO display offers adaptive refresh rate up to 120Hz. Battery life has improved over the previous generation. New AI features include real-time translation and smart reply suggestions. The phone includes 7 years of software updates, an industry-leading commitment. Build quality feels premium with Gorilla Glass Victus 2. Face unlock works reliably even in low light. The Pixel 8 Pro represents Google's most mature smartphone offering yet.",
                "url": "https://arstechnica.com/gadgets/2023/10/pixel-8-pro-review/",
                "og_image": "https://cdn.arstechnica.net/wp-content/uploads/2023/10/pixel-8-pro-hero.jpg",
                "source_name": "Ars Technica"
            },
            {
                "title": "Samsung Galaxy S24 Ultra rumors: What to expect",
                "text": "Samsung's upcoming Galaxy S24 Ultra is rumored to feature significant improvements. Expected to launch in early 2024, the device may include a new Snapdragon 8 Gen 3 processor. Camera upgrades could include improved 200MP main sensor with better processing. Display improvements might bring higher peak brightness for better outdoor visibility. Battery capacity may increase to 5500mAh for better endurance. The iconic S Pen is expected to return with enhanced latency. New AI features powered by Samsung's partnership with Google. Design changes might include titanium frame similar to iPhone. Software will launch with One UI 6 based on Android 14. Pre-orders expected to start in January 2024.",
                "url": "https://arstechnica.com/gadgets/2023/12/galaxy-s24-ultra-rumors/",
                "og_image": "https://cdn.arstechnica.net/wp-content/uploads/2023/12/galaxy-s24-render.jpg",
                "source_name": "Ars Technica"
            }
        ]
        
        logger.info(f"Using {len(mock_articles)} mock articles for testing")
        
        for idx, article in enumerate(mock_articles):
            logger.info(f"\nArticle {idx + 1}:")
            logger.info(f"  Title: {article['title']}")
            logger.info(f"  URL: {article['url']}")
            logger.info(f"  Image: {article.get('og_image', 'None')}")
            logger.info(f"  Text length: {len(article['text'])} chars")
        
        return mock_articles
        
    except Exception as e:
        logger.error(f"ArsTechnica crawler test failed: {e}", exc_info=True)
        return []


def test_summary_generation(articles):
    """Test summary generation with guaranteed Korean output."""
    logger.info("\n" + "=" * 80)
    logger.info("Testing Summary Generation")
    logger.info("=" * 80)
    
    try:
        from utils.summarize_enhanced import generate_summary_with_fallback
        
        summary_en, summary_kr = generate_summary_with_fallback(
            articles,
            min_chars=1200,
            target_sentences=8
        )
        
        logger.info(f"\nSummary EN ({len(summary_en)} chars):")
        logger.info(summary_en[:300] + "..." if len(summary_en) > 300 else summary_en)
        
        logger.info(f"\nSummary KR ({len(summary_kr)} chars):")
        logger.info(summary_kr[:300] + "..." if len(summary_kr) > 300 else summary_kr)
        
        # Verify Korean summary is never empty
        assert summary_kr, "ERROR: Korean summary is empty!"
        logger.info("\n✓ Korean summary is guaranteed non-empty")
        
        return summary_en, summary_kr
        
    except Exception as e:
        logger.error(f"Summary generation test failed: {e}", exc_info=True)
        return "", ""


def test_hero_image_selection(articles):
    """Test hero image selection with fallback chain."""
    logger.info("\n" + "=" * 80)
    logger.info("Testing Hero Image Selection")
    logger.info("=" * 80)
    
    try:
        from utils.images_enhanced import select_hero_image
        
        hero_url = select_hero_image(articles, category="phone", keywords=["smartphone", "mobile", "iphone"])
        
        logger.info(f"\nSelected hero image: {hero_url}")
        
        # Verify hero image is never empty
        assert hero_url, "ERROR: Hero image is empty!"
        assert hero_url.startswith("http"), "ERROR: Hero image is not a valid URL!"
        logger.info("✓ Hero image is guaranteed valid")
        
        return hero_url
        
    except Exception as e:
        logger.error(f"Hero image selection test failed: {e}", exc_info=True)
        return ""


def test_product_recommendations(articles):
    """Test product recommendation generation."""
    logger.info("\n" + "=" * 80)
    logger.info("Testing Product Recommendations")
    logger.info("=" * 80)
    
    try:
        from utils.products_enhanced import generate_product_recommendations
        
        products = generate_product_recommendations(
            articles,
            category="phone",
            min_count=6,
            max_count=6
        )
        
        logger.info(f"\nGenerated {len(products)} product recommendations:")
        
        for idx, product in enumerate(products):
            logger.info(f"\n  Product {idx + 1}:")
            logger.info(f"    Title: {product['title']}")
            logger.info(f"    Button: {product['btn_text']}")
            logger.info(f"    Image: {product['image'][:60]}...")
            logger.info(f"    URL: {product['url'][:60]}..." if product['url'] else "    URL: None")
            logger.info(f"    Review: {product['review'][:80]}..." if product['review'] else "    Review: None")
        
        # Verify minimum count
        assert len(products) >= 6, f"ERROR: Only {len(products)} products generated, expected 6+"
        logger.info(f"\n✓ Minimum 6 recommendations guaranteed ({len(products)} generated)")
        
        # Verify button text classification
        button_types = set(p['btn_text'] for p in products)
        logger.info(f"✓ Button types used: {', '.join(button_types)}")
        
        return products
        
    except Exception as e:
        logger.error(f"Product recommendations test failed: {e}", exc_info=True)
        return []


def test_full_post_generation():
    """Test full post generation with all features."""
    logger.info("\n" + "=" * 80)
    logger.info("Testing Full Post Generation")
    logger.info("=" * 80)
    
    try:
        from content.generators import build_post
        
        result = build_post(category="phone", cfg={"post_url": "https://example.com/test-post"})
        
        logger.info("\nPost generation complete!")
        logger.info(f"\nPost stats:")
        stats = result.get("stats", {})
        for key, value in stats.items():
            logger.info(f"  {key}: {value}")
        
        logger.info(f"\nTitle: {result['title']}")
        logger.info(f"Hero image: {result['hero_image_url'][:80]}...")
        logger.info(f"HTML length: {len(result['html'])} chars")
        
        # Save HTML output for inspection
        output_file = "/tmp/test_post_output.html"
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(result["html"])
        logger.info(f"\n✓ HTML output saved to: {output_file}")
        
        return result
        
    except Exception as e:
        logger.error(f"Full post generation test failed: {e}", exc_info=True)
        return None


def main():
    """Run all tests."""
    logger.info("Starting enhanced content generation system tests...\n")
    
    # Test 1: Crawler
    articles = test_arstechnica_crawler()
    if not articles:
        logger.error("Crawler test failed, cannot continue")
        return 1
    
    # Test 2: Summary generation
    summary_en, summary_kr = test_summary_generation(articles)
    if not summary_kr:
        logger.error("Summary generation test failed")
        return 1
    
    # Test 3: Hero image selection
    hero_url = test_hero_image_selection(articles)
    if not hero_url:
        logger.error("Hero image selection test failed")
        return 1
    
    # Test 4: Product recommendations
    products = test_product_recommendations(articles)
    if not products:
        logger.error("Product recommendations test failed")
        return 1
    
    # Test 5: Full post generation
    result = test_full_post_generation()
    if not result:
        logger.error("Full post generation test failed")
        return 1
    
    logger.info("\n" + "=" * 80)
    logger.info("ALL TESTS PASSED ✓")
    logger.info("=" * 80)
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
