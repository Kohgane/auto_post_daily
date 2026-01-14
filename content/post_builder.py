# -*- coding: utf-8 -*-
"""
풍성한 포스트 빌더 - 크롤링 기반 + 한글 번역
"""
import os
import logging
from datetime import datetime
from typing import List, Dict, Tuple
from urllib.parse import quote_plus

logger = logging.getLogger("post_builder")


def safe_translate(text: str) -> str:
    """안전한 번역 (번역 서비스 없으면 원문 반환)"""
    if not text or len(text.strip()) < 10:
        return text
    
    try:
        from services.translator import translate_text
        return translate_text(text, "ko")
    except ImportError: 
        logger.debug("Translator not available")
        return text
    except Exception as e:
        logger.debug(f"Translation error: {e}")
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
    
    def set_ai_images(self, images:  List[str]):
        self.ai_images = images or []
    
    def _get_best_image(self, article: Dict, fallback_idx: int = 0) -> str:
        if article.get("og_image"):
            return article["og_image"]
        if article.get("images"):
            return article["images"][0]
        if fallback_idx < len(self.ai_images):
            return self.ai_images[fallback_idx]
        return f"https://via.placeholder.com/800x400/4A90D9/FFFFFF?text={quote_plus(self.topic)}"
    
    def _split_sentences(self, text: str) -> List[str]:
        if not text:
            return []
        result = []
        current = ""
        for char in text: 
            current += char
            if char in ".!?" and len(current) > 20:
                result.append(current. strip())
                current = ""
        if current.strip():
            result.append(current.strip())
        return result
    
    def _extract_key_points(self) -> List[str]: 
        """크롤링한 기사에서 핵심 포인트 추출 + 번역"""
        points = []
        for art in self.articles[: 6]: 
            title = art.get("title", "")
            desc = art.get("description", "")
            
            if title and len(title) > 10:
                points.append(title[: 100])
            
            if desc and len(desc) > 30:
                first_sent = self._split_sentences(desc)
                if first_sent: 
                    points.append(first_sent[0][:150])
        
        # 중복 제거
        seen = set()
        unique_points = []
        for p in points:
            p_lower = p.lower()[:50]
            if p_lower not in seen:
                seen.add(p_lower)
                # 번역 적용
                translated = safe_translate(p)
                unique_points.append(translated)
        
        return unique_points[: 5]
    
    def _generate_intro_from_content(self) -> str:
        """크롤링 내용 기반 인트로 생성"""
        topic_name = self.topic.replace("-", " ").title()
        today = datetime.now().strftime("%Y년 %m월 %d일")
        
        article_count = len(self.articles)
        domains = list(set(art.get("domain", "") for art in self.articles[: 5] if art.get("domain")))
        
        if article_count > 0 and domains:
            source_text = ", ".join(domains[: 3])
            return f"{today} 기준, {source_text} 등에서 수집한 {article_count}개의 최신 {topic_name} 콘텐츠를 정리했습니다."
        else:
            return f"{today} 기준, {topic_name} 관련 최신 정보를 정리했습니다."
    
    def _generate_summary_from_content(self) -> str:
        """크롤링 내용 기반 요약 생성 + 번역"""
        all_texts = []
        for art in self.articles[: 5]:
            text = art.get("text", "")
            desc = art.get("description", "")
            if text: 
                all_texts.append(text[: 500])
            elif desc:
                all_texts.append(desc[:300])
        
        if not all_texts: 
            return ""
        
        combined = " ".join(all_texts)
        sentences = self._split_sentences(combined)
        good_sentences = [s for s in sentences if 30 < len(s) < 200][: 4]
        
        if good_sentences: 
            summary = " ".join(good_sentences)
        else:
            summary = combined[:400] + "..." if len(combined) > 400 else combined
        
        # 한글로 번역
        translated_summary = safe_translate(summary)
        return translated_summary
    
    def _build_hero_section(self) -> str:
        hero_img = self._get_best_image(self.articles[0] if self.articles else {}, 0)
        topic_name = self.topic.replace("-", " ").title()
        
        return f'''
<div class="hero-section" style="position: relative; margin-bottom: 30px;">
  <img src="{hero_img}" alt="{topic_name} featured image" 
       style="width: 100%; max-height: 500px; object-fit: cover; border-radius: 16px; box-shadow: 0 4px 20px rgba(0,0,0,0.15);">
  <div style="position: absolute; bottom: 20px; left: 20px; background: rgba(0,0,0,0.7); color: white; padding: 12px 24px; border-radius: 8px;">
    <h1 style="margin: 0; font-size: 28px;">{topic_name}</h1>
    <p style="margin: 5px 0 0 0; opacity: 0.9;">{datetime.now().strftime("%Y년 %m월 %d일")} 업데이트</p>
  </div>
</div>
'''
    
    def _build_intro(self) -> str:
        topic_name = self.topic.replace("-", " ").title()
        intro_text = self._generate_intro_from_content()
        key_points = self._extract_key_points()
        
        if key_points: 
            highlights_html = "<br>".join(f"• {p[:80]}" for p in key_points)
        else:
            highlights_html = "• 최신 트렌드 분석<br>• 전문가 인사이트<br>• 추천 콘텐츠"
        
        return f'''
<div class="intro-section" style="background: linear-gradient(135deg, #f5f7fa 0%, #e4e8eb 100%); padding: 25px; border-radius: 16px; margin-bottom: 30px;">
  <h2 style="margin-top: 0; color: #333;">📌 {topic_name} 하이라이트</h2>
  <p style="font-size: 16px; line-height: 1.8; color: #555; margin-bottom:  15px;">
    {intro_text}
  </p>
  <div style="background: white; padding: 15px; border-radius: 8px; font-size: 14px; line-height: 2; color: #666;">
    {highlights_html}
  </div>
</div>
'''
    
    def _build_toc(self) -> str:
        if len(self.articles) < 3:
            return ""
        
        toc_items = []
        for i, art in enumerate(self.articles[: 8]):
            title = art.get("title", f"섹션 {i+1}")[:50]
            # 제목 번역
            translated_title = safe_translate(title)
            anchor = f"section-{i+1}"
            toc_items.append(f'<li><a href="#{anchor}" style="color: #4A90D9; text-decoration: none;">{translated_title}</a></li>')
        
        return f'''
<div class="toc" style="background: #fafafa; padding:  20px; border-radius: 12px; margin-bottom: 30px; border-left: 4px solid #4A90D9;">
  <h3 style="margin-top: 0;">📋 목차</h3>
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
        sections = []
        image_count = 1
        
        for i, art in enumerate(self.articles[:10]):
            title = art.get("title", f"섹션 {i+1}")
            text = art.get("text", "")
            description = art.get("description", "")
            
            content = text[:1200] if text else description[: 500]
            if len(content) < 80:
                continue
            
            # 제목과 내용 번역
            translated_title = safe_translate(title)
            translated_content = safe_translate(content[: 800])
            
            sentences = self._split_sentences(translated_content)
            paragraphs = []
            current_para = []
            
            for sent in sentences:
                current_para.append(sent)
                if len(" ".join(current_para)) > 200:
                    paragraphs.append(" ".join(current_para))
                    current_para = []
            if current_para: 
                paragraphs.append(" ".join(current_para))
            
            para_html = "".join(f'<p style="font-size: 16px; line-height: 1.9; color: #333; margin-bottom: 15px;">{p}</p>' for p in paragraphs[: 4])
            
            img_html = ""
            if image_count < 6:
                img_src = self._get_best_image(art, image_count)
                img_html = f'''
<figure style="margin:  20px 0;">
  <img src="{img_src}" alt="{translated_title}" 
       style="width: 100%; max-height: 450px; object-fit: cover; border-radius: 12px; box-shadow: 0 2px 12px rgba(0,0,0,0.1);">
  <figcaption style="text-align: center; font-size: 13px; color: #888; margin-top:  8px;">{translated_title[: 60]}</figcaption>
</figure>
'''
                image_count += 1
            
            source_url = art.get("url", "")
            source_domain = art.get("domain", "")
            source_html = ""
            if source_url: 
                source_html = f'''
<p style="font-size: 12px; color: #999; margin-top: 15px; padding-top: 10px; border-top: 1px solid #eee;">
  📎 출처: <a href="{source_url}" target="_blank" rel="noopener noreferrer" style="color: #4A90D9;">{source_domain}</a>
</p>
'''
            
            anchor_id = f"section-{i+1}"
            sections.append(f'''
<section id="{anchor_id}" class="article-section" style="margin-bottom: 50px; padding-bottom: 30px; border-bottom:  1px solid #eee;">
  <h2 style="font-size: 24px; color: #222; border-left: 5px solid #4A90D9; padding-left: 15px; margin-bottom: 20px;">{translated_title}</h2>
  {img_html}
  {para_html}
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
            title = (prod.get("title") or "추천 제품")[: 60]
            translated_title = safe_translate(title)
            price = prod.get("price") or "가격 확인하기"
            image = prod.get("image") or f"https://via.placeholder.com/200x200/f0f0f0/999999?text=Product"
            buy_link = prod.get("buy_link") or prod.get("url") or self._get_search_link(title)
            
            domain = prod.get("domain", "")
            if "coupang" in domain:
                btn_text = "🛒 쿠팡에서 보기"
                btn_color = "#E4002B"
            elif "amazon" in domain: 
                btn_text = "🛒 아마존에서 보기"
                btn_color = "#FF9900"
            else: 
                btn_text = "🛒 구매하기"
                btn_color = "#4A90D9"
            
            cards.append(f'''
<div class="product-card" style="border:  1px solid #e8e8e8; border-radius: 16px; padding: 20px; margin:  15px 0; display: flex; gap: 20px; background: white; box-shadow: 0 2px 8px rgba(0,0,0,0.05);">
  <a href="{buy_link}" target="_blank" rel="noopener noreferrer nofollow" style="flex-shrink: 0;">
    <img src="{image}" alt="{translated_title}" style="width: 160px; height: 160px; object-fit: cover; border-radius: 12px;">
  </a>
  <div style="flex:  1; display: flex; flex-direction: column; justify-content: center;">
    <h4 style="margin: 0 0 10px 0; font-size:  18px; color: #222;">{translated_title}</h4>
    <p style="color: #E53935; font-weight: bold; font-size: 22px; margin: 5px 0;">{price}</p>
    <a href="{buy_link}" target="_blank" rel="noopener noreferrer nofollow" 
       style="display: inline-block; background: {btn_color}; color: white; padding: 12px 24px; border-radius: 8px; text-decoration: none; font-weight: bold; font-size: 14px; text-align: center; margin-top: 10px; max-width: 200px;">
      {btn_text}
    </a>
  </div>
</div>
''')
        
        return f'''
<section class="products-section" style="margin: 50px 0; padding: 30px; background: linear-gradient(135deg, #fff9f0 0%, #fff5e6 100%); border-radius: 20px;">
  <h2 style="font-size: 28px; text-align: center; margin-bottom: 10px;">🛍️ 추천 제품</h2>
  <p style="text-align: center; color: #888; margin-bottom:  25px; font-size: 14px;">※ 이 포스트에는 제휴 링크가 포함되어 있습니다.</p>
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
        query = queries.get(self.topic.lower().replace(" ", "-"), self.topic.replace(" ", "+"))
        
        return f'''
<section class="map-section" style="margin:  40px 0;">
  <h2 style="font-size: 24px; margin-bottom: 20px;">📍 관련 장소</h2>
  <div style="border-radius: 16px; overflow: hidden; box-shadow: 0 4px 20px rgba(0,0,0,0.1);">
    <iframe
      width="100%"
      height="400"
      style="border:  0;"
      loading="lazy"
      allowfullscreen
      referrerpolicy="no-referrer-when-downgrade"
      src="https://www.google.com/maps/embed/v1/search?key={self.maps_api_key}&q={query}&zoom=13">
    </iframe>
  </div>
</section>
'''
    
    def _build_korean_summary(self) -> str:
        """크롤링 내용 기반 한글 요약 (번역 적용)"""
        topic_name = self.topic.replace("-", " ").title()
        
        key_points = self._extract_key_points()
        summary_text = self._generate_summary_from_content()
        
        article_count = len(self.articles)
        product_count = len(self.products)
        domains = list(set(art.get("domain", "") for art in self.articles[:5] if art.get("domain")))
        
        if article_count > 0 and domains: 
            stats_text = f"오늘 {', '.join(domains[: 3])} 등에서 {article_count}개의 {topic_name} 관련 콘텐츠를 수집하여 정리했습니다."
        else:
            stats_text = f"오늘의 {topic_name} 트렌드를 정리했습니다."
        
        if product_count > 0:
            stats_text += f" {product_count}개의 추천 제품도 함께 소개해드렸습니다."
        
        if key_points: 
            points_html = f'''
<div style="margin: 15px 0;">
  <p style="font-size: 16px; margin-bottom: 10px; opacity: 0.9;">📌 주요 내용:</p>
  <ul style="margin: 0; padding-left: 20px; line-height: 1.8;">
    {"".join(f"<li>{p[: 80]}</li>" for p in key_points[: 4])}
  </ul>
</div>
'''
        else:
            points_html = ""
        
        if summary_text: 
            summary_html = f'<p style="font-size: 16px; line-height: 1.9; margin-top: 15px; opacity: 0.95;">{summary_text[: 500]}</p>'
        else:
            summary_html = ""
        
        return f'''
<section class="korean-summary" style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 35px; border-radius: 20px; margin: 50px 0; box-shadow: 0 10px 40px rgba(102, 126, 234, 0.3);">
  <h2 style="font-size: 26px; margin-bottom: 20px;">📝 요약</h2>
  <p style="font-size: 17px; line-height: 1.8; margin:  0;">{stats_text}</p>
  {points_html}
  {summary_html}
</section>
'''
    
    def _build_sources(self) -> str:
        if not self.articles:
            return ""
        
        sources = []
        seen = set()
        for art in self.articles[:12]:
            url = art.get("url")
            title = (art.get("title") or "")[:60]
            domain = art.get("domain", "")
            if url and url not in seen: 
                sources.append(f'<li style="margin-bottom: 8px;"><a href="{url}" target="_blank" rel="noopener" style="color: #4A90D9; text-decoration: none;">{title}</a> <span style="color:  #999;">({domain})</span></li>')
                seen.add(url)
        
        if not sources:
            return ""
        
        return f'''
<section class="sources-section" style="margin: 40px 0; padding: 25px; background: #f8f9fa; border-radius:  12px;">
  <h3 style="margin-top: 0; margin-bottom: 15px; color: #333;">📚 참고 자료 및 출처</h3>
  <ul style="margin: 0; padding-left: 20px; line-height: 1.8;">
    {"".join(sources)}
  </ul>
</section>
'''
    
    def _get_search_link(self, title: str) -> str:
        q = quote_plus(title)
        if self.region == "kr":
            return f"https://www.coupang.com/np/search?q={q}"
        return f"https://www.amazon.com/s? k={q}"
    
    def build(self) -> Tuple[str, str]:
        today = datetime.now().strftime("%Y-%m-%d")
        topic_name = self.topic.replace("-", " ").title()
        
        if self.articles and self.articles[0].get("title"):
            main_title = self.articles[0]["title"][:70]
            translated_main = safe_translate(main_title)
            title = f"{topic_name} - {translated_main} ({today})"
        else:
            title = f"{topic_name} Daily Update - {today}"
        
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
        
        parts.append(f'''
<footer style="text-align: center; padding: 30px; color: #999; font-size:  13px; border-top: 1px solid #eee; margin-top: 50px;">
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
    @media (max-width: 768px) {{
      .product-card {{ flex-direction: column ! important; text-align: center; }}
      .product-card img {{ width: 100% !important; max-width: 200px; margin: 0 auto; }}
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
        
        return title, html


def build_rich_post(topic: str, articles: List[Dict], products: List[Dict], ai_images: List[str] = None) -> Tuple[str, str]:
    builder = PostBuilder(topic, articles, products)
    if ai_images: 
        builder.set_ai_images(ai_images)
    return builder.build()
