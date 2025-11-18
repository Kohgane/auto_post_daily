# -*- coding: utf-8 -*-
"""Tests for product snippet extraction from crawler."""
import unittest
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from crawler.generic_crawler import extract_product_snippet


class TestProductSnippetExtraction(unittest.TestCase):
    """Test product snippet extraction from HTML."""
    
    def test_extract_from_jsonld_product(self):
        """Test extraction from JSON-LD Product schema."""
        html = '''
        <html>
        <head>
        <script type="application/ld+json">
        {
            "@type": "Product",
            "name": "iPhone 15 Pro",
            "offers": {
                "url": "https://www.amazon.com/iphone-15",
                "price": "999.99"
            },
            "image": "https://example.com/iphone.jpg"
        }
        </script>
        </head>
        <body></body>
        </html>
        '''
        result = extract_product_snippet(html)
        self.assertEqual(result['title'], 'iPhone 15 Pro')
        self.assertEqual(result['buy_link'], 'https://www.amazon.com/iphone-15')
        self.assertEqual(result['price'], '999.99')
        self.assertEqual(result['image'], 'https://example.com/iphone.jpg')
    
    def test_extract_from_og_meta(self):
        """Test extraction from OpenGraph meta tags."""
        html = '''
        <html>
        <head>
        <meta property="og:title" content="Best Drone 2025">
        <meta property="og:image" content="https://example.com/drone.jpg">
        </head>
        <body>
        <a href="https://www.coupang.com/drone-deal">Buy Drone</a>
        </body>
        </html>
        '''
        result = extract_product_snippet(html)
        self.assertEqual(result['title'], 'Buy Drone')
        self.assertEqual(result['buy_link'], 'https://www.coupang.com/drone-deal')
        self.assertIn('drone.jpg', result.get('image', ''))
    
    def test_extract_from_anchor_shopping_domains(self):
        """Test extraction from anchor tags with shopping domains."""
        html = '''
        <html>
        <body>
        <a href="https://www.amazon.com/product/12345">Great Product</a>
        <a href="https://www.bestbuy.com/item/67890">Another Item</a>
        </body>
        </html>
        '''
        result = extract_product_snippet(html)
        self.assertIn('Product', result['title'])
        self.assertIn('amazon.com', result['buy_link'].lower())
    
    def test_extract_empty_html(self):
        """Test extraction from empty HTML."""
        result = extract_product_snippet('')
        self.assertEqual(result, {})
    
    def test_extract_no_product_info(self):
        """Test extraction when no product info present."""
        html = '<html><body><p>Just some text</p></body></html>'
        result = extract_product_snippet(html)
        self.assertEqual(result, {})
    
    def test_extract_jsonld_array(self):
        """Test extraction from JSON-LD array with multiple items."""
        html = '''
        <html>
        <head>
        <script type="application/ld+json">
        [
            {"@type": "Article", "name": "Article Title"},
            {
                "@type": "Product",
                "name": "Robot Vacuum",
                "offers": {"url": "https://shop.com/robot", "price": "299"}
            }
        ]
        </script>
        </head>
        </html>
        '''
        result = extract_product_snippet(html)
        self.assertEqual(result['title'], 'Robot Vacuum')
        self.assertEqual(result['buy_link'], 'https://shop.com/robot')


if __name__ == '__main__':
    unittest.main()
