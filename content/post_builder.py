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
        if self._conclusion_en:
            return
        topic_name = self.topic.replace("-", " ").title()
        if self.articles:
            insights = []
            for art in self.articles[:6]:
                content = self._clean_text(art.get("description", "") or art.get("text", ""))
                if content and len(content) > 30:
                    for s in self._split_sentences(content)[:2]:
                        if 30 < len(s) < 250:
                            insights.append(s)
                            break
            if insights:
                self._conclusion_en = " ".join(insights[:4])[:800]
        if not self._conclusion_en:
            self._conclusion_en = f"Discover the latest {topic_name} trends, insights, and recommendations."
        self._conclusion_ko = safe_translate(self._conclusion_en, topic=self.topic)
        if self._conclusion_ko == self._conclusion_en:
            self._conclusion_ko = f"{self._get_topic_korean()}의 최신 트렌드와 인사이트를 확인해보세요."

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
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = self._get_topic_korean()
        count = len(self.articles)
        intro_en = f"Welcome! Today's {topic_name} digest brings you {count} curated articles."
        intro_ko = safe_translate(intro_en, topic=self.topic)
        if intro_ko == intro_en:
            intro_ko = f"환영합니다! 오늘의 {topic_ko} 다이제스트에서 {count}개의 엄선된 기사를 만나보세요."
        highlights = "<br>".join([f"✦ {str(a.get('title', ''))[:70]}" for a in self.articles[:6] if a.get('title')]) or f"✦ {topic_name} 최신 업데이트"
        return f'''
<div style="background:linear-gradient(135deg,#f8f9fa 0%,#e9ecef 100%);padding:32px;border-radius:20px;margin-bottom:40px;">
  <h2 style="margin-top:0;color:#222;font-size:26px;margin-bottom:24px;">📌 {topic_name} Daily Digest</h2>
  <div style="background:white;padding:22px;border-radius:14px;margin-bottom:20px;">
    <p style="font-size:16px;line-height:2.0;color:#333;margin:0;">{intro_en}</p>
  </div>
  <div style="background:linear-gradient(135deg,#e3f2fd 0%,#bbdefb 100%);padding:20px 24px;border-radius:12px;border-left:5px solid #1976D2;margin-bottom:20px;">
    <p style="font-size:15px;line-height:1.9;color:#333;margin:0;">💬 {intro_ko}</p>
  </div>
  <div style="background:white;padding:22px;border-radius:14px;">
    <p style="font-size:14px;color:#555;margin:0 0 14px 0;font-weight:bold;">📰 Today ({count} articles)</p>
    <div style="font-size:15px;line-height:2.1;color:#444;">{highlights}</div>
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
  <h3 style="margin-top:0;font-size:20px;color:#333;">📋 Table of Contents</h3>
  <ol style="margin:0;padding-left:24px;line-height:1.8;">{"".join(items)}</ol>
</div>'''

    def _expand_content_3x(self, title: str, original: str, domain: str) -> str:
        """콘텐츠 3배 확장"""
        topic_name = self.topic.replace("-", " ").title()
        
        if not original or len(original) < 50:
            return self._generate_expanded_content(title, "", domain)
        
        sentences = self._split_sentences(original)
        expanded_parts = []
        
        # 🔥 도입부 확장
        expanded_parts.append(f"This article explores {title} in depth. ")
        expanded_parts.append(f"The {topic_name} industry continues to evolve with significant developments. ")
        
        # 원본 문장 + 확장
        for i, sent in enumerate(sentences):
            expanded_parts.append(sent + " ")
            
            # 🔥 2문장마다 추가 문맥 삽입
            if i % 2 == 0 and i < len(sentences) - 1:
                connectors = [
                    f"This development highlights the ongoing changes in the {topic_name} sector. ",
                    f"Industry experts have been closely monitoring these trends. ",
                    f"The implications of this extend across the broader market. ",
                    f"This represents a significant shift in how companies approach {topic_name}. ",
                    f"Many analysts believe this could reshape the industry landscape. ",
                    f"The timing of this announcement is particularly noteworthy. ",
                    f"This builds upon previous developments in the field. ",
                    f"Market observers have noted the strategic importance of this move. ",
                ]
                expanded_parts.append(connectors[i % len(connectors)])
        
        # 🔥 결론부 추가
        expanded_parts.append(f"\n\nLooking ahead, the {topic_name} sector is expected to see continued innovation. ")
        expanded_parts.append(f"For more comprehensive coverage and analysis, visit the original article at {domain}. ")
        expanded_parts.append(f"This development underscores the dynamic nature of the {topic_name} industry. ")
        
        result = "".join(expanded_parts)
        
        # 🔥 여전히 짧으면 더 추가
        if len(result) < 1500:
            additional = f"""
            
The {topic_name} landscape has been experiencing rapid transformation in recent years. Companies across the sector are adapting to new technologies and changing consumer preferences. This particular development reflects broader industry trends that have been building over time.

Experts in the field suggest that these changes could have lasting implications for both businesses and consumers. The competitive dynamics are shifting, with new players entering the market and established companies pivoting their strategies.

As we continue to monitor these developments, it's clear that the {topic_name} sector remains one of the most dynamic and closely watched areas of the global economy. Stay tuned for further updates and in-depth analysis.
"""
            result += additional
        
        return result
    
    def _generate_expanded_content(self, title: str, original: str, domain: str) -> str:
        """긴 콘텐츠 생성 (원본이 거의 없을 때)"""
        topic_name = self.topic.replace("-", " ").title()
        
        content = f"""
This article covers: {title}. 

The {topic_name} industry continues to evolve with groundbreaking developments and innovations. This particular story highlights significant changes that are reshaping the landscape.

Industry experts have been closely monitoring these trends, noting their potential impact on businesses and consumers alike. The developments discussed here represent a notable shift in how companies approach the {topic_name} sector.

Key points to consider:
• The timing and context of this development
• Its potential implications for the broader market
• How it compares to previous industry trends
• What experts and analysts are saying

The competitive dynamics within {topic_name} are constantly shifting. New technologies, changing consumer preferences, and evolving business models are driving unprecedented transformation.

Market observers suggest that these changes could have lasting effects. Companies are adapting their strategies to stay ahead in an increasingly competitive environment.

Looking forward, the {topic_name} sector is expected to see continued innovation and disruption. Staying informed about these developments is crucial for anyone interested in this space.

For complete analysis and the latest updates, visit the original source at {domain}. This story reflects the dynamic and ever-changing nature of the {topic_name} industry.
"""
        
        if original:
            content = original + "\n\n" + content
        
        return content.strip()

    def _build_adsense(self) -> str:
        if not (self.adsense_client and self.adsense_slot):
            return ""
        return f'<div style="margin:35px 0;text-align:center;min-height:100px;"><ins class="adsbygoogle" style="display:block" data-ad-client="{self.adsense_client}" data-ad-slot="{self.adsense_slot}" data-ad-format="auto" data-full-width-responsive="true"></ins><script>(adsbygoogle = window.adsbygoogle || []).push({{}});</script></div>'

    def _generate_insight_html(self, article: dict, index: int) -> str:
        """Insight 섹션 HTML 생성 - AI로 동적 생성"""
        topic_lower = self.topic.lower()
        category = article.get("category", "trending")
        title = article.get("title", "")
        artist = article.get("artist", "")
        director = article.get("director", "")
        year = article.get("year", "")
        behind_story = article.get("behind_the_scenes", "")
        
        # AI로 Insight 생성 시도
        insight_content = self._generate_ai_insight(article, index)
        
        if insight_content and insight_content.get("title") and insight_content.get("content"):
            insight_title = insight_content["title"]
            insight_text = insight_content["content"]
            insight_action = insight_content.get("action", "이 콘텐츠에서 배운 것 하나를 오늘 적용해보세요.")
        else:
            # AI 실패 시 기본값
            topic_ko = self._get_topic_korean()
            insight_title = f"💡 Insight: {topic_ko}의 가치"
            insight_text = f"이 {topic_ko} 콘텐츠에서 표면을 넘어 더 깊은 가치를 찾아보세요. 단순한 소비를 넘어 통찰을 얻는 것이 중요합니다."
            insight_action = "읽은 것 중 하나를 실행해보기. 다른 사람과 이야기 나눠보기."
        
        return f'''
<div style="background:linear-gradient(135deg,#f8f9fa,#e9ecef);padding:25px;border-radius:15px;margin:25px 0;border-left:4px solid #667eea;">
  <h3 style="margin:0 0 15px 0;font-size:18px;color:#333;">{insight_title}</h3>
  <p style="margin:0 0 15px 0;font-size:15px;line-height:1.8;color:#444;">{insight_text}</p>
  <div style="background:white;padding:15px;border-radius:10px;margin-top:15px;">
    <p style="margin:0;font-size:14px;color:#666;"><strong>🎯 실행 포인트:</strong> {insight_action}</p>
  </div>
</div>'''

    def _generate_ai_insight(self, article: dict, index: int) -> dict:
        """AI로 Insight 동적 생성"""
        try:
            import openai
            api_key = os.getenv("OPENAI_API_KEY", "")
            if not api_key:
                return {}
            
            client = openai.OpenAI(api_key=api_key)
            
            topic_lower = self.topic.lower()
            topic_ko = self._get_topic_korean()
            title = article.get("title", "")
            category = article.get("category", "trending")
            behind_story = article.get("behind_the_scenes", "")
            
            # 주제별 컨텍스트
            if "music" in topic_lower:
                context = f"음악 '{title}'에 대한 인사이트. 프로덕션, 사운드, 아티스트 맥락 등."
            elif "movie" in topic_lower:
                context = f"영화 '{title}'에 대한 인사이트. 연출, 미장센, 스토리텔링 등."
            elif "book" in topic_lower:
                context = f"도서 '{title}'에 대한 인사이트. 저자 의도, 핵심 메시지, 독서법 등."
            elif "travel" in topic_lower:
                context = f"여행지/장소 '{title}'에 대한 인사이트. 숨겨진 매력, 현지인 팁, 역사적 맥락 등."
            elif "k-cafe" in topic_lower or "coffee" in topic_lower:
                context = f"카페/커피 '{title}'에 대한 인사이트. 원두, 추출, 분위기, 문화 등."
            elif "fashion" in topic_lower:
                context = f"패션 '{title}'에 대한 인사이트. 스타일 vs 트렌드, 투자 가치, 조합법 등."
            elif "k-beauty" in topic_lower:
                context = f"뷰티 '{title}'에 대한 인사이트. 성분, 효과, 스킨케어 루틴 등."
            elif "economy" in topic_lower:
                context = f"경제 '{title}'에 대한 인사이트. 숫자 뒤 의미, 개인 재정 적용, 거시적 맥락 등."
            elif "blockchain" in topic_lower:
                context = f"블록체인/크립토 '{title}'에 대한 인사이트. 기술 vs 투기, 리스크 관리 등."
            elif "international" in topic_lower:
                context = f"국제정세 '{title}'에 대한 인사이트. 역사적 맥락, 이해관계, 미래 전망 등."
            else:
                context = f"'{title}'에 대한 {topic_ko} 인사이트."
            
            prompt = f"""다음 콘텐츠에 대한 짧고 강렬한 Insight를 생성해주세요.

**콘텐츠:** {title}
**주제:** {topic_ko}
**유형:** {category} (classic이면 검증된 가치, trending이면 현재 트렌드)
**비하인드 스토리:** {behind_story[:200] if behind_story else "없음"}
**컨텍스트:** {context}

**요구사항:**
1. 제목: "💡 Insight: [핵심 메시지]" 형식, 15자 이내
2. 내용: 2-3문장, 통찰력 있고 구체적으로. 뻔한 말 금지.
3. 실행 포인트: 독자가 바로 할 수 있는 구체적 행동 1-2개

**출력 형식 (JSON):**
{{"title": "💡 Insight: ...", "content": "...", "action": "..."}}

JSON만 출력:"""

            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": "당신은 통찰력 있는 콘텐츠 큐레이터입니다. 깊이 있지만 간결한 인사이트를 제공합니다. JSON 형식으로만 답변합니다."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.9,
                max_tokens=300,
            )
            
            result = response.choices[0].message.content.strip()
            
            if "{" in result and "}" in result:
                json_str = result[result.find("{"):result.rfind("}")+1]
                return json.loads(json_str)
            
        except Exception as e:
            logger.debug(f"AI Insight generation failed: {e}")
        
        return {}

    def _get_music_movie_context(self, article: dict) -> str:
        """음악/영화 추가 컨텍스트 생성"""
        topic_lower = self.topic.lower()
        title = article.get("title", "")
        artist = article.get("artist", "")
        year = article.get("year", "")
        
        if "music" in topic_lower:
            return f"""
[Additional Context for Translation - 번역 시 참고할 추가 정보]

**전문적 요소 포함 요청:**
- 음향/프로덕션: 녹음 방식, 악기 편성, 믹싱/마스터링 특징
- 앨범아트: 커버 디자인의 의미나 아티스트
- 뒷이야기: 제작 비화, 영감의 원천, 당시 아티스트 상황
- 음악적 맥락: 장르적 위치, 영향을 준/받은 아티스트
- 역사적 의미: 발매 당시 반응, 후대에 미친 영향

Artist: {artist}
Title: {title}
Year: {year}
"""
        
        elif "movie" in topic_lower:
            return f"""
[Additional Context for Translation - 번역 시 참고할 추가 정보]

**전문적 요소 포함 요청:**
- 미장센: 촬영 구도, 색감, 조명의 의미
- 사운드: OST, 음향 효과, 사운드 디자인
- 연출: 감독의 스타일, 이전 작품과의 연결
- 연기: 배우들의 디테일, 캐스팅 비화
- 편집: 컷의 리듬, 시간 구성
- 뒷이야기: 제작 비화, 촬영 중 에피소드, 원작과의 차이

Title: {title}
Year: {year}
"""
        
        return ""

    def _build_article_image(self, image_url: str, title: str, article_url: str = "") -> str:
        """기사 이미지 - 클릭 시 원본 기사 또는 포스트로 이동"""
        
        if not image_url:
            return ""
        
        # 링크 URL 결정 (원본 기사 URL이 있으면 사용, 없으면 이미지 자체로)
        link_url = article_url if article_url else image_url
        
        image_html = f'''
        <div class="article-image" style="margin: 20px 0; text-align: center;">
            <a href="{link_url}" target="_blank" rel="noopener noreferrer" style="display: inline-block;">
                <img src="{image_url}" 
                     alt="{title}" 
                     style="max-width: 100%; height: auto; border-radius: 10px; cursor: pointer; transition: transform 0.3s ease;"
                     onmouseover="this.style.transform='scale(1.03)';"
                     onmouseout="this.style.transform='scale(1)';"
                     loading="lazy" />
            </a>
        </div>
        '''
        
        return image_html        

    def _build_hero_section(self, title: str = "", subtitle: str = "", og_image: str = "") -> str:
        """Hero 섹션 - 썸네일 클릭 시 포스트로 이동 (Blogger 완전 호환)"""
        
        if not title:
            title_en, title_ko = self._generate_title()
            title = title_en
            subtitle = title_ko
        
        if not og_image:
            og_image = self.get_featured_image()
        
        # Blogger self-link placeholder
        placeholder = "BLOGGER_SELF_LINK_PLACEHOLDER"
        
        logger.info(f"Hero section: placeholder='{placeholder}', img_url={og_image[:50] if og_image else 'None'}...")
        
        # 이미지 HTML - Blogger 호환: 최대한 단순하게!
        # <style> 태그 제거, 인라인 JS 제거, 기본 스타일만
        if og_image:
            image_html = f'''<a href="{placeholder}"><img src="{og_image}" alt="{title}" style="max-width:100%;height:auto;border-radius:12px;cursor:pointer;" /></a>'''
        else:
            image_html = ""
        
        hero_html = f'''
<div style="text-align:center;padding:30px 20px;background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);border-radius:16px;margin-bottom:30px;color:white;">
<h1 style="font-size:2.2em;margin-bottom:15px;">{title}</h1>
<p style="font-size:1.2em;opacity:0.9;margin-bottom:20px;">{subtitle}</p>
{image_html}
</div>
'''
        
        return hero_html

    def _get_article_product_link(self, article_index: int, use_amazon: bool = False) -> Tuple[str, str, str, str]:
        """기사별 제품 링크 생성 - 소제 기반 동적 키워드"""
        
        if article_index < len(self.articles):
            article = self.articles[article_index]
            title = article.get("title", "")
            text = article.get("text", "") or article.get("description", "")
            
            keyword_ko = ""
            keyword_en = ""
            
            # 1. 크롤러에서 이미 생성한 goods_keywords 사용
            if "goods_keywords" in article and article["goods_keywords"]:
                art_keywords = article["goods_keywords"]
                
                if isinstance(art_keywords, list) and art_keywords:
                    # 🔥 기사 인덱스로 다양하게 선택
                    idx = article_index % len(art_keywords)
                    kw = art_keywords[idx]
                    if isinstance(kw, tuple) and len(kw) >= 2:
                        keyword_ko, keyword_en = kw[0], kw[1]
                    else:
                        keyword_ko = keyword_en = str(kw)
                elif isinstance(art_keywords, tuple) and len(art_keywords) >= 2:
                    keyword_ko, keyword_en = art_keywords[0], art_keywords[1]
                else:
                    keyword_ko = keyword_en = str(art_keywords)
            
            # 2. goods_keywords 없거나 빈 경우 → 제목에서 추출
            if not keyword_en or len(keyword_en) < 3:
                extracted = self._extract_proper_nouns_from_title(title)
                
                if extracted:
                    main_keyword = extracted[0]
                    keyword_ko = keyword_en = main_keyword
                    
                    # 🔥 API로 관련 제품 가져오기
                    related = self._fetch_related_products_from_api(main_keyword)
                    if related and len(related) > 0:
                        idx = article_index % len(related)
                        keyword_ko, keyword_en = related[idx]
            
            # 3. 여전히 없으면 → 제목에서 핵심 단어 직접 추출
            if not keyword_en or len(keyword_en) < 3:
                # 🔥 제목에서 핵심 명사 추출 (소문자 단어 중 긴 것)
                title_words = title.split()
                nouns = [w for w in title_words if len(w) >= 4 and w[0].islower()]
                
                if nouns:
                    keyword_en = nouns[0]
                    keyword_ko = keyword_en
                else:
                    # 대문자 단어 사용
                    caps = [w for w in title_words if len(w) >= 3 and w[0].isupper()]
                    if caps:
                        keyword_en = caps[0]
                        keyword_ko = keyword_en
            
            # 4. 최후의 폴백 → 제목 앞부분
            if not keyword_en or len(keyword_en) < 3:
                keyword_en = title[:25] if title else self.topic
                keyword_ko = keyword_en
            
            # 한글 제거 (아마존용)
            keyword_en_clean = re.sub(r'[가-힣]', '', keyword_en).strip()
            if not keyword_en_clean or len(keyword_en_clean) < 3:
                keyword_en_clean = title[:25] if title else self.topic.replace("-", " ")
            
            # 길이 제한
            keyword_en_clean = keyword_en_clean[:60]
            keyword_ko = keyword_ko[:40]
            
            logger.info(f"Article {article_index}: keyword_en='{keyword_en_clean}', keyword_ko='{keyword_ko}'")
            
            if use_amazon:
                search_url = f"https://www.amazon.com/s?k={quote_plus(keyword_en_clean)}"
                return search_url, "Amazon", keyword_ko, keyword_en_clean
            else:
                search_url = f"https://www.coupang.com/np/search?q={quote_plus(keyword_ko)}"
                return search_url, "쿠팡", keyword_ko, keyword_en_clean
        
        return self._get_default_product_link(article_index, use_amazon)
        

    def _build_article_sections(self) -> str:
        """기사 섹션들 빌드 - Insight 포함"""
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
                category = art.get("category", "trending")
                
                logger.info(f"Article {i+1}: '{title[:40]}...', text_len={len(text_en)}")
                
                # 본문이 없거나 짧으면 확장
                if not text_en or len(text_en) < 100:
                    text_en = f"This article covers {title}. Explore the latest trends and insights in {self.topic.replace('-', ' ')}. For more details, visit the original source."
                
                if len(text_en) < 1500:
                    text_en = self._expand_content_3x(title, text_en, domain)
                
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
                    paragraphs = [text_en]
                
                para_html_en = "".join([f'<p style="font-size:15px;line-height:1.9;color:#333;margin-bottom:16px;">{p}</p>' for p in paragraphs if len(p) > 15])
                if not para_html_en:
                    para_html_en = f'<p style="font-size:15px;line-height:1.9;color:#333;">{text_en[:500]}</p>'
                
                # ===== 한글 번역 =====
                full_text = " ".join(paragraphs)
                text_ko = ""
                
                logger.info(f"Article {i+1}: full_text length = {len(full_text)}")
                
                # 콘텐츠 깊이 분석
                depth_info = None
                try:
                    from crawler.content_analyzer import analyze_content_depth
                    depth_info = analyze_content_depth(art, self.topic)
                    if depth_info and depth_info.get("requires_deep_review"):
                        logger.info(f"Deep review required: {depth_info.get('depth_level')}, multiplier={depth_info.get('suggested_length_multiplier')}")
                except Exception as e:
                    logger.debug(f"Content analysis skipped: {e}")
                
                if TRANSLATOR_AVAILABLE and full_text and len(full_text) > 50:
                    try:
                        # 번역할 텍스트 준비
                        topic_lower = self.topic.lower()
                        if "music" in topic_lower or "movie" in topic_lower:
                            # 음��/영화는 추가 컨텍스트 포함
                            extra_context = self._get_music_movie_context(art)
                            translate_text = full_text + "\n\n" + extra_context
                        else:
                            translate_text = full_text
                        
                        logger.info(f"Translating article {i+1}, length: {len(translate_text)}, depth={depth_info.get('depth_level') if depth_info else 'standard'}")
                        
                        # ===== 번역 호출 (한 번만!) =====
                        text_ko = safe_translate(
                            translate_text[:4000], 
                            topic=self.topic,
                            depth_info=depth_info
                        )
                        
                        if text_ko and re.search(r'[가-힣]', text_ko):
                            logger.info(f"Translation success: {len(text_ko)} Korean chars")
                        else:
                            logger.warning(f"Translation returned no Korean text")
                            text_ko = ""
                            
                    except Exception as e:
                        logger.error(f"Translation failed: {e}")
                        import traceback
                        traceback.print_exc()
                        text_ko = ""
                else:
                    logger.warning(f"Translation skipped: TRANSLATOR_AVAILABLE={TRANSLATOR_AVAILABLE}, text_len={len(full_text)}")
                
                # 한글이 없으면 기본 메시지
                if not text_ko or not re.search(r'[가-힣]', text_ko):
                    topic_ko = self._get_topic_korean()
                    text_ko = f"이 기사는 {topic_ko} 관련 최신 소식을 다루고 있습니다. {title[:30]}에 대한 자세한 내용은 원문을 참조해주세요. {topic_ko} 분야의 트렌드와 인사이트를 확인해보세요."
                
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
                
                # ===== 이미지 URL 안전하게 추출 =====
                img = self._get_article_image(i, 0)
                if isinstance(img, dict):
                    img_url = img.get('url', '')
                elif isinstance(img, str):
                    img_url = img
                else:
                    img_url = ""
                
                # 이미지 URL이 없으면 플레이스홀더
                if not img_url or not img_url.startswith("http"):
                    img_url = f"https://via.placeholder.com/800x400/333/fff?text={quote_plus(self.topic)}"
                
                # 제품 링크
                use_amazon = (i % 2 == 1)
                try:
                    product_url, store, keyword_ko, keyword_en = self._get_article_product_link(i, use_amazon)
                except Exception as e:
                    logger.warning(f"Product link failed: {e}")
                    keyword_ko = self._get_topic_korean()
                    keyword_en = self.topic.replace("-", " ").title()
                    if use_amazon:
                        product_url = f"https://www.amazon.com/s?k={quote_plus(keyword_en)}"
                        store = "Amazon"
                    else:
                        product_url = f"https://www.coupang.com/np/search?q={quote_plus(keyword_ko)}"
                        store = "쿠팡"
                
                btn_color = "#FF9900" if use_amazon else "#E4002B"
                
                # Insight 섹션
                try:
                    insight_html = self._generate_insight_html(art, i)
                except Exception as e:
                    logger.warning(f"Insight generation failed: {e}")
                    insight_html = ""
                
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
        
    def _expand_content(self, title: str, original: str, domain: str) -> str:
        topic_name = self.topic.replace("-", " ").title()
        if original and len(original) > 50:
            sentences = self._split_sentences(original)
            expanded_parts = []
            for i, sent in enumerate(sentences):
                expanded_parts.append(sent)
                if i > 0 and i % 2 == 0 and i < len(sentences) - 1:
                    connectors = [
                        f"This development is significant for the {topic_name} industry.",
                        "Industry observers note the importance of these changes.",
                        "The implications extend across the broader market.",
                    ]
                    expanded_parts.append(connectors[i % len(connectors)])
            expanded = " ".join(expanded_parts)
            expanded += f" For complete analysis, visit the original article at {domain}."
            return expanded
        return f"This article from {domain} covers: {title}. The {topic_name} sector continues to evolve with new developments. For comprehensive coverage, visit the original source at {domain}."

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
        """추천 제품 섹션 - 콘텐츠 기반 구체적 검색어"""
        topic_ko = self._get_topic_korean()
        topic_name = self.topic.replace("-", " ").title()
        topic_lower = self.topic.lower()
        
        logger.info(f"Product section: {len(self.ai_images) if self.ai_images else 0} AI images available")
        
        # 기사에서 키워드 추출
        keywords = self._extract_product_keywords()
        
        # 최소 6개 확보
        while len(keywords) < 6:
            keywords.append((topic_ko, topic_name))
        
        cards = []
        for i in range(6):
            use_amazon = (i % 2 == 1)
            keyword_ko, keyword_en = keywords[i % len(keywords)]
            
            # 한글 제거 (아마존용)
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
            
            # AI 이미지 사용
            img_url = ""
            if self.ai_images:
                img_idx = i % len(self.ai_images)
                img_url = self.ai_images[img_idx] if img_idx < len(self.ai_images) else ""
            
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
        """기사들에서 제품 키워드 추출 - 외부 API로 관련 제품 동적 생성"""
        keywords = []
        
        for idx, article in enumerate(self.articles[:6]):
            # 1. 크롤러에서 이미 생성한 goods_keywords 먼저 사용
            if "goods_keywords" in article and article["goods_keywords"]:
                art_keywords = article["goods_keywords"]
                
                if isinstance(art_keywords, list):
                    for kw in art_keywords:
                        if isinstance(kw, tuple) and len(kw) >= 2:
                            keywords.append(kw)
                        elif isinstance(kw, str):
                            keywords.append((kw, kw))
                elif isinstance(art_keywords, tuple) and len(art_keywords) >= 2:
                    keywords.append(art_keywords)
                continue
            
            # 2. 제목에서 고유명사 추출
            title = article.get("title", "")
            extracted = self._extract_proper_nouns_from_title(title)
            
            for name in extracted[:2]:
                keywords.append((name, name))
                
                # 🔥 3. 외부 API로 관련 제품 가져오기 (랜덤 4개)
                related = self._fetch_related_products_from_api(name)
                if related:
                    sample_count = min(4, len(related))
                    keywords.extend(random.sample(related, sample_count))
        
        # 중복 제거
        seen = set()
        unique = []
        for kr, en in keywords:
            key = en.lower()
            if key not in seen and len(en) >= 2:
                seen.add(key)
                unique.append((kr, en))
        
        # 부족하면 토픽 기반 추가
        if len(unique) < 2:
            topic_name = self.topic.replace("-", " ")
            related = self._fetch_related_products_from_api(topic_name)
            if related:
                unique.extend(related[:3])
            else:
                unique.append((topic_name, topic_name))
        
        random.shuffle(unique)
        return unique[:6]

    def _fetch_related_products_from_api(self, keyword: str) -> List[Tuple[str, str]]:
        """외부 API로 관련 제품/검색어 가져오기 - 강화 버전"""
        related = []
        
        if not keyword or len(keyword) < 2:
            return related
        
        # 🔥 방법 1: Google Autocomplete API
        try:
            url = "http://suggestqueries.google.com/complete/search"
            params = {
                "client": "firefox",
                "q": f"{keyword} ",  # 공백 추가로 더 많은 제안
            }
            resp = requests.get(url, params=params, timeout=5)
            if resp.status_code == 200:
                data = resp.json()
                suggestions = data[1] if len(data) > 1 else []
                
                for suggestion in suggestions[:10]:
                    if suggestion.lower() != keyword.lower() and len(suggestion) >= 3:
                        related.append((suggestion, suggestion))
        except Exception as e:
            logger.debug(f"Google autocomplete failed: {e}")
        
        # 🔥 방법 2: 제품 검색어 추가
        if len(related) < 3:
            try:
                url = "http://suggestqueries.google.com/complete/search"
                params = {
                    "client": "firefox",
                    "q": f"buy {keyword}",  # 구매 의도 키워드
                }
                resp = requests.get(url, params=params, timeout=5)
                if resp.status_code == 200:
                    data = resp.json()
                    suggestions = data[1] if len(data) > 1 else []
                    
                    for suggestion in suggestions[:5]:
                        if suggestion.lower() != keyword.lower():
                            related.append((suggestion, suggestion))
            except Exception:
                pass
        
        # 🔥 방법 3: DuckDuckGo Autocomplete
        if len(related) < 3:
            try:
                url = "https://duckduckgo.com/ac/"
                params = {"q": keyword}
                resp = requests.get(url, params=params, timeout=5)
                if resp.status_code == 200:
                    data = resp.json()
                    for item in data[:8]:
                        phrase = item.get("phrase", "")
                        if phrase and phrase.lower() != keyword.lower():
                            related.append((phrase, phrase))
            except Exception:
                pass
        
        # 🔥 방법 4: 한국어 키워드로 쿠팡 자동완성
        if len(related) < 4:
            try:
                # 키워드를 한글로도 시도
                url = "https://www.coupang.com/ac/v1"
                params = {"q": keyword}
                headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
                resp = requests.get(url, params=params, headers=headers, timeout=5)
                if resp.status_code == 200:
                    data = resp.json()
                    for item in data.get("suggestions", [])[:5]:
                        text = item.get("text", "") or item.get("keyword", "")
                        if text and text.lower() != keyword.lower():
                            related.append((text, keyword))
            except Exception:
                pass
        
        # 🔥 폴백: API 실패 시 키워드 변형으로 직접 생성
        if not related:
            related = [
                (f"{keyword}", keyword),
                (f"{keyword} 추천", f"best {keyword}"),
                (f"{keyword} 구매", f"{keyword} buy"),
            ]
        
        # 중복 제거
        seen = set()
        unique = []
        for kr, en in related:
            key = en.lower()
            if key not in seen:
                seen.add(key)
                unique.append((kr, en))
        
        return unique[:10]
        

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
        self._generate_conclusion()
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = self._get_topic_korean()
        count = len(self.articles)
        return f'''
<section style="margin:55px 0;">
  <div style="background:linear-gradient(135deg,#1a1a2e 0%,#16213e 100%);color:white;padding:36px;border-radius:20px;margin-bottom:24px;">
    <h2 style="font-size:24px;margin-bottom:18px;">📌 Conclusion & Summary</h2>
    <p style="font-size:14px;margin-bottom:18px;opacity:0.85;">Today: {count} articles on {topic_name}</p>
    <p style="font-size:16px;line-height:2.0;margin:0;">{self._conclusion_en}</p>
  </div>
  <div style="background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);color:white;padding:36px;border-radius:20px;">
    <h2 style="font-size:24px;margin-bottom:18px;">📝 결론 및 요약</h2>
    <p style="font-size:14px;margin-bottom:18px;opacity:0.85;">오늘: {topic_ko} {count}개 기사</p>
    <p style="font-size:16px;line-height:2.0;margin:0;">{self._conclusion_ko}</p>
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
  <h3 style="margin-top:0;font-size:19px;color:#333;">📚 References / 참고 자료</h3>
  <ul style="margin:0;padding-left:24px;line-height:1.7;">{"".join(items)}</ul>
</section>'''

    def _build_footer(self) -> str:
        """푸터 - 영어/한글 둘 다"""
        return f'''
<div style="margin-top:50px;padding:30px;background:linear-gradient(135deg,#f8f9fa,#e9ecef);border-radius:15px;text-align:center;">
  <h3 style="margin:0 0 15px 0;font-size:20px;color:#333;">💡 Our Promise / 우리의 약속</h3>
  
  <div style="display:flex;flex-wrap:wrap;gap:20px;justify-content:center;margin-bottom:20px;">
    <div style="flex:1;min-width:280px;max-width:400px;text-align:left;padding:15px;background:white;border-radius:10px;">
      <p style="margin:0;font-size:13px;color:#666;font-weight:bold;margin-bottom:10px;">🇺🇸 English</p>
      <p style="margin:0;color:#555;line-height:1.7;font-size:14px;">
        In the age of AI and content overload,<br>
        we deliver <strong>quality insights</strong>.<br>
        Actionable advice, honest reviews,<br>
        and trustworthy information.
      </p>
    </div>
    <div style="flex:1;min-width:280px;max-width:400px;text-align:left;padding:15px;background:white;border-radius:10px;">
      <p style="margin:0;font-size:13px;color:#666;font-weight:bold;margin-bottom:10px;">🇰🇷 한국어</p>
      <p style="margin:0;color:#555;line-height:1.7;font-size:14px;">
        AI 시대, 압도적인 콘텐츠 속에서<br>
        우리는 <strong>퀄리티 있는 Insight</strong>를 제공합니다.<br>
        실행 가능한 조언, 솔직한 리뷰,<br>
        그리고 신뢰할 수 있는 정보를 약속합니다.
      </p>
    </div>
  </div>
  
  <p style="margin:0;font-size:13px;color:#888;">
    We cover both trendy and classic, new and proven.<br>
    트렌디한 것과 클래식한 것, 새로운 것과 검증된 것을 함께 다룹니다.
  </p>
</div>

<div style="margin-top:20px;text-align:center;font-size:12px;color:#999;">
  <p style="margin:5px 0;">© {datetime.now().year} Daily Insight | AI-Powered, Human-Curated</p>
  <p style="margin:5px 0;">For informational purposes only. Not a substitute for professional advice.<br>정보 제공 목적이며, 전문가 상담을 대체하지 않습니다.</p>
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
                self._build_article_sections(),
                self._build_adsense(),
                self._build_product_section(),
                self._build_adsense(),
                self._build_conclusion_section(),
                self._build_sources(),
                self._build_footer(),
                f'<footer style="text-align:center;padding:32px;color:#888;font-size:13px;border-top:2px solid #e0e0e0;margin-top:50px;"><p style="margin:6px 0;">AI Generated Content / AI 자동 생성</p><p style="margin:6px 0;">© {datetime.now().year} Auto Post Daily</p></footer>'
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
