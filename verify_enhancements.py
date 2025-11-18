#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Verification script for enhancement pass
Run this to verify all enhancements are working correctly
"""
import os
import sys

print("=" * 80)
print("ENHANCEMENT VERIFICATION SCRIPT")
print("=" * 80)

# Set environment
os.environ['CRAWL_MIN_CHARS'] = '800'

from content.generators import (
    PRODUCT_HINTS, PRODUCT_TITLE_KEYWORDS, NEWS_DOMAINS,
    build_article_html, build_cards, select_hero,
    _generate_synthetic_summary, _validate_image_url,
    _textify
)

# Test 1: Domain/Keyword Coverage
print("\n1. DOMAIN & KEYWORD COVERAGE")
print("-" * 80)

fashion_domains = ['billys-tokyo.com', 'size.co.uk', 'stockx.com']
fashion_found = sum(1 for d in fashion_domains if d in PRODUCT_HINTS)
print(f"Fashion domains: {fashion_found}/{len(fashion_domains)} found")

crypto_keywords = ['gpu', 'miner', 'drone', 'robot']
crypto_found = sum(1 for k in crypto_keywords if k in PRODUCT_TITLE_KEYWORDS)
print(f"Crypto/Robotics keywords: {crypto_found}/{len(crypto_keywords)} found")

news_sites = ['engadget', 'cnet', 'medium.com', 'blog']
news_found = sum(1 for n in news_sites if n in NEWS_DOMAINS)
print(f"News domains: {news_found}/{len(news_sites)} found")

# Test 2: Length Guarantee
print("\n2. LENGTH GUARANTEE")
print("-" * 80)

sparse_crawled = [
    {'title': 'Article 1', 'text': 'Short content.'},
    {'title': 'Article 2', 'text': 'Also short.'},
    {'title': 'Article 3', 'text': 'Brief.'},
]

html, total_len = build_article_html(sparse_crawled, min_plain_chars=800)
meets_min = total_len >= 800
print(f"Sparse content (3 items) → {total_len} chars")
print(f"Meets minimum (800): {'✓ PASS' if meets_min else '✗ FAIL'}")

# Test 3: Hero Image Selection
print("\n3. HERO IMAGE SELECTION")
print("-" * 80)

test_cases = [
    ([{'og_image': 'https://ex.com/og.jpg'}], 'og_image'),
    ([{'image': 'https://ex.com/img.jpg'}], 'image'),
    ([{'html': '<img src="https://ex.com/html.jpg">'}], 'first_img_in_html'),
    ([{'title': 'No images'}], 'placeholder'),
]

passed = 0
for crawled, expected_source in test_cases:
    _, source = select_hero(crawled)
    if source == expected_source:
        passed += 1
        print(f"✓ {expected_source}")
    else:
        print(f"✗ {expected_source} (got {source})")

print(f"Hero selection: {passed}/{len(test_cases)} tests passed")

# Test 4: Product Card Clickability
print("\n4. PRODUCT CARD CLICKABILITY")
print("-" * 80)

crawled_cards = [
    {'title': 'GPU Miner', 'url': 'https://amazon.com/gpu', 'image': 'https://ex.com/1.jpg'},
    {'title': 'Tech News', 'url': 'https://techcrunch.com/news', 'image': 'https://ex.com/2.jpg'},
]

cards, stats = build_cards(crawled_cards, limit=2)
product_clickable = cards[0].get('is_clickable') == True
article_not_clickable = cards[1].get('is_clickable') == False

print(f"Product card clickable: {'✓ PASS' if product_clickable else '✗ FAIL'}")
print(f"Article card non-clickable: {'✓ PASS' if article_not_clickable else '✗ FAIL'}")
print(f"Card stats: {stats}")

# Test 5: Image Validation
print("\n5. IMAGE VALIDATION")
print("-" * 80)

valid_img = _validate_image_url('https://example.com/img.jpg')
invalid_img = _validate_image_url('invalid')
empty_img = _validate_image_url('')

valid_ok = valid_img.startswith('https://')
invalid_ok = 'placeholder' in invalid_img.lower()
empty_ok = 'placeholder' in empty_img.lower()

print(f"Valid image accepted: {'✓ PASS' if valid_ok else '✗ FAIL'}")
print(f"Invalid image → placeholder: {'✓ PASS' if invalid_ok else '✗ FAIL'}")
print(f"Empty image → placeholder: {'✓ PASS' if empty_ok else '✗ FAIL'}")

# Test 6: Synthetic Summary
print("\n6. SYNTHETIC SUMMARY")
print("-" * 80)

crawled_titles = [
    {'title': 'Bitcoin Mining Hardware'},
    {'title': 'Fashion Sneaker Trends'},
    {'title': 'Robot Automation News'},
]

summary = _generate_synthetic_summary(crawled_titles, max_titles=3)
has_content = len(summary) > 0
has_titles = 'Bitcoin' in summary and 'Fashion' in summary

print(f"Summary generated: {'✓ PASS' if has_content else '✗ FAIL'}")
print(f"Contains titles: {'✓ PASS' if has_titles else '✗ FAIL'}")
print(f"Summary length: {len(summary)} chars")
print(f"Preview: {summary[:100]}...")

# Final Summary
print("\n" + "=" * 80)
print("VERIFICATION COMPLETE")
print("=" * 80)

all_tests = [
    fashion_found == len(fashion_domains),
    crypto_found == len(crypto_keywords),
    news_found == len(news_sites),
    meets_min,
    passed == len(test_cases),
    product_clickable,
    article_not_clickable,
    valid_ok,
    invalid_ok,
    empty_ok,
    has_content,
    has_titles,
]

passed_count = sum(all_tests)
total_count = len(all_tests)

print(f"\nOverall: {passed_count}/{total_count} checks passed")

if passed_count == total_count:
    print("✓ ALL ENHANCEMENTS VERIFIED SUCCESSFULLY")
    sys.exit(0)
else:
    print("✗ SOME CHECKS FAILED")
    sys.exit(1)
