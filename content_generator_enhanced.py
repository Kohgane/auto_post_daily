#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Enhanced Content Generator for Blog Automation
Implements comprehensive content generation with:
- High-quality content using latest LLM models
- Natural Korean translation
- Auto image crawling and insertion with source attribution
- Summary and conclusion generation
- Title generation from summary
- Monetization features (product links, AdSense)
"""

import os
import re
import json
import logging
import requests
from typing import Dict, List, Optional, Tuple
from datetime import datetime
from bs4 import BeautifulSoup
from urllib.parse import quote_plus, urljoin

# Import existing utilities
from utils.translate_pipeline import translate_ko, summarize_then_translate
from utils.images_enhanced import select_hero_image, extract_content_images
from crawler.universal_crawler import UniversalCrawler

logger = logging.getLogger(__name__)


class EnhancedContentGenerator:
    """
    Comprehensive content generator with all automation features.
    """
    
    def __init__(self, openai_api_key: Optional[str] = None):
        """
        Initialize the content generator.
        
        Args:
            openai_api_key: OpenAI API key for LLM features
        """
        self.openai_api_key = openai_api_key or os.getenv("OPENAI_API_KEY")
        self.crawler = UniversalCrawler(timeout=20)
        
    def generate_rich_content(self, topic: str, language: str = "en", 
                             min_paragraphs: int = 5) -> str:
        """
        Generate high-quality, in-depth content using latest language models.
        
        Args:
            topic: Content topic
            language: Target language ('en' or 'ko')
            min_paragraphs: Minimum number of paragraphs
            
        Returns:
            Rich HTML content
        """
        if not self.openai_api_key:
            logger.warning("[CONTENT_GEN] No OpenAI API key, using fallback")
            return self._generate_fallback_content(topic, language)
        
        try:
            from openai import OpenAI
            client = OpenAI(api_key=self.openai_api_key)
            
            # System prompt for high-quality content generation
            system_prompt = """You are an expert content writer creating in-depth blog posts.
            Generate comprehensive, well-structured content with:
            - Clear introduction explaining the topic
            - Multiple detailed sections with practical insights
            - Real-world examples and use cases
            - Actionable tips and recommendations
            - Use HTML tags: <h2> for sections, <p> for paragraphs, <ul>/<li> for lists
            - Make content engaging and informative
            - Minimum 800 words"""
            
            if language == "ko":
                system_prompt += "\n- Write in natural, professional Korean"
            
            # Generate content
            logger.info(f"[CONTENT_GEN] Generating content for topic: {topic}")
            response = client.chat.completions.create(
                model="gpt-4o-mini",  # Latest efficient model
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"Write a comprehensive blog post about: {topic}"}
                ],
                max_tokens=2500,
                temperature=0.7
            )
            
            content = response.choices[0].message.content.strip()
            logger.info(f"[CONTENT_GEN] Generated {len(content)} characters")
            
            return content
            
        except Exception as e:
            logger.error(f"[CONTENT_GEN] OpenAI generation failed: {e}")
            return self._generate_fallback_content(topic, language)
    
    def _generate_fallback_content(self, topic: str, language: str) -> str:
        """Generate basic content when LLM is unavailable."""
        if language == "ko":
            return f"""<h2>{topic} 소개</h2>
            <p>{topic}에 대한 전문적인 분석과 인사이트를 제공합니다.</p>
            <h2>핵심 포인트</h2>
            <ul>
                <li>체계적인 접근 방법</li>
                <li>실전 적용 가능한 팁</li>
                <li>최신 트렌드 반영</li>
            </ul>"""
        else:
            return f"""<h2>Introduction to {topic}</h2>
            <p>A comprehensive guide covering key aspects of {topic}.</p>
            <h2>Key Points</h2>
            <ul>
                <li>Systematic approach</li>
                <li>Practical implementation</li>
                <li>Latest trends</li>
            </ul>"""
    
    def translate_to_korean(self, english_text: str) -> str:
        """
        Translate English content to natural Korean.
        Uses existing translate_pipeline with multiple fallbacks.
        
        Args:
            english_text: English text to translate
            
        Returns:
            Korean translation
        """
        return translate_ko(english_text)
    
    def crawl_related_images(self, topic: str, keywords: List[str], 
                            max_images: int = 5) -> List[Dict[str, str]]:
        """
        Crawl related images from web with source attribution.
        
        Args:
            topic: Content topic
            keywords: Related keywords
            max_images: Maximum number of images to fetch
            
        Returns:
            List of dicts with 'url', 'source_url', 'source_text'
        """
        images = []
        
        # Use Unsplash API for high-quality images
        unsplash_access_key = os.getenv("UNSPLASH_ACCESS_KEY")
        
        if unsplash_access_key:
            try:
                images = self._fetch_unsplash_images(topic, keywords, 
                                                     max_images, unsplash_access_key)
            except Exception as e:
                logger.warning(f"[IMAGE_CRAWL] Unsplash failed: {e}")
        
        # Fallback to Unsplash Source (no API key required)
        if not images:
            logger.info("[IMAGE_CRAWL] Using Unsplash Source fallback")
            for i, keyword in enumerate(keywords[:max_images]):
                query = quote_plus(keyword)
                images.append({
                    'url': f"https://source.unsplash.com/800x600/?{query}",
                    'source_url': f"https://unsplash.com/s/photos/{query}",
                    'source_text': 'Unsplash',
                    'alt': keyword
                })
        
        logger.info(f"[IMAGE_CRAWL] Collected {len(images)} images")
        return images
    
    def _fetch_unsplash_images(self, topic: str, keywords: List[str], 
                               max_images: int, api_key: str) -> List[Dict[str, str]]:
        """Fetch images from Unsplash API."""
        images = []
        query = " ".join(keywords[:3])
        
        url = "https://api.unsplash.com/search/photos"
        params = {
            'query': query,
            'per_page': max_images,
            'orientation': 'landscape'
        }
        headers = {
            'Authorization': f'Client-ID {api_key}'
        }
        
        response = requests.get(url, params=params, headers=headers, timeout=10)
        response.raise_for_status()
        
        data = response.json()
        for photo in data.get('results', [])[:max_images]:
            images.append({
                'url': photo['urls']['regular'],
                'source_url': photo['links']['html'],
                'source_text': f"Photo by {photo['user']['name']} on Unsplash",
                'alt': photo.get('alt_description') or query
            })
        
        return images
    
    def insert_images_in_content(self, content_html: str, 
                                 images: List[Dict[str, str]]) -> str:
        """
        Insert images into content at appropriate positions with source attribution.
        
        Args:
            content_html: HTML content
            images: List of image dicts with url, source_url, source_text
            
        Returns:
            Content with embedded images
        """
        if not images:
            return content_html
        
        # Parse HTML
        soup = BeautifulSoup(content_html, 'html.parser')
        
        # Find all section headings (h2, h3)
        sections = soup.find_all(['h2', 'h3'])
        
        # Insert images after sections
        images_inserted = 0
        for i, section in enumerate(sections):
            if images_inserted >= len(images):
                break
            
            # Skip first section (usually introduction)
            if i == 0:
                continue
            
            # Get image data
            img_data = images[images_inserted]
            
            # Create image figure with source attribution
            figure = soup.new_tag('figure', style='margin: 20px 0; text-align: center;')
            
            # Create clickable image linking to source
            img_link = soup.new_tag('a', href=img_data['source_url'], 
                                   target='_blank', rel='noopener noreferrer')
            img_tag = soup.new_tag('img', src=img_data['url'], 
                                  alt=img_data.get('alt', ''),
                                  style='max-width: 100%; height: auto; border-radius: 8px;')
            img_link.append(img_tag)
            figure.append(img_link)
            
            # Add caption with source
            figcaption = soup.new_tag('figcaption', 
                                     style='margin-top: 8px; font-size: 0.9em; color: #666;')
            source_link = soup.new_tag('a', href=img_data['source_url'], 
                                      target='_blank', rel='noopener noreferrer')
            source_link.string = img_data.get('source_text', 'Source')
            figcaption.append('출처: ' if 'ko' in str(soup) else 'Source: ')
            figcaption.append(source_link)
            figure.append(figcaption)
            
            # Insert after section
            section.insert_after(figure)
            images_inserted += 1
        
        logger.info(f"[IMAGE_INSERT] Inserted {images_inserted} images with attribution")
        return str(soup)
    
    def generate_summary_and_conclusion(self, content: str) -> str:
        """
        Generate a summary and conclusion section from the content.
        
        Args:
            content: Main content text
            
        Returns:
            HTML summary and conclusion section
        """
        if not self.openai_api_key:
            return self._generate_fallback_summary(content)
        
        try:
            from openai import OpenAI
            client = OpenAI(api_key=self.openai_api_key)
            
            # Extract plain text from HTML
            plain_text = BeautifulSoup(content, 'html.parser').get_text()
            plain_text = plain_text[:4000]  # Limit for token constraints
            
            logger.info("[SUMMARY] Generating summary and conclusion")
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": """Generate a concise summary and conclusion.
                    - Summarize key points in 3-5 bullet points
                    - Add a brief conclusion paragraph
                    - Use HTML: <h2>, <ul>, <li>, <p> tags
                    - Keep it clear and actionable"""},
                    {"role": "user", "content": f"Summarize this content:\n\n{plain_text}"}
                ],
                max_tokens=500,
                temperature=0.5
            )
            
            summary = response.choices[0].message.content.strip()
            logger.info(f"[SUMMARY] Generated {len(summary)} characters")
            
            return f"\n\n{summary}"
            
        except Exception as e:
            logger.error(f"[SUMMARY] Generation failed: {e}")
            return self._generate_fallback_summary(content)
    
    def _generate_fallback_summary(self, content: str) -> str:
        """Generate basic summary when LLM is unavailable."""
        return """
        <h2>요약 및 결론</h2>
        <ul>
            <li>주요 내용을 체계적으로 정리했습니다</li>
            <li>실전 적용 가능한 인사이트를 제공합니다</li>
            <li>지속적인 학습과 개선이 중요합니다</li>
        </ul>
        <p>본 포스트에서 다룬 내용을 바탕으로 실전에 적용해 보시기 바랍니다.</p>
        """
    
    def generate_title_from_summary(self, summary: str) -> str:
        """
        Generate a catchy title from the summary.
        
        Args:
            summary: Summary text
            
        Returns:
            Generated title
        """
        if not self.openai_api_key:
            return "블로그 포스트 제목"
        
        try:
            from openai import OpenAI
            client = OpenAI(api_key=self.openai_api_key)
            
            plain_summary = BeautifulSoup(summary, 'html.parser').get_text()
            plain_summary = plain_summary[:1000]
            
            logger.info("[TITLE_GEN] Generating title from summary")
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": """Generate a catchy, SEO-friendly blog post title.
                    - Keep it under 60 characters
                    - Make it engaging and click-worthy
                    - Include key topic/keyword
                    - Return only the title, no quotes or extra text"""},
                    {"role": "user", "content": f"Generate title for this summary:\n\n{plain_summary}"}
                ],
                max_tokens=100,
                temperature=0.7
            )
            
            title = response.choices[0].message.content.strip()
            # Remove quotes if present
            title = title.strip('"').strip("'")
            logger.info(f"[TITLE_GEN] Generated: {title}")
            
            return title
            
        except Exception as e:
            logger.error(f"[TITLE_GEN] Failed: {e}")
            return "블로그 포스트 제목"
    
    def search_related_products(self, topic: str, keywords: List[str], 
                               max_products: int = 5) -> List[Dict[str, str]]:
        """
        Search for related products on e-commerce sites.
        
        Args:
            topic: Content topic
            keywords: Related keywords
            max_products: Maximum number of products
            
        Returns:
            List of product dicts with name, image, url
        """
        products = []
        
        # Check if we have affiliate configurations
        amazon_tag = os.getenv("AMAZON_ASSOCIATE_TAG")
        coupang_access = os.getenv("COUPANG_ACCESS_KEY")
        
        # For now, generate placeholder product recommendations
        # In production, integrate with Amazon Product API or Coupang API
        search_query = " ".join(keywords[:2])
        
        for i in range(min(max_products, 3)):
            keyword = keywords[i] if i < len(keywords) else topic
            products.append({
                'name': f"{keyword} 추천 상품",
                'image': f"https://source.unsplash.com/400x400/?{quote_plus(keyword)},product",
                'url': f"https://www.amazon.com/s?k={quote_plus(keyword)}&tag={amazon_tag or 'default'}",
                'description': f"{keyword} 관련 베스트셀러 상품"
            })
        
        logger.info(f"[PRODUCT_SEARCH] Found {len(products)} products")
        return products
    
    def insert_product_links(self, content_html: str, 
                           products: List[Dict[str, str]]) -> str:
        """
        Insert product recommendation cards in content.
        
        Args:
            content_html: HTML content
            products: List of product dicts
            
        Returns:
            Content with product cards
        """
        if not products:
            return content_html
        
        # Create product cards HTML
        products_section = '<div class="products-section" style="margin: 30px 0; padding: 20px; background: #f9f9f9; border-radius: 8px;">\n'
        products_section += '<h3 style="margin-bottom: 15px;">관련 추천 상품</h3>\n'
        products_section += '<div class="product-cards" style="display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 15px;">\n'
        
        for product in products:
            products_section += f'''
            <div class="product-card" style="border: 1px solid #ddd; border-radius: 8px; overflow: hidden; background: white;">
                <a href="{product['url']}" target="_blank" rel="noopener noreferrer nofollow" style="text-decoration: none; color: inherit;">
                    <img src="{product['image']}" alt="{product['name']}" style="width: 100%; height: 200px; object-fit: cover;">
                    <div style="padding: 10px;">
                        <h4 style="margin: 0 0 8px 0; font-size: 14px;">{product['name']}</h4>
                        <p style="margin: 0; font-size: 12px; color: #666;">{product.get('description', '')}</p>
                        <button style="margin-top: 10px; padding: 8px 15px; background: #007bff; color: white; border: none; border-radius: 4px; cursor: pointer; width: 100%;">구매하기</button>
                    </div>
                </a>
            </div>
            '''
        
        products_section += '</div>\n'
        products_section += '<p style="margin-top: 15px; font-size: 0.85em; color: #666;">※ 본 글에는 제휴 링크가 포함되어 있습니다. 이 링크를 통해 구매 시, 작성자는 일정 수수료를 받을 수 있습니다.</p>\n'
        products_section += '</div>\n'
        
        # Insert before conclusion or at the end
        if '요약 및 결론' in content_html or 'Summary' in content_html:
            # Insert before summary
            content_html = content_html.replace('<h2>요약 및 결론', 
                                               f'{products_section}<h2>요약 및 결론')
            content_html = content_html.replace('<h2>Summary', 
                                               f'{products_section}<h2>Summary')
        else:
            # Append at the end
            content_html += products_section
        
        logger.info(f"[PRODUCT_INSERT] Added {len(products)} product cards")
        return content_html
    
    def insert_adsense_code(self, content_html: str, 
                          adsense_config: Optional[Dict] = None) -> str:
        """
        Insert Google AdSense code at specified positions.
        
        Args:
            content_html: HTML content
            adsense_config: AdSense configuration dict
            
        Returns:
            Content with AdSense code
        """
        if not adsense_config or not adsense_config.get('enabled'):
            logger.info("[ADSENSE] AdSense disabled or not configured")
            return content_html
        
        adsense_code = adsense_config.get('code', '')
        if not adsense_code:
            logger.warning("[ADSENSE] No AdSense code provided")
            return content_html
        
        insert_after_paragraph = adsense_config.get('insert_after_paragraph', 2)
        
        # Parse HTML
        soup = BeautifulSoup(content_html, 'html.parser')
        
        # Find paragraphs
        paragraphs = soup.find_all('p')
        
        if len(paragraphs) > insert_after_paragraph:
            # Insert after specified paragraph
            target_p = paragraphs[insert_after_paragraph]
            adsense_div = BeautifulSoup(f'<div class="adsense-container" style="margin: 20px 0; text-align: center;">{adsense_code}</div>', 
                                       'html.parser')
            target_p.insert_after(adsense_div)
            logger.info(f"[ADSENSE] Inserted after paragraph {insert_after_paragraph}")
        else:
            # Insert at the end if not enough paragraphs
            adsense_div = BeautifulSoup(f'<div class="adsense-container" style="margin: 20px 0; text-align: center;">{adsense_code}</div>', 
                                       'html.parser')
            soup.append(adsense_div)
            logger.info("[ADSENSE] Inserted at end")
        
        return str(soup)
    
    def generate_complete_post(self, topic: str, keywords: List[str],
                              language: str = "ko",
                              include_products: bool = True,
                              include_adsense: bool = True,
                              adsense_config: Optional[Dict] = None) -> Dict[str, str]:
        """
        Generate a complete blog post with all features.
        
        Args:
            topic: Blog post topic
            keywords: Related keywords
            language: Target language ('ko' or 'en')
            include_products: Whether to include product recommendations
            include_adsense: Whether to include AdSense
            adsense_config: AdSense configuration
            
        Returns:
            Dict with 'title', 'content_html', 'summary', 'hero_image'
        """
        logger.info(f"[POST_GEN] Starting complete post generation for: {topic}")
        
        # Step 1: Generate main content
        if language == "ko":
            # Generate in English first, then translate
            content_en = self.generate_rich_content(topic, language="en")
            content = self.translate_to_korean(content_en)
        else:
            content = self.generate_rich_content(topic, language=language)
        
        # Step 2: Crawl and insert related images
        images = self.crawl_related_images(topic, keywords, max_images=5)
        content = self.insert_images_in_content(content, images)
        
        # Step 3: Generate and append summary/conclusion
        summary = self.generate_summary_and_conclusion(content)
        content += summary
        
        # Step 4: Add product recommendations
        if include_products:
            products = self.search_related_products(topic, keywords)
            content = self.insert_product_links(content, products)
        
        # Step 5: Insert AdSense
        if include_adsense and adsense_config:
            content = self.insert_adsense_code(content, adsense_config)
        
        # Step 6: Generate title from summary
        title = self.generate_title_from_summary(summary)
        
        # Step 7: Select hero image
        hero_image = select_hero_image([], category=topic.lower(), keywords=keywords)
        
        logger.info(f"[POST_GEN] Complete post generated: {len(content)} chars")
        
        return {
            'title': title,
            'content_html': content,
            'summary': BeautifulSoup(summary, 'html.parser').get_text()[:200],
            'hero_image': hero_image,
            'keywords': keywords
        }


def load_config() -> Dict:
    """Load configuration from config.yaml."""
    try:
        import yaml
        with open('config.yaml', 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)
    except Exception as e:
        logger.warning(f"[CONFIG] Failed to load config.yaml: {e}")
        return {}


if __name__ == "__main__":
    # Example usage
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Initialize generator
    generator = EnhancedContentGenerator()
    
    # Generate a complete post
    post = generator.generate_complete_post(
        topic="인공지능과 미래 기술",
        keywords=["AI", "머신러닝", "딥러닝", "자동화", "미래"],
        language="ko",
        include_products=True,
        include_adsense=True,
        adsense_config=load_config().get('ads', {}).get('adsense', {})
    )
    
    print(f"\n=== Generated Post ===")
    print(f"Title: {post['title']}")
    print(f"Hero Image: {post['hero_image']}")
    print(f"Content Length: {len(post['content_html'])} chars")
    print(f"Summary: {post['summary']}")
    
    # Save to file
    output_file = "posts/generated_post.html"
    os.makedirs("posts", exist_ok=True)
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(f"<h1>{post['title']}</h1>\n")
        f.write(post['content_html'])
    
    print(f"\n✓ Post saved to: {output_file}")
