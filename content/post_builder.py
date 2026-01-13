# -*- coding: utf-8 -*-
"""
풍성한 포스트 빌더 - 서론/본론/결론 + 영문 위 한글 아래 + 제품 분산 배치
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
        
        # 서브 카테고리 가져오기
        self.subcategory = ""
        self.subcategory_ko = ""
        try:
            from config.topics import get_topic_subcategory
            self.subcategory, self.subcategory_ko = get_topic_subcategory(topic)
        except: 
            pass
        
        # 번역기 초기화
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
    
    def set_ai_images(self, images:  List[str]):
        self.ai_images = images or []
    
    def _get_best_image(self, article: Dict, fallback_idx: int = 0) -> str:
        if article.get("og_image"):
            return article["og_image"]
        if article.get("images"):
            return article["images"][0]
        if fallback_idx < len(self.ai_images):
            return self. ai_images[fallback_idx]
        return f"https://via.placeholder.com/800x400/4A90D9/FFFFFF?text={quote_plus(self.topic)}"
    
    def _get_all_images(self, article: Dict) -> List[str]: 
        """기사의 모든 이미지 수집"""
        images = []
        if article.get("og_image"):
            images.append(article["og_image"])
        if article. get("images"):
            images.extend(article["images"][:5])
        return images[: 6]
    
    def _get_affiliate_link(self, title: str, domain: str = "") -> Tuple[str, str]:
        q = quote_plus(title[: 50])
        
        coupang_id = os.getenv("COUPANG_PARTNERS_PARTNER_ID", "")
        amazon_tag = os.getenv("AMAZON_PA_PARTNER_TAG", "")
        
        if "coupang" in domain. lower() or self.region == "kr": 
            if coupang_id:
                url = f"https://www.coupang.com/np/search?q={q}&channel=user&component=&eventCategory=SRP&trcid={coupang_id}"
            else:
                url = f"https://www.coupang. com/np/search?q={q}"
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
    
    def _build_product_card_inline(self, title: str, image:  str = None) -> str:
        """본문 중간에 삽입되는 제품 카드"""
        title_ko = self._translate(title) or title
        buy_link, btn_text = self._get_affiliate_link(title)
        img_src = image or f"https://via.placeholder.com/150x150/f0f0f0/999999?text=Product"
        
        return f'''
<div class="inline-product" style="background:  linear-gradient(135deg, #fff9f0 0%, #fff5e6 100%); border: 2px solid #ff9800; border-radius:  16px; padding: 20px; margin: 25px 0; display: flex; gap: 20px; align-items: center;">
  <a href="{buy_link}" target="_blank" rel="noopener noreferrer nofollow">
    <img src="{img_src}" alt="{title}" style="width: 120px; height: 120px; object-fit: cover; border-radius: 12px;">
  </a>
  <div style="flex:  1;">
    <p style="margin: 0 0 5px 0; font-size: 12px; color: #ff9800; font-weight: bold;">🔥 HOT ITEM</p>
    <h4 style="margin:  0 0 5px 0; font-size: 16px; color: #222;">{title}</h4>
    <p style="margin: 0 0 10px 0; font-size: 14px; color: #666;">→ {title_ko}</p>
    <a href="{buy_link}" target="_blank" rel="noopener noreferrer nofollow" 
       style="display: inline-block; background: #ff9800; color: white; padding: 10px 20px; border-radius: 8px; text-decoration: none; font-weight: bold; font-size: 13px;">
      {btn_text}
    </a>
  </div>
</div>
'''
    
    def _build_hero_section(self) -> str:
        hero_img = self._get_best_image(self.articles[0] if self.articles else {}, 0)
        topic_name = self.topic.replace("-", " ").title()
        topic_name_ko = self._translate(topic_name) or topic_name
        
        # 서브 카테고리 표시
        subcat_display = ""
        if self. subcategory_ko:
            subcat_display = f'<p style="margin: 3px 0 0 0; font-size: 14px; opacity: 0.9;">📂 {self.subcategory_ko}</p>'
        
        return f'''
<div class="hero-section" style="position: relative; margin-bottom: 30px;">
  <a href="#introduction" style="display:  block;">
    <img src="{hero_img}" alt="{topic_name} featured image" 
         style="width: 100%; max-height: 500px; object-fit: cover; border-radius: 16px; box-shadow: 0 4px 20px rgba(0,0,0,0.15); cursor: pointer;">
  </a>
  <div style="position: absolute; bottom:  20px; left: 20px; background: rgba(0,0,0,0.75); color: white; padding: 15px 25px; border-radius: 12px;">
    <h1 style="margin: 0; font-size: 24px;">{topic_name}</h1>
    <p style="margin: 3px 0 0 0; font-size: 18px;">{topic_name_ko}</p>
    {subcat_display}
    <p style="margin: 8px 0 0 0; opacity: 0.8; font-size: 13px;">📅 {datetime.now().strftime("%Y. %m.%d")} Update</p>
  </div>
</div>
'''
    
    def _build_introduction(self) -> str:
        """서론 섹션"""
        today = datetime.now().strftime("%Y년 %m월 %d일")
        topic_name = self. topic.replace("-", " ").title()
        topic_name_ko = self._translate(topic_name) or topic_name
        subcat_ko = self.subcategory_ko or topic_name_ko
        
        # 영문 서론
        intro_en = f"""
Welcome to today's {topic_name} report! In this comprehensive guide, we'll explore the latest trends, 
expert recommendations, and must-have products in the {self.subcategory. replace('-', ' ') if self.subcategory else topic_name} category.  
Whether you're a seasoned enthusiast or just starting out, this article has something valuable for everyone. 
We've carefully curated information from trusted sources to bring you the most up-to-date and relevant content.
"""
        
        # 한글 서론
        intro_ko = f"""
오늘의 {topic_name_ko} 리포트에 오신 것을 환영합니다! 이 종합 가이드에서는 {subcat_ko} 카테고리의 
최신 트렌드, 전문가 추천, 필수 제품들을 살펴보겠습니다.  
베테랑이든 이제 막 시작하는 분이든, 이 글에는 모든 분들에게 유용한 정보가 담겨 있습니다.
신뢰할 수 있는 소스에서 정보를 신중하게 선별하여 가장 최신의 관련 콘텐츠를 제공합니다.
"""
        
        return f'''
<section id="introduction" class="intro-section" style="margin-bottom: 40px;">
  <h2 style="font-size: 26px; color: #222; border-bottom: 3px solid #4A90D9; padding-bottom: 10px; margin-bottom: 25px;">
    📌 Introduction | 서론
  </h2>
  
  <!-- English -->
  <div style="background: #f8f9fa; padding:  25px; border-radius: 12px; margin-bottom: 20px;">
    <h4 style="margin: 0 0 15px 0; color: #4A90D9; font-size: 14px;">🇬🇧 English</h4>
    <p style="font-size: 16px; line-height: 1.9; color: #444; margin: 0;">{intro_en}</p>
  </div>
  
  <!-- Korean -->
  <div style="background: #fff5f0; padding: 25px; border-radius: 12px;">
    <h4 style="margin:  0 0 15px 0; color: #E65100; font-size: 14px;">🇰🇷 한국어</h4>
    <p style="font-size:  16px; line-height: 1.9; color: #333; margin: 0;">{intro_ko}</p>
  </div>
</section>
'''
    
    def _build_toc(self) -> str:
        if len(self.articles) < 2:
            return ""
        
        toc_items = ['<li><a href="#introduction" style="color: #4A90D9;">Introduction | 서론</a></li>']
        
        for i, art in enumerate(self. articles[: 10]):
            title = art.get("title", f"Section {i+1}")[: 50]
            title_ko = self._translate(title) or title
            anchor = f"section-{i+1}"
            toc_items.append(f'<li><a href="#{anchor}" style="color: #4A90D9;">{title[: 40]}.. . <br><span style="color: #888; font-size: 12px;">→ {title_ko[: 40]}...</span></a></li>')
        
        toc_items.append('<li><a href="#conclusion" style="color:  #4A90D9;">Conclusion | 결론</a></li>')
        
        return f'''
<div class="toc" style="background: #fafafa; padding: 25px; border-radius: 12px; margin-bottom: 35px; border-left: 5px solid #4A90D9;">
  <h3 style="margin-top: 0; font-size: 20px;">📋 Table of Contents | 목차</h3>
  <ol style="margin:  0; padding-left: 20px; line-height: 2. 5;">
    {"".join(toc_items)}
  </ol>
</div>
'''
    
    def _build_adsense(self) -> str:
        if not (self.adsense_client and self. adsense_slot):
            return ""
        
        return f'''
<div class="adsense-container" style="margin:  30px 0; text-align: center; min-height: 100px;">
<ins class="adsbygoogle"
     style="display: block"
     data-ad-client="{self. adsense_client}"
     data-ad-slot="{self.adsense_slot}"
     data-ad-format="auto"
     data-full-width-responsive="true"></ins>
<script>(adsbygoogle = window.adsbygoogle || []).push({{}});</script>
</div>
'''
    
    def _build_main_content(self) -> str:
        """본론 섹션들 (영문 위 + 한글 아래 + 이미지 2배 + 제품 분산)"""
        sections = []
        image_count = 1
        product_positions = [1, 3, 5, 7, 9]  # 제품 삽입 위치
        
        for i, art in enumerate(self.articles[: 12]):
            title = art. get("title", f"Section {i+1}")
            title_ko = self._translate(title) or title
            text = art.get("text", "")
            description = art.get("description", "")
            
            # 영문 원문 (더 많이)
            content_en = text[: 1500] if text else description[:800]
            if len(content_en) < 100:
                continue
            
            # 한글 번역
            content_ko = self._translate(content_en[: 1200]) or ""
            
            # 영문 문단 (더 많이)
            sentences_en = self._split_sentences(content_en)
            paragraphs_en = []
            current = []
            for sent in sentences_en: 
                current.append(sent)
                if len(" ".join(current)) > 250:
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
                if len(" ".join(current)) > 180:
                    paragraphs_ko. append(" ".join(current))
                    current = []
            if current:
                paragraphs_ko.append(" ".join(current))
            
            # 영문 본문 HTML (더 많은 문단)
            en_html = "".join(f'<p style="font-size: 15px; line-height: 1.9; color: #444; margin-bottom: 15px;">{p}</p>' for p in paragraphs_en[: 5])
            
            # 한글 본문 HTML
            ko_html = "".join(f'<p style="font-size:  15px; line-height: 1.9; color: #333; margin-bottom: 15px;">{p}</p>' for p in paragraphs_ko[: 5])
            
            # 이미지들 (여러 개)
            all_images = self._get_all_images(art)
            img_html_parts = []
            
            for img_idx, img_src in enumerate(all_images[: 3]):  # 섹션당 최대 3개
                if image_count <= 12:
                    source_url = art.get("url", "")
                    if source_url: 
                        img_html_parts.append(f'''
<figure style="margin:  20px 0;">
  <a href="{source_url}" target="_blank" rel="noopener noreferrer">
    <img src="{img_src}" alt="{title} - Image {img_idx+1}" 
         style="width: 100%; max-height: 450px; object-fit: cover; border-radius: 12px; box-shadow: 0 2px 12px rgba(0,0,0,0.1); cursor: pointer;">
  </a>
  <figcaption style="text-align: center; font-size: 12px; color: #888; margin-top:  8px;">📸 Click to view source | 클릭하여 원문 보기</figcaption>
</figure>
''')
                    else:
                        img_html_parts.append(f'''
<figure style="margin: 20px 0;">
  <img src="{img_src}" alt="{title} - Image {img_idx+1}" 
       style="width: 100%; max-height: 450px; object-fit: cover; border-radius: 12px; box-shadow:  0 2px 12px rgba(0,0,0,0.1);">
</figure>
''')
                    image_count += 1
            
            # AI 이미지 추가
            if image_count <= 12 and i < len(self.ai_images):
                img_html_parts.append(f'''
<figure style="margin: 20px 0;">
  <img src="{self.ai_images[i]}" alt="{title} - AI Generated" 
       style="width: 100%; max-height:  400px; object-fit: cover; border-radius: 12px; box-shadow:  0 2px 12px rgba(0,0,0,0.1);">
  <figcaption style="text-align: center; font-size: 12px; color: #888; margin-top:  8px;">🎨 AI Generated Image</figcaption>
</figure>
''')
                image_count += 1
            
            images_html = "\n".join(img_html_parts)
            
            # 출처
            source_url = art.get("url", "")
            source_domain = art.get("domain", "")
            source_html = ""
            if source_url:
                source_html = f'''
<p style="font-size: 12px; color: #999; margin-top:  20px; padding-top: 15px; border-top: 1px solid #eee;">
  📎 Source | 출처: <a href="{source_url}" target="_blank" rel="noopener noreferrer" style="color: #4A90D9;">{source_domain}</a>
</p>
'''
            
            # 제품 카드 삽입 (분산)
            product_html = ""
            if i in product_positions and self.products:
                prod_idx = product_positions. index(i) % len(self.products)
                prod = self.products[prod_idx]
                product_html = self._build_product_card_inline(
                    prod. get("title", "Hot Product"),
                    prod.get("image")
                )
            
            anchor_id = f"section-{i+1}"
            sections.append(f'''
<section id="{anchor_id}" class="main-section" style="margin-bottom: 60px; padding-bottom: 40px; border-bottom: 2px solid #f0f0f0;">
  <!-- Section Title -->
  <h2 style="font-size: 24px; color: #222; border-left: 5px solid #4A90D9; padding-left: 15px; margin-bottom: 8px;">{title}</h2>
  <h3 style="font-size: 18px; color: #666; padding-left: 20px; margin-bottom: 25px; font-weight: normal;">→ {title_ko}</h3>
  
  <!-- Images -->
  {images_html}
  
  <!-- English Content -->
  <div style="background:  #f8f9fa; padding: 25px; border-radius: 12px; margin:  25px 0;">
    <h4 style="margin: 0 0 18px 0; color: #4A90D9; font-size: 15px; display: flex; align-items:  center; gap: 8px;">
      🇬🇧 English Original
    </h4>
    {en_html}
  </div>
  
  <!-- Product Card (if applicable) -->
  {product_html}
  
  <!-- Korean Content -->
  <div style="background:  linear-gradient(135deg, #fff8f5 0%, #fff5f0 100%); padding: 25px; border-radius: 12px; margin:  25px 0; border-left: 4px solid #E65100;">
    <h4 style="margin: 0 0 18px 0; color:  #E65100; font-size: 15px; display:  flex; align-items: center; gap:  8px;">
      🇰🇷 한글 번역
    </h4>
    {ko_html}
  </div>
  
  {source_html}
</section>
''')
        
        return "\n".join(sections)
    
    def _build_conclusion(self) -> str:
        """결론 섹션 (영/한 둘 다)"""
        topic_name = self.topic.replace("-", " ").title()
        topic_name_ko = self._translate(topic_name) or topic_name
        subcat_ko = self. subcategory_ko or topic_name_ko
        
        # 크롤링 데이터 기반 요약
        all_titles = [art. get("title", "") for art in self. articles[:5]]
        titles_summary = ", ".join([t[: 30] for t in all_titles if t])
        
        conclusion_en = f"""
In this comprehensive {topic_name} guide, we've explored the latest trends, expert insights, and must-have products.  
Key topics covered include:  {titles_summary if titles_summary else 'various trending items and recommendations'}. 

We hope this guide has provided valuable information to help you make informed decisions.  
Stay tuned for more updates and don't forget to check out our recommended products above! 
Remember to always research thoroughly before making any purchase decisions.
"""
        
        conclusion_ko = f"""
이 종합적인 {topic_name_ko} 가이드에서 최신 트렌드, 전문가 인사이트, 필수 제품들을 살펴보았습니다. 
주요 다룬 주제: {titles_summary if titles_summary else '다양한 트렌딩 아이템과 추천 정보'}.

이 가이드가 현명한 결정을 내리는 데 유용한 정보를 제공했기를 바랍니다. 
더 많은 업데이트를 기대해 주시고, 위에서 추천한 제품들도 확인해 보세요! 
구매 결정 전에 항상 충분히 조사하는 것을 잊지 마세요. 
"""
        
        return f'''
<section id="conclusion" class="conclusion-section" style="margin:  50px 0;">
  <h2 style="font-size: 28px; color: #222; border-bottom: 3px solid #667eea; padding-bottom: 10px; margin-bottom: 30px;">
    📝 Conclusion | 결론
  </h2>
  
  <!-- English Conclusion -->
  <div style="background:  linear-gradient(135deg, #4A90D9 0%, #357ABD 100%); color: white; padding: 35px; border-radius: 20px 20px 0 0;">
    <h3 style="margin:  0 0 20px 0; font-size: 22px;">🇬🇧 Summary</h3>
    <p style="font-size: 16px; line-height: 1.9; margin: 0;">{conclusion_en}</p>
  </div>
  
  <!-- Korean Conclusion -->
  <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding:  35px; border-radius: 0 0 20px 20px;">
    <h3 style="margin: 0 0 20px 0; font-size: 22px;">🇰🇷 요약</h3>
    <p style="font-size:  16px; line-height: 1.9; margin: 0;">{conclusion_ko}</p>
  </div>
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
    
    def _build_sources(self) -> str:
        if not self.articles:
            return ""
        
        sources = []
        seen = set()
        for art in self.articles[: 15]:
            url = art.get("url")
            title = (art.get("title") or "")[: 60]
            title_ko = self._translate(title) or title
            domain = art.get("domain", "")
            if url and url not in seen: 
                sources.append(f'''
<li style="margin-bottom: 15px;">
  <a href="{url}" target="_blank" rel="noopener" style="color: #4A90D9; text-decoration:  none; font-size: 14px;">{title}</a><br>
  <span style="color: #666; font-size: 13px;">→ {title_ko}</span>
  <span style="color: #aaa; font-size: 11px; margin-left: 10px;">({domain})</span>
</li>
''')
                seen.add(url)
        
        if not sources:
            return ""
        
        return f'''
<section class="sources-section" style="margin:  40px 0; padding:  30px; background: #f8f9fa; border-radius: 16px;">
  <h3 style="margin-top: 0; margin-bottom: 20px; color: #333; font-size: 20px;">📚 References & Sources | 참고 자료</h3>
  <ul style="margin:  0; padding-left: 20px; line-height: 1.6;">
    {"".join(sources)}
  </ul>
</section>
'''
    
    def build(self) -> Tuple[str, str]: 
        today = datetime.now().strftime("%Y-%m-%d")
        topic_name = self.topic.replace("-", " ").title()
        
        # 서브 카테고리 포함 제목
        if self.subcategory_ko:
            base_title = f"{topic_name} - {self.subcategory_ko} ({today})"
        elif self.articles and self.articles[0].get("title"):
            main_title = self. articles[0]["title"][: 60]
            base_title = f"{main_title} | {topic_name} ({today})"
        else:
            base_title = f"{topic_name} Daily Update - {today}"
        
        title = self._translate_title_bilingual(base_title)
        
        parts = [
            self._build_hero_section(),
            self._build_introduction(),
            self._build_toc(),
            self._build_adsense(),
            self._build_main_content(),
            self._build_map_section(),
            self._build_adsense(),
            self._build_conclusion(),
            self._build_adsense(),
            self._build_sources(),
        ]
        
        # 푸터 (AI 문구 삭제)
        parts.append(f'''
<footer style="text-align: center; padding:  30px; color: #aaa; font-size: 12px; border-top: 1px solid #eee; margin-top: 50px;">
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
    img: hover {{ transform: scale(1.01); transition: transform 0.3s; }}
    . inline-product: hover {{ box-shadow: 0 8px 25px rgba(255,152,0,0.2); }}
    @media (max-width: 768px) {{
      .inline-product {{ flex-direction: column ! important; text-align: center; }}
      .inline-product img {{ width: 100% ! important; max-width: 150px; margin: 0 auto; }}
    }}
  </style>
</head>
<body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif; max-width: 860px; margin: 0 auto; padding: 20px; color: #333; background: #fff;">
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
