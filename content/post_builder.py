# -*- coding: utf-8 -*-
"""
풍성한 포스트 빌더 - 이미지-내용 매칭 + 쿠팡 주제 고정 + AI 이미지 활용
"""
import os
import logging
import hashlib
from datetime import datetime
from typing import List, Dict, Tuple
from urllib.parse import quote_plus

logger = logging.getLogger("post_builder")


def safe_translate(text: str) -> str:
    if not text or len(text.strip()) < 10:
        return text
    try:
        from services.translator import translate_text
        result = translate_text(text, "ko")
        return result if result and result != text else text
    except:  
        return text


# 주제별 쿠팡 검색어 (번역 오류 방지)
TOPIC_COUPANG_KEYWORDS = {
    "self-improvement": "자기계발",
    "k-beauty": "K뷰티 화장품",
    "fashion":  "패션 의류",
    "book": "베스트셀러 도서",
    "music": "음악 앨범",
    "movie": "영화 굿즈",
    "blockchain": "비트코인 투자",
    "economy": "재테크 경제",
    "it-tech": "IT 가젯 전자기기",
    "coffee": "원두 커피",
    "photo": "카메라 사진",
    "travel": "여행 용품",
    "living": "인테리어 홈데코",
    "health": "건강 영양제",
}


class PostBuilder:
    def __init__(self, topic: str, articles: List[Dict], products: List[Dict]):
        self.topic = topic
        self.articles = articles or []
        self.products = products or []
        self.ai_images = []
        self.featured_image = ""
        
        self.adsense_client = os.getenv("ADSENSE_CLIENT", "")
        self.adsense_slot = os.getenv("ADSENSE_SLOT", "")
        self.maps_api_key = os.getenv("GOOGLE_MAPS_API_KEY", "")
        self.region = os.getenv("REGION", "kr").lower()
        
        self._conclusion_en = ""
        self._conclusion_ko = ""
        self._topic_ko = ""
        
        # 기사별 이미지 매핑
        self._article_images = {}
        self._collect_article_images()
    
    def _get_topic_korean(self) -> str:
        if self._topic_ko:
            return self._topic_ko
        topic_key = self.topic.lower().replace(" ", "-")
        if topic_key in TOPIC_COUPANG_KEYWORDS:
            self._topic_ko = TOPIC_COUPANG_KEYWORDS[topic_key]
        else: 
            topic_name = self.topic.replace("-", " ").title()
            self._topic_ko = safe_translate(topic_name)
        return self._topic_ko
    
    def _collect_article_images(self):
        """각 기사별로 이미지 매핑"""
        for i, art in enumerate(self.articles):
            images = []
            
            # OG 이미지 먼저
            if art.get("og_image") and art["og_image"].startswith("http"):
                images.append(art["og_image"])
                if not self.featured_image:
                    self.featured_image = art["og_image"]
            
            # 기사 내 이미지들
            for img in art.get("images", []):
                if img.startswith("http") and img not in images:
                    images.append(img)
                    if not self.featured_image:
                        self.featured_image = img
            
            self._article_images[i] = {
                "images": images,
                "source_url": art.get("url", ""),
                "domain": art.get("domain", ""),
                "title": art.get("title", "")
            }
    
    def set_ai_images(self, images: List[str]):
        self.ai_images = [img for img in (images or []) if img and img.startswith("http")]
        if not self.featured_image and self.ai_images:
            self.featured_image = self.ai_images[0]
    
    def get_featured_image(self) -> str:
        if self.featured_image:
            return self.featured_image
        if self.ai_images:
            return self.ai_images[0]
        color = hashlib.md5(self.topic.encode()).hexdigest()[:6]
        return f"https://via.placeholder.com/1200x630/{color}/FFFFFF?text={quote_plus(self.topic.replace('-', ' ').title())}"
    
    def _get_article_image(self, article_index: int, image_index: int = 0) -> Dict:
        """해당 기사의 이미지 가져오기"""
        if article_index in self._article_images:
            art_data = self._article_images[article_index]
            images = art_data["images"]
            if image_index < len(images):
                return {
                    "url": images[image_index],
                    "source_url": art_data["source_url"],
                    "domain": art_data["domain"],
                    "title": art_data["title"]
                }
        
        # 해당 기사에 이미지 없으면 AI 이미지 사용
        ai_idx = article_index % len(self.ai_images) if self.ai_images else 0
        if ai_idx < len(self.ai_images):
            return {
                "url": self.ai_images[ai_idx],
                "source_url": "",
                "domain": "AI Generated",
                "title": ""
            }
        
        # 플레이스홀더
        color = hashlib.md5(f"{self.topic}{article_index}".encode()).hexdigest()[:6]
        return {
            "url": f"https://via.placeholder.com/800x450/{color}/FFFFFF? text={quote_plus(self.topic.replace('-', ' ').title())}",
            "source_url": "",
            "domain": "",
            "title": ""
        }
    
    def _get_ai_image(self, index: int) -> str:
        """AI 이미지 가져오기"""
        if index < len(self.ai_images):
            return self.ai_images[index]
        color = hashlib.md5(f"ai{self.topic}{index}".encode()).hexdigest()[:6]
        return f"https://via.placeholder.com/800x450/{color}/FFFFFF?text=AI+Image"
    
    def _get_product_link(self, keyword_en: str, use_amazon: bool = False) -> Tuple[str, str]:
        """제품 링크 - 쿠팡은 주제 고정"""
        if use_amazon:
            q = quote_plus(keyword_en)
            return f"https://www.amazon.com/s?k={q}", "Amazon"
        else:
            # 쿠팡은 주제별 고정 키워드 사용
            topic_key = self.topic.lower().replace(" ", "-")
            keyword_ko = TOPIC_COUPANG_KEYWORDS.get(topic_key, self._get_topic_korean())
            q = quote_plus(keyword_ko)
            return f"https://www.coupang.com/np/search?q={q}", "쿠팡"
    
    def _split_sentences(self, text: str) -> List[str]:
        if not text:
            return []
        result = []
        current = ""
        for char in text:  
            current += char
            if char in ".!?" and len(current) > 25:
                result.append(current.strip())
                current = ""
        if current.strip():
            result.append(current.strip())
        return result
    
    def _clean_text(self, text: str) -> str:
        if not text:
            return ""
        text = text.replace("\n"," ").replace("\r", " ")
        text = " ".join(text.split())
        return text.strip()
    
    def _generate_conclusion(self):
        if self._conclusion_en:
            return
        
        topic_name = self.topic.replace("-", " ").title()
        
        if self.articles:
            insights = []
            for art in self.articles[:  6]:  
                desc = self._clean_text(art.get("description", ""))
                text = self._clean_text(art.get("text", ""))
                content = desc if len(desc) > 80 else text
                if content:
                    sents = self._split_sentences(content)
                    for s in sents[: 2]:
                        if 50 < len(s) < 200:
                            insights.append(s)
                            break
            
            if insights:  
                self._conclusion_en = " ".join(insights[: 4])[:800]
            else:
                titles = [art.get("title", "")[:60] for art in self.articles[: 5] if art.get("title")]
                if titles:
                    self._conclusion_en = f"Key highlights: {', '.join(titles)}."[:600]
        
        if not self._conclusion_en:
            self._conclusion_en = f"Discover the latest {topic_name} trends, insights, and recommendations."
        
        self._conclusion_ko = safe_translate(self._conclusion_en)
        if self._conclusion_ko == self._conclusion_en:
            self._conclusion_ko = f"{self._get_topic_korean()}의 최신 트렌드와 인사이트를 확인해보세요."
    
    def _generate_title_from_conclusion(self) -> Tuple[str, str]:
        self._generate_conclusion()
        
        sents = self._split_sentences(self._conclusion_en)
        if sents and len(sents[0]) > 20:
            words = sents[0].split()
            if len(words) > 12:
                title_en = " ".join(words[: 12]).rstrip(".,;:-")
            else:
                title_en = sents[0].rstrip(".,;:-")[:80]
        elif self.articles and self.articles[0].get("title"):
            title_en = self.articles[0]["title"][: 70]
        else:
            title_en = self.topic.replace("-", " ").title()
        
        title_ko = safe_translate(title_en)
        if title_ko == title_en:
            title_ko = self._get_topic_korean()
        
        return title_en, title_ko
    
    def _build_clickable_image(self, img_url: str, link_url: str, alt_text: str, height: str = "400px", caption: str = "") -> str:
        """클릭 가능한 이미지 생성"""
        if link_url and link_url.startswith("http"):
            return f'''
<figure style="margin: 28px 0;">
  <a href="{link_url}" target="_blank" rel="noopener noreferrer" 
     style="display: block; text-decoration: none; cursor: pointer;"
     onclick="window.open('{link_url}', '_blank'); return true;">
    <img src="{img_url}" alt="{alt_text[: 50]}" 
         style="width: 100%; height: {height}; object-fit: cover; border-radius: 16px; box-shadow: 0 4px 18px rgba(0,0,0,0.12); display: block; cursor: pointer; transition: transform 0.2s;"
         onmouseover="this.style.transform='scale(1.01)'" 
         onmouseout="this.style.transform='scale(1)'">
  </a>
  {f'<figcaption style="text-align: center; font-size: 13px; color: #666; margin-top: 12px;">{caption}</figcaption>' if caption else ''}
</figure>
'''
        else: 
            return f'''
<figure style="margin: 28px 0;">
  <img src="{img_url}" alt="{alt_text[:50]}" 
       style="width:  100%; height: {height}; object-fit: cover; border-radius: 16px; box-shadow: 0 4px 18px rgba(0,0,0,0.12); display: block;">
  {f'<figcaption style="text-align: center; font-size: 13px; color: #666; margin-top:  12px;">{caption}</figcaption>' if caption else ''}
</figure>
'''
    
    def _build_hero_section(self) -> str:
        # 첫 번째 기사의 이미지 사용
        img_data = self._get_article_image(0, 0)
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = self._get_topic_korean()
        
        return f'''
<div class="hero-section" style="position: relative; margin-bottom: 35px;">
  <a href="{img_data['source_url'] if img_data['source_url'] else '#'}" target="_blank" rel="noopener noreferrer"
     style="display: block; cursor: pointer;">
    <img src="{img_data['url']}" alt="{topic_name}" 
         style="width: 100%; height: 500px; object-fit: cover; border-radius: 20px; box-shadow: 0 6px 25px rgba(0,0,0,0.15); display: block; cursor: pointer;">
  </a>
  <div style="position: absolute; bottom: 30px; left: 30px; background: rgba(0,0,0,0.85); color: white; padding: 22px 32px; border-radius: 14px; max-width: 85%;">
    <h1 style="margin: 0; font-size: 30px; line-height: 1.3;">{topic_name}</h1>
    <p style="margin:   10px 0 0 0; font-size: 17px; opacity: 0.9;">{topic_ko}</p>
  </div>
</div>
'''
    
    def _build_intro(self) -> str:
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = self._get_topic_korean()
        article_count = len(self.articles)
        
        domains = list(set(art.get("domain", "") for art in self.articles[: 5] if art.get("domain")))
        
        if article_count > 0 and domains:
            source_text = ", ".join(domains[: 3])
            intro_en = f"Welcome!   Today's {topic_name} digest brings you {article_count} curated articles from {source_text}. We've gathered the latest trends, expert insights, and practical tips just for you. Each section features original English content with full Korean translations.   Click on images to visit the original sources!"
        else:
            intro_en = f"Dive into today's comprehensive {topic_name} coverage. We bring you fresh perspectives, actionable insights, and curated recommendations."
        
        intro_ko = safe_translate(intro_en)
        
        if self.articles:
            highlights = [f"✦ {art.get('title', '')[:70]}" for art in self.articles[: 6] if art.get('title')]
            highlights_html = "<br>".join(highlights) if highlights else f"✦ {topic_name} 최신 업데이트"
        else: 
            highlights_html = f"✦ {topic_name} trends and insights"
        
        return f'''
<div class="intro-section" style="background: linear-gradient(135deg, #f8f9fa 0%, #e9ecef 100%); padding: 32px; border-radius: 20px; margin-bottom: 40px;">
  <h2 style="margin-top: 0; color: #222; font-size: 26px; margin-bottom: 24px;">📌 {topic_name} Daily Digest</h2>
  
  <div style="background: white; padding: 22px; border-radius: 14px; margin-bottom: 20px;">
    <p style="font-size: 16px; line-height: 2.0; color: #333; margin:   0;">{intro_en}</p>
  </div>
  
  <div style="background: linear-gradient(135deg, #e3f2fd 0%, #bbdefb 100%); padding: 20px 24px; border-radius: 12px; border-left: 5px solid #1976D2; margin-bottom: 20px;">
    <p style="font-size: 15px; line-height: 1.9; color: #333; margin:  0;">
      💬 <strong>한국어:  </strong> {intro_ko}
    </p>
  </div>
  
  <div style="background: white; padding:  22px; border-radius:  14px;">
    <p style="font-size: 14px; color: #555; margin: 0 0 14px 0; font-weight: bold;">
      📰 Today's Coverage ({article_count} articles)
    </p>
    <div style="font-size: 15px; line-height: 2.1; color: #444;">{highlights_html}</div>
  </div>
</div>
'''
    
    def _build_toc(self) -> str:
        if len(self.articles) < 3:
            return ""
        
        toc_items = []
        for i, art in enumerate(self.articles[:  12]):
            title = art.get("title", f"Section {i+1}")[:70]
            domain = art.get("domain", "")
            toc_items.append(f'''
<li style="margin-bottom: 12px;">
  <a href="#section-{i+1}" style="color: #1976D2; text-decoration: underline; font-size: 15px;">
    {title}
  </a>
  <span style="color: #888; font-size: 12px; margin-left: 8px;">({domain})</span>
</li>
''')
        
        return f'''
<div style="background: #fafafa; padding: 26px; border-radius: 16px; margin-bottom: 40px; border-left: 6px solid #1976D2;">
  <h3 style="margin-top: 0; font-size: 20px; color: #333;">📋 Table of Contents</h3>
  <ol style="margin:   0; padding-left: 24px; line-height: 1.5;">{"".join(toc_items)}</ol>
</div>
'''
    
    def _build_adsense(self) -> str:
        if not (self.adsense_client and self.adsense_slot):
            return ""
        return f'''
<div style="margin:   35px 0; text-align: center; min-height: 100px;">
<ins class="adsbygoogle" style="display: block" data-ad-client="{self.adsense_client}" data-ad-slot="{self.adsense_slot}" data-ad-format="auto" data-full-width-responsive="true"></ins>
<script>(adsbygoogle = window.adsbygoogle || []).push({{}});</script>
</div>
'''
    
    def _build_article_sections(self) -> str:
        """본문 섹션 - 각 기사별로 해당 이미지 사용"""
        if not self.articles:
            return self._build_no_content_message()
        
        sections = []
        product_link_index = 0
        
        for i, art in enumerate(self.articles[: 12]):
            title = art.get("title", f"Section {i+1}")
            text_en_raw = art.get("text", "") or art.get("description", "")
            text_en = self._clean_text(text_en_raw)
            source_url = art.get("url", "")
            domain = art.get("domain", "Source")
            
            if len(text_en) < 80:
                continue
            
            # 영어 원문 문단
            sentences = self._split_sentences(text_en)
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
            for p in paragraphs[: 10]:
                if len(p) > 30:
                    para_html += f'<p style="font-size: 16px; line-height: 2.1; color: #333; margin-bottom: 20px; text-align: justify;">{p}</p>'
            
            # 한글 전체 번역
            full_text_for_translation = " ".join(paragraphs[: 8])
            text_ko = safe_translate(full_text_for_translation)
            if text_ko == full_text_for_translation:
                text_ko = f"이 섹션에서는 {self._get_topic_korean()} 관련 내용을 다룹니다.  위 영문 원문을 참고해주세요."
            
            ko_sentences = self._split_sentences(text_ko)
            ko_paragraphs = []
            ko_current = []
            for sent in ko_sentences:
                ko_current.append(sent)
                if len(" ".join(ko_current)) > 150:
                    ko_paragraphs.append(" ".join(ko_current))
                    ko_current = []
            if ko_current:
                ko_paragraphs.append(" ".join(ko_current))
            
            ko_para_html = ""
            for p in ko_paragraphs[: 10]:
                if len(p) > 20:
                    ko_para_html += f'<p style="font-size: 15px; line-height: 2.0; color: #333; margin-bottom: 18px;">{p}</p>'
            
            # 해당 기사의 이미지 사용 (매칭된 이미지)
            img_data = self._get_article_image(i, 0)
            img_caption = f"📎 Click to read full article at {domain}" if source_url else f"Source:   {domain}"
            
            main_img_html = self._build_clickable_image(
                img_url=img_data["url"],
                link_url=source_url,
                alt_text=title,
                height="400px",
                caption=img_caption
            )
            
            # 추가 이미지 (해당 기사의 두 번째 이미지 또는 AI 이미지)
            extra_img_html = ""
            if i % 2 == 0:
                # 기사의 두 번째 이미지 시도
                img_data_2 = self._get_article_image(i, 1)
                if img_data_2["url"] != img_data["url"]:  # 다른 이미지면 사용
                    extra_img_html = self._build_clickable_image(
                        img_url=img_data_2["url"],
                        link_url=source_url,
                        alt_text=f"{title} - additional",
                        height="320px",
                        caption="🔗 View more at source"
                    )
                elif self.ai_images:  # AI 이미지 사용
                    ai_img = self._get_ai_image(i % len(self.ai_images))
                    extra_img_html = f'''
<figure style="margin: 24px 0;">
  <img src="{ai_img}" alt="AI Generated - {title[: 30]}" 
       style="width: 100%; height: 320px; object-fit: cover; border-radius: 14px; box-shadow: 0 3px 12px rgba(0,0,0,0.1); display: block;">
  <figcaption style="text-align: center; font-size: 12px; color: #888; margin-top: 10px;">
    🎨 AI Generated Image
  </figcaption>
</figure>
'''
            
            # 한글 번역 박스
            korean_section = f'''
<div style="background: linear-gradient(135deg, #e8f5e9 0%, #c8e6c9 100%); border-left: 6px solid #4CAF50; padding: 24px 28px; margin:  28px 0; border-radius:   0 16px 16px 0;">
  <p style="font-size: 13px; color: #2E7D32; margin:   0 0 16px 0; font-weight:   bold;">💬 한글 번역 / Korean Translation</p>
  {ko_para_html}
</div>
'''
            
            # 출처
            source_html = ""
            if source_url:  
                source_html = f'''
<p style="font-size: 13px; color: #777; margin-top: 24px; padding-top: 18px; border-top: 2px solid #e0e0e0;">
  📎 Original Source: 
  <a href="{source_url}" target="_blank" rel="noopener" 
     style="color: #1976D2; text-decoration:  underline; font-weight: 500;"
     onclick="window.open('{source_url}', '_blank'); return true;">
    {domain}
  </a>
</p>
'''
            
            sections.append(f'''
<section id="section-{i+1}" style="margin-bottom: 60px; padding-bottom: 40px; border-bottom: 3px solid #e8e8e8;">
  <h2 style="font-size: 24px; color: #222; border-left: 6px solid #1976D2; padding-left:   20px; margin-bottom: 28px; line-height: 1.4;">
    {title}
    <span style="font-size: 14px; color: #888; font-weight: normal; margin-left: 12px;">({domain})</span>
  </h2>
  
  {main_img_html}
  
  <!-- English Original -->
  <div style="margin:   28px 0;">
    <p style="font-size: 12px; color: #1976D2; margin:  0 0 16px 0; font-weight: bold; text-transform: uppercase;">📖 Original Article (English)</p>
    {para_html}
  </div>
  
  {extra_img_html}
  
  <!-- Korean Translation -->
  {korean_section}
  
  {source_html}
</section>
''')
            
            # 제품 배너 (매 2섹션마다)
            if (i + 1) % 2 == 0 and i < len(self.articles) - 1:
                use_amazon = (product_link_index % 2 == 1)
                sections.append(self._build_product_banner(i, use_amazon))
                product_link_index += 1
        
        return "\n".join(sections)
    
    def _build_no_content_message(self) -> str:
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = self._get_topic_korean()
        link_coupang, _ = self._get_product_link("", False)
        link_amazon, _ = self._get_product_link(topic_name, True)
        
        return f'''
<section style="text-align: center; padding: 70px 30px; background: linear-gradient(135deg, #f5f5f5 0%, #e8e8e8 100%); border-radius: 20px; margin: 40px 0;">
  <h2 style="color: #555; font-size: 26px;">Content Loading...</h2>
  <p style="color: #777; font-size: 18px; margin:  18px 0;">We're fetching the latest {topic_name} content.  </p>
  <p style="color: #888; font-size: 16px;">{topic_ko} 콘텐츠를 준비 중입니다.</p>
  <div style="margin-top: 30px;">
    <a href="{link_coupang}" target="_blank" rel="noopener noreferrer nofollow"
       style="display: inline-block; background: #E4002B; color: white; padding:   16px 32px; border-radius: 10px; text-decoration: none; margin:   10px; font-size: 16px; font-weight: bold; cursor: pointer;">
      🛒 쿠팡에서 보기
    </a>
    <a href="{link_amazon}" target="_blank" rel="noopener noreferrer nofollow"
       style="display: inline-block; background: #FF9900; color: white; padding:  16px 32px; border-radius: 10px; text-decoration: none; margin: 10px; font-size: 16px; font-weight: bold; cursor: pointer;">
      🛒 Amazon
    </a>
  </div>
</section>
'''
    
    def _build_product_banner(self, article_index: int, use_amazon: bool) -> str:
        """제품 배너 - 해당 섹션의 이미지 + AI 이미지 사용"""
        topic_ko = self._get_topic_korean()
        topic_en = self.topic.replace("-", " ").title()
        
        link, store = self._get_product_link(topic_en, use_amazon)
        
        # 해당 기사의 이미지 또는 AI 이미지 사용
        if article_index < len(self._article_images):
            art_data = self._article_images[article_index]
            if len(art_data["images"]) > 1:
                img_url = art_data["images"][1]
            elif self.ai_images:
                img_url = self._get_ai_image(article_index % len(self.ai_images))
            else:
                img_url = art_data["images"][0] if art_data["images"] else ""
        elif self.ai_images:
            img_url = self._get_ai_image(article_index % len(self.ai_images))
        else:
            img_url = f"https://via.placeholder.com/160x160/667eea/FFFFFF?text={quote_plus(topic_ko)}"
        
        btn_color = "#FF9900" if use_amazon else "#E4002B"
        
        return f'''
<div style="background: linear-gradient(135deg, #fff8e1 0%, #ffecb3 100%); border-radius: 16px; padding:   28px; margin: 40px 0; display: flex; align-items: center; gap: 28px; flex-wrap: wrap;">
  <a href="{link}" target="_blank" rel="noopener noreferrer nofollow" 
     style="flex-shrink: 0; display: block; cursor: pointer;">
    <img src="{img_url}" alt="{topic_ko}" 
         style="width: 160px; height: 160px; object-fit: cover; border-radius: 14px; display: block; box-shadow: 0 3px 10px rgba(0,0,0,0.1); cursor: pointer;">
  </a>
  <div style="flex:   1; min-width: 250px;">
    <p style="margin: 0 0 8px 0; font-size:   14px; color: #666;">🛍️ Related Products / 관련 제품</p>
    <p style="margin: 0 0 8px 0; font-size: 19px; font-weight: bold; color: #333;">{topic_en}</p>
    <p style="margin: 0 0 16px 0; font-size:   15px; color: #555;">{topic_ko}</p>
    <a href="{link}" target="_blank" rel="noopener noreferrer nofollow"
       style="display: inline-block; background: {btn_color}; color: white; padding: 14px 28px; border-radius: 10px; text-decoration: none; font-size: 15px; font-weight: bold; cursor: pointer;">
      🛒 Shop on {store}
    </a>
  </div>
</div>
'''
    
    def _build_product_section(self) -> str:
        """제품 추천 섹션"""
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = self._get_topic_korean()
        
        cards = []
        for i in range(6):
            use_amazon = (i % 2 == 1)
            link, store = self._get_product_link(topic_name, use_amazon)
            
            # AI 이미지 우선 사용
            if i < len(self.ai_images):
                img_url = self.ai_images[i]
            elif i < len(self._article_images) and self._article_images[i]["images"]:
                img_url = self._article_images[i]["images"][0]
            else:
                color = hashlib.md5(f"product{i}".encode()).hexdigest()[:6]
                img_url = f"https://via.placeholder.com/200x160/{color}/FFFFFF?text={quote_plus(topic_ko)}"
            
            btn_color = "#FF9900" if use_amazon else "#E4002B"
            
            cards.append(f'''
<div style="border:  1px solid #e0e0e0; border-radius:  16px; padding: 20px; flex: 1; min-width:   200px; max-width: 260px; background: white; text-align: center;">
  <a href="{link}" target="_blank" rel="noopener noreferrer nofollow" style="display: block; cursor: pointer;">
    <img src="{img_url}" alt="{topic_ko}" 
         style="width:  100%; height: 160px; object-fit: cover; border-radius: 12px; display: block; margin-bottom: 14px; cursor: pointer;">
  </a>
  <p style="margin:  0 0 6px 0; font-size: 14px; font-weight: bold; color: #333;">{topic_name}</p>
  <p style="margin: 0 0 12px 0; font-size: 13px; color: #666;">{topic_ko}</p>
  <a href="{link}" target="_blank" rel="noopener noreferrer nofollow"
     style="display: inline-block; background: {btn_color}; color: white; padding: 10px 20px; border-radius: 8px; text-decoration: none; font-size: 13px; font-weight: bold; cursor: pointer;">
    🛒 {store}
  </a>
</div>
''')
        
        return f'''
<section style="margin:   55px 0; padding: 32px; background: linear-gradient(135deg, #e3f2fd 0%, #bbdefb 100%); border-radius: 20px;">
  <h2 style="font-size: 24px; text-align: center; margin-bottom: 14px; color: #333;">🛍️ Recommended Products / 추천 제품</h2>
  <p style="text-align: center; color: #555; margin-bottom: 26px; font-size: 14px;">Shop on 쿠팡 & Amazon / 쿠팡과 아마존에서 쇼핑하세요</p>
  <div style="display: flex; flex-wrap: wrap; gap: 20px; justify-content: center;">
    {"".join(cards)}
  </div>
</section>
'''
    
    def _build_conclusion_section(self) -> str:
        self._generate_conclusion()
        
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = self._get_topic_korean()
        article_count = len(self.articles)
        
        return f'''
<section style="margin:  55px 0;">
  <div style="background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%); color: white; padding: 36px; border-radius: 20px; margin-bottom: 24px;">
    <h2 style="font-size: 24px; margin-bottom: 18px;">📌 Conclusion & Summary</h2>
    <p style="font-size: 14px; margin-bottom: 18px; opacity: 0.85;">Today:   {article_count} articles on {topic_name}</p>
    <p style="font-size: 16px; line-height: 2.0; margin:   0;">{self._conclusion_en}</p>
  </div>
  
  <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 36px; border-radius: 20px;">
    <h2 style="font-size: 24px; margin-bottom: 18px;">📝 결론 및 요약</h2>
    <p style="font-size: 14px; margin-bottom: 18px; opacity: 0.85;">오늘:   {topic_ko} {article_count}개 기사</p>
    <p style="font-size: 16px; line-height: 2.0; margin: 0;">{self._conclusion_ko}</p>
  </div>
</section>
'''
    
    def _build_sources(self) -> str:
        if not self.articles:
            return ""
        
        sources = []
        seen = set()
        for art in self.articles[:  12]:
            url = art.get("url")
            title = (art.get("title") or "")[:  60]
            domain = art.get("domain", "")
            if url and url not in seen: 
                sources.append(f'''
<li style="margin-bottom: 10px;">
  <a href="{url}" target="_blank" rel="noopener" 
     style="color: #1976D2; text-decoration: underline; font-size: 15px; cursor: pointer;"
     onclick="window.open('{url}', '_blank'); return true;">
    {title}
  </a> 
  <span style="color: #888; font-size: 12px;">({domain})</span>
</li>
''')
                seen.add(url)
        
        if not sources:
            return ""
        
        return f'''
<section style="margin: 50px 0; padding: 28px; background: #f5f5f5; border-radius: 16px;">
  <h3 style="margin-top: 0; font-size:   19px; color: #333;">📚 References / 참고 자료</h3>
  <ul style="margin:   0; padding-left: 24px; line-height: 1.7;">{"".join(sources)}</ul>
</section>
'''
    
    def build(self) -> Tuple[str, str]:
        self._generate_conclusion()
        title_en, title_ko = self._generate_title_from_conclusion()
        
        final_title = f"{title_en} / {title_ko}"
        featured_img = self.get_featured_image()
        topic_name = self.topic.replace("-", " ").title()
        
        parts = [
            self._build_hero_section(),
            self._build_intro(),
            self._build_toc(),
            self._build_adsense(),
            self._build_article_sections(),
            self._build_adsense(),
            self._build_product_section(),
            self._build_adsense(),
            self._build_conclusion_section(),
            self._build_sources(),
        ]
        
        parts.append(f'''
<footer style="text-align: center; padding: 32px; color: #888; font-size: 13px; border-top: 2px solid #e0e0e0; margin-top: 50px;">
  <p style="margin: 6px 0;">AI Generated Content / AI 자동 생성</p>
  <p style="margin: 6px 0;">© {datetime.now().year} Auto Post Daily</p>
</footer>
''')
        
        html = f'''<! DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="description" content="{topic_name} - {title_en[: 100]}">
  
  <!-- Open Graph / 썸네일 -->
  <meta property="og: title" content="{final_title[: 60]}">
  <meta property="og:description" content="{self._conclusion_en[: 150]}">
  <meta property="og:image" content="{featured_img}">
  <meta property="og:type" content="article">
  
  <!-- Twitter Card -->
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{final_title[: 60]}">
  <meta name="twitter:description" content="{self._conclusion_en[:150]}">
  <meta name="twitter:image" content="{featured_img}">
  
  <title>{final_title}</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; padding: 0; }}
    img {{ max-width: 100%; height: auto; }}
    a {{ cursor: pointer; }}
    
    article {{ 
      max-width: 1350px; 
      width: 100%; 
      margin: 0 auto; 
      padding: 30px 40px; 
    }}
    
    @media (min-width: 1400px) {{
      article {{ max-width: 1350px; padding: 35px 50px; }}
    }}
    
    @media (min-width: 768px) and (max-width: 1399px) {{
      article {{ max-width: 1100px; padding: 28px 35px; }}
    }}
    
    @media (max-width: 767px) {{
      article {{ padding: 18px; }}
      div[style*="display: flex"] {{ flex-direction: column !  important; }}
    }}
  </style>
</head>
<body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Arial, sans-serif; color: #333; background: #fff;">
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
