# -*- coding: utf-8 -*-
"""
Enhanced image selection with proper fallback chain.
Priority: OG/representative images → keyword-based news/product images → contextual placeholder
"""
import os
import re
import logging
from typing import Optional, List, Dict
from urllib.parse import quote_plus

logger = logging.getLogger(__name__)


def _is_valid_image_url(url: str) -> bool:
    """Check if URL is a valid image URL."""
    if not url or not url.startswith("http"):
        return False
    # Exclude common placeholders and invalid URLs
    if any(x in url.lower() for x in ["placeholder", "avatar", "logo", "icon", "1x1"]):
        return False
    # Check for image extensions or image hosting domains
    if any(ext in url.lower() for ext in [".jpg", ".jpeg", ".png", ".webp", ".gif"]):
        return True
    if any(domain in url.lower() for domain in ["cloudinary", "unsplash", "imgur", "cdn"]):
        return True
    return False


def _extract_og_image(item: dict) -> Optional[str]:
    """Extract OpenGraph or representative image from crawled item."""
    # Priority order
    candidates = [
        item.get("og_image"),
        item.get("image"),
        item.get("hero_image"),
        item.get("featured_image"),
        item.get("thumbnail"),
    ]
    
    for img_url in candidates:
        if _is_valid_image_url(img_url):
            logger.info(f"[OG_IMAGE] Found: {img_url[:80]}...")
            return img_url
    
    # Check images array
    images = item.get("images", [])
    if images and isinstance(images, list):
        for img_url in images:
            if _is_valid_image_url(img_url):
                logger.info(f"[OG_IMAGE] Found in array: {img_url[:80]}...")
                return img_url
    
    return None


def select_hero_image(crawled_items: List[dict], category: str = "tech", keywords: List[str] = None) -> str:
    """
    Select hero/thumbnail image with comprehensive fallback chain.
    
    1. Try OG/representative images from crawled content
    2. Fallback to keyword-based news/product image search
    3. Last resort: contextual placeholder based on category
    
    Returns: Valid image URL (never empty)
    """
    # Step 1: Try OG images from crawled items
    if crawled_items:
        for item in crawled_items:
            og_img = _extract_og_image(item)
            if og_img:
                logger.info(f"[HERO_IMAGE] Using OG image from crawled content")
                return og_img
    
    # Step 2: Keyword-based image search
    if keywords:
        logger.info(f"[HERO_IMAGE] Attempting keyword-based search for: {keywords[:3]}")
        # Use Unsplash Source API for relevant images
        query = "+".join(keywords[:3]) if len(keywords) >= 3 else keywords[0] if keywords else category
        unsplash_url = f"https://source.unsplash.com/1600x900/?{quote_plus(query)}"
        logger.info(f"[HERO_IMAGE] Using keyword-based image: {unsplash_url}")
        return unsplash_url
    
    # Step 3: Category-based placeholder
    category_images = {
        "tech": "https://source.unsplash.com/1600x900/?technology,gadget",
        "phone": "https://source.unsplash.com/1600x900/?smartphone,mobile",
        "crypto": "https://source.unsplash.com/1600x900/?cryptocurrency,bitcoin",
        "travel": "https://source.unsplash.com/1600x900/?travel,destination",
        "photo": "https://source.unsplash.com/1600x900/?photography,camera",
        "fashion": "https://source.unsplash.com/1600x900/?fashion,style",
        "kbeauty": "https://source.unsplash.com/1600x900/?beauty,cosmetics",
        "books": "https://source.unsplash.com/1600x900/?books,reading",
        "coffee": "https://source.unsplash.com/1600x900/?coffee,cafe",
        "music": "https://source.unsplash.com/1600x900/?music,audio",
    }
    
    placeholder = category_images.get(category.lower(), "https://source.unsplash.com/1600x900/?news,article")
    logger.info(f"[HERO_IMAGE] Using category placeholder for '{category}'")
    return placeholder


def extract_content_images(crawled_items: List[dict], min_width: int = 400, max_images: int = 10) -> List[str]:
    """
    Extract valid content images from crawled items for inline use.
    These images should NOT be clickable (unlike product card images).
    """
    content_images = []
    seen = set()
    
    for item in crawled_items:
        # Extract from images array
        images = item.get("images", [])
        if isinstance(images, list):
            for img_url in images:
                if img_url in seen:
                    continue
                if _is_valid_image_url(img_url):
                    content_images.append(img_url)
                    seen.add(img_url)
                    if len(content_images) >= max_images:
                        return content_images
        
        # Also check main image fields (but skip if already used as hero)
        for field in ["image", "og_image", "featured_image"]:
            img_url = item.get(field)
            if img_url and img_url not in seen and _is_valid_image_url(img_url):
                content_images.append(img_url)
                seen.add(img_url)
                if len(content_images) >= max_images:
                    return content_images
    
    logger.info(f"[CONTENT_IMAGES] Extracted {len(content_images)} images")
    return content_images


def fetch_product_image(product_name: str, category: str = "tech") -> str:
    """
    Fetch a relevant product image based on product name and category.
    Uses Unsplash for high-quality contextual images.
    """
    query = quote_plus(f"{product_name} {category}")
    image_url = f"https://source.unsplash.com/640x400/?{query}"
    logger.debug(f"[PRODUCT_IMAGE] Generated for '{product_name}': {image_url}")
    return image_url
