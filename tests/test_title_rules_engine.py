# -*- coding: utf-8 -*-
"""
Tests for title rules engine
"""
import os
import sys

# Add parent directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from utils.title_rules_engine import (
    TitleRulesEngine,
    generate_bilingual_title,
    get_category_keywords
)


def test_title_rules_engine_initialization():
    """Test that the engine loads configuration correctly"""
    engine = TitleRulesEngine()
    assert engine.categories is not None
    assert len(engine.categories) > 0


def test_get_keywords():
    """Test keyword retrieval for categories"""
    engine = TitleRulesEngine()
    
    # Test known category
    tech_keywords = engine.get_keywords("tech")
    assert len(tech_keywords) > 0
    assert "gadget" in tech_keywords or "software" in tech_keywords
    
    # Test alias handling
    beauty_keywords = engine.get_keywords("k-beauty")
    assert len(beauty_keywords) > 0
    
    # Test unknown category returns default
    unknown = engine.get_keywords("unknown_category")
    assert len(unknown) > 0


def test_generate_title():
    """Test title generation"""
    engine = TitleRulesEngine()
    
    # Generate different pattern types
    report_title = engine.generate_title("tech", pattern_type="report")
    assert len(report_title) > 0
    assert "tech" in report_title.lower() or "Tech" in report_title
    
    news_title = engine.generate_title("travel", pattern_type="news")
    assert len(news_title) > 0
    
    review_title = engine.generate_title("beauty", pattern_type="review")
    assert len(review_title) > 0


def test_generate_korean_subtitle():
    """Test Korean subtitle generation"""
    engine = TitleRulesEngine()
    
    subtitle = engine.generate_korean_subtitle("tech")
    assert len(subtitle) > 0
    # Should contain Korean characters
    assert any('\uac00' <= c <= '\ud7a3' for c in subtitle)


def test_generate_bilingual_title():
    """Test bilingual title generation"""
    en, ko = generate_bilingual_title("fashion", pattern_type="report")
    
    assert len(en) > 0
    assert len(ko) > 0
    # English should be ASCII mostly
    assert any(c.isascii() for c in en)
    # Korean should contain Korean characters
    assert any('\uac00' <= c <= '\ud7a3' for c in ko)


def test_rewrite_title_with_keywords():
    """Test title rewriting with keywords"""
    engine = TitleRulesEngine()
    
    original = "Great Tips for You"
    rewritten = engine.rewrite_title_with_keywords(original, "tech")
    assert len(rewritten) > 0
    # Should either contain original or have keywords added
    assert original in rewritten or any(kw in rewritten.lower() for kw in ["tech", "software", "gadget"])


def test_get_category_keywords_convenience():
    """Test convenience function"""
    keywords = get_category_keywords("travel")
    assert len(keywords) > 0
    assert "destination" in keywords or "trip" in keywords


if __name__ == "__main__":
    # Run basic tests
    test_title_rules_engine_initialization()
    test_get_keywords()
    test_generate_title()
    test_generate_korean_subtitle()
    test_generate_bilingual_title()
    test_rewrite_title_with_keywords()
    test_get_category_keywords_convenience()
    print("✓ All title rules engine tests passed")
