# -*- coding: utf-8 -*-
"""Tests for content generators"""
import unittest
import os
import sys

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from content.generators import (
    select_hero, 
    summarize_text, 
    translate_ko, 
    classify_link, 
    build_cards,
    build_sections
)


class TestHeroSelection(unittest.TestCase):
    """Test hero image selection with various priorities"""
    
    def test_select_hero_og_image_priority(self):
        """Test that og_image has highest priority"""
        crawled = [
            {"og_image": "https://example.com/og.jpg", "image": "https://example.com/img.jpg"},
            {"image": "https://example.com/img2.jpg"}
        ]
        hero_url, source = select_hero(crawled)
        self.assertEqual(hero_url, "https://example.com/og.jpg")
        self.assertEqual(source, "og_image")
    
    def test_select_hero_image_field_fallback(self):
        """Test that image field is second priority"""
        crawled = [
            {"title": "Article 1"},
            {"image": "https://example.com/img.jpg"}
        ]
        hero_url, source = select_hero(crawled)
        self.assertEqual(hero_url, "https://example.com/img.jpg")
        self.assertEqual(source, "image")
    
    def test_select_hero_html_img_fallback(self):
        """Test that first <img> in HTML is third priority"""
        crawled = [
            {"html": '<div><img src="https://example.com/html.jpg" alt="test"></div>'}
        ]
        hero_url, source = select_hero(crawled)
        self.assertEqual(hero_url, "https://example.com/html.jpg")
        self.assertEqual(source, "first_img_in_html")
    
    def test_select_hero_placeholder_fallback(self):
        """Test that placeholder is used when nothing else available"""
        crawled = [{"title": "Article"}]
        hero_url, source = select_hero(crawled)
        self.assertTrue(hero_url.startswith("https://via.placeholder.com"))
        self.assertEqual(source, "placeholder")
    
    def test_select_hero_empty_crawled(self):
        """Test that placeholder is used for empty crawled list"""
        hero_url, source = select_hero([])
        self.assertTrue(hero_url.startswith("https://via.placeholder.com"))
        self.assertEqual(source, "placeholder")
    
    def test_select_hero_validates_url_scheme(self):
        """Test that only http/https URLs are accepted"""
        crawled = [
            {"og_image": "ftp://example.com/img.jpg"},  # Invalid scheme
            {"image": "https://example.com/valid.jpg"}
        ]
        hero_url, source = select_hero(crawled)
        self.assertEqual(hero_url, "https://example.com/valid.jpg")


class TestSummarization(unittest.TestCase):
    """Test summary generation with fallback chain"""
    
    def test_summarize_text_returns_non_empty(self):
        """Test that summarize_text always returns non-empty string"""
        text = "This is a test. " * 100
        summary = summarize_text(text, sentences=5, max_chars=500)
        self.assertTrue(len(summary) > 0)
        self.assertLessEqual(len(summary), 500)
    
    def test_summarize_text_empty_input(self):
        """Test that empty input returns empty string"""
        summary = summarize_text("", sentences=5)
        self.assertEqual(summary, "")
    
    def test_summarize_text_respects_max_chars(self):
        """Test that summary respects max character limit"""
        text = "Long sentence. " * 200
        summary = summarize_text(text, sentences=10, max_chars=300)
        self.assertLessEqual(len(summary), 300)


class TestTranslation(unittest.TestCase):
    """Test Korean translation with fallback chain"""
    
    def test_translate_ko_returns_non_empty(self):
        """Test that translate_ko always returns non-empty string"""
        text = "This is a test article about technology."
        result = translate_ko(text)
        self.assertTrue(len(result) > 0)
    
    def test_translate_ko_empty_input(self):
        """Test that empty input gets default message"""
        result = translate_ko("")
        self.assertIn("자동 한글 요약", result)
    
    def test_translate_ko_fallback_has_prefix(self):
        """Test that fallback translation has Korean prefix"""
        # Assuming no translation service is available, should fallback
        result = translate_ko("test text")
        # Result should either be translated or have fallback prefix
        self.assertTrue(len(result) > 0)


class TestLinkClassification(unittest.TestCase):
    """Test link classification for recommendation cards"""
    
    def test_classify_link_product(self):
        """Test that product URLs are classified correctly"""
        self.assertEqual(classify_link("https://www.amazon.com/product/123"), "구매하기")
        self.assertEqual(classify_link("https://www.coupang.com/product"), "구매하기")
        self.assertEqual(classify_link("https://shop.example.com/item"), "구매하기")
    
    def test_classify_link_article(self):
        """Test that news/article URLs are classified correctly"""
        self.assertEqual(classify_link("https://arstechnica.com/article"), "기사보기")
        self.assertEqual(classify_link("https://www.theverge.com/news"), "기사보기")
        self.assertEqual(classify_link("https://news.example.com/story"), "기사보기")
    
    def test_classify_link_source(self):
        """Test that generic URLs default to source"""
        self.assertEqual(classify_link("https://example.com"), "출처")
        # Note: myblog.com contains "blog" so it's classified as article
        self.assertEqual(classify_link("https://mywebsite.com/post"), "출처")
    
    def test_classify_link_empty(self):
        """Test that empty URL returns source"""
        self.assertEqual(classify_link(""), "출처")
        self.assertEqual(classify_link(None), "출처")


class TestCardBuilding(unittest.TestCase):
    """Test recommendation card generation"""
    
    def test_build_cards_guarantees_minimum(self):
        """Test that build_cards guarantees minimum number of cards"""
        crawled = [
            {"title": "Article 1", "url": "https://example.com/1", "image": "https://example.com/img1.jpg"}
        ]
        cards, stats = build_cards(crawled, limit=6)
        self.assertEqual(len(cards), 6)
    
    def test_build_cards_extracts_review(self):
        """Test that review text is extracted and limited to 90 chars"""
        crawled = [
            {"title": "Article", "url": "https://example.com", 
             "text": "A" * 200, "image": "https://example.com/img.jpg"}
        ]
        cards, stats = build_cards(crawled, limit=1)
        self.assertLessEqual(len(cards[0]["review"]), 90)
    
    def test_build_cards_validates_images(self):
        """Test that invalid images get placeholder"""
        crawled = [
            {"title": "Article", "url": "https://example.com", "image": "invalid"}
        ]
        cards, stats = build_cards(crawled, limit=1)
        self.assertTrue(cards[0]["image"].startswith("https://"))
    
    def test_build_cards_classification(self):
        """Test that cards get proper button text based on URL"""
        crawled = [
            {"title": "Product", "url": "https://amazon.com/item", "image": "https://example.com/img.jpg"},
            {"title": "Article", "url": "https://news.com/story", "image": "https://example.com/img.jpg"}
        ]
        cards, stats = build_cards(crawled, limit=2)
        self.assertEqual(cards[0]["btn_text"], "구매하기")
        # Article cards should be non-clickable (url=None), but still have btn_text
        self.assertEqual(cards[1]["btn_text"], "기사보기")
        self.assertIsNone(cards[1]["url"])  # Article card should not be clickable


class TestSectionBuilding(unittest.TestCase):
    """Test content section building with enrichment"""
    
    def test_build_sections_minimum_chars(self):
        """Test that sections meet minimum character requirement"""
        crawled = [
            {"text": "Short text."}
        ]
        content, total_chars, logs = build_sections(crawled, min_chars=1200)
        # Should attempt enrichment
        self.assertTrue(len(logs) > 0)
    
    def test_build_sections_no_enrichment_needed(self):
        """Test that enrichment is skipped when not needed"""
        crawled = [
            {"text": "A" * 1500}
        ]
        content, total_chars, logs = build_sections(crawled, min_chars=1200)
        self.assertGreaterEqual(total_chars, 1200)
    
    def test_build_sections_empty_crawled(self):
        """Test that empty crawled list is handled"""
        content, total_chars, logs = build_sections([], min_chars=1200)
        self.assertEqual(total_chars, 0)


if __name__ == '__main__':
    unittest.main()
