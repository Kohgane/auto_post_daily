# -*- coding: utf-8 -*-
"""
Other Handlers - 기타 주제 크롤링 (Beauty, Tech, Blockchain, Gaming, Food, Fitness, Travel, Health, Pets, Fashion, Parenting, Coffee)
"""
import logging
import random
from typing import List, Dict, Tuple

from crawler.topic_handlers.base import (
    RSS_FEEDS, CRAWL_MULTIPLIER,
    fetch_rss_articles, update_crawl_stats,
    expand_article_content, enrich_with_behind_stories, generate_search_keywords
)

logger = logging.getLogger(__name__)

# API 클라이언트 import
try:
    from crawler.api_clients import (
        KBeautyClient, TechClient, BlockchainClient,
        GamingClient, FoodClient, FitnessClient, TravelClient,
        HealthClient, PetsClient, FashionClient, ParentingClient, CoffeeClient
    )
    API_CLIENTS_AVAILABLE = True
except ImportError:
    API_CLIENTS_AVAILABLE = False


# ========== K-Beauty ==========
def crawl_beauty(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """K-Beauty 크롤링"""
    logger.info(f"[{topic}] Starting beauty crawl...")
    
    if API_CLIENTS_AVAILABLE:
        try:
            client = KBeautyClient()
            products = client.search_products("korean skincare", limit=int(25 * CRAWL_MULTIPLIER))
            
            if products:
                articles = []
                for i, product in enumerate(products[:3]):
                    text = _generate_beauty_content(product)
                    
                    beauty_goods_list = [
                        ("한국 스킨케어 세트", "Korean skincare set"),
                        ("히알루론산 세럼", "hyaluronic acid serum"),
                        ("마스크팩", "sheet mask variety pack"),
                        ("선크림 SPF50", "sunscreen SPF50"),
                    ]
                    goods_idx = (i + abs(hash(product.get("name", "")))) % len(beauty_goods_list)
                    
                    articles.append({
                        "url": f"https://world.openbeautyfacts.org/product/{product.get('name', '')}",
                        "title": product.get("name", "K-Beauty Product"),
                        "text": text,
                        "description": f"K-Beauty product: {product.get('name')}",
                        "images": [product.get("image")] if product.get("image") else [],
                        "og_image": product.get("image", ""),
                        "domain": "openbeautyfacts.org",
                        "goods_keywords": beauty_goods_list[goods_idx],
                    })
                
                if articles:
                    articles = enrich_with_behind_stories(articles, topic)
                    update_crawl_stats("openbeautyfacts", 25, len(products), len(articles), articles)
                    return articles, []
                    
        except Exception as e:
            logger.warning(f"KBeautyClient failed: {e}")
    
    return _crawl_rss_generic(topic, "k-beauty")


def _generate_beauty_content(product: dict) -> str:
    """뷰티 콘텐츠 생성"""
    name = product.get("name", "Beauty Product")
    brand = product.get("brand", "Unknown Brand")
    
    return f"""# 🧴 {name}

**Brand:** {brand}

## Understanding K-Beauty

Korean skincare focuses on prevention, hydration, and gentle care. This philosophy has revolutionized skincare worldwide.

### Key Principles

1. **Prevention over Treatment** - Maintain healthy skin through consistent care
2. **Layering Technique** - Build hydration with lightweight formulas
3. **Ingredient Innovation** - Cutting-edge ingredients years ahead of trends

### Building Your Routine

**Morning:**
1. Gentle Cleanser
2. Toner
3. Essence
4. Serum
5. Moisturizer
6. Sunscreen (SPF 30+)

**Evening:**
1. Oil Cleanser
2. Water Cleanser
3. Exfoliant (2-3x weekly)
4. Toner
5. Serum/Treatment
6. Moisturizer
7. Sleeping Mask (optional)

### Pro Tips

- Double cleanse always
- Sunscreen is non-negotiable
- Consistency over products
- Listen to your skin

---

*Invest in your skin - it's going to represent you for a long time.*
"""


# ========== Tech ==========
def crawl_tech(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """Tech 크롤링 - 주제 필터링 강화"""
    logger.info(f"[{topic}] Starting tech crawl...")
    
    if API_CLIENTS_AVAILABLE:
        try:
            client = TechClient()
            products = client.get_product_hunt_trending(limit=int(50 * CRAWL_MULTIPLIER))
            
            if products:
                # 🔥 주제 필터링 추가!
                from crawler.topic_handlers.base import filter_relevant_articles, extract_keywords_from_article
                
                # 기사로 변환
                temp_articles = []
                for product in products:
                    temp_articles.append({
                        "title": product.get("name", ""),
                        "text": product.get("tagline", "") + " " + product.get("description", ""),
                        "description": product.get("tagline", ""),
                        **product
                    })
                
                # 주제 관련 기사만 필터링
                filtered = filter_relevant_articles(temp_articles, topic)
                logger.info(f"[{topic}] After topic filter: {len(filtered)} products")
                
                if not filtered:
                    # 필터링 후 없으면 원본에서 3개
                    filtered = temp_articles[:3]
                    logger.warning(f"[{topic}] No relevant products, using top 3")
                
                articles = []
                for i, product in enumerate(filtered[:3]):
                    text = _generate_tech_content(product)
                    
                    # 🔥 기사 기반 동적 키워드!
                    goods_keywords = extract_keywords_from_article(product, topic)
                    
                    articles.append({
                        "url": product.get("website", ""),
                        "title": product.get("name", "Tech Product"),
                        "text": text,
                        "description": product.get("tagline", ""),
                        "images": [product.get("image")] if product.get("image") else [],
                        "og_image": product.get("image", ""),
                        "domain": "producthunt.com",
                        "goods_keywords": goods_keywords[0] if goods_keywords else ("기술 제품", "tech product"),
                    })
                
                if articles:
                    articles = enrich_with_behind_stories(articles, topic)
                    update_crawl_stats("producthunt", 50, len(products), len(articles), articles)
                    return articles, []
                    
        except Exception as e:
            logger.warning(f"TechClient failed: {e}")
    
    return _crawl_rss_generic(topic, "it-tech")


def _generate_tech_content(product: dict, index: int = 0) -> str:
    """테크 콘텐츠 생성 - 다양화 + 실제 본문 포함"""
    name = product.get("name", "Tech Product")
    tagline = product.get("tagline", "")
    votes = product.get("votes", 0)
    # 실제 크롤링된 본문 사용!
    actual_text = product.get("text", "") or product.get("description", "")
    
    # 해시 기반 스타일 다양화
    name_hash = hash(name) if name else index
    style_idx = (index + abs(name_hash)) % 5
    
    # 기본 헤더
    content = f"""# 🚀 {name}

{tagline}

**Community Interest:** {votes} upvotes 🔥

"""
    
    # 실제 크롤링된 본문 추가 (핵심!)
    if actual_text and len(actual_text) > 50:
        content += f"## 📝 Overview\n\n{actual_text}\n\n"
    
    # 스타일별 다른 분석 섹션
    if style_idx == 0:
        content += f"""## 🔍 Technical Analysis

### What Makes This Different?

When evaluating {name}, consider these key factors:

1. **Problem Solved** - What pain point does this address?
2. **Target Users** - Who benefits most from this?
3. **Competitive Landscape** - How does it compare to alternatives?

### Implementation Considerations

- Integration complexity with existing workflows
- Learning curve for teams
- Scalability as needs grow
- Support and documentation quality

### Our Assessment

{name} represents an interesting approach to solving real problems. The community response ({votes} upvotes) suggests genuine interest from developers and tech enthusiasts.
"""
    elif style_idx == 1:
        content += f"""## 💡 Innovation Breakdown

### The Core Value Proposition

{name} enters a competitive space with a clear differentiation strategy. Here's what stands out:

**Strengths:**
- Fresh approach to existing problems
- Strong community backing
- Active development momentum

**Questions to Consider:**
- Long-term viability and business model
- Privacy and security implications
- Vendor lock-in concerns

### Who Should Pay Attention?

- Early adopters looking for efficiency gains
- Teams frustrated with current solutions
- Anyone following {tagline.split()[0] if tagline else 'tech'} trends
"""
    elif style_idx == 2:
        content += f"""## 🎯 Practical Perspective

### Real-World Application

Beyond the hype, what does {name} actually deliver?

**Use Cases:**
1. Professional workflows requiring efficiency
2. Teams seeking better collaboration
3. Individual productivity enhancement

**Getting Started:**
- Evaluate against your specific needs
- Start with a small pilot project
- Measure actual impact before scaling

### Bottom Line

The {votes} upvotes suggest community validation. However, your mileage may vary based on specific use cases and requirements.
"""
    elif style_idx == 3:
        content += f"""## 🔬 Deep Dive

### Under the Hood

What powers {name}? Let's examine the technical foundation:

**Architecture:**
- Modern approach to common challenges
- Built with scalability in mind
- Focus on developer experience

**Trade-offs:**
- Complexity vs. flexibility
- Performance vs. features
- Cost vs. capability

### Future Outlook

The trajectory of {name} depends on sustained development and community engagement. Current momentum is promising.
"""
    else:
        content += f"""## 📊 Market Context

### Where {name} Fits

In the crowded tech landscape, positioning matters:

**Category:** {tagline.split('-')[0].strip() if tagline and '-' in tagline else 'Productivity Tool'}
**Competition:** Established players + emerging alternatives
**Differentiation:** Unique approach to common problems

### Adoption Considerations

1. **Timing** - Is the market ready?
2. **Ecosystem** - Integration possibilities
3. **Community** - {votes} supporters and growing

### Strategic Takeaway

For organizations evaluating {name}, the key question isn't whether it's good, but whether it's right for your specific context.
"""
    
    # 공통 마무리
    content += """

---

*Technology should serve your goals, not the other way around. Evaluate tools based on your specific needs.*
"""
    
    return content


# ========== Blockchain ==========
def crawl_blockchain(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """Blockchain 크롤링"""
    logger.info(f"[{topic}] Starting blockchain crawl...")
    
    if API_CLIENTS_AVAILABLE:
        try:
            client = BlockchainClient()
            trending = client.get_trending_coins(limit=int(25 * CRAWL_MULTIPLIER))
            
            if trending:
                articles = []
                for i, coin in enumerate(trending[:3]):
                    details = client.get_coin_details(coin.get("name", "").lower().replace(" ", "-"))
                    text = _generate_blockchain_content(coin, details)
                    
                    crypto_goods_list = [
                        ("레저 나노 X", "Ledger Nano X"),
                        ("트레저 모델 T", "Trezor Model T"),
                        ("암호화폐 투자 책", "cryptocurrency investing book"),
                        ("비트코인 티셔츠", "Bitcoin t-shirt"),
                    ]
                    goods_idx = (i + abs(hash(coin.get("name", "")))) % len(crypto_goods_list)
                    
                    articles.append({
                        "url": f"https://www.coingecko.com/en/coins/{coin.get('name', '').lower()}",
                        "title": f"{coin.get('name', '')} ({coin.get('symbol', '')}) - Crypto Update",
                        "text": text,
                        "description": f"Cryptocurrency update for {coin.get('name')}",
                        "images": [coin.get("thumb")] if coin.get("thumb") else [],
                        "og_image": coin.get("thumb", ""),
                        "domain": "coingecko.com",
                        "goods_keywords": crypto_goods_list[goods_idx],
                    })
                
                if articles:
                    articles = enrich_with_behind_stories(articles, topic)
                    update_crawl_stats("coingecko", 25, len(trending), len(articles), articles)
                    return articles, []
                    
        except Exception as e:
            logger.warning(f"BlockchainClient failed: {e}")
    
    return _crawl_rss_generic(topic, "blockchain")


def _generate_blockchain_content(coin: dict, details: dict) -> str:
    """블록체인 콘텐츠 생성"""
    name = coin.get("name", "Cryptocurrency")
    symbol = coin.get("symbol", "")
    price = details.get("current_price_usd", 0) if details else 0
    change = details.get("price_change_24h", 0) if details else 0
    
    return f"""# ₿ {name} ({symbol})

**Current Price:** ${price:,.2f}
**24h Change:** {"📈" if change > 0 else "📉"} {change:.2f}%

## Understanding Blockchain

### How It Works

- **Blocks:** Containers of transaction data
- **Chain:** Sequence forming complete history
- **Nodes:** Computers maintaining copies
- **Consensus:** Agreement mechanism

### Key Properties

1. **Immutability** - Data cannot be altered
2. **Transparency** - All transactions visible
3. **Decentralization** - No single point of failure
4. **Security** - Cryptographic protection

### Risk Management

**Essential Strategies:**
- Never invest more than you can afford to lose
- Dollar-cost averaging reduces timing risk
- Diversify across projects
- Have a clear investment thesis

### Security Essentials

- Use hardware wallets for significant holdings
- Never share your seed phrase
- Verify addresses before sending
- Be skeptical of too-good-to-be-true offers

---

*DYOR - Do Your Own Research*
"""

# ========== World News / International ==========
def crawl_world_news(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """국제정세/세계뉴스 크롤링"""
    logger.info(f"[{topic}] Starting world news crawl...")
    
    try:
        from crawler.api_clients import WorldNewsClient
        client = WorldNewsClient()
        news = client.get_world_news(limit=int(25 * CRAWL_MULTIPLIER))
        
        if news:
            articles = []
            for i, item in enumerate(news[:3]):
                text = _generate_world_news_content(item)
                
                world_goods_list = [
                    ("세계지도 포스터", "world map poster"),
                    ("국제정세 책", "international affairs book"),
                    ("외교 역사책", "diplomacy history book"),
                    ("지정학 책", "geopolitics book"),
                    ("여권 케이스", "passport case"),
                    ("세계사 책", "world history book"),
                ]
                goods_idx = (i + abs(hash(item.get("title", "")))) % len(world_goods_list)
                
                articles.append({
                    "url": item.get("url", ""),
                    "title": item.get("title", "World News"),
                    "text": text,
                    "description": item.get("summary", "")[:500],
                    "images": [],
                    "og_image": "",
                    "domain": item.get("source", "world-news"),
                    "goods_keywords": world_goods_list[goods_idx],
                })
            
            if articles:
                articles = enrich_with_behind_stories(articles, topic)
                update_crawl_stats("world_news_api", 25, len(news), len(articles), articles)
                return articles, []
                
    except Exception as e:
        logger.warning(f"WorldNewsClient failed: {e}")
    
    # RSS 폴백
    return _crawl_rss_generic(topic, "world-news")


def _generate_world_news_content(item: dict) -> str:
    """국제뉴스 콘텐츠 생성"""
    title = item.get("title", "International Update")
    summary = item.get("summary", "") or item.get("text", "") or item.get("description", "")
    
    return f"""# 🌍 {title}

{summary}

## 💡 Global Context

Understanding international developments requires examining multiple perspectives and historical context.

### Key Considerations

**Geopolitical Factors:**
- Regional power dynamics and alliances
- Economic interdependencies between nations
- Historical relationships and tensions
- International institutions and their roles

**Why This Matters:**
- Global events impact local economies
- Supply chains connect distant regions
- Policy decisions have ripple effects worldwide
- Understanding context prevents misinformation

### Multiple Perspectives

International news often looks different depending on the source:
- Western media perspectives
- Regional viewpoints
- Economic vs. political framing
- Historical context variations

**Critical Reading Tips:**
1. Check multiple sources from different regions
2. Look for primary sources when possible
3. Consider the publication's perspective
4. Verify claims before sharing

## 📊 Analysis Framework

**Short-term Impact:**
- Market reactions and currency movements
- Immediate diplomatic responses
- Media narrative development

**Long-term Considerations:**
- Shifts in regional balance of power
- Trade relationship evolution
- Alliance restructuring
- Precedent-setting implications

### For Further Understanding

- Follow developments from multiple news sources
- Consider historical parallels
- Watch for expert analysis and commentary
- Be cautious of sensationalized reporting

---

*Stay informed, stay critical.*
"""

# ========== Gaming ==========
def crawl_gaming(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """Gaming 크롤링"""
    logger.info(f"[{topic}] Starting gaming crawl...")
    return _crawl_rss_generic(topic, "gaming")


# ========== Food ==========
def crawl_food(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """Food 크롤링"""
    logger.info(f"[{topic}] Starting food crawl...")
    return _crawl_rss_generic(topic, "food")


# ========== Fitness ==========
def crawl_fitness(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """Fitness 크롤링"""
    logger.info(f"[{topic}] Starting fitness crawl...")
    return _crawl_rss_generic(topic, "fitness")


# ========== Travel ==========
def crawl_travel(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """Travel 크롤링"""
    logger.info(f"[{topic}] Starting travel crawl...")
    return _crawl_rss_generic(topic, "travel")


# ========== Health ==========
def crawl_health(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """Health 크롤링"""
    logger.info(f"[{topic}] Starting health crawl...")
    return _crawl_rss_generic(topic, "health")


# ========== Pets ==========
def crawl_pets(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """Pets 크롤링"""
    logger.info(f"[{topic}] Starting pets crawl...")
    return _crawl_rss_generic(topic, "pets")


# ========== Fashion ==========
def crawl_fashion(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """Fashion 크롤링"""
    logger.info(f"[{topic}] Starting fashion crawl...")
    return _crawl_rss_generic(topic, "fashion")


# ========== Parenting ==========
def crawl_parenting(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """Parenting 크롤링"""
    logger.info(f"[{topic}] Starting parenting crawl...")
    return _crawl_rss_generic(topic, "parenting")


# ========== Coffee ==========
def crawl_coffee(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """Coffee 크롤링"""
    logger.info(f"[{topic}] Starting coffee crawl...")
    return _crawl_rss_generic(topic, "coffee")


# ========== RSS Fallback ==========
def crawl_rss_fallback(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """일반 RSS 폴백 크롤링"""
    logger.info(f"[{topic}] Starting RSS fallback crawl...")
    return _crawl_rss_generic(topic, topic.lower().replace(" ", "-"))


# 파일 맨 끝의 _crawl_rss_generic 함수 수정

def _crawl_rss_generic(topic: str, feed_key: str) -> Tuple[List[Dict], List[Dict]]:
    """범용 RSS 크롤링 - 주제 필터링 + 동적 키워드"""
    from crawler.topic_handlers.base import filter_relevant_articles, extract_keywords_from_article
    
    feeds = RSS_FEEDS.get(feed_key, [])
    
    if not feeds:
        feeds = [
            "https://www.theverge.com/rss/index.xml",
            "https://techcrunch.com/feed/",
        ]
    
    all_articles = []
    for feed_url in feeds[:10]:
        try:
            articles = fetch_rss_articles(feed_url, max_articles=30)
            all_articles.extend(articles)
            logger.info(f"[{topic}] Got {len(articles)} from {feed_url[:40]}...")
            if len(all_articles) >= 60:
                break
        except Exception as e:
            logger.debug(f"Feed failed: {feed_url} - {e}")
            continue
    
    logger.info(f"[{topic}] Total articles collected: {len(all_articles)}")
    
    if all_articles:
        # 🔥 주제 필터링!
        filtered = filter_relevant_articles(all_articles, topic)
        if not filtered:
            filtered = all_articles[:6]
            logger.warning(f"[{topic}] No relevant articles, using first 6")
        
        articles = filtered[:6]
        
        for i, art in enumerate(articles):
            original_text = art.get("text", "") or art.get("description", "")
            
            art = expand_article_content(art, topic)
            
            if original_text and len(original_text) > 100:
                current_text = art.get("text", "")
                if original_text not in current_text:
                    art["text"] = f"## 📰 Original Report\n\n{original_text}\n\n{current_text}"
            
            # 🔥 기사 기반 동적 키워드!
            if "goods_keywords" not in art:
                dynamic_keywords = extract_keywords_from_article(art, topic)
                art["goods_keywords"] = dynamic_keywords[0] if dynamic_keywords else generate_search_keywords(art, topic)[0]
        
        articles = enrich_with_behind_stories(articles, topic)
        update_crawl_stats(f"{feed_key}_rss", len(feeds) * 30, len(all_articles), len(articles), articles)
        
        return articles, []
    
    logger.warning(f"[{topic}] No articles found in RSS feeds")
    return [], []
