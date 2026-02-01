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


    def _get_article_product_link(self, article_index: int, use_amazon: bool = False) -> Tuple[str, str, str, str]:
        """기사별 제품 링크 생성 - 아마존만 영어 강제"""
        
        if article_index < len(self.articles):
            article = self.articles[article_index]
            goods_keywords = article.get("goods_keywords", [])
            
            if goods_keywords:
                idx = article_index % len(goods_keywords)
                keyword_item = goods_keywords[idx]
                
                # (한글, 영어) 튜플인 경우
                if isinstance(keyword_item, tuple) and len(keyword_item) == 2:
                    keyword_ko, keyword_en = keyword_item
                elif isinstance(keyword_item, list) and len(keyword_item) == 2:
                    keyword_ko, keyword_en = keyword_item[0], keyword_item[1]
                else:
                    keyword_ko = str(keyword_item)
                    keyword_en = str(keyword_item)
                
                if use_amazon:
                    # ===== 아마존: 영어만! =====
                    # 한글이 포함되어 있으면 영어로 변환
                    search_keyword = keyword_en
                    if re.search(r'[가-힣]', search_keyword):
                        search_keyword = self._korean_to_english_keyword(keyword_ko)
                    
                    search_url = f"https://www.amazon.com/s?k={quote_plus(search_keyword)}"
                    return search_url, "Amazon", keyword_ko, search_keyword
                else:
                    # ===== 쿠팡: 원래 키워드 사용 (한글이든 영어든) =====
                    search_url = f"https://www.coupang.com/np/search?q={quote_plus(keyword_ko)}"
                    return search_url, "쿠팡", keyword_ko, keyword_en
        
        return self._get_default_product_link(article_index, use_amazon)


    def _korean_to_english_keyword(self, korean: str) -> str:
        """한글 키워드를 영어로 변환 (아마존용)"""
        korean_to_english = {
            # 영화
            "영화": "Movie", "포스터": "Poster", "블루레이": "Blu-ray",
            "홈시어터": "Home Theater", "프로젝터": "Projector",
            # 음악
            "헤드폰": "Headphones", "이어폰": "Earbuds", "스피커": "Speaker",
            "앨범": "Album", "LP": "Vinyl Record",
            # 책
            "도서": "Book", "책": "Book", "베스트셀러": "Bestseller",
            # IT
            "스마트폰": "Smartphone", "노트북": "Laptop", "태블릿": "Tablet",
            # 게임
            "게임": "Game", "게이밍": "Gaming", "콘솔": "Console",
            # 패션
            "의류": "Clothing", "가방": "Bag", "신발": "Shoes",
            # 기타
            "추천": "Best", "인기": "Popular",
        }
        
        # 정확한 매칭
        if korean in korean_to_english:
            return korean_to_english[korean]
        
        # 부분 매칭
        for ko, en in korean_to_english.items():
            if ko in korean:
                return en
        
        # 주제 기반 기본값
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
        self._conclusion_ko = safe_translate(self._conclusion_en)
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
                # 영화는 "Review / 리뷰" 추가
                title_en = f"{movie_title_en or movie_title}{year_str} Review"
                title_ko = translate_title(movie_title_en or movie_title)
                if title_ko and title_ko != title_en:
                    title_ko = f"{title_ko}{year_str} 리뷰"
                else:
                    title_ko = f"{movie_title}{year_str} 리뷰"
                return title_en, title_ko
                
            elif artist and song_title:
                # 음악은 "Review / 리뷰" 추가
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
        

    def _build_hero_section(self) -> str:
        """히어로 섹션 - 블로거 썸네일 클릭 가능"""
        img = self._get_article_image(0, 0)
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = self._get_topic_korean()
        
        # 이미지 URL 안전하게 추출
        if isinstance(img, dict):
            img_url = img.get('url', '')
        elif isinstance(img, str):
            img_url = img
        else:
            img_url = ""
        
        if not img_url or not img_url.startswith("http"):
            img_url = f"https://via.placeholder.com/1200x500/333/fff?text={quote_plus(topic_name)}"
        
        # 블로거용 플레이스홀더
        placeholder = "BLOGGER_SELF_LINK_PLACEHOLDER"
        
        # 음악/영화면 제목에 리뷰 추가
        topic_lower = self.topic.lower()
        if "music" in topic_lower:
            topic_name = f"{topic_name} Review"
            topic_ko = f"{topic_ko} 리뷰"
        elif "movie" in topic_lower:
            topic_name = f"{topic_name} Review"
            topic_ko = f"{topic_ko} 리뷰"
        
        return f'''<div style="position:relative;margin-bottom:35px;">
<a href="{placeholder}" style="display:block;cursor:pointer;text-decoration:none;" onclick="if(this.href.indexOf('PLACEHOLDER')>-1){{window.location.reload();return false;}}">
<img src="{img_url}" alt="{topic_name}" style="width:100%;height:500px;object-fit:cover;border-radius:20px;box-shadow:0 6px 25px rgba(0,0,0,0.15);cursor:pointer;" onerror="this.src='https://via.placeholder.com/1200x500/333/fff?text=Image'">
</a>
<div style="position:absolute;bottom:30px;left:30px;background:rgba(0,0,0,0.85);color:white;padding:22px 32px;border-radius:14px;max-width:85%;pointer-events:none;">
<h1 style="margin:0;font-size:30px;line-height:1.3;">{topic_name}</h1>
<p style="margin:10px 0 0 0;font-size:17px;opacity:0.9;">{topic_ko}</p>
</div>
</div>'''
        
    def _build_intro(self) -> str:
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = self._get_topic_korean()
        count = len(self.articles)
        intro_en = f"Welcome! Today's {topic_name} digest brings you {count} curated articles."
        intro_ko = safe_translate(intro_en)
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

    def _build_adsense(self) -> str:
        if not (self.adsense_client and self.adsense_slot):
            return ""
        return f'<div style="margin:35px 0;text-align:center;min-height:100px;"><ins class="adsbygoogle" style="display:block" data-ad-client="{self.adsense_client}" data-ad-slot="{self.adsense_slot}" data-ad-format="auto" data-full-width-responsive="true"></ins><script>(adsbygoogle = window.adsbygoogle || []).push({{}});</script></div>'


    def _generate_insight_html(self, article: dict, index: int) -> str:
        """Insight 섹션 HTML 생성"""
        topic_lower = self.topic.lower()
        category = article.get("category", "trending")
        title = article.get("title", "")
        
        # 주제별 Insight
        insights = {
            "fashion": {
                "title": "💡 Insight: 스타일 vs 트렌드",
                "content_classic": "클래식 아이템은 투자 가치가 있다. 5년 후에도 입을 수 있는지 생각해보자.",
                "content_trending": "지금 핫하지만, 6개월 후에도 입을 수 있는지 스스로 물어보자.",
                "action": "옷장에 이미 있는 것과 조합 가능한가? 3가지 이상 다른 스타일로 연출 가능한가?",
            },
            "tech": {
                "title": "💡 Insight: 진짜 혁신인가?",
                "content_classic": "빅테크 기업의 발표는 항상 검증이 필요하다. 발표 vs 실제 출시 vs 실사용 사이에는 간극이 있다.",
                "content_trending": "스타트업 제품은 비전과 현재 상태를 구분해서 봐야 한다.",
                "action": "얼리어답터 리뷰 최소 3개 확인. 6개월 기다렸다 구매해도 늦지 않다.",
            },
            "music": {
                "title": "💡 Insight: 이 음악이 특별한 이유",
                "content_classic": "레전드는 이유가 있다. 수십 년이 지나도 여전히 심장을 울리는 이 곡, 단순히 '좋다'를 넘어서 음악사에 한 획을 그은 작품이다. 프로덕션, 가사, 멜로디 모든 요소가 완벽에 가깝다.",
                "content_trending": "지금 핫한 이유가 있다. 하지만 1년 후에도 듣고 있을까? 트렌드를 넘어 클래식이 될 잠재력이 있는지 귀 기울여 들어보자.",
                "action": "헤드폰으로 다시 듣기. 가사 읽으며 듣기. 앨범 전체를 순서대로 듣기. 이 아티스트의 다른 앨범도 탐색.",
            },
            "movie": {
                "title": "💡 Insight: 이 영화가 남긴 것",
                "content_classic": "명작은 시간이 증명한다. 이 영화가 수십 년간 회자되는 이유는 단순한 재미를 넘어서 인간에 대한 깊은 통찰이 있기 때문이다. 미장센, 연기, 각본 모든 것이 조화를 이룬다.",
                "content_trending": "화제작이지만, 10년 후에도 이야기될까? 당장의 흥행과 오래 남는 가치는 다르다. 어떤 장면이, 어떤 대사가 ���음에 남았는지 생각해보자.",
                "action": "감독의 전작 1편 보기. 원작이 있다면 읽어보기. 다른 사람과 영화에 대해 대화하기. 일주일 후 다시 생각나는 장면 적어보기.",
            },
            "health": {
                "title": "💡 Insight: 건강 정보 검증법",
                "content_classic": "이 검증된 건강 상식은 수십 년간 연구로 뒷받침된다.",
                "content_trending": "새로운 트렌드는 아직 장기 데이터가 부족하다. 조심스럽게 접근하자.",
                "action": "급격한 변화보다 작은 습관 변화. 의사/전문가 상담 먼저.",
            },
            "economy": {
                "title": "💡 Insight: 숫자 뒤에 숨은 이야기",
                "content_classic": "기본 경제 원칙은 수십 년간 검증됐다. 기초를 무시하지 말자.",
                "content_trending": "핫이슈에 휩쓸리지 말고, 장기적 관점을 유지하자.",
                "action": "한 소스만 보지 말고 3개 이상 교차 확인. 숫자보다 '왜?'에 집중.",
            },
            "coffee": {
                "title": "💡 Insight: 커피 한 잔의 가치",
                "content_classic": "원산지 커피의 진가는 그 땅의 기후, 고도, 토양이 만들어낸 맛의 복잡성에 있다.",
                "content_trending": "새로운 추출법은 다른 맛의 스펙트럼을 열어준다.",
                "action": "같은 원두로 다른 추출법 시도해보기. 맛 노트 기록하는 습관.",
            },
            "gaming": {
                "title": "💡 Insight: 게임의 진짜 가치",
                "content_classic": "이 명작이 수십 년간 사랑받는 이유는 게임플레이의 본질에 충실하기 때문이다.",
                "content_trending": "새 게임의 혁신이 진짜인지, 기존 것의 리스킨인지 구별하자.",
                "action": "플레이 시간 설정하고 지키기. 게임에서 배운 것 현실에 적용해보기.",
            },
            "travel": {
                "title": "💡 Insight: 여행의 진짜 목적",
                "content_classic": "이 절경은 수천 년간 사람들에게 경외감을 줬다.",
                "content_trending": "트렌디한 여행지는 혼잡할 수 있다. 오프시즌을 노려보자.",
                "action": "여행 전 그 장소의 역사/문화 공부. 계획되지 않은 시간 남겨두기.",
            },
            "book": {
                "title": "💡 Insight: 독서의 복리 효과",
                "content_classic": "이 클래식이 수십 년간 읽히는 이유는 보편적 진실을 담고 있기 때문이다.",
                "content_trending": "베스트셀러라고 다 좋은 건 아니다. 리뷰보다 목차와 첫 장을 읽어보자.",
                "action": "읽기 전: 이 책에서 뭘 얻고 싶은가? 읽은 후: 핵심 3가지 요약 + 1가지 실행.",
            },
            "k-beauty": {
                "title": "💡 Insight: 스킨케어의 본질",
                "content_classic": "히알루론산, 레티놀 같은 검증된 성분에 집중하자.",
                "content_trending": "새 트렌드 성분은 효과가 있을 수 있지만 장기 데이터는 부족하다.",
                "action": "기본에 충실: 세안 → 보습 → 자외선 차단. 한 번에 하나씩 바꾸기.",
            },
            "pets": {
                "title": "💡 Insight: 반려동물과의 관계",
                "content_classic": "이 인기 품종의 특성을 이해하면 더 행복한 동거가 가능하다.",
                "content_trending": "펫테크 제품은 편리하지만 진짜 교감을 대체할 순 없다.",
                "action": "입양 전 최소 1개월 고민 기간. 10-15년 함께할 준비 됐는지 자문.",
            },
            "parenting": {
                "title": "💡 Insight: 육아의 본질",
                "content_classic": "이 발달 단계 지식은 수십 년 연구로 검증됐지만, 개인차가 있음을 기억하자.",
                "content_trending": "새로운 육아 트렌드는 좋은 아이디어일 수 있지만, 장기 데이터는 부족하다.",
                "action": "비교하지 않기. 완벽하려 하지 말고 '충분히 좋은' 부모 되기.",
            },
            "fitness": {
                "title": "💡 Insight: 운동의 지속가능성",
                "content_classic": "스쿼트, 푸시업 같은 기본 운동은 어디서든 할 수 있고 효과가 검증됐다.",
                "content_trending": "새로운 운동 트렌드는 재미있지만, 기본기 없이 시작하면 부상 위험이 있다.",
                "action": "완벽한 계획 < 불완전한 실행. 작게 시작: 5분이라도 매일.",
            },
            "food": {
                "title": "💡 Insight: 요리의 진짜 가치",
                "content_classic": "이 클래식 요리를 마스터하면 변형이 무한하다. 기본기가 실력이다.",
                "content_trending": "트렌디한 레시피는 재미있지만, 매일 해먹기엔 복잡할 수 있다.",
                "action": "주 1회 새 레시피 도전. 실패해도 OK, 다음에 뭘 바꿀지 메모.",
            },
            "blockchain": {
                "title": "💡 Insight: 크립토, 투기인가 투자인가?",
                "content_classic": "비트코인/이더리움 같은 메이저 코인은 변동성이 있지만 수년간 검증됐다.",
                "content_trending": "신규 코인/밈코인은 99%가 0이 될 수 있음을 인지하자.",
                "action": "전체 자산의 5-10% 이내로 제한. DYOR (Do Your Own Research).",
            },
        }
        
        # 주제 매칭
        insight_data = None
        for key in insights:
            if key in topic_lower:
                insight_data = insights[key]
                break
        
        # 기본 Insight
        if not insight_data:
            insight_data = {
                "title": "💡 Insight: 정보를 지혜로",
                "content_classic": "검증된 정보에 집중하자.",
                "content_trending": "새로운 정보는 비판적으로 바라보자.",
                "action": "읽은 것 중 1가지만 오늘 적용해보기.",
            }
        
        # 카테고리에 따라 내용 선택
        content = insight_data["content_classic"] if category == "classic" else insight_data["content_trending"]
        
        return f'''
<div style="background:linear-gradient(135deg,#f8f9fa,#e9ecef);padding:25px;border-radius:15px;margin:25px 0;border-left:4px solid #667eea;">
  <h3 style="margin:0 0 15px 0;font-size:18px;color:#333;">{insight_data["title"]}</h3>
  <p style="margin:0 0 15px 0;font-size:15px;line-height:1.8;color:#444;">{content}</p>
  <div style="background:white;padding:15px;border-radius:10px;margin-top:15px;">
    <p style="margin:0;font-size:14px;color:#666;"><strong>🎯 실행 포인트:</strong> {insight_data["action"]}</p>
  </div>
</div>'''

    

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

**감정적 표현 예시:**
- "이 곡의 인트로가 시작되는 순간, 시간이 멈춘다"
- "프로듀서의 디테일이 미쳤다, 헤드폰으로 들으면 새로운 소리가 계속 들린다"
- "이런 곡이 어떻게 탄생했는지 알면 더 소름 돋는다"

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

**감정적 표현 예시:**
- "이 장면에서 숨이 멎었다, 감독이 미쳤다"
- "배우의 눈빛 하나로 모든 게 설명된다"
- "엔딩 크레딧이 올라가는데 자리에서 일어날 수가 없었다"

Title: {title}
Year: {year}
"""
        
        return ""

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
                
                if len(text_en) < 500:
                    text_en = self._expand_content(title, text_en, domain)
                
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
                            # 음악/영화는 추가 컨텍스트 포함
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
        """추천 제품 섹션 - AI 이미지 + 아마존 영어 검색"""
        topic_ko = self._get_topic_korean()
        topic_name = self.topic.replace("-", " ").title()
        logger.info(f"Product section: {len(self.ai_images) if self.ai_images else 0} AI images available")

        
        # (한글, 영어) 튜플
        TOPIC_KEYWORDS = {
            "movie": [("영화 포스터", "Movie Poster"), ("블루레이", "Blu-ray DVD"), ("홈시어터", "Home Theater System"), ("프로젝터", "4K Projector"), ("사운드바", "Soundbar Speaker"), ("팝콘 메이커", "Popcorn Maker Machine")],
            "music": [("헤드폰", "Wireless Headphones"), ("블루투스 스피커", "Bluetooth Speaker"), ("LP 플레이어", "Vinyl Record Player"), ("음악 앨범", "Music Album CD"), ("마이크", "Studio Microphone"), ("오디오 믹서", "Audio Mixer")],
            "k-cafe": [("커피원두", "Coffee Beans"), ("에스프레소머신", "Espresso Machine"), ("핸드드립", "Pour Over Coffee"), ("커피그라인더", "Coffee Grinder"), ("커피잔", "Coffee Mug Set"), ("모카포트", "Moka Pot")],
            "coffee": [("커피원두", "Coffee Beans"), ("에스프레소머신", "Espresso Machine"), ("핸드드립", "Pour Over Coffee"), ("커피그라인더", "Coffee Grinder"), ("커피잔", "Coffee Mug Set"), ("모카포트", "Moka Pot")],
            "fitness": [("운동복", "Workout Clothes"), ("요가매트", "Yoga Mat"), ("덤벨", "Adjustable Dumbbells"), ("런닝화", "Running Shoes"), ("프로틴", "Whey Protein Powder"), ("스마트워치", "Fitness Smartwatch")],
            "it-tech": [("스마트폰", "Smartphone Unlocked"), ("노트북", "Laptop Computer"), ("무선이어폰", "Wireless Earbuds"), ("스마트워치", "Smart Watch"), ("태블릿", "Tablet"), ("고속충전기", "Fast Charger")],
            "blockchain": [("하드웨어월렛", "Hardware Wallet Crypto"), ("비트코인", "Bitcoin Book"), ("블록체인도서", "Blockchain Guide Book"), ("모니터", "Trading Monitor"), ("보안USB", "Security USB Drive"), ("마우스패드", "Large Desk Pad")],
            "k-beauty": [("스킨케어", "Korean Skincare Set"), ("마스크팩", "Korean Face Mask"), ("선크림", "Korean Sunscreen"), ("클렌저", "Gentle Cleanser"), ("세럼", "Hyaluronic Acid Serum"), ("토너", "Hydrating Toner")],
            "fashion": [("의류", "Fashion Clothing"), ("가방", "Designer Bag"), ("신발", "Sneakers Shoes"), ("액세서리", "Fashion Accessories"), ("시계", "Wrist Watch"), ("선글라스", "Sunglasses")],
            "book": [("베스트셀러", "Bestseller Books"), ("자기계발", "Self Help Book"), ("소설", "Fiction Novel"), ("에세이", "Essay Book"), ("경제경영", "Business Book"), ("독서등", "Reading Light")],
            "health": [("비타민", "Multivitamin"), ("건강보조제", "Health Supplements"), ("마사지건", "Massage Gun"), ("체중계", "Smart Scale"), ("혈압계", "Blood Pressure Monitor"), ("휴식용품", "Relaxation Products")],
            "travel": [("캐리어", "Luggage Suitcase"), ("여행가방", "Travel Backpack"), ("여권케이스", "Passport Holder"), ("목베개", "Travel Neck Pillow"), ("어댑터", "Universal Travel Adapter"), ("카메라", "Travel Camera")],
            "gaming": [("게이밍마우스", "Gaming Mouse"), ("게이밍키보드", "Gaming Keyboard"), ("게이밍헤드셋", "Gaming Headset"), ("게이밍모니터", "Gaming Monitor"), ("게이밍의자", "Gaming Chair"), ("게임패드", "Game Controller")],
            "pets": [("강아지사료", "Dog Food Premium"), ("고양이장난감", "Cat Toys"), ("펫간식", "Pet Treats"), ("펫침대", "Pet Bed"), ("목줄", "Dog Leash"), ("펫캐리어", "Pet Carrier")],
            "food": [("에어프라이어", "Air Fryer"), ("믹서기", "Blender"), ("냄비세트", "Cookware Set"), ("칼세트", "Kitchen Knife Set"), ("도마", "Cutting Board"), ("요리책", "Cookbook")],
            "parenting": [("육아용품", "Baby Products"), ("유아도서", "Children Books"), ("유모차", "Baby Stroller"), ("아기띠", "Baby Carrier"), ("젖병", "Baby Bottles"), ("기저귀", "Diapers")],
            "economy": [("재테크도서", "Investing Book"), ("주식입문", "Stock Market Book"), ("경제신문", "Financial News"), ("계산기", "Financial Calculator"), ("다이어리", "Planner"), ("노트북", "Laptop")],
        }
        
        topic_key = self.topic.lower().replace(" ", "-")
        keywords = TOPIC_KEYWORDS.get(topic_key, [
            (topic_ko, topic_name),
            (f"{topic_ko} 추천", f"Best {topic_name}"),
            (f"{topic_ko} 인기", f"Popular {topic_name}"),
            (f"{topic_ko} 베스트", f"Top {topic_name}"),
            (f"{topic_ko} 필수템", f"{topic_name} Essentials"),
            (f"{topic_ko} 선물", f"{topic_name} Gift"),
        ])
        
        while len(keywords) < 6:
            keywords.append((topic_ko, topic_name))
        
        cards = []
        for i in range(6):
            use_amazon = (i % 2 == 1)
            keyword_ko, keyword_en = keywords[i][:2]
            
            if use_amazon:
                # 아마존은 영어로 검색
                link = f"https://www.amazon.com/s?k={quote_plus(keyword_en)}"
                store, btn_bg = "Amazon", "#FF9900"
                display_keyword = keyword_en  # 영어 표시
            else:
                # 쿠팡은 한글로 검색
                link = f"https://www.coupang.com/np/search?q={quote_plus(keyword_ko)}"
                store, btn_bg = "쿠팡", "#E4002B"
                display_keyword = keyword_ko  # 한글 표시
            
            # ===== AI 이미지 강제 적용 =====
            img_url = ""
            if self.ai_images:
                img_idx = i % len(self.ai_images)
                img_url = self.ai_images[img_idx] if img_idx < len(self.ai_images) else ""
            
            if img_url and str(img_url).startswith("http") and "placeholder" not in img_url.lower():
                img_html = f'''<div style="width:100%;height:120px;overflow:hidden;border-radius:12px 12px 0 0;background:#f5f5f5;">
<img src="{img_url}" alt="{keyword_en}" style="width:100%;height:100%;object-fit:cover;display:block;">
</div>'''
            else:
                # 그라데이션 폴백
                gradients = [
                    "linear-gradient(135deg, #667eea 0%, #764ba2 100%)",
                    "linear-gradient(135deg, #f093fb 0%, #f5576c 100%)",
                    "linear-gradient(135deg, #4facfe 0%, #00f2fe 100%)",
                    "linear-gradient(135deg, #43e97b 0%, #38f9d7 100%)",
                    "linear-gradient(135deg, #fa709a 0%, #fee140 100%)",
                    "linear-gradient(135deg, #a8edea 0%, #fed6e3 100%)",
                ]
                emojis = ["☕", "🛍️", "🎵", "🎬", "📚", "💄"]
                img_html = f'''<div style="width:100%;height:120px;display:flex;align-items:center;justify-content:center;background:{gradients[i % len(gradients)]};border-radius:12px 12px 0 0;">
<span style="font-size:40px;">{emojis[i % len(emojis)]}</span>
</div>'''
            
            cards.append(f'''<div style="background:white;border-radius:12px;overflow:hidden;box-shadow:0 4px 15px rgba(0,0,0,0.1);width:calc(33.33% - 12px);min-width:150px;max-width:200px;">
<a href="{link}" target="_blank" rel="noopener nofollow" style="text-decoration:none;display:block;">
{img_html}
<div style="padding:14px;text-align:center;">
<div style="font-size:13px;font-weight:bold;color:#333;margin-bottom:4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{display_keyword}</div>
<div style="font-size:11px;color:#666;margin-bottom:10px;">{keyword_ko if use_amazon else keyword_en}</div>
<span style="background:{btn_bg};color:white;padding:8px 16px;border-radius:6px;font-size:11px;font-weight:bold;display:inline-block;">🛒 {store}</span>
</div>
</a>
</div>''')
        
        # 로그 추가
        logger.info(f"Product section: {len(self.ai_images)} AI images available")
        
        return f'''
<section style="margin:50px 0;padding:30px;background:linear-gradient(135deg,#f5f7fa 0%,#e4e8ec 100%);border-radius:20px;">
<h2 style="font-size:22px;text-align:center;margin:0 0 10px 0;color:#333;">🛍️ 추천 제품 / Recommended Products</h2>
<p style="text-align:center;color:#666;margin:0 0 20px 0;font-size:13px;">클릭하면 상품 페이지로 이동합니다</p>
<div style="display:flex;flex-wrap:wrap;gap:15px;justify-content:center;">
{"".join(cards)}
</div>
</section>'''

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
                self._build_footer(),  # ← 추가!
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
