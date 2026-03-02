#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Percenty Product Integration
해외구매대행 제품 카탈로그 로더 및 카테고리 매처
"""

import json
import random
from pathlib import Path
from typing import Optional


# Topic category → product category mapping
CATEGORY_MAP = {
    "fashion": ["fashion", "bags", "accessories", "clothing"],
    "k-beauty": ["beauty", "skincare", "cosmetics", "k-beauty"],
    "it-tech": ["electronics", "tech", "gadgets", "it"],
    "tech": ["electronics", "tech", "gadgets", "it"],
    "health": ["health", "wellness", "fitness"],
    "fitness": ["fitness", "sports", "health"],
    "travel": ["travel", "outdoor", "luggage"],
    "book": ["books", "stationery"],
    "coffee": ["coffee", "kitchen", "food"],
    "music": ["music", "audio", "headphones"],
    "movie": ["entertainment", "movie"],
    "economy": ["finance", "business"],
    "blockchain": ["crypto", "blockchain"],
}


def load_percenty_products() -> list:
    """Load active products from data/percenty_products.json"""
    data_file = Path("data/percenty_products.json")
    if not data_file.exists():
        return []
    try:
        with open(data_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        return [p for p in data.get("products", []) if p.get("active", True)]
    except Exception as e:
        import sys
        print(f"[PERCENTY] Failed to load products: {e}", file=sys.stderr)
        return []


def find_percenty_product(category: str) -> Optional[dict]:
    """Find a matching Percenty product for the given topic category"""
    products = load_percenty_products()
    if not products:
        return None

    norm_cat = category.lower().replace("_", "-").replace(" ", "-")
    matched_categories = CATEGORY_MAP.get(norm_cat, [norm_cat])

    # First pass: match by product category field
    matches = [
        p for p in products
        if p.get("category", "").lower() in matched_categories
    ]

    # Second pass: match by tags if no category match
    if not matches:
        for p in products:
            tags = [t.lower() for t in p.get("tags", [])]
            if any(c in tags for c in matched_categories):
                matches.append(p)

    if matches:
        return random.choice(matches)
    return None
