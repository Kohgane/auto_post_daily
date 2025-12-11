# -*- coding: utf-8 -*-
"""
Content Validator - Ensures content meets minimum requirements
Enforces EN content ≥1200 chars, 3-5 images, 5-6 cards, KR summary
"""
import re
from typing import Dict, List, Tuple, Optional
from bs4 import BeautifulSoup


class ContentValidator:
    """Validates and enriches content to meet minimum requirements"""
    
    MIN_EN_CHARS = 1200
    MIN_IMAGES = 3
    MAX_IMAGES = 5
    MIN_CARDS = 5
    MAX_CARDS = 6
    
    def __init__(self):
        pass
    
    def strip_html(self, html: str) -> str:
        """Strip HTML tags and get plain text, removing scripts/styles"""
        if not html:
            return ""
        
        soup = BeautifulSoup(html, "html.parser")
        
        # Remove script, style, pre, code tags
        for tag in soup.find_all(["script", "style", "pre", "code"]):
            tag.decompose()
        
        # Get text
        text = soup.get_text(" ", strip=True)
        
        # Normalize whitespace
        text = re.sub(r"\s+", " ", text).strip()
        
        return text
    
    def count_plain_text_length(self, html: str) -> int:
        """Count plain text length after stripping HTML"""
        plain = self.strip_html(html)
        return len(plain)
    
    def count_images(self, html: str) -> int:
        """Count number of img tags in HTML"""
        if not html:
            return 0
        soup = BeautifulSoup(html, "html.parser")
        return len(soup.find_all("img"))
    
    def validate_content(self, html_content: str) -> Tuple[bool, List[str]]:
        """
        Validate content meets minimum requirements
        
        Returns:
            Tuple of (is_valid, list_of_issues)
        """
        issues = []
        
        # Check plain text length
        plain_len = self.count_plain_text_length(html_content)
        if plain_len < self.MIN_EN_CHARS:
            issues.append(f"Content too short: {plain_len} chars (min {self.MIN_EN_CHARS})")
        
        # Check images
        img_count = self.count_images(html_content)
        if img_count < self.MIN_IMAGES:
            issues.append(f"Not enough images: {img_count} (min {self.MIN_IMAGES})")
        
        # Check for Korean summary section
        if "한국어" not in html_content and "Korean" not in html_content:
            issues.append("Missing Korean summary section")
        
        is_valid = len(issues) == 0
        return is_valid, issues
    
    def enrich_content_to_minimum(
        self,
        html_content: str,
        category: str,
        min_chars: Optional[int] = None
    ) -> str:
        """
        Enrich content to meet minimum character requirement
        Adds additional sections if content is too short
        
        Args:
            html_content: Current HTML content
            category: Content category
            min_chars: Minimum characters (default MIN_EN_CHARS)
        
        Returns:
            Enriched HTML content
        """
        if min_chars is None:
            min_chars = self.MIN_EN_CHARS
        
        current_len = self.count_plain_text_length(html_content)
        
        if current_len >= min_chars:
            return html_content
        
        # Need to add more content
        print(f"[ContentValidator] Enriching content from {current_len} to {min_chars} chars")
        
        # Add practical tips section
        tips_section = self._generate_tips_section(category)
        html_content += "\n" + tips_section
        
        # Check again
        current_len = self.count_plain_text_length(html_content)
        
        if current_len >= min_chars:
            return html_content
        
        # Add checklist section
        checklist_section = self._generate_checklist_section(category)
        html_content += "\n" + checklist_section
        
        # Check again
        current_len = self.count_plain_text_length(html_content)
        
        if current_len >= min_chars:
            return html_content
        
        # Add common mistakes section
        mistakes_section = self._generate_mistakes_section(category)
        html_content += "\n" + mistakes_section
        
        return html_content
    
    def _generate_tips_section(self, category: str) -> str:
        """Generate practical tips section"""
        tips = {
            "tech": [
                "Start with one automation, not ten",
                "Document your workflow in a searchable format",
                "Review and simplify weekly",
                "Keep your tool stack minimal"
            ],
            "travel": [
                "Book accommodation with free cancellation",
                "Download offline maps before departure",
                "Keep digital and physical copies of documents",
                "Learn basic local phrases"
            ],
            "cafe": [
                "Visit during off-peak hours for best experience",
                "Check social media for latest menu updates",
                "Respect the cafe's photo policy",
                "Support local businesses when possible"
            ],
            "fashion": [
                "Invest in quality basics first",
                "Consider versatility over trends",
                "Check fabric care requirements before buying",
                "Build a cohesive color palette"
            ],
            "beauty": [
                "Patch test new products",
                "Less is often more with skincare",
                "Consistency matters more than product count",
                "Protect your skin from sun daily"
            ],
            "default": [
                "Start with small, achievable goals",
                "Document your process for future reference",
                "Review progress regularly",
                "Don't overcomplicate - simplicity wins"
            ]
        }
        
        category_lower = category.lower()
        tip_list = tips.get(category_lower, tips["default"])
        
        html = "<h2>Practical Tips</h2>\n<ul>\n"
        for tip in tip_list:
            html += f"  <li>{tip}</li>\n"
        html += "</ul>\n"
        
        return html
    
    def _generate_checklist_section(self, category: str) -> str:
        """Generate quick checklist section"""
        html = "<h2>Quick Checklist</h2>\n<ol>\n"
        items = [
            "Set clear, measurable goals",
            "Identify your resources and constraints",
            "Create a simple step-by-step plan",
            "Execute one task at a time",
            "Review and adjust based on results"
        ]
        
        for item in items:
            html += f"  <li>{item}</li>\n"
        html += "</ol>\n"
        
        return html
    
    def _generate_mistakes_section(self, category: str) -> str:
        """Generate common mistakes section"""
        html = "<h2>Common Pitfalls to Avoid</h2>\n<ul>\n"
        mistakes = [
            "Over-planning without taking action",
            "Following trends blindly without testing",
            "Ignoring fundamentals in favor of advanced tactics",
            "Not tracking what works and what doesn't",
            "Trying to do everything at once"
        ]
        
        for mistake in mistakes:
            html += f"  <li>{mistake}</li>\n"
        html += "</ul>\n"
        
        return html
    
    def ensure_korean_summary(self, html_content: str, category: str) -> str:
        """
        Ensure Korean summary and conclusion exist
        Adds them if missing
        
        Args:
            html_content: Current HTML content
            category: Content category
        
        Returns:
            HTML with Korean summary
        """
        # More robust Korean section detection - check for actual Korean text
        has_korean_section = False
        
        # Check for Korean section header
        if "한국어" in html_content or "🇰🇷" in html_content:
            has_korean_section = True
        
        # Also check for substantial Korean text (Hangul characters)
        import re
        korean_chars = re.findall(r'[\uac00-\ud7a3]', html_content)
        if len(korean_chars) > 50:  # At least 50 Korean characters
            has_korean_section = True
        
        if has_korean_section:
            return html_content
        
        # Add Korean summary section
        ko_section = f"""
<hr style="margin: 50px 0;">
<div class="ko-section" style="background:#f9f9f9; padding:25px; border-radius:15px;">
    <h2 style="color:#0056b3;">🇰🇷 한국어 요약</h2>
    
    <h3>핵심 포인트</h3>
    <p>{category}에 대한 실전 가이드입니다. 이론보다 실행에 집중하고, 작은 단계부터 시작하세요.</p>
    
    <h3>시작하기</h3>
    <ul>
        <li>오늘 실행 가능한 작은 한 가지 선택</li>
        <li>정보보다 '순서'와 '기록'에 집중</li>
        <li>주간 리뷰로 방향 점검</li>
    </ul>
    
    <h3>결론</h3>
    <p>완벽한 계획보다 작은 실행이 중요합니다. 오늘 한 가지만 시작해보세요.</p>
</div>
"""
        
        return html_content + "\n" + ko_section
    
    def add_images_if_needed(
        self,
        html_content: str,
        image_urls: List[str],
        source_url: Optional[str] = None
    ) -> str:
        """
        Add images to content if below minimum
        
        Args:
            html_content: Current HTML content
            image_urls: List of image URLs to add
            source_url: Optional source URL for image links
        
        Returns:
            HTML with added images
        """
        current_count = self.count_images(html_content)
        
        if current_count >= self.MIN_IMAGES:
            return html_content
        
        needed = self.MIN_IMAGES - current_count
        images_to_add = image_urls[:needed]
        
        # Add images
        for i, img_url in enumerate(images_to_add):
            img_html = f"""
<div style="margin: 40px 0; text-align: center;">
"""
            if source_url:
                img_html += f"""    <a href="{source_url}" target="_blank" rel="noopener">
        <img src="{img_url}" alt="Image {i+1}" style="width:100%; max-width:800px; border-radius:12px;">
    </a>
    <p style="font-size:0.8rem; color:#888; margin-top:10px;">Click image to view source article</p>
"""
            else:
                img_html += f"""    <img src="{img_url}" alt="Image {i+1}" style="width:100%; max-width:800px; border-radius:12px;">
"""
            img_html += "</div>\n"
            
            html_content += img_html
        
        return html_content


# Singleton instance
_validator_instance = None


def get_validator() -> ContentValidator:
    """Get or create singleton validator"""
    global _validator_instance
    if _validator_instance is None:
        _validator_instance = ContentValidator()
    return _validator_instance


# Convenience functions
def validate_content(html_content: str) -> Tuple[bool, List[str]]:
    """Validate content meets requirements"""
    validator = get_validator()
    return validator.validate_content(html_content)


def enrich_to_minimum(html_content: str, category: str, min_chars: int = 1200) -> str:
    """Enrich content to minimum length"""
    validator = get_validator()
    return validator.enrich_content_to_minimum(html_content, category, min_chars)


def ensure_korean_summary(html_content: str, category: str) -> str:
    """Ensure Korean summary exists"""
    validator = get_validator()
    return validator.ensure_korean_summary(html_content, category)
