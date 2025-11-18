# -*- coding: utf-8 -*-
"""
Comprehensive tests for enhancement pass features:
- Domain/keyword coverage
- Length guarantee
- Hero image selection
- Product card clickability
- Notification improvements
"""
import unittest
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from content.generators import (
    PRODUCT_HINTS, 
    PRODUCT_TITLE_KEYWORDS,
    build_article_html,
    build_cards,
    select_hero,
    _generate_synthetic_summary,
    _validate_image_url,
    _fetch_meta_image_from_url
)


class TestDomainKeywordCoverage(unittest.TestCase):
    """Test expanded domain and keyword coverage"""
    
    def test_fashion_domains_in_product_hints(self):
        """Test that fashion domains are included in PRODUCT_HINTS"""
        fashion_domains = [
            'billys-tokyo.com', 'size.co.uk', 'stockx.com', 
            'ebay.com', 'rakuten.co.jp', 'mercari.com'
        ]
        for domain in fashion_domains:
            self.assertIn(domain, PRODUCT_HINTS, f"{domain} should be in PRODUCT_HINTS")
    
    def test_robotics_keywords_in_product_keywords(self):
        """Test that robotics keywords are included"""
        robotics_kw = ['drone', 'robot', 'robotics']
        for kw in robotics_kw:
            self.assertIn(kw, PRODUCT_TITLE_KEYWORDS, f"{kw} should be in PRODUCT_TITLE_KEYWORDS")
    
    def test_crypto_keywords_in_product_keywords(self):
        """Test that crypto keywords are included"""
        crypto_kw = ['gpu', 'miner', 'rig', 'asic', 'ledger']
        for kw in crypto_kw:
            self.assertIn(kw, PRODUCT_TITLE_KEYWORDS, f"{kw} should be in PRODUCT_TITLE_KEYWORDS")
    
    def test_fashion_keywords_in_product_keywords(self):
        """Test that fashion keywords are included"""
        fashion_kw = ['sneaker', 'shoe', 'fashion', 'hoodie']
        for kw in fashion_kw:
            self.assertIn(kw, PRODUCT_TITLE_KEYWORDS, f"{kw} should be in PRODUCT_TITLE_KEYWORDS")


class TestLengthGuarantee(unittest.TestCase):
    """Test content length guarantee feature"""
    
    def test_sparse_content_enrichment(self):
        """Test that sparse content is enriched to meet minimum"""
        sparse_crawled = [
            {'title': 'Short', 'text': 'Brief.'},
            {'title': 'Another', 'text': 'Also short.'},
        ]
        html, total_len = build_article_html(sparse_crawled, min_plain_chars=800)
        self.assertGreaterEqual(total_len, 800, "Should meet minimum length")
    
    def test_rich_content_no_extra_enrichment(self):
        """Test that sufficient content doesn't get over-enriched"""
        rich_crawled = [
            {'title': 'Long Article', 'text': 'A' * 1500},
        ]
        html, total_len = build_article_html(rich_crawled, min_plain_chars=800)
        self.assertGreaterEqual(total_len, 800)
        # Should be close to original length (1500) without excessive padding
        self.assertLess(total_len, 2000, "Should not over-enrich when content is sufficient")
    
    def test_synthetic_summary_generation(self):
        """Test synthetic summary from titles"""
        crawled = [
            {'title': 'First Article'},
            {'title': 'Second Article'},
            {'title': 'Third Article'},
        ]
        summary = _generate_synthetic_summary(crawled, max_titles=3)
        self.assertTrue(len(summary) > 0)
        self.assertIn('First Article', summary)


class TestHeroImageEnhancement(unittest.TestCase):
    """Test improved hero image selection"""
    
    def test_og_image_priority(self):
        """Test og_image has highest priority"""
        crawled = [
            {'og_image': 'https://example.com/og.jpg', 'image': 'https://example.com/img.jpg'}
        ]
        hero_url, source = select_hero(crawled)
        self.assertEqual(source, 'og_image')
    
    def test_image_field_fallback(self):
        """Test image field is second priority"""
        crawled = [
            {'image': 'https://example.com/img.jpg'}
        ]
        hero_url, source = select_hero(crawled)
        self.assertEqual(source, 'image')
    
    def test_html_img_fallback(self):
        """Test HTML img extraction"""
        crawled = [
            {'html': '<img src="https://example.com/html.jpg">'}
        ]
        hero_url, source = select_hero(crawled)
        self.assertEqual(source, 'first_img_in_html')
    
    def test_placeholder_fallback(self):
        """Test placeholder is used as last resort"""
        crawled = [{'title': 'No images'}]
        hero_url, source = select_hero(crawled)
        self.assertEqual(source, 'placeholder')
        self.assertIn('placeholder', hero_url)


class TestProductCardClickability(unittest.TestCase):
    """Test product card clickability feature"""
    
    def test_product_cards_are_clickable(self):
        """Test that product cards are marked as clickable"""
        crawled = [
            {'title': 'GPU Miner', 'url': 'https://amazon.com/gpu', 'image': 'https://example.com/img.jpg'}
        ]
        cards, stats = build_cards(crawled, limit=1)
        self.assertTrue(cards[0].get('is_clickable'), "Product card should be clickable")
        self.assertIsNotNone(cards[0].get('url'), "Product card should have URL")
    
    def test_article_cards_are_not_clickable(self):
        """Test that article cards are non-clickable"""
        crawled = [
            {'title': 'News Article', 'url': 'https://techcrunch.com/news', 'image': 'https://example.com/img.jpg'}
        ]
        cards, stats = build_cards(crawled, limit=1)
        self.assertFalse(cards[0].get('is_clickable'), "Article card should not be clickable")
        self.assertIsNone(cards[0].get('url'), "Article card should not have URL")
    
    def test_product_with_buy_link_is_clickable(self):
        """Test that items with buy_link are clickable"""
        crawled = [
            {
                'title': 'Gaming GPU Pro',  # Matches 'gpu' keyword
                'url': 'https://example.com',
                'buy_link': 'https://shop.com/buy',
                'image': 'https://example.com/img.jpg'
            }
        ]
        cards, stats = build_cards(crawled, limit=1)
        self.assertTrue(cards[0].get('is_clickable'), "Item with buy_link should be clickable")
        self.assertEqual(cards[0].get('url'), 'https://shop.com/buy', "Should use buy_link as URL")


class TestImageValidation(unittest.TestCase):
    """Test image validation helper"""
    
    def test_valid_http_image(self):
        """Test that valid HTTP image is accepted"""
        result = _validate_image_url('https://example.com/img.jpg')
        self.assertTrue(result.startswith('https://'))
    
    def test_invalid_image_gets_placeholder(self):
        """Test that invalid image gets placeholder"""
        result = _validate_image_url('invalid')
        self.assertIn('placeholder', result)
    
    def test_empty_image_gets_placeholder(self):
        """Test that empty image gets placeholder"""
        result = _validate_image_url('')
        self.assertIn('placeholder', result)


if __name__ == '__main__':
    unittest.main()
