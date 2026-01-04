#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tests for enhanced video generation modules
"""

import os
import sys
import unittest
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))


class TestAIStorylineGenerator(unittest.TestCase):
    """Test AI storyline generator"""
    
    def test_import(self):
        """Test that module can be imported"""
        from shorts.ai_storyline_generator import AIStorylineGenerator
        self.assertIsNotNone(AIStorylineGenerator)
    
    def test_template_mode(self):
        """Test storyline generation without OpenAI API"""
        from shorts.ai_storyline_generator import AIStorylineGenerator
        
        gen = AIStorylineGenerator(openai_api_key=None)
        product = gen.generate_daily_product_topic()
        
        # Verify required fields
        self.assertIn('product_name', product)
        self.assertIn('tagline', product)
        self.assertIn('features', product)
        self.assertIn('price_range', product)
        
        # Verify features list
        self.assertIsInstance(product['features'], list)
        self.assertGreater(len(product['features']), 0)
    
    def test_script_generation(self):
        """Test narrative script generation"""
        from shorts.ai_storyline_generator import AIStorylineGenerator
        
        gen = AIStorylineGenerator(openai_api_key=None)
        product = gen.generate_daily_product_topic()
        script = gen.generate_narrative_script(product)
        
        # Verify required script fields
        self.assertIn('intro_narration', script)
        self.assertIn('hero_narration', script)
        self.assertIn('features_narrations', script)
        self.assertIn('closing_narration', script)
        self.assertIn('cta_text', script)
    
    def test_all_categories_have_templates(self):
        """Test that all 12 categories have complete templates"""
        from shorts.ai_storyline_generator import AIStorylineGenerator
        
        gen = AIStorylineGenerator(openai_api_key=None)
        
        # All 12 categories that should be supported
        categories = [
            "스마트 홈 기기", "건강 관리 제품", "요리 도구", "운동 기구",
            "뷰티 디바이스", "반려동물 용품", "학습 도구", "여행 액세서리",
            "환경친화 제품", "수면 개선 제품", "시간 관리 도구", "스트레스 해소 제품"
        ]
        
        for category in categories:
            with self.subTest(category=category):
                product = gen._generate_template_product(category, "테스트 테마")
                
                # Verify all required fields exist and are non-empty
                self.assertIn('product_name', product)
                self.assertIn('tagline', product)
                self.assertIn('features', product)
                self.assertIn('price_range', product)
                self.assertIn('emotional_hook', product)
                self.assertIn('problem_statement', product)
                self.assertIn('solution_benefit', product)
                self.assertIn('target_audience', product)
                
                # Verify non-empty values
                self.assertTrue(product['product_name'])
                self.assertTrue(product['tagline'])
                self.assertEqual(len(product['features']), 5)
                self.assertTrue(product['price_range'])
    
    def test_daily_topic_variation(self):
        """Test that daily topic generation provides variation"""
        from shorts.ai_storyline_generator import AIStorylineGenerator
        
        gen = AIStorylineGenerator(openai_api_key=None)
        
        # Generate multiple topics
        products = []
        for _ in range(15):
            product = gen.generate_daily_product_topic()
            products.append(product['product_name'])
        
        # Should have at least 5 unique products in 15 generations
        unique_products = set(products)
        self.assertGreaterEqual(len(unique_products), 5,
                               f"Expected at least 5 unique products, got {len(unique_products)}")


class TestCinematicRenderer(unittest.TestCase):
    """Test cinematic renderer functions"""
    
    def test_import(self):
        """Test that module can be imported"""
        from shorts import cinematic_renderer
        self.assertIsNotNone(cinematic_renderer)
    
    def test_time_conversion(self):
        """Test ASS time format conversion"""
        from shorts.cinematic_renderer import t
        
        # Test various timestamps
        self.assertEqual(t(0), "0:00:00.00")
        self.assertEqual(t(1.5), "0:00:01.50")
        self.assertEqual(t(60), "0:01:00.00")
        self.assertEqual(t(90.25), "0:01:30.25")


class TestVideoQualityValidator(unittest.TestCase):
    """Test video quality validator"""
    
    def test_import(self):
        """Test that module can be imported"""
        from shorts.video_quality_validator import VideoQualityValidator
        self.assertIsNotNone(VideoQualityValidator)
    
    def test_validator_init(self):
        """Test validator initialization"""
        from shorts.video_quality_validator import VideoQualityValidator
        
        validator = VideoQualityValidator(
            min_resolution=(720, 1280),
            min_bitrate_kbps=1000,
            min_audio_bitrate_kbps=96,
            min_duration=10.0
        )
        
        self.assertEqual(validator.min_resolution, (720, 1280))
        self.assertEqual(validator.min_bitrate_kbps, 1000)
        self.assertEqual(validator.min_audio_bitrate_kbps, 96)
        self.assertEqual(validator.min_duration, 10.0)


class TestEnhancedProductVideo(unittest.TestCase):
    """Test enhanced product video generation"""
    
    def test_import(self):
        """Test that module can be imported"""
        try:
            from shorts.enhanced_product_video import main
            self.assertIsNotNone(main)
        except ImportError as e:
            self.fail(f"Failed to import enhanced_product_video: {e}")


if __name__ == '__main__':
    # Run tests
    unittest.main(verbosity=2)
