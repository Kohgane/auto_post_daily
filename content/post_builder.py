# -*- coding: utf-8 -*-
"""
풍성한 포스트 빌더 - 영어 원문 유지 + 한글 주석 + 함축 제목
"""
import os
import logging
from datetime import datetime
from typing import List, Dict, Tuple
from urllib.parse import quote_plus

logger = logging.getLogger("post_builder")


def safe_translate(text: str) -> str:
    """안전한 번역"""
    if not text or len(text.strip()) < 10:
        return text
    try:
        from services.translator import translate_text
        return translate_text(text, "ko")
    except:
        return text


class PostBuilder:
    def __init__(self, topic: str, articles: List[Dict], products: List[Dict]):
        self.topic = topic
        self.articles = articles or []
        self.products = products or []
        self.ai_images = []
        
        self.adsense_client = os.getenv("ADSENSE_CLIENT", "")
        self.adsense_slot = os.getenv("ADSENSE_SLOT", "")
        self.maps_api_key = os.getenv("GOOGLE_MAPS_API_KEY", "")
        self.region = os.getenv("REGION", "kr").lower()
        
        # 결론 캐시
        self._conclusion_en = ""
        self._conclusion_ko = ""
    
    def set_ai_images(self, images: List[str]):
        self.ai_images = images or []
    
    def _get_best_image(self, article: Dict, fallback_idx: int = 0) -> str:
        if article.get("og_image"):
            return article["og_image"]
        if article.get("images"):
            return article["images"][0]
        if fallback_idx < len(self.ai_images):
            return self.ai_images[fallback_idx]
        return f"https://via.placeholder.com/800x400/4A90D9/FFFFFF? text={quote_plus(self.topic)}"
    
    def _split_sentences(self, text: str) -> List[str]:
        if not text:
            return []
        result = []
        current = ""
        for char in text: 
            current += char
            if char in ". !?" and len(current) > 20:
                result.append(current.strip())
                current = ""
        if current.strip():
            result.append(current.strip())
        return result
    
    def _extract_key_insights(self) -> List[str]:
        """핵심 인사이트 추출 (영어)"""
        insights = []
        for art in self.articles[: 5]: 
            desc = art.get("description", "")
            text = art.get("text", "")
            
            if desc and len(desc) > 50:
                sents = self._split_sentences(desc)
                if sents:
                    insights.append(sents[0][:150])
            elif text: 
                sents = self._split_sentences(text)
                if sents: 
                    insights.append(sents[0][:150])
        
        return insights[: 4]
    
    def _generate_conclusion(self):
        """결론 생성 및 캐시"""
        if self._conclusion_en:
            return
        
        topic_name = self.topic.replace("-", " ").title()
        insights = self._extract_key_insights()
        
        if insights:
            # 핵심 인사이트 합쳐서 결론 생성
            self._conclusion_en = " ".join(insights[: 3])[:500]
        else:
            self._conclusion_en = f"Stay informed with the latest {topic_name} news and trends."
        
        self._conclusion_ko = safe_translate(self._conclusion_en)
    
    def _generate_condensed_title(self) -> Tuple[str, str]:
        """결론에서 함축적 제목 생성"""
        self._generate_conclusion()
        
        # 결론에서 핵심 키워드 추출
        conclusion_words = self._conclusion_en.split()
        
        # 첫 10단어 정도로 함축
        if len(conclusion_words) > 10:
            title_en = " ".join(conclusion_words[:10]) + "..."
        elif len(conclusion_words) > 5:
            title_en = " ".join(conclusion_words[: 7])
        else:
            # 폴백:  첫 번째 기사 제목에서 추출
            if self.articles and self.articles[0].get("title"):
                first_title = self.articles[0]["title"]
                title_words = first_title.split()[:8]
                title_en = " ".join(title_words)
            else:
                title_en = f"Latest {self.topic.replace('-', ' ').title()} Updates"
        
        # 불필요한 문장부호 정리
        title_en = title_en.rstrip(".,;:")
        
        # 한글 번역
        title_ko = safe_translate(title_en)
        
        return title_en, title_ko
    
    def _build_hero_section(self) -> str:
        hero_img = self._get_best_image(self.articles[0] if self.articles else {}, 0)
        topic_name = self.topic.replace("-", " ").title()
        today_str = datetime.now().strftime("%B %d, %Y")
        
        return f'''
<div class="hero-section" style="position: relative; margin-bottom: 30px;">
  <img src="{hero_img}" alt="{topic_name} featured image" 
       style="width: 100%; max-height: 500px; object-fit: cover; border-radius: 16px; box-shadow: 0 4px 20px rgba(0,0,0,0.15);">
  <div style="position: absolute; bottom: 20px; left: 20px; background: rgba(0,0,0,0.7); color: white; padding: 12px 24px; border-radius: 8px;">
    <h1 style="margin: 0; font-size:  28px;">{topic_name}</h1>
    <p style="margin: 5px 0 0 0; opacity: 0.9;">{today_str}</p>
  </div>
</div>
'''
    
    def _build_intro(self) -> str:
        topic_name = self.topic.replace("-", " ").title()
        article_count = len(self.articles)
        domains = list(set(art.get("domain", "") for art in self.articles[: 5] if art.get("domain")))
        
        if article_count > 0 and domains:
            source_text = ", ".join(domains[: 3])
            intro_en = f"Today we've curated {article_count} articles from {source_text} covering the latest in {topic_name}. Dive into the original content below with Korean summaries for each section."
        else:
            intro_en = f"Explore the latest {topic_name} trends and insights. Each section includes the original English content with Korean summaries."
        
        intro_ko = safe_translate(intro_en)
        
        # 하이라이트 (영어 원문 제목들)
        highlights = []
        for art in self. articles[:5]:
            title = art.get("title", "")
            if title and len(title) > 10:
                highlights.append(f"• {title[:80]}")
        
        highlights_html = "<br>".join(highlights) if highlights else "• Latest trends and updates"
        
        return f'''
<div class="intro-section" style="background: linear-gradient(135deg, #f5f7fa 0%, #e4e8eb 100%); padding: 25px; border-radius: 16px; margin-bottom: 30px;">
  <h2 style="margin-top: 0; color: #333;">📌 {topic_name} Daily Digest</h2>
  
  <p style="font-size: 16px; line-height: 1.8; color: #333; margin-bottom: 12px;">
    {intro_en}
  </p>
  
  <p style="font-size: 14px; line-height: 1.7; color: #666; margin-bottom: 15px; padding:  10px; background: #e8f4f8; border-radius: 8px;">
    💬 {intro_ko}
  </p>
  
  <div style="background: white; padding: 15px; border-radius: 8px; font-size: 14px; line-height: 2; color: #555;">
    <strong>Featured Articles:</strong><br>
    {highlights_html}
  </div>
</div>
'''
    
    def _build_toc(self) -> str:
        if len(self.articles) < 3:
            return ""
        
        toc_items = []
        for i, art in enumerate(self.articles[: 8]):
            title = art.get("title", f"Section {i+1}")[:60]
            anchor = f"section-{i+1}"
            toc_items.append(f'<li><a href="#{anchor}" style="color: #4A90D9; text-decoration: none;">{title}</a></li>')
        
        return f'''
<div class="toc" style="background: #fafafa; padding: 20px; border-radius: 12px; margin-bottom: 30px; border-left: 4px solid #4A90D9;">
  <h3 style="margin-top: 0;">📋 Table of Contents / 목차</h3>
  <ol style="margin:  0; padding-left: 20px; line-height: 2;">
    {"".join(toc_items)}
  </ol>
</div>
'''
    
    def _build_adsense(self) -> str:
        if not (self.adsense_client and self.adsense_slot):
            return ""
        
        return f'''
<div class="adsense-container" style="margin:  25px 0; text-align: center; min-height: 100px;">
<ins class="adsbygoogle"
     style="display:block"
     data-ad-client="{self.adsense_client}"
     data-ad-slot="{self.adsense_slot}"
     data-ad-format="auto"
     data-full-width-responsive="true"></ins>
<script>(adsbygoogle = window.adsbygoogle || []).push({{}});</script>
</div>
'''
    
    def _build_article_sections(self) -> str:
        """영어 원문 + 한글 요약 주석"""
        sections = []
        image_count = 1
        
        for i, art in enumerate(self.articles[: 10]):
            title = art.get("title", f"Section {i+1}")
            text = art.get("text", "")
            description = art.get("description", "")
            
            # 영어 원문
            content_en = text[: 1500] if text else description[: 800]
            if len(content_en) < 100:
                continue
            
            # 영어 문단 분리
            sentences = self._split_sentences(content_en)
            paragraphs = []
            current_para = []
            
            for sent in sentences:
                current_para.append(sent)
                if len(" ".join(current_para)) > 250:
                    paragraphs.append(" ".join(current_para))
                    current_para = []
            if current_para:
                paragraphs.append(" ".join(current_para))
            
            # 영어 원문 HTML (원문 그대로!)
            para_html_en = ""
            for p in paragraphs[: 5]:
                para_html_en += f'<p style="font-size: 16px; line-height: 1.9; color: #333; margin-bottom: 15px;">{p}</p>'
            
            # 한글 요약 (단락 요약)
            summary_for_translate = " ".join(paragraphs[:2])[:500]
            summary_ko = safe_translate(summary_for_translate)
            
            korean_note = f'''
<div style="background: linear-gradient(135deg, #e8f4f8 0%, #f0f7ff 100%); border-left: 4px solid #4A90D9; padding: 15px 18px; margin: 20px 0; border-radius: 0 12px 12px 0;">
  <p style="font-size: 12px; color: #4A90D9; margin: 0 0 8px 0; font-weight: bold;">💬 한글 요약 / Korean Summary</p>
  <p style="font-size: 14px; color: #444; margin: 0; line-height: 1.7;">{summary_ko[: 350]}</p>
</div>
'''
            
            # 이미지
            img_html = ""
            if image_count < 6:
                img_src = self._get_best_image(art, image_count)
                img_html = f'''
<figure style="margin: 20px 0;">
  <img src="{img_src}" alt="{title}" 
       style="width: 100%; max-height: 450px; object-fit: cover; border-radius: 12px; box-shadow: 0 2px 12px rgba(0,0,0,0.1);">
  <figcaption style="text-align: center; font-size: 13px; color: #888; margin-top: 8px;">{title[: 60]}</figcaption>
</figure>
'''
                image_count += 1
            
            # 출처
            source_url = art.get("url", "")
            source_domain = art.get("domain", "")
            source_html = ""
            if source_url: 
                source_html = f'''
<p style="font-size: 12px; color: #999; margin-top: 15px; padding-top: 10px; border-top: 1px solid #eee;">
  📎 Source: <a href="{source_url}" target="_blank" rel="noopener noreferrer" style="color: #4A90D9;">{source_domain}</a>
</p>
'''
            
            anchor_id = f"section-{i+1}"
            sections.append(f'''
<section id="{anchor_id}" class="article-section" style="margin-bottom: 50px; padding-bottom: 30px; border-bottom: 1px solid #eee;">
  <h2 style="font-size: 22px; color: #222; border-left: 5px solid #4A90D9; padding-left: 15px; margin-bottom: 20px;">{title}</h2>
  {img_html}
  
  <!-- English Original / 영어 원문 -->
  <div class="english-content" style="margin-bottom: 15px;">
    {para_html_en}
  </div>
  
  <!-- Korean Summary / 한글 요약 -->
  {korean_note}
  
  {source_html}
</section>
''')
        
        return "\n".join(sections)
    
    def _build_product_section(self) -> str:
        items = self.products[:6] if self.products else []
        if not items:
            return ""
        
        cards = []
        for prod in items:
            title = (prod.get("title") or "Recommended Product")[: 60]
            title_ko = safe_translate(title)
            price = prod.get("price") or "Check Price"
            image = prod.get("image") or f"https://via.placeholder.com/200x200/f0f0f0/999999?text=Product"
            buy_link = prod.get("buy_link") or prod.get("url") or self._get_search_link(title)
            
            domain = prod.get("domain", "")
            if "coupang" in domain:
                btn_text = "🛒 Coupang"
                btn_color = "#E4002B"
            elif "amazon" in domain:
                btn_text = "🛒 Amazon"
                btn_color = "#FF9900"
            else:
                btn_text = "🛒 Buy"
                btn_color = "#4A90D9"
            
            cards.append(f'''
<div class="product-card" style="border: 1px solid #e8e8e8; border-radius: 16px; padding: 20px; margin: 15px 0; display: flex; gap: 20px; background: white; box-shadow: 0 2px 8px rgba(0,0,0,0.05);">
  <a href="{buy_link}" target="_blank" rel="noopener noreferrer nofollow" style="flex-shrink: 0;">
    <img src="{image}" alt="{title}" style="width: 150px; height: 150px; object-fit: cover; border-radius: 12px;">
  </a>
  <div style="flex: 1; display: flex; flex-direction: column; justify-content: center;">
    <h4 style="margin: 0 0 5px 0; font-size:  16px; color: #222;">{title}</h4>
    <p style="margin: 0 0 8px 0; font-size:  13px; color: #666;">{title_ko}</p>
    <p style="color: #E53935; font-weight: bold; font-size: 20px; margin: 5px 0;">{price}</p>
    <a href="{buy_link}" target="_blank" rel="noopener noreferrer nofollow" 
       style="display: inline-block; background: {btn_color}; color: white; padding: 10px 20px; border-radius: 8px; text-decoration: none; font-weight: bold; font-size: 13px; text-align: center; margin-top: 8px; max-width: 150px;">
      {btn_text}
    </a>
  </div>
</div>
''')
        
        return f'''
<section class="products-section" style="margin: 50px 0; padding: 30px; background: linear-gradient(135deg, #fff9f0 0%, #fff5e6 100%); border-radius: 20px;">
  <h2 style="font-size: 26px; text-align: center; margin-bottom: 10px;">🛍️ Recommended / 추천 제품</h2>
  <p style="text-align: center; color: #888; margin-bottom: 20px; font-size: 13px;">※ Contains affiliate links / 제휴 링크 포함</p>
  {"".join(cards)}
</section>
'''
    
    def _build_map_section(self) -> str:
        map_topics = ["k-cafe", "travel", "coffee"]
        if self.topic.lower().replace(" ", "-") not in map_topics:
            return ""
        if not self.maps_api_key:
            return ""
        
        queries = {
            "k-cafe": "best+cafes+in+Seoul+Korea",
            "travel": "popular+travel+destinations",
            "coffee": "specialty+coffee+shops+near+me"
        }
        query = queries. get(self.topic.lower().replace(" ", "-"), self.topic.replace(" ", "+"))
        
        return f'''
<section class="map-section" style="margin: 40px 0;">
  <h2 style="font-size: 24px; margin-bottom: 20px;">📍 Related Places / 관련 장소</h2>
  <div style="border-radius: 16px; overflow: hidden; box-shadow: 0 4px 20px rgba(0,0,0,0.1);">
    <iframe width="100%" height="400" style="border: 0;" loading="lazy" allowfullscreen
      src="https://www.google.com/maps/embed/v1/search?key={self.maps_api_key}&q={query}&zoom=13">
    </iframe>
  </div>
</section>
'''
    
    def _build_conclusion_section(self) -> str:
        """결론 섹션 (���/한 병렬)"""
        self._generate_conclusion()
        
        topic_name = self.topic.replace("-", " ").title()
        article_count = len(self.articles)
        product_count = len(self.products)
        
        stats_en = f"Today's digest covered {article_count} articles on {topic_name}."
        stats_ko = f"오늘 {topic_name} 관련 {article_count}개의 기사를 다뤘습니다."
        
        if product_count > 0:
            stats_en += f" Plus {product_count} recommended products."
            stats_ko += f" {product_count}개의 추천 제품도 소개했습니다."
        
        return f'''
<section class="conclusion-section" style="margin: 50px 0;">
  <!-- English Conclusion -->
  <div style="background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%); color: white; padding: 35px; border-radius: 20px; margin-bottom: 20px;">
    <h2 style="font-size: 24px; margin-bottom: 15px;">📌 Conclusion</h2>
    <p style="font-size: 14px; line-height: 1.7; margin-bottom: 15px; opacity: 0.85;">{stats_en}</p>
    <p style="font-size: 16px; line-height: 1.9; margin: 0;">{self._conclusion_en}</p>
  </div>
  
  <!-- Korean Conclusion -->
  <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 35px; border-radius: 20px; box-shadow: 0 10px 40px rgba(102, 126, 234, 0.3);">
    <h2 style="font-size: 24px; margin-bottom: 15px;">📝 결론 및 요약</h2>
    <p style="font-size: 14px; line-height: 1.7; margin-bottom: 15px; opacity: 0.85;">{stats_ko}</p>
    <p style="font-size: 16px; line-height: 1.9; margin: 0;">{self._conclusion_ko}</p>
  </div>
</section>
'''
    
    def _build_sources(self) -> str:
        if not self.articles:
            return ""
        
        sources = []
        seen = set()
        for art in self.articles[: 12]: 
            url = art.get("url")
            title = (art.get("title") or "")[: 60]
            domain = art.get("domain", "")
            if url and url not in seen:
                sources.append(f'<li style="margin-bottom: 8px;"><a href="{url}" target="_blank" rel="noopener" style="color: #4A90D9; text-decoration: none;">{title}</a> <span style="color: #999;">({domain})</span></li>')
                seen.add(url)
        
        if not sources:
            return ""
        
        return f'''
<section class="sources-section" style="margin: 40px 0; padding: 25px; background: #f8f9fa; border-radius: 12px;">
  <h3 style="margin-top: 0; margin-bottom: 15px; color: #333;">📚 References / 참고 자료</h3>
  <ul style="margin: 0; padding-left: 20px; line-height: 1.8;">
    {"".join(sources)}
  </ul>
</section>
'''
    
    def _get_search_link(self, title: str) -> str:
        q = quote_plus(title)
        if self.region == "kr":
            return f"https://www.coupang.com/np/search?q={q}"
        return f"https://www.amazon.com/s?k={q}"
    
    def build(self) -> Tuple[str, str]:
        today = datetime.now().strftime("%Y-%m-%d")
        topic_name = self.topic.replace("-", " ").title()
        
        # 결론 먼저 생성
        self._generate_conclusion()
        
        # 결론에서 함축적 제목 생성
        title_en, title_ko = self._generate_condensed_title()
        
        # 최종 제목:  영어 / 한글 | 주제 (날짜)
        final_title = f"{title_en} / {title_ko} | {topic_name} ({today})"
        
        parts = [
            self._build_hero_section(),
            self._build_intro(),
            self._build_toc(),
            self._build_adsense(),
            self._build_article_sections(),
            self._build_map_section(),
            self._build_adsense(),
            self._build_product_section(),
            self._build_adsense(),
            self._build_conclusion_section(),
            self._build_sources(),
        ]
        
        parts.append(f'''
<footer style="text-align: center; padding: 30px; color: #999; font-size: 13px; border-top: 1px solid #eee; margin-top: 50px;">
  <p style="margin: 5px 0;">Automatically generated by AI / AI 자동 생성 콘텐츠</p>
  <p style="margin: 5px 0;">© {datetime.now().year} Auto Post Daily</p>
</footer>
''')
        
        html = f'''<! DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="description" content="{topic_name} - {title_en}">
  <title>{final_title}</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; padding: 0; }}
    @media (max-width: 768px) {{
      .product-card {{ flex-direction: column ! important; text-align: center; }}
      .product-card img {{ width: 100% !important; max-width: 200px; margin: 0auto; }}
    }}
  </style>
</head>
<body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif; max-width: 820px; margin: 0 auto; padding: 20px; color: #333; background:  #fff;">
  <article>
    {"".join(parts)}
  </article>
</body>
</html>
'''
        
        return final_title, html


def build_rich_post(topic: str, articles: List[Dict], products: List[Dict], ai_images: List[str] = None) -> Tuple[str, str]:
    builder = PostBuilder(topic, articles, products)
    if ai_images:
        builder. set_ai_images(ai_images)
    return builder.build()
