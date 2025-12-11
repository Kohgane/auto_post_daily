# -*- coding: utf-8 -*-
"""
Title Rules Engine - Configuration-based title generation
Loads category-specific keywords and patterns from config/title_rules.json
"""
import os
import json
import random
from datetime import datetime
from typing import Dict, List, Tuple, Optional


class TitleRulesEngine:
    """Manages title generation based on category-specific rules"""
    
    def __init__(self, config_path: Optional[str] = None):
        if config_path is None:
            config_path = os.path.join(
                os.path.dirname(os.path.dirname(__file__)),
                "config", "title_rules.json"
            )
        
        self.rules = self._load_rules(config_path)
        self.categories = self.rules.get("categories", {})
        self.default_pattern = self.rules.get("default_pattern", "{topic} Update")
        self.subtitle_templates = self.rules.get("subtitle_templates", {})
    
    def _load_rules(self, path: str) -> Dict:
        """Load title rules from JSON config"""
        try:
            if os.path.exists(path):
                with open(path, "r", encoding="utf-8") as f:
                    return json.load(f)
        except Exception as e:
            print(f"[TitleRulesEngine] Failed to load config: {e}")
        
        return {"categories": {}, "default_pattern": "{topic} Update"}
    
    def get_keywords(self, category: str) -> List[str]:
        """Get keywords for a category"""
        cat_lower = category.lower().strip()
        
        # Handle aliases
        if cat_lower in ["k-beauty", "kbeauty", "koreanbeauty"]:
            cat_lower = "beauty"
        elif cat_lower in ["k-cafe", "kcafes", "kcafe"]:
            cat_lower = "cafe"
        elif cat_lower in ["it/tech", "tech", "technology"]:
            cat_lower = "tech"
        elif cat_lower in ["crypto", "blockchain", "bitcoin"]:
            cat_lower = "blockchain"
        
        cat_data = self.categories.get(cat_lower, {})
        return cat_data.get("keywords", [category])
    
    def generate_title(
        self,
        category: str,
        pattern_type: str = "report",
        topic: Optional[str] = None,
        location: Optional[str] = None,
        count: Optional[int] = None
    ) -> str:
        """
        Generate title based on category and pattern type
        
        Args:
            category: Category name (beauty, cafe, fashion, etc.)
            pattern_type: Type of title (news, report, review)
            topic: Optional specific topic
            location: Optional location for travel/cafe
            count: Optional count for list-style titles
        
        Returns:
            Generated English title
        """
        cat_lower = category.lower().strip()
        
        # Handle aliases
        if cat_lower in ["k-beauty", "kbeauty", "koreanbeauty"]:
            cat_lower = "beauty"
        elif cat_lower in ["k-cafe", "kcafes", "kcafe"]:
            cat_lower = "cafe"
        elif cat_lower in ["it/tech", "tech", "technology"]:
            cat_lower = "tech"
        elif cat_lower in ["crypto", "blockchain", "bitcoin"]:
            cat_lower = "blockchain"
        
        # Get category data
        cat_data = self.categories.get(cat_lower, {})
        patterns = cat_data.get("patterns", {}).get(pattern_type, [])
        
        if not patterns:
            # Fallback to default
            template = self.default_pattern
        else:
            template = random.choice(patterns)
        
        # Prepare variables for template
        now = datetime.utcnow()
        topic_str = topic or category.replace("-", " ").title()
        
        variables = {
            "topic": topic_str,
            "category": category.replace("-", " ").title(),
            "location": location or "Global",
            "count": count or random.randint(5, 10),
            "month": now.strftime("%B"),
            "year": now.year
        }
        
        # Fill template
        title = template.format(**variables)
        return title
    
    def generate_korean_subtitle(self, category: str, topic: Optional[str] = None) -> str:
        """
        Generate Korean subtitle
        
        Args:
            category: Category name
            topic: Optional specific topic
        
        Returns:
            Korean subtitle
        """
        templates = self.subtitle_templates.get("ko", [])
        
        if not templates:
            # Fallback
            return f"{category} 핵심 정리"
        
        template = random.choice(templates)
        now = datetime.utcnow()
        
        variables = {
            "topic": topic or category,
            "month": f"{now.month}월",
            "year": f"{now.year}년"
        }
        
        return template.format(**variables)
    
    def generate_bilingual_title(
        self,
        category: str,
        pattern_type: str = "report",
        topic: Optional[str] = None,
        location: Optional[str] = None,
        count: Optional[int] = None
    ) -> Tuple[str, str]:
        """
        Generate both English title and Korean subtitle
        
        Returns:
            Tuple of (english_title, korean_subtitle)
        """
        en_title = self.generate_title(
            category,
            pattern_type=pattern_type,
            topic=topic,
            location=location,
            count=count
        )
        
        ko_subtitle = self.generate_korean_subtitle(category, topic)
        
        return en_title, ko_subtitle
    
    def rewrite_title_with_keywords(self, original_title: str, category: str) -> str:
        """
        Rewrite a title to include category-specific keywords
        
        Args:
            original_title: Original title text
            category: Category to get keywords from
        
        Returns:
            Rewritten title with keywords
        """
        keywords = self.get_keywords(category)
        
        # Find if any keywords already present
        original_lower = original_title.lower()
        present_keywords = [kw for kw in keywords if kw.lower() in original_lower]
        
        if present_keywords:
            # Already has keywords, return as-is
            return original_title
        
        # Add a relevant keyword
        if keywords:
            keyword = random.choice(keywords)
            # Try to insert naturally
            if " — " in original_title:
                parts = original_title.split(" — ", 1)
                return f"{parts[0]} {keyword.title()} — {parts[1]}"
            else:
                return f"{keyword.title()} {original_title}"
        
        return original_title


# Singleton instance
_engine_instance = None


def get_title_engine() -> TitleRulesEngine:
    """Get or create singleton title rules engine"""
    global _engine_instance
    if _engine_instance is None:
        _engine_instance = TitleRulesEngine()
    return _engine_instance


# Convenience functions
def generate_title(category: str, pattern_type: str = "report", **kwargs) -> str:
    """Generate title using the rules engine"""
    engine = get_title_engine()
    return engine.generate_title(category, pattern_type, **kwargs)


def generate_bilingual_title(category: str, **kwargs) -> Tuple[str, str]:
    """Generate bilingual title (EN, KO)"""
    engine = get_title_engine()
    return engine.generate_bilingual_title(category, **kwargs)


def get_category_keywords(category: str) -> List[str]:
    """Get keywords for a category"""
    engine = get_title_engine()
    return engine.get_keywords(category)
