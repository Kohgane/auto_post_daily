# -*- coding: utf-8 -*-
"""Tests for deploy_all.py"""
import pytest
import os
import sys

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import deploy_all


@pytest.fixture(autouse=True)
def clean_wp_env_vars():
    """Fixture to save and restore WP environment variables for each test."""
    # Save original values
    original_vars = {
        'WP_SITE_URL': os.environ.get('WP_SITE_URL'),
        'WP_USERNAME': os.environ.get('WP_USERNAME'),
        'WP_APP_PASSWORD': os.environ.get('WP_APP_PASSWORD'),
    }
    
    yield
    
    # Restore original values
    for key, value in original_vars.items():
        if value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = value


class TestCheckWpPreflightOrAbort:
    """Test WordPress preflight check function"""
    
    def test_raises_error_when_all_credentials_missing(self):
        """Test that RuntimeError is raised when all WP credentials are missing"""
        # Clear all WP env variables
        os.environ.pop('WP_SITE_URL', None)
        os.environ.pop('WP_USERNAME', None)
        os.environ.pop('WP_APP_PASSWORD', None)
        
        with pytest.raises(RuntimeError) as exc_info:
            deploy_all.check_wp_preflight_or_abort()
        
        assert 'WP_SITE_URL' in str(exc_info.value)
        assert 'WP_USERNAME' in str(exc_info.value)
        assert 'WP_APP_PASSWORD' in str(exc_info.value)
    
    def test_raises_error_when_site_url_missing(self):
        """Test that RuntimeError is raised when WP_SITE_URL is missing"""
        os.environ.pop('WP_SITE_URL', None)
        os.environ['WP_USERNAME'] = 'testuser'
        os.environ['WP_APP_PASSWORD'] = 'testpass'
        
        with pytest.raises(RuntimeError) as exc_info:
            deploy_all.check_wp_preflight_or_abort()
        
        assert 'WP_SITE_URL' in str(exc_info.value)
        assert 'WP_USERNAME' not in str(exc_info.value)
    
    def test_raises_error_when_username_missing(self):
        """Test that RuntimeError is raised when WP_USERNAME is missing"""
        os.environ['WP_SITE_URL'] = 'https://example.com'
        os.environ.pop('WP_USERNAME', None)
        os.environ['WP_APP_PASSWORD'] = 'testpass'
        
        with pytest.raises(RuntimeError) as exc_info:
            deploy_all.check_wp_preflight_or_abort()
        
        assert 'WP_USERNAME' in str(exc_info.value)
        assert 'WP_SITE_URL' not in str(exc_info.value)
    
    def test_raises_error_when_app_password_missing(self):
        """Test that RuntimeError is raised when WP_APP_PASSWORD is missing"""
        os.environ['WP_SITE_URL'] = 'https://example.com'
        os.environ['WP_USERNAME'] = 'testuser'
        os.environ.pop('WP_APP_PASSWORD', None)
        
        with pytest.raises(RuntimeError) as exc_info:
            deploy_all.check_wp_preflight_or_abort()
        
        assert 'WP_APP_PASSWORD' in str(exc_info.value)
        assert 'WP_SITE_URL' not in str(exc_info.value)
    
    def test_no_error_when_all_credentials_present(self):
        """Test that no error is raised when all credentials are present"""
        os.environ['WP_SITE_URL'] = 'https://example.com'
        os.environ['WP_USERNAME'] = 'testuser'
        os.environ['WP_APP_PASSWORD'] = 'testpass'
        
        # Should not raise any exception
        deploy_all.check_wp_preflight_or_abort()


class TestMaxFeedEntries:
    """Test MAX_FEED_ENTRIES configuration"""
    
    def test_default_max_feed_entries_is_60(self):
        """Test that default MAX_FEED_ENTRIES is 60"""
        # Since we set the value during import, we just check the imported value
        assert deploy_all.MAX_FEED_ENTRIES == 60 or os.getenv("MAX_FEED_ENTRIES") is not None


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
