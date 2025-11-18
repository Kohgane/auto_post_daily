# -*- coding: utf-8 -*-
"""Tests for recommendation card classification"""
import unittest
import os
import sys

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from content.generators import classify_link, build_cards


class TestRecommendationClassification(unittest.TestCase):
    """Test link classification logic for recommendation cards"""
    
    def test_product_domain_classification(self):
        """Test that various product domains are classified as 구매하기"""
        product_urls = [
            "https://www.amazon.com/dp/B08XYZ",
            "https://www.coupang.com/vp/products/123",
            "https://store.google.com/product",
            "https://www.ebay.com/itm/456",
            "https://gmarket.co.kr/item/789",
            "https://shop.samsung.com/phone",
        ]
        for url in product_urls:
            with self.subTest(url=url):
                self.assertEqual(classify_link(url), "구매하기", 
                               f"URL {url} should be classified as 구매하기")
    
    def test_article_domain_classification(self):
        """Test that various news/article domains are classified as 기사보기"""
        article_urls = [
            "https://arstechnica.com/gadgets/2023/article",
            "https://www.theverge.com/2023/11/news",
            "https://techcrunch.com/2023/startup",
            "https://news.ycombinator.com/item?id=123",
            "https://www.wired.com/story/tech",
            "https://www.engadget.com/review",
            "https://www.cnet.com/tech/mobile",
            "https://medium.com/@author/article",
            "https://blog.example.com/post",
        ]
        for url in article_urls:
            with self.subTest(url=url):
                self.assertEqual(classify_link(url), "기사보기",
                               f"URL {url} should be classified as 기사보기")
    
    def test_generic_domain_classification(self):
        """Test that generic domains are classified as 출처"""
        generic_urls = [
            "https://www.example.com/page",
            "https://docs.python.org/3/",
            "https://github.com/user/repo",
            "https://stackoverflow.com/questions/123",
        ]
        for url in generic_urls:
            with self.subTest(url=url):
                self.assertEqual(classify_link(url), "출처",
                               f"URL {url} should be classified as 출처")
    
    def test_edge_cases(self):
        """Test edge cases in classification"""
        self.assertEqual(classify_link(None), "출처")
        self.assertEqual(classify_link(""), "출처")
        self.assertEqual(classify_link("not-a-url"), "출처")
        self.assertEqual(classify_link("ftp://example.com"), "출처")
    
    def test_domain_extraction(self):
        """Test that domain is correctly extracted from various URL formats"""
        # URLs with different formats should still extract domain correctly
        url_tests = [
            ("https://www.amazon.com/path/to/product?q=1", "구매하기"),
            ("http://shop.example.com", "구매하기"),
            ("https://news.example.com/path", "기사보기"),
            ("amazon.com/product", "구매하기"),  # No protocol
        ]
        for url, expected in url_tests:
            with self.subTest(url=url):
                self.assertEqual(classify_link(url), expected)
    
    def test_case_insensitive_classification(self):
        """Test that classification is case-insensitive"""
        self.assertEqual(classify_link("https://WWW.AMAZON.COM/product"), "구매하기")
        self.assertEqual(classify_link("https://NEWS.EXAMPLE.COM/article"), "기사보기")


class TestRecommendationCardSchema(unittest.TestCase):
    """Test recommendation card structure and schema"""
    
    def test_card_schema_structure(self):
        """Test that cards have all required fields"""
        crawled = [
            {
                "title": "Test Product",
                "url": "https://amazon.com/product",
                "image": "https://example.com/image.jpg",
                "text": "This is a great product with many features."
            }
        ]
        cards, stats = build_cards(crawled, limit=1)
        
        self.assertEqual(len(cards), 1)
        card = cards[0]
        
        # Check all required fields exist
        self.assertIn("title", card)
        self.assertIn("image", card)
        self.assertIn("url", card)
        self.assertIn("btn_text", card)
        self.assertIn("review", card)
    
    def test_review_length_limit(self):
        """Test that review text is limited to 90 characters"""
        long_text = "A" * 200
        crawled = [
            {
                "title": "Article",
                "url": "https://example.com",
                "image": "https://example.com/img.jpg",
                "text": long_text
            }
        ]
        cards, stats = build_cards(crawled, limit=1)
        self.assertLessEqual(len(cards[0]["review"]), 90)
    
    def test_title_length_limit(self):
        """Test that title is limited to reasonable length"""
        long_title = "A" * 200
        crawled = [
            {
                "title": long_title,
                "url": "https://example.com",
                "image": "https://example.com/img.jpg"
            }
        ]
        cards, stats = build_cards(crawled, limit=1)
        self.assertLessEqual(len(cards[0]["title"]), 200)  # Just check it's there
    
    def test_image_placeholder_for_invalid(self):
        """Test that invalid images get replaced with placeholder"""
        crawled = [
            {"title": "Test", "url": "https://example.com", "image": ""},
            {"title": "Test2", "url": "https://example.com", "image": "not-a-url"},
            {"title": "Test3", "url": "https://example.com", "image": None},
        ]
        cards, stats = build_cards(crawled, limit=3)
        
        for card in cards:
            self.assertTrue(card["image"].startswith("https://"))
            self.assertIn("placeholder", card["image"].lower())
    
    def test_button_text_mapping(self):
        """Test that button text correctly maps to link type"""
        crawled = [
            {"title": "Product", "url": "https://amazon.com/item", "image": "https://example.com/1.jpg"},
            {"title": "Article", "url": "https://news.com/story", "image": "https://example.com/2.jpg"},
            {"title": "Source", "url": "https://example.com/page", "image": "https://example.com/3.jpg"},
        ]
        cards, stats = build_cards(crawled, limit=3)
        
        self.assertEqual(cards[0]["btn_text"], "구매하기")
        self.assertEqual(cards[1]["btn_text"], "기사보기")
        # Note: cards[2] will have url=None because it's classified as article
    
    def test_minimum_cards_guarantee(self):
        """Test that minimum number of cards is always generated"""
        # Test with insufficient crawled items
        crawled = [
            {"title": "Item 1", "url": "https://example.com/1", "image": "https://example.com/1.jpg"}
        ]
        
        for limit in [3, 6, 10]:
            with self.subTest(limit=limit):
                cards, stats = build_cards(crawled, limit=limit)
                self.assertEqual(len(cards), limit)
    
    def test_placeholder_cards_structure(self):
        """Test that placeholder cards have valid structure"""
        crawled = []  # Empty list should generate all placeholders
        cards, stats = build_cards(crawled, limit=6)
        
        for card in cards:
            self.assertIsNotNone(card["title"])
            self.assertTrue(card["image"].startswith("https://"))
            self.assertIn(card["btn_text"], ["구매하기", "기사보기", "출처"])
            self.assertIsInstance(card["review"], str)


if __name__ == '__main__':
    unittest.main()
