#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Enhanced Auto Post Script - 통합 블로그 자동화 시스템
All-in-one blog automation system with comprehensive features:
- High-quality content generation using latest LLM
- Natural Korean translation
- Automatic image crawling and insertion with attribution
- Summary and title generation
- Product recommendations and monetization
- Google AdSense integration
"""

import os
import sys
import logging
import yaml
import argparse
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional

# Add current directory to path
sys.path.insert(0, str(Path(__file__).parent))

from content_generator_enhanced import EnhancedContentGenerator
from utils.notifier import Notifier

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('enhanced_auto_post.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


def load_config(config_path: str = 'config.yaml') -> Dict:
    """
    Load configuration from YAML file.
    
    Args:
        config_path: Path to config file
        
    Returns:
        Configuration dictionary
    """
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
            logger.info(f"[CONFIG] Loaded configuration from {config_path}")
            return config
    except FileNotFoundError:
        logger.warning(f"[CONFIG] Config file not found: {config_path}, using defaults")
        return {}
    except Exception as e:
        logger.error(f"[CONFIG] Error loading config: {e}")
        return {}


def load_topics(topics_file: str = 'topics_sources.yaml') -> List[Dict]:
    """
    Load topics from YAML file.
    
    Args:
        topics_file: Path to topics file
        
    Returns:
        List of topic dictionaries
    """
    try:
        with open(topics_file, 'r', encoding='utf-8') as f:
            data = yaml.safe_load(f)
            topics = data.get('topics', [])
            logger.info(f"[TOPICS] Loaded {len(topics)} topics from {topics_file}")
            return topics
    except Exception as e:
        logger.error(f"[TOPICS] Error loading topics: {e}")
        return []


def publish_to_wordpress(post_data: Dict, config: Dict) -> bool:
    """
    Publish post to WordPress.
    
    Args:
        post_data: Post content data
        config: WordPress configuration
        
    Returns:
        True if successful
    """
    try:
        from wordpress_xmlrpc import Client, WordPressPost
        from wordpress_xmlrpc.methods.posts import NewPost
        
        wp_config = config.get('wordpress', {})
        if not wp_config.get('enabled'):
            logger.info("[WP] WordPress publishing disabled")
            return False
        
        xmlrpc_url = wp_config.get('xmlrpc_url')
        username = wp_config.get('username')
        password = wp_config.get('app_password')
        
        if not all([xmlrpc_url, username, password]):
            logger.error("[WP] Missing WordPress credentials")
            return False
        
        # Create WordPress client
        client = Client(xmlrpc_url, username, password)
        
        # Create post
        post = WordPressPost()
        post.title = post_data['title']
        post.content = post_data['content_html']
        post.post_status = wp_config.get('default_status', 'draft')
        
        # Set featured image if available
        if post_data.get('hero_image'):
            # Note: Featured image upload requires additional implementation
            pass
        
        # Publish
        post_id = client.call(NewPost(post))
        logger.info(f"[WP] Published post ID: {post_id}")
        
        return True
        
    except ImportError:
        logger.error("[WP] wordpress-xmlrpc library not installed")
        return False
    except Exception as e:
        logger.error(f"[WP] Publishing failed: {e}")
        return False


def publish_to_blogger(post_data: Dict, config: Dict) -> bool:
    """
    Publish post to Blogger.
    
    Args:
        post_data: Post content data
        config: Blogger configuration
        
    Returns:
        True if successful
    """
    try:
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
        
        blogger_config = config.get('blogger', {})
        if not blogger_config.get('enabled'):
            logger.info("[BLOGGER] Blogger publishing disabled")
            return False
        
        blog_id = blogger_config.get('blog_id')
        token_file = blogger_config.get('token_file', 'token.json')
        
        if not os.path.exists(token_file):
            logger.error(f"[BLOGGER] Token file not found: {token_file}")
            return False
        
        # Load credentials
        creds = Credentials.from_authorized_user_file(token_file)
        service = build('blogger', 'v3', credentials=creds)
        
        # Create post
        post_body = {
            'kind': 'blogger#post',
            'title': post_data['title'],
            'content': post_data['content_html']
        }
        
        is_draft = blogger_config.get('publish', False) == False
        
        # Insert post
        if is_draft:
            request = service.posts().insert(blogId=blog_id, body=post_body, isDraft=True)
        else:
            request = service.posts().insert(blogId=blog_id, body=post_body)
        
        response = request.execute()
        logger.info(f"[BLOGGER] Published post: {response.get('url')}")
        
        return True
        
    except ImportError:
        logger.error("[BLOGGER] google-api-python-client library not installed")
        return False
    except Exception as e:
        logger.error(f"[BLOGGER] Publishing failed: {e}")
        return False


def send_notifications(post_data: Dict, config: Dict, success: bool = True):
    """
    Send notifications about post generation.
    
    Args:
        post_data: Post data
        config: Configuration
        success: Whether generation was successful
    """
    telegram_config = config.get('telegram', {})
    
    if not telegram_config.get('enabled'):
        return
    
    bot_token = telegram_config.get('bot_token')
    chat_id = telegram_config.get('chat_id')
    
    if not bot_token or not chat_id:
        logger.warning("[NOTIFY] Telegram credentials missing")
        return
    
    if success:
        message = f"""✅ 블로그 포스트 생성 완료

📝 제목: {post_data['title']}
📊 콘텐츠 길이: {len(post_data['content_html'])} 글자
🖼️ 히어로 이미지: 설정됨
⏰ 생성 시간: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

요약: {post_data['summary'][:100]}...
"""
    else:
        message = f"""❌ 블로그 포스트 생성 실패

⏰ 시간: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
상세 로그를 확인해주세요.
"""
    
    try:
        Notifier.send_telegram(bot_token, chat_id, message)
        logger.info("[NOTIFY] Notification sent")
    except Exception as e:
        logger.error(f"[NOTIFY] Failed to send notification: {e}")


def save_post_locally(post_data: Dict, output_dir: str = 'posts') -> str:
    """
    Save generated post to local file.
    
    Args:
        post_data: Post data
        output_dir: Output directory
        
    Returns:
        Path to saved file
    """
    os.makedirs(output_dir, exist_ok=True)
    
    # Generate filename
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    filename = f"post_{timestamp}.html"
    filepath = os.path.join(output_dir, filename)
    
    # Create HTML document
    html_content = f"""<!DOCTYPE html>
<html lang="ko">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{post_data['title']}</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
            max-width: 800px;
            margin: 0 auto;
            padding: 20px;
            line-height: 1.6;
        }}
        h1 {{
            color: #333;
            margin-bottom: 10px;
        }}
        h2 {{
            color: #555;
            margin-top: 30px;
            margin-bottom: 15px;
        }}
        img {{
            max-width: 100%;
            height: auto;
        }}
        .meta {{
            color: #666;
            font-size: 0.9em;
            margin-bottom: 30px;
        }}
    </style>
</head>
<body>
    <h1>{post_data['title']}</h1>
    <div class="meta">
        생성 시간: {datetime.now().strftime('%Y년 %m월 %d일 %H:%M:%S')}
    </div>
    {post_data['content_html']}
</body>
</html>
"""
    
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(html_content)
    
    logger.info(f"[SAVE] Post saved to {filepath}")
    return filepath


def main():
    """Main execution function."""
    parser = argparse.ArgumentParser(
        description='Enhanced Blog Auto-Posting System'
    )
    parser.add_argument(
        '--topic',
        type=str,
        help='Blog post topic (overrides topics file)'
    )
    parser.add_argument(
        '--keywords',
        type=str,
        help='Comma-separated keywords'
    )
    parser.add_argument(
        '--language',
        type=str,
        default='ko',
        choices=['ko', 'en'],
        help='Content language (default: ko)'
    )
    parser.add_argument(
        '--no-products',
        action='store_true',
        help='Disable product recommendations'
    )
    parser.add_argument(
        '--no-adsense',
        action='store_true',
        help='Disable AdSense insertion'
    )
    parser.add_argument(
        '--publish',
        action='store_true',
        help='Publish to configured platforms (default: save locally only)'
    )
    parser.add_argument(
        '--config',
        type=str,
        default='config.yaml',
        help='Path to config file (default: config.yaml)'
    )
    
    args = parser.parse_args()
    
    logger.info("=" * 80)
    logger.info("Enhanced Blog Auto-Posting System Starting")
    logger.info("=" * 80)
    
    # Load configuration
    config = load_config(args.config)
    
    # Determine topic and keywords
    if args.topic:
        topic = args.topic
        keywords = args.keywords.split(',') if args.keywords else [topic]
    else:
        # Load from topics file
        topics = load_topics()
        if not topics:
            logger.error("[MAIN] No topics available")
            return 1
        
        # Use first topic
        topic_data = topics[0]
        topic = topic_data.get('name', 'Tech News')
        keywords = topic_data.get('keywords', [topic])
    
    logger.info(f"[MAIN] Topic: {topic}")
    logger.info(f"[MAIN] Keywords: {keywords}")
    logger.info(f"[MAIN] Language: {args.language}")
    
    try:
        # Initialize content generator
        generator = EnhancedContentGenerator(
            openai_api_key=os.getenv('OPENAI_API_KEY')
        )
        
        # Get AdSense config
        adsense_config = config.get('ads', {}).get('adsense', {}) if not args.no_adsense else None
        
        # Generate complete post
        logger.info("[MAIN] Generating complete post...")
        post_data = generator.generate_complete_post(
            topic=topic,
            keywords=keywords,
            language=args.language,
            include_products=not args.no_products,
            include_adsense=not args.no_adsense,
            adsense_config=adsense_config
        )
        
        # Save locally
        output_file = save_post_locally(post_data, config.get('posts_dir', 'posts'))
        logger.info(f"[MAIN] Post saved: {output_file}")
        
        # Publish if requested
        if args.publish:
            logger.info("[MAIN] Publishing to configured platforms...")
            
            # Publish to WordPress
            if config.get('wordpress', {}).get('enabled'):
                wp_success = publish_to_wordpress(post_data, config)
                if wp_success:
                    logger.info("[MAIN] ✓ WordPress publishing successful")
                else:
                    logger.warning("[MAIN] ✗ WordPress publishing failed")
            
            # Publish to Blogger
            if config.get('blogger', {}).get('enabled'):
                blogger_success = publish_to_blogger(post_data, config)
                if blogger_success:
                    logger.info("[MAIN] ✓ Blogger publishing successful")
                else:
                    logger.warning("[MAIN] ✗ Blogger publishing failed")
        
        # Send notifications
        send_notifications(post_data, config, success=True)
        
        logger.info("=" * 80)
        logger.info("✓ Blog post generation completed successfully!")
        logger.info(f"Title: {post_data['title']}")
        logger.info(f"Output: {output_file}")
        logger.info("=" * 80)
        
        return 0
        
    except Exception as e:
        logger.error(f"[MAIN] Fatal error: {e}", exc_info=True)
        
        # Send failure notification
        send_notifications({}, config, success=False)
        
        return 1


# ... (파일의 다른 부분은 그대로 둡니다) ...

if __name__ == "__main__":
    # ... (try 블록의 다른 부분은 그대로 둡니다) ...
    try:
        # ... (기존 로직) ...
        result_message = f"[SUCCESS] V{BLOG_VERSION}\n\nTopic: {topic}\nTitle: {title_ko}\nWP: {wordpress_url}\nBlog: {blogger_url}"
        
        # 텔레그램 메시지 보내는 부분을 삭제하고, 결과만 터미널에 출력합니다.
        # send_telegram_message(result_message) 
        print(result_message)

    except Exception as e:
        error_message = f"[ERROR] V{BLOG_VERSION} in enhanced_auto_post.py: {e}"
        # send_telegram_message(error_message)
        print(error_message) # 에러도 터미널에 출력합니다.
    sys.exit(main())
