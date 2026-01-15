# -*- coding: utf-8 -*-
"""
풍성한 포스트 빌더 - 빈 콘텐츠 처리 + 쿠팡 한글검색 + 이미지 수정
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


def get_korean_keyword_for_topic(topic: str) -> str:
    """주제에 해당하는 한글 키워드"""
    try:
        from config.topics import get_korean_keyword
        return get_korean_keyword(topic)
    except:
        keywords = {
            "k-beauty": "한국 화장품 스킨케어",
            "fashion": "패션 의류",
            "book": "베스트셀러 도서",
            "music": "음악 앨범",
            "movie": "영화 굿즈",
            "blockchain": "비트코인 투자",
            "economy": "재테크 투자",
            "it-tech": "IT 가젯",
            "coffee": "원두 커피",
            "photo": "카메라 장비",
            "travel": "여행 용품",
            "living": "인테리어 홈데코",
            "health": "건강 영양제",
            "self-improvement": "자기계발 도서",
        }
        return keywords.get(topic.lower().replace(" ", "-"), "추천 상품")


class PostBuilder:
    def __init__(self, topic: str, articles: List[Dict], products: List[Dict]):
        self.topic = topic
        self.articles = articles or []
        self.products = products or []
        self.ai_images = []
        self.all_images = []
        
        self.adsense_client = os.getenv("ADSENSE_CLIENT", "")
        self.adsense_slot = os.getenv("ADSENSE_SLOT", "")
        self.maps_api_key = os.getenv("GOOGLE_MAPS_API_KEY", "")
        self.region = os.getenv("REGION", "kr").lower()
        
        self._conclusion_en = ""
        self._conclusion_ko = ""
        
        self._collect_all_images()
    
    def _collect_all_images(self):
        """모든 크롤링 이미지 수집"""
        seen = set()
        for art in self.articles:
            if art.get("og_image"):
                img = art["og_image"]
                if img not in seen and img.startswith("http"):
                    self.all_images.append({"url": img, "title": art.get("title", "")})
                    seen.add(img)
            for img in art.get("images", []):
                if img not in seen and img.startswith("http"):
                    self.all_images.append({"url": img, "title": art.get("title", "")})
                    seen.add(img)
    
    def set_ai_images(self, images: List[str]):
        self.ai_images = [img for img in (images or []) if img and img.startswith("http")]
    
    def _get_image_url(self, index: int) -> str:
        """이미지 URL 가져오기"""
        # 크롤링 이미지 먼저
        if index < len(self.all_images):
            return self.all_images[index]["url"]
        
        # AI 이미지
        ai_idx = index - len(self.all_images)
        if ai_idx < len(self.ai_images):
            return self.ai_images[ai_idx]
        
        # 플레이스홀더
        color = hashlib.md5(f"{self.topic}{index}".encode()).hexdigest()[:6]
        return f"https://via.placeholder.com/800x450/{color}/FFFFFF?text={quote_plus(self.topic.replace('-', ' ').title())}"
    
    def _get_product_link(self, keyword_en: str, keyword_ko: str = "") -> str:
        """제품 검색 링크 (쿠팡은 한글)"""
        if self.region == "kr":
            # 쿠팡은 한글로 검색
            search_term = keyword_ko if keyword_ko else get_korean_keyword_for_topic(self.topic)
            q = quote_plus(search_term)
            return f"https://www.coupang.com/np/search?q={q}"
        else:
            q = quote_plus(keyword_en)
            return f"https://www.amazon.com/s?k={q}"
    
    def _split_sentences(self, text: str) -> List[str]:
        if not text:
            return []
        result = []
        current = ""
        for char in text: 
            current += char
            if char in ". !?" and len(current) > 30:
                result.append(current.strip())
                current = ""
        if current.strip():
            result.append(current.strip())
        return result
    
    def _clean_text(self, text: str) -> str:
        if not text:
            return ""
        text = text.replace("\n", " ").replace("\r", " ")
        text = " ".join(text.split())
        return text.strip()
    
    def _generate_fallback_content(self) -> List[Dict]:
        """크롤링 실패시 폴백 콘텐츠 생성"""
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = get_korean_keyword_for_topic(self.topic)
        
        fallback_sections = [
            {
                "title": f"Introduction to {topic_name}",
                "text": f"{topic_name} is an important area that many people are interested in today. Understanding the fundamentals and staying updated with the latest trends can help you make better decisions and improve your life. In this article, we explore key aspects of {topic_name} that you should know about.",
                "text_ko": f"{topic_ko}는 오늘날 많은 사람들이 관심을 가지고 있는 중요한 분야입니다. 기본 사항을 이해하고 최신 트렌드를 파악하면 더 나은 결정을 내리고 삶을 개선하는 데 도움이 됩니다.",
            },
            {
                "title": f"Key Trends in {topic_name}",
                "text": f"The {topic_name} landscape is constantly evolving. New developments, technologies, and methodologies are emerging regularly. Staying informed about these changes is crucial for anyone looking to stay ahead. We recommend following reputable sources and continuously learning about new advancements in this field.",
                "text_ko": f"{topic_ko} 분야는 끊임없이 발전하고 있습니다. 새로운 개발, 기술, 방법론이 지속적으로 등장하고 있습니다. 앞서 나가려면 이러한 변화에 대해 계속 학습하는 것이 중요합니다.",
            },
            {
                "title": f"Tips for Success in {topic_name}",
                "text": f"Whether you're just starting out or looking to deepen your knowledge, here are some essential tips for success in {topic_name}. First, set clear goals and track your progress. Second, learn from experts and mentors in the field. Third, practice consistently and apply what you learn. Finally, stay curious and keep exploring new ideas.",
                "text_ko": f"시작 단계이든 지식을 심화하려는 단계이든, {topic_ko} 분야에서 성공하기 위한 필수 팁을 소개합니다. 명확한 목표를 설정하고, 전문가에게 배우고, 꾸준히 실천하며, 호기심을 유지하세요.",
            },
            {
                "title": f"Resources and Recommendations",
                "text": f"Looking for the best resources to learn more about {topic_name}? We've compiled a list of recommended books, courses, tools, and communities that can help you on your journey. Check out online platforms, join relevant communities, and invest in quality educational materials to accelerate your learning.",
                "text_ko": f"{topic_ko}에 대해 더 배우고 싶다면 추천 도서, 강좌, 도구, 커뮤니티를 확인해보세요. 온라인 플랫폼을 활용하고, 관련 커뮤니티에 참여하여 학습을 가속화하세요.",
            },
        ]
        
        return fallback_sections
    
    def _generate_conclusion(self):
        """결론 생성"""
        if self._conclusion_en:
            return
        
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = get_korean_keyword_for_topic(self.topic)
        
        if self.articles:
            # 크롤링 데이터가 있으면 그것 기반
            insights = []
            for art in self.articles[: 5]: 
                desc = self._clean_text(art.get("description", ""))
                if len(desc) > 50:
                    sents = self._split_sentences(desc)
                    if sents:
                        insights.append(sents[0][:150])
            
            if insights: 
                self._conclusion_en = " ".join(insights[: 3])[:500]
            else:
                self._conclusion_en = f"Today we explored the latest trends and insights in {topic_name}. Stay curious and keep learning to stay ahead in this ever-evolving field."
        else:
            # 크롤링 데이터가 없으면 일반적인 결론
            self._conclusion_en = f"Today we explored key aspects of {topic_name}.  Whether you're a beginner or looking to deepen your expertise, continuous learning and practice are essential. We hope this guide helps you on your journey.  Stay informed, stay motivated, and keep growing!"
        
        self._conclusion_ko = safe_translate(self._conclusion_en)
        if self._conclusion_ko == self._conclusion_en or len(self._conclusion_ko) < 30:
            self._conclusion_ko = f"오늘 {topic_ko} 분야의 주요 내용을 살펴보았습니다. 초보자든 전문가든 지속적인 학습과 실천이 중요합니다. 이 가이드가 여러분의 여정에 도움이 되길 바랍니다. 계속 배우고 성장하세요!"
    
    def _generate_condensed_title(self) -> Tuple[str, str]:
        """함축적 제목 생성"""
        self._generate_conclusion()
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = get_korean_keyword_for_topic(self.topic)
        
        if self.articles and self.articles[0].get("title"):
            first_title = self.articles[0]["title"]
            words = first_title.split()[:7]
            title_en = " ".join(words).rstrip(".,;:-")[: 50]
        else:
            title_en = f"Essential Guide to {topic_name}"
        
        title_ko = safe_translate(title_en)
        if title_ko == title_en or len(title_ko) < 5:
            title_ko = f"{topic_ko} 완벽 가이드"
        
        return title_en, title_ko
    
    def _build_hero_section(self) -> str:
        img_url = self._get_image_url(0)
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = get_korean_keyword_for_topic(self.topic)
        today_str = datetime.now().strftime("%B %d, %Y")
        product_link = self._get_product_link(topic_name, topic_ko)
        
        return f'''
<div class="hero-section" style="position: relative; margin-bottom: 30px;">
  <a href="{product_link}" target="_blank" rel="noopener noreferrer nofollow">
    <img src="{img_url}" alt="{topic_name}" 
         style="width: 100%; height: 400px; object-fit: cover; border-radius: 16px; box-shadow: 0 4px 20px rgba(0,0,0,0.15); cursor: pointer; display: block;">
  </a>
  <div style="position: absolute; bottom: 20px; left: 20px; background: rgba(0,0,0,0.8); color: white; padding: 15px 25px; border-radius: 10px;">
    <h1 style="margin: 0; font-size: 24px;">{topic_name}</h1>
    <p style="margin:  5px 0 0 0; font-size:  14px; opacity: 0.9;">{today_str}</p>
  </div>
</div>
'''
    
    def _build_intro(self) -> str:
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = get_korean_keyword_for_topic(self.topic)
        article_count = len(self.articles) if self.articles else 4
        
        if self.articles:
            intro_en = f"Welcome to today's {topic_name} digest! We've gathered {article_count} articles covering the latest trends and insights. Each section includes the original English content followed by a Korean summary. Click on images to shop related products."
            intro_ko = f"오늘의 {topic_ko} 다이제스트에 오신 것을 환영합니다! {article_count}개의 최신 트렌드와 인사이트를 정리했습니다. 각 섹션은 영어 원문과 한글 요약을 포함합니다. 이미지를 클릭하면 관련 제품을 쇼핑할 수 있습니다."
        else:
            intro_en = f"Welcome to your comprehensive guide to {topic_name}! In this article, we cover essential concepts, latest trends, and practical tips to help you succeed. Each section includes both English content and Korean summaries for your convenience."
            intro_ko = f"{topic_ko} 완벽 가이드에 오신 것을 환영합니다! 이 글에서는 필수 개념, 최신 트렌드, 실용적인 팁을 다룹니다. 각 섹션은 영어 원문과 한글 요약을 모두 포함합니다."
        
        # 하이라이트
        if self.articles:
            highlights = [f"• {art.get('title', '')[: 70]}" for art in self.articles[: 5] if art.get('title')]
            highlights_html = "<br>".join(highlights) if highlights else f"• Latest {topic_name} insights and trends"
        else:
            highlights_html = f"• Introduction to {topic_name}<br>• Key Trends and Updates<br>• Tips for Success<br>• Recommended Resources"
        
        return f'''
<div class="intro-section" style="background: linear-gradient(135deg, #f8f9fa 0%, #e9ecef 100%); padding: 25px; border-radius: 16px; margin-bottom: 30px;">
  <h2 style="margin-top: 0; color: #333; font-size: 20px;">📌 {topic_name} Daily Digest / {topic_ko}</h2>
  
  <div style="background: white; padding: 15px; border-radius: 10px; margin-bottom: 15px;">
    <p style="font-size: 15px; line-height: 1.8; color: #333; margin:  0;">{intro_en}</p>
  </div>
  
  <div style="background: #e3f2fd; padding: 12px 15px; border-radius: 8px; border-left: 4px solid #2196F3; margin-bottom: 15px;">
    <p style="font-size: 14px; line-height: 1.7; color: #333; margin: 0;">💬 {intro_ko}</p>
  </div>
  
  <div style="background: white; padding: 15px; border-radius: 10px;">
    <p style="font-size: 13px; color: #666; margin: 0 0 10px 0; font-weight: bold;">📰 In This Article: </p>
    <div style="font-size: 14px; line-height: 1.9; color: #555;">{highlights_html}</div>
  </div>
</div>
'''
    
    def _build_adsense(self) -> str:
        if not (self.adsense_client and self.adsense_slot):
            return ""
        return f'''
<div style="margin:  25px 0; text-align: center; min-height: 90px;">
<ins class="adsbygoogle" style="display:block" data-ad-client="{self.adsense_client}" data-ad-slot="{self.adsense_slot}" data-ad-format="auto" data-full-width-responsive="true"></ins>
<script>(adsbygoogle = window.adsbygoogle || []).push({{}});</script>
</div>
'''
    
    def _build_article_sections(self) -> str:
        """본문 섹션 - 크롤링 데이터 또는 폴백 사용"""
        sections = []
        topic_ko = get_korean_keyword_for_topic(self.topic)
        
        # 크롤링 데이터가 있으면 사용, 없으면 폴백
        if self.articles:
            content_source = self.articles
            use_fallback = False
        else:
            content_source = self._generate_fallback_content()
            use_fallback = True
        
        for i, item in enumerate(content_source[: 8]):
            if use_fallback:
                title = item["title"]
                content_en = item["text"]
                content_ko = item["text_ko"]
            else:
                title = item.get("title", f"Section {i+1}")
                content_en = self._clean_text(item.get("text", "") or item.get("description", ""))
                if len(content_en) < 100:
                    continue
                content_ko = safe_translate(content_en[: 500])
                if content_ko == content_en[: 500] or len(content_ko) < 30:
                    content_ko = f"이 섹션에서는 {topic_ko} 관련 중요한 정보를 다룹니다. 영어 원문을 참고하세요."
            
            # 영어 문단
            sentences = self._split_sentences(content_en[: 1500])
            paragraphs = []
            current = []
            for sent in sentences:
                current.append(sent)
                if len(" ".join(current)) > 200:
                    paragraphs.append(" ".join(current))
                    current = []
            if current:
                paragraphs.append(" ".join(current))
            
            para_html = ""
            for p in paragraphs[: 4]:
                if len(p) > 40:
                    para_html += f'<p style="font-size: 15px; line-height: 1.9; color: #333; margin-bottom: 15px; text-align: justify;">{p}</p>'
            
            # 이미지
            img_url = self._get_image_url(i + 1)
            product_link = self._get_product_link(title, topic_ko)
            
            img_html = f'''
<figure style="margin: 20px 0;">
  <a href="{product_link}" target="_blank" rel="noopener noreferrer nofollow">
    <img src="{img_url}" alt="{title}" 
         style="width: 100%; height: 300px; object-fit: cover; border-radius: 12px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); cursor: pointer; display: block;">
  </a>
  <figcaption style="text-align: center; font-size: 12px; color: #888; margin-top: 8px;">
    Click to shop related products / 클릭하여 관련 제품 쇼핑
  </figcaption>
</figure>
'''
            
            # 한글 요약
            korean_note = f'''
<div style="background: linear-gradient(135deg, #e3f2fd 0%, #bbdefb 100%); border-left: 4px solid #1976D2; padding: 15px 20px; margin: 20px 0; border-radius: 0 12px 12px 0;">
  <p style="font-size: 12px; color: #1565C0; margin: 0 0 8px 0; font-weight: bold;">💬 한글 요약 / Korean Summary</p>
  <p style="font-size: 14px; color: #333; margin: 0; line-height: 1.8;">{content_ko[: 400]}</p>
</div>
'''
            
            # 출처 (크롤링 데이터인 경우만)
            source_html = ""
            if not use_fallback and item.get("url"):
                source_html = f'''
<p style="font-size: 12px; color: #999; margin-top: 15px; padding-top: 10px; border-top: 1px solid #eee;">
  📎 Source: <a href="{item['url']}" target="_blank" rel="noopener" style="color: #1976D2;">{item.get('domain', 'Source')}</a>
</p>
'''
            
            sections.append(f'''
<section id="section-{i+1}" style="margin-bottom: 50px; padding-bottom: 30px; border-bottom: 1px solid #e0e0e0;">
  <h2 style="font-size: 20px; color: #222; border-left: 5px solid #1976D2; padding-left:  15px; margin-bottom: 20px;">{title}</h2>
  {img_html}
  <div style="margin:  20px 0;">{para_html}</div>
  {korean_note}
  {source_html}
</section>
''')
            
            # 제품 배너 (2개마다)
            if (i + 1) % 2 == 0 and i < len(content_source) - 1:
                sections.append(self._build_product_banner(i))
        
        return "\n".join(sections)
    
    def _build_product_banner(self, index: int) -> str:
        """제품 배너"""
        topic_ko = get_korean_keyword_for_topic(self.topic)
        topic_en = self.topic.replace("-", " ").title()
        product_link = self._get_product_link(topic_en, topic_ko)
        img_url = self._get_image_url(index + 10)
        
        btn_text = "🛒 쇼핑하기" if self.region == "kr" else "🛒 Shop Now"
        btn_color = "#E4002B" if self.region == "kr" else "#FF9900"
        store_name = "쿠팡" if self.region == "kr" else "Amazon"
        
        return f'''
<div style="background: linear-gradient(135deg, #fff8e1 0%, #ffecb3 100%); border-radius: 12px; padding: 20px; margin: 30px 0; display: flex; align-items: center; gap: 20px; flex-wrap: wrap;">
  <a href="{product_link}" target="_blank" rel="noopener noreferrer nofollow" style="flex-shrink: 0;">
    <img src="{img_url}" alt="{topic_ko}" style="width: 120px; height: 120px; object-fit: cover; border-radius: 10px; display: block;">
  </a>
  <div style="flex:  1; min-width: 200px;">
    <p style="margin: 0 0 5px 0; font-size:  13px; color: #666;">🛍️ Related Products / 관련 제품</p>
    <p style="margin: 0 0 5px 0; font-size: 16px; font-weight: bold; color: #333;">{topic_en}</p>
    <p style="margin: 0 0 12px 0; font-size:  14px; color: #666;">{topic_ko}</p>
    <a href="{product_link}" target="_blank" rel="noopener noreferrer nofollow"
       style="display: inline-block; background: {btn_color}; color: white; padding: 10px 20px; border-radius: 8px; text-decoration: none; font-size: 14px; font-weight: bold;">
      {btn_text} on {store_name}
    </a>
  </div>
</div>
'''
    
    def _build_product_section(self) -> str:
        """제품 추천 섹션"""
        topic_en = self.topic.replace("-", " ").title()
        topic_ko = get_korean_keyword_for_topic(self.topic)
        
        keywords = [
            (f"{topic_en} books", f"{topic_ko} 도서"),
            (f"{topic_en} courses", f"{topic_ko} 강좌"),
            (f"{topic_en} tools", f"{topic_ko} 도구"),
            (f"Best {topic_en}", f"베스트 {topic_ko}"),
        ]
        
        cards = []
        for i, (kw_en, kw_ko) in enumerate(keywords):
            link = self._get_product_link(kw_en, kw_ko)
            img_url = self._get_image_url(i + 20)
            btn_color = "#E4002B" if self.region == "kr" else "#FF9900"
            store = "쿠팡" if self.region == "kr" else "Amazon"
            
            cards.append(f'''
<div style="border: 1px solid #e0e0e0; border-radius: 12px; padding: 15px; flex: 1; min-width:  200px; max-width: 250px; background: white; text-align: center;">
  <a href="{link}" target="_blank" rel="noopener noreferrer nofollow">
    <img src="{img_url}" alt="{kw_ko}" style="width: 100%; height: 150px; object-fit: cover; border-radius: 8px; display:  block; margin-bottom: 10px;">
  </a>
  <p style="margin: 0 0 5px 0; font-size:  14px; font-weight: bold; color: #333;">{kw_en}</p>
  <p style="margin: 0 0 10px 0; font-size:  13px; color: #666;">{kw_ko}</p>
  <a href="{link}" target="_blank" rel="noopener noreferrer nofollow"
     style="display: inline-block; background: {btn_color}; color: white; padding: 8px 16px; border-radius:  6px; text-decoration:  none; font-size: 13px; font-weight: bold;">
    🛒 {store}
  </a>
</div>
''')
        
        return f'''
<section style="margin:  50px 0; padding:  25px; background: linear-gradient(135deg, #e8f5e9 0%, #c8e6c9 100%); border-radius: 16px;">
  <h2 style="font-size: 20px; text-align: center; margin-bottom: 10px;">🛍️ Recommended Products / 추천 제품</h2>
  <p style="text-align: center; color: #666; margin-bottom: 20px; font-size: 13px;">Click to explore / 클릭하여 탐색하기</p>
  <div style="display: flex; flex-wrap: wrap; gap: 15px; justify-content: center;">
    {"".join(cards)}
  </div>
</section>
'''
    
    def _build_conclusion_section(self) -> str:
        """결론 섹션"""
        self._generate_conclusion()
        
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = get_korean_keyword_for_topic(self.topic)
        article_count = len(self.articles) if self.articles else 4
        
        stats_en = f"Today's guide covered {article_count} sections on {topic_name}."
        stats_ko = f"오늘의 가이드는 {topic_ko} 관련 {article_count}개 섹션을 다뤘습니다."
        
        return f'''
<section style="margin: 50px 0;">
  <div style="background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%); color: white; padding: 30px; border-radius: 16px; margin-bottom: 20px;">
    <h2 style="font-size: 22px; margin-bottom: 12px;">📌 Conclusion</h2>
    <p style="font-size: 13px; margin-bottom: 12px; opacity: 0.8;">{stats_en}</p>
    <p style="font-size: 15px; line-height: 1.9; margin:  0;">{self._conclusion_en}</p>
  </div>
  
  <div style="background:  linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 30px; border-radius: 16px;">
    <h2 style="font-size: 22px; margin-bottom: 12px;">📝 결론 및 요약</h2>
    <p style="font-size: 13px; margin-bottom: 12px; opacity: 0.8;">{stats_ko}</p>
    <p style="font-size: 15px; line-height: 1.9; margin: 0;">{self._conclusion_ko}</p>
  </div>
</section>
'''
    
    def _build_sources(self) -> str:
        if not self.articles:
            return ""
        
        sources = []
        seen = set()
        for art in self.articles[: 10]: 
            url = art.get("url")
            title = (art.get("title") or "")[: 60]
            domain = art.get("domain", "")
            if url and url not in seen:
                sources.append(f'<li style="margin-bottom: 6px;"><a href="{url}" target="_blank" rel="noopener" style="color: #1976D2;">{title}</a> <span style="color: #999; font-size: 12px;">({domain})</span></li>')
                seen.add(url)
        
        if not sources:
            return ""
        
        return f'''
<section style="margin: 40px 0; padding: 20px; background: #f5f5f5; border-radius: 12px;">
  <h3 style="margin-top: 0; font-size:  16px;">📚 References / 참고 자료</h3>
  <ul style="margin: 0; padding-left: 20px; line-height: 1.7; font-size: 14px;">{"".join(sources)}</ul>
</section>
'''
    
    def build(self) -> Tuple[str, str]:
        today = datetime.now().strftime("%Y-%m-%d")
        topic_name = self.topic.replace("-", " ").title()
        
        self._generate_conclusion()
        title_en, title_ko = self._generate_condensed_title()
        final_title = f"{title_en} / {title_ko} | {topic_name} ({today})"
        
        parts = [
            self._build_hero_section(),
            self._build_intro(),
            self._build_adsense(),
            self._build_article_sections(),
            self._build_adsense(),
            self._build_product_section(),
            self._build_adsense(),
            self._build_conclusion_section(),
            self._build_sources(),
        ]
        
        parts.append(f'''
<footer style="text-align: center; padding: 25px; color: #999; font-size: 12px; border-top: 1px solid #eee; margin-top: 40px;">
  <p style="margin: 5px 0;">AI Generated Content / AI 자동 생성 콘텐츠</p>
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
    img {{ max-width: 100%; height: auto; }}
    @media (max-width: 600px) {{
      div[style*="display: flex"] {{ flex-direction: column ! important; }}
    }}
  </style>
</head>
<body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Arial, sans-serif; max-width: 820px; margin: 0 auto; padding: 20px; color: #333; background: #fff;">
  <article>{"".join(parts)}</article>
</body>
</html>
'''
        
        return final_title, html


def build_rich_post(topic: str, articles: List[Dict], products: List[Dict], ai_images: List[str] = None) -> Tuple[str, str]:
    builder = PostBuilder(topic, articles, products)
    if ai_images:
        builder.set_ai_images(ai_images)
    return builder.build()
