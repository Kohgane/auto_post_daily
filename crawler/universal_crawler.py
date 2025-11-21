# -*- coding: utf-8 -*-
"""
Universal Deep Crawler
Extracts rich content from any URL:
- Main content text using trafilatura
- Main image (OpenGraph or first large image)
- All relevant body images
- Meta description (for summary)
- Keywords/tags
"""

import random
import re
import requests
import trafilatura
from bs4 import BeautifulSoup
from typing import Dict, List, Optional
from urllib.parse import urljoin, urlparse


# User-Agent list for rotation
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
]


class UniversalCrawler:
    """
    Universal web crawler that extracts rich content from any URL.
    """
    
    def __init__(self, timeout: int = 20, user_agent: Optional[str] = None):
        """
        Initialize the crawler.
        
        Args:
            timeout: Request timeout in seconds (default: 20)
            user_agent: Custom user agent string (default: random from list)
        """
        self.timeout = timeout
        self.user_agent = user_agent
    
    def _get_user_agent(self) -> str:
        """Get a user agent string (custom or random)."""
        if self.user_agent:
            return self.user_agent
        return random.choice(USER_AGENTS)
    
    def _fetch_html(self, url: str) -> Optional[str]:
        """
        Fetch HTML content from URL.
        
        Args:
            url: URL to fetch
            
        Returns:
            HTML content or None on error
        """
        try:
            headers = {
                "User-Agent": self._get_user_agent(),
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9,ko;q=0.8",
                "Accept-Encoding": "gzip, deflate",
                "DNT": "1",
                "Connection": "keep-alive",
                "Upgrade-Insecure-Requests": "1",
            }
            
            response = requests.get(url, headers=headers, timeout=self.timeout, allow_redirects=True)
            response.raise_for_status()
            return response.text
        except requests.exceptions.Timeout:
            print(f"[UniversalCrawler] Timeout fetching {url}")
            return None
        except requests.exceptions.RequestException as e:
            print(f"[UniversalCrawler] Error fetching {url}: {e}")
            return None
        except Exception as e:
            print(f"[UniversalCrawler] Unexpected error fetching {url}: {e}")
            return None
    
    def _extract_main_image(self, soup: BeautifulSoup, url: str) -> Optional[str]:
        """
        Extract main image from page (OpenGraph or first large image).
        
        Args:
            soup: BeautifulSoup object
            url: Base URL for resolving relative paths
            
        Returns:
            Image URL or None
        """
        # Try OpenGraph image first
        og_image = soup.find("meta", property="og:image")
        if og_image and og_image.get("content"):
            return urljoin(url, og_image["content"])
        
        # Try Twitter card image
        twitter_image = soup.find("meta", attrs={"name": "twitter:image"})
        if twitter_image and twitter_image.get("content"):
            return urljoin(url, twitter_image["content"])
        
        # Try to find first large image in content
        # Look for images with reasonable dimensions
        for img in soup.find_all("img"):
            src = img.get("src") or img.get("data-src")
            if not src:
                continue
            
            # Skip small images (icons, tracking pixels, etc.)
            width = img.get("width", "")
            height = img.get("height", "")
            
            # If dimensions are specified and too small, skip
            try:
                if width and int(width) < 200:
                    continue
                if height and int(height) < 200:
                    continue
            except (ValueError, TypeError):
                pass
            
            # Skip common icon/logo patterns
            if any(x in src.lower() for x in ["logo", "icon", "avatar", "pixel", "transparent.gif"]):
                continue
            
            return urljoin(url, src)
        
        return None
    
    def _extract_body_images(self, soup: BeautifulSoup, url: str, limit: int = 10) -> List[str]:
        """
        Extract all relevant images from the body content.
        
        Args:
            soup: BeautifulSoup object
            url: Base URL for resolving relative paths
            limit: Maximum number of images to extract
            
        Returns:
            List of image URLs
        """
        images = []
        seen_urls = set()
        
        # Look for images in main content areas
        content_areas = soup.find_all(["article", "main", "div"], class_=re.compile(r"(content|article|post|entry|body)", re.I))
        if not content_areas:
            content_areas = [soup]
        
        for area in content_areas:
            for img in area.find_all("img"):
                if len(images) >= limit:
                    break
                
                src = img.get("src") or img.get("data-src")
                if not src:
                    continue
                
                img_url = urljoin(url, src)
                
                # Skip duplicates
                if img_url in seen_urls:
                    continue
                
                # Skip tiny images and common icons
                width = img.get("width", "")
                height = img.get("height", "")
                
                try:
                    if width and int(width) < 100:
                        continue
                    if height and int(height) < 100:
                        continue
                except (ValueError, TypeError):
                    pass
                
                # Skip common non-content images
                if any(x in src.lower() for x in ["logo", "icon", "avatar", "pixel", "transparent.gif", "spacer", "tracking"]):
                    continue
                
                images.append(img_url)
                seen_urls.add(img_url)
        
        return images
    
    def _extract_meta_description(self, soup: BeautifulSoup) -> Optional[str]:
        """
        Extract meta description for summary.
        
        Args:
            soup: BeautifulSoup object
            
        Returns:
            Description text or None
        """
        # Try standard meta description
        meta_desc = soup.find("meta", attrs={"name": "description"})
        if meta_desc and meta_desc.get("content"):
            return meta_desc["content"].strip()
        
        # Try OpenGraph description
        og_desc = soup.find("meta", property="og:description")
        if og_desc and og_desc.get("content"):
            return og_desc["content"].strip()
        
        # Try Twitter description
        twitter_desc = soup.find("meta", attrs={"name": "twitter:description"})
        if twitter_desc and twitter_desc.get("content"):
            return twitter_desc["content"].strip()
        
        return None
    
    def _extract_keywords(self, soup: BeautifulSoup) -> List[str]:
        """
        Extract keywords/tags from page.
        
        Args:
            soup: BeautifulSoup object
            
        Returns:
            List of keywords
        """
        keywords = []
        
        # Try meta keywords
        meta_keywords = soup.find("meta", attrs={"name": "keywords"})
        if meta_keywords and meta_keywords.get("content"):
            keywords.extend([k.strip() for k in meta_keywords["content"].split(",") if k.strip()])
        
        # Try article tags (common in WordPress, Medium, etc.)
        for tag_elem in soup.find_all(["a", "span"], class_=re.compile(r"(tag|category|label)", re.I)):
            tag_text = tag_elem.get_text(strip=True)
            if tag_text and len(tag_text) < 30:  # Reasonable tag length
                keywords.append(tag_text)
        
        # Remove duplicates while preserving order
        seen = set()
        unique_keywords = []
        for k in keywords:
            k_lower = k.lower()
            if k_lower not in seen:
                seen.add(k_lower)
                unique_keywords.append(k)
        
        return unique_keywords[:20]  # Limit to 20 keywords
    
    def _extract_title(self, soup: BeautifulSoup) -> Optional[str]:
        """
        Extract page title.
        
        Args:
            soup: BeautifulSoup object
            
        Returns:
            Title text or None
        """
        # Try OpenGraph title
        og_title = soup.find("meta", property="og:title")
        if og_title and og_title.get("content"):
            return og_title["content"].strip()
        
        # Try regular title tag
        title_tag = soup.find("title")
        if title_tag:
            return title_tag.get_text(strip=True)
        
        # Try h1
        h1 = soup.find("h1")
        if h1:
            return h1.get_text(strip=True)
        
        return None
    
    def crawl_url(self, url: str) -> Dict:
        """
        Crawl a URL and extract rich content.
        
        Args:
            url: URL to crawl
            
        Returns:
            Dictionary with extracted content:
            {
                "url": str,
                "title": str,
                "text": str (main content),
                "summary": str (meta description),
                "main_image": str (URL),
                "images": List[str] (URLs),
                "keywords": List[str],
                "success": bool,
                "error": str (if failed)
            }
        """
        result = {
            "url": url,
            "title": "",
            "text": "",
            "summary": "",
            "main_image": None,
            "images": [],
            "keywords": [],
            "success": False,
            "error": None,
        }
        
        try:
            # Fetch HTML
            html = self._fetch_html(url)
            if not html:
                result["error"] = "Failed to fetch HTML"
                return result
            
            # Parse with BeautifulSoup
            soup = BeautifulSoup(html, "lxml")
            
            # Extract title
            result["title"] = self._extract_title(soup) or ""
            
            # Extract main content using trafilatura
            downloaded = trafilatura.fetch_url(url, no_ssl=True)
            if downloaded:
                text = trafilatura.extract(downloaded, include_comments=False, include_tables=True)
                if text:
                    result["text"] = re.sub(r"\s+\n", "\n", text.strip())
            
            # If trafilatura fails, try with the HTML we already have
            if not result["text"]:
                text = trafilatura.extract(html, include_comments=False, include_tables=True)
                if text:
                    result["text"] = re.sub(r"\s+\n", "\n", text.strip())
            
            # Extract metadata
            result["summary"] = self._extract_meta_description(soup) or ""
            result["main_image"] = self._extract_main_image(soup, url)
            result["images"] = self._extract_body_images(soup, url)
            result["keywords"] = self._extract_keywords(soup)
            
            result["success"] = True
            
        except Exception as e:
            result["error"] = f"Unexpected error: {str(e)}"
            print(f"[UniversalCrawler] Error crawling {url}: {e}")
        
        return result


# Convenience function for easy usage
def crawl_url(url: str, timeout: int = 20) -> Dict:
    """
    Crawl a URL and extract rich content (convenience function).
    
    Args:
        url: URL to crawl
        timeout: Request timeout in seconds
        
    Returns:
        Dictionary with extracted content
    """
    crawler = UniversalCrawler(timeout=timeout)
    return crawler.crawl_url(url)
