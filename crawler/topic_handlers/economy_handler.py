# -*- coding: utf-8 -*-
"""
Economy Handler - 경제/금융 크롤링
"""
import logging
import random
from typing import List, Dict, Tuple

from crawler.topic_handlers.base import (
    RSS_FEEDS, CRAWL_MULTIPLIER,
    fetch_rss_articles, update_crawl_stats,
    expand_article_content, enrich_with_behind_stories
)

logger = logging.getLogger(__name__)

# API 클라이언트 import
try:
    from crawler.api_clients import EconomyClient
    API_CLIENTS_AVAILABLE = True
except ImportError:
    API_CLIENTS_AVAILABLE = False


def crawl_economy(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """경제/금융 주제 크롤링"""
    logger.info(f"[{topic}] Starting economy crawl...")
    
    # 1. Economy API 시도
    if API_CLIENTS_AVAILABLE:
        try:
            logger.info(f"[{topic}] Trying EconomyClient...")
            client = EconomyClient()
            data = client.get_market_news(limit=int(25 * CRAWL_MULTIPLIER))
            
            if data:
                articles = []
                for i, item in enumerate(data[:3]):
                    text = _generate_economy_content(item)
                    
                    # 상품 키워드 다양화
                    economy_goods_list = [
                        ("투자 책", "investing book"),
                        ("재테크 책", "personal finance book"),
                        ("주식 입문서", "stock market beginner book"),
                        ("경제학 책", "economics book"),
                        ("부동산 투자", "real estate investing"),
                        ("ETF 투자", "ETF investing guide"),
                    ]
                    goods_idx = (i + abs(hash(item.get("title", "")))) % len(economy_goods_list)
                    
                    articles.append({
                        "url": item.get("url", ""),
                        "title": item.get("title", "Economy Update"),
                        "text": text,
                        "description": item.get("description", "")[:500],
                        "images": [item.get("image")] if item.get("image") else [],
                        "og_image": item.get("image", ""),
                        "domain": item.get("source", "economy"),
                        "goods_keywords": economy_goods_list[goods_idx],
                    })
                
                if articles:
                    articles = enrich_with_behind_stories(articles, topic)
                    update_crawl_stats("economy_api", 25, len(data), len(articles), articles)
                    return articles, []
                    
        except Exception as e:
            logger.warning(f"EconomyClient failed: {e}")
    
    # 2. RSS 폴백
    logger.info(f"[{topic}] Trying Economy RSS fallback...")
    try:
        feeds = RSS_FEEDS.get("economy", [])
        if feeds:
            all_articles = []
            for feed_url in feeds[:5]:
                try:
                    feed_articles = fetch_rss_articles(feed_url, max_articles=10)
                    all_articles.extend(feed_articles)
                    if len(all_articles) >= 10:
                        break
                except:
                    continue
            
            if all_articles:
                articles = []
                for i, art in enumerate(all_articles[:3]):
                    text = art.get("text", "") or art.get("description", "")
                    if len(text) < 200:
                        text = _generate_economy_content(art)
                    
                    economy_goods_list = [
                        ("투자 책", "investing book"),
                        ("재테크 책", "personal finance book"),
                        ("주식 입문서", "stock market beginner book"),
                        ("경제학 책", "economics book"),
                    ]
                    goods_idx = (i + abs(hash(art.get("title", "")))) % len(economy_goods_list)
                    
                    art["goods_keywords"] = economy_goods_list[goods_idx]
                    art["text"] = text
                    articles.append(art)
                
                if articles:
                    articles = enrich_with_behind_stories(articles, topic)
                    update_crawl_stats("economy_rss", 30, len(all_articles), len(articles), articles)
                    return articles, []
                    
    except Exception as e:
        logger.warning(f"Economy RSS fallback failed: {e}")
    
    # 모든 방법 실패
    logger.warning(f"[{topic}] Economy: All methods failed, returning empty")
    return [], []


def _generate_economy_content(item: dict) -> str:
    """경제 기사 콘텐츠 생성"""
    title = item.get("title", "Economic Update")
    description = item.get("description", "") or item.get("text", "")
    
    content = f"""# ���� {title}

{description}

## 💡 Market Analysis

Understanding market movements requires looking beyond headlines. Here's what this means for investors and the broader economy.

### Key Takeaways

**Short-term Impact:**
- Market volatility is expected in the coming weeks
- Sector rotation may accelerate based on this news
- Trading volumes could increase significantly

**Long-term Considerations:**
- Fundamental economic indicators remain the key driver
- Diversification continues to be essential
- Dollar-cost averaging helps navigate uncertainty

### What This Means For You

**For Investors:**
- Review your portfolio allocation
- Consider rebalancing if significantly off-target
- Avoid emotional decision-making

**For Professionals:**
- Monitor industry-specific implications
- Update forecasts and projections
- Communicate with stakeholders proactively

## 📈 Economic Context

The global economic landscape continues to evolve. Central bank policies, geopolitical events, and technological disruption all play crucial roles in shaping market dynamics.

**Key Economic Indicators to Watch:**
1. Interest rate decisions and forward guidance
2. Employment data and labor market trends
3. Inflation metrics and consumer spending
4. Corporate earnings and profit margins
5. Trade balances and currency movements

### Historical Perspective

Markets have weathered numerous challenges throughout history. Each cycle brings unique circumstances, but certain principles remain constant:

- Markets tend to recover over time
- Panic selling rarely benefits long-term investors
- Quality assets tend to outperform during uncertainty
- Cash reserves provide flexibility and peace of mind

## 🎯 Action Items

1. **Review** your investment thesis
2. **Assess** risk tolerance and time horizon
3. **Consult** with financial professionals if needed
4. **Stay informed** but avoid information overload
5. **Maintain** discipline in your strategy

---

*Disclaimer: This analysis is for informational purposes only and should not be considered financial advice. Always consult with qualified professionals before making investment decisions.*
"""
    return content
