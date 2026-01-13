# -*- coding: utf-8 -*-
"""
풍성한 포스트 빌더 - 영문 원문 + 한글 번역 둘 다 표시
"""
import os
import logging
from datetime import datetime
from typing import List, Dict, Tuple
from urllib.parse import quote_plus

logger = logging.getLogger("post_builder")


class PostBuilder: 
    def __init__(self, topic: str, articles: List[Dict], products: List[Dict]):
        self.topic = topic
        self.articles = articles or []
        self. products = products or []
        self.ai_images = []
        
        self. adsense_client = os.getenv("ADSENSE_CLIENT", "")
        self.adsense_slot = os.getenv("ADSENSE_SLOT", "")
        self.maps_api_key = os. getenv("GOOGLE_MAPS_API_KEY", "")
        self.region = os.getenv("REGION", "kr").lower()
        
        self.translator = None
        try:
            from services.translator import get_translator
            self.translator = get_translator()
        except Exception as e:
            logger.warning(f"Translator init failed: {e}")
    
    def _translate(self, text: str) -> str:
        if not text or not self.translator:
            return ""
        try:
            return self.translator.translate(text, "ko")
        except: 
            return ""
    
    def _translate_title_bilingual(self, title: str) -> str:
        if not title:
            return title
        korean = self._translate(title)
        if korean and korean != title:
            return f"{title} | {korean}"
        return title
    
    def set_ai_images(self, images: List[str]):
        self.ai_images = images or []
    
    def _get_best_image(self, article: Dict, fallback_idx: int = 0) -> str:
        if article.get("og_image"):
            return article["og_image"]
        if article.get("images"):
            return article["images"][0]
        if fallback_idx < len(self.ai_images):
            return self. ai_images[fallback_idx]
        return f"https://via.placeholder.com/800x400/4A90D9/FFFFFF?text={quote_plus(self.topic)}"
    
    def _get_affiliate_link(self, title: str, domain: str = "") -> Tuple[str, str]:
        q = quote_plus(title[: 50])
        
        coupang_id = os.getenv("COUPANG_PARTNERS_PARTNER_ID", "")
        amazon_tag = os.getenv("AMAZON_PA_PARTNER_TAG", "")
        
        if "coupang" in domain. lower() or self.region == "kr": 
            if coupang_id:
                url = f"https://www.coupang.com/np/search?q={q}&channel=user&component=&eventCategory=SRP&trcid={coupang_id}"
            else:
                url = f"https://www.coupang.com/np/search?q={q}"
            return url, "🛒 쿠팡에서 보기"
        else:
            if amazon_tag:
                url = f"https://www.amazon.com/s?k={q}&tag={amazon_tag}"
            else: 
                url = f"https://www.amazon.com/s? k={q}"
            return url, "🛒 아마존에서 보기"
    
    def _split_sentences(self, text:  str) -> List[str]:
        if not text:
            return []
        result = []
        current = ""
        for char in text: 
            current += char
            if char in ". !?" and len(current) > 20:
                result. append(current. strip())
                current = ""
        if current.strip():
            result.append(current.strip())
        return result
    
    def _build_hero_section(self) -> str:
        hero_img = self._get_best_image(self.articles[0] if self.articles else {}, 0)
        topic_name = self. topic.replace("-", " ").title()
        topic_name_ko = self._translate(topic_name) or topic_name
        
        return f'''
<div class="hero-section" style="position: relative; margin-bottom: 30px;">
  <a href="#section-1" style="display: block;">
    <img src="{hero_img}" alt="{topic_name} featured image" 
         style="width: 100%; max-height: 500px; object-fit: cover; border-radius: 16px; box-shadow: 0 4px 20px rgba(0,0,0,0.15); cursor: pointer;">
  </a>
  <div style="position: absolute; bottom: 20px; left: 20px; background: rgba(0,0,0,0.7); color: white; padding: 12px 24px; border-radius: 8px;">
    <h1 style="margin: 0; font-size: 24px;">{topic_name}</h1>
    <p style="margin: 3px 0 0 0; font-size: 18px;">{topic_name_ko}</p>
    <p style="margin: 5px 0 0 0; opacity: 0.9; font-size: 14px;">{datetime.now().strftime("%Y년 %m월 %d일")} 업데이트</p>
  </div>
</div>
'''
    
    def _build_intro(self) -> str:
        today = datetime.now().strftime("%Y년 %m월 %d일")
        topic_name = self. topic.replace("-", " ").title()
        topic_name_ko = self._translate(topic_name) or topic_name
        
        highlights = []
        for art in self.articles[: 5]:
            title = art.get("title", "")
            if title and len(title) > 15:
                title_ko = self._translate(title[: 60]) or title[:60]
                highlights. append(f"• {title[: 60]}...")
                highlights.append(f"  → {title_ko}")
        
        if not highlights:
            highlights = ["• Latest trends analysis", "  → 최신 트렌드 분석", "• Expert insights", "  → 전문가 인사이트"]
        
        highlights_html = "<br>".join(highlights)
        
        return f'''
<div class="intro-section" style="background: linear-gradient(135deg, #f5f7fa 0%, #e4e8eb 100%); padding: 25px; border-radius: 16px; margin-bottom: 30px;">
  <h2 style="margin-top: 0; color: #333;">📌 Today's {topic_name} Highlights | 오늘의 {topic_name_ko} 하이라이트</h2>
  <p style="font-size: 16px; line-height: 1.8; color: #555; margin-bottom:  15px;">
    {today} - The latest trends and information in {topic_name}. <br>
    {topic_name_ko} 분야의 최신 트렌드와 정보를 정리했습니다.
  </p>
  <div style="background: white; padding: 15px; border-radius: 8px; font-size: 14px; line-height: 1.8; color: #666;">
    {highlights_html}
  </div>
</div>
'''
    
    def _build_toc(self) -> str:
        if len(self.articles) < 3:
            return ""
        
        toc_items = []
        for i, art in enumerate(self.articles[: 8]):
            title = art. get("title", f"Section {i+1}")[: 50]
            title_ko = self._translate(title) or title
            anchor = f"section-{i+1}"
            toc_items.append(f'<li><a href="#{anchor}" style="color: #4A90D9; text-decoration: none;">{title}<br><span style="color: #888; font-size: 13px;">→ {title_ko}</span></a></li>')
        
        return f'''
<div class="toc" style="background: #fafafa; padding:  20px; border-radius: 12px; margin-bottom: 30px; border-left: 4px solid #4A90D9;">
  <h3 style="margin-top: 0;">📋 Table of Contents | 목차</h3>
  <ol style="margin:  0; padding-left: 20px; line-height: 2.2;">
    {"".join(toc_items)}
  </ol>
</div>
'''
    
    def _build_adsense(self) -> str:
        if not (self.adsense_client and self. adsense_slot):
            return ""
        
        return f'''
<div class="adsense-container" style="margin:  25px 0; text-align: center; min-height: 100px;">
<ins class="adsbygoogle"
     style="display: block"
     data-ad-client="{self.adsense_client}"
     data-ad-slot="{self. adsense_slot}"
     data-ad-format="auto"
     data-full-width-responsive="true"></ins>
<script>(adsbygoogle = window.adsbygoogle || []).push({{}});</script>
</div>
'''
    
    def _build_article_sections(self) -> str:
        """본문 섹션들 (영문 원문 + 한글 번역)"""
        sections = []
        image_count = 1
        
        for i, art in enumerate(self.articles[: 10]):
            title = art.get("title", f"Section {i+1}")
            title_ko = self._translate(title) or title
            text = art.get("text", "")
            description = art.get("description", "")
            
            # 영문 원문
            content_en = text[: 1000] if text else description[: 500]
            if len(content_en) < 80:
                continue
            
            # 한글 번역
            content_ko = self._translate(content_en[: 800]) or ""
            
            # 영문 문단
            sentences_en = self._split_sentences(content_en)
            paragraphs_en = []
            current = []
            for sent in sentences_en: 
                current.append(sent)
                if len(" ".join(current)) > 200:
                    paragraphs_en. append(" ".join(current))
                    current = []
            if current:
                paragraphs_en.append(" ".join(current))
            
            # 한글 문단
            sentences_ko = self._split_sentences(content_ko)
            paragraphs_ko = []
            current = []
            for sent in sentences_ko: 
                current.append(sent)
                if len(" ".join(current)) > 150:
                    paragraphs_ko. append(" ".join(current))
                    current = []
            if current:
                paragraphs_ko.append(" ".join(current))
            
            # 영문 본문 HTML
            en_html = "".join(f'<p style="font-size: 15px; line-height: 1.8; color: #444; margin-bottom: 12px;">{p}</p>' for p in paragraphs_en[: 3])
            
            # 한글 본문 HTML
            ko_html = "".join(f'<p style="font-size:  15px; line-height: 1.9; color: #333; margin-bottom:  12px;">{p}</p>' for p in paragraphs_ko[:3])
            
            # 이미지
            img_html = ""
            if image_count <= 6:
                img_src = self._get_best_image(art, image_count)
                source_url = art.get("url", "")
                
                if source_url: 
                    img_html = f'''
<figure style="margin:  20px 0;">
  <a href="{source_url}" target="_blank" rel="noopener noreferrer">
    <img src="{img_src}" alt="{title}" 
         style="width: 100%; max-height: 450px; object-fit: cover; border-radius: 12px; box-shadow: 0 2px 12px rgba(0,0,0,0.1); cursor: pointer;">
  </a>
  <figcaption style="text-align: center; font-size: 13px; color: #888; margin-top:  8px;">📎 Click to view original | 클릭하여 원문 보기</figcaption>
</figure>
'''
                else:
                    img_html = f'''
<figure style="margin: 20px 0;">
  <img src="{img_src}" alt="{title}" 
       style="width: 100%; max-height: 450px; object-fit: cover; border-radius: 12px; box-shadow: 0 2px 12px rgba(0,0,0,0.1);">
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
  📎 Source | 출처: <a href="{source_url}" target="_blank" rel="noopener noreferrer" style="color: #4A90D9;">{source_domain}</a>
</p>
'''
            
            anchor_id = f"section-{i+1}"
            sections.append(f'''
<section id="{anchor_id}" class="article-section" style="margin-bottom: 50px; padding-bottom: 30px; border-bottom: 1px solid #eee;">
  <h2 style="font-size: 22px; color: #222; border-left: 5px solid #4A90D9; padding-left: 15px; margin-bottom: 10px;">{title}</h2>
  <h3 style="font-size: 18px; color: #555; padding-left: 20px; margin-bottom: 20px; font-weight: normal;">→ {title_ko}</h3>
  
  {img_html}
  
  <!-- English Original -->
  <div style="background: #f8f9fa; padding: 20px; border-radius: 12px; margin-bottom: 20px;">
    <h4 style="margin:  0 0 15px 0; color: #666; font-size:  14px;">🇬🇧 English Original</h4>
    {en_html}
  </div>
  
  <!-- Korean Translation -->
  <div style="background:  #fff5f0; padding: 20px; border-radius: 12px; margin-bottom: 20px;">
    <h4 style="margin: 0 0 15px 0; color:  #666; font-size:  14px;">🇰🇷 한글 번역</h4>
    {ko_html}
  </div>
  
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
            title_ko = self._translate(title) or "추천 제품"
            price = prod.get("price") or "Check Price | 가격 확인"
            image = prod.get("image") or f"https://via.placeholder.com/200x200/f0f0f0/999999?text=Product"
            
            domain = prod.get("domain", "")
            buy_link, btn_text = self._get_affiliate_link(title, domain)
            
            if "coupang" in domain: 
                btn_color = "#E4002B"
            elif "amazon" in domain: 
                btn_color = "#FF9900"
            else: 
                btn_color = "#4A90D9"
            
            cards.append(f'''
<div class="product-card" style="border:  1px solid #e8e8e8; border-radius: 16px; padding: 20px; margin:  15px 0; display: flex; gap: 20px; background: white; box-shadow:  0 2px 8px rgba(0,0,0,0.05);">
  <a href="{buy_link}" target="_blank" rel="noopener noreferrer nofollow" style="flex-shrink: 0;">
    <img src="{image}" alt="{title}" style="width: 160px; height: 160px; object-fit: cover; border-radius: 12px; cursor: pointer;">
  </a>
  <div style="flex:  1; display:  flex; flex-direction: column; justify-content: center;">
    <h4 style="margin:  0 0 5px 0; font-size: 16px; color: #222;">{title}</h4>
    <p style="margin: 0 0 10px 0; font-size: 14px; color: #666;">→ {title_ko}</p>
    <p style="color: #E53935; font-weight: bold; font-size: 22px; margin: 5px 0;">{price}</p>
    <a href="{buy_link}" target="_blank" rel="noopener noreferrer nofollow" 
       style="display: inline-block; background: {btn_color}; color: white; padding: 12px 24px; border-radius: 8px; text-decoration: none; font-weight: bold; font-size: 14px; text-align: center; margin-top: 10px; max-width: 200px;">
      {btn_text}
    </a>
  </div>
</div>
''')
        
        return f'''
<section class="products-section" style="margin:  50px 0; padding: 30px; background: linear-gradient(135deg, #fff9f0 0%, #fff5e6 100%); border-radius: 20px;">
  <h2 style="font-size: 26px; text-align: center; margin-bottom: 5px;">🛍️ Recommended Products | 추천 제품</h2>
  <p style="text-align: center; color: #888; margin-bottom: 25px; font-size: 14px;">※ This post contains affiliate links.  | 이 포스트에는 제휴 링크가 포함되어 있습니다.</p>
  {"".join(cards)}
</section>
'''
    
    def _build_map_section(self) -> str:
        map_topics = ["k-cafe", "travel", "coffee"]
        if self.topic. lower().replace(" ", "-") not in map_topics: 
            return ""
        
        if not self.maps_api_key: 
            return ""
        
        queries = {
            "k-cafe": "best+cafes+in+Seoul+Korea",
            "travel": "popular+travel+destinations",
            "coffee":  "specialty+coffee+shops+near+me"
        }
        query = queries.get(self.topic.lower().replace(" ", "-"), self.topic. replace(" ", "+"))
        
        return f'''
<section class="map-section" style="margin:  40px 0;">
  <h2 style="font-size: 24px; margin-bottom: 20px;">📍 Related Places | 관련 장소</h2>
  <div style="border-radius: 16px; overflow: hidden; box-shadow: 0 4px 20px rgba(0,0,0,0.1);">
    <iframe
      width="100%"
      height="400"
      style="border:  0;"
      loading="lazy"
      allowfullscreen
      referrerpolicy="no-referrer-when-downgrade"
      src="https://www.google.com/maps/embed/v1/search?key={self. maps_api_key}&q={query}&zoom=13">
    </iframe>
  </div>
</section>
'''
    
    def _build_korean_summary(self) -> str:
        """한글 요약 (마지막)"""
        topic_name = self.topic. replace("-", " ").title()
        topic_name_ko = self._translate(topic_name) or topic_name
        
        all_text = " ".join(art.get("text", "")[:300] for art in self.articles[:5])
        
        if len(all_text) < 200:
            summary_en = f"Today we covered the latest trends and recommendations in {topic_name}. We hope this content was helpful to you."
            summary_ko = f"오늘 {topic_name_ko} 분야의 최신 트렌드와 추천 정보를 정리해 드렸습니다.  위 콘텐츠가 도움이 되셨기를 바랍니다."
        else:
            summary_en = all_text[:400] + "..."
            translated = self._translate(all_text[: 400])
            summary_ko = translated[: 400] + "..." if translated else "콘텐츠가 도움이 되셨기를 바랍니다."
        
        return f'''
<section class="summary-section" style="margin:  50px 0;">
  <!-- English Summary -->
  <div style="background: linear-gradient(135deg, #4A90D9 0%, #357ABD 100%); color: white; padding:  30px; border-radius: 20px 20px 0 0;">
    <h2 style="font-size: 24px; margin-bottom: 15px;">📝 Summary</h2>
    <p style="font-size: 16px; line-height: 1.8; margin:  0;">{summary_en}</p>
  </div>
  
  <!-- Korean Summary -->
  <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding:  30px; border-radius: 0 0 20px 20px;">
    <h2 style="font-size: 24px; margin-bottom: 15px;">📝 한글 요약</h2>
    <p style="font-size: 16px; line-height: 1.9; margin: 0;">{summary_ko}</p>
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
            title = (art.get("title") or "")[:60]
            title_ko = self._translate(title) or title
            domain = art.get("domain", "")
            if url and url not in seen: 
                sources.append(f'''
<li style="margin-bottom: 12px;">
  <a href="{url}" target="_blank" rel="noopener" style="color: #4A90D9; text-decoration: none; font-size: 14px;">{title}</a><br>
  <span style="color:  #888; font-size: 13px;">→ {title_ko}</span>
  <span style="color: #aaa; font-size: 12px;">({domain})</span>
</li>
''')
                seen.add(url)
        
        if not sources:
            return ""
        
        return f'''
<section class="sources-section" style="margin: 40px 0; padding: 25px; background: #f8f9fa; border-radius:  12px;">
  <h3 style="margin-top: 0; margin-bottom: 15px; color: #333;">📚 References & Sources | 참고 자료 및 출처</h3>
  <ul style="margin: 0; padding-left:  20px; line-height: 1.6;">
    {"".join(sources)}
  </ul>
</section>
'''
    
    def build(self) -> Tuple[str, str]:
        today = datetime.now().strftime("%Y-%m-%d")
        topic_name = self.topic.replace("-", " ").title()
        
        if self.articles and self.articles[0].get("title"):
            main_title = self. articles[0]["title"][: 70]
            title = self._translate_title_bilingual(f"{main_title} | {topic_name} ({today})")
        else:
            title = self._translate_title_bilingual(f"{topic_name} Daily Update - {today}")
        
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
            self._build_korean_summary(),
            self._build_sources(),
        ]
        
        parts. append(f'''
<footer style="text-align: center; padding: 30px; color: #999; font-size:  13px; border-top: 1px solid #eee; margin-top: 50px;">
  <p style="margin: 5px 0;">This post was automatically generated by AI-powered system. </p>
  <p style="margin: 5px 0;">이 포스트는 AI 기반 자동화 시스템으로 생성되었습니다. </p>
  <p style="margin: 5px 0;">Generated on {today} | © {datetime.now().year} Auto Post Daily</p>
</footer>
''')
        
        html = f'''<! DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="description" content="{topic_name} 최신 트렌드와 추천 정보 - {today}">
  <title>{title}</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; padding: 0; }}
    a: hover {{ opacity: 0.85; }}
    img: hover {{ transform: scale(1.02); transition: transform 0.3s; }}
    @media (max-width: 768px) {{
      .product-card {{ flex-direction: column ! important; text-align: center; }}
      .product-card img {{ width: 100% ! important; max-width: 200px; margin: 0 auto; }}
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
        
        return title, html


def build_rich_post(topic: str, articles: List[Dict], products: List[Dict], ai_images: List[str] = None) -> Tuple[str, str]:
    builder = PostBuilder(topic, articles, products)
    if ai_images: 
        builder.set_ai_images(ai_images)
    return builder.build()
