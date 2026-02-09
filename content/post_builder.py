# -*- coding: utf-8 -*-
"""
포스트 빌더 - 품질 개선 버전
- filler 문장 제거
- AI 이미지 우선 사용
- 서론/본론/결론 구조화
"""
import random
import hashlib
import os
import re
import json
import logging    
import requests
from typing import Dict, List, Tuple, Optional
from urllib.parse import quote_plus
from datetime import datetime

logger = logging.getLogger(__name__)

# 번역 모듈 import
TRANSLATOR_AVAILABLE = False

def _dummy_translate(text, max_length=2000, topic="", depth_info=None):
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
    "fitness": "피트니스 용품",
    "parenting": "육아 용품",
    "pets": "반려동물 용품",
    "food": "요리 도구",
    "gaming": "게이밍 기어",
}


class PostBuilder:
    def __init__(self, topic: str, articles: List[Dict], products: List[Dict], ai_images: List[str] = None):
        self.topic = topic
        self.articles = articles or []
        self.products = products or []
        self.ai_images = []
        self.featured_image = ""
        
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
        
        logger.info(f"PostBuilder: {len(self.articles)} articles, {len(self.ai_images)} AI images, translator={TRANSLATOR_AVAILABLE}")

    def _analyze_articles(self):
        try:
            from config.topics import extract_brands_from_text, extract_detailed_product, detect_gender_from_text
            for i, art in enumerate(self.articles):
                text = f"{art.get('title', '')} {art.get('text', '')} {art.get('description', '')}"
                brands = extract_brands_from_text(text)
                if brands:
                    self._article_brands[i] = brands[0]
                product_ko, gender = extract_detailed_product(self.topic, text)
                if product_ko:
                    self._article_products[i] = product_ko
                detected_gender = detect_gender_from_text(text)
                self._article_genders[i] = gender if gender else detected_gender
        except Exception as e:
            logger.debug(f"Article analysis: {e}")


    def _get_default_product_link(self, article_index: int, use_amazon: bool) -> Tuple[str, str, str, str]:
        """기본 제품 링크"""
        topic_ko = self._get_topic_korean()
        topic_en = self.topic.replace("-", " ").title()
        
        if use_amazon:
            return f"https://www.amazon.com/s?k={quote_plus(topic_en)}", "Amazon", topic_ko, topic_en
        else:
            return f"https://www.coupang.com/np/search?q={quote_plus(topic_ko)}", "쿠팡", topic_ko, topic_en

    def _korean_to_english_keyword(self, korean: str) -> str:
        """한글 키워드를 영어로 변환 (아마존용)"""
        korean_to_english = {
            "영화": "Movie", "포스터": "Poster", "블루레이": "Blu-ray",
            "홈시어터": "Home Theater", "프로젝터": "Projector",
            "헤드폰": "Headphones", "이어폰": "Earbuds", "스피커": "Speaker",
            "앨범": "Album", "LP": "Vinyl Record",
            "도서": "Book", "책": "Book", "베스트셀러": "Bestseller",
            "스마트폰": "Smartphone", "노트북": "Laptop", "태블릿": "Tablet",
            "게임": "Game", "게이밍": "Gaming", "콘솔": "Console",
            "의류": "Clothing", "가방": "Bag", "신발": "Shoes",
            "추천": "Best", "인기": "Popular",
        }
        
        if korean in korean_to_english:
            return korean_to_english[korean]
        
        for ko, en in korean_to_english.items():
            if ko in korean:
                return en
        
        topic_key = self.topic.lower().replace(" ", "-")
        defaults = {
            "movie": "Movie", "music": "Music", "book": "Book",
            "it-tech": "Tech", "gaming": "Gaming", "fashion": "Fashion",
        }
        return defaults.get(topic_key, "Best Sellers")

    def _get_topic_korean(self) -> str:
        if self._topic_ko:
            return self._topic_ko
        topic_key = self.topic.lower().replace(" ", "-")
        if topic_key in TOPIC_COUPANG_KEYWORDS:
            self._topic_ko = TOPIC_COUPANG_KEYWORDS[topic_key]
        else:
            self._topic_ko = self.topic.replace("-", " ").title()
        return self._topic_ko

    def _collect_article_images(self):
        for i, art in enumerate(self.articles):
            images = []
            if art.get("og_image") and str(art["og_image"]).startswith("http"):
                images.append(art["og_image"])
                if not self.featured_image:
                    self.featured_image = art["og_image"]
            for img in art.get("images", []):
                if img and str(img).startswith("http") and img not in images:
                    images.append(img)
            self._article_images[i] = {"images": images, "source_url": art.get("url", ""), "domain": art.get("domain", "")}

    def get_featured_image(self) -> str:
        if self.featured_image:
            return self.featured_image
        if self.ai_images:
            return self.ai_images[0]
        return f"https://via.placeholder.com/1200x630/333333/FFFFFF?text={quote_plus(self.topic)}"

    def _get_article_image(self, idx: int, img_idx: int = 0) -> Dict:
        if idx in self._article_images:
            images = self._article_images[idx]["images"]
            if img_idx < len(images):
                return {"url": images[img_idx], "source_url": self._article_images[idx]["source_url"]}
        # 🔥 AI 이미지 우선 사용
        if self.ai_images:
            return {"url": self.ai_images[idx % len(self.ai_images)], "source_url": ""}
        return {"url": f"https://via.placeholder.com/800x450/666666/FFFFFF?text=Image", "source_url": ""}

    def _split_sentences(self, text: str) -> List[str]:
        if not text:
            return []
        result, current = [], ""
        for char in text:
            current += char
            if char in ".!?" and len(current) > 20:
                result.append(current.strip())
                current = ""
        if current.strip():
            result.append(current.strip())
        return result

    def _clean_text(self, text: str) -> str:
        if not text:
            return ""
        return " ".join(str(text).replace("\n", " ").split()).strip()

    def _generate_conclusion(self):
        """결론 생성 - GPT 사용하여 실제 요약 생성"""
        if self._conclusion_en:
            return
        
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = self._get_topic_korean()
        
        # 기사 제목들 수집
        titles = [art.get("title", "")[:60] for art in self.articles[:6] if art.get("title")]
        
        if titles:
            # GPT로 요약 생성 시도
            try:
                import openai
                api_key = os.getenv("OPENAI_API_KEY", "")
                if api_key:
                    client = openai.OpenAI(api_key=api_key)
                    
                    titles_text = "\n".join([f"- {t}" for t in titles])
                    prompt = f"""다음은 오늘의 {topic_name} 관련 기사 제목들입니다:

{titles_text}

위 내용을 바탕으로:
1. 영어 요약 (2-3문장, 핵심 트렌드 위주)
2. 한글 요약 (2-3문장, 자연스럽게)

형식:
EN: [영어 요약]
KO: [한글 요약]"""

                    response = client.chat.completions.create(
                        model="gpt-4o-mini",
                        messages=[
                            {"role": "system", "content": "You are a content summarizer. Be concise and insightful."},
                            {"role": "user", "content": prompt}
                        ],
                        temperature=0.7,
                        max_tokens=300,
                    )
                    
                    result = response.choices[0].message.content.strip()
                    
                    # 파싱
                    if "EN:" in result and "KO:" in result:
                        parts = result.split("KO:")
                        self._conclusion_en = parts[0].replace("EN:", "").strip()
                        self._conclusion_ko = parts[1].strip()
                        logger.info(f"GPT conclusion generated: EN={len(self._conclusion_en)}, KO={len(self._conclusion_ko)}")
                        return
                        
            except Exception as e:
                logger.warning(f"GPT conclusion failed: {e}")
        
        # GPT 실패 시 기본값
        self._conclusion_en = f"Today we covered {len(self.articles)} articles about {topic_name}. Stay updated with the latest trends and insights."
        self._conclusion_ko = f"오늘 {topic_ko} 관련 {len(self.articles)}개의 기사를 다뤘습니다. 최신 트렌���와 인사이트를 확인해보세요."

    def _generate_title(self) -> Tuple[str, str]:
        """제목 생성 - 음악/영화는 '리뷰' 추가"""
        self._generate_conclusion()
        topic_key = self.topic.lower().replace(" ", "-")
        
        if self.articles and ("movie" in topic_key or "music" in topic_key):
            art = self.articles[0]
            movie_title = art.get("movie_title", "")
            movie_title_en = art.get("movie_title_en", "")
            artist = art.get("artist", "")
            song_title = art.get("song_title", "")
            year = art.get("year", "")
            
            if movie_title:
                year_str = f" ({year})" if year else ""
                title_en = f"{movie_title_en or movie_title}{year_str} Review"
                title_ko = translate_title(movie_title_en or movie_title)
                if title_ko and title_ko != title_en:
                    title_ko = f"{title_ko}{year_str} 리뷰"
                else:
                    title_ko = f"{movie_title}{year_str} 리뷰"
                return title_en, title_ko
                
            elif artist and song_title:
                title_en = f"{artist} - {song_title} Review"
                title_ko = f"{artist} - {song_title} 리뷰"
                return title_en, title_ko
                
            elif artist:
                title_en = f"{artist} Music Review"
                title_ko = f"{artist} 음악 리뷰"
                return title_en, title_ko
        
        if self.articles and self.articles[0].get("title"):
            raw_title = str(self.articles[0]["title"])
            title_en = raw_title[:60].rstrip(".,;:-")
        else:
            title_en = f"{self.topic.replace('-', ' ').title()} Daily"
        title_ko = translate_title(title_en)
        return title_en, title_ko
        
    def _get_brand_badge(self, article_index: int) -> str:
        brand_info = self._article_brands.get(article_index)
        product = self._article_products.get(article_index, "")
        badges = []
        if brand_info:
            _, brand_ko, _ = brand_info
            badges.append(f'<span style="background:#1a1a2e;color:#fff;padding:4px 10px;border-radius:6px;font-size:12px;margin-right:6px;">🏷️ {brand_ko}</span>')
        if product:
            badges.append(f'<span style="background:#fff3e0;color:#e65100;padding:4px 10px;border-radius:6px;font-size:12px;">📦 {product}</span>')
        return "".join(badges)
        
    def _build_intro(self) -> str:
        """서론 - 명시적 구조화"""
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = self._get_topic_korean()
        count = len(self.articles)
        
        # 오늘의 하이라이트 (기사 제목 3개)
        highlights = []
        for a in self.articles[:3]:
            if a.get('title'):
                highlights.append(f"• {str(a.get('title', ''))[:50]}")
        highlights_text = "<br>".join(highlights) if highlights else f"• {topic_name} 최신 트렌드"
        
        return f'''
<div style="background:linear-gradient(135deg,#f8f9fa 0%,#e9ecef 100%);padding:32px;border-radius:20px;margin-bottom:40px;">
  <h2 style="margin-top:0;color:#222;font-size:26px;margin-bottom:10px;">📌 서론 / Introduction</h2>
  <p style="font-size:14px;color:#666;margin-bottom:20px;">오늘의 {topic_ko} 다이제스트</p>
  
  <div style="background:white;padding:22px;border-radius:14px;margin-bottom:20px;">
    <p style="font-size:16px;line-height:1.8;color:#333;margin:0;">
      Welcome to today's <strong>{topic_name}</strong> digest! We've curated <strong>{count} articles</strong> covering the latest trends, news, and insights.
    </p>
  </div>
  
  <div style="background:linear-gradient(135deg,#e3f2fd 0%,#bbdefb 100%);padding:20px 24px;border-radius:12px;border-left:5px solid #1976D2;margin-bottom:20px;">
    <p style="font-size:15px;line-height:1.9;color:#333;margin:0;">
      💬 오늘의 <strong>{topic_ko}</strong> 다이제스트에 오신 것을 환영합니다! 최신 트렌드와 뉴스, 인사이트를 담은 <strong>{count}개의 기사</strong>를 엄선했습니다.
    </p>
  </div>
  
  <div style="background:white;padding:22px;border-radius:14px;">
    <p style="font-size:14px;color:#555;margin:0 0 14px 0;font-weight:bold;">📰 오늘의 하이라이트 / Today's Highlights</p>
    <div style="font-size:14px;line-height:2.0;color:#444;">{highlights_text}</div>
  </div>
</div>'''

    def _build_toc(self) -> str:
        if len(self.articles) < 3:
            return ""
        items = []
        for i, a in enumerate(self.articles[:12]):
            if a.get("title"):
                items.append(f'<li style="margin-bottom:12px;"><a href="#section-{i+1}" style="color:#1976D2;text-decoration:underline;font-size:15px;">{str(a.get("title", ""))[:60]}</a></li>')
        if not items:
            return ""
        return f'''
<div style="background:#fafafa;padding:26px;border-radius:16px;margin-bottom:40px;border-left:6px solid #1976D2;">
  <h3 style="margin-top:0;font-size:20px;color:#333;">📋 목차 / Table of Contents</h3>
  <ol style="margin:0;padding-left:24px;line-height:1.8;">{"".join(items)}</ol>
</div>'''

    def _build_main_content_header(self) -> str:
        """본론 시작 헤더"""
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = self._get_topic_korean()
        
        return f'''
<div style="background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);padding:20px 30px;border-radius:16px;margin-bottom:30px;text-align:center;">
  <h2 style="margin:0;color:white;font-size:24px;">📝 본론 / Main Content</h2>
  <p style="margin:10px 0 0 0;color:rgba(255,255,255,0.9);font-size:14px;">{topic_name} · {topic_ko}</p>
</div>'''

    def _build_adsense(self) -> str:
        if not (self.adsense_client and self.adsense_slot):
            return ""
        return f'<div style="margin:35px 0;text-align:center;min-height:100px;"><ins class="adsbygoogle" style="display:block" data-ad-client="{self.adsense_client}" data-ad-slot="{self.adsense_slot}" data-ad-format="auto" data-full-width-responsive="true"></ins><script>(adsbygoogle = window.adsbygoogle || []).push({{}});</script></div>'

    def _generate_insight_html(self, article: dict, index: int) -> str:
        """Insight 섹션 HTML 생성"""
        topic_ko = self._get_topic_korean()
        title = article.get("title", "")
        
        # 간단한 인사이트 (API 호출 최소화)
        insight_title = f"💡 Insight"
        insight_text = f"이 기사에서 주목할 점은 {topic_ko} 분야의 최신 동향을 보여준다는 것입니다. 표면적인 정보를 넘어 깊이 있는 시각으로 바라보세요."
        insight_action = "관련 정보를 더 찾아보고, 실제 적용할 점을 생각해보세요."
        
        return f'''
<div style="background:linear-gradient(135deg,#f8f9fa,#e9ecef);padding:20px;border-radius:12px;margin:20px 0;border-left:4px solid #667eea;">
  <h4 style="margin:0 0 10px 0;font-size:16px;color:#333;">{insight_title}</h4>
  <p style="margin:0 0 10px 0;font-size:14px;line-height:1.7;color:#444;">{insight_text}</p>
  <p style="margin:0;font-size:13px;color:#666;"><strong>🎯 Action:</strong> {insight_action}</p>
</div>'''

    def _get_music_movie_context(self, article: dict) -> str:
        """음악/영화 추가 컨텍스트 생성"""
        topic_lower = self.topic.lower()
        title = article.get("title", "")
        artist = article.get("artist", "")
        year = article.get("year", "")
        
        if "music" in topic_lower:
            return f"[Music context: {artist} - {title} ({year})]"
        elif "movie" in topic_lower:
            return f"[Movie context: {title} ({year})]"
        return ""

    def _build_article_image(self, image_url: str, title: str, article_url: str = "") -> str:
        """기사 이미지 HTML"""
        if not image_url:
            return ""
        link_url = article_url if article_url else image_url
        return f'''
<div style="margin:20px 0;text-align:center;">
  <a href="{link_url}" target="_blank" rel="noopener noreferrer">
    <img src="{image_url}" alt="{title}" style="max-width:100%;height:auto;border-radius:10px;cursor:pointer;" loading="lazy" />
  </a>
</div>'''

    def _build_hero_section(self, title: str = "", subtitle: str = "", og_image: str = "") -> str:
        """Hero 섹션"""
        if not title:
            title_en, title_ko = self._generate_title()
            title = title_en
            subtitle = title_ko
        
        if not og_image:
            og_image = self.get_featured_image()
        
        placeholder = "BLOGGER_SELF_LINK_PLACEHOLDER"
        
        if og_image:
            image_html = f'<a href="{placeholder}"><img src="{og_image}" alt="{title}" style="max-width:100%;height:auto;border-radius:12px;cursor:pointer;margin-top:20px;" /></a>'
        else:
            image_html = ""
        
        return f'''
<div style="text-align:center;padding:30px 20px;background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);border-radius:16px;margin-bottom:30px;color:white;">
<h1 style="font-size:2.0em;margin-bottom:15px;">{title}</h1>
<p style="font-size:1.1em;opacity:0.9;margin-bottom:10px;">{subtitle}</p>
{image_html}
</div>'''

    def _get_article_product_link(self, article_index: int, use_amazon: bool = False) -> Tuple[str, str, str, str]:
        """기사별 제품 링크"""
        if article_index < len(self.articles):
            article = self.articles[article_index]
            title = article.get("title", "")
            
            # 제목에서 키워드 추출
            extracted = self._extract_proper_nouns_from_title(title)
            
            if extracted:
                keyword_en = extracted[0]
                keyword_ko = keyword_en
            else:
                words = [w for w in title.split() if len(w) >= 5]
                if words:
                    keyword_en = words[0]
                    keyword_ko = keyword_en
                else:
                    keyword_en = self.topic.replace("-", " ").title()
                    keyword_ko = self._get_topic_korean()
            
            keyword_en_clean = re.sub(r'[가-힣]', '', keyword_en).strip()[:50]
            if len(keyword_en_clean) < 3:
                keyword_en_clean = self.topic.replace("-", " ").title()
            
            keyword_ko = keyword_ko[:40]
            
            if use_amazon:
                url = f"https://www.amazon.com/s?k={quote_plus(keyword_en_clean)}"
                return url, "Amazon", keyword_ko, keyword_en_clean
            else:
                url = f"https://www.coupang.com/np/search?q={quote_plus(keyword_ko)}"
                return url, "쿠팡", keyword_ko, keyword_en_clean
        
        return self._get_default_product_link(article_index, use_amazon)

    def _build_article_sections(self) -> str:
        """기사 섹션들 빌드 - filler 제거, AI 이미지 사용"""
        if not self.articles:
            logger.warning("_build_article_sections: No articles!")
            return self._build_no_content_message()
        
        logger.info(f"_build_article_sections: Building {len(self.articles)} articles")
        sections = []
        
        for i, art in enumerate(self.articles[:12]):
            try:
                title = str(art.get("title", f"Section {i+1}"))
                text_en = self._clean_text(art.get("text", "") or art.get("description", ""))
                source_url = art.get("url", "") or "#"
                domain = art.get("domain", "Source")
                
                logger.info(f"Article {i+1}: '{title[:40]}...', text_len={len(text_en)}")

                # 🔥 이미지 로직 개선: AI 이미지 우선 사용
                img_url = ""
                
                # 1. 기사의 og_image
                if art.get("og_image") and str(art["og_image"]).startswith("http"):
                    img_url = art["og_image"]
                
                # 2. 기사의 images 배열
                if not img_url and art.get("images"):
                    for img in art["images"]:
                        if img and str(img).startswith("http"):
                            img_url = img
                            break
                
                # 3. 🔥 없으면 AI 이미지 사용 (placeholder 전에!)
                if not img_url and self.ai_images:
                    img_url = self.ai_images[i % len(self.ai_images)]
                    logger.info(f"Article {i+1}: Using AI image")
                
                # 4. AI 이미지도 없으면 플레이스홀더
                if not img_url:
                    img_url = f"https://via.placeholder.com/800x400/333/fff?text={quote_plus(title[:30])}"
                
                # 🔥 본문: filler 삽입 없이 원문 사용
                if not text_en or len(text_en) < 50:
                    text_en = f"Read the full article for detailed information about {title}."
                
                # 영문 문단 (원문 그대로, 확장 없음)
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
                    paragraphs = [text_en]
                
                para_html_en = "".join([f'<p style="font-size:15px;line-height:1.9;color:#333;margin-bottom:16px;">{p}</p>' for p in paragraphs if len(p) > 15])
                if not para_html_en:
                    para_html_en = f'<p style="font-size:15px;line-height:1.9;color:#333;">{text_en[:500]}</p>'
                
                # 🔥 한글 번역 - 원문이 짧으면 번역도 짧게 완성됨
                full_text = " ".join(paragraphs)
                text_ko = ""
                
                if TRANSLATOR_AVAILABLE and full_text and len(full_text) > 30:
                    try:
                        # 원문 그대로 번역 (filler 없으므로 완전 번역 가능)
                        text_ko = safe_translate(full_text[:3000], topic=self.topic)
                        
                        if text_ko and re.search(r'[가-힣]', text_ko):
                            logger.info(f"Translation success: {len(text_ko)} Korean chars")
                        else:
                            text_ko = ""
                    except Exception as e:
                        logger.error(f"Translation failed: {e}")
                        text_ko = ""
                
                # 한글이 없으면 기본 메시지
                if not text_ko or not re.search(r'[가-힣]', text_ko):
                    topic_ko = self._get_topic_korean()
                    text_ko = f"이 기사는 {topic_ko} 관련 최신 소식을 다루고 있습니다. 자세한 내용은 원문을 참조해주세요."
                
                # 한글 문단
                ko_paragraphs = []
                ko_current = []
                for sent in self._split_sentences(text_ko):
                    ko_current.append(sent)
                    if len("".join(ko_current)) > 200:
                        ko_paragraphs.append(" ".join(ko_current))
                        ko_current = []
                if ko_current:
                    ko_paragraphs.append(" ".join(ko_current))
                
                para_html_ko = "".join([f'<p style="font-size:15px;line-height:1.9;color:#333;margin-bottom:16px;">{p}</p>' for p in ko_paragraphs if len(p) > 10])
                if not para_html_ko:
                    para_html_ko = f'<p style="font-size:15px;line-height:1.9;color:#333;">{text_ko}</p>'
                
                # 제품 링크
                use_amazon = (i % 2 == 1)
                try:
                    product_url, store, keyword_ko, keyword_en = self._get_article_product_link(i, use_amazon)
                except Exception as e:
                    keyword_ko = self._get_topic_korean()
                    keyword_en = self.topic.replace("-", " ").title()
                    if use_amazon:
                        product_url = f"https://www.amazon.com/s?k={quote_plus(keyword_en)}"
                        store = "Amazon"
                    else:
                        product_url = f"https://www.coupang.com/np/search?q={quote_plus(keyword_ko)}"
                        store = "쿠팡"
                
                btn_color = "#FF9900" if use_amazon else "#E4002B"
                
                # Insight
                insight_html = self._generate_insight_html(art, i)
                
                section_html = f'''
<section id="section-{i+1}" style="margin-bottom:50px;padding-bottom:40px;border-bottom:2px solid #eee;">
  <h2 style="font-size:22px;color:#222;border-left:5px solid #1976D2;padding-left:16px;margin-bottom:20px;">{title}</h2>
  
  <figure style="margin:24px 0;text-align:center;">
    <a href="{source_url}" target="_blank" rel="noopener noreferrer">
      <img src="{img_url}" alt="{title[:50]}" style="width:100%;max-height:400px;object-fit:cover;border-radius:12px;box-shadow:0 4px 12px rgba(0,0,0,0.1);" onerror="this.style.display='none'">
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
  
  {insight_html}
  
  <div style="background:#fff8e1;border-radius:10px;padding:16px;margin:20px 0;text-align:center;">
    <p style="margin:0 0 8px 0;font-size:13px;color:#333;"><strong>{keyword_en}</strong> · {keyword_ko}</p>
    <a href="{product_url}" target="_blank" rel="noopener nofollow" style="display:inline-block;background:{btn_color};color:white;padding:10px 20px;border-radius:6px;text-decoration:none;font-size:13px;font-weight:bold;">🛒 {store}에서 보기</a>
  </div>
  
  <p style="font-size:12px;color:#888;margin-top:20px;">📎 Source: <a href="{source_url}" target="_blank" rel="noopener" style="color:#1976D2;">{domain}</a></p>
</section>'''
                
                sections.append(section_html)
                logger.info(f"Article {i+1} section built successfully")
                
            except Exception as e:
                logger.error(f"Failed to build article {i+1}: {e}")
                import traceback
                traceback.print_exc()
                continue
        
        result = "\n".join(sections)
        logger.info(f"_build_article_sections: Total {len(sections)} sections, {len(result)} chars")
        
        return result if result else self._build_no_content_message()

    def _build_no_content_message(self) -> str:
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = self._get_topic_korean()
        ai_gallery = ""
        if self.ai_images:
            imgs = "".join([f'<div style="flex:1;min-width:280px;max-width:400px;margin:10px;"><img src="{img}" alt="{topic_name} {i+1}" style="width:100%;height:220px;object-fit:cover;border-radius:14px;box-shadow:0 3px 12px rgba(0,0,0,0.15);"></div>' for i, img in enumerate(self.ai_images[:6])])
            ai_gallery = f'<div style="margin:35px 0;"><h3 style="text-align:center;color:#444;font-size:22px;margin-bottom:25px;">🎨 AI Generated Images</h3><div style="display:flex;flex-wrap:wrap;justify-content:center;gap:20px;">{imgs}</div></div>'
        return f'''
<section style="padding:50px 30px;background:linear-gradient(135deg,#f5f5f5 0%,#e8e8e8 100%);border-radius:20px;margin:40px 0;">
  <h2 style="text-align:center;color:#444;font-size:28px;margin-bottom:15px;">🔥 {topic_name}</h2>
  <h3 style="text-align:center;color:#666;font-size:20px;margin-bottom:30px;">{topic_ko}</h3>
  <p style="text-align:center;color:#666;font-size:16px;margin:20px auto;max-width:600px;">We're curating the best {topic_name.lower()} content for you!</p>
  {ai_gallery}
</section>'''

    def _build_product_section(self) -> str:
        """추천 제품 섹션"""
        topic_ko = self._get_topic_korean()
        topic_name = self.topic.replace("-", " ").title()
        
        keywords = self._extract_product_keywords()
        while len(keywords) < 6:
            keywords.append((topic_ko, topic_name))
        
        cards = []
        for i in range(6):
            use_amazon = (i % 2 == 1)
            keyword_ko, keyword_en = keywords[i % len(keywords)]
            
            keyword_en_clean = re.sub(r'[가-힣]', '', keyword_en).strip()
            if not keyword_en_clean or len(keyword_en_clean) < 3:
                keyword_en_clean = topic_name
            
            if use_amazon:
                link = f"https://www.amazon.com/s?k={quote_plus(keyword_en_clean)}"
                store, btn_bg = "Amazon", "#FF9900"
                display_keyword = keyword_en_clean
            else:
                link = f"https://www.coupang.com/np/search?q={quote_plus(keyword_ko)}"
                store, btn_bg = "쿠팡", "#E4002B"
                display_keyword = keyword_ko
            
            # 🔥 AI 이미지 사용
            img_url = ""
            if self.ai_images:
                img_idx = i % len(self.ai_images)
                img_url = self.ai_images[img_idx]
            
            if img_url and str(img_url).startswith("http") and "placeholder" not in img_url.lower():
                img_html = f'''<div style="width:100%;height:120px;overflow:hidden;border-radius:12px 12px 0 0;background:#f5f5f5;">
<img src="{img_url}" alt="{keyword_en_clean}" style="width:100%;height:100%;object-fit:cover;display:block;">
</div>'''
            else:
                gradients = [
                    "linear-gradient(135deg, #667eea 0%, #764ba2 100%)",
                    "linear-gradient(135deg, #f093fb 0%, #f5576c 100%)",
                    "linear-gradient(135deg, #4facfe 0%, #00f2fe 100%)",
                    "linear-gradient(135deg, #43e97b 0%, #38f9d7 100%)",
                    "linear-gradient(135deg, #fa709a 0%, #fee140 100%)",
                    "linear-gradient(135deg, #a8edea 0%, #fed6e3 100%)",
                ]
                emojis = ["🎵", "🎬", "📚", "☕", "👗", "💄"]
                img_html = f'''<div style="width:100%;height:120px;display:flex;align-items:center;justify-content:center;background:{gradients[i % len(gradients)]};border-radius:12px 12px 0 0;">
<span style="font-size:40px;">{emojis[i % len(emojis)]}</span>
</div>'''
            
            cards.append(f'''<div style="background:white;border-radius:12px;overflow:hidden;box-shadow:0 4px 15px rgba(0,0,0,0.1);width:calc(33.33% - 12px);min-width:150px;max-width:200px;">
<a href="{link}" target="_blank" rel="noopener nofollow" style="text-decoration:none;display:block;">
{img_html}
<div style="padding:14px;text-align:center;">
<div style="font-size:13px;font-weight:bold;color:#333;margin-bottom:4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{display_keyword[:20]}</div>
<div style="font-size:11px;color:#666;margin-bottom:10px;">{keyword_ko[:15] if use_amazon else keyword_en_clean[:15]}</div>
<span style="background:{btn_bg};color:white;padding:8px 16px;border-radius:6px;font-size:11px;font-weight:bold;display:inline-block;">🛒 {store}</span>
</div>
</a>
</div>''')
        
        return f'''
<section style="margin:50px 0;padding:30px;background:linear-gradient(135deg,#f5f7fa 0%,#e4e8ec 100%);border-radius:20px;">
<h2 style="font-size:22px;text-align:center;margin:0 0 10px 0;color:#333;">🛍️ 추천 제품 / Recommended Products</h2>
<p style="text-align:center;color:#666;margin:0 0 20px 0;font-size:13px;">클릭하면 상품 페이지로 이동합니다</p>
<div style="display:flex;flex-wrap:wrap;gap:15px;justify-content:center;">
{"".join(cards)}
</div>
</section>'''

    def _extract_product_keywords(self) -> List[Tuple[str, str]]:
        """기사들에서 제품 키워드 추출"""
        keywords = []
        
        for idx, article in enumerate(self.articles[:6]):
            title = article.get("title", "")
            extracted = self._extract_proper_nouns_from_title(title)
            
            for name in extracted[:2]:
                keywords.append((name, name))
        
        # 중복 제거
        seen = set()
        unique = []
        for kr, en in keywords:
            key = en.lower()
            if key not in seen and len(en) >= 2:
                seen.add(key)
                unique.append((kr, en))
        
        if len(unique) < 2:
            topic_name = self.topic.replace("-", " ")
            unique.append((self._get_topic_korean(), topic_name))
        
        random.shuffle(unique)
        return unique[:6]

    def _extract_proper_nouns_from_title(self, title: str) -> List[str]:
        """제목에서 고유명사 추출"""
        if not title:
            return []
        
        skip_words = {"The", "A", "An", "Is", "Are", "Was", "Were", "Has", "Have", 
                      "How", "What", "Why", "When", "Where", "Who", "And", "Or", 
                      "But", "For", "With", "From", "Into", "About", "This", "That",
                      "New", "Could", "Would", "Should", "Will", "Can", "May", "Just",
                      "After", "Before", "During", "While", "Says", "Said", "Its",
                      "More", "Most", "Some", "All", "Any", "Each", "Every", "Both",
                      "Other", "Another", "Such", "Only", "Own", "Same", "So", "Than",
                      "Too", "Very", "Just", "Now", "Here", "There", "Then", "Once"}
        
        proper_nouns = []
        words = title.split()
        
        i = 0
        while i < len(words):
            word = words[i]
            clean = ''.join(c for c in word if c.isalnum())
            
            if len(clean) >= 2 and clean[0].isupper() and clean not in skip_words:
                combined = clean
                j = i + 1
                while j < len(words):
                    next_word = words[j]
                    next_clean = ''.join(c for c in next_word if c.isalnum())
                    
                    if next_clean and (next_clean[0].isupper() or next_clean[0].isdigit()):
                        combined += " " + next_clean
                        j += 1
                    else:
                        break
                
                if len(combined) >= 3:
                    proper_nouns.append(combined)
                i = j
            else:
                i += 1
        
        return proper_nouns[:5]
    
    def _build_conclusion_section(self) -> str:
        """결론 섹션 - 실제 요약 포함"""
        self._generate_conclusion()
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = self._get_topic_korean()
        count = len(self.articles)
        
        return f'''
<section style="margin:55px 0;">
  <div style="background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);padding:20px 30px;border-radius:16px;margin-bottom:20px;text-align:center;">
    <h2 style="margin:0;color:white;font-size:24px;">📌 결론 / Conclusion</h2>
  </div>
  
  <div style="background:linear-gradient(135deg,#1a1a2e 0%,#16213e 100%);color:white;padding:36px;border-radius:20px;margin-bottom:24px;">
    <h3 style="font-size:20px;margin-bottom:15px;color:#64b5f6;">🇺🇸 Summary</h3>
    <p style="font-size:14px;margin-bottom:10px;opacity:0.8;">Today: {count} articles on {topic_name}</p>
    <p style="font-size:16px;line-height:1.9;margin:0;">{self._conclusion_en}</p>
  </div>
  
  <div style="background:linear-gradient(135deg,#2d3436 0%,#636e72 100%);color:white;padding:36px;border-radius:20px;">
    <h3 style="font-size:20px;margin-bottom:15px;color:#81c784;">🇰🇷 요약</h3>
    <p style="font-size:14px;margin-bottom:10px;opacity:0.8;">오늘: {topic_ko} {count}개 기사</p>
    <p style="font-size:16px;line-height:1.9;margin:0;">{self._conclusion_ko}</p>
  </div>
</section>'''

    def _build_sources(self) -> str:
        if not self.articles:
            return ""
        seen = set()
        items = []
        for art in self.articles[:12]:
            url = art.get("url")
            title = str(art.get("title", ""))[:60]
            domain = art.get("domain", "")
            if url and url not in seen:
                items.append(f'<li style="margin-bottom:10px;"><a href="{url}" target="_blank" rel="noopener" style="color:#1976D2;text-decoration:underline;font-size:15px;">{title}</a> <span style="color:#888;font-size:12px;">({domain})</span></li>')
                seen.add(url)
        if not items:
            return ""
        return f'''
<section style="margin:50px 0;padding:28px;background:#f5f5f5;border-radius:16px;">
  <h3 style="margin-top:0;font-size:19px;color:#333;">📚 참고 자료 / References</h3>
  <ul style="margin:0;padding-left:24px;line-height:1.7;">{"".join(items)}</ul>
</section>'''

    def _build_footer(self) -> str:
        """푸터"""
        return f'''
<div style="margin-top:50px;padding:30px;background:linear-gradient(135deg,#f8f9fa,#e9ecef);border-radius:15px;text-align:center;">
  <h3 style="margin:0 0 15px 0;font-size:20px;color:#333;">💡 Our Promise / 우리의 약속</h3>
  
  <div style="display:flex;flex-wrap:wrap;gap:20px;justify-content:center;margin-bottom:20px;">
    <div style="flex:1;min-width:280px;max-width:400px;text-align:left;padding:15px;background:white;border-radius:10px;">
      <p style="margin:0;color:#555;line-height:1.7;font-size:14px;">
        In the age of AI and content overload,<br>
        we deliver <strong>quality insights</strong>.<br>
        Actionable advice, honest reviews,<br>
        and trustworthy information.
      </p>
    </div>
    <div style="flex:1;min-width:280px;max-width:400px;text-align:left;padding:15px;background:white;border-radius:10px;">
      <p style="margin:0;color:#555;line-height:1.7;font-size:14px;">
        AI 시대, 압도적인 콘텐츠 속에서<br>
        우리는 <strong>퀄리티 있는 Insight</strong>를 제공합니다.<br>
        실행 가능한 조언, 솔직한 리뷰,<br>
        그리고 신뢰할 수 있는 정보를 약속합니다.
      </p>
    </div>
  </div>
</div>

<div style="margin-top:20px;text-align:center;font-size:12px;color:#999;">
  <p style="margin:5px 0;">© {datetime.now().year} Daily Insight | AI-Powered, Human-Curated</p>
</div>'''
        
    def build(self) -> Tuple[str, str]:
        try:
            self._generate_conclusion()
            title_en, title_ko = self._generate_title()
            
            if title_en == title_ko:
                final_title = title_en
            else:
                final_title = f"{title_en} / {title_ko}"
            
            featured_img = self.get_featured_image()
            topic_name = self.topic.replace("-", " ").title()
            
            parts = [
                self._build_hero_section(),
                self._build_intro(),
                self._build_toc(),
                self._build_adsense(),
                self._build_main_content_header(),  # 🔥 본론 헤더 추가
                self._build_article_sections(),
                self._build_adsense(),
                self._build_product_section(),
                self._build_adsense(),
                self._build_conclusion_section(),
                self._build_sources(),
                self._build_footer(),
                f'<footer style="text-align:center;padding:32px;color:#888;font-size:13px;border-top:2px solid #e0e0e0;margin-top:50px;"><p style="margin:6px 0;">© {datetime.now().year} Auto Post Daily</p></footer>'
            ]
            
            html = f'''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="description" content="{topic_name} - {title_en[:100]}">
  <meta property="og:title" content="{final_title[:60]}">
  <meta property="og:description" content="{self._conclusion_en[:150]}">
  <meta property="og:image" content="{featured_img}">
  <meta property="og:type" content="article">
  <title>{final_title}</title>
  <style>
    *{{box-sizing:border-box}}body{{margin:0;padding:0}}img{{max-width:100%;height:auto}}a{{text-decoration:none}}
    article{{max-width:1350px;width:100%;margin:0 auto;padding:30px 40px}}
    @media(max-width:767px){{article{{padding:18px}}div[style*="display:flex"]{{flex-direction:column!important}}}}
  </style>
</head>
<body style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Arial,sans-serif;color:#333;background:#fff;">
  <article>{"".join(parts)}</article>
</body>
</html>'''
            
            return final_title, html
            
        except Exception as e:
            logger.error(f"Build failed: {e}")
            import traceback
            traceback.print_exc()
            return f"{self.topic.replace('-', ' ').title()} Daily", f"<h1>{self.topic}</h1><p>Content generation failed.</p>"


def build_rich_post(topic: str, articles: List[Dict], products: List[Dict], ai_images: List[str] = None) -> Tuple[str, str]:
    builder = PostBuilder(topic, articles, products, ai_images)
    return builder.build()
