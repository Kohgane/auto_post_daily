# -*- coding: utf-8 -*-
"""
풍성한 포스트 빌더 - 썸네일 + 클릭 문제 해결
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
        return translate_text(text, "ko")
    except:
        return text


class PostBuilder:
    def __init__(self, topic: str, articles: List[Dict], products: List[Dict]):
        self.topic = topic
        self.articles = articles or []
        self.products = products or []
        self.ai_images = []
        self.all_images = []
        self.featured_image = ""  # 썸네일용
        
        self.adsense_client = os.getenv("ADSENSE_CLIENT", "")
        self.adsense_slot = os.getenv("ADSENSE_SLOT", "")
        self.maps_api_key = os.getenv("GOOGLE_MAPS_API_KEY", "")
        self.region = os.getenv("REGION", "kr").lower()
        
        self._conclusion_en = ""
        self._conclusion_ko = ""
        self._topic_ko = ""
        
        self._collect_all_images()
    
    def _get_topic_korean(self) -> str:
        if self._topic_ko:
            return self._topic_ko
        topic_name = self.topic.replace("-", " ").title()
        self._topic_ko = safe_translate(topic_name)
        if self._topic_ko == topic_name:
            self._topic_ko = topic_name
        return self._topic_ko
    
    def _collect_all_images(self):
        seen = set()
        for art in self.articles:
            if art.get("og_image"):
                img = art["og_image"]
                if img not in seen and img.startswith("http"):
                    # 첫 번째 이미지를 썸네일로 설정
                    if not self.featured_image:
                        self.featured_image = img
                    self.all_images.append({
                        "url": img,
                        "title": art.get("title", ""),
                        "source_url": art.get("url", ""),
                        "domain": art.get("domain", "")
                    })
                    seen.add(img)
            for img in art.get("images", []):
                if img not in seen and img.startswith("http"):
                    if not self.featured_image:
                        self.featured_image = img
                    self.all_images.append({
                        "url": img,
                        "title": art.get("title", ""),
                        "source_url": art.get("url", ""),
                        "domain":  art.get("domain", "")
                    })
                    seen.add(img)
    
    def set_ai_images(self, images: List[str]):
        self.ai_images = [img for img in (images or []) if img and img.startswith("http")]
        # AI 이미지로 썸네일 설정 (크롤링 이미지 없을 때)
        if not self.featured_image and self.ai_images:
            self.featured_image = self.ai_images[0]
    
    def get_featured_image(self) -> str:
        """썸네일 이미지 반환"""
        if self.featured_image:
            return self.featured_image
        if self.ai_images:
            return self.ai_images[0]
        color = hashlib.md5(self.topic.encode()).hexdigest()[:6]
        return f"https://via.placeholder.com/1200x630/{color}/FFFFFF?text={quote_plus(self.topic.replace('-', ' ').title())}"
    
    def _get_image_data(self, index: int) -> Dict:
        if index < len(self.all_images):
            return self.all_images[index]
        ai_idx = index - len(self.all_images)
        if ai_idx < len(self.ai_images):
            return {"url": self.ai_images[ai_idx], "title": "", "source_url": "", "domain": ""}
        color = hashlib.md5(f"{self.topic}{index}".encode()).hexdigest()[:6]
        return {
            "url": f"https://via.placeholder.com/800x450/{color}/FFFFFF?text={quote_plus(self.topic.replace('-',' ').title())}",
            "title": "", "source_url": "", "domain": ""
        }
    
    def _get_product_link(self, keyword_en: str, use_amazon: bool = False) -> Tuple[str, str]:
        if use_amazon:
            q = quote_plus(keyword_en)
            return f"https://www.amazon.com/s?k={q}", "Amazon"
        else:
            keyword_ko = safe_translate(keyword_en)
            q = quote_plus(keyword_ko if keyword_ko != keyword_en else keyword_en)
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
        text = text.replace("\n", " ").replace("\r", " ")
        text = " ".join(text.split())
        return text.strip()
    
    def _generate_conclusion(self):
        if self._conclusion_en:
            return
        
        topic_name = self.topic.replace("-", " ").title()
        
        if self.articles:
            insights = []
            for art in self.articles[: 6]: 
                desc = self._clean_text(art.get("description", ""))
                text = self._clean_text(art.get("text", ""))
                content = desc if len(desc) > 80 else text
                if content:
                    sents = self._split_sentences(content)
                    for s in sents[: 2]:
                        if 50 < len(s) < 180:
                            insights.append(s)
                            break
            
            if insights: 
                self._conclusion_en = " ".join(insights[: 4])[:700]
            else:
                titles = [art.get("title", "")[:60] for art in self.articles[: 5] if art.get("title")]
                if titles:
                    self._conclusion_en = f"Key highlights:  {', '.join(titles)}."[: 500]
        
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
                title_en = " ".join(words[:12]).rstrip(".,;:-")
            else:
                title_en = sents[0].rstrip(".,;:-")[:80]
        elif self.articles and self.articles[0].get("title"):
            title_en = self.articles[0]["title"][:70]
        else:
            title_en = self.topic.replace("-", " ").title()
        
        title_ko = safe_translate(title_en)
        if title_ko == title_en:
            title_ko = self._get_topic_korean()
        
        return title_en, title_ko
    
    def _build_hero_section(self) -> str:
        img_data = self._get_image_data(0)
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = self._get_topic_korean()
        
        # 원본 출처 링크 (없으면 # 대신 빈 onclick 사용 안함)
        source_url = img_data.get("source_url", "")
        
        if source_url:
            link_open = f'<a href="{source_url}" target="_blank" rel="noopener noreferrer" style="display: block; text-decoration: none;">'
            link_close = '</a>'
        else:
            link_open = '<div style="display: block;">'
            link_close = '</div>'
        
        return f'''
<div class="hero-section" style="position: relative; margin-bottom: 30px; max-width: 100%;">
  {link_open}
    <img src="{img_data['url']}" alt="{topic_name}" 
         style="width: 100%; height: 450px; object-fit: cover; border-radius: 16px; box-shadow: 0 4px 20px rgba(0,0,0,0.15); display: block; cursor: {'pointer' if source_url else 'default'};">
  {link_close}
  <div style="position: absolute; bottom: 25px; left: 25px; background: rgba(0,0,0,0.85); color: white; padding: 18px 28px; border-radius: 12px; max-width: 80%;">
    <h1 style="margin: 0; font-size:  26px; line-height: 1.3;">{topic_name}</h1>
    <p style="margin:  8px 0 0 0; font-size: 15px; opacity: 0.9;">{topic_ko}</p>
  </div>
</div>
'''
    
    def _build_intro(self) -> str:
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = self._get_topic_korean()
        article_count = len(self.articles)
        image_count = len(self.all_images) + len(self.ai_images)
        
        domains = list(set(art.get("domain", "") for art in self.articles[: 5] if art.get("domain")))
        
        if article_count > 0 and domains:
            source_text = ", ".join(domains[: 3])
            intro_en = f"Welcome!  Today's {topic_name} digest brings you {article_count} curated articles from {source_text}. We've gathered the latest trends, expert insights, and practical tips just for you.  Each section features original English content with detailed Korean summaries.  Feel free to explore and click on images to visit the original sources!"
        else:
            intro_en = f"Dive into today's comprehensive {topic_name} coverage. We bring you fresh perspectives, actionable insights, and curated recommendations."
        
        intro_ko = safe_translate(intro_en)
        
        if self.articles:
            highlights = [f"✦ {art.get('title', '')[:65]}" for art in self.articles[: 6] if art.get('title')]
            highlights_html = "<br>".join(highlights) if highlights else f"✦ {topic_name} 최신 업데이트"
        else:
            highlights_html = f"✦ {topic_name} trends and insights"
        
        return f'''
<div class="intro-section" style="background: linear-gradient(135deg, #f8f9fa 0%, #e9ecef 100%); padding: 28px; border-radius: 16px; margin-bottom: 35px; max-width: 100%;">
  <h2 style="margin-top: 0; color: #222; font-size: 22px; margin-bottom: 20px;">📌 {topic_name} Daily Digest</h2>
  
  <div style="background: white; padding: 18px; border-radius: 12px; margin-bottom: 18px;">
    <p style="font-size: 15px; line-height: 1.9; color: #333; margin:  0;">{intro_en}</p>
  </div>
  
  <div style="background: linear-gradient(135deg, #e3f2fd 0%, #bbdefb 100%); padding: 16px 20px; border-radius: 10px; border-left: 4px solid #1976D2; margin-bottom: 18px;">
    <p style="font-size: 14px; line-height: 1.8; color: #333; margin: 0;">
      💬 <strong>한국어: </strong> {intro_ko}
    </p>
  </div>
  
  <div style="background: white; padding: 18px; border-radius: 12px;">
    <p style="font-size: 13px; color: #555; margin: 0 0 12px 0; font-weight: bold;">
      📰 Today's Coverage ({article_count} articles, {image_count}+ images)
    </p>
    <div style="font-size: 14px; line-height: 2.0; color: #444;">{highlights_html}</div>
  </div>
</div>
'''
    
    def _build_toc(self) -> str:
        if len(self.articles) < 3:
            return ""
        
        toc_items = []
        for i, art in enumerate(self.articles[: 12]):
            title = art.get("title", f"Section {i+1}")[:65]
            toc_items.append(f'<li style="margin-bottom: 8px;"><a href="#section-{i+1}" style="color: #1976D2; text-decoration: none; font-size: 14px;">{title}</a></li>')
        
        return f'''
<div style="background: #fafafa; padding: 22px; border-radius: 14px; margin-bottom: 35px; border-left: 5px solid #1976D2; max-width: 100%;">
  <h3 style="margin-top: 0; font-size: 18px; color: #333;">📋 Table of Contents</h3>
  <ol style="margin:  0; padding-left: 22px; line-height: 1.6;">{"".join(toc_items)}</ol>
</div>
'''
    
    def _build_adsense(self) -> str:
        if not (self.adsense_client and self.adsense_slot):
            return ""
        return f'''
<div style="margin:  30px 0; text-align: center; min-height: 100px; max-width: 100%;">
<ins class="adsbygoogle" style="display: block" data-ad-client="{self.adsense_client}" data-ad-slot="{self.adsense_slot}" data-ad-format="auto" data-full-width-responsive="true"></ins>
<script>(adsbygoogle = window.adsbygoogle || []).push({{}});</script>
</div>
'''
    
    def _build_article_sections(self) -> str:
        if not self.articles:
            return self._build_no_content_message()
        
        sections = []
        product_link_index = 0
        
        for i, art in enumerate(self.articles[: 12]):
            title = art.get("title", f"Section {i+1}")
            text_en = self._clean_text(art.get("text", "") or art.get("description", ""))
            source_url = art.get("url", "")
            domain = art.get("domain", "Source")
            
            if len(text_en) < 80:
                continue
            
            # 영어 원문 문단
            sentences = self._split_sentences(text_en[: 3000])
            paragraphs = []
            current = []
            for sent in sentences:
                current.append(sent)
                if len(" ".join(current)) > 180:
                    paragraphs.append(" ".join(current))
                    current = []
            if current:
                paragraphs.append(" ".join(current))
            
            para_count = min(max(len(paragraphs), 4), 8)
            para_html = ""
            for p in paragraphs[:para_count]:
                if len(p) > 30:
                    para_html += f'<p style="font-size: 15px; line-height: 2.0; color: #333; margin-bottom: 18px; text-align: justify;">{p}</p>'
            
            # 한글 요약
            summary_en = " ".join(paragraphs[:3])[:600] if paragraphs else text_en[:600]
            summary_ko = safe_translate(summary_en)
            if summary_ko == summary_en: 
                summary_ko = f"이 섹션에서는 {self._get_topic_korean()} 관련 핵심 내용을 다룹니다."
            
            # 메인 이미지 - 원본 출처로 링크
            img_data = self._get_image_data(i + 1)
            img_source = img_data.get("source_url") or source_url
            
            if img_source:
                img_link_open = f'<a href="{img_source}" target="_blank" rel="noopener noreferrer" style="display: block; text-decoration: none;">'
                img_link_close = '</a>'
                cursor_style = 'cursor: pointer;'
                caption_text = f'📎 Click to view original / 원문 보기 ({domain})'
            else:
                img_link_open = '<div style="display: block;">'
                img_link_close = '</div>'
                cursor_style = ''
                caption_text = f'📎 Source: {domain}'
            
            img_html = f'''
<figure style="margin:  25px 0;">
  {img_link_open}
    <img src="{img_data['url']}" alt="{title[: 50]}" 
         style="width: 100%; height: 350px; object-fit: cover; border-radius: 14px; box-shadow: 0 3px 15px rgba(0,0,0,0.12); display: block; {cursor_style}">
  {img_link_close}
  <figcaption style="text-align: center; font-size: 12px; color: #777; margin-top: 10px;">
    {caption_text}
  </figcaption>
</figure>
'''
            
            # 추가 이미지
            extra_img_html = ""
            extra_idx = i + 10
            if i % 2 == 0 and extra_idx < len(self.all_images) + len(self.ai_images):
                extra_img = self._get_image_data(extra_idx)
                extra_source = extra_img.get("source_url") or source_url
                
                if extra_source:
                    extra_link_open = f'<a href="{extra_source}" target="_blank" rel="noopener noreferrer" style="display: block;">'
                    extra_link_close = '</a>'
                    extra_cursor = 'cursor: pointer;'
                else:
                    extra_link_open = '<div style="display:  block;">'
                    extra_link_close = '</div>'
                    extra_cursor = ''
                
                extra_img_html = f'''
<figure style="margin: 20px 0;">
  {extra_link_open}
    <img src="{extra_img['url']}" alt="{title[:40]}" 
         style="width: 100%; height: 280px; object-fit: cover; border-radius: 12px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); display: block; {extra_cursor}">
  {extra_link_close}
  <figcaption style="text-align: center; font-size: 11px; color: #888; margin-top: 8px;">
    🔗 View more / 더 보기
  </figcaption>
</figure>
'''
            
            # 한글 요약 박스
            korean_summary = f'''
<div style="background: linear-gradient(135deg, #e8f5e9 0%, #c8e6c9 100%); border-left: 5px solid #4CAF50; padding: 20px 24px; margin: 25px 0; border-radius:  0 14px 14px 0;">
  <p style="font-size: 12px; color: #2E7D32; margin: 0 0 12px 0; font-weight: bold;">💬 Summary / 요약</p>
  <p style="font-size:  13px; color: #555; margin: 0 0 12px 0; line-height: 1.7; font-style: italic;">
    "{summary_en[: 300]}..."
  </p>
  <p style="font-size:  14px; color: #333; margin: 0; line-height: 1.9;">
    {summary_ko}
  </p>
</div>
'''
            
            # 출처
            source_html = ""
            if source_url: 
                source_html = f'''
<p style="font-size: 12px; color: #888; margin-top: 20px; padding-top: 15px; border-top: 1px solid #e0e0e0;">
  📎 Source: <a href="{source_url}" target="_blank" rel="noopener" style="color: #1976D2; text-decoration: underline;">{domain}</a>
</p>
'''
            
            sections.append(f'''
<section id="section-{i+1}" style="margin-bottom: 55px; padding-bottom: 35px; border-bottom: 2px solid #e8e8e8; max-width: 100%;">
  <h2 style="font-size: 21px; color: #222; border-left: 5px solid #1976D2; padding-left: 18px; margin-bottom: 25px; line-height: 1.4;">{title}</h2>
  {img_html}
  <div style="margin:  25px 0;">{para_html}</div>
  {extra_img_html}
  {korean_summary}
  {source_html}
</section>
''')
            
            # 제품 배너
            if (i + 1) % 2 == 0 and i < len(self.articles) - 1:
                use_amazon = (product_link_index % 2 == 1)
                sections.append(self._build_product_banner(title[: 40], i, use_amazon))
                product_link_index += 1
        
        return "\n".join(sections)
    
    def _build_no_content_message(self) -> str:
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = self._get_topic_korean()
        link_coupang, _ = self._get_product_link(topic_name, False)
        link_amazon, _ = self._get_product_link(topic_name, True)
        
        return f'''
<section style="text-align: center; padding: 60px 25px; background: linear-gradient(135deg, #f5f5f5 0%, #e8e8e8 100%); border-radius: 16px; margin:  35px 0; max-width:  100%;">
  <h2 style="color: #555; font-size: 22px;">Content Loading...</h2>
  <p style="color: #777; font-size: 16px; margin: 15px 0;">We're fetching the latest {topic_name} content. </p>
  <p style="color: #888; font-size: 14px;">{topic_ko} 콘텐츠를 준비 중입니다. </p>
  <div style="margin-top: 25px;">
    <a href="{link_coupang}" target="_blank" rel="noopener noreferrer nofollow"
       style="display: inline-block; background: #E4002B; color: white; padding: 14px 28px; border-radius: 8px; text-decoration: none; margin:  8px; font-size: 15px; font-weight: bold;">
      🛒 쿠팡에서 보기
    </a>
    <a href="{link_amazon}" target="_blank" rel="noopener noreferrer nofollow"
       style="display: inline-block; background: #FF9900; color: white; padding: 14px 28px; border-radius: 8px; text-decoration: none; margin: 8px; font-size: 15px; font-weight: bold;">
      🛒 Amazon
    </a>
  </div>
</section>
'''
    
    def _build_product_banner(self, keyword: str, index: int, use_amazon: bool) -> str:
        keyword_ko = safe_translate(keyword)
        link, store = self._get_product_link(keyword, use_amazon)
        img_data = self._get_image_data(index + 15)
        btn_color = "#FF9900" if use_amazon else "#E4002B"
        
        return f'''
<div style="background: linear-gradient(135deg, #fff8e1 0%, #ffecb3 100%); border-radius: 14px; padding:  24px; margin: 35px 0; display: flex; align-items: center; gap: 24px; flex-wrap: wrap; max-width: 100%;">
  <a href="{link}" target="_blank" rel="noopener noreferrer nofollow" style="flex-shrink: 0; display: block;">
    <img src="{img_data['url']}" alt="{keyword[:30]}" style="width: 140px; height: 140px; object-fit: cover; border-radius: 12px; display: block; box-shadow: 0 2px 8px rgba(0,0,0,0.1);">
  </a>
  <div style="flex: 1; min-width: 220px;">
    <p style="margin: 0 0 6px 0; font-size:  13px; color: #666;">🛍️ Related Products / 관련 제품</p>
    <p style="margin: 0 0 6px 0; font-size: 17px; font-weight: bold; color: #333;">{keyword[: 35]}</p>
    <p style="margin: 0 0 14px 0; font-size:  14px; color: #555;">{keyword_ko[: 30]}</p>
    <a href="{link}" target="_blank" rel="noopener noreferrer nofollow"
       style="display: inline-block; background: {btn_color}; color: white; padding: 12px 24px; border-radius: 8px; text-decoration: none; font-size:  14px; font-weight:  bold;">
      🛒 Shop on {store}
    </a>
  </div>
</div>
'''
    
    def _build_product_section(self) -> str:
        topic_name = self.topic.replace("-", " ").title()
        
        keywords = []
        if self.articles:
            for art in self.articles[: 6]: 
                title = art.get("title", "")
                if title:
                    words = title.split()[:4]
                    keywords.append(" ".join(words))
        
        while len(keywords) < 6:
            keywords.append(f"{topic_name} {['best', 'top', 'guide', 'essentials', 'picks', 'favorites'][len(keywords) % 6]}")
        
        cards = []
        for i, kw in enumerate(keywords[: 6]):
            use_amazon = (i % 2 == 1)
            kw_ko = safe_translate(kw)
            link, store = self._get_product_link(kw, use_amazon)
            img_data = self._get_image_data(i + 25)
            btn_color = "#FF9900" if use_amazon else "#E4002B"
            
            cards.append(f'''
<div style="border:  1px solid #e0e0e0; border-radius:  14px; padding: 18px; flex: 1; min-width:  180px; max-width: 220px; background: white; text-align: center;">
  <a href="{link}" target="_blank" rel="noopener noreferrer nofollow" style="display: block;">
    <img src="{img_data['url']}" alt="{kw[:25]}" style="width: 100%; height: 140px; object-fit: cover; border-radius: 10px; display: block; margin-bottom: 12px;">
  </a>
  <p style="margin: 0 0 5px 0; font-size:  13px; font-weight: bold; color: #333; height: 36px; overflow: hidden;">{kw[: 22]}</p>
  <p style="margin: 0 0 10px 0; font-size:  12px; color: #666; height: 30px; overflow: hidden;">{kw_ko[:18]}</p>
  <a href="{link}" target="_blank" rel="noopener noreferrer nofollow"
     style="display: inline-block; background: {btn_color}; color: white; padding: 9px 18px; border-radius: 6px; text-decoration: none; font-size: 12px; font-weight: bold;">
    🛒 {store}
  </a>
</div>
''')
        
        return f'''
<section style="margin:  50px 0; padding: 28px; background: linear-gradient(135deg, #e3f2fd 0%, #bbdefb 100%); border-radius: 18px; max-width: 100%;">
  <h2 style="font-size: 21px; text-align: center; margin-bottom: 12px; color: #333;">🛍️ Recommended Products / 추천 제품</h2>
  <p style="text-align: center; color: #555; margin-bottom: 22px; font-size: 13px;">Shop on 쿠팡 & Amazon</p>
  <div style="display: flex; flex-wrap: wrap; gap: 16px; justify-content: center;">
    {"".join(cards)}
  </div>
</section>
'''
    
    def _build_conclusion_section(self) -> str:
        self._generate_conclusion()
        
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = self._get_topic_korean()
        article_count = len(self.articles)
        
        conclusion_en_short = self._conclusion_en[:400] + "..." if len(self._conclusion_en) > 400 else self._conclusion_en
        conclusion_ko_short = self._conclusion_ko[:350] + "..." if len(self._conclusion_ko) > 350 else self._conclusion_ko
        
        return f'''
<section style="margin: 50px 0; max-width: 100%;">
  <div style="background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%); color: white; padding: 32px; border-radius: 18px; margin-bottom: 22px;">
    <h2 style="font-size: 22px; margin-bottom: 15px;">📌 Conclusion</h2>
    <p style="font-size: 13px; margin-bottom: 15px; opacity: 0.85;">Today:  {article_count} articles on {topic_name}</p>
    <p style="font-size: 15px; line-height: 1.9; margin:  0;">{conclusion_en_short}</p>
  </div>
  
  <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 32px; border-radius: 18px;">
    <h2 style="font-size: 22px; margin-bottom: 15px;">📝 결론</h2>
    <p style="font-size: 13px; margin-bottom: 15px; opacity: 0.85;">오늘:  {topic_ko} {article_count}개 기사</p>
    <p style="font-size: 15px; line-height: 1.9; margin: 0;">{conclusion_ko_short}</p>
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
            title = (art.get("title") or "")[: 55]
            domain = art.get("domain", "")
            if url and url not in seen: 
                sources.append(f'<li style="margin-bottom: 8px;"><a href="{url}" target="_blank" rel="noopener" style="color: #1976D2; text-decoration: underline;">{title}</a> <span style="color: #999; font-size: 11px;">({domain})</span></li>')
                seen.add(url)
        
        if not sources:
            return ""
        
        return f'''
<section style="margin: 45px 0; padding: 24px; background: #f5f5f5; border-radius: 14px; max-width: 100%;">
  <h3 style="margin-top: 0; font-size: 17px; color: #333;">📚 References / 참고 자료</h3>
  <ul style="margin: 0; padding-left: 22px; line-height: 1.8; font-size: 14px;">{"".join(sources)}</ul>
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
<footer style="text-align: center; padding: 28px; color: #888; font-size: 12px; border-top: 1px solid #e0e0e0; margin-top: 45px; max-width: 100%;">
  <p style="margin:  5px 0;">AI Generated Content / AI 자동 생성</p>
  <p style="margin: 5px 0;">© {datetime.now().year} Auto Post Daily</p>
</footer>
''')
        
        # OG 메타 태그 추가 (썸네일용)
        html = f'''<! DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="description" content="{topic_name} - {title_en[: 100]}">
  
  <!-- Open Graph / 썸네일 -->
  <meta property="og:title" content="{final_title[: 60]}">
  <meta property="og:description" content="{self._conclusion_en[:150]}">
  <meta property="og:image" content="{featured_img}">
  <meta property="og:type" content="article">
  
  <!-- Twitter Card -->
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{final_title[:60]}">
  <meta name="twitter:description" content="{self._conclusion_en[:150]}">
  <meta name="twitter:image" content="{featured_img}">
  
  <title>{final_title}</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; padding: 0; }}
    img {{ max-width: 100%; height: auto; }}
    a {{ color: inherit; }}
    article {{ max-width: 900px; width: 100%; margin: 0auto; padding: 20px; }}
    @media (min-width: 768px) {{
      article {{ max-width: 850px; padding: 25px 30px; }}
    }}
    @media (max-width: 600px) {{
      div[style*="display: flex"] {{ flex-direction: column ! important; }}
      article {{ padding: 15px; }}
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
