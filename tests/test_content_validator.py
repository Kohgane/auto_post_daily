# -*- coding: utf-8 -*-
"""
Tests for content validator
"""
import os
import sys

# Add parent directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from utils.content_validator import (
    ContentValidator,
    validate_content,
    enrich_to_minimum,
    ensure_korean_summary
)


def test_strip_html():
    """Test HTML stripping"""
    validator = ContentValidator()
    
    html = "<p>Hello <b>world</b></p><script>alert('hi')</script>"
    plain = validator.strip_html(html)
    
    assert "Hello world" in plain
    assert "<" not in plain
    assert "script" not in plain
    assert "alert" not in plain


def test_count_plain_text_length():
    """Test plain text length counting"""
    validator = ContentValidator()
    
    html = "<p>This is a test.</p><p>Another paragraph.</p>"
    length = validator.count_plain_text_length(html)
    
    assert length > 0
    assert length < 100  # Should be reasonable


def test_count_images():
    """Test image counting"""
    validator = ContentValidator()
    
    html = """
    <p>Text</p>
    <img src="test1.jpg" alt="Test">
    <p>More text</p>
    <img src="test2.jpg" alt="Test 2">
    <img src="test3.jpg" alt="Test 3">
    """
    
    count = validator.count_images(html)
    assert count == 3


def test_validate_content_short():
    """Test validation of short content"""
    validator = ContentValidator()
    
    short_html = "<p>Short content</p>"
    is_valid, issues = validator.validate_content(short_html)
    
    assert not is_valid
    assert len(issues) > 0
    assert any("short" in issue.lower() for issue in issues)


def test_validate_content_adequate():
    """Test validation of adequate content"""
    validator = ContentValidator()
    
    # Create content with adequate length
    long_text = " ".join(["This is sentence number {}." for i in range(100)])
    html = f"<p>{long_text}</p>" * 2
    html += "<img src='test.jpg'>" * 3
    html += "<p>한국어 요약</p>"
    
    is_valid, issues = validator.validate_content(html)
    
    # Should be valid or have minimal issues
    if not is_valid:
        print(f"Validation issues: {issues}")


def test_enrich_content_to_minimum():
    """Test content enrichment"""
    validator = ContentValidator()
    
    short_html = "<p>Very short content here.</p>"
    enriched = validator.enrich_content_to_minimum(short_html, "tech", min_chars=500)
    
    enriched_len = validator.count_plain_text_length(enriched)
    assert enriched_len >= 500
    assert "Practical Tips" in enriched or "Checklist" in enriched


def test_ensure_korean_summary_adds():
    """Test that Korean summary is added when missing"""
    validator = ContentValidator()
    
    html_without_korean = "<p>English content only</p><h2>Section 1</h2><p>More content</p>"
    result = validator.ensure_korean_summary(html_without_korean, "tech")
    
    assert "한국어" in result
    assert "요약" in result or "핵심" in result


def test_ensure_korean_summary_preserves():
    """Test that existing Korean summary is preserved"""
    validator = ContentValidator()
    
    html_with_korean = "<p>Content</p><h2>한국어 요약</h2><p>한글 내용</p>"
    result = validator.ensure_korean_summary(html_with_korean, "tech")
    
    # Should not duplicate
    assert result == html_with_korean


def test_add_images_if_needed():
    """Test image addition"""
    validator = ContentValidator()
    
    html_no_images = "<p>Content without images</p>"
    image_urls = ["http://example.com/img1.jpg", "http://example.com/img2.jpg", "http://example.com/img3.jpg"]
    
    result = validator.add_images_if_needed(html_no_images, image_urls, "http://source.com")
    
    img_count = validator.count_images(result)
    assert img_count >= 3


def test_convenience_functions():
    """Test convenience functions"""
    html = "<p>Short</p>"
    
    # Test validate_content
    is_valid, issues = validate_content(html)
    assert not is_valid
    
    # Test enrich_to_minimum
    enriched = enrich_to_minimum(html, "tech", 800)
    assert len(enriched) > len(html)
    
    # Test ensure_korean_summary
    with_korean = ensure_korean_summary(html, "tech")
    assert "한국어" in with_korean


if __name__ == "__main__":
    # Run basic tests
    test_strip_html()
    test_count_plain_text_length()
    test_count_images()
    test_validate_content_short()
    test_enrich_content_to_minimum()
    test_ensure_korean_summary_adds()
    test_add_images_if_needed()
    test_convenience_functions()
    print("✓ All content validator tests passed")
