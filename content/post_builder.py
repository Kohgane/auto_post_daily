# -*- coding: utf-8 -*-
"""
풍성한 포스트 빌더 - AI 이미지, 제품 추천, 애드센스, 지도 통합
"""
import os
import re
import logging
from datetime import datetime
from typing import List, Dict, Optional, Tuple

logger = logging.getLogger("post_builder")

# 애드센스 코드
ADSENSE_CODE = """
<div class="adsense-container" style="margin:  20px 0; text-align: center;">
<ins class="adsbygoogle"
     style="display:block"
     data-ad-client="{client}"
     data-ad-slot="{slot}"
     data-ad-format="auto"
     data-full-width-responsive="true"></ins>
<script>(adsbygoogle = window.adsbygoogle || []).push({});</script>
</div>
"""

# 제품 카드 템플릿
PRODUCT_CARD = """
<div class="product-card" style="border: 1px solid #e0e0e0; border-radius: 12px; padding: 16px; margin: 12px 0; display: flex; gap: 16px; background: #fafafa;">
  <a href="{buy_link}" target="_blank" rel="noopener noreferrer nofollow">
    <img src="{image}" alt="{title}" style="width: 150px; height: 150px; object-fit: cover; border-radius: 8px;">
  </a>
  <div style="flex:  1;">
    <h4 style="margin:  0 0 8px 0; font-size: 16px;">{title}</h4>
    <p style="color: #e53935; font-weight: bold; font-size: 18px; margin: 4px 0;">{price}</p>
    <p style="color: #666; font-size: 14px; margin: 8px 0;">{review}</p>
    <a href="{buy_link}" target="_blank" rel="noopener noreferrer nofollow" 
       style="display: inline-block; background: #ff9800; color: white; padding: 8px 20px; border-radius: 6px; text-decoration: none; font-weight: bold;">
      {btn_text}
    </a>
  </div>
</div>
"""

# 지도 임베드 템플릿
MAP_EMBED = """
<div class="map-container" style="margin: 20px 0;">
  <h3>📍 {title}</h3>
  <iframe
    width="100%"
    height="400"
    style="border: 0; border-radius:  12px;"
    loading="lazy"
    allowfullscreen
    referrerpolicy="no-referrer-when-downgrade"
    src="https://www.google.com/maps/embed/v1/search?key={api_key}&q={query}&zoom=14">
  </iframe>
</div>
"""


class PostBuilder: 
    """풍성한 포스트 빌더"""
    
    def __init__(self, topic: str, articles: List[Dict], products: List[Dict]):
        self.topic = topic
        self.articles = articles or []
        self. products = products or []
        self.ai_images = []
        
        # 환경변수
        self. adsense_client = os.getenv("ADSENSE_CLIENT", "")
        self.adsense_slot = os.getenv("ADSENSE_SLOT", "")
        self.maps_api_key = os.getenv("GOOGLE_MAPS_API_KEY", "")
        self.region = os.getenv("REGION", "kr").lower()
    
    def set_ai_images(self, images: List[str]):
        """AI 생성 이미지 설정"""
        self.ai_images = images
    
    def _build_hero_section(self) -> str:
        """히어로 섹션 (대표 이미지)"""
        hero_img = None
        
        # AI 이미지 우선
        if self.ai_images:
            hero_img = self.ai_images[0]
        # 크롤링 이미지
        elif self.articles:
            for art in self.articles:
                if art. get("og_image"):
                    hero_img = art["og_image"]
                    break
                if art.get("images"):
                    hero_img = art["images"][0]
                    break
        
        if not hero_img:
            hero_img = f"https://via.placeholder.com/1200x600/4A90D9/FFFFFF?text={self.topic. replace('-', '+')}"
        
        return f"""
<div class="hero-section" style="margin-bottom: 30px;">
  <img src="{hero_img}" alt="{self.topic} featured image" 
       style="width: 100%; max-height: 500px; object-fit: cover; border-radius: 12px;">
</div>
"""
    
    def _build_intro(self) -> str:
        """인트로 섹션"""
        today = datetime.now().strftime("%Y년 %m월 %d일")
        
        intro_texts = {
            "k-beauty": f"오늘 {today}, K-뷰티 트렌드와 추천 제품을 소개합니다.  한국 스킨케어의 최신 동향을 확인하세요.",
            "fashion": f"오늘의 패션 트렌드!  {today} 기준 가장 핫한 스타일과 아이템을 선별했습니다.",
            "tech": f"{today} 테크 뉴스 총정리.  최신 가젯과 IT 트렌드를 한눈에 확인하세요.",
            "travel": f"여행 영감이 필요하신가요? {today} 추천 여행지와 팁을 소개합니다.",
            "blockchain": f"암호화폐 시장 동향 ({today}). 비트코인, 이더리움 등 주요 코인 분석입니다.",
            "movie": f"오늘의 영화 추천! {today} 기준 화제의 작품들을 소개합니다.",
            "music":  f"음악 트렌드 ({today}). 최신 앨범과 아티스트 소식을 전합니다.",
        }
        
        text = intro_texts.get(
            self.topic. lower().replace("-", ""),
            f"{today} - {self.topic. replace('-', ' ').title()} 관련 최신 정보와 추천 콘텐츠를 정리했습니다."
        )
        
        return f"""
<div class="intro-section" style="background: #f5f5f5; padding: 20px; border-radius:  12px; margin-bottom: 30px;">
  <p style="font-size: 18px; line-height: 1.8; margin: 0;">{text}</p>
</div>
"""
    
    def _build_article_sections(self) -> str:
        """본문 섹션들 (크롤링 기사 기반)"""
        sections = []
        used_images = 1  # 히어로에서 1개 사용
        
        for i, art in enumerate(self.articles[: 8]):  # 최대 8개 섹션
            title = art.get("title", f"섹션 {i+1}")
            text = art.get("text", "")[:800]  # 각 섹션 800자 제한
            
            if len(text) < 100:
                continue
            
            # 이미지 (AI 이미지 또는 크롤링 이미지)
            img_html = ""
            if used_images < 6:
                img_src = None
                if used_images < len(self.ai_images):
                    img_src = self.ai_images[used_images]
                elif art.get("images"):
                    img_src = art["images"][0]
                elif art.get("og_image"):
                    img_src = art["og_image"]
                
                if img_src: 
                    img_html = f'<img src="{img_src}" alt="{title}" style="width: 100%; max-height: 400px; object-fit: cover; border-radius: 8px; margin: 16px 0;">'
                    used_images += 1
            
            # 출처
            source_url = art.get("url", "")
            source_domain = art.get("domain", "source")
            source_html = f'<p style="font-size: 12px; color: #888;">출처: <a href="{source_url}" target="_blank" rel="noopener">{source_domain}</a></p>' if source_url else ""
            
            sections.append(f"""
<section class="article-section" style="margin-bottom: 40px;">
  <h2 style="font-size: 24px; border-left: 4px solid #4A90D9; padding-left: 12px;">{title}</h2>
  {img_html}
  <p style="font-size: 16px; line-height: 1.8; color: #333;">{text}</p>
  {source_html}
</section>
""")
        
        return "\n".join(sections)
    
    def _build_product_section(self) -> str:
        """추천 제품 섹션 (5-6개)"""
        if not self.products:
            return ""
        
        cards = []
        for prod in self.products[: 6]:
            title = prod.get("title", "추천 제품")[: 60]
            price = prod.get("price", "가격 확인")
            image = prod.get("image") or f"https://via.placeholder.com/150x150/e0e0e0/666666?text=Product"
            buy_link = prod.get("buy_link") or prod.get("url") or self._get_search_link(title)
            review = prod.get("review_snippet", "")[: 100]
            
            # 버튼 텍스트 (도메인 기반)
            domain = prod.get("domain", "")
            if "coupang" in domain:
                btn_text = "쿠팡에서 보기"
            elif "amazon" in domain: 
                btn_text = "아마존에서 보기"
            elif "musinsa" in domain: 
                btn_text = "무신사에서 보기"
            else:
                btn_text = "구매하기"
            
            cards.append(PRODUCT_CARD. format(
                title=title,
                price=price,
                image=image,
                buy_link=buy_link,
                review=review,
                btn_text=btn_text
            ))
        
        return f"""
<section class="products-section" style="margin:  40px 0;">
  <h2 style="font-size: 28px; text-align: center; margin-bottom: 20px;">🛒 추천 제품</h2>
  <p style="text-align: center; color: #666; margin-bottom: 20px;">※ 이 포스트에는 제휴 링크가 포함되어 있습니다.</p>
  {"".join(cards)}
</section>
"""
    
    def _build_map_section(self) -> str:
        """지도 섹션 (카페, 여행 주제용)"""
        map_topics = ["k-cafe", "travel", "coffee"]
        if self.topic. lower().replace(" ", "-") not in map_topics: 
            return ""
        
        if not self.maps_api_key: 
            return ""
        
        queries = {
            "k-cafe": "best cafes in Seoul Korea",
            "travel": "popular travel destinations",
            "coffee": "specialty coffee shops"
        }
        query = queries.get(self.topic.lower().replace(" ", "-"), self.topic)
        
        return MAP_EMBED.format(
            title="관련 장소 지도",
            api_key=self. maps_api_key,
            query=query. replace(" ", "+")
        )
    
    def _build_adsense(self, position: int = 1) -> str:
        """애드센스 삽입"""
        if not (self.adsense_client and self. adsense_slot):
            return ""
        
        return ADSENSE_CODE.format(
            client=self.adsense_client,
            slot=self. adsense_slot
        )
    
    def _build_korean_summary(self) -> str:
        """한글 요약 섹션 (마지막에 배치)"""
        # 크롤링 텍스트에서 요약 생성
        all_text = " ". join(art.get("text", "")[:200] for art in self.articles[: 5])
        
        if len(all_text) < 100:
            summary = f"{self.topic.replace('-', ' ').title()}에 대한 오늘의 종합 리포트입니다.  최신 트렌드와 추천 정보를 확인하세요."
        else: 
            # 간단 요약 (첫 500자)
            summary = all_text[:500] + "..."
        
        return f"""
<section class="korean-summary" style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 30px; border-radius: 12px; margin:  40px 0;">
  <h2 style="font-size: 24px; margin-bottom: 16px;">📝 한글 요약</h2>
  <p style="font-size: 16px; line-height: 1.8;">{summary}</p>
</section>
"""
    
    def _build_sources(self) -> str:
        """출처 목록"""
        if not self.articles:
            return ""
        
        sources = []
        seen = set()
        for art in self.articles[: 10]:
            url = art.get("url")
            title = art.get("title", "")[:50]
            if url and url not in seen: 
                sources.append(f'<li><a href="{url}" target="_blank" rel="noopener">{title}</a></li>')
                seen.add(url)
        
        if not sources:
            return ""
        
        return f"""
<section class="sources-section" style="margin:  40px 0; padding:  20px; background: #f9f9f9; border-radius: 8px;">
  <h3 style="margin-bottom: 12px;">📚 참고 자료</h3>
  <ul style="font-size: 14px; color: #666;">
    {"".join(sources)}
  </ul>
</section>
"""
    
    def _get_search_link(self, title:  str) -> str:
        """검색 링크 생성"""
        from urllib.parse import quote_plus
        q = quote_plus(title)
        if self.region == "kr":
            return f"https://www.coupang.com/np/search?q={q}"
        return f"https://www.amazon.com/s? k={q}"
    
    def build(self) -> Tuple[str, str]:
        """전체 포스트 빌드"""
        today = datetime.now().strftime("%Y-%m-%d")
        
        # 제목 생성
        if self.articles and self.articles[0].get("title"):
            main_title = self. articles[0]["title"][: 60]
            title = f"{main_title} - {self.topic.title()} ({today})"
        else:
            title = f"{self.topic. replace('-', ' ').title()} Daily Update - {today}"
        
        # 본문 조립
        parts = []
        
        # 1. 히어로
        parts.append(self._build_hero_section())
        
        # 2. 인트로
        parts.append(self._build_intro())
        
        # 3. 첫 번째 애드센스
        parts.append(self._build_adsense(1))
        
        # 4. 본문 섹션들
        parts.append(self._build_article_sections())
        
        # 5. 지도 (해당 주제만)
        parts.append(self._build_map_section())
        
        # 6. 두 번째 애드센스
        parts.append(self._build_adsense(2))
        
        # 7. 추천 제품
        parts.append(self._build_product_section())
        
        # 8. 세 번째 애드센스
        parts.append(self._build_adsense(3))
        
        # 9. 한글 요약 (마지막)
        parts.append(self._build_korean_summary())
        
        # 10. 출처
        parts.append(self._build_sources())
        
        # 11. 푸터
        parts.append(f"""
<footer style="text-align: center; padding: 20px; color: #888; font-size:  12px; border-top: 1px solid #eee; margin-top: 40px;">
  <p>이 포스트는 자동으로 생성되었습니다. Generated on {today}</p>
  <p>© {datetime.now().year} Auto Post Daily</p>
</footer>
""")
        
        html = f"""
<! DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title}</title>
</head>
<body style="font-family:  -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; max-width: 800px; margin: 0 auto; padding: 20px; color: #333;">
  <article>
    {"".join(parts)}
  </article>
</body>
</html>
"""
        
        return title, html


def build_rich_post(topic: str, articles: List[Dict], products: List[Dict], ai_images: List[str] = None) -> Tuple[str, str]:
    """풍성한 포스트 빌드 헬퍼 함수"""
    builder = PostBuilder(topic, articles, products)
    if ai_images: 
        builder.set_ai_images(ai_images)
    return builder.build()
