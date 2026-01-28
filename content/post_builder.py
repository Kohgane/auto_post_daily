# -*- coding: utf-8 -*-
"""
포스트 빌더
"""
import random
import hashlib
import os
import re
import json
import logging
from typing import Dict, List, Tuple, Optional
from urllib.parse import quote_plus
from datetime import datetime

logger = logging.getLogger(__name__)

# 번역 모듈 import
TRANSLATOR_AVAILABLE = False

def _dummy_translate(text, max_length=2000):
    return text

def _dummy_translate_title(title):
    return title

safe_translate = _dummy_translate
translate_title = _dummy_translate_title
translate_summary = _dummy_translate

try:
    from services.translator import safe_translate as _safe_translate, translate_title as _translate_title
    safe_translate = _safe_translate
    translate_title = _translate_title
    translate_summary = _safe_translate
    TRANSLATOR_AVAILABLE = True
    logger.info("✅ Translator module loaded successfully")
except ImportError as e:
    logger.warning(f"❌ Translator module not found: {e}")
except Exception as e:
    logger.warning(f"❌ Translator error: {e}")


# ... (TOPIC_COUPANG_KEYWORDS 등 기존 상수들 유지)


class PostBuilder:
    def __init__(self, topic: str, articles: List[Dict], products: List[Dict], ai_images: List[str] = None):
        """초기화 - ai_images 파라미터 추가"""
        self.topic = topic
        self.articles = articles or []
        self.products = products or []
        self.ai_images = []
        self.featured_image = ""
        
        # AI 이미지 설정
        if ai_images:
            self.ai_images = [img for img in ai_images if img and str(img).startswith("http")]
            if self.ai_images:
                self.featured_image = self.ai_images[0]
        
        self.adsense_client = os.getenv("ADSENSE_CLIENT", "")
        self.adsense_slot = os.getenv("ADSENSE_SLOT", "")
        
        self._conclusion_en = ""
        self._conclusion_ko = ""
        self._topic_ko = ""
        self._article_images = {}
        self._article_brands = {}
        self._article_products = {}
        self._article_genders = {}
        
        self._collect_article_images()
        self._analyze_articles()
        
        logger.info(f"PostBuilder initialized: {len(self.articles)} articles, {len(self.ai_images)} AI images, translator={TRANSLATOR_AVAILABLE}")


    # ... (나머지 메서드들은 기존과 동일)
    
    
    def _build_article_sections(self) -> str:
        """기사 섹션 빌드 - 번역 포함"""
        if not self.articles:
            return self._build_no_content_message()
        
        sections = []
        for i, art in enumerate(self.articles[:12]):
            title = str(art.get("title", f"Section {i+1}"))
            text_en = self._clean_text(art.get("text", "") or art.get("description", ""))
            source_url = art.get("url", "") or "#"
            domain = art.get("domain", "Source")
            
            if len(text_en) < 500:
                text_en = self._expand_content(title, text_en, domain)
            
            brand_badge = self._get_brand_badge(i)
            
            # 영문 문단 생성
            paragraphs = []
            current = []
            for sent in self._split_sentences(text_en):
                current.append(sent)
                if len(" ".join(current)) > 300:
                    paragraphs.append(" ".join(current))
                    current = []
            if current:
                paragraphs.append(" ".join(current))
            
            if not paragraphs:
                paragraphs = [text_en] if text_en else ["Content coming soon."]
            
            para_html_en = "".join([
                f'<p style="font-size:15px;line-height:1.9;color:#333;margin-bottom:16px;">{p}</p>'
                for p in paragraphs if len(p) > 15
            ])
            
            if not para_html_en:
                para_html_en = '<p style="font-size:15px;line-height:1.9;color:#333;">Discover more by clicking the source link below.</p>'
            
            # 한글 번역
            full_text = " ".join(paragraphs)
            text_ko = ""
            
            if TRANSLATOR_AVAILABLE and full_text:
                try:
                    logger.info(f"Translating article {i+1}, length: {len(full_text)}")
                    text_ko = safe_translate(full_text[:3000])
                    
                    # 한글이 있는지 확인
                    if text_ko and re.search(r'[가-힣]', text_ko):
                        logger.info(f"Translation success: {len(text_ko)} chars")
                    else:
                        logger.warning(f"Translation returned no Korean")
                        text_ko = ""
                except Exception as e:
                    logger.error(f"Translation failed: {e}")
                    text_ko = ""
            
            # 한글이 없으면 기본 메시지
            if not text_ko or not re.search(r'[가-힣]', text_ko):
                topic_ko = self._get_topic_korean()
                text_ko = f"이 기사는 {topic_ko} 관련 최신 소식을 다루고 있습니다. 자세한 내용은 원문을 참조해주세요."
            
            # 한글 문단 생성
            ko_sentences = self._split_sentences(text_ko)
            ko_paragraphs = []
            ko_current = []
            for sent in ko_sentences:
                ko_current.append(sent)
                if len("".join(ko_current)) > 200:
                    ko_paragraphs.append(" ".join(ko_current))
                    ko_current = []
            if ko_current:
                ko_paragraphs.append(" ".join(ko_current))
            
            para_html_ko = "".join([
                f'<p style="font-size:15px;line-height:1.9;color:#333;margin-bottom:16px;">{p}</p>'
                for p in ko_paragraphs if len(p) > 10
            ])
            
            if not para_html_ko:
                para_html_ko = f'<p style="font-size:15px;line-height:1.9;color:#333;">{text_ko}</p>'
            
            img = self._get_article_image(i, 0)
            use_amazon = (i % 2 == 1)
            product_url, store, keyword_ko, keyword_en = self._get_article_product_link(i, use_amazon)
            btn_color = "#FF9900" if use_amazon else "#E4002B"
            
            sections.append(f'''
<section id="section-{i+1}" style="margin-bottom:50px;padding-bottom:40px;border-bottom:2px solid #eee;">
  <h2 style="font-size:22px;color:#222;border-left:5px solid #1976D2;padding-left:16px;margin-bottom:20px;">{title}</h2>
  {f'<div style="margin-bottom:16px;">{brand_badge}</div>' if brand_badge else ''}
  
  <figure style="margin:24px 0;text-align:center;">
    <a href="{source_url}" target="_blank" rel="noopener noreferrer">
      <img src="{img['url']}" alt="{title[:50]}" style="width:100%;max-height:400px;object-fit:cover;border-radius:12px;box-shadow:0 4px 12px rgba(0,0,0,0.1);">
    </a>
  </figure>
  
  <div style="margin:24px 0;padding:20px;background:#f8f9fa;border-radius:12px;">
    <p style="font-size:12px;color:#1976D2;margin:0 0 12px 0;font-weight:bold;">📖 English</p>
    {para_html_en}
  </div>
  
  <div style="margin:24px 0;padding:20px;background:linear-gradient(135deg,#e8f5e9 0%,#c8e6c9 100%);border-radius:12px;border-left:5px solid #4CAF50;">
    <p style="font-size:12px;color:#2E7D32;margin:0 0 12px 0;font-weight:bold;">💬 한글</p>
    {para_html_ko}
  </div>
  
  <div style="background:#fff8e1;border-radius:10px;padding:16px;margin:20px 0;text-align:center;">
    <p style="margin:0 0 8px 0;font-size:13px;color:#333;"><strong>{keyword_en}</strong> · {keyword_ko}</p>
    <a href="{product_url}" target="_blank" rel="noopener nofollow" style="display:inline-block;background:{btn_color};color:white;padding:10px 20px;border-radius:6px;text-decoration:none;font-size:13px;font-weight:bold;">🛒 {store}에서 보기</a>
  </div>
  
  <p style="font-size:12px;color:#888;margin-top:20px;">📎 Source: <a href="{source_url}" target="_blank" rel="noopener" style="color:#1976D2;">{domain}</a></p>
</section>''')
        
        return "\n".join(sections) if sections else self._build_no_content_message()
