#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deploy script that generates content and publishes to WordPress/Blogger.
Uses publishers.wordpress_rest with fallback to wordpress_xmlrpc.
"""
import os
import sys
import logging
from datetime import datetime

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def mock_crawl_data():
    """Generate mock crawled data for testing."""
    return [
        {
            'title': 'Latest Tech Innovations in AI and Robotics',
            'url': 'https://example.com/article1',
            'og_image': 'https://via.placeholder.com/1200x630/0066cc/ffffff?text=AI+Robotics',
            'image': 'https://via.placeholder.com/800x600',
            'text': '''Artificial intelligence and robotics are rapidly transforming our world. 
            Recent breakthroughs in machine learning have enabled robots to perform complex tasks 
            with unprecedented accuracy. These innovations are being applied across industries, 
            from manufacturing to healthcare. Experts predict that AI-powered robots will become 
            commonplace in homes and workplaces within the next decade. The technology continues 
            to evolve, with new capabilities emerging every day. Companies are investing heavily 
            in research and development to stay competitive in this fast-growing field.''',
            'summary': 'AI and robotics are transforming industries with breakthrough innovations.',
            'buy_link': 'https://www.amazon.com/s?k=ai+robot'
        },
        {
            'title': 'Best Drones for Photography in 2025',
            'url': 'https://www.theverge.com/drones',
            'image': 'https://via.placeholder.com/800x600/00cc66/ffffff?text=Drones',
            'text': '''The drone market has exploded in recent years, offering photographers 
            unprecedented aerial perspectives. Modern drones feature 4K cameras, intelligent 
            flight modes, and obstacle avoidance systems. Professional photographers are using 
            these devices to capture stunning landscapes and event footage. Consumer models 
            have become more affordable while maintaining excellent image quality.''',
            'buy_link': 'https://www.coupang.com/np/search?q=drone'
        },
        {
            'title': 'Cryptocurrency Hardware Wallets: A Complete Guide',
            'url': 'https://techcrunch.com/crypto-wallets',
            'og_image': 'https://via.placeholder.com/1200x630/cc6600/ffffff?text=Crypto+Wallet',
            'text': '''Hardware wallets provide the most secure way to store cryptocurrency. 
            These devices keep private keys offline, protecting them from hackers. Popular 
            models include Ledger and Trezor, which support multiple cryptocurrencies. Setting 
            up a hardware wallet is straightforward, and they're essential for anyone holding 
            significant crypto assets.''',
            'buy_link': 'https://www.amazon.com/s?k=ledger+wallet'
        },
        {
            'title': 'VR Headsets Comparison: Quest 3 vs PSVR2',
            'url': 'https://www.cnet.com/vr-headsets',
            'image': 'https://via.placeholder.com/800x600/6600cc/ffffff?text=VR+Headset',
            'text': '''Virtual reality has reached new heights with the latest generation of 
            headsets. The Meta Quest 3 offers wireless freedom and a vast app library, while 
            PSVR2 provides stunning visuals for PlayStation 5 gamers. Both devices feature 
            improved comfort and tracking compared to previous models.''',
            'buy_link': 'https://www.bestbuy.com/vr'
        }
    ]

def main():
    """Main deployment function."""
    logger.info("=== Starting deployment ===")
    
    # Get environment variables
    wp_site = os.getenv('WP_SITE_URL', '')
    wp_user = os.getenv('WP_USERNAME', '')
    wp_app = os.getenv('WP_APP_PASSWORD', '')
    wp_post_status = os.getenv('WP_POST_STATUS', 'draft')
    
    wp_xmlrpc_url = os.getenv('WP_XMLRPC_URL', '')
    wp_password = os.getenv('WP_PASSWORD', '')
    
    # Mock crawled data
    logger.info("Generating mock crawled data...")
    crawled = mock_crawl_data()
    logger.info(f"Generated {len(crawled)} mock articles")
    
    # Build post using generators
    logger.info("Building post content...")
    from content.generators import build_post, render_html
    
    post = build_post(crawled, category='tech')
    
    # Print logs
    logger.info("Content generation logs:")
    for log in post['logs']:
        logger.info(f"  {log}")
    
    # Render HTML
    html = render_html(post)
    logger.info(f"Generated HTML ({len(html)} chars)")
    
    # Save to file
    os.makedirs('out', exist_ok=True)
    output_path = f"out/post_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html)
    logger.info(f"Saved HTML to {output_path}")
    
    # Publish to WordPress if credentials provided
    if wp_site and wp_user and wp_app:
        logger.info(f"Publishing to WordPress (status={wp_post_status})...")
        try:
            from publishers import wordpress_rest
            result = wordpress_rest.publish(
                wp_site=wp_site,
                wp_user=wp_user,
                wp_app=wp_app,
                title=post['title'],
                html=html,
                status=wp_post_status,
                hero_image_url=post.get('hero_image_url')
            )
            
            if result:
                logger.info(f"✓ Published via REST API: {result.get('link', 'N/A')}")
            else:
                logger.warning("REST API failed, trying XML-RPC fallback...")
                if wp_xmlrpc_url and wp_password:
                    from publishers import wordpress_xmlrpc
                    result = wordpress_xmlrpc.publish(
                        xmlrpc_url=wp_xmlrpc_url,
                        username=wp_user,
                        password=wp_password,
                        title=post['title'],
                        html=html
                    )
                    logger.info(f"✓ Published via XML-RPC: {result.get('link', 'N/A')}")
                    logger.warning("Note: Draft status may not be enforced via XML-RPC")
                else:
                    logger.error("XML-RPC fallback not available (missing credentials)")
        except Exception as e:
            logger.error(f"Publishing failed: {e}")
    else:
        logger.info("Skipping WordPress publish (no credentials)")
    
    # Blogger publishing would go here if needed
    
    logger.info("=== Deployment complete ===")
    logger.info(f"\nSummary:")
    logger.info(f"  Title: {post['title']}")
    logger.info(f"  Hero: {post.get('hero_image_url', 'N/A')}")
    logger.info(f"  Summary EN: {len(post['summary_en'])} chars")
    logger.info(f"  Summary KR: {len(post['summary_kr'])} chars")
    logger.info(f"  Article: {len(post['article_html'])} chars")
    logger.info(f"  Cards: {len(post['cards'])} items")
    
    return 0

if __name__ == '__main__':
    sys.exit(main())
