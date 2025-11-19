import pytest
from content import generators

def test_hints_and_keywords_extended():
    assert any("billys" in h for h in generators.PRODUCT_HINTS)
    assert any("size.co.uk" in h for h in generators.PRODUCT_HINTS)
    assert any("sneaker" == k for k in generators.PRODUCT_TITLE_KEYWORDS)
