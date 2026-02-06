# -*- coding: utf-8 -*-
"""
Economy Handler - 경제 뉴스 크롤링 (5배 콘텐츠)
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


def crawl_economy(topic: str) -> Tuple[List[Dict], List[Dict]]:
    """경제 뉴스 크롤링"""
    logger.info(f"[{topic}] Starting economy crawl...")
    
    # Economy RSS 피드
    feeds = RSS_FEEDS.get("economy", [
        "https://feeds.bloomberg.com/markets/news.rss",
        "https://feeds.reuters.com/reuters/businessNews",
        "https://www.economist.com/finance-and-economics/rss.xml",
    ])
    
    all_articles = []
    for feed_url in feeds[:6]:
        try:
            articles = fetch_rss_articles(feed_url, max_articles=20)
            all_articles.extend(articles)
            logger.info(f"[{topic}] Got {len(articles)} from {feed_url[:40]}...")
            if len(all_articles) >= 30:
                break
        except Exception as e:
            logger.debug(f"Feed failed: {feed_url} - {e}")
            continue
    
    logger.info(f"[{topic}] Total economy articles: {len(all_articles)}")
    
    if all_articles:
        articles = []
        for i, art in enumerate(all_articles[:3]):
            # 원본 텍스트 보존
            original_text = art.get("text", "") or art.get("description", "")
            
            # 5배 확장된 콘텐츠 생성
            expanded_text = _generate_economy_content(art, original_text)
            art["text"] = expanded_text
            
            # goods_keywords 다양화
            economy_goods_list = [
                ("재테크 책", "personal finance book"),
                ("투자 입문서", "investing for beginners"),
                ("주식 투자 책", "stock market book"),
                ("경제학 책", "economics textbook"),
                ("부동산 투자 책", "real estate investing book"),
                ("재무제표 분석 책", "financial statement analysis book"),
                ("워렌 버핏 책", "Warren Buffett book"),
                ("금융 계산기", "financial calculator"),
                ("주식 차트 책", "technical analysis book"),
                ("ETF 투자 책", "ETF investing book"),
            ]
            goods_idx = (i + abs(hash(art.get("title", "")))) % len(economy_goods_list)
            art["goods_keywords"] = economy_goods_list[goods_idx]
            
            articles.append(art)
        
        articles = enrich_with_behind_stories(articles, topic)
        update_crawl_stats("economy_rss", 60, len(all_articles), len(articles), articles)
        return articles, []
    
    logger.warning(f"[{topic}] No economy articles found")
    return [], []


def _generate_economy_content(article: dict, original_text: str) -> str:
    """경제 콘텐츠 5배 확장 생성"""
    title = article.get("title", "Economic Update")
    
    # 스타일 다양화
    style_idx = abs(hash(title)) % 5
    
    content = f"""# 📊 {title}

{original_text}

---

## 💡 Market Analysis

This economic development carries significant implications for investors, businesses, and consumers alike. Understanding the broader context helps in making informed decisions.

### Key Economic Indicators

**Current Market Environment:**
- Global markets remain sensitive to monetary policy signals
- Inflation trends continue to influence central bank decisions
- Employment data shows mixed signals across sectors
- Consumer confidence indicators reflect economic sentiment

**What This Means for Investors:**
1. **Short-term volatility** is expected as markets digest news
2. **Sector rotation** may occur based on policy implications
3. **Risk management** becomes increasingly important
4. **Diversification** remains a key strategy

---

## 📈 Investment Perspectives

### Understanding Market Dynamics

Economic news doesn't exist in isolation. Every data point connects to broader trends:

**Macroeconomic Factors:**
- Interest rate expectations drive asset valuations
- Currency movements affect international investments
- Commodity prices impact various sectors differently
- Government policy shapes market opportunities

**Sector-Specific Implications:**
- Technology: Growth vs. value considerations
- Financials: Interest rate sensitivity
- Consumer: Discretionary vs. staples
- Energy: Supply/demand dynamics
- Healthcare: Defensive characteristics

### Risk Assessment Framework

When evaluating economic news:

1. **Primary Impact:** Who is directly affected?
2. **Secondary Effects:** What are the ripple effects?
3. **Timeline:** Short-term noise vs. long-term trends?
4. **Positioning:** How should portfolios adjust?

---

## 🌐 Global Context

### International Implications

"""

    # 스타일별 추가 콘텐츠
    if style_idx == 0:
        content += """
Economic developments in one region increasingly affect others:

**Cross-Border Considerations:**
- Trade relationships and supply chains
- Currency exchange rate movements
- Capital flows between markets
- Regulatory arbitrage opportunities

**Regional Analysis:**
- North America: Consumer-driven economy
- Europe: Policy coordination challenges
- Asia: Growth engine dynamics
- Emerging Markets: Development opportunities

### Central Bank Watch

Monetary policy remains the key driver:
- Federal Reserve signals and forward guidance
- ECB policy normalization path
- Bank of Japan yield curve control
- Emerging market central bank actions

---

## 💰 Personal Finance Implications

### What This Means for You

Economic headlines translate to personal finance decisions:

**For Savers:**
- Interest rate environment affects savings yields
- Inflation erodes purchasing power
- Consider inflation-protected instruments
- Balance liquidity needs with returns

**For Borrowers:**
- Mortgage rates follow long-term trends
- Credit card rates respond to policy
- Refinancing opportunities vary
- Fixed vs. variable rate decisions

**For Investors:**
- Stay focused on long-term goals
- Avoid emotional reactions to headlines
- Rebalance portfolios periodically
- Consider tax implications

### Building Financial Resilience

In uncertain times:
1. Maintain emergency fund (3-6 months expenses)
2. Reduce high-interest debt
3. Diversify income sources
4. Review insurance coverage
5. Update financial plans regularly

---

## 📚 Understanding Economic Concepts

### Key Terms Explained

**Monetary Policy:**
Central bank actions to control money supply and interest rates. Affects everything from mortgage rates to stock valuations.

**Fiscal Policy:**
Government spending and taxation decisions. Impacts economic growth, employment, and inflation.

**Inflation:**
General price level increases. Measured by CPI, PCE, and other indices. Target typically around 2% in developed economies.

**GDP Growth:**
Total economic output. Indicates expansion or contraction. Quality matters as much as quantity.

**Yield Curve:**
Relationship between short and long-term interest rates. Inversion historically precedes recessions.

### Reading Economic Data

**Employment Reports:**
- Nonfarm payrolls: Job creation
- Unemployment rate: Labor market health
- Wage growth: Inflation pressure
- Participation rate: Labor force engagement

**Consumer Data:**
- Retail sales: Spending patterns
- Consumer confidence: Sentiment
- Personal consumption: Major GDP component
- Savings rate: Financial health

---

## 🎯 Actionable Takeaways

### For Different Investor Types

**Conservative Investors:**
- Focus on capital preservation
- Consider high-quality bonds
- Maintain adequate cash reserves
- Review defensive equity positions

**Moderate Investors:**
- Balance growth and income
- Diversify across asset classes
- Rebalance to target allocation
- Consider international exposure

**Aggressive Investors:**
- Assess risk tolerance honestly
- Explore tactical opportunities
- Maintain long-term perspective
- Don't chase performance

### Weekly Action Items

1. **Review** your current portfolio allocation
2. **Assess** whether rebalancing is needed
3. **Research** sectors affected by this news
4. **Consider** opportunities this creates
5. **Document** your investment rationale

---

## 📊 Data-Driven Insights

### Historical Perspective

Economic cycles are normal and recurring:
- Expansion phases last on average 58 months
- Contraction phases average 11 months
- Recovery follows every recession
- Long-term trends favor patient investors

### Statistical Context

When interpreting economic data:
- One data point doesn't make a trend
- Seasonal adjustments matter
- Revisions are common and significant
- Leading indicators predict, lagging confirm

---

*This analysis is for informational purposes only. Consult qualified financial advisors for personalized advice.*
"""
    elif style_idx == 1:
        content += """
The interconnected global economy means no market operates in isolation:

**Trade Flow Analysis:**
- Export/import dynamics
- Trade balance implications
- Supply chain dependencies
- Tariff and policy effects

**Currency Considerations:**
- Dollar strength implications
- Carry trade dynamics
- Hedging strategies
- FX volatility management

### Institutional Investor Moves

Watch what smart money is doing:
- Hedge fund positioning
- Institutional flows
- Insider trading patterns
- Options market signals

---

## 💼 Business Implications

### Corporate Strategy Considerations

For business leaders, this economic environment suggests:

**Operational Adjustments:**
- Cost management focus
- Supply chain optimization
- Pricing strategy review
- Capital expenditure timing

**Strategic Planning:**
- M&A opportunity assessment
- Market expansion decisions
- Talent acquisition strategies
- Technology investments

**Financial Management:**
- Working capital optimization
- Debt structure review
- Treasury management
- Risk hedging programs

### Industry-Specific Impacts

Different sectors respond differently:

**Technology:**
- Growth stock valuations sensitive to rates
- Innovation cycle continues regardless
- Cloud adoption accelerating
- AI investment opportunities

**Healthcare:**
- Defensive characteristics valued
- Demographic tailwinds
- Regulatory considerations
- Innovation pipeline

**Financials:**
- Net interest margin sensitivity
- Credit quality monitoring
- Regulatory capital requirements
- Digital transformation

**Consumer:**
- Discretionary vs. staples split
- Employment sensitivity
- E-commerce trends
- Brand strength matters

---

## 🔮 Forward Looking Analysis

### Scenario Planning

**Bull Case:**
- Soft landing achieved
- Inflation normalizes
- Growth resumes
- Markets rally

**Base Case:**
- Gradual normalization
- Mixed economic signals
- Sector rotation continues
- Range-bound markets

**Bear Case:**
- Recession materializes
- Earnings decline
- Credit stress emerges
- Defensive positioning

### Key Dates to Watch

Upcoming events that could move markets:
- Central bank meetings
- Economic data releases
- Earnings seasons
- Political events

---

## 📖 Educational Deep Dive

### Understanding Market Mechanics

**Price Discovery:**
Markets aggregate information from millions of participants. Prices reflect collective expectations about the future.

**Market Efficiency:**
While not perfectly efficient, markets are adaptive. Information gets incorporated, though timing varies.

**Behavioral Factors:**
Human psychology drives short-term movements. Fear and greed create opportunities for disciplined investors.

### Building Investment Knowledge

Continuous learning improves outcomes:

**Recommended Reading:**
- Economic theory basics
- Market history lessons
- Behavioral finance insights
- Technical analysis fundamentals

**Practice Habits:**
- Follow quality financial news
- Track portfolio performance
- Review investment decisions
- Learn from mistakes

---

*Investing involves risks, including potential loss of principal. Past performance doesn't guarantee future results.*
"""
    elif style_idx == 2:
        content += """
Global markets are more connected than ever:

**Correlation Dynamics:**
- Asset class relationships evolve
- Diversification benefits vary
- Crisis correlations increase
- Alternative assets provide differentiation

**Information Flow:**
- Markets process news quickly
- Algorithmic trading impacts
- Social media influence
- Regulatory communication

### Emerging Trends

Watch for structural changes:
- Digital currency evolution
- ESG integration
- Remote work implications
- Demographic shifts

---

## 🏦 Central Banking Focus

### Policy Analysis

Understanding central bank actions is crucial:

**Current Policy Stance:**
- Interest rate positioning
- Balance sheet management
- Forward guidance clarity
- Data dependency approach

**Communication Strategy:**
- Press conference analysis
- Minutes interpretation
- Speech monitoring
- Market expectation management

### Historical Parallels

Similar situations in history:
- How did markets respond?
- What worked, what didn't?
- Time horizons for resolution
- Lessons for today

---

## 📉 Risk Management

### Portfolio Protection Strategies

**Hedging Options:**
- Options strategies
- Inverse ETFs
- Currency hedges
- Commodity exposure

**Position Sizing:**
- Risk per position limits
- Correlation awareness
- Liquidity considerations
- Drawdown management

**Stop-Loss Philosophy:**
- Price-based triggers
- Time-based reviews
- Fundamental reassessment
- Portfolio-level risk

### Stress Testing

Regular portfolio stress tests:
1. Interest rate shock scenarios
2. Equity market corrections
3. Credit spread widening
4. Currency movements
5. Liquidity stress

---

## 🎓 Investment Philosophy

### Long-Term Perspective

Market timing is difficult:
- Time in market > timing market
- Consistent investing works
- Volatility creates opportunity
- Patience is rewarded

**Wealth Building Principles:**
- Start early, invest regularly
- Keep costs low
- Stay diversified
- Maintain discipline

### Behavioral Traps to Avoid

Common mistakes investors make:
- Chasing performance
- Panic selling
- Overconfidence
- Confirmation bias
- Recency bias

---

*This content is educational and not personalized investment advice.*
"""
    elif style_idx == 3:
        content += """
Cross-border capital flows shape market dynamics:

**Investment Flows:**
- Institutional reallocation
- Retail investor behavior
- Sovereign wealth funds
- Pension fund positioning

**Structural Changes:**
- Passive vs. active debate
- Index inclusion effects
- ETF market impact
- Direct indexing growth

### Technology Impact

How technology changes markets:
- High-frequency trading
- Algorithmic market making
- AI-driven analysis
- Blockchain applications

---

## 💡 Strategic Insights

### Asset Allocation Framework

**Core-Satellite Approach:**
- Core: Diversified, low-cost holdings
- Satellite: Tactical opportunities
- Rebalancing discipline
- Tax efficiency focus

**Factor Investing:**
- Value premium
- Momentum strategies
- Quality characteristics
- Size considerations

**Alternative Investments:**
- Real estate exposure
- Private equity access
- Hedge fund strategies
- Commodity allocation

### Income Strategies

For yield-focused investors:

**Fixed Income:**
- Duration management
- Credit quality spectrum
- Municipal considerations
- International bonds

**Dividend Strategies:**
- Dividend growth focus
- Yield sustainability
- Sector diversification
- International dividends

**Alternative Income:**
- Real estate investment trusts
- Master limited partnerships
- Business development companies
- Covered call strategies

---

## 📊 Quantitative Perspectives

### Data Analysis

Numbers that matter:
- Valuation metrics comparison
- Historical ranges
- Growth rate analysis
- Margin trends

**Technical Indicators:**
- Trend analysis
- Momentum readings
- Breadth indicators
- Sentiment measures

### Model-Based Insights

Quantitative approaches:
- Factor model signals
- Risk parity considerations
- Trend following strategies
- Mean reversion opportunities

---

## 🌍 ESG Considerations

### Sustainable Investing

Environmental, Social, Governance factors:

**Environmental:**
- Climate risk assessment
- Carbon footprint
- Resource efficiency
- Renewable transition

**Social:**
- Labor practices
- Community impact
- Product safety
- Diversity metrics

**Governance:**
- Board composition
- Executive compensation
- Shareholder rights
- Transparency standards

### Integration Approaches

How to incorporate ESG:
- Screening methods
- Integration analysis
- Engagement strategies
- Impact measurement

---

*ESG investing involves trade-offs and requires careful analysis of individual circumstances.*
"""
    else:
        content += """
Economic news affects markets differently by region:

**Developed Markets:**
- Lower growth, more stability
- Monetary policy driven
- Demographic challenges
- Innovation leadership

**Emerging Markets:**
- Higher growth potential
- Currency volatility
- Political risk factors
- Structural reform needs

### Thematic Investing

Long-term structural themes:
- Technology disruption
- Healthcare innovation
- Climate transition
- Demographic change

---

## 📈 Market Outlook

### Near-Term Expectations

Current market environment suggests:

**Equity Markets:**
- Earnings growth trajectory
- Valuation considerations
- Sector rotation potential
- Style factor dynamics

**Fixed Income:**
- Duration positioning
- Credit spread analysis
- Curve positioning
- Inflation protection

**Alternative Assets:**
- Real asset allocation
- Private market access
- Hedge fund correlation
- Commodity cycles

### Longer-Term View

Multi-year considerations:
- Secular growth trends
- Technology adoption curves
- Demographic impacts
- Policy evolution

---

## 🎯 Implementation Guide

### Portfolio Construction

Building a robust portfolio:

**Step 1: Goal Setting**
- Define objectives clearly
- Establish time horizons
- Assess risk tolerance
- Consider constraints

**Step 2: Asset Allocation**
- Strategic allocation targets
- Tactical adjustment ranges
- Rebalancing triggers
- Tax considerations

**Step 3: Security Selection**
- Active vs. passive choices
- Cost analysis
- Quality assessment
- Diversification check

**Step 4: Monitoring**
- Regular performance review
- Risk exposure tracking
- Benchmark comparison
- Adjustment decisions

### Cost Awareness

Minimizing drag on returns:
- Expense ratio comparison
- Trading cost awareness
- Tax efficiency strategies
- Fee transparency demand

---

## 📚 Continuous Learning

### Resources for Investors

**Daily Habits:**
- Quality financial news sources
- Economic calendar tracking
- Market data monitoring
- Expert commentary review

**Deeper Study:**
- Investment books classics
- Academic research access
- Professional certifications
- Mentor relationships

**Practice and Review:**
- Trading journal keeping
- Performance attribution
- Decision analysis
- Continuous improvement

---

*Knowledge compounds like interest. Invest in your financial education.*
"""

    return content
