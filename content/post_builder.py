# -*- coding: utf-8 -*-
"""
풍성한 포스트 빌더 - 동적 외부링크 + Blogger 수정
"""
import os
import random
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


TOPIC_COUPANG_KEYWORDS = {
    "self-improvement": "자기계발",
    "k-beauty": "K뷰티 화장품",
    "k-cafe": "카페 용품",
    "fashion": "패션",
    "book": "베스트셀러 도서",
    "music": "음악 앨범",
    "movie": "영화 굿즈",
    "blockchain": "비트코인 투자",
    "economy": "재테크 경제",
    "it-tech": "IT 가젯",
    "coffee": "원두 커피",
    "photo": "카메라 장비",
    "travel": "여행 용품",
    "living": "인테리어 홈데코",
    "health": "건강 영양제",
}

MAP_TOPICS = ["k-cafe", "coffee", "travel"]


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
        
        self._conclusion_en = ""
        self._conclusion_ko = ""
        self._topic_ko = ""
        self._article_images = {}
        self._article_subcategories = {}  # 각 기사의 서브카테고리
        
        self._collect_article_images()
        self._detect_article_subcategories()
    
    def _detect_article_subcategories(self):
        """각 기사의 서브카테고리 감지"""
        try:
            from config.topics import detect_subcategory
            for i, art in enumerate(self. articles):
                text = f"{art.get('title', '')} {art.get('text', '')} {art.get('description', '')}"
                subcat = detect_subcategory(self.topic, text)
                self._article_subcategories[i] = subcat
        except:
            pass
    
    def _get_article_product_link(self, article_index: int, use_amazon: bool = False) -> Tuple[str, str, str]:
        """기사 내용 기반 상품 링크 생성 - (url, store, keyword)"""
        subcat = self._article_subcategories.get(article_index, "")
        
        if subcat:
            try:
                from config.topics import get_subcategory_korean
                keyword_ko = get_subcategory_korean(subcat)
            except:
                keyword_ko = ""
            
            keyword_en = subcat.replace("_", " ").title()
        else:
            keyword_ko = TOPIC_COUPANG_KEYWORDS.get(self.topic.lower().replace(" ", "-"), self._get_topic_korean())
            keyword_en = self.topic.replace("-", " ").title()
        
        if use_amazon:
            url = f"https://www.amazon.com/s?k={quote_plus(keyword_en)}"
            return url, "Amazon", keyword_en
        else: 
            q = quote_plus(keyword_ko) if keyword_ko else quote_plus(self._get_topic_korean())
            url = f"https://www.coupang.com/np/search?q={q}"
            return url, "쿠팡", keyword_ko
    
    def _get_topic_korean(self) -> str:
        if self._topic_ko: 
            return self._topic_ko
        topic_key = self.topic.lower().replace(" ", "-")
        if topic_key in TOPIC_COUPANG_KEYWORDS: 
            self._topic_ko = TOPIC_COUPANG_KEYWORDS[topic_key]
        else:
            self._topic_ko = safe_translate(self.topic.replace("-", " ").title())
        return self._topic_ko
    
    def _collect_article_images(self):
        for i, art in enumerate(self.articles):
            images = []
            if art.get("og_image") and art["og_image"].startswith("http"):
                images.append(art["og_image"])
                if not self.featured_image:
                    self.featured_image = art["og_image"]
            for img in art.get("images", []):
                if img.startswith("http") and img not in images:
                    images.append(img)
                    if not self.featured_image: 
                        self.featured_image = img
            self._article_images[i] = {
                "images": images,
                "source_url": art.get("url", ""),
                "domain": art.get("domain", ""),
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
        return f"https://via.placeholder.com/1200x630/{color}/FFFFFF? text={quote_plus(self.topic)}"
    
    def _get_article_image(self, idx: int, img_idx: int = 0) -> Dict:
        if idx in self._article_images:
            images = self._article_images[idx]["images"]
            if img_idx < len(images):
                return {"url": images[img_idx], "source_url": self._article_images[idx]["source_url"]}
        if self.ai_images:
            return {"url": self.ai_images[idx % len(self.ai_images)], "source_url": ""}
        color = hashlib.md5(f"{self.topic}{idx}".encode()).hexdigest()[:6]
        return {"url": f"https://via.placeholder.com/800x450/{color}/FFFFFF?text=Image", "source_url":  ""}
    
    def _get_ai_image(self, idx: int) -> str:
        if idx < len(self.ai_images):
            return self.ai_images[idx]
        color = hashlib.md5(f"ai{idx}".encode()).hexdigest()[:6]
        return f"https://via.placeholder.com/800x450/{color}/FFFFFF?text=AI"
    
    def _get_product_link(self, keyword: str, use_amazon: bool = False) -> Tuple[str, str]: 
        if use_amazon:
            return f"https://www.amazon.com/s?k={quote_plus(keyword)}", "Amazon"
        topic_key = self.topic.lower().replace(" ", "-")
        kw_ko = TOPIC_COUPANG_KEYWORDS.get(topic_key, self._get_topic_korean())
        return f"https://www.coupang.com/np/search?q={quote_plus(kw_ko)}", "쿠팡"
    
    def _split_sentences(self, text:  str) -> List[str]:
        if not text:
            return []
        result, current = [], ""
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
        return " ".join(text.replace("\n", " ").split()).strip()
    
    def _generate_conclusion(self):
        if self._conclusion_en:
            return
        topic_name = self.topic.replace("-", " ").title()
        
        if self.articles:
            insights = []
            for art in self.articles[: 6]: 
                content = self._clean_text(art.get("description", "") or art.get("text", ""))
                if content: 
                    for s in self._split_sentences(content)[:2]:
                        if 50 < len(s) < 200:
                            insights.append(s)
                            break
            if insights:
                self._conclusion_en = " ".join(insights[: 4])[:800]
        
        if not self._conclusion_en:
            self._conclusion_en = f"Discover the latest {topic_name} trends, insights, and recommendations."
        
        self._conclusion_ko = safe_translate(self._conclusion_en)
        if self._conclusion_ko == self._conclusion_en:
            self._conclusion_ko = f"{self._get_topic_korean()}의 최신 트렌드와 인사이트를 확인해보세요."
    
    def _generate_title(self) -> Tuple[str, str]:
        self._generate_conclusion()
        sents = self._split_sentences(self._conclusion_en)
        if sents and len(sents[0]) > 20:
            words = sents[0].split()
            title_en = " ".join(words[:12]).rstrip(".,;:-") if len(words) > 12 else sents[0].rstrip(".,;:-")[:80]
        elif self.articles and self.articles[0].get("title"):
            title_en = self.articles[0]["title"][: 70]
        else: 
            title_en = self.topic.replace("-", " ").title()
        
        title_ko = safe_translate(title_en)
        return title_en, title_ko if title_ko != title_en else self._get_topic_korean()
    
    def _build_my_cafes_section(self) -> str:
        topic_key = self.topic.lower().replace(" ", "-")
        if "cafe" not in topic_key and "coffee" not in topic_key:
            return ""
        
        try:
            from config.my_places import get_random_cafes, get_cafe_count
            cafes = get_random_cafes(6)
            total = get_cafe_count()
        except Exception as e:
            logger.warning(f"Failed to load cafes: {e}")
            return ""
        
        if not cafes:
            return ""
        
        cards = []
        for cafe in cafes: 
            name = cafe.get("name", "카페")
            area = cafe.get("area", "")
            tags = cafe.get("tags", [])
            image = cafe.get("image") or (self.ai_images[random.randint(0, len(self.ai_images)-1)] if self.ai_images else "https://via.placeholder.com/300x200/8B4513/FFFFFF?text=Cafe")
            url = cafe.get("short_url") or cafe.get("full_url", "#")
            
            tags_html = "".join([
                f'<span style="background:#e3f2fd;color:#1976D2;padding:3px 8px;border-radius:10px;font-size:11px;margin-right:4px;">#{t}</span>'
                for t in tags[: 3]
            ])
            
            cards.append(f'''
<div style="border: 1px solid #e0e0e0;border-radius:16px;overflow:hidden;flex: 1;min-width:280px;max-width:350px;background: white;box-shadow:0 2px 8px rgba(0,0,0,0.08);">
  <a href="{url}" target="_blank" rel="noopener noreferrer" style="display:block;">
    <img src="{image}" alt="{name}" style="width:100%;height:180px;object-fit:cover;">
  </a>
  <div style="padding:16px;">
    <h3 style="margin: 0 0 6px 0;font-size:17px;color:#333;">{name}</h3>
    <p style="margin:0 0 10px 0;font-size:13px;color:#888;">📍 {area}</p>
    <div style="margin-bottom:14px;">{tags_html}</div>
    <a href="{url}" target="_blank" rel="noopener noreferrer"
       style="display: block;text-align:center;background:#03C75A;color: white;padding:10px;border-radius:8px;text-decoration:none;font-size:14px;font-weight:bold;">
      🗺️ 네이버 지도에서 보기
    </a>
  </div>
</div>
''')
        
        return f'''
<section style="margin: 50px 0;padding:32px;background: linear-gradient(135deg,#fff3e0 0%,#ffe0b2 100%);border-radius:20px;">
  <h2 style="font-size:24px;text-align:center;margin-bottom:8px;color:#333;">☕ My Saved Cafes</h2>
  <p style="text-align:center;color:#666;margin-bottom:8px;font-size:18px;">내가 저장한 카페</p>
  <p style="text-align:center;color:#888;margin-bottom: 28px;font-size:14px;">
    총 {total}개 카페 중 랜덤 추천 | Random picks from {total} saved cafes
  </p>
  <div style="display: flex;flex-wrap:wrap;gap:20px;justify-content:center;">
    {"".join(cards)}
  </div>
</section>
'''
    
    def _build_map_section(self) -> str:
        topic_key = self.topic.lower().replace(" ", "-")
        if topic_key not in MAP_TOPICS: 
            return ""
        
        search_query = quote_plus("서울 카페" if "cafe" in topic_key else self._get_topic_korean())
        
        return f'''
<section style="margin:40px 0;padding:28px;background:linear-gradient(135deg,#e8f5e9 0%,#c8e6c9 100%);border-radius:20px;">
  <h2 style="font-size:22px;margin-bottom:20px;color:#333;">🗺️ Explore on Map / 지도에서 탐색</h2>
  <div style="text-align:center;padding:30px;background: white;border-radius:14px;">
    <p style="font-size:16px;color:#555;margin-bottom: 20px;">Discover the best spots near you! </p>
    <p style="font-size:14px;color:#777;margin-bottom: 25px;">근처의 최고의 장소를 찾아보세요! </p>
    <div style="display: flex;flex-wrap:wrap;gap: 15px;justify-content:center;">
      <a href="https://www.google.com/maps/search/{search_query}" target="_blank" rel="noopener noreferrer"
         style="display:inline-block;background:#4285F4;color: white;padding:14px 28px;border-radius:10px;text-decoration:none;font-size:15px;font-weight:bold;">
        🗺️ Google Maps
      </a>
      <a href="https://map.naver.com/v5/search/{search_query}" target="_blank" rel="noopener noreferrer"
         style="display:inline-block;background:#03C75A;color:white;padding: 14px 28px;border-radius: 10px;text-decoration:none;font-size:15px;font-weight: bold;">
        🗺️ 네이버 지도
      </a>
      <a href="https://map.kakao.com/? q={search_query}" target="_blank" rel="noopener noreferrer"
         style="display:inline-block;background:#FEE500;color:#000;padding:14px 28px;border-radius:10px;text-decoration: none;font-size:15px;font-weight:bold;">
        🗺️ 카카오맵
      </a>
    </div>
  </div>
</section>
'''
    
    def _build_hero_section(self) -> str:
        img = self._get_article_image(0, 0)
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = self._get_topic_korean()
        source_url = img.get("source_url", "")
        
        # Blogger 호환:  <a> 태그로 감싸기
        return f'''
<div style="position:relative;margin-bottom:35px;">
  <a href="{source_url}" target="_blank" rel="noopener noreferrer" style="display: block;">
    <img src="{img['url']}" alt="{topic_name}" 
         style="width:100%;height: 500px;object-fit:cover;border-radius:20px;box-shadow:0 6px 25px rgba(0,0,0,0.15);cursor:pointer;">
  </a>
  <div style="position:absolute;bottom:30px;left:30px;background: rgba(0,0,0,0.85);color:white;padding:22px 32px;border-radius:14px;max-width:85%;">
    <h1 style="margin: 0;font-size:30px;line-height:1.3;">{topic_name}</h1>
    <p style="margin:10px 0 0 0;font-size:17px;opacity:0.9;">{topic_ko}</p>
  </div>
</div>
'''
    
    def _build_intro(self) -> str:
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = self._get_topic_korean()
        count = len(self.articles)
        
        # 서브카테고리 요약
        subcats = list(set(self._article_subcategories.values()))
        subcats = [s for s in subcats if s]
        subcat_text = ""
        if subcats:
            try:
                from config.topics import get_subcategory_korean
                subcat_names = [get_subcategory_korean(s) or s for s in subcats[: 5]]
                subcat_text = f"<br>📂 카테고리: {', '.join(subcat_names)}"
            except: 
                pass
        
        intro_en = f"Welcome!  Today's {topic_name} digest brings you {count} curated articles. Explore the latest trends and insights!"
        intro_ko = safe_translate(intro_en)
        
        highlights = "<br>".join([f"✦ {a.get('title', '')[: 70]}" for a in self.articles[:6] if a.get('title')]) or f"✦ {topic_name} 최신 업데이트"
        
        return f'''
<div style="background:linear-gradient(135deg,#f8f9fa 0%,#e9ecef 100%);padding:32px;border-radius:20px;margin-bottom:40px;">
  <h2 style="margin-top:0;color:#222;font-size: 26px;margin-bottom:24px;">📌 {topic_name} Daily Digest</h2>
  <div style="background: white;padding:22px;border-radius:14px;margin-bottom:20px;">
    <p style="font-size: 16px;line-height:2.0;color:#333;margin: 0;">{intro_en}</p>
  </div>
  <div style="background:linear-gradient(135deg,#e3f2fd 0%,#bbdefb 100%);padding:20px 24px;border-radius:12px;border-left:5px solid #1976D2;margin-bottom:20px;">
    <p style="font-size:15px;line-height:1.9;color:#333;margin:0;">💬 <strong>한국어: </strong> {intro_ko}</p>
  </div>
  <div style="background:white;padding: 22px;border-radius:14px;">
    <p style="font-size: 14px;color:#555;margin:0 0 14px 0;font-weight:bold;">📰 Today's Coverage ({count} articles){subcat_text}</p>
    <div style="font-size:15px;line-height:2.1;color:#444;">{highlights}</div>
  </div>
</div>
'''
    
    def _build_toc(self) -> str:
        if len(self.articles) < 3:
            return ""
        items = []
        for i, a in enumerate(self.articles[: 12]):
            if a.get("title"):
                subcat = self._article_subcategories.get(i, "")
                subcat_badge = ""
                if subcat:
                    try:
                        from config.topics import get_subcategory_korean
                        subcat_name = get_subcategory_korean(subcat) or subcat
                        subcat_badge = f' <span style="background:#fff3e0;color:#e65100;padding: 2px 6px;border-radius:4px;font-size:11px;">{subcat_name}</span>'
                    except:
                        pass
                items.append(f'<li style="margin-bottom:12px;"><a href="#section-{i+1}" style="color:#1976D2;text-decoration:underline;font-size:15px;">{a.get("title", "")[:70]}</a>{subcat_badge}</li>')
        
        return f'''
<div style="background:#fafafa;padding: 26px;border-radius:16px;margin-bottom:40px;border-left:6px solid #1976D2;">
  <h3 style="margin-top:0;font-size:20px;color:#333;">📋 Table of Contents</h3>
  <ol style="margin: 0;padding-left:24px;line-height:1.5;">{"".join(items)}</ol>
</div>
'''
    
    def _build_adsense(self) -> str:
        if not (self.adsense_client and self.adsense_slot):
            return ""
        return f'''
<div style="margin: 35px 0;text-align:center;min-height:100px;">
<ins class="adsbygoogle" style="display:block" data-ad-client="{self.adsense_client}" data-ad-slot="{self.adsense_slot}" data-ad-format="auto" data-full-width-responsive="true"></ins>
<script>(adsbygoogle=window.adsbygoogle||[]).push({{}});</script>
</div>
'''
    
    def _build_article_sections(self) -> str:
        if not self.articles:
            return self._build_no_content_message()
        
        sections = []
        for i, art in enumerate(self.articles[: 12]):
            title = art.get("title", f"Section {i+1}")
            text_en = self._clean_text(art.get("text", "") or art.get("description", ""))
            source_url = art.get("url", "")
            domain = art.get("domain", "Source")
            
            if len(text_en) < 50:
                continue
            
            # 서브카테고리 배지
            subcat = self._article_subcategories.get(i, "")
            subcat_badge = ""
            if subcat:
                try:
                    from config.topics import get_subcategory_korean
                    subcat_name = get_subcategory_korean(subcat) or subcat
                    subcat_badge = f'<span style="background:#fff3e0;color:#e65100;padding:4px 10px;border-radius:6px;font-size:12px;margin-left:10px;">{subcat_name}</span>'
                except: 
                    pass
            
            # 본문
            paragraphs = []
            current = []
            for sent in self._split_sentences(text_en):
                current.append(sent)
                if len(" ".join(current)) > 200:
                    paragraphs.append(" ".join(current))
                    current = []
            if current:
                paragraphs.append(" ".join(current))
            
            para_html = "".join([f'<p style="font-size:16px;line-height:2.1;color:#333;margin-bottom:20px;text-align:justify;">{p}</p>' for p in paragraphs[: 10] if len(p) > 30])
            
            text_ko = safe_translate(" ".join(paragraphs[: 8]))
            if text_ko == " ".join(paragraphs[:8]):
                text_ko = f"이 섹션에서는 {self._get_topic_korean()} 관련 내용을 다룹니다."
            
            ko_para_html = "".join([f'<p style="font-size:15px;line-height:2.0;color:#333;margin-bottom:18px;">{p}</p>' for p in self._split_sentences(text_ko)[:10] if len(p) > 20])
            
            # 이미지 - Blogger 호환 (a 태그로 감싸기)
            img = self._get_article_image(i, 0)
            
            # 동적 외부링크
            use_amazon = (i % 2 == 1)
            product_url, store, keyword = self._get_article_product_link(i, use_amazon)
            btn_color = "#FF9900" if use_amazon else "#E4002B"
            
            sections.append(f'''
<section id="section-{i+1}" style="margin-bottom:60px;padding-bottom:40px;border-bottom:3px solid #e8e8e8;">
  <h2 style="font-size:24px;color:#222;border-left:6px solid #1976D2;padding-left:20px;margin-bottom:28px;line-height:1.4;">
    {title}{subcat_badge}
  </h2>
  
  <figure style="margin: 28px 0;text-align:center;">
    <a href="{source_url}" target="_blank" rel="noopener noreferrer" style="display: block;">
      <img src="{img['url']}" alt="{title[: 50]}" style="width:100%;height:400px;object-fit:cover;border-radius:16px;box-shadow:0 4px 18px rgba(0,0,0,0.12);cursor:pointer;">
    </a>
    <figcaption style="text-align:center;font-size:13px;color:#666;margin-top: 12px;">📎 Click to read at {domain}</figcaption>
  </figure>
  
  <div style="margin: 28px 0;">
    <p style="font-size: 12px;color:#1976D2;margin: 0 0 16px 0;font-weight:bold;">📖 Original (English)</p>
    {para_html}
  </div>
  
  <div style="background: linear-gradient(135deg,#e8f5e9 0%,#c8e6c9 100%);border-left:6px solid #4CAF50;padding: 24px 28px;margin: 28px 0;border-radius:0 16px 16px 0;">
    <p style="font-size:13px;color:#2E7D32;margin:0 0 16px 0;font-weight:bold;">💬 한글 번역</p>
    {ko_para_html}
  </div>
  
  <div style="background:linear-gradient(135deg,#fff8e1 0%,#ffecb3 100%);border-radius:12px;padding:20px;margin:24px 0;display:flex;align-items:center;gap:20px;flex-wrap:wrap;">
    <div style="flex:1;min-width:200px;">
      <p style="margin:0 0 8px 0;font-size:13px;color:#666;">🛍️ Related:  {keyword}</p>
      <a href="{product_url}" target="_blank" rel="noopener noreferrer nofollow"
         style="display:inline-block;background:{btn_color};color:white;padding: 12px 24px;border-radius:8px;text-decoration:none;font-size:14px;font-weight:bold;">
        🛒 Shop on {store}
      </a>
    </div>
  </div>
  
  <p style="font-size:13px;color:#777;margin-top: 24px;padding-top:18px;border-top:2px solid #e0e0e0;">
    📎 Source: <a href="{source_url}" target="_blank" rel="noopener" style="color:#1976D2;text-decoration:underline;">{domain}</a>
  </p>
</section>
''')
        
        return "\n".join(sections)
    
    def _build_no_content_message(self) -> str:
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = self._get_topic_korean()
        
        ai_gallery = ""
        if self.ai_images: 
            imgs = "".join([
                f'<div style="flex:1;min-width:280px;max-width:400px;margin:10px;"><img src="{img}" alt="{topic_name} {i+1}" style="width:100%;height:220px;object-fit:cover;border-radius:14px;box-shadow:0 3px 12px rgba(0,0,0,0.15);" onerror="this. style.display=\'none\'"><p style="text-align:center;font-size:13px;color:#666;margin-top: 10px;">🎨 {topic_name} #{i+1}</p></div>'
                for i, img in enumerate(self.ai_images[: 6])
            ])
            ai_gallery = f'<div style="margin:35px 0;"><h3 style="text-align:center;color:#444;font-size:22px;margin-bottom:25px;">🎨 AI Generated Images</h3><div style="display:flex;flex-wrap: wrap;justify-content:center;gap:20px;">{imgs}</div></div>'
        
        link_coupang, _ = self._get_product_link("", False)
        link_amazon, _ = self._get_product_link(topic_name, True)
        
        return f'''
<section style="padding:50px 30px;background: linear-gradient(135deg,#f5f5f5 0%,#e8e8e8 100%);border-radius:20px;margin: 40px 0;">
  <h2 style="text-align:center;color:#444;font-size: 28px;margin-bottom:15px;">🔥 {topic_name}</h2>
  <h3 style="text-align:center;color:#666;font-size:20px;margin-bottom: 30px;">{topic_ko}</h3>
  <p style="text-align:center;color:#666;font-size:16px;margin: 20px auto;max-width:600px;">
    We're curating the best content for you. Explore AI visuals and products below! 
  </p>
  {ai_gallery}
  <div style="text-align:center;margin-top:35px;">
    <a href="{link_coupang}" target="_blank" rel="noopener noreferrer nofollow" style="display:inline-block;background:#E4002B;color:white;padding: 16px 32px;border-radius:10px;text-decoration:none;margin: 10px;font-size:16px;font-weight:bold;">🛒 쿠팡에서 보기</a>
    <a href="{link_amazon}" target="_blank" rel="noopener noreferrer nofollow" style="display:inline-block;background:#FF9900;color: white;padding:16px 32px;border-radius:10px;text-decoration:none;margin: 10px;font-size:16px;font-weight:bold;">🛒 Amazon</a>
  </div>
</section>
'''
    
    def _build_product_section(self) -> str:
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = self._get_topic_korean()
        
        # 다양한 서브카테고리 제품 표시
        subcats = list(set(self._article_subcategories.values()))
        subcats = [s for s in subcats if s][: 6]
        
        cards = []
        for i in range(6):
            use_amazon = (i % 2 == 1)
            
            if i < len(subcats):
                subcat = subcats[i]
                try:
                    from config.topics import get_subcategory_korean
                    keyword_ko = get_subcategory_korean(subcat) or topic_ko
                    keyword_en = subcat.replace("_", " ").title()
                except:
                    keyword_ko = topic_ko
                    keyword_en = topic_name
            else:
                keyword_ko = topic_ko
                keyword_en = topic_name
            
            if use_amazon: 
                link = f"https://www.amazon.com/s?k={quote_plus(keyword_en)}"
                store = "Amazon"
            else:
                link = f"https://www.coupang.com/np/search?q={quote_plus(keyword_ko)}"
                store = "쿠팡"
            
            img = self.ai_images[i] if i < len(self.ai_images) else f"https://via.placeholder.com/200x160/{hashlib.md5(f'p{i}'.encode()).hexdigest()[:6]}/FFFFFF?text=Product"
            btn_color = "#FF9900" if use_amazon else "#E4002B"
            
            cards.append(f'''
<div style="border:1px solid #e0e0e0;border-radius:16px;padding:20px;flex:1;min-width:200px;max-width:260px;background:white;text-align:center;">
  <a href="{link}" target="_blank" rel="noopener noreferrer nofollow" style="display: block;">
    <img src="{img}" alt="{keyword_ko}" style="width: 100%;height:160px;object-fit:cover;border-radius:12px;margin-bottom:14px;">
  </a>
  <p style="margin:0 0 6px 0;font-size:14px;font-weight:bold;color:#333;">{keyword_en}</p>
  <p style="margin:0 0 12px 0;font-size:13px;color:#666;">{keyword_ko}</p>
  <a href="{link}" target="_blank" rel="noopener noreferrer nofollow" style="display:inline-block;background:{btn_color};color:white;padding: 10px 20px;border-radius:8px;text-decoration:none;font-size:13px;font-weight:bold;">🛒 {store}</a>
</div>
''')
        
        return f'''
<section style="margin:55px 0;padding:32px;background:linear-gradient(135deg,#e3f2fd 0%,#bbdefb 100%);border-radius:20px;">
  <h2 style="font-size:24px;text-align:center;margin-bottom:14px;color:#333;">🛍️ Recommended Products / 추천 제품</h2>
  <p style="text-align:center;color:#555;margin-bottom:26px;font-size:14px;">Shop on 쿠팡 & Amazon</p>
  <div style="display: flex;flex-wrap:wrap;gap:20px;justify-content:center;">{"".join(cards)}</div>
</section>
'''
    
    def _build_conclusion_section(self) -> str:
        self._generate_conclusion()
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = self._get_topic_korean()
        count = len(self.articles)
        
        return f'''
<section style="margin:55px 0;">
  <div style="background:linear-gradient(135deg,#1a1a2e 0%,#16213e 100%);color:white;padding: 36px;border-radius:20px;margin-bottom:24px;">
    <h2 style="font-size:24px;margin-bottom:18px;">📌 Conclusion & Summary</h2>
    <p style="font-size: 14px;margin-bottom:18px;opacity:0.85;">Today:  {count} articles on {topic_name}</p>
    <p style="font-size:16px;line-height:2.0;margin: 0;">{self._conclusion_en}</p>
  </div>
  <div style="background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);color:white;padding: 36px;border-radius:20px;">
    <h2 style="font-size:24px;margin-bottom:18px;">📝 결론 및 요약</h2>
    <p style="font-size:14px;margin-bottom:18px;opacity:0.85;">오늘:  {topic_ko} {count}개 기사</p>
    <p style="font-size:16px;line-height:2.0;margin:0;">{self._conclusion_ko}</p>
  </div>
</section>
'''
    
    def _build_sources(self) -> str:
        if not self.articles:
            return ""
        seen = set()
        items = []
        for art in self.articles[: 12]:
            url = art.get("url")
            title = (art.get("title") or "")[: 60]
            domain = art.get("domain", "")
            if url and url not in seen: 
                items.append(f'<li style="margin-bottom:10px;"><a href="{url}" target="_blank" rel="noopener" style="color:#1976D2;text-decoration:underline;font-size:15px;">{title}</a> <span style="color:#888;font-size:12px;">({domain})</span></li>')
                seen.add(url)
        if not items:
            return ""
        return f'''
<section style="margin:50px 0;padding:28px;background:#f5f5f5;border-radius:16px;">
  <h3 style="margin-top:0;font-size:19px;color:#333;">📚 References / 참고 자료</h3>
  <ul style="margin:0;padding-left:24px;line-height:1.7;">{"".join(items)}</ul>
</section>
'''
    
    def build(self) -> Tuple[str, str]:
        self._generate_conclusion()
        title_en, title_ko = self._generate_title()
        final_title = f"{title_en} / {title_ko}"
        featured_img = self.get_featured_image()
        topic_name = self.topic.replace("-", " ").title()
        
        parts = [
            self._build_hero_section(),
            self._build_intro(),
            self._build_my_cafes_section(),
            self._build_map_section(),
            self._build_toc(),
            self._build_adsense(),
            self._build_article_sections(),
            self._build_adsense(),
            self._build_product_section(),
            self._build_adsense(),
            self._build_conclusion_section(),
            self._build_sources(),
            f'<footer style="text-align:center;padding: 32px;color:#888;font-size: 13px;border-top:2px solid #e0e0e0;margin-top:50px;"><p style="margin:6px 0;">AI Generated Content / AI 자동 생성</p><p style="margin: 6px 0;">© {datetime.now().year} Auto Post Daily</p></footer>'
        ]
        
        html = f'''<! DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="description" content="{topic_name} - {title_en[: 100]}">
  <meta property="og:title" content="{final_title[: 60]}">
  <meta property="og: description" content="{self._conclusion_en[: 150]}">
  <meta property="og: image" content="{featured_img}">
  <meta property="og:type" content="article">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:image" content="{featured_img}">
  <title>{final_title}</title>
  <style>
    *{{box-sizing: border-box}}body{{margin:0;padding: 0}}img{{max-width:100%;height:auto}}a{{text-decoration: none}}
    article{{max-width:1350px;width:100%;margin:0 auto;padding:30px 40px}}
    @media(max-width:767px){{article{{padding: 18px}}div[style*="display:flex"]{{flex-direction:column! important}}}}
  </style>
</head>
<body style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Arial,sans-serif;color:#333;background:#fff;">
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
