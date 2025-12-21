#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Test script to verify healthcare content generation
"""

import os
import sys

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from content_dynamic import build_dynamic_body, build_dynamic_body_bilingual

def test_healthcare_ko():
    """Test Korean healthcare content generation"""
    print("=" * 80)
    print("Testing Korean Healthcare Content Generation")
    print("=" * 80)
    
    title, body, img_q, seed_kw = build_dynamic_body("healthcare", lang="ko")
    
    print(f"\nTitle: {title}")
    print(f"\nImage Query: {img_q}")
    print(f"\nKeywords: {seed_kw}")
    print(f"\nBody Length: {len(body)} characters")
    print(f"\nBody Preview (first 500 chars):\n{body[:500]}...")
    print("\n" + "=" * 80)
    
    # Verify key elements
    assert "AHA" in title or "건강관리" in title, "Title should contain AHA or 건강관리"
    assert len(body) >= 1200, f"Body should be at least 1200 chars, got {len(body)}"
    assert "디지털 헬스케어" in body, "Body should contain 디지털 헬스케어"
    assert "예방의학" in body, "Body should contain 예방의학"
    assert "스마트 헬스" in body, "Body should contain 스마트 헬스"
    assert "Apple Watch" in body or "Samsung Galaxy" in body, "Body should contain product recommendations"
    
    print("✓ Korean healthcare content generation test PASSED")
    return True

def test_healthcare_en():
    """Test English healthcare content generation"""
    print("\n" + "=" * 80)
    print("Testing English Healthcare Content Generation")
    print("=" * 80)
    
    title, body, img_q, seed_kw = build_dynamic_body("healthcare", lang="en")
    
    print(f"\nTitle: {title}")
    print(f"\nImage Query: {img_q}")
    print(f"\nKeywords: {seed_kw}")
    print(f"\nBody Length: {len(body)} characters")
    print(f"\nBody Preview (first 500 chars):\n{body[:500]}...")
    print("\n" + "=" * 80)
    
    # Verify key elements
    assert "AHA" in title or "Health Care" in title, "Title should contain AHA or Health Care"
    assert len(body) >= 1200, f"Body should be at least 1200 chars, got {len(body)}"
    assert "Digital Health" in body, "Body should contain Digital Health"
    assert "Preventive Medicine" in body, "Body should contain Preventive Medicine"
    assert "American Hospital Association" in body, "Body should mention AHA"
    assert "Apple Watch" in body or "Samsung Galaxy" in body, "Body should contain product recommendations"
    
    print("✓ English healthcare content generation test PASSED")
    return True

def test_healthcare_bilingual():
    """Test bilingual healthcare content generation"""
    print("\n" + "=" * 80)
    print("Testing Bilingual Healthcare Content Generation")
    print("=" * 80)
    
    t_en, b_en, t_ko, b_ko, seed_kw, img_q = build_dynamic_body_bilingual("healthcare")
    
    print(f"\nEnglish Title: {t_en}")
    print(f"\nKorean Title: {t_ko}")
    print(f"\nImage Query: {img_q}")
    print(f"\nKeywords: {seed_kw}")
    print(f"\nEnglish Body Length: {len(b_en)} characters")
    print(f"\nKorean Body Length: {len(b_ko)} characters")
    print("\n" + "=" * 80)
    
    # Verify both versions
    assert "AHA" in t_en, "English title should contain AHA"
    assert "AHA" in t_ko or "건강관리" in t_ko, "Korean title should contain AHA or 건강관리"
    assert len(b_en) >= 1200, f"English body should be at least 1200 chars, got {len(b_en)}"
    assert len(b_ko) >= 1200, f"Korean body should be at least 1200 chars, got {len(b_ko)}"
    
    print("✓ Bilingual healthcare content generation test PASSED")
    return True

def test_health_alias():
    """Test that 'health' category also works (alias for healthcare)"""
    print("\n" + "=" * 80)
    print("Testing 'health' Category Alias")
    print("=" * 80)
    
    title, body, img_q, seed_kw = build_dynamic_body("health", lang="en")
    
    print(f"\nTitle: {title}")
    print(f"\nBody Length: {len(body)} characters")
    
    # Should generate healthcare content
    assert "AHA" in title or "Health Care" in title, "health category should generate healthcare content"
    assert len(body) >= 1200, f"Body should be at least 1200 chars, got {len(body)}"
    
    print("✓ 'health' category alias test PASSED")
    return True

def main():
    """Run all tests"""
    print("\n" + "=" * 80)
    print("HEALTHCARE CONTENT GENERATION TEST SUITE")
    print("=" * 80 + "\n")
    
    tests = [
        test_healthcare_ko,
        test_healthcare_en,
        test_healthcare_bilingual,
        test_health_alias,
    ]
    
    passed = 0
    failed = 0
    
    for test in tests:
        try:
            if test():
                passed += 1
        except AssertionError as e:
            print(f"✗ {test.__name__} FAILED: {e}")
            failed += 1
        except Exception as e:
            print(f"✗ {test.__name__} ERROR: {e}")
            import traceback
            traceback.print_exc()
            failed += 1
    
    print("\n" + "=" * 80)
    print(f"TEST RESULTS: {passed} passed, {failed} failed")
    print("=" * 80 + "\n")
    
    return failed == 0

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
