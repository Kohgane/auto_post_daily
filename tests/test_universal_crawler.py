# -*- coding: utf-8 -*-
"""Tests for universal crawler"""
import unittest
import os
import sys

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from crawler.universal_crawler import UniversalCrawler, crawl_url


class TestUniversalCrawler(unittest.TestCase):
    """Test UniversalCrawler functionality"""
    
    def test_crawler_initialization(self):
        """Test that crawler can be initialized with custom parameters"""
        crawler = UniversalCrawler(timeout=30, user_agent="TestBot/1.0")
        self.assertEqual(crawler.timeout, 30)
        self.assertEqual(crawler.user_agent, "TestBot/1.0")
    
    def test_crawler_default_initialization(self):
        """Test that crawler can be initialized with default parameters"""
        crawler = UniversalCrawler()
        self.assertEqual(crawler.timeout, 20)
        self.assertIsNone(crawler.user_agent)
    
    def test_get_user_agent_custom(self):
        """Test that custom user agent is returned"""
        crawler = UniversalCrawler(user_agent="CustomBot/2.0")
        self.assertEqual(crawler._get_user_agent(), "CustomBot/2.0")
    
    def test_get_user_agent_random(self):
        """Test that random user agent is selected when no custom one is provided"""
        crawler = UniversalCrawler()
        ua = crawler._get_user_agent()
        self.assertTrue(len(ua) > 0)
        self.assertIn("Mozilla", ua)
    
    def test_crawl_url_returns_dict(self):
        """Test that crawl_url returns a dictionary with expected keys"""
        result = crawl_url("https://example.com", timeout=10)
        self.assertIsInstance(result, dict)
        self.assertIn("url", result)
        self.assertIn("title", result)
        self.assertIn("text", result)
        self.assertIn("summary", result)
        self.assertIn("main_image", result)
        self.assertIn("images", result)
        self.assertIn("keywords", result)
        self.assertIn("success", result)
        self.assertIn("error", result)
    
    def test_crawl_url_example_com(self):
        """Test crawling example.com (simple test page)"""
        result = crawl_url("https://example.com", timeout=10)
        self.assertIsInstance(result, dict)
        self.assertEqual(result["url"], "https://example.com")
        # example.com should return some content
        self.assertTrue(result["success"] or result["error"] is not None)
    
    def test_crawl_invalid_url(self):
        """Test that invalid URLs are handled gracefully"""
        result = crawl_url("https://thisisnotarealdomainthatexists12345.com", timeout=5)
        self.assertIsInstance(result, dict)
        self.assertFalse(result["success"])
        self.assertIsNotNone(result["error"])
    
    def test_extract_body_images_returns_list(self):
        """Test that _extract_body_images returns a list"""
        from bs4 import BeautifulSoup
        html = '<html><body><img src="test1.jpg" width="300"><img src="test2.jpg" height="400"></body></html>'
        soup = BeautifulSoup(html, "lxml")
        crawler = UniversalCrawler()
        images = crawler._extract_body_images(soup, "https://example.com")
        self.assertIsInstance(images, list)
    
    def test_extract_keywords_returns_list(self):
        """Test that _extract_keywords returns a list"""
        from bs4 import BeautifulSoup
        html = '<html><head><meta name="keywords" content="test, keywords, example"></head></html>'
        soup = BeautifulSoup(html, "lxml")
        crawler = UniversalCrawler()
        keywords = crawler._extract_keywords(soup)
        self.assertIsInstance(keywords, list)
        self.assertIn("test", keywords)
        self.assertIn("keywords", keywords)
    
    def test_extract_meta_description(self):
        """Test that meta description is extracted correctly"""
        from bs4 import BeautifulSoup
        html = '<html><head><meta name="description" content="This is a test description"></head></html>'
        soup = BeautifulSoup(html, "lxml")
        crawler = UniversalCrawler()
        desc = crawler._extract_meta_description(soup)
        self.assertEqual(desc, "This is a test description")
    
    def test_extract_title_from_og(self):
        """Test that OpenGraph title is extracted with priority"""
        from bs4 import BeautifulSoup
        html = '<html><head><meta property="og:title" content="OG Title"><title>Regular Title</title></head></html>'
        soup = BeautifulSoup(html, "lxml")
        crawler = UniversalCrawler()
        title = crawler._extract_title(soup)
        self.assertEqual(title, "OG Title")
    
    def test_extract_title_from_title_tag(self):
        """Test that regular title tag is extracted when OG is not available"""
        from bs4 import BeautifulSoup
        html = '<html><head><title>Regular Title</title></head></html>'
        soup = BeautifulSoup(html, "lxml")
        crawler = UniversalCrawler()
        title = crawler._extract_title(soup)
        self.assertEqual(title, "Regular Title")
    
    def test_convenience_function(self):
        """Test that the convenience function works"""
        result = crawl_url("https://example.com", timeout=10)
        self.assertIsInstance(result, dict)
        self.assertIn("success", result)


class TestContentSourcesIntegration(unittest.TestCase):
    """Test integration with content_sources.py"""
    
    def test_fetch_news_articles_with_deep_crawl_false(self):
        """Test that fetch_news_articles works with deep_crawl=False (original behavior)"""
        from content_sources import fetch_news_articles
        
        # Test with deep_crawl disabled to avoid network calls
        articles = fetch_news_articles("technology", limit=1, deep_crawl=False, timeout=5)
        self.assertIsInstance(articles, list)
        # May be empty if RSS fetch fails, but should not raise exception
    
    def test_fetch_coffee_news_with_deep_crawl_false(self):
        """Test that fetch_coffee_news works with deep_crawl=False"""
        from content_sources import fetch_coffee_news
        
        articles = fetch_coffee_news(limit=1, deep_crawl=False, timeout=5)
        self.assertIsInstance(articles, list)


if __name__ == '__main__':
    unittest.main()
