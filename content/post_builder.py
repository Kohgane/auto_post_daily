# -*- coding: utf-8 -*-
"""
풍성한 포스트 빌더 - 영어 원문 + 한글 요약 + 이미지 외부링크 + 빈공간 제품배너
"""
import os
import logging
import hashlib
from datetime import datetime
from typing import List, Dict, Tuple
from urllib.parse import quote_plus

logger = logging.getLogger("post_builder")


def safe_translate(text: str) -> str:
    """안전한 번역"""
    if not text or len(text.strip()) < 15:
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
        self.all_images = []  # 모든 이미지 수집
        
        self.adsense_client = os.getenv("ADSENSE_CLIENT", "")
        self.adsense_slot = os.getenv("ADSENSE_SLOT", "")
        self.maps_api_key = os.getenv("GOOGLE_MAPS_API_KEY", "")
        self.region = os.getenv("REGION", "kr").lower()
        
        self._conclusion_en = ""
        self._conclusion_ko = ""
        
        # 모든 크롤링 이미지 수집
        self._collect_all_images()
    
    def _collect_all_images(self):
        """모든 크롤링 이미지 수집 (중복 제거)"""
        seen = set()
        for art in self.articles:
            if art.get("og_image"):
                img = art["og_image"]
                if img not in seen:
                    self.all_images.append({"url": img, "title": art.get("title", "")})
                    seen.add(img)
            for img in art.get("images", []):
                if img not in seen:
                    self.all_images.append({"url": img, "title": art.get("title", "")})
                    seen.add(img)
    
    def set_ai_images(self, images: List[str]):
        self.ai_images = images or []
    
    def _get_image(self, index: int, title: str = "") -> Dict:
        """이미지 가져오기 (크롤링 우선, AI 폴백)"""
        if index < len(self.all_images):
            return self.all_images[index]
        
        ai_idx = index - len(self.all_images)
        if ai_idx < len(self.ai_images):
            return {"url": self.ai_images[ai_idx], "title": title}
        
        # 플레이스홀더
        color = hashlib.md5(self.topic.encode()).hexdigest()[:6]
        return {
            "url": f"https://via.placeholder.com/800x400/{color}/FFFFFF?text={quote_plus(title or self.topic)}",
            "title": title
        }
    
    def _get_product_link(self, keyword: str) -> str:
        """제품 검색 링크 생성"""
        q = quote_plus(keyword)
        if self.region == "kr":
            return f"https://www.coupang.com/np/search?q={q}"
        return f"https://www.amazon.com/s?k={q}"
    
    def _split_sentences(self, text: str) -> List[str]:
        if not text:
            return []
        result = []
        current = ""
        for char in text: 
            current += char
            if char in ".!?" and len(current) > 30:
                result.append(current.strip())
                current = ""
        if current.strip():
            result.append(current.strip())
        return result
    
    def _clean_text(self, text: str) -> str:
        """텍스트 정리"""
        if not text:
            return ""
        # 불필요한 문자 제거
        text = text.replace("\n", " ").replace("\r", " ")
        text = " ".join(text.split())  # 연속 공백 제거
        return text.strip()
    
    def _extract_key_insights(self) -> List[str]:
        """핵심 인사이트 추출"""
        insights = []
        for art in self.articles[: 6]: 
            desc = self._clean_text(art.get("description", ""))
            text = self._clean_text(art.get("text", ""))
            
            content = desc if len(desc) > 100 else text
            if content:
                sents = self._split_sentences(content)
                for s in sents[: 2]: 
                    if len(s) > 50 and s not in insights:
                        insights.append(s[: 200])
                        break
        
        return insights[: 5]
    
    def _generate_conclusion(self):
        """결론 생성"""
        if self._conclusion_en:
            return
        
        topic_name = self.topic.replace("-", " ").title()
        insights = self._extract_key_insights()
        
        if insights and len(insights) >= 2:
            self._conclusion_en = " ".join(insights[:3])[:600]
        else:
            # 기사 제목들로 결론 구성
            titles = [art.get("title", "")[:100] for art in self.articles[: 5] if art.get("title")]
            if titles:
                self._conclusion_en = f"Key topics covered today: {'. '.join(titles[: 3])}."[: 600]
            else:
                self._conclusion_en = f"Stay informed with the latest {topic_name} trends and insights."
        
        self._conclusion_ko = safe_translate(self._conclusion_en)
    
    def _generate_condensed_title(self) -> Tuple[str, str]:
        """결론에서 함축적 제목 생성"""
        self._generate_conclusion()
        topic_name = self.topic.replace("-", " ").title()
        
        # 결론의 첫 문장에서 핵심 추출
        first_sent = self._split_sentences(self._conclusion_en)
        if first_sent: 
            # 첫 문장에서 핵심 단어만 추출 (7-10단어)
            words = first_sent[0].split()
            if len(words) > 10:
                title_en = " ".join(words[:8]).rstrip(".,;:") + "..."
            else:
                title_en = first_sent[0].rstrip(".,;:")[: 60]
        else:
            # 폴백:  첫 번째 기사 제목
            if self.articles and self.articles[0].get("title"):
                title_en = self.articles[0]["title"][:50]
            else:
                title_en = f"Today's {topic_name} Insights"
        
        title_ko = safe_translate(title_en)
        
        # 번역 실패시 간단한 제목
        if title_ko == title_en or len(title_ko) < 5:
            title_ko = f"오늘의 {topic_name} 인사이트"
        
        return title_en, title_ko
    
    def _build_image_with_link(self, img_data: Dict, keyword: str, size: str = "full") -> str:
        """클릭 가능한 이미지 (외부링크)"""
        img_url = img_data.get("url", "")
        img_title = img_data.get("title", keyword)[:60]
        product_link = self._get_product_link(keyword)
        
        if size == "full":
            style = "width: 100%; max-height: 450px; object-fit: cover; border-radius: 12px; box-shadow: 0 2px 12px rgba(0,0,0,0.1);"
        elif size == "banner":
            style = "width:  100%; height: 120px; object-fit: cover; border-radius: 8px;"
        else:  # small
            style = "width: 150px; height: 150px; object-fit: cover; border-radius: 8px;"
        
        return f'''
<a href="{product_link}" target="_blank" rel="noopener noreferrer nofollow" title="Shop for {img_title}">
  <img src="{img_url}" alt="{img_title}" style="{style} cursor: pointer; transition: transform 0.2s;" 
       onmouseover="this.style.transform='scale(1.02)'" onmouseout="this.style.transform='scale(1)'">
</a>
'''
    
    def _build_product_banner(self, keyword: str, index: int) -> str:
        """제품 배너 (빈 공간 채움용)"""
        img_data = self._get_image(index, keyword)
        product_link = self._get_product_link(keyword)
        
        # 번역
        keyword_ko = safe_translate(keyword)[:30] if len(keyword) > 5 else keyword
        
        btn_text = "🛒 Shop Now" if self.region != "kr" else "🛒 쇼핑하기"
        btn_color = "#FF9900" if self.region != "kr" else "#E4002B"
        
        return f'''
<div class="product-banner" style="background:  linear-gradient(135deg, #fff5e6 0%, #ffe4cc 100%); border-radius: 12px; padding: 20px; margin: 25px 0; display: flex; align-items: center; gap: 20px;">
  <a href="{product_link}" target="_blank" rel="noopener noreferrer nofollow" style="flex-shrink: 0;">
    <img src="{img_data['url']}" alt="{keyword}" style="width: 100px; height: 100px; object-fit: cover; border-radius: 10px;">
  </a>
  <div style="flex: 1;">
    <p style="margin: 0 0 5px 0; font-size:  14px; color: #666;">Related Products / 관련 제품</p>
    <p style="margin: 0 0 10px 0; font-size:  16px; font-weight: bold; color: #333;">{keyword}</p>
    <p style="margin: 0 0 10px 0; font-size:  13px; color: #888;">{keyword_ko}</p>
    <a href="{product_link}" target="_blank" rel="noopener noreferrer nofollow"
       style="display: inline-block; background: {btn_color}; color: white; padding: 8px 16px; border-radius: 6px; text-decoration: none; font-size: 13px; font-weight: bold;">
      {btn_text}
    </a>
  </div>
</div>
'''
    
    def _build_hero_section(self) -> str:
        img_data = self._get_image(0, self.topic)
        topic_name = self.topic.replace("-", " ").title()
        today_str = datetime.now().strftime("%B %d, %Y")
        product_link = self._get_product_link(topic_name)
        
        return f'''
<div class="hero-section" style="position: relative; margin-bottom: 30px;">
  <a href="{product_link}" target="_blank" rel="noopener noreferrer nofollow">
    <img src="{img_data['url']}" alt="{topic_name} featured image" 
         style="width: 100%; max-height: 500px; object-fit: cover; border-radius: 16px; box-shadow: 0 4px 20px rgba(0,0,0,0.15); cursor: pointer;">
  </a>
  <div style="position:  absolute; bottom: 20px; left: 20px; background: rgba(0,0,0,0.75); color: white; padding: 15px 25px; border-radius: 10px;">
    <h1 style="margin: 0; font-size: 26px;">{topic_name}</h1>
    <p style="margin:  5px 0 0 0; opacity: 0.9; font-size: 14px;">{today_str}</p>
  </div>
</div>
'''
    
    def _build_intro(self) -> str:
        topic_name = self.topic.replace("-", " ").title()
        article_count = len(self.articles)
        image_count = len(self.all_images)
        domains = list(set(art.get("domain", "") for art in self.articles[: 5] if art.get("domain")))
        
        if article_count > 0 and domains:
            source_text = ", ".join(domains[: 3])
            intro_en = f"Welcome to today's {topic_name} digest! We've gathered {article_count} articles from {source_text}. Each section includes the original English content followed by a Korean summary.  Click on images to explore related products."
        else:
            intro_en = f"Explore today's {topic_name} trends. Original content in English with Korean summaries provided."
        
        intro_ko = safe_translate(intro_en)
        
        # 하이라이트 (영어 원문)
        highlights = []
        for art in self.articles[:5]:
            title = art.get("title", "")
            if title and len(title) > 10:
                highlights.append(f"• {title[:80]}")
        
        highlights_html = "<br>".join(highlights) if highlights else "• Latest trends and insights"
        
        return f'''
<div class="intro-section" style="background: linear-gradient(135deg, #f8f9fa 0%, #e9ecef 100%); padding: 25px; border-radius: 16px; margin-bottom: 30px;">
  <h2 style="margin-top: 0; color: #333; font-size: 22px;">📌 {topic_name} Daily Digest</h2>
  
  <div style="background: white; padding: 15px; border-radius: 10px; margin-bottom: 15px;">
    <p style="font-size: 15px; line-height: 1.8; color: #333; margin: 0;">
      {intro_en}
    </p>
  </div>
  
  <div style="background: #e3f2fd; padding: 12px 15px; border-radius: 8px; border-left: 4px solid #2196F3; margin-bottom: 15px;">
    <p style="font-size: 14px; line-height: 1.7; color: #444; margin: 0;">
      💬 {intro_ko}
    </p>
  </div>
  
  <div style="background: white; padding: 15px; border-radius: 10px;">
    <p style="font-size: 13px; color: #666; margin: 0 0 10px 0; font-weight: bold;">📰 Featured Articles: </p>
    <div style="font-size: 14px; line-height: 1.9; color: #555;">
      {highlights_html}
    </div>
  </div>
</div>
'''
    
    def _build_toc(self) -> str:
        if len(self.articles) < 3:
            return ""
        
        toc_items = []
        for i, art in enumerate(self.articles[: 10]):
            title = art.get("title", f"Section {i+1}")[:70]
            anchor = f"section-{i+1}"
            toc_items.append(f'<li><a href="#{anchor}" style="color: #1976D2; text-decoration:  none; line-height: 1.8;">{title}</a></li>')
        
        return f'''
<div class="toc" style="background: #fafafa; padding: 20px; border-radius: 12px; margin-bottom: 30px; border-left: 4px solid #1976D2;">
  <h3 style="margin-top: 0; font-size: 18px;">📋 Table of Contents / 목차</h3>
  <ol style="margin: 0; padding-left: 20px;">
    {"".join(toc_items)}
  </ol>
</div>
'''
    
    def _build_adsense(self) -> str:
        if not (self.adsense_client and self.adsense_slot):
            return ""
        
        return f'''
<div class="adsense-container" style="margin: 25px 0; text-align: center; min-height: 90px;">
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
        """본문 섹션 - 영어 원문 + 한글 요약 + 이미지 링크"""
        sections = []
        image_idx = 1  # 히어로에서 0번 사용
        banner_idx = len(self.all_images)  # 배너용 이미지 인덱스
        
        for i, art in enumerate(self.articles[: 10]):
            title = art.get("title", f"Section {i+1}")
            text = self._clean_text(art.get("text", ""))
            description = self._clean_text(art.get("description", ""))
            
            # 영어 원문 (최소 길이 확보)
            content_en = text if len(text) > 200 else description
            if len(content_en) < 150:
                continue
            
            # 충분한 문단 확보
            sentences = self._split_sentences(content_en[: 2000])
            
            paragraphs = []
            current_para = []
            for sent in sentences:
                current_para.append(sent)
                if len(" ".join(current_para)) > 200:
                    paragraphs.append(" ".join(current_para))
                    current_para = []
            if current_para:
                paragraphs.append(" ".join(current_para))
            
            # 최소 2문단 확보
            if len(paragraphs) < 2 and len(content_en) > 300:
                mid = len(content_en) // 2
                paragraphs = [content_en[:mid], content_en[mid:]]
            
            # 영어 원문 HTML
            para_html_en = ""
            for p in paragraphs[: 5]:
                if len(p) > 50:
                    para_html_en += f'<p style="font-size: 15px; line-height: 1.9; color: #333; margin-bottom: 15px; text-align: justify;">{p}</p>'
            
            # 한글 요약 (전체 요약)
            summary_text = " ".join(paragraphs[: 3])[:600]
            summary_ko = safe_translate(summary_text)
            
            # 번역 실패 체크
            if summary_ko == summary_text or len(summary_ko) < 50:
                summary_ko = f"이 섹션에서는 {self.topic.replace('-', ' ')} 관련 최신 정보를 다룹니다.  자세한 내용은 위 영문 원문을 참고하세요."
            
            korean_note = f'''
<div style="background: linear-gradient(135deg, #e3f2fd 0%, #bbdefb 100%); border-left: 4px solid #1976D2; padding: 15px 20px; margin: 20px 0; border-radius: 0 12px 12px 0;">
  <p style="font-size: 12px; color: #1565C0; margin: 0 0 8px 0; font-weight: bold;">💬 한글 요약 / Korean Summary</p>
  <p style="font-size: 14px; color: #333; margin: 0; line-height: 1.8;">{summary_ko[: 400]}</p>
</div>
'''
            
            # 메인 이미지 (클릭시 외부링크)
            img_data = self._get_image(image_idx, title)
            img_html = f'''
<figure style="margin: 20px 0;">
  {self._build_image_with_link(img_data, title, "full")}
  <figcaption style="text-align: center; font-size: 12px; color: #888; margin-top: 8px;">
    {title[: 60]} - Click to shop related products
  </figcaption>
</figure>
'''
            image_idx += 1
            
            # 출처
            source_url = art.get("url", "")
            source_domain = art.get("domain", "")
            source_html = ""
            if source_url: 
                source_html = f'''
<p style="font-size: 12px; color: #999; margin-top: 15px; padding-top: 10px; border-top: 1px solid #eee;">
  📎 Source: <a href="{source_url}" target="_blank" rel="noopener noreferrer" style="color: #1976D2;">{source_domain}</a>
</p>
'''
            
            anchor_id = f"section-{i+1}"
            sections.append(f'''
<section id="{anchor_id}" class="article-section" style="margin-bottom: 50px; padding-bottom: 30px; border-bottom: 1px solid #e0e0e0;">
  <h2 style="font-size: 20px; color: #222; border-left: 5px solid #1976D2; padding-left: 15px; margin-bottom: 20px; line-height: 1.4;">{title}</h2>
  
  {img_html}
  
  <!-- English Original -->
  <div class="english-content" style="margin:  20px 0;">
    {para_html_en}
  </div>
  
  <!-- Korean Summary -->
  {korean_note}
  
  {source_html}
</section>
''')
            
            # 매 2개 섹션마다 제품 배너 추가 (빈 공간 채움)
            if (i + 1) % 2 == 0 and i < len(self.articles) - 1:
                keyword = art.get("title", self.topic).split()[0] if art.get("title") else self.topic
                sections.append(self._build_product_banner(keyword, banner_idx))
                banner_idx += 1
        
        return "\n".join(sections)
    
    def _build_image_gallery(self) -> str:
        """추가 이미지 갤러리 (6개 이상 보장)"""
        if len(self.all_images) < 4:
            return ""
        
        gallery_images = []
        start_idx = min(6, len(self.all_images))
        
        for i in range(start_idx, min(start_idx + 6, len(self.all_images))):
            img = self.all_images[i]
            keyword = img.get("title", self.topic)[: 30]
            product_link = self._get_product_link(keyword)
            
            gallery_images.append(f'''
<a href="{product_link}" target="_blank" rel="noopener noreferrer nofollow" style="flex:  1; min-width: 150px; max-width: 200px;">
  <img src="{img['url']}" alt="{keyword}" 
       style="width: 100%; height: 150px; object-fit: cover; border-radius: 8px; transition: transform 0.2s;"
       onmouseover="this.style.transform='scale(1.05)'" onmouseout="this.style.transform='scale(1)'">
</a>
''')
        
        if not gallery_images:
            return ""
        
        return f'''
<section class="image-gallery" style="margin: 40px 0;">
  <h3 style="font-size: 18px; margin-bottom: 15px;">📷 More Images / 더 많은 이미지</h3>
  <p style="font-size: 13px; color: #666; margin-bottom: 15px;">Click images to shop related products / 이미지 클릭시 관련 제품 쇼핑</p>
  <div style="display: flex; flex-wrap: wrap; gap: 10px; justify-content: center;">
    {"".join(gallery_images)}
  </div>
</section>
'''
    
    def _build_product_section(self) -> str:
        items = self.products[:6] if self.products else []
        if not items:
            # 제품이 없으면 주제 기반 추천 링크 생성
            return self._build_topic_recommendations()
        
        cards = []
        for prod in items:
            title = (prod.get("title") or "Recommended")[:  50]
            title_ko = safe_translate(title)[:40]
            price = prod.get("price") or "Check Price"
            image = prod.get("image") or f"https://via.placeholder.com/150x150/f0f0f0/999999?text=Product"
            buy_link = prod.get("buy_link") or prod.get("url") or self._get_product_link(title)
            
            domain = prod.get("domain", "")
            if "coupang" in domain:
                btn_text = "🛒 Coupang"
                btn_color = "#E4002B"
            elif "amazon" in domain:
                btn_text = "🛒 Amazon"
                btn_color = "#FF9900"
            else:
                btn_text = "🛒 Shop"
                btn_color = "#1976D2"
            
            cards.append(f'''
<div class="product-card" style="border: 1px solid #e0e0e0; border-radius: 12px; padding: 15px; flex: 1; min-width: 250px; max-width: 350px; background: white;">
  <a href="{buy_link}" target="_blank" rel="noopener noreferrer nofollow">
    <img src="{image}" alt="{title}" style="width: 100%; height:  180px; object-fit: cover; border-radius: 8px;">
  </a>
  <h4 style="margin: 12px 0 5px 0; font-size:  14px; color: #222;">{title}</h4>
  <p style="margin: 0 0 8px 0; font-size:  12px; color: #666;">{title_ko}</p>
  <p style="color: #E53935; font-weight: bold; font-size: 18px; margin: 5px 0;">{price}</p>
  <a href="{buy_link}" target="_blank" rel="noopener noreferrer nofollow"
     style="display: block; text-align: center; background: {btn_color}; color: white; padding: 10px; border-radius: 6px; text-decoration: none; font-size: 13px; font-weight: bold; margin-top: 10px;">
    {btn_text}
  </a>
</div>
''')
        
        return f'''
<section class="products-section" style="margin: 50px 0; padding: 25px; background: linear-gradient(135deg, #fff8e1 0%, #ffecb3 100%); border-radius: 16px;">
  <h2 style="font-size: 22px; text-align: center; margin-bottom: 10px;">🛍️ Recommended Products / 추천 제품</h2>
  <p style="text-align: center; color: #666; margin-bottom: 20px; font-size: 13px;">※ Affiliate links included / 제휴 링크 포함</p>
  <div style="display: flex; flex-wrap: wrap; gap: 15px; justify-content: center;">
    {"".join(cards)}
  </div>
</section>
'''
    
    def _build_topic_recommendations(self) -> str:
        """주제 기반 추천 링크 (제품이 없을 때)"""
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = safe_translate(topic_name)
        
        keywords = [
            f"{topic_name} books",
            f"{topic_name} courses",
            f"{topic_name} tools",
            f"Best {topic_name} products",
        ]
        
        links = []
        for kw in keywords:
            link = self._get_product_link(kw)
            kw_ko = safe_translate(kw)[:30]
            links.append(f'''
<a href="{link}" target="_blank" rel="noopener noreferrer nofollow"
   style="display: inline-block; background: #1976D2; color: white; padding: 12px 20px; border-radius: 8px; text-decoration: none; font-size: 13px; margin: 5px;">
  🛒 {kw[: 25]}
</a>
''')
        
        return f'''
<section class="recommendations" style="margin: 50px 0; padding: 25px; background: #e3f2fd; border-radius:  16px; text-align: center;">
  <h2 style="font-size: 20px; margin-bottom: 10px;">🛍️ Shop {topic_name} / {topic_ko} 쇼핑</h2>
  <p style="color: #666; margin-bottom: 20px; font-size: 13px;">Explore related products / 관련 제품 탐색하기</p>
  <div style="display: flex; flex-wrap: wrap; justify-content: center; gap: 10px;">
    {"".join(links)}
  </div>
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
        query = queries.get(self.topic.lower().replace(" ", "-"), self.topic.replace(" ", "+"))
        
        return f'''
<section class="map-section" style="margin: 40px 0;">
  <h2 style="font-size: 20px; margin-bottom: 15px;">📍 Related Places / 관련 장소</h2>
  <div style="border-radius: 12px; overflow:  hidden; box-shadow: 0 4px 15px rgba(0,0,0,0.1);">
    <iframe width="100%" height="350" style="border: 0;" loading="lazy" allowfullscreen
      src="https://www.google.com/maps/embed/v1/search?key={self.maps_api_key}&q={query}&zoom=12">
    </iframe>
  </div>
</section>
'''
    
    def _build_conclusion_section(self) -> str:
        """결론 섹션 (영/한)"""
        self._generate_conclusion()
        
        topic_name = self.topic.replace("-", " ").title()
        article_count = len(self.articles)
        image_count = len(self.all_images)
        
        stats_en = f"Today's digest: {article_count} articles, {image_count}+ images on {topic_name}."
        stats_ko = f"오늘의 요약: {topic_name} 관련 {article_count}개 기사, {image_count}개 이상의 이미지."
        
        return f'''
<section class="conclusion-section" style="margin: 50px 0;">
  <!-- English Conclusion -->
  <div style="background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%); color: white; padding: 30px; border-radius: 16px; margin-bottom: 20px;">
    <h2 style="font-size: 22px; margin-bottom: 12px;">📌 Conclusion</h2>
    <p style="font-size: 13px; line-height: 1.6; margin-bottom: 12px; opacity: 0.8;">{stats_en}</p>
    <p style="font-size: 15px; line-height: 1.9; margin:  0;">{self._conclusion_en}</p>
  </div>
  
  <!-- Korean Conclusion -->
  <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 30px; border-radius: 16px; box-shadow: 0 8px 30px rgba(102, 126, 234, 0.3);">
    <h2 style="font-size: 22px; margin-bottom: 12px;">📝 결론 및 요약</h2>
    <p style="font-size: 13px; line-height: 1.6; margin-bottom: 12px; opacity: 0.8;">{stats_ko}</p>
    <p style="font-size: 15px; line-height: 1.9; margin: 0;">{self._conclusion_ko}</p>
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
            domain = art.get("domain", "")
            if url and url not in seen:
                sources.append(f'<li style="margin-bottom: 6px;"><a href="{url}" target="_blank" rel="noopener" style="color: #1976D2; text-decoration: none;">{title}</a> <span style="color: #999; font-size: 12px;">({domain})</span></li>')
                seen.add(url)
        
        if not sources:
            return ""
        
        return f'''
<section class="sources-section" style="margin: 40px 0; padding: 20px; background: #f5f5f5; border-radius: 12px;">
  <h3 style="margin-top: 0; margin-bottom: 12px; color: #333; font-size: 16px;">📚 References / 참고 자료</h3>
  <ul style="margin: 0; padding-left: 20px; line-height: 1.7; font-size: 14px;">
    {"".join(sources)}
  </ul>
</section>
'''
    
    def _get_search_link(self, title: str) -> str:
        return self._get_product_link(title)
    
    def build(self) -> Tuple[str, str]: 
        today = datetime.now().strftime("%Y-%m-%d")
        topic_name = self.topic.replace("-", " ").title()
        
        # 결론 먼저 생성
        self._generate_conclusion()
        
        # 결론에서 함축적 제목 생성
        title_en, title_ko = self._generate_condensed_title()
        
        # 최종 제목
        final_title = f"{title_en} / {title_ko} | {topic_name} ({today})"
        
        parts = [
            self._build_hero_section(),
            self._build_intro(),
            self._build_toc(),
            self._build_adsense(),
            self._build_article_sections(),
            self._build_image_gallery(),
            self._build_map_section(),
            self._build_adsense(),
            self._build_product_section(),
            self._build_adsense(),
            self._build_conclusion_section(),
            self._build_sources(),
        ]
        
        parts.append(f'''
<footer style="text-align: center; padding: 25px; color: #999; font-size: 12px; border-top: 1px solid #eee; margin-top: 40px;">
  <p style="margin: 5px 0;">Automatically generated by AI / AI 자동 생성 콘텐츠</p>
  <p style="margin:  5px 0;">© {datetime.now().year} Auto Post Daily</p>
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
    img {{ max-width: 100%; height: auto; }}
    @media (max-width: 768px) {{
      .product-card {{ min-width: 100% !important; }}
    }}
  </style>
</head>
<body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif; max-width: 820px; margin: 0 auto; padding: 20px; color: #333; background: #fff;">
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
        builder.set_ai_images(ai_images)
    return builder.build()
