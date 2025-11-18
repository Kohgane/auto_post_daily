# -*- coding: utf-8 -*-
"""Tests for card building in generators."""
import unittest
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from content.generators import build_cards, classify_link


class TestBuildCards(unittest.TestCase):
    """Test recommendation card building."""
    
    def test_build_cards_with_buy_link(self):
        """Test that build_cards uses buy_link when present."""
        crawled = [
            {
                'title': 'iPhone 15',
                'buy_link': 'https://www.amazon.com/iphone',
                'url': 'https://example.com/article',
                'image': 'https://example.com/img.jpg',
                'text': 'Great phone with amazing features.'
            }
        ]
        cards = build_cards(crawled, limit=1)
        self.assertEqual(len(cards), 1)
        self.assertEqual(cards[0]['url'], 'https://www.amazon.com/iphone')
        self.assertEqual(cards[0]['btn_text'], '구매하기')
    
    def test_build_cards_shop_domain_fallback(self):
        """Test that build_cards uses URL if it points to shop domain."""
        crawled = [
            {
                'title': 'Product',
                'url': 'https://www.coupang.com/products/12345',
                'image': 'https://example.com/img.jpg'
            }
        ]
        cards = build_cards(crawled, limit=1)
        self.assertEqual(cards[0]['url'], 'https://www.coupang.com/products/12345')
        self.assertEqual(cards[0]['btn_text'], '구매하기')
    
    def test_build_cards_search_fallback_us(self):
        """Test Amazon search fallback for US region when no URL."""
        os.environ['REGION'] = 'us'
        crawled = [
            {
                'title': 'Tech Article',
                # No URL provided
                'image': 'https://example.com/img.jpg'
            }
        ]
        cards = build_cards(crawled, limit=1)
        self.assertIn('amazon.com/s?k=', cards[0]['url'])
    
    def test_build_cards_search_fallback_kr(self):
        """Test Coupang search fallback for KR region when no URL."""
        os.environ['REGION'] = 'kr'
        crawled = [
            {
                'title': 'Tech Article',
                # No URL provided
                'image': 'https://example.com/img.jpg'
            }
        ]
        cards = build_cards(crawled, limit=1)
        self.assertIn('coupang.com/np/search?q=', cards[0]['url'])
    
    def test_build_cards_minimum_guarantee(self):
        """Test that build_cards guarantees minimum number of cards."""
        crawled = [
            {'title': 'Item 1', 'url': 'https://example.com/1', 'image': 'https://example.com/1.jpg'}
        ]
        cards = build_cards(crawled, limit=6)
        self.assertEqual(len(cards), 6)
    
    def test_build_cards_review_extraction(self):
        """Test that review text is extracted and limited."""
        crawled = [
            {
                'title': 'Product',
                'url': 'https://shop.com/product',
                'image': 'https://example.com/img.jpg',
                'text': 'A' * 200
            }
        ]
        cards = build_cards(crawled, limit=1)
        self.assertLessEqual(len(cards[0]['review']), 95)  # Allow a few extra chars for ellipsis
    
    def test_build_cards_no_buy_link_no_url(self):
        """Test search fallback when no buy_link or url."""
        os.environ['REGION'] = 'us'
        crawled = [
            {
                'title': 'Mystery Product'
                # No URL or buy_link
            }
        ]
        cards = build_cards(crawled, limit=1)
        # Should construct search link when no URL is present
        self.assertIn('amazon.com/s?k=', cards[0]['url'])


class TestClassifyLink(unittest.TestCase):
    """Test link classification for button text."""
    
    def test_classify_shop_links(self):
        """Test classification of shopping URLs."""
        self.assertEqual(classify_link('https://www.amazon.com/product'), '구매하기')
        self.assertEqual(classify_link('https://www.coupang.com/products/123'), '구매하기')
        self.assertEqual(classify_link('https://www.bestbuy.com/item'), '구매하기')
        self.assertEqual(classify_link('https://shop.example.com/product'), '구매하기')
    
    def test_classify_news_links(self):
        """Test classification of news/article URLs."""
        self.assertEqual(classify_link('https://www.theverge.com/article'), '기사보기')
        self.assertEqual(classify_link('https://arstechnica.com/news'), '기사보기')
        self.assertEqual(classify_link('https://techcrunch.com/story'), '기사보기')
        self.assertEqual(classify_link('https://news.example.com/article'), '기사보기')
    
    def test_classify_generic_links(self):
        """Test classification of generic URLs."""
        self.assertEqual(classify_link('https://example.com'), '출처')
        self.assertEqual(classify_link('https://mywebsite.com/page'), '출처')
    
    def test_classify_empty_link(self):
        """Test classification of empty URL."""
        self.assertEqual(classify_link(''), '출처')
        self.assertEqual(classify_link(None), '출처')


if __name__ == '__main__':
    unittest.main()
