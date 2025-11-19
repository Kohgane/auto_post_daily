# -*- coding: utf-8 -*-
"""Tests for translation pipeline"""
import unittest
import os
import sys

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.translate_pipeline import translate_ko, _fallback


class TestTranslatePipeline(unittest.TestCase):
    """Test translation pipeline with multi-engine fallback"""
    
    def test_translate_ko_empty_string(self):
        """Test that empty string returns empty"""
        result = translate_ko("")
        self.assertEqual(result, "")
    
    def test_translate_ko_none(self):
        """Test that None returns empty"""
        result = translate_ko(None)
        self.assertEqual(result, "")
    
    def test_translate_ko_whitespace(self):
        """Test that whitespace-only returns empty"""
        result = translate_ko("   \n\t  ")
        self.assertEqual(result, "")
    
    def test_translate_ko_fallback(self):
        """Test that fallback is triggered when no credentials available"""
        # Clear all translation-related env vars to force fallback
        env_keys = [
            "DEEPL_API_KEY", "HUGGINGFACE_API_TOKEN", "GCP_CREDENTIALS_JSON_B64",
            "OPENAI_API_KEY", "AZURE_TRANSLATOR_KEY", "AWS_TRANSLATE_ACCESS_KEY_ID"
        ]
        saved_env = {k: os.environ.get(k) for k in env_keys}
        
        try:
            # Clear all env vars
            for k in env_keys:
                if k in os.environ:
                    del os.environ[k]
            
            # Test should trigger fallback
            result = translate_ko("This is a test message")
            self.assertIn("자동 한글 요약:", result)
            self.assertIn("This is a test message", result)
        finally:
            # Restore env vars
            for k, v in saved_env.items():
                if v is not None:
                    os.environ[k] = v
    
    def test_fallback_function(self):
        """Test the fallback function directly"""
        result = _fallback("Hello World")
        self.assertEqual(result, "자동 한글 요약: Hello World…")
    
    def test_fallback_function_empty(self):
        """Test fallback with empty text"""
        result = _fallback("")
        self.assertEqual(result, "자동 한글 요약: (원문이 충분하지 않습니다.)")
    
    def test_fallback_function_long_text(self):
        """Test fallback with long text (should truncate)"""
        long_text = "A" * 1000
        result = _fallback(long_text)
        self.assertIn("자동 한글 요약:", result)
        # Should truncate to 720 chars
        self.assertLessEqual(len(result), 720 + 20)  # +20 for prefix
    
    def test_translate_ko_with_special_chars(self):
        """Test translation with special characters"""
        text = "Hello <world> & 'quotes' \"double\""
        result = translate_ko(text)
        # Should not crash and return something
        self.assertIsInstance(result, str)
        self.assertTrue(len(result) > 0)
    
    def test_translate_ko_truncates_long_input(self):
        """Test that very long input is truncated"""
        # Create text longer than 5000 chars
        long_text = "This is a test. " * 500  # ~8000 chars
        result = translate_ko(long_text)
        # Should still return a result (fallback at minimum)
        self.assertIsInstance(result, str)
        self.assertTrue(len(result) > 0)


class TestTranslationEngines(unittest.TestCase):
    """Test individual translation engine functions"""
    
    def test_deepl_without_key(self):
        """Test DeepL returns None without API key"""
        from utils.translate_pipeline import _try_deepl
        
        # Ensure no key is set
        saved_key = os.environ.get("DEEPL_API_KEY")
        if "DEEPL_API_KEY" in os.environ:
            del os.environ["DEEPL_API_KEY"]
        
        try:
            result = _try_deepl("test")
            self.assertIsNone(result)
        finally:
            if saved_key:
                os.environ["DEEPL_API_KEY"] = saved_key
    
    def test_huggingface_without_token(self):
        """Test HuggingFace returns None without token"""
        from utils.translate_pipeline import _try_huggingface
        
        saved_token = os.environ.get("HUGGINGFACE_API_TOKEN")
        if "HUGGINGFACE_API_TOKEN" in os.environ:
            del os.environ["HUGGINGFACE_API_TOKEN"]
        
        try:
            result = _try_huggingface("test")
            self.assertIsNone(result)
        finally:
            if saved_token:
                os.environ["HUGGINGFACE_API_TOKEN"] = saved_token
    
    def test_google_without_credentials(self):
        """Test Google returns None without credentials"""
        from utils.translate_pipeline import _try_google
        
        saved_creds = os.environ.get("GCP_CREDENTIALS_JSON_B64")
        if "GCP_CREDENTIALS_JSON_B64" in os.environ:
            del os.environ["GCP_CREDENTIALS_JSON_B64"]
        
        try:
            result = _try_google("test")
            self.assertIsNone(result)
        finally:
            if saved_creds:
                os.environ["GCP_CREDENTIALS_JSON_B64"] = saved_creds
    
    def test_openai_without_key(self):
        """Test OpenAI returns None without API key"""
        from utils.translate_pipeline import _try_openai
        
        saved_key = os.environ.get("OPENAI_API_KEY")
        if "OPENAI_API_KEY" in os.environ:
            del os.environ["OPENAI_API_KEY"]
        
        try:
            result = _try_openai("test")
            self.assertIsNone(result)
        finally:
            if saved_key:
                os.environ["OPENAI_API_KEY"] = saved_key
    
    def test_azure_without_key(self):
        """Test Azure returns None without API key"""
        from utils.translate_pipeline import _try_azure
        
        saved_key = os.environ.get("AZURE_TRANSLATOR_KEY")
        if "AZURE_TRANSLATOR_KEY" in os.environ:
            del os.environ["AZURE_TRANSLATOR_KEY"]
        
        try:
            result = _try_azure("test")
            self.assertIsNone(result)
        finally:
            if saved_key:
                os.environ["AZURE_TRANSLATOR_KEY"] = saved_key
    
    def test_aws_without_credentials(self):
        """Test AWS returns None without credentials"""
        from utils.translate_pipeline import _try_aws
        
        saved_access = os.environ.get("AWS_TRANSLATE_ACCESS_KEY_ID")
        saved_secret = os.environ.get("AWS_TRANSLATE_SECRET_ACCESS_KEY")
        
        if "AWS_TRANSLATE_ACCESS_KEY_ID" in os.environ:
            del os.environ["AWS_TRANSLATE_ACCESS_KEY_ID"]
        if "AWS_TRANSLATE_SECRET_ACCESS_KEY" in os.environ:
            del os.environ["AWS_TRANSLATE_SECRET_ACCESS_KEY"]
        
        try:
            result = _try_aws("test")
            self.assertIsNone(result)
        finally:
            if saved_access:
                os.environ["AWS_TRANSLATE_ACCESS_KEY_ID"] = saved_access
            if saved_secret:
                os.environ["AWS_TRANSLATE_SECRET_ACCESS_KEY"] = saved_secret


if __name__ == "__main__":
    unittest.main()
