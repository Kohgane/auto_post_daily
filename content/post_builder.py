# -*- coding: utf-8 -*-
"""
포스트 빌더 - Phase 1 개선
- filler 문장 완전 제거
- 크롤 이미지 우선, AI 이미지는 보조
- 번역 청크 처리로 끝까지 완료
- 기사 5~6개로 확대
- 결론 기반 함축 제목 (영/한)
- 추천 제품은 크롤 본문에서 동적 추출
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
    "international-affairs": "국제정세 서적",
    "world-news": "세계뉴스",
    "sports": "스포츠 용품",
    "science": "과학 도서",
    "art": "아트 용품",
    "education": "교육 도서",
    "interior": "인테리어 소품",
    "automotive": "자동차 용품",
    "environment": "친환경 용품",
    "politics": "정치 서적",
    "business": "비즈니스 도서",
}

# 기사 최대 수 (기존 3 → 6)
MAX_ARTICLES = 6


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
        topic_ko = self._get_topic_korean()
        topic_en = self.topic.replace("-", " ").title()
        if use_amazon:
            return f"https://www.amazon.com/s?k={quote_plus(topic_en)}", "Amazon", topic_ko, topic_en
        else:
            return f"https://www.coupang.com/np/search?q={quote_plus(topic_ko)}", "쿠팡", topic_ko, topic_en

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
        """크롤 이미지 수집 — 최대한 많이 수집 + 원문 페이지에서 보충"""
        for i, art in enumerate(self.articles):
            images = []
            # 1. og:image
            if art.get("og_image") and str(art["og_image"]).startswith("http"):
                images.append(art["og_image"])
                if not self.featured_image:
                    self.featured_image = art["og_image"]
            # 2. 크롤러가 수집한 images
            for img in art.get("images", []):
                if img and str(img).startswith("http") and img not in images:
                    images.append(img)
            
            # 3. 이미지가 부족하면 원문 페이지에서 직접 수집
            if len(images) < 2 and art.get("url"):
                try:
                    scraped = self._scrape_images_from_url(art["url"])
                    for img in scraped:
                        if img not in images:
                            images.append(img)
                        if len(images) >= 5:
                            break
                except Exception as e:
                    logger.debug(f"Image scrape failed for article {i}: {e}")
            
            self._article_images[i] = {
                "images": images, 
                "source_url": art.get("url", ""), 
                "domain": art.get("domain", "")
            }
            logger.info(f"Article {i}: collected {len(images)} crawl images")
            
    
    def _scrape_images_from_url(self, url: str) -> list:
        """원문 URL에서 이미지 URL 수집 (아이콘/로고/광고 필터)"""
        images = []
        try:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            }
            resp = requests.get(url, headers=headers, timeout=10, allow_redirects=True)
            if resp.status_code != 200:
                return images
            
            html = resp.text
            
            # og:image 추출
            og_match = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']', html, re.IGNORECASE)
            if not og_match:
                og_match = re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']', html, re.IGNORECASE)
            if og_match:
                og_url = og_match.group(1)
                if og_url.startswith("http") and self._is_content_image(og_url):
                    images.append(og_url)
            
            # <img> 태그 수집
            img_matches = re.findall(r'<img[^>]+src=["\']([^"\']+)["\']', html, re.IGNORECASE)
            for img_url in img_matches:
                if not img_url.startswith("http"):
                    continue
                if img_url in images:
                    continue
                if not self._is_content_image(img_url):
                    continue
                images.append(img_url)
                if len(images) >= 6:
                    break
        except Exception as e:
            logger.debug(f"Scrape images error: {e}")
        
        return images
    
    def _is_content_image(self, url: str) -> bool:
        """콘텐츠 이미지인지 판별 (아이콘/로고/광고/추적 필터)"""
        url_lower = url.lower()
        # 제외 패턴
        skip_patterns = [
            "logo", "icon", "favicon", "avatar", "badge", "button",
            "banner", "ad-", "ads-", "advert", "pixel", "tracker",
            "spacer", "blank", "transparent", "placeholder",
            "1x1", "2x2", "loading", "spinner", "arrow",
            "social", "facebook", "twitter", "instagram", "linkedin",
            "share", "comment", "emoji", "smiley",
            "gravatar", "wp-content/plugins",
            ".svg", ".gif",  # SVG와 GIF는 대부분 아이콘
        ]
        for pattern in skip_patterns:
            if pattern in url_lower:
                return False
        
        # 너무 작은 이미지 (쿼리스트링에 크기 정보가 있는 경우)
        size_match = re.search(r'[?&](?:w|width|h|height)=(\d+)', url_lower)
        if size_match:
            size = int(size_match.group(1))
            if size < 100:
                return False
        
        return True
        

    def get_featured_image(self) -> str:
        if self.featured_image:
            return self.featured_image
        if self.ai_images:
            return self.ai_images[0]
        return f"https://via.placeholder.com/1200x630/333333/FFFFFF?text={quote_plus(self.topic)}"

    def _get_article_image(self, idx: int, img_idx: int = 0) -> Dict:
        """이미지 가져오기: 크롤 이미지 우선 → AI 이미지 보조"""
        if idx in self._article_images:
            images = self._article_images[idx]["images"]
            if img_idx < len(images):
                return {"url": images[img_idx], "source_url": self._article_images[idx]["source_url"]}
        # 크롤 이미지 없을 때만 AI 이미지
        if self.ai_images:
            return {"url": self.ai_images[idx % len(self.ai_images)], "source_url": ""}
        return {"url": "", "source_url": ""}

    
    def _get_all_article_images(self, idx: int) -> List[str]:
        """기사의 모든 이미지 — 크롤 이미지 최우선, AI 이미지는 크롤 0개일 때만"""
        images = []
        if idx in self._article_images:
            images.extend(self._article_images[idx]["images"])
        
        # 크롤 이미지가 아예 없을 때만 AI 이미지 1개 보충
        if len(images) == 0 and self.ai_images:
            # 기사별로 다른 AI 이미지 사용
            ai_img = self.ai_images[idx % len(self.ai_images)]
            images.append(ai_img)
        
        return images

    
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

    # ===== 번역 헬퍼: 청크 단위 완전 번역 =====
    def _translate_full(self, text: str) -> str:
        """텍스트를 청크로 나눠 끝까지 번역 완료 — translator 모듈 실패 시 GPT 직접 폴백"""
        if not text or len(text) < 30:
            return ""
        
        # 이미 한글이 충분히 포함되어 있으면 그대로 반환
        korean_chars = len(re.findall(r'[가-힣]', text))
        if korean_chars > len(text) * 0.3:
            return text
        
        # 1차: translator 모듈 사용
        if TRANSLATOR_AVAILABLE:
            if len(text) <= 3000:
                try:
                    result = safe_translate(text, max_length=8000, topic=self.topic)
                    if result and re.search(r'[가-힣]', result):
                        # 원문과 번역문이 같으면 실패로 간주
                        if result.strip() != text.strip():
                            return result
                except Exception as e:
                    logger.warning(f"Translation failed: {e}")
            else:
                # 3000자 초과: 문장 단위로 청크 분리
                sentences = self._split_sentences(text)
                chunks = []
                current_chunk = ""
                
                for sent in sentences:
                    if len(current_chunk) + len(sent) < 2500:
                        current_chunk += sent + " "
                    else:
                        if current_chunk.strip():
                            chunks.append(current_chunk.strip())
                        current_chunk = sent + " "
                if current_chunk.strip():
                    chunks.append(current_chunk.strip())
                
                logger.info(f"Translating in {len(chunks)} chunks (total {len(text)} chars)")
                
                translated_parts = []
                for i, chunk in enumerate(chunks):
                    try:
                        result = safe_translate(chunk, max_length=8000, topic=self.topic)
                        if result and re.search(r'[가-힣]', result) and result.strip() != chunk.strip():
                            translated_parts.append(result)
                            logger.info(f"Chunk {i+1}/{len(chunks)}: {len(result)} Korean chars ✅")
                        else:
                            # 실패한 청크는 GPT 폴백으로 개별 재시도
                            gpt_result = self._translate_with_gpt_fallback(chunk)
                            if gpt_result and re.search(r'[가-힣]', gpt_result):
                                translated_parts.append(gpt_result)
                                logger.info(f"Chunk {i+1}/{len(chunks)}: GPT fallback ✅")
                            else:
                                logger.warning(f"Chunk {i+1}/{len(chunks)}: All translation failed ❌")
                    except Exception as e:
                        logger.warning(f"Chunk {i+1} translation error: {e}")
                
                if translated_parts:
                    full_translation = "\n\n".join(translated_parts)
                    logger.info(f"Full translation: {len(full_translation)} chars from {len(chunks)} chunks")
                    return full_translation
        
        # 2차: GPT 직접 폴백
        logger.info("🔄 Translator unavailable or failed, using GPT direct fallback")
        return self._translate_with_gpt_fallback(text)
        
    
    def _translate_with_gpt_fallback(self, text: str) -> str:
        """OpenAI GPT 직접 호출 번역 폴백"""
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        if not api_key:
            logger.warning("No OPENAI_API_KEY for GPT translation fallback")
            return ""
        
        try:
            import openai
            client = openai.OpenAI(api_key=api_key)
            
            topic_ko = self._get_topic_korean()
            topic_name = self.topic.replace("-", " ").title()
            style = self._get_translation_style_guide()
            
            # 청크 분할 (3000자 단위)
            if len(text) <= 3000:
                chunks = [text]
            else:
                sentences = self._split_sentences(text)
                chunks = []
                current = ""
                for sent in sentences:
                    if len(current) + len(sent) < 2800:
                        current += sent + " "
                    else:
                        if current.strip():
                            chunks.append(current.strip())
                        current = sent + " "
                if current.strip():
                    chunks.append(current.strip())
            
            translated_parts = []
            for i, chunk in enumerate(chunks):
                try:
                    response = client.chat.completions.create(
                        model="gpt-4o-mini",
                        messages=[
                            {"role": "system", "content": f"""당신은 한국의 온라인 매거진 전문 번역가입니다.

규칙:
1. 영문을 자연스럽고 친근한 한국어로 완전히 번역하세요.
2. 번역체가 아닌, 한국어 원문처럼 자연스럽게 의역하세요.
3. 고유명사(브랜드, 인명)는 원문 그대로 유지하세요.
4. {style}
5. 설명/주석/메타 코멘트 절대 추가 금지.
6. "한국어 번역:" 같은 프리앰블 없이 번역문만 출력하세요."""},
                            {"role": "user", "content": f"주제: {topic_name} ({topic_ko})\n\n{chunk}"}
                        ],
                        temperature=0.4,
                        max_tokens=min(4000, max(len(chunk), 1000)),
                    )
                    result = response.choices[0].message.content.strip()
                    
                    # 프리앰블 제거
                    for prefix in ["한국어 번역:", "번역:", "Translation:", "---"]:
                        if result.startswith(prefix):
                            result = result[len(prefix):].strip()
                    
                    if result and re.search(r'[가-힣]', result):
                        translated_parts.append(result)
                        logger.info(f"GPT fallback chunk {i+1}/{len(chunks)}: {len(result)} chars ✅")
                except Exception as e:
                    logger.warning(f"GPT fallback chunk {i+1} error: {e}")
            
            if translated_parts:
                return " ".join(translated_parts)
                
        except Exception as e:
            logger.error(f"GPT translation fallback error: {e}")
        
        return ""

    def _generate_korean_summary(self, title: str, text: str) -> str:
        """번역 실패 시 GPT로 한글 요약 생성 (빈 칸 방지용)"""
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        if not api_key:
            return ""
        
        try:
            import openai
            client = openai.OpenAI(api_key=api_key)
            
            topic_ko = self._get_topic_korean()
            style = self._get_translation_style_guide()
            
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": f"""당신은 한국의 온라인 매거진 에디터입니다.
영문 기사를 읽고 한국어로 자연스럽게 재구성해주세요.

규칙:
1. 번역이 아닌, 한국어 기사를 새로 쓰듯 작성하세요.
2. 핵심 내용을 빠짐없이 담되, 같은 말을 반복하지 마세요.
3. {style}
4. 최소 5문장 이상, 구체적이고 정보가 풍부하게 작성하세요.
5. "한국어 번역:" 같은 프리앰블 없이 본문만 출력하세요."""},
                    {"role": "user", "content": f"주제: {topic_ko}\n제목: {title}\n\n본문:\n{text[:3000]}"}
                ],
                temperature=0.5,
                max_tokens=2000,
            )
            
            result = response.choices[0].message.content.strip()
            
            # 프리앰블 제거
            for prefix in ["한국어 번역:", "번역:", "Translation:", "---", "요약:"]:
                if result.startswith(prefix):
                    result = result[len(prefix):].strip()
            
            if result and re.search(r'[가-힣]', result) and len(result) > 50:
                logger.info(f"✅ Korean summary generated: {len(result)} chars")
                return result
                
        except Exception as e:
            logger.error(f"Korean summary generation error: {e}")
        
        return ""
        
    
    def _get_translation_style_guide(self) -> str:
        """주제별 번역 스타일"""
        topic_lower = self.topic.lower()
        styles = {
            "fashion": "패션 매거진처럼 세련되고 감각적으로 번역하세요. '~한 느낌', '트렌디한' 등 자연스러운 표현을 쓰세요.",
            "movie": "영화 리뷰처럼 생동감 있게. 연출, 연기, 스토리 관련 표현을 자연스럽게 쓰세요.",
            "music": "음악 리뷰처럼 감성적이고 전문적으로. 사운드, 프로덕션 용어를 활용하세요.",
            "economy": "경제 뉴스처럼 정확하고 간결하게. 금융 용어와 수치는 정확히 유지하세요.",
            "blockchain": "테크/금융 전문 매체처럼. 블록체인, 암호화폐 용어를 정확하게 쓰세요.",
            "it-tech": "IT 전문 매체처럼. 기술 용어는 한글(영문) 형식으로 표기하세요.",
            "book": "서평처럼 문학적이고 깊이 있게. 저자 의도를 정확히 전달하세요.",
            "travel": "여행 매거진처럼 생생하고 현장감 있게. 실용 정보를 강조하세요.",
            "food": "푸드 매거진처럼 맛과 식감을 생생하게 표현하세요.",
            "health": "건강 정보처럼 정확하고 신뢰감 있게 번역하세요.",
            "coffee": "카페/커피 전문 매거진처럼. 원두, 추출, 로스팅 전문 용어를 쓰세요.",
            "photo": "사진 전문 매거진처럼. 구도, 노출, 렌즈 등 전문 용어를 자연스럽게 쓰세요.",
            "k-beauty": "K뷰티 매거진처럼 친근하고 전문적으로. 성분, 텍스처 등 뷰티 용어를 쓰세요.",
            "k-cafe": "카페 리뷰처럼 분위기와 맛을 생생하게 전달하세요.",
            "self-improvement": "자기계발서처럼 동기부여가 되는 톤으로 번역하세요.",
            "gaming": "게임 매체처럼. 게임 용어를 자연스럽게 쓰세요.",
            "international-affairs": "국제 뉴스처럼. 외교, 정치 용어를 정확하게 쓰세요.",
        }
        for key, style in styles.items():
            if key in topic_lower:
                return style
        return "뉴스/매거진 톤으로 친근하고 자연스럽게 번역하세요."
        

    # ===== 결론 생성 (GPT) =====
    def _generate_conclusion(self):
        if self._conclusion_en:
            return
        
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = self._get_topic_korean()
        titles = [art.get("title", "")[:60] for art in self.articles[:MAX_ARTICLES] if art.get("title")]
        
        if titles:
            try:
                import openai
                api_key = os.getenv("OPENAI_API_KEY", "")
                if api_key:
                    client = openai.OpenAI(api_key=api_key)
                    titles_text = "\n".join([f"- {t}" for t in titles])
                    prompt = f"""다음은 오늘의 {topic_name} 관련 기사 제목들입니다:

{titles_text}

위 내용을 바탕으로:
1. 영어 요약 (2-3문장, 핵심 트렌드 위주, 구체적으로)
2. 한글 요약 (2-3문장, 자연스러운 한국어)

형식:
EN: [영어 요약]
KO: [한글 요약]"""
                    response = client.chat.completions.create(
                        model="gpt-4o-mini",
                        messages=[
                            {"role": "system", "content": "You are a content summarizer. Be concise, specific, and insightful. No filler."},
                            {"role": "user", "content": prompt}
                        ],
                        temperature=0.7,
                        max_tokens=400,
                    )
                    result = response.choices[0].message.content.strip()
                    if "EN:" in result and "KO:" in result:
                        parts = result.split("KO:")
                        self._conclusion_en = parts[0].replace("EN:", "").strip()
                        self._conclusion_ko = parts[1].strip()
                        return
            except Exception as e:
                logger.warning(f"GPT conclusion failed: {e}")
        
        # 폴백
        if self.articles:
            insights = []
            for art in self.articles[:MAX_ARTICLES]:
                content = self._clean_text(art.get("description", "") or art.get("text", ""))
                if content and len(content) > 30:
                    for s in self._split_sentences(content)[:2]:
                        if 30 < len(s) < 250:
                            insights.append(s)
                            break
            if insights:
                self._conclusion_en = " ".join(insights[:4])[:800]
        
        if not self._conclusion_en:
            self._conclusion_en = f"Today we covered {len(self.articles)} articles about {topic_name}. Stay updated with the latest trends."
        
        self._conclusion_ko = self._translate_full(self._conclusion_en)
        if not self._conclusion_ko or not re.search(r'[가-힣]', self._conclusion_ko):
            self._conclusion_ko = f"오늘 {topic_ko} 관련 {len(self.articles)}개의 기사를 다뤘습니다. 최신 트렌드를 확인해보세요."

    # ===== 제목: 결론 함축 요약 (영/한) =====
    def _generate_title(self) -> Tuple[str, str]:
        self._generate_conclusion()
        topic_key = self.topic.lower().replace(" ", "-")
        
        # 음악/영화 특별 처리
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
                title_ko = f"{title_ko}{year_str} 리뷰" if title_ko != title_en else f"{movie_title}{year_str} 리뷰"
                return title_en, title_ko
            elif artist and song_title:
                return f"{artist} - {song_title} Review", f"{artist} - {song_title} 리뷰"
            elif artist:
                return f"{artist} Music Review", f"{artist} 음악 리뷰"
        
        # GPT로 결론 기반 함축 제목 생성
        try:
            import openai
            api_key = os.getenv("OPENAI_API_KEY", "")
            if api_key and self._conclusion_en:
                client = openai.OpenAI(api_key=api_key)
                prompt = f"""Based on this summary, generate a concise article title in both English and Korean.
The title should be engaging, specific (not generic), and under 60 characters each.

Summary: {self._conclusion_en[:300]}
Topic: {self.topic}

Format:
EN: [English title]
KO: [Korean title]"""
                response = client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=[{"role": "system", "content": "Generate concise, specific article titles. No filler words."}, {"role": "user", "content": prompt}],
                    temperature=0.7, max_tokens=100,
                )
                result = response.choices[0].message.content.strip()
                if "EN:" in result and "KO:" in result:
                    parts = result.split("KO:")
                    title_en = parts[0].replace("EN:", "").strip()[:60]
                    title_ko = parts[1].strip()[:60]
                    if title_en and title_ko:
                        return title_en, title_ko
        except Exception as e:
            logger.debug(f"GPT title failed: {e}")
        
        # 폴백: 첫 기사 제목
        if self.articles and self.articles[0].get("title"):
            raw_title = str(self.articles[0]["title"])
            title_en = raw_title[:60].rstrip(".,;:-")
        else:
            title_en = f"{self.topic.replace('-', ' ').title()} Daily"
        title_ko = translate_title(title_en)
        return title_en, title_ko

    # ===== 서론 =====
    def _build_intro(self) -> str:
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = self._get_topic_korean()
        count = len(self.articles)
        
        highlights = []
        for a in self.articles[:4]:
            if a.get('title'):
                highlights.append(f"• {str(a.get('title', ''))[:55]}")
        highlights_text = "<br>".join(highlights) if highlights else f"• {topic_name} 최신 트렌드"
        
        return f'''
<div style="background:linear-gradient(135deg,#f8f9fa 0%,#e9ecef 100%);padding:32px;border-radius:20px;margin-bottom:40px;">
  <h2 style="margin-top:0;color:#222;font-size:26px;margin-bottom:10px;">📌 서론 / Introduction</h2>
  <div style="background:white;padding:22px;border-radius:14px;margin-bottom:20px;">
    <p style="font-size:16px;line-height:1.8;color:#333;margin:0;">
      Welcome to today's <strong>{topic_name}</strong> digest! We've curated <strong>{count} articles</strong> with the latest trends, reviews, and insights.
    </p>
  </div>
  <div style="background:linear-gradient(135deg,#e3f2fd 0%,#bbdefb 100%);padding:20px 24px;border-radius:12px;border-left:5px solid #1976D2;margin-bottom:20px;">
    <p style="font-size:15px;line-height:1.9;color:#333;margin:0;">
      💬 오늘의 <strong>{topic_ko}</strong> 다이제스트입니다! 최신 트렌드와 리뷰, 인사이트를 담은 <strong>{count}개의 기사</strong>를 엄선했습니다.
    </p>
  </div>
  <div style="background:white;padding:22px;border-radius:14px;">
    <p style="font-size:14px;color:#555;margin:0 0 14px 0;font-weight:bold;">📰 Today's Highlights</p>
    <div style="font-size:14px;line-height:2.0;color:#444;">{highlights_text}</div>
  </div>
</div>'''

    def _build_toc(self) -> str:
        if len(self.articles) < 3:
            return ""
        items = []
        for i, a in enumerate(self.articles[:MAX_ARTICLES]):
            if a.get("title"):
                items.append(f'<li style="margin-bottom:12px;"><a href="#section-{i+1}" style="color:#1976D2;text-decoration:underline;font-size:15px;">{str(a.get("title", ""))[:60]}</a></li>')
        if not items:
            return ""
        return f'''
<div style="background:#fafafa;padding:26px;border-radius:16px;margin-bottom:40px;border-left:6px solid #1976D2;">
  <h3 style="margin-top:0;font-size:20px;color:#333;">📋 목차 / Table of Contents</h3>
  <ol style="margin:0;padding-left:24px;line-height:1.8;">{"".join(items)}</ol>
</div>'''

    def _build_adsense(self) -> str:
        if not (self.adsense_client and self.adsense_slot):
            return ""
        return f'<div style="margin:35px 0;text-align:center;min-height:100px;"><ins class="adsbygoogle" style="display:block" data-ad-client="{self.adsense_client}" data-ad-slot="{self.adsense_slot}" data-ad-format="auto" data-full-width-responsive="true"></ins><script>(adsbygoogle = window.adsbygoogle || []).push({{}});</script></div>'

    # ===== 기사 섹션 빌드: 핵심 개선 =====
    def _build_article_sections(self) -> str:
        if not self.articles:
            return self._build_no_content_message()

        sections = []

        for i, art in enumerate(self.articles[:MAX_ARTICLES]):
            try:
                title = str(art.get("title", f"Section {i+1}"))
                text_en = self._clean_text(art.get("text", "") or art.get("description", ""))
                source_url = art.get("url", "") or "#"
                domain = art.get("domain", "Source")

                # ===== 1. 이미지: 크롤 이미지 우선 =====
                all_imgs = self._get_all_article_images(i)
                main_img = all_imgs[0] if all_imgs else ""
                # 본문 중간 삽입용 추가 이미지 (크롤 이미지만)
                crawl_imgs = self._article_images.get(i, {}).get("images", [])
                extra_imgs = crawl_imgs[1:4] if len(crawl_imgs) > 1 else []

                if not main_img:
                    main_img = f"https://via.placeholder.com/800x400/333/fff?text={quote_plus(title[:30])}"

                # ===== 2. 영문 본문: 한글 및 불필요 요소 완전 제거 =====
                text_en = re.sub(r'[가-힣ㄱ-ㅎㅏ-ㅣ]+', '', text_en)  # 한글+자모 완전 제거
                text_en = re.sub(r'#+\s*[📌📰📚🔍📊💡📖📝🔮🎯💬🇰🇷🇺🇸].*?\n', '', text_en)  # 이모지 마크다운 헤더 일괄 제거
                text_en = re.sub(r'---+', '', text_en)
                text_en = re.sub(r'\*\*[^\*]*\*\*', lambda m: m.group(0) if re.search(r'[a-zA-Z]{3,}', m.group(0)) else '', text_en)  # 한글 볼드만 제거
                text_en = re.sub(r'\s{2,}', ' ', text_en).strip()
                
                # 중복 문장 제거 (같은 문장이 2번 이상 나오면 1번만)
                seen_sentences = set()
                deduped_sentences = []
                for sent in self._split_sentences(text_en):
                    sent_key = sent.strip().lower()[:80]
                    if sent_key not in seen_sentences and len(sent.strip()) > 15:
                        seen_sentences.add(sent_key)
                        deduped_sentences.append(sent)
                text_en = " ".join(deduped_sentences)

                if not text_en or len(text_en) < 50:
                    text_en = f"Read the full article for detailed coverage of {title}."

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

                # 영문 HTML + 크롤 이미지 중간 삽입
                para_html_en_parts = []
                img_insert_idx = 0
                for pi, p in enumerate(paragraphs):
                    if len(p) > 15:
                        para_html_en_parts.append(f'<p style="font-size:15px;line-height:1.9;color:#333;margin-bottom:16px;">{p}</p>')
                    # 3번째 문단마다 크롤 이미지 삽입
                    if pi > 0 and pi % 3 == 0 and img_insert_idx < len(extra_imgs):
                        img_url = extra_imgs[img_insert_idx]
                        img_insert_idx += 1
                        para_html_en_parts.append(f'''
<figure style="margin:20px 0;text-align:center;">
  <img src="{img_url}" alt="{title[:40]}" style="max-width:100%;height:auto;border-radius:10px;box-shadow:0 2px 8px rgba(0,0,0,0.1);" onerror="this.style.display='none'" loading="lazy">
</figure>''')

                para_html_en = "".join(para_html_en_parts)
                if not para_html_en:
                    para_html_en = f'<p style="font-size:15px;line-height:1.9;color:#333;">{text_en[:500]}</p>'

                # ===== 3. 한글 번역: 영문 원문 전체 번역 =====
                full_text = " ".join(paragraphs)
                text_ko = self._translate_full(full_text)

                # 번역 실패 시 GPT로 직접 요약 번역 (빈 칸 방지)
                if not text_ko or not re.search(r'[가-힣]', text_ko):
                    logger.warning(f"Article {i+1}: Translation empty, trying GPT summary")
                    text_ko = self._generate_korean_summary(title, full_text[:2000])
                
                if not text_ko or not re.search(r'[가-힣]', text_ko):
                    topic_ko = self._get_topic_korean()
                    text_ko = f"이 기사는 {topic_ko} 관련 최신 소식을 다루고 있습니다. 자세한 내용은 원문을 참조해주세요."
                
                # 한글 번역에서도 중복 문장 제거
                ko_seen = set()
                ko_deduped = []
                for sent in self._split_sentences(text_ko):
                    sent_key = sent.strip()[:50]
                    if sent_key not in ko_seen and len(sent.strip()) > 10:
                        ko_seen.add(sent_key)
                        ko_deduped.append(sent)
                text_ko = " ".join(ko_deduped)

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

                # 한글 HTML
                para_html_ko_parts = []
                for pi, p in enumerate(ko_paragraphs):
                    if len(p) > 10:
                        para_html_ko_parts.append(f'<p style="font-size:15px;line-height:1.9;color:#333;margin-bottom:16px;">{p}</p>')

                para_html_ko = "".join(para_html_ko_parts)
                if not para_html_ko:
                    para_html_ko = f'<p style="font-size:15px;line-height:1.9;color:#333;">{text_ko}</p>'

                # ===== 4. 제품 링크: 기사별 고유 키워드 =====
                use_amazon = (i % 2 == 1)
                product_url, store, keyword_ko, keyword_en = self._get_smart_product_link(art, i, use_amazon)
                btn_color = "#FF9900" if use_amazon else "#E4002B"

                # ===== 5. 인사이트 (간결) =====
                insight_html = self._build_insight(art, i)

                section_html = f'''
<section id="section-{i+1}" style="margin-bottom:50px;padding-bottom:40px;border-bottom:2px solid #eee;">
  <h2 style="font-size:22px;color:#222;border-left:5px solid #1976D2;padding-left:16px;margin-bottom:20px;">{title}</h2>

  <figure style="margin:24px 0;text-align:center;">
    <a href="{source_url}" target="_blank" rel="noopener noreferrer">
      <img src="{main_img}" alt="{title[:50]}" style="width:100%;max-height:400px;object-fit:cover;border-radius:12px;box-shadow:0 4px 12px rgba(0,0,0,0.1);" onerror="this.style.display='none'">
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

            except Exception as e:
                logger.error(f"Failed to build article {i+1}: {e}")
                import traceback
                traceback.print_exc()
                continue

        return "\n".join(sections) if sections else self._build_no_content_message()
        

    def _get_smart_product_link(self, article: dict, index: int, use_amazon: bool) -> Tuple[str, str, str, str]:
        """스마트 제품 링크: 기사별 고유 키워드 사용"""
        title = article.get("title", "")
        text = article.get("text", "") or article.get("description", "")
        topic_key = self.topic.lower().replace(" ", "-")

        # 1순위: goods_keywords (크롤 시 추출된 기사별 키워드)
        gk = article.get("goods_keywords")
        if gk:
            if isinstance(gk, list) and gk:
                kw = gk[index % len(gk)] if len(gk) > 1 else gk[0]
                if isinstance(kw, tuple) and len(kw) >= 2:
                    keyword_ko, keyword_en = kw
                elif isinstance(kw, str):
                    keyword_ko = keyword_en = kw
                else:
                    keyword_ko = keyword_en = str(kw)
            elif isinstance(gk, tuple) and len(gk) >= 2:
                keyword_ko, keyword_en = gk
            else:
                keyword_ko = keyword_en = str(gk)
        else:
            # 2순위: 제목에서 고유명사 추출
            proper = self._extract_proper_nouns_from_title(title)
            if proper:
                keyword_en = proper[0]
                keyword_ko = keyword_en  # 고유명사는 그대로
            else:
                # 3순위: 주제명
                keyword_en = self.topic.replace("-", " ").title()
                keyword_ko = self._get_topic_korean()

        # 한글 제거 (아마존용 영문 키워드)
        keyword_en_clean = re.sub(r'[가-힣]', '', str(keyword_en)).strip()[:50]
        if len(keyword_en_clean) < 3:
            keyword_en_clean = self.topic.replace("-", " ").title()
        keyword_ko = str(keyword_ko)[:40]

        # 쿠팡은 한글 키워드, 아마존은 영문 키워드
        if use_amazon:
            url = f"https://www.amazon.com/s?k={quote_plus(keyword_en_clean)}"
            return url, "Amazon", keyword_ko, keyword_en_clean
        else:
            url = f"https://www.coupang.com/np/search?q={quote_plus(keyword_ko)}"
            return url, "쿠팡", keyword_ko, keyword_en_clean

    
    def _build_insight(self, article: dict, index: int) -> str:
        """기사별 고유 인사이트 — 제목 기반으로 핵심 포인트 생성"""
        topic_ko = self._get_topic_korean()
        title = article.get("title", "")
        
        # GPT로 기사별 인사이트 생성
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        if api_key and title:
            try:
                import openai
                client = openai.OpenAI(api_key=api_key)
                
                response = client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=[
                        {"role": "system", "content": "기사 제목을 보고 핵심 인사이트 1줄(30~60자)과 실행 포인트 1줄(20~40자)을 한국어로 작성하세요. 형식: INSIGHT: [인사이트]\nACTION: [실행 포인트]"},
                        {"role": "user", "content": f"주제: {topic_ko}\n제목: {title}"}
                    ],
                    temperature=0.6,
                    max_tokens=150,
                )
                
                result = response.choices[0].message.content.strip()
                insight_text = ""
                action_text = ""
                
                for line in result.split("\n"):
                    if line.startswith("INSIGHT:"):
                        insight_text = line.replace("INSIGHT:", "").strip()
                    elif line.startswith("ACTION:"):
                        action_text = line.replace("ACTION:", "").strip()
                
                if insight_text:
                    return f'''
<div style="background:linear-gradient(135deg,#f8f9fa,#e9ecef);padding:20px;border-radius:12px;margin:20px 0;border-left:4px solid #667eea;">
  <h4 style="margin:0 0 10px 0;font-size:16px;color:#333;">💡 Insight</h4>
  <p style="margin:0 0 10px 0;font-size:14px;line-height:1.7;color:#444;">{insight_text}</p>
  <p style="margin:0;font-size:13px;color:#666;"><strong>🎯 Action:</strong> {action_text or "관련 정보를 더 찾아보고 실생활에 적용해보세요."}</p>
</div>'''
            except Exception as e:
                logger.debug(f"Insight generation failed: {e}")
        
        # 폴백: 기본 인사이트
        return f'''
<div style="background:linear-gradient(135deg,#f8f9fa,#e9ecef);padding:20px;border-radius:12px;margin:20px 0;border-left:4px solid #667eea;">
  <h4 style="margin:0 0 10px 0;font-size:16px;color:#333;">💡 Insight</h4>
  <p style="margin:0 0 10px 0;font-size:14px;line-height:1.7;color:#444;">이 기사의 핵심을 파악하고 {topic_ko} 분야의 흐름을 읽어보세요.</p>
  <p style="margin:0;font-size:13px;color:#666;"><strong>🎯 Action:</strong> 관련 정보를 더 찾아보고 실생활에 적용해보세요.</p>
</div>'''
        

    def _extract_proper_nouns_from_title(self, title: str) -> List[str]:
        if not title:
            return []
        skip_words = {"The", "A", "An", "Is", "Are", "Was", "Were", "Has", "Have", 
                      "How", "What", "Why", "When", "Where", "Who", "And", "Or", 
                      "But", "For", "With", "From", "Into", "About", "This", "That",
                      "New", "Could", "Would", "Should", "Will", "Can", "May", "Just",
                      "After", "Before", "During", "While", "Says", "Said", "Its",
                      "More", "Most", "Some", "All", "Any", "Each", "Every", "Both",
                      "Other", "Another", "Such", "Only", "Own", "Same", "So", "Than",
                      "Too", "Very", "Now", "Here", "There", "Then", "Once"}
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

    def _build_no_content_message(self) -> str:
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = self._get_topic_korean()
        ai_gallery = ""
        if self.ai_images:
            imgs = "".join([f'<div style="flex:1;min-width:280px;max-width:400px;margin:10px;"><img src="{img}" alt="{topic_name} {i+1}" style="width:100%;height:220px;object-fit:cover;border-radius:14px;" onerror="this.style.display=\'none\'"></div>' for i, img in enumerate(self.ai_images[:6])])
            ai_gallery = f'<div style="margin:35px 0;"><h3 style="text-align:center;color:#444;">🎨 AI Generated Images</h3><div style="display:flex;flex-wrap:wrap;justify-content:center;gap:20px;">{imgs}</div></div>'
        return f'''
<section style="padding:50px 30px;background:#f5f5f5;border-radius:20px;margin:40px 0;">
  <h2 style="text-align:center;color:#444;">{topic_name} · {topic_ko}</h2>
  <p style="text-align:center;color:#666;">We're curating the best content for you!</p>
  {ai_gallery}
</section>'''

    # ===== 추천 제품 섹션: 크롤 이미지 + 동적 키워드 =====
    def _build_product_section(self) -> str:
        topic_ko = self._get_topic_korean()
        topic_name = self.topic.replace("-", " ").title()
        
        keywords = self._extract_product_keywords()
        while len(keywords) < 6:
            keywords.append((topic_ko, topic_name))
        
        cards = []
        for i in range(min(6, len(keywords))):
            use_amazon = (i % 2 == 1)
            keyword_ko, keyword_en = keywords[i]
            
            keyword_en_clean = re.sub(r'[가-힣]', '', str(keyword_en)).strip()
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
            
            # 🔥 크롤 이미지 우선 → AI 이미지 보조
            img_url = ""
            if i < len(self.articles) and i in self._article_images:
                imgs = self._article_images[i]["images"]
                if imgs:
                    img_url = imgs[0]
            if not img_url and self.ai_images:
                img_url = self.ai_images[i % len(self.ai_images)]
            
            if img_url and str(img_url).startswith("http"):
                img_html = f'<div style="width:100%;height:120px;overflow:hidden;border-radius:12px 12px 0 0;"><img src="{img_url}" alt="{keyword_en_clean}" style="width:100%;height:100%;object-fit:cover;" onerror="this.parentElement.style.display=\'none\'"></div>'
            else:
                gradients = ["linear-gradient(135deg,#667eea,#764ba2)","linear-gradient(135deg,#f093fb,#f5576c)","linear-gradient(135deg,#4facfe,#00f2fe)","linear-gradient(135deg,#43e97b,#38f9d7)","linear-gradient(135deg,#fa709a,#fee140)","linear-gradient(135deg,#a8edea,#fed6e3)"]
                emojis = ["🛍️","🎯","📦","💡","⭐","🔥"]
                img_html = f'<div style="width:100%;height:120px;display:flex;align-items:center;justify-content:center;background:{gradients[i%6]};border-radius:12px 12px 0 0;"><span style="font-size:40px;">{emojis[i%6]}</span></div>'
            
            cards.append(f'''<div style="background:white;border-radius:12px;overflow:hidden;box-shadow:0 4px 15px rgba(0,0,0,0.1);width:calc(33.33% - 12px);min-width:150px;max-width:200px;">
<a href="{link}" target="_blank" rel="noopener nofollow" style="text-decoration:none;display:block;">
{img_html}
<div style="padding:14px;text-align:center;">
<div style="font-size:13px;font-weight:bold;color:#333;margin-bottom:4px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">{display_keyword[:20]}</div>
<span style="background:{btn_bg};color:white;padding:8px 16px;border-radius:6px;font-size:11px;font-weight:bold;display:inline-block;">🛒 {store}</span>
</div></a></div>''')
        
        return f'''
<section style="margin:50px 0;padding:30px;background:linear-gradient(135deg,#f5f7fa 0%,#e4e8ec 100%);border-radius:20px;">
<h2 style="font-size:22px;text-align:center;margin:0 0 10px 0;color:#333;">🛍️ 추천 제품 / Recommended</h2>
<p style="text-align:center;color:#666;margin:0 0 20px 0;font-size:13px;">클릭하면 상품 페이지로 이동합니다</p>
<div style="display:flex;flex-wrap:wrap;gap:15px;justify-content:center;">{"".join(cards)}</div>
</section>'''

    def _extract_product_keywords(self) -> List[Tuple[str, str]]:
        """기사별 고유 제품 키워드 추출 — GPT 활용"""
        keywords = []
        
        for article in self.articles[:MAX_ARTICLES]:
            # 1순위: 크롤 시 추출된 goods_keywords
            gk = article.get("goods_keywords")
            if gk:
                if isinstance(gk, list):
                    for kw in gk:
                        if isinstance(kw, tuple) and len(kw) >= 2:
                            keywords.append(kw)
                        elif isinstance(kw, str):
                            keywords.append((kw, kw))
                elif isinstance(gk, tuple) and len(gk) >= 2:
                    keywords.append(gk)
                continue
            
            # 2순위: 제목에서 구체적 고유명사 추출
            title = article.get("title", "")
            extracted = self._extract_proper_nouns_from_title(title)
            for name in extracted[:2]:
                keywords.append((name, name))
        
        # 키워드가 부족하면 GPT로 추출
        if len(keywords) < 3:
            gpt_keywords = self._extract_keywords_with_gpt()
            keywords.extend(gpt_keywords)
        
        # 중복 제거
        seen = set()
        unique = []
        for kr, en in keywords:
            key = str(en).lower().strip()
            if key not in seen and len(str(en)) >= 2:
                seen.add(key)
                unique.append((kr, en))
        
        # 주제명 폴백
        if len(unique) < 2:
            unique.append((self._get_topic_korean(), self.topic.replace("-", " ")))
        
        random.shuffle(unique)
        return unique[:6]
    
    def _extract_keywords_with_gpt(self) -> List[Tuple[str, str]]:
        """GPT로 기사 제목들에서 검색 키워드 추출"""
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        if not api_key or not self.articles:
            return []
        
        try:
            import openai
            client = openai.OpenAI(api_key=api_key)
            
            topic_ko = self._get_topic_korean()
            titles = [art.get("title", "")[:60] for art in self.articles[:MAX_ARTICLES] if art.get("title")]
            titles_text = "\n".join([f"- {t}" for t in titles])
            
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": "기사 제목들을 보고 쇼핑몰에서 검색할 수 있는 구체적인 제품/키워드 쌍을 추출하세요. 형식: 한글키워드|영문키워드 (줄바꿈으로 구분, 최대 4개)"},
                    {"role": "user", "content": f"주제: {topic_ko}\n\n기사 제목들:\n{titles_text}"}
                ],
                temperature=0.5,
                max_tokens=200,
            )
            
            result = response.choices[0].message.content.strip()
            extracted = []
            for line in result.split("\n"):
                line = line.strip().lstrip("- •·0123456789.")
                if "|" in line:
                    parts = line.split("|")
                    if len(parts) >= 2:
                        ko = parts[0].strip()[:30]
                        en = parts[1].strip()[:30]
                        if ko and en:
                            extracted.append((ko, en))
            
            logger.info(f"GPT extracted {len(extracted)} product keywords")
            return extracted[:4]
            
        except Exception as e:
            logger.debug(f"GPT keyword extraction failed: {e}")
        
        return []

    # ===== 결론 =====
    def _build_conclusion_section(self) -> str:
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
        for art in self.articles[:MAX_ARTICLES]:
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

    def _build_hero_section(self) -> str:
        title_en, title_ko = self._generate_title()
        og_image = self.get_featured_image()
        placeholder = "BLOGGER_SELF_LINK_PLACEHOLDER"
        
        if og_image:
            image_html = f'<a href="{placeholder}"><img src="{og_image}" alt="{title_en}" style="max-width:100%;height:auto;border-radius:12px;cursor:pointer;margin-top:20px;" /></a>'
        else:
            image_html = ""
        
        return f'''
<div style="text-align:center;padding:30px 20px;background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);border-radius:16px;margin-bottom:30px;color:white;">
<h1 style="font-size:2.0em;margin-bottom:15px;">{title_en}</h1>
<p style="font-size:1.1em;opacity:0.9;margin-bottom:10px;">{title_ko}</p>
{image_html}
</div>'''

    def build(self) -> Tuple[str, str]:
        try:
            self._generate_conclusion()
            title_en, title_ko = self._generate_title()
            
            final_title = f"{title_en} / {title_ko}" if title_en != title_ko else title_en
            featured_img = self.get_featured_image()
            topic_name = self.topic.replace("-", " ").title()
            
            parts = [
                self._build_hero_section(),
                self._build_intro(),
                self._build_toc(),
                self._build_adsense(),  # 애드센스 #1
                self._build_article_sections(),
                self._build_adsense(),  # 애드센스 #2
                self._build_product_section(),
                self._build_conclusion_section(),
                self._build_adsense(),  # 애드센스 #3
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
    
