# -*- coding: utf-8 -*-
"""
Source Attribution Module - Standard blocks for external links and sources
"""
from typing import List, Dict, Optional
from urllib.parse import urlparse


def create_image_source_notice(source_url: str) -> str:
    """
    Create standardized notice for image sources
    
    Args:
        source_url: URL of the source article
    
    Returns:
        HTML for image source notice
    """
    return f"""
<p style="font-size: 0.85rem; color: #666; text-align: center; font-style: italic; margin-top: 5px;">
    📸 Click the image above to view the original article
</p>
"""


def create_source_attribution_block(
    sources: List[Dict[str, str]],
    title: str = "Sources & References"
) -> str:
    """
    Create a standard source attribution block
    
    Args:
        sources: List of dicts with 'url' and optional 'title' keys
        title: Title for the attribution block
    
    Returns:
        HTML for source attribution block
    """
    if not sources:
        return ""
    
    html = f"""
<div class="source-attribution" style="margin: 40px 0; padding: 20px; background: #f8f9fa; border-left: 4px solid #007bff; border-radius: 5px;">
    <h3 style="margin-top: 0; color: #333; font-size: 1.1rem;">📚 {title}</h3>
    <ul style="margin: 10px 0; padding-left: 20px;">
"""
    
    for source in sources:
        url = source.get("url", "")
        source_title = source.get("title", "")
        
        if not url:
            continue
        
        # Extract domain for display
        try:
            domain = urlparse(url).netloc
            if domain.startswith("www."):
                domain = domain[4:]
        except:
            domain = url
        
        display_title = source_title if source_title else domain
        
        html += f"""        <li style="margin: 8px 0;">
            <a href="{url}" target="_blank" rel="noopener noreferrer" style="color: #007bff; text-decoration: none;">
                {display_title}
            </a>
            <span style="color: #888; font-size: 0.9rem;"> ({domain})</span>
        </li>
"""
    
    html += """    </ul>
</div>
"""
    
    return html


def create_product_card_with_attribution(
    title: str,
    url: str,
    platform: str,
    image_url: Optional[str] = None,
    price: Optional[str] = None
) -> str:
    """
    Create a product card with source attribution
    
    Args:
        title: Product title
        url: Product URL
        platform: Platform name (Amazon, Coupang, etc.)
        image_url: Optional product image URL
        price: Optional price string
    
    Returns:
        HTML for product card
    """
    # Platform-specific styling
    platform_colors = {
        "amazon": "#FF9900",
        "coupang": "#00A0E9",
        "default": "#007bff"
    }
    
    platform_lower = platform.lower()
    color = platform_colors.get(platform_lower, platform_colors["default"])
    
    html = f"""
<div class="product-card" style="display: flex; gap: 15px; margin: 15px 0; padding: 15px; background: white; border: 1px solid #e0e0e0; border-radius: 8px; align-items: center;">
"""
    
    # Image
    if image_url:
        html += f"""    <div class="product-image" style="flex-shrink: 0;">
        <a href="{url}" target="_blank" rel="noopener noreferrer sponsored">
            <img src="{image_url}" alt="{title}" style="width: 100px; height: 100px; object-fit: cover; border-radius: 5px;">
        </a>
    </div>
"""
    
    # Info
    html += f"""    <div class="product-info" style="flex: 1;">
        <div class="product-title" style="font-weight: bold; margin-bottom: 5px;">
            <a href="{url}" target="_blank" rel="noopener noreferrer sponsored" style="color: #333; text-decoration: none;">
                {title}
            </a>
        </div>
"""
    
    if price:
        html += f"""        <div class="product-price" style="color: {color}; font-size: 1.1rem; font-weight: bold; margin-bottom: 5px;">
            {price}
        </div>
"""
    
    html += f"""        <div class="product-source" style="font-size: 0.85rem; color: #666;">
            <span style="background: {color}; color: white; padding: 2px 8px; border-radius: 3px; margin-right: 5px;">
                {platform}
            </span>
            <a href="{url}" target="_blank" rel="noopener noreferrer sponsored" style="color: #007bff;">
                View on {platform}
            </a>
        </div>
    </div>
</div>
"""
    
    return html


def wrap_content_with_source_link(content_html: str, source_url: str) -> str:
    """
    Wrap hero or main content with source link
    
    Args:
        content_html: HTML content to wrap
        source_url: Source URL
    
    Returns:
        Wrapped HTML
    """
    return f"""
<a href="{source_url}" target="_blank" rel="noopener noreferrer" style="display: block; text-decoration: none;">
    {content_html}
</a>
"""


def create_hero_with_source(
    hero_image_url: str,
    source_url: str,
    enable_click: bool = True,
    alt_text: str = "Hero image"
) -> str:
    """
    Create hero image section with optional source link
    
    Args:
        hero_image_url: URL of hero image
        source_url: Source article URL
        enable_click: Whether to make hero clickable (WP_HERO_CLICK option)
        alt_text: Alt text for image
    
    Returns:
        HTML for hero section
    """
    hero_html = f"""
<div class="hero-image" style="margin-bottom: 40px; text-align: center;">
"""
    
    if enable_click:
        hero_html += f"""    <a href="{source_url}" target="_blank" rel="noopener noreferrer" style="display: block;">
        <img src="{hero_image_url}" alt="{alt_text}" style="width: 100%; max-width: 1200px; border-radius: 15px; display: block; margin: 0 auto;" referrerpolicy="no-referrer">
    </a>
    <p style="font-size: 0.85rem; color: #666; text-align: center; font-style: italic; margin-top: 10px;">
        Click the hero image to read the full source article
    </p>
"""
    else:
        hero_html += f"""    <img src="{hero_image_url}" alt="{alt_text}" style="width: 100%; max-width: 1200px; border-radius: 15px; display: block; margin: 0 auto;" referrerpolicy="no-referrer">
"""
    
    hero_html += """</div>
"""
    
    return hero_html


def generate_toc(sections: List[str], base_id: str = "section") -> str:
    """
    Generate Table of Contents with anchor links
    
    Args:
        sections: List of section titles
        base_id: Base ID for anchor links
    
    Returns:
        HTML for TOC
    """
    if not sections or len(sections) < 2:
        return ""
    
    html = """
<div class="table-of-contents" style="background: #f8f9fa; padding: 20px; border-radius: 8px; margin: 30px 0;">
    <h3 style="margin-top: 0; color: #333;">📋 Table of Contents</h3>
    <ol style="margin: 10px 0; padding-left: 20px;">
"""
    
    for i, section in enumerate(sections):
        anchor_id = f"{base_id}-{i+1}"
        html += f"""        <li style="margin: 5px 0;">
            <a href="#{anchor_id}" style="color: #007bff; text-decoration: none;">
                {section}
            </a>
        </li>
"""
    
    html += """    </ol>
</div>
"""
    
    return html


def add_section_anchors(html_content: str, base_id: str = "section") -> str:
    """
    Add anchor IDs to h2/h3 tags for TOC linking
    
    Args:
        html_content: HTML content with headers
        base_id: Base ID for anchors
    
    Returns:
        HTML with added anchors
    """
    import re
    from bs4 import BeautifulSoup
    
    soup = BeautifulSoup(html_content, "html.parser")
    
    # Find all h2 and h3 tags without IDs
    counter = 1
    for tag in soup.find_all(["h2", "h3"]):
        if not tag.get("id"):
            tag["id"] = f"{base_id}-{counter}"
            counter += 1
    
    return str(soup)


def extract_section_titles(html_content: str) -> List[str]:
    """
    Extract h2/h3 section titles from HTML
    
    Args:
        html_content: HTML content
    
    Returns:
        List of section titles
    """
    from bs4 import BeautifulSoup
    
    soup = BeautifulSoup(html_content, "html.parser")
    titles = []
    
    for tag in soup.find_all(["h2", "h3"]):
        title = tag.get_text(strip=True)
        if title and not title.startswith("🇰🇷"):  # Skip Korean section header
            titles.append(title)
    
    return titles
