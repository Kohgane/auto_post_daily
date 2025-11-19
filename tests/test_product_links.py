import pytest
from content import generators

def test_product_only_clickable():
    items = [
        {"title":"Robot vacuum cleaner", "buy_link":"https://www.amazon.com/dp/XYZ", "image":"https://example.com/i.jpg"},
        {"title":"Cointelegraph article", "url":"https://cointelegraph.com/article", "image":"https://example.com/j.jpg", "text":"news"}
    ]
    cards, stats = generators.build_cards(items, limit=2)
    # first is product
    assert cards[0]["btn_text"] == "구매하기" and cards[0]["url"]
    # second non-product is static (no url)
    assert cards[1]["url"] is None
