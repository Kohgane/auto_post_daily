# content/generators.py
# -*- coding: utf-8 -*-
import os, re, logging, random, base64, json, urllib.parse
from datetime import datetime
from typing import List, Dict, Tuple
from bs4 import BeautifulSoup as BS
from jinja2 import Environment, FileSystemLoader

TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), "templates")
env = Environment(loader=FileSystemLoader(TEMPLATE_DIR))
logger = logging.getLogger("generators")
logger.setLevel(os.getenv("LOG_LEVEL", "INFO"))

# Expanded product title keywords including robotics/crypto/hardware
PRODUCT_TITLE_KEYWORDS = [
    "phone", "smartphone", "iphone", "galaxy", "pixel",
    "laptop", "macbook", "thinkpad", "tablet", "ipad",
    "camera", "lens", "sony", "canon", "nikon",
    "watch", "smartwatch", "apple watch", "galaxy watch",
    "headphone", "airpods", "buds", "earbuds",
    "speaker", "alexa", "echo", "homepod",
    "tv", "monitor", "display",
    "drone", "robot", "robotics", "ai", "gpu", "miner", "rig", "asic",
    "ledger", "hardware wallet", "vr", "headset", "controller",
    "bitcoin", "ethereum", "crypto", "blockchain"
]

SHOP_DOMAINS = ["amazon", "coupang", "smartstore", "store.naver", "bestbuy", "newegg", "shop", "buy", "store", "ebay", "gmarket"]
NEWS_DOMAINS = ["theverge", "arstechnica", "techcrunch", "engadget", "wired", "cnet", "news.com", "news", "blog", "article", "medium", "ycombinator"]

def _strip_code_blocks(text: str) -> str:
    """Remove code blocks from text to prevent code showing in body."""
    if not text:
        return ""
    # Remove markdown code blocks
    text = re.sub(r"```[\s\S]*?```", "", text)
    text = re.sub(r"`[^`]+`", "", text)
    # Remove HTML pre/code tags
    text = re.sub(r"<pre[\s\S]*?</pre>", "", text, flags=re.IGNORECASE)
    text = re.sub(r"<code[\s\S]*?</code>", "", text, flags=re.IGNORECASE)
    return text.strip()

def _sanitize_text(text: str, max_chars: int = 500) -> str:
    """Clean and limit text."""
    if not text:
        return ""
    text = _strip_code_blocks(text)
    text = re.sub(r'\s+', ' ', text).strip()
    if len(text) > max_chars:
        # Account for ellipsis in the limit
        text = text[:max_chars-3].rsplit(' ', 1)[0] + '...'
    return text

def select_hero(crawled: List[Dict]) -> Tuple[str, str]:
    """
    Select hero image with priority: og_image -> image -> first <img> -> placeholder
    Returns (url, source)
    """
    for item in crawled:
        og_img = item.get('og_image', '')
        if og_img and og_img.startswith(('http://', 'https://')):
            return (og_img, 'og_image')
    
    for item in crawled:
        img = item.get('image', '')
        if img and img.startswith(('http://', 'https://')):
            return (img, 'image field')
    
    for item in crawled:
        html = item.get('html', '') or item.get('text', '')
        if html:
            soup = BS(html, 'html.parser')
            img_tag = soup.find('img', src=True)
            if img_tag and img_tag['src'].startswith(('http://', 'https://')):
                return (img_tag['src'], 'first img tag')
    
    placeholder = f"https://via.placeholder.com/1200x630/cccccc/333333?text=Article+Image"
    return (placeholder, 'placeholder')

def summarize_text(text: str, sentences: int = 8, max_chars: int = 1200) -> str:
    """
    Summarize text by extracting sentences.
    Returns up to `sentences` sentences, trimmed to max_chars.
    """
    if not text:
        return ""
    
    text = _strip_code_blocks(text)
    # Split into sentences (handle single or multiple spaces)
    sents = re.split(r'[.!?]+\s*', text)
    sents = [s.strip() for s in sents if len(s.strip()) > 10]
    
    if not sents:
        return ""
    
    summary = '. '.join(sents[:sentences])
    if summary and not summary.endswith('.'):
        summary += '.'
    
    if len(summary) > max_chars:
        summary = summary[:max_chars].rsplit(' ', 1)[0]
        if not summary.endswith('.'):
            summary += '...'
    
    return summary

def translate_ko(text: str) -> str:
    """
    Translate to Korean. Fallback to prefixed English if translation fails.
    """
    if not text:
        return "자동 한글 요약: (내용 없음)"
    
    # Try GCP Translate
    try:
        from google.cloud import translate_v2 as translate
        gcp_creds = os.getenv('GCP_CREDENTIALS_JSON_B64')
        if gcp_creds:
            import tempfile
            creds_json = base64.b64decode(gcp_creds).decode('utf-8')
            with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
                f.write(creds_json)
                creds_path = f.name
            os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = creds_path
            client = translate.Client()
            result = client.translate(text, target_language='ko')
            return result['translatedText']
    except Exception as e:
        logger.debug(f"GCP Translate failed: {e}")
    
    # Try Papago
    try:
        import requests
        client_id = os.getenv('PAPAGO_CLIENT_ID')
        client_secret = os.getenv('PAPAGO_CLIENT_SECRET')
        if client_id and client_secret:
            url = "https://openapi.naver.com/v1/papago/n2mt"
            headers = {
                'X-Naver-Client-Id': client_id,
                'X-Naver-Client-Secret': client_secret
            }
            data = {'source': 'en', 'target': 'ko', 'text': text[:5000]}
            resp = requests.post(url, headers=headers, data=data, timeout=10)
            if resp.status_code == 200:
                return resp.json()['message']['result']['translatedText']
    except Exception as e:
        logger.debug(f"Papago failed: {e}")
    
    # Fallback: return prefixed English
    return f"자동 한글 요약: {text[:500]}"

def classify_link(url: str) -> str:
    """
    Classify URL and return Korean button text.
    Returns: '구매하기' (product), '기사보기' (article/news), '출처' (generic)
    """
    if not url:
        return "출처"
    
    url_lower = url.lower()
    
    # Check for shop domains
    if any(domain in url_lower for domain in SHOP_DOMAINS):
        return "구매하기"
    
    # Check for news/article domains
    if any(domain in url_lower for domain in NEWS_DOMAINS):
        return "기사보기"
    
    return "출처"

def build_cards(crawled: List[Dict], limit: int = 6) -> List[Dict]:
    """
    Build recommendation cards with minimum guarantee of `limit` cards.
    Each card: {title, image, url, btn_text, review}
    Uses buy_link if present; else if url points to shop domains use that; 
    else keeps the URL (classified by domain into product/article/source buttons).
    """
    cards = []
    region = os.getenv('REGION', 'us').lower()
    
    for item in crawled:
        title = item.get('title', 'Article')
        buy_link = item.get('buy_link', '')
        original_url = item.get('url', '')
        
        # Determine final URL according to priority
        if buy_link:
            # Priority 1: use buy_link if present
            final_url = buy_link
        elif original_url:
            # Priority 2: use original URL (will be classified appropriately)
            final_url = original_url
        else:
            # No URL at all, construct search link based on title
            query = urllib.parse.quote(title)
            if region == 'kr':
                final_url = f"https://www.coupang.com/np/search?q={query}"
            else:
                final_url = f"https://www.amazon.com/s?k={query}"
        
        image = item.get('image', '') or item.get('og_image', '')
        if not image or not image.startswith(('http://', 'https://')):
            image = "https://via.placeholder.com/300x200/eeeeee/666666?text=Product"
        
        text = item.get('text', '') or item.get('summary', '')
        review = _sanitize_text(text, max_chars=90)
        
        btn_text = classify_link(final_url)
        
        cards.append({
            'title': title[:80],
            'image': image,
            'url': final_url,
            'btn_text': btn_text,
            'review': review
        })
    
    # Guarantee minimum cards
    while len(cards) < limit:
        cards.append({
            'title': 'Related Product',
            'image': 'https://via.placeholder.com/300x200/eeeeee/666666?text=Product',
            'url': f"https://www.amazon.com/s?k=tech+gadget",
            'btn_text': '구매하기',
            'review': 'Explore related products and recommendations.'
        })
    
    return cards[:limit]

def build_sections(crawled: List[Dict], min_chars: int = 1200) -> Tuple[str, int, List[str]]:
    """
    Build content sections with minimum character requirement.
    Returns (html_content, total_chars, logs)
    """
    logs = []
    sections = []
    total_chars = 0
    
    for item in crawled:
        text = item.get('text', '') or item.get('summary', '')
        text = _strip_code_blocks(text)
        if text:
            sections.append(f"<p>{text}</p>")
            total_chars += len(text)
    
    html_content = '\n'.join(sections)
    
    if total_chars < min_chars:
        logs.append(f"Content below {min_chars} chars ({total_chars}), enriching...")
        # Simple enrichment: add more content
        for item in crawled:
            title = item.get('title', '')
            url = item.get('url', '')
            if title and url and total_chars < min_chars:
                extra = f'<p>Read more: <a href="{url}">{title}</a></p>'
                html_content += extra
                total_chars += len(extra)
                logs.append(f"Added reference link (+{len(extra)} chars)")
    
    return (html_content, total_chars, logs)

def insert_article_images(article_html: str, crawled: List[Dict]) -> str:
    """
    Insert 1-2 article images into article_html.
    Images are non-clickable with cursor: default.
    """
    images_to_insert = []
    
    for item in crawled[:3]:
        img_url = item.get('og_image', '') or item.get('image', '')
        if img_url and img_url.startswith(('http://', 'https://')):
            html = item.get('html', '')
            if html:
                soup = BS(html, 'html.parser')
                img_tag = soup.find('img', src=True)
                if img_tag and img_tag['src'].startswith(('http://', 'https://')):
                    img_url = img_tag['src']
            images_to_insert.append(img_url)
            if len(images_to_insert) >= 2:
                break
    
    # Insert images into article
    if images_to_insert:
        img_html = ''.join([
            f'<div style="margin: 20px 0;"><img src="{url}" alt="Article image" style="max-width: 100%; height: auto; cursor: default;" /></div>'
            for url in images_to_insert
        ])
        # Insert after first paragraph
        parts = article_html.split('</p>', 1)
        if len(parts) > 1:
            article_html = parts[0] + '</p>' + img_html + parts[1]
        else:
            article_html += img_html
    
    return article_html

def build_post(crawled: List[Dict], category: str = "tech") -> Dict:
    """
    Build complete post from crawled data.
    Returns dict with: title, summary_en, summary_kr, hero_image_url, article_html, cards, logs
    """
    logs = []
    
    # Title: use first article title
    title = crawled[0].get('title', 'Tech News Today') if crawled else 'Tech News Today'
    logs.append(f"[TITLE] {title}")
    
    # Hero image
    hero_image_url, hero_source = select_hero(crawled)
    logs.append(f"[HERO] url={hero_image_url}, source={hero_source}")
    
    # Summaries
    all_text = ' '.join([item.get('text', '') or item.get('summary', '') for item in crawled])
    summary_en = summarize_text(all_text, sentences=8, max_chars=1200)
    summary_kr = translate_ko(summary_en[:500])  # Translate first 500 chars
    
    logs.append(f"[SUMMARY_EN_LEN] {len(summary_en)}")
    logs.append(f"[SUMMARY_KR_LEN] {len(summary_kr)}")
    
    # Build sections
    article_html, total_chars, section_logs = build_sections(crawled, min_chars=1200)
    logs.extend(section_logs)
    logs.append(f"[SECTIONS_TOTAL_LEN] {total_chars}")
    
    # Insert article images
    article_html = insert_article_images(article_html, crawled)
    
    # Build cards
    cards = build_cards(crawled, limit=6)
    product_count = sum(1 for c in cards if c['btn_text'] == '구매하기')
    article_count = sum(1 for c in cards if c['btn_text'] == '기사보기')
    source_count = sum(1 for c in cards if c['btn_text'] == '출처')
    logs.append(f"[CARDS] Total={len(cards)}, Product={product_count}, Article={article_count}, Source={source_count}")
    
    return {
        'title': title,
        'summary_en': summary_en,
        'summary_kr': summary_kr,
        'hero_image_url': hero_image_url,
        'article_html': article_html,
        'cards': cards,
        'logs': logs
    }

def render_html(post: Dict) -> str:
    """
    Render post to HTML using base.html template.
    """
    template = env.get_template('base.html')
    return template.render(**post)
