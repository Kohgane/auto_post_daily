# Simple pytest to validate extract_product_snippet behavior
import pytest
from crawler.generic_crawler import extract_product_snippet

def test_extract_from_jsonld():
    html = '''
    <script type="application/ld+json">
    {
      "@context":"http://schema.org",
      "@type":"Product",
      "name":"Test Product",
      "offers":{"@type":"Offer","url":"https://example.com/buy/1","price":"99.99"},
      "image":"https://example.com/image.jpg"
    }
    </script>
    '''
    s = extract_product_snippet(html)
    assert s.get("buy_link") == "https://example.com/buy/1"
    assert "Test Product" in (s.get("title") or "")

def test_extract_from_anchor():
    html = '<a href="https://www.amazon.com/dp/XYZ">Buy on Amazon</a>'
    s = extract_product_snippet(html)
    assert "amazon" in (s.get("buy_link") or "").lower()
