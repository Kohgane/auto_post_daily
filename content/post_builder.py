# -*- coding: utf-8 -*-
"""
포스트 빌더
"""
import json
import logging
import os
import random
import re
from datetime import datetime
from typing import Dict, List, Tuple
from urllib.parse import quote_plus

import requests
from bs4 import BeautifulSoup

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
    from services.translator import safe_translate as _safe_translate
    from services.translator import translate_title as _translate_title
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

MAX_ARTICLES = 9
MAX_TRANSLATION_CHUNK_SIZE = 2500

# Stopwords filtered out when extracting title keywords for product search fallback
_TITLE_STOPWORDS_EN = frozenset({
    'the', 'and', 'for', 'with', 'this', 'that', 'are', 'was', 'has', 'have',
    'will', 'from', 'into', 'its', 'but', 'not', 'new', 'one', 'all',
    'about', 'also', 'over', 'more', 'after', 'than', 'then', 'they',
    'been', 'being', 'their', 'what', 'when', 'where', 'who', 'how',
})

# Topic-specific emoji mapping for image fallback placeholders
_TOPIC_EMOJI_MAP = {
    "fashion": "👗", "k-beauty": "💄", "beauty": "💄", "cosmetic": "💋",
    "k-cafe": "☕", "coffee": "☕", "cafe": "☕",
    "book": "📚", "music": "🎵", "movie": "🎬", "film": "🎬",
    "blockchain": "₿", "crypto": "₿", "economy": "📈", "finance": "💹",
    "it-tech": "💻", "tech": "🔧", "gaming": "🎮", "game": "🎮",
    "travel": "✈️", "food": "🍽️", "health": "💪", "fitness": "🏋️",
    "parenting": "👶", "pets": "🐾", "living": "🏠", "interior": "🛋️",
    "photo": "📷", "science": "🔬", "education": "🎓",
    "international-affairs": "🌍", "sports": "⚽",
}


def _get_topic_emoji(topic: str) -> str:
    """주제에 맞는 이모지 반환"""
    topic_lower = topic.lower()
    for key, emoji in _TOPIC_EMOJI_MAP.items():
        if key in topic_lower:
            return emoji
    return "📰"


def _safe_emoji(emoji: str) -> str:
    """이모지 문자만 허용 - onerror 핸들러 XSS 방지용 sanitizer.

    유니코드 이모지/특수문자 외 ASCII 특수문자(따옴표, 꺽쇠 등)를 제거합니다.
    """
    # 허용: 이모지(비 ASCII), 알파숫자, 공백. 그 외 ASCII 특수문자 제거.
    return re.sub(r"[\"'<>&;`\\]", "", emoji)


def _make_onerror_small(emoji: str = "☕") -> str:
    """작은 이미지 onerror 핸들러 생성 (이모지 포함 그라디언트 플레이스홀더)"""
    safe = _safe_emoji(emoji)
    return (
        "this.onerror=null;this.style.display='none';"
        "var fb=document.createElement('div');"
        "fb.style.cssText='background:linear-gradient(135deg,#667eea,#764ba2);"
        "height:200px;border-radius:10px;display:flex;align-items:center;justify-content:center;';"
        f"fb.innerHTML='<span style=\\'font-size:48px;\\'>{safe}</span>';"
        "this.parentNode.insertBefore(fb,this.nextSibling);"
    )


def _make_onerror_large(emoji: str = "☕") -> str:
    """큰 이미지 onerror 핸들러 생성 (이모지 포함 그라디언트 플레이스홀더)"""
    safe = _safe_emoji(emoji)
    return (
        "this.onerror=null;this.style.display='none';"
        "var fb=document.createElement('div');"
        "fb.style.cssText='background:linear-gradient(135deg,#667eea,#764ba2);"
        "height:300px;border-radius:12px;display:flex;align-items:center;"
        "justify-content:center;color:white;font-size:48px;';"
        f"fb.innerHTML='{safe}';"
        "this.parentNode.insertBefore(fb,this.nextSibling);"
    )


# Default fallback constants (coffee emoji, kept for backward compatibility)
_IMG_ONERROR_SMALL = _make_onerror_small("☕")
_IMG_ONERROR_LARGE = _make_onerror_large("☕")


class PostBuilder:
    def __init__(self, topic: str, articles: List[Dict], products: List[Dict], ai_images: List[str] = None):
        self.topic = topic
        self.articles = articles or []
        self.products = products or []
        self.ai_images = []
        self.featured_image = ""

        if ai_images:
            self.ai_images = [
                img for img in ai_images if img and str(img).startswith("http")]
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
        self._used_keywords: set = set()

        self._collect_article_images()
        self._analyze_articles()

        logger.info(
            f"PostBuilder: {len(self.articles)} articles, {len(self.ai_images)} AI images, translator={TRANSLATOR_AVAILABLE}")

    def _analyze_articles(self):
        try:
            from config.topics import (
                detect_gender_from_text,
                extract_brands_from_text,
                extract_detailed_product,
            )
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

    def _get_translation_style_guide(self) -> str:
        """주제별 번역 스타일 가이드"""
        topic_lower = self.topic.lower()

        if "fashion" in topic_lower or "beauty" in topic_lower:
            return "패션 매거진 톤으로 번역, 트렌디하고 감각적인 표현 사용"
        elif "movie" in topic_lower or "film" in topic_lower:
            return "영화 리뷰 톤으로 번역, 영화 전문 용어와 감상 포인트 중심"
        elif "music" in topic_lower:
            return "음악 리뷰 톤으로 번역, 음악적 표현과 감성적 묘사 중심"
        elif "tech" in topic_lower or "it" in topic_lower:
            return "IT 기술 리뷰 톤으로 번역, 전문 용어는 영문 병기"
        elif "economy" in topic_lower or "business" in topic_lower:
            return "경제/비즈니스 뉴스 톤으로 번역, 전문적이고 신뢰감 있는 표현"
        elif "book" in topic_lower:
            return "독서 리뷰 톤으로 번역, 지적이고 성찰적인 표현"
        elif "health" in topic_lower or "fitness" in topic_lower:
            return "건강/피트니스 정보 톤으로 번역, 실용적이고 동기부여적인 표현"
        else:
            return "일반 뉴스 톤으로 번역, 자연스럽고 읽기 쉬운 표현"

    def _translate_with_gpt_fallback(self, text: str) -> str:
        """OpenAI GPT 직접 호출 번역 폴백"""
        if not text or len(text) < 10:
            return ""

        try:
            import openai
            api_key = os.getenv("OPENAI_API_KEY")
            if not api_key:
                logger.warning("OpenAI API key not found")
                return ""

            client = openai.OpenAI(api_key=api_key)
            style_guide = self._get_translation_style_guide()

            prompt = f"""Translate the following English text to Korean naturally. 

Style Guide: {style_guide}

Important Rules:
- Do NOT repeat the same sentence multiple times
- Keep it natural and flowing
- Do NOT translate names, brands, or product names
- Remove any emojis from the translation

Text to translate:
{text[:3000]}

Korean translation:"""

            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system",
                        "content": "You are a professional Korean translator."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=2000
            )

            translated = response.choices[0].message.content.strip()

            # 중복 문장 제거
            sentences = re.split(r'(?<=[.!?])\s+', translated)
            unique_sentences = []
            seen = set()
            for sent in sentences:
                sent_key = sent.strip()[:50]
                if sent_key not in seen:
                    seen.add(sent_key)
                    unique_sentences.append(sent)

            translated = " ".join(unique_sentences)

            if re.search(r'[가-힣]', translated):
                logger.info(
                    f"GPT fallback translation successful: {len(translated)} chars")
                return translated
            else:
                logger.warning("GPT translation returned no Korean text")
                return ""

        except Exception as e:
            logger.error(f"GPT fallback translation failed: {e}")
            return ""

    def _generate_korean_summary(self, title: str, text: str) -> str:
        """번역 실패 시 GPT로 한글 요약 생성 (빈 칸 방지)"""
        try:
            import openai
            api_key = os.getenv("OPENAI_API_KEY")
            if not api_key:
                topic_ko = self._get_topic_korean()
                return f"이 기사는 {topic_ko} 관련 최신 정보를 다루고 있습니다. {title[:50]}에 대한 상세한 내용은 원문을 참조해주세요."

            client = openai.OpenAI(api_key=api_key)

            prompt = f"""Based on this English article title and content, write a natural Korean summary (200-400 characters).

Title: {title}
Content: {text[:1000]}

Write a flowing Korean summary without bullet points or repetitions. Make it informative and engaging."""

            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": "You are a Korean content writer."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.5,
                max_tokens=1500
            )

            summary = response.choices[0].message.content.strip()

            if re.search(r'[가-힣]', summary) and len(summary) > 50:
                return summary
            else:
                topic_ko = self._get_topic_korean()
                return f"이 기사는 {topic_ko} 관련 최신 정보를 다루고 있습니다. {title[:50]}에 대한 상세한 내용은 원문을 참조해주세요."

        except Exception as e:
            logger.error(f"Korean summary generation failed: {e}")
            topic_ko = self._get_topic_korean()
            return f"이 기사는 {topic_ko} 관련 최신 정보를 다루고 있습니다. {title[:50]}에 대한 상세한 내용은 원문을 참조해주세요."

    def _translate_full(self, text: str) -> str:
        """텍스트를 청크로 나눠 끝까지 번역 완료. translator 모듈 실패 시 GPT 직접 폴백"""
        if not text or len(text) < 10:
            return ""

        # 먼저 translator 모듈 시도
        if TRANSLATOR_AVAILABLE:
            try:
                # 문장 단위로 청크 분할 (MAX_TRANSLATION_CHUNK_SIZE 단위)
                sentences = self._split_sentences(text)
                chunks = []
                current_chunk = ""
                for sent in sentences:
                    if len(current_chunk) + len(sent) < MAX_TRANSLATION_CHUNK_SIZE:
                        current_chunk += sent + " "
                    else:
                        if current_chunk.strip():
                            chunks.append(current_chunk.strip())
                        current_chunk = sent + " "
                if current_chunk.strip():
                    chunks.append(current_chunk.strip())
                if not chunks:
                    chunks = [text]

                translated_chunks = []
                for chunk in chunks:
                    try:
                        translated = safe_translate(chunk, topic=self.topic)
                        # 번역 결과 검증: 한글이 있고 원문과 다른지 확인
                        if translated and re.search(r'[가-힣]', translated) and translated.strip() != chunk.strip():
                            translated_chunks.append(translated)
                        else:
                            # 청크 번역 실패 시 GPT 폴백
                            gpt_translated = self._translate_with_gpt_fallback(
                                chunk)
                            if gpt_translated:
                                translated_chunks.append(gpt_translated)
                    except Exception as e:
                        logger.warning(f"Chunk translation failed: {e}")
                        # GPT 폴백
                        gpt_translated = self._translate_with_gpt_fallback(
                            chunk)
                        if gpt_translated:
                            translated_chunks.append(gpt_translated)

                if translated_chunks:
                    full_translation = " ".join(translated_chunks)

                    # 중복 문장 제거
                    sentences = re.split(r'(?<=[.!?])\s+', full_translation)
                    unique_sentences = []
                    seen = set()
                    for sent in sentences:
                        sent_key = sent.strip()[:50]
                        if sent_key not in seen and len(sent.strip()) > 10:
                            seen.add(sent_key)
                            unique_sentences.append(sent)

                    return " ".join(unique_sentences)
            except Exception as e:
                logger.error(f"Full translation failed: {e}")

        # translator 모듈 실패 시 GPT 직접 폴백
        return self._translate_with_gpt_fallback(text)

    def _get_article_product_link(self, article_index: int, use_amazon: bool = False) -> Tuple[str, str, str, str]:
        """기사별 제품 링크 생성 - 콘텐츠 기반 다양한 검색어"""

        if article_index < len(self.articles):
            article = self.articles[article_index]

            # ===== 우선순위 1: 기사 본문에서 스마트 키워드 추출 =====
            # _extract_smart_keywords()는 고유명사/브랜드/제품명을 실제 본문에서 추출
            try:
                smart_kws = self._extract_smart_keywords(
                    article, article_index)
                if smart_kws:
                    # 아직 사용되지 않은 키워드 중 첫 번째 선택
                    for ko_kw, en_kw in smart_kws:
                        key = en_kw.lower()
                        if key not in self._used_keywords:
                            self._used_keywords.add(key)
                            ko_kw = ko_kw[:40]
                            en_clean = re.sub(r'[가-힣]', '', en_kw).strip()[:60]
                            if not en_clean or len(en_clean) < 3:
                                en_clean = self.topic.replace("-", " ").title()
                            if use_amazon:
                                return f"https://www.amazon.com/s?k={quote_plus(en_clean)}", "Amazon", ko_kw, en_clean
                            else:
                                return f"https://www.coupang.com/np/search?q={quote_plus(ko_kw)}", "쿠팡", ko_kw, en_clean
            except Exception as e:
                logger.debug(
                    f"Smart keyword extraction failed in _get_article_product_link: {e}")

            # 기사에서 정보 추출
            title = article.get("title", "")
            author = article.get("author", "")
            artist = article.get("artist", "")
            director = article.get("director", "")
            movie_title = article.get("movie_title", "") or title
            song_title = article.get("song_title", "") or title
            album = article.get("album", "")
            article.get("year", "")
            article.get("categories", []) or article.get("genres", [])
            cast = article.get("cast", [])

            # 블록체인/크립토
            coin_name = article.get("coin_name", "") or article.get("name", "")
            coin_symbol = article.get(
                "symbol", "") or article.get("coin_symbol", "")

            # 뷰티/패션
            brand = article.get("brand", "")
            product_name = article.get("product_name", "") or title

            # 여행
            destination = article.get(
                "destination", "") or article.get("place", "")
            country = article.get("country", "")

            # 건강
            ingredient = article.get("ingredient", "")
            article.get("condition", "")

            # 커피
            roaster = article.get("roaster", "")
            origin = article.get("origin", "")

            # IT/테크
            tech_brand = article.get(
                "tech_brand", "") or article.get("brand", "")
            article.get("product_type", "")

            topic_lower = self.topic.lower()

            # 검색어 후보 리스트
            keyword_candidates_en = []
            keyword_candidates_ko = []

            # ===== 음악 =====
            if "music" in topic_lower:
                if artist:
                    keyword_candidates_en.extend([
                        f"{artist} vinyl record",
                        f"{artist} CD album",
                        f"{artist} poster",
                        f"{artist} t-shirt",
                        f"{artist} merchandise",
                        f"{artist} concert DVD",
                        f"{artist} biography book",
                        f"{artist} photo book",
                    ])
                    keyword_candidates_ko.extend([
                        f"{artist} LP 앨범",
                        f"{artist} CD 앨범",
                        f"{artist} 포스터",
                        f"{artist} 티셔츠",
                        f"{artist} 굿즈",
                        f"{artist} 콘서트 DVD",
                        f"{artist} 전기 책",
                        f"{artist} 포토북",
                    ])
                if album:
                    keyword_candidates_en.append(f"{album} vinyl")
                    keyword_candidates_ko.append(f"{album} LP")
                if song_title and song_title != artist:
                    keyword_candidates_en.append(f"{song_title} sheet music")
                    keyword_candidates_ko.append(f"{song_title} 악보")
                # 일반 음악 관련
                keyword_candidates_en.extend([
                    "vinyl record player",
                    "Bluetooth speaker",
                    "noise canceling headphones",
                    "music poster frame",
                ])
                keyword_candidates_ko.extend([
                    "LP 턴테이블",
                    "블루투스 스피커",
                    "노이즈 캔슬링 헤드폰",
                    "음악 포스터 액자",
                ])

            # ===== 영화 =====
            elif "movie" in topic_lower or "film" in topic_lower:
                if movie_title:
                    keyword_candidates_en.extend([
                        f"{movie_title} blu-ray",
                        f"{movie_title} DVD",
                        f"{movie_title} poster",
                        f"{movie_title} soundtrack",
                        f"{movie_title} art book",
                        f"{movie_title} figure",
                        f"{movie_title} funko pop",
                        f"{movie_title} t-shirt",
                    ])
                    keyword_candidates_ko.extend([
                        f"{movie_title} 블루레이",
                        f"{movie_title} DVD",
                        f"{movie_title} 포스터",
                        f"{movie_title} OST",
                        f"{movie_title} 아트북",
                        f"{movie_title} 피규어",
                        f"{movie_title} 펀코팝",
                        f"{movie_title} 티셔츠",
                    ])
                if director:
                    keyword_candidates_en.extend([
                        f"{director} film collection",
                        f"{director} director book",
                    ])
                    keyword_candidates_ko.extend([
                        f"{director} 감독 컬렉션",
                        f"{director} 감독론 책",
                    ])
                if cast and isinstance(cast, list) and cast:
                    main_actor = cast[0] if isinstance(cast[0], str) else ""
                    if main_actor:
                        keyword_candidates_en.append(
                            f"{main_actor} movie collection")
                        keyword_candidates_ko.append(f"{main_actor} 영화 컬렉션")
                # 일반 영화 관련
                keyword_candidates_en.extend([
                    "home theater projector",
                    "movie poster frame",
                    "popcorn maker",
                ])
                keyword_candidates_ko.extend([
                    "홈시어터 프로젝터",
                    "영화 포스터 액자",
                    "팝콘 메이커",
                ])

            # ===== 책 =====
            elif "book" in topic_lower:
                if title:
                    keyword_candidates_en.extend([
                        f"{title[:30]}",
                        f"{title[:30]} book",
                        f"{title[:30]} paperback",
                        f"{title[:30]} hardcover",
                        f"{title[:30]} audiobook",
                        f"{title[:30]} ebook",
                    ])
                    keyword_candidates_ko.extend([
                        f"{title[:20]}",
                        f"{title[:20]} 도서",
                        f"{title[:20]} 책",
                        f"{title[:20]} 페이퍼백",
                        f"{title[:20]} 오디오북",
                    ])
                if author:
                    keyword_candidates_en.extend([
                        f"{author} books",
                        f"{author} collection",
                        f"{author} complete works",
                    ])
                    keyword_candidates_ko.extend([
                        f"{author} 도서",
                        f"{author} 전집",
                        f"{author} 작품집",
                    ])
                # 일반 책 관련
                keyword_candidates_en.extend([
                    "book light reading lamp",
                    "bookmark set",
                    "book stand holder",
                    "reading glasses",
                ])
                keyword_candidates_ko.extend([
                    "독서등",
                    "북마크 세트",
                    "독서대",
                    "독서 안경",
                ])

            # ===== 블록체인/크립토 =====
            elif "blockchain" in topic_lower or "crypto" in topic_lower or "coin" in topic_lower:
                if coin_name:
                    keyword_candidates_en.extend([
                        f"{coin_name} hardware wallet",
                        f"{coin_symbol} investment book",
                        f"{coin_name} NFT art",
                        f"{coin_name} merchandise",
                        f"{coin_symbol} sticker",
                        f"{coin_name} hoodie",
                    ])
                    keyword_candidates_ko.extend([
                        f"{coin_name} 하드웨어 지갑",
                        f"{coin_symbol} 투자 책",
                        f"{coin_name} NFT 아트",
                        f"{coin_name} 굿즈",
                        f"{coin_symbol} 스티커",
                        f"{coin_name} 후디",
                    ])
                # 일반 크립토 관련
                keyword_candidates_en.extend([
                    "Ledger Nano X hardware wallet",
                    "Trezor Model T wallet",
                    "cryptocurrency investing book",
                    "blockchain technology guide",
                    "Bitcoin hardware wallet",
                    "Ethereum staking guide",
                    "crypto trading book",
                    "NFT art print",
                    "DeFi investment guide",
                    "Web3 developer book",
                    "Bitcoin t-shirt",
                    "crypto mug",
                ])
                keyword_candidates_ko.extend([
                    "레저 나노 X 하드웨어 지갑",
                    "트레저 모델 T 지갑",
                    "암호화폐 투자 책",
                    "블록체인 기술 가이드",
                    "비트코인 하드웨어 지갑",
                    "이더리움 스테이킹 가이드",
                    "크립토 트레이딩 책",
                    "NFT 아트 프린트",
                    "디파이 투자 가이드",
                    "웹3 개발 책",
                    "비트코인 티셔츠",
                    "크립토 머그컵",
                ])

            # ===== K-뷰티 =====
            elif "k-beauty" in topic_lower or "beauty" in topic_lower or "cosmetic" in topic_lower:
                if brand:
                    keyword_candidates_en.extend([
                        f"{brand} skincare set",
                        f"{brand} serum",
                        f"{brand} moisturizer",
                        f"{brand} cleanser",
                        f"{brand} mask pack",
                        f"{brand} sunscreen",
                    ])
                    keyword_candidates_ko.extend([
                        f"{brand} 스킨케어 세트",
                        f"{brand} 세럼",
                        f"{brand} 수분크림",
                        f"{brand} 클렌저",
                        f"{brand} 마스크팩",
                        f"{brand} 선크림",
                    ])
                if product_name and product_name != title:
                    keyword_candidates_en.append(f"{product_name}")
                    keyword_candidates_ko.append(f"{product_name}")
                # 일반 뷰티 관련
                keyword_candidates_en.extend([
                    "Korean skincare set",
                    "snail mucin essence",
                    "vitamin C serum",
                    "hyaluronic acid moisturizer",
                    "sheet mask variety pack",
                    "beauty fridge",
                    "jade roller",
                    "LED face mask",
                    "retinol cream",
                    "niacinamide serum",
                ])
                keyword_candidates_ko.extend([
                    "한국 스킨케어 세트",
                    "달팽이 크림",
                    "비타민C 세럼",
                    "히알루론산 수분크림",
                    "마스크팩 세트",
                    "화장품 냉장고",
                    "옥 롤러",
                    "LED 마스크",
                    "레티놀 크림",
                    "나이아신아마이드 세럼",
                ])

            # ===== 패션 =====
            elif "fashion" in topic_lower or "style" in topic_lower:
                if brand:
                    keyword_candidates_en.extend([
                        f"{brand} clothing",
                        f"{brand} accessories",
                        f"{brand} bag",
                        f"{brand} shoes",
                        f"{brand} jacket",
                    ])
                    keyword_candidates_ko.extend([
                        f"{brand} 의류",
                        f"{brand} 액세서리",
                        f"{brand} 가방",
                        f"{brand} 신발",
                        f"{brand} 자켓",
                    ])
                # 일반 패션 관련
                keyword_candidates_en.extend([
                    "minimalist watch",
                    "leather wallet",
                    "sunglasses",
                    "crossbody bag",
                    "sneakers",
                    "cashmere sweater",
                    "silk scarf",
                    "designer belt",
                    "fashion jewelry set",
                    "trench coat",
                ])
                keyword_candidates_ko.extend([
                    "미니멀 시계",
                    "가죽 지갑",
                    "선글라스",
                    "크로스백",
                    "스니커즈",
                    "캐시미어 스웨터",
                    "실크 스카프",
                    "디자이너 벨트",
                    "패션 주얼리 세트",
                    "트렌치코트",
                ])

            # ===== IT/테크 =====
            elif "it" in topic_lower or "tech" in topic_lower or "gadget" in topic_lower:
                if tech_brand:
                    keyword_candidates_en.extend([
                        f"{tech_brand} laptop",
                        f"{tech_brand} tablet",
                        f"{tech_brand} earbuds",
                        f"{tech_brand} smartwatch",
                        f"{tech_brand} accessories",
                    ])
                    keyword_candidates_ko.extend([
                        f"{tech_brand} 노트북",
                        f"{tech_brand} 태블릿",
                        f"{tech_brand} 이어버드",
                        f"{tech_brand} 스마트워치",
                        f"{tech_brand} 액세서리",
                    ])
                # 일반 테크 관련
                keyword_candidates_en.extend([
                    "wireless earbuds",
                    "mechanical keyboard",
                    "gaming mouse",
                    "portable charger",
                    "USB-C hub",
                    "monitor stand",
                    "webcam HD",
                    "smart home hub",
                    "robot vacuum",
                    "wireless charging pad",
                    "laptop stand",
                    "noise canceling headphones",
                ])
                keyword_candidates_ko.extend([
                    "무선 이어버드",
                    "기계식 키보드",
                    "게이밍 마우스",
                    "보조 배터리",
                    "USB-C 허브",
                    "모니터 받침대",
                    "웹캠 HD",
                    "스마트홈 허브",
                    "로봇 청소기",
                    "무선 충전 패드",
                    "노트북 스탠드",
                    "노이즈 캔슬링 헤드폰",
                ])

            # ===== 여행 =====
            elif "travel" in topic_lower or "trip" in topic_lower:
                if destination:
                    keyword_candidates_en.extend([
                        f"{destination} travel guide",
                        f"{destination} map",
                        f"{destination} souvenir",
                        f"{destination} photo book",
                    ])
                    keyword_candidates_ko.extend([
                        f"{destination} 여행 가이드북",
                        f"{destination} 지도",
                        f"{destination} 기념품",
                        f"{destination} 포토북",
                    ])
                if country:
                    keyword_candidates_en.append(f"{country} travel book")
                    keyword_candidates_ko.append(f"{country} 여행 책")
                # 일반 여행 관련
                keyword_candidates_en.extend([
                    "carry-on luggage",
                    "packing cubes",
                    "travel pillow",
                    "portable luggage scale",
                    "travel adapter",
                    "passport holder",
                    "travel backpack",
                    "compression socks",
                    "noise canceling earbuds",
                    "travel journal",
                    "waterproof camera",
                    "portable wifi hotspot",
                ])
                keyword_candidates_ko.extend([
                    "기내용 캐리어",
                    "여행용 파우치 세트",
                    "목 베개",
                    "휴대용 저울",
                    "여행용 어댑터",
                    "여권 케이스",
                    "여행용 배낭",
                    "압박 양말",
                    "무선 이어폰",
                    "여행 다이어리",
                    "방수 카메라",
                    "포켓 와이파이",
                ])

            # ===== 건강/헬스 =====
            elif "health" in topic_lower or "wellness" in topic_lower or "fitness" in topic_lower:
                if ingredient:
                    keyword_candidates_en.extend([
                        f"{ingredient} supplement",
                        f"{ingredient} vitamins",
                    ])
                    keyword_candidates_ko.extend([
                        f"{ingredient} 영양제",
                        f"{ingredient} 비타민",
                    ])
                # 일반 건강 관련
                keyword_candidates_en.extend([
                    "fitness tracker",
                    "yoga mat",
                    "resistance bands",
                    "foam roller",
                    "protein powder",
                    "multivitamin",
                    "omega 3 supplement",
                    "probiotic",
                    "massage gun",
                    "smart scale",
                    "water bottle",
                    "meal prep containers",
                ])
                keyword_candidates_ko.extend([
                    "피트니스 트래커",
                    "요가 매트",
                    "저항 밴드",
                    "폼롤러",
                    "프로틴 파우더",
                    "종합 비타민",
                    "오메가3 영양제",
                    "유산균",
                    "마사지건",
                    "스마트 체중계",
                    "물병",
                    "밀프렙 용기",
                ])

            # ===== 커피 =====
            elif "coffee" in topic_lower or "cafe" in topic_lower:
                if roaster:
                    keyword_candidates_en.extend([
                        f"{roaster} coffee beans",
                        f"{roaster} roasted coffee",
                    ])
                    keyword_candidates_ko.extend([
                        f"{roaster} 원두",
                        f"{roaster} 로스팅 커피",
                    ])
                if origin:
                    keyword_candidates_en.append(f"{origin} coffee beans")
                    keyword_candidates_ko.append(f"{origin} 원두")
                # 일반 커피 관련
                keyword_candidates_en.extend([
                    "coffee grinder",
                    "pour over coffee maker",
                    "French press",
                    "espresso machine",
                    "coffee scale",
                    "gooseneck kettle",
                    "travel coffee mug",
                    "cold brew maker",
                    "coffee bean storage",
                    "latte art pitcher",
                    "Aeropress",
                    "Chemex",
                ])
                keyword_candidates_ko.extend([
                    "커피 그라인더",
                    "핸드드립 세트",
                    "프렌치프레스",
                    "에스프레소 머신",
                    "커피 저울",
                    "드립포트",
                    "텀블러",
                    "콜드브루 메이커",
                    "원두 보관통",
                    "라떼아트 피처",
                    "에어로프레스",
                    "케멕스",
                ])

            # ===== 게이밍 =====
            elif "gaming" in topic_lower or "game" in topic_lower:
                keyword_candidates_en.extend([
                    "gaming headset",
                    "gaming mouse",
                    "mechanical keyboard RGB",
                    "gaming chair",
                    "gaming monitor",
                    "controller",
                    "mouse pad XXL",
                    "gaming desk",
                    "capture card",
                    "streaming microphone",
                ])
                keyword_candidates_ko.extend([
                    "게이밍 헤드셋",
                    "게이밍 마우스",
                    "기계식 키보드 RGB",
                    "게이밍 의자",
                    "게이밍 모니터",
                    "게임 컨트롤러",
                    "마우스패드 XXL",
                    "게이밍 데스크",
                    "캡처카드",
                    "스트리밍 마이크",
                ])

            # ===== 기타 주제 =====
            else:
                if title:
                    keyword_candidates_en.append(title[:40])
                    keyword_candidates_ko.append(title[:30])

                topic_en = self.topic.replace("-", " ").title()
                topic_ko = self._get_topic_korean()
                keyword_candidates_en.extend([
                    topic_en,
                    f"{topic_en} guide",
                    f"{topic_en} book",
                    f"{topic_en} accessories",
                ])
                keyword_candidates_ko.extend([
                    topic_ko,
                    f"{topic_ko} 가이드",
                    f"{topic_ko} 책",
                    f"{topic_ko} 용품",
                ])

            # 후보가 없으면 기사 제목에서 핵심 명사/고유명사 추출하여 키워드로 사용
            if not keyword_candidates_en:
                topic_en = self.topic.replace("-", " ").title()
                topic_ko = self._get_topic_korean()
                # 제목에서 의미 있는 단어(3글자 이상 영문 단어 또는 2자 이상 한글 명사) 추출
                title_words_en = [w for w in re.findall(
                    r'[A-Za-z]{3,}', title) if w.lower() not in _TITLE_STOPWORDS_EN]
                title_words_ko = re.findall(r'[가-힣]{2,}', title)
                if title_words_en:
                    keyword_candidates_en = [" ".join(title_words_en[:3])]
                    keyword_candidates_ko = [" ".join(title_words_ko[:2])] if title_words_ko else [
                        topic_ko]
                else:
                    keyword_candidates_en = [topic_en]
                    keyword_candidates_ko = [topic_ko]

            # ===== 인덱스 + 해시 기반으로 다양한 키워드 선택 =====
            title_hash = hash(title) if title else hash(str(article_index))
            idx = (article_index + abs(title_hash)
                   ) % len(keyword_candidates_en)
            keyword_en = keyword_candidates_en[idx]
            keyword_ko = keyword_candidates_ko[idx] if idx < len(
                keyword_candidates_ko) else keyword_candidates_ko[0]

            # 한글 제거 (아마존용)
            keyword_en_clean = re.sub(r'[가-힣]', '', keyword_en).strip()
            if not keyword_en_clean or len(keyword_en_clean) < 3:
                keyword_en_clean = self.topic.replace("-", " ").title()

            # 너무 길면 자르기
            keyword_en_clean = keyword_en_clean[:60]
            keyword_ko = keyword_ko[:40]

            if use_amazon:
                search_url = f"https://www.amazon.com/s?k={quote_plus(keyword_en_clean)}"
                return search_url, "Amazon", keyword_ko, keyword_en_clean
            else:
                search_url = f"https://www.coupang.com/np/search?q={quote_plus(keyword_ko)}"
                return search_url, "쿠팡", keyword_ko, keyword_en_clean

        # 폴백
        return self._get_default_product_link(article_index, use_amazon)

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

    def _is_content_image(self, url: str) -> bool:
        """콘텐츠 이미지인지 판별 (아이콘/로고/광고 필터)"""
        if not url:
            return False

        url_lower = url.lower()

        # 필터링할 패턴
        exclude_patterns = [
            'icon', 'logo', 'avatar', 'profile', 'thumbnail',
            'banner', 'ad', 'ads', 'advertisement',
            'tracking', 'pixel', 'beacon',
            '1x1', '2x2', '16x16', '32x32', '64x64',
            'favicon', 'sprite', 'button',
        ]

        for pattern in exclude_patterns:
            if pattern in url_lower:
                return False

        # 크기가 명시된 경우 작은 이미지 제외
        size_match = re.search(r'(\d+)x(\d+)', url_lower)
        if size_match:
            width, height = int(size_match.group(1)), int(size_match.group(2))
            if width < 200 or height < 200:
                return False

        return True

    def _scrape_images_from_url(self, url: str) -> List[str]:
        """원문 URL에서 이미지 URL 수집 (아이콘/로고/광고 필터)"""
        if not url or not url.startswith("http"):
            return []

        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            response = requests.get(url, headers=headers, timeout=10)
            response.raise_for_status()

            soup = BeautifulSoup(response.content, 'html.parser')
            images = []

            # article, main, content 영역 우선 탐색
            content_areas = soup.find_all(['article', 'main', 'div'], class_=re.compile(
                r'(content|article|post|entry)', re.I))
            if not content_areas:
                content_areas = [soup]

            for area in content_areas:
                for img in area.find_all('img'):
                    img_url = img.get('src') or img.get(
                        'data-src') or img.get('data-lazy-src')
                    if img_url:
                        # 상대 경로를 절대 경로로 변환
                        if img_url.startswith('//'):
                            img_url = 'https:' + img_url
                        elif img_url.startswith('/'):
                            from urllib.parse import urlparse
                            parsed = urlparse(url)
                            img_url = f"{parsed.scheme}://{parsed.netloc}{img_url}"

                        # 유효한 콘텐츠 이미지만 추가
                        if img_url.startswith('http') and self._is_content_image(img_url):
                            if img_url not in images:
                                images.append(img_url)

            logger.info(f"Scraped {len(images)} images from {url}")
            return images[:15]  # 최대 15개

        except Exception as e:
            logger.debug(f"Image scraping failed for {url}: {e}")
            return []

    def _validate_image_url_head(self, url: str, timeout: int = 4) -> bool:
        """HEAD 요청으로 이미지 URL 접근 가능 여부 확인"""
        if not url or not url.startswith("http"):
            return False
        # data URI나 placeholder는 검증 불필요
        if url.startswith("data:") or "placeholder" in url.lower():
            return True
        try:
            resp = requests.head(
                url, timeout=timeout, allow_redirects=True,
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/91.0.4472.124 Safari/537.36"
                    )
                },
            )
            ct = resp.headers.get("Content-Type", "")
            return resp.status_code == 200 and ("image" in ct or ct == "")
        except Exception:
            return False

    def _collect_article_images(self):
        """기사 이미지 수집 - 크롤 이미지 우선, 부족하면 URL에서 직접 수집.
        HEAD 요청으로 이미지 접근 가능 여부를 확인한 뒤 사용."""
        for i, art in enumerate(self.articles):
            images = []
            candidates = []

            if art.get("og_image") and str(art["og_image"]).startswith("http"):
                candidates.append(art["og_image"])
            for img in art.get("images", []):
                if img and str(img).startswith("http") and img not in candidates:
                    candidates.append(img)

            # HEAD 요청으로 유효한 이미지만 수집
            for img_url in candidates:
                if self._validate_image_url_head(img_url):
                    images.append(img_url)
                    if not self.featured_image:
                        self.featured_image = img_url
                else:
                    logger.debug(
                        f"Article {i}: skipping inaccessible image {img_url[:60]}")
                if len(images) >= 10:
                    break

            # 이미지가 4개 미만이면 원문 페이지에서 직접 수집
            if len(images) < 4:
                article_url = art.get("url", "")
                if article_url:
                    scraped_images = self._scrape_images_from_url(article_url)
                    for scraped_img in scraped_images:
                        if scraped_img not in images:
                            if self._validate_image_url_head(scraped_img):
                                images.append(scraped_img)
                        if len(images) >= 10:  # 최대 10개까지
                            break

            self._article_images[i] = {"images": images, "source_url": art.get(
                "url", ""), "domain": art.get("domain", "")}
            logger.info(f"Article {i}: collected {len(images)} images")

    def _get_all_article_images(self, idx: int) -> List[str]:
        """크롤 이미지 우선, AI 이미지 보조 - 크롤 이미지를 모두 사용한 뒤 AI 이미지를 마지막에 추가"""
        images = []

        # 1. 크롤 이미지 우선 (실제 기사 사진, 관련성 높음)
        if idx in self._article_images:
            crawled_images = self._article_images[idx]["images"]
            for img in crawled_images:
                if img not in images:
                    images.append(img)

        # 2. 크롤 이미지가 있으면 AI 이미지를 마지막에 1개 추가 (보조)
        if images and self.ai_images:
            ai_img = self.ai_images[idx % len(self.ai_images)]
            if ai_img and str(ai_img).startswith("http") and ai_img not in images:
                images.append(ai_img)

        # 3. 크롤 이미지가 없으면 AI 이미지만 사용
        if not images and self.ai_images:
            ai_img = self.ai_images[idx % len(self.ai_images)]
            if ai_img and str(ai_img).startswith("http"):
                images.append(ai_img)

        # 4. 크롤 이미지도 AI 이미지도 없으면 다른 AI 이미지로 보충
        if len(images) == 0 and self.ai_images:
            images.append(self.ai_images[idx % len(self.ai_images)])

        return images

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
        """GPT를 사용하여 기사 제목들 기반으로 영/한 요약 생성"""
        if self._conclusion_en:
            return

        # GPT로 결론 생성 시도
        try:
            import openai
            api_key = os.getenv("OPENAI_API_KEY")
            if api_key and self.articles:
                client = openai.OpenAI(api_key=api_key)

                # 기사 제목들 수집
                article_titles = [art.get("title", "")[
                    :100] for art in self.articles[:MAX_ARTICLES] if art.get("title")]
                titles_str = "\n".join([f"- {t}" for t in article_titles[:5]])

                prompt = f"""Based on these article titles, write a compelling conclusion summary in both English and Korean.

Topic: {self.topic}
Articles:
{titles_str}

Write:
1. English conclusion (100-150 characters, natural and engaging)
2. Korean conclusion (100-150 characters, natural and engaging)

Return as JSON:
{{"english": "...", "korean": "..."}}"""

                response = client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=[
                        {"role": "system",
                            "content": "You are a content summarization specialist."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.7,
                    max_tokens=300
                )

                result = response.choices[0].message.content.strip()

                if "{" in result and "}" in result:
                    json_str = result[result.find("{"):result.rfind("}")+1]
                    conclusion_data = json.loads(json_str)
                    self._conclusion_en = conclusion_data.get("english", "")
                    self._conclusion_ko = conclusion_data.get("korean", "")

                    if self._conclusion_en and self._conclusion_ko:
                        logger.info("GPT conclusion generation successful")
                        return
        except Exception as e:
            logger.debug(f"GPT conclusion generation failed: {e}")

        # 폴백: 기존 로직
        topic_name = self.topic.replace("-", " ").title()
        if self.articles:
            insights = []
            for art in self.articles[:MAX_ARTICLES]:
                content = self._clean_text(
                    art.get("description", "") or art.get("text", ""))
                if content and len(content) > 30:
                    for s in self._split_sentences(content)[:2]:
                        if 30 < len(s) < 250:
                            insights.append(s)
                            break
            if insights:
                self._conclusion_en = " ".join(insights[:4])[:800]
        if not self._conclusion_en:
            self._conclusion_en = f"Discover the latest {topic_name} trends, insights, and recommendations."
        self._conclusion_ko = safe_translate(
            self._conclusion_en, topic=self.topic)
        if self._conclusion_ko == self._conclusion_en:
            self._conclusion_ko = f"{self._get_topic_korean()}의 최신 트렌드와 인사이트를 확인해보세요."

    def _generate_title(self) -> Tuple[str, str]:
        """GPT를 사용하여 결론 기반 함축 제목 생성"""
        self._generate_conclusion()

        # GPT로 제목 생성 시도
        try:
            import openai
            api_key = os.getenv("OPENAI_API_KEY")
            if api_key and self.articles:
                client = openai.OpenAI(api_key=api_key)

                # 첫 번째 기사 정보
                art = self.articles[0]
                title = art.get("title", "")

                topic_key = self.topic.lower().replace(" ", "-")

                # 음악/영화 특별 처리 유지
                if "movie" in topic_key or "music" in topic_key:
                    movie_title = art.get("movie_title", "")
                    movie_title_en = art.get("movie_title_en", "")
                    artist = art.get("artist", "")
                    song_title = art.get("song_title", "")
                    year = art.get("year", "")

                    if movie_title:
                        year_str = f" ({year})" if year else ""
                        title_en = f"{movie_title_en or movie_title}{year_str} Review"
                        title_ko = translate_title(
                            movie_title_en or movie_title)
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

                # GPT로 일반 제목 생성
                prompt = f"""Based on this conclusion and article title, create compelling post titles.

Topic: {self.topic}
Conclusion: {self._conclusion_en[:200]}
First Article: {title[:100]}

Create:
1. English title (40-60 characters, catchy and SEO-friendly)
2. Korean title (20-40 characters, natural)

Return as JSON:
{{"english": "...", "korean": "..."}}"""

                response = client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=[
                        {"role": "system", "content": "You are a headline specialist."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.7,
                    max_tokens=200
                )

                result = response.choices[0].message.content.strip()

                if "{" in result and "}" in result:
                    json_str = result[result.find("{"):result.rfind("}")+1]
                    title_data = json.loads(json_str)
                    title_en = title_data.get("english", "")
                    title_ko = title_data.get("korean", "")

                    if title_en and title_ko:
                        logger.info("GPT title generation successful")
                        return title_en, title_ko
        except Exception as e:
            logger.debug(f"GPT title generation failed: {e}")

        # 폴백: 기존 로직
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
            badges.append(
                f'<span style="background:#1a1a2e;color:#fff;padding:4px 10px;border-radius:6px;font-size:12px;margin-right:6px;">🏷️ {brand_ko}</span>')
        if product:
            badges.append(
                f'<span style="background:#fff3e0;color:#e65100;padding:4px 10px;border-radius:6px;font-size:12px;">📦 {product}</span>')
        return "".join(badges)

    def _build_intro(self) -> str:
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = self._get_topic_korean()
        count = len(self.articles)
        intro_en = f"Welcome! Today's {topic_name} digest brings you {count} curated articles."
        intro_ko = safe_translate(intro_en, topic=self.topic)
        if intro_ko == intro_en:
            intro_ko = f"환영합니다! 오늘의 {topic_ko} 다이제스트에서 {count}개의 엄선된 기사를 만나보세요."
        highlights = "<br>".join([f"✦ {str(a.get('title', ''))[:70]}" for a in self.articles[:6] if a.get(
            'title')]) or f"✦ {topic_name} 최신 업데이트"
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
                items.append(
                    f'<li style="margin-bottom:12px;"><a href="#section-{i+1}" style="color:#1976D2;text-decoration:underline;font-size:15px;">{str(a.get("title", ""))[:60]}</a></li>')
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
        """Insight 섹션 HTML 생성 - AI로 동적 생성"""
        self.topic.lower()
        article.get("category", "trending")
        article.get("title", "")
        article.get("artist", "")
        article.get("director", "")
        article.get("year", "")
        article.get("behind_the_scenes", "")

        # AI로 Insight 생성 시도
        insight_content = self._generate_ai_insight(article, index)

        if insight_content and insight_content.get("title") and insight_content.get("content"):
            insight_title = insight_content["title"]
            insight_text = insight_content["content"]
            insight_action = insight_content.get(
                "action", "이 콘텐츠에서 배운 것 하나를 오늘 적용해보세요.")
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

    def _build_insight(self, article: dict, index: int) -> str:
        """GPT로 기사별 고유 인사이트 생성 (제목 기반 핵심 포인트 + 실행 포인트)"""
        try:
            import openai
            api_key = os.getenv("OPENAI_API_KEY")
            if not api_key:
                return ""

            client = openai.OpenAI(api_key=api_key)
            title = article.get("title", "")

            prompt = f"""Based on this article title, create a Korean insight box.

Article Title: {title}
Topic: {self.topic}

Generate:
1. A catchy insight title (Korean, 10-20 chars)
2. Key insight content (Korean, 80-150 chars, natural flowing text)
3. One actionable point (Korean, 50-100 chars)

Return as JSON:
{{"title": "...", "content": "...", "action": "..."}}"""

            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": "You are a content insights specialist."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=300
            )

            result = response.choices[0].message.content.strip()

            # Parse JSON
            if "{" in result and "}" in result:
                json_str = result[result.find("{"):result.rfind("}")+1]
                insight_data = json.loads(json_str)

                insight_title = insight_data.get("title", "💡 핵심 인사이트")
                insight_content = insight_data.get("content", "")
                insight_action = insight_data.get("action", "")

                if insight_content:
                    return f'''
<div style="background:linear-gradient(135deg,#fff5f5,#ffe0e0);padding:25px;border-radius:15px;margin:25px 0;border-left:4px solid #ff6b6b;">
  <h3 style="margin:0 0 15px 0;font-size:18px;color:#c92a2a;">💡 {insight_title}</h3>
  <p style="margin:0 0 15px 0;font-size:15px;line-height:1.8;color:#555;">{insight_content}</p>
  {f'<div style="background:white;padding:15px;border-radius:10px;margin-top:15px;"><p style="margin:0;font-size:14px;color:#666;"><strong>🎯 실행 포인트:</strong> {insight_action}</p></div>' if insight_action else ''}
</div>'''
        except Exception as e:
            logger.debug(f"Insight generation failed: {e}")

        return ""

    def _extract_smart_keywords(self, article: dict, idx: int) -> List[Tuple[str, str]]:
        """기사 본문에서 스마트 키워드 추출 - 크롤링 내용 기반 (다양성 보장)

        개선사항:
        - 제목 + 본문 전체에서 핵심 키워드 추출 (고유명사 + TF 기반 주제어)
        - 브랜드명·인물명·제품명·장소명 등 다양한 엔티티 인식
        - 불용어 강화 및 중복 제거 강화
        """
        title = article.get("title", "")
        text = article.get("text", "") or article.get(
            "description", "") or article.get("summary", "")
        combined = f"{title} {text}"

        # 불용어 (확장)
        stopwords = {
            'The', 'This', 'That', 'These', 'Those', 'What', 'How', 'Why',
            'When', 'Where', 'Who', 'Which', 'With', 'From', 'Into', 'About',
            'After', 'Before', 'Between', 'During', 'While', 'Also', 'Just',
            'More', 'Most', 'Some', 'Such', 'New', 'For', 'And', 'But', 'Not',
            'Best', 'Top', 'First', 'Last', 'One', 'Two', 'Three', 'Four', 'Five',
            'All', 'Many', 'Each', 'Every', 'Both', 'Few', 'Other', 'Another',
            'Has', 'Have', 'Had', 'Will', 'Would', 'Could', 'Should', 'May', 'Might',
            'Are', 'Was', 'Were', 'Been', 'Being', 'Get', 'Gets', 'Got', 'Make',
            'Makes', 'Made', 'Say', 'Says', 'Said', 'See', 'Sees', 'Seen',
            'Use', 'Uses', 'Used', 'Look', 'Looks', 'Take', 'Takes', 'Took',
            'Come', 'Goes', 'Give', 'Year', 'Years', 'Week', 'Weeks', 'Month',
            'Day', 'Days', 'Time', 'Times', 'World', 'Global', 'Local', 'National',
            'International', 'American', 'According', 'Through', 'Against',
            'Over', 'Under', 'Since', 'Then', 'Than', 'Very', 'Much',
        }

        # ── 1. 고유명사 추출 (최대 2단어 연속 고유명사 / 약어) ──────────────────
        # 패턴1: 첫 글자 대문자 단어 1~2개 연속 (예: "Apple Music", "Paris Fashion")
        proper_nouns_mixed = re.findall(
            r'\b([A-Z][a-z]{2,}(?:\s+[A-Z][a-z]{2,})?)\b', combined
        )
        # 패턴2: 전체 대문자 약어 (2-6자, 예: NASA, IBM, AI)
        proper_nouns_acronym = re.findall(r'\b([A-Z]{2,6})\b', combined)
        proper_nouns = proper_nouns_mixed + proper_nouns_acronym

        filtered: List[str] = []
        for noun in proper_nouns:
            words_in_noun = noun.split()
            if any(w in stopwords for w in words_in_noun):
                continue
            if noun.isupper():
                if len(noun) >= 2:
                    filtered.append(noun)
            elif len(noun) > 3:
                filtered.append(noun)

        # ── 2. TF 기반 주제어 추출 (소문자 포함 일반 단어에서 자주 나오는 단어) ─
        # 불용어 소문자 집합을 한 번만 계산
        stopwords_lower = {s.lower() for s in stopwords}

        # 제목에서 핵심 2-3단어 조합 우선 추출
        title_words = re.findall(r'\b([A-Za-z]{4,})\b', title)
        title_words = [w for w in title_words if w.capitalize(
        ) not in stopwords and w.lower() not in stopwords_lower]

        # 본문에서 단어 빈도 계산 (TF)
        body_words = re.findall(
            r'\b([A-Za-z]{4,})\b', text[:3000])  # 앞 3000자만 사용
        word_freq: dict = {}
        for w in body_words:
            wl = w.lower()
            if w.capitalize() not in stopwords and wl not in stopwords_lower:
                word_freq[wl] = word_freq.get(wl, 0) + 1

        # 빈도 상위 5개 단어 추출
        top_words = sorted(word_freq.items(),
                           key=lambda x: x[1], reverse=True)[:5]
        tf_keywords = [w.capitalize() for w, _ in top_words if len(w) > 3]

        # 제목 단어 앞에 붙이기
        all_candidates = list(dict.fromkeys(
            filtered + title_words[:3] + tf_keywords))

        # 중복 제거 + 최대 5개
        seen: set = set()
        unique_nouns: List[str] = []
        for noun in all_candidates:
            key = noun.lower()
            if key not in seen:
                seen.add(key)
                unique_nouns.append(noun)
            if len(unique_nouns) >= 5:
                break

        topic_lower = self.topic.lower()

        # 주제별 접미어 매핑
        suffix_map: dict = {
            "coffee": ("원두", "coffee beans"),
            "cafe": ("카페 용품", "cafe supplies"),
            "k-cafe": ("스페셜티 커피", "specialty coffee"),
            "parenting": ("육아 용품", "parenting supplies"),
            "k-beauty": ("스킨케어", "skincare"),
            "beauty": ("화장품", "cosmetics"),
            "fashion": ("패션 아이템", "fashion item"),
            "health": ("건강 용품", "health product"),
            "fitness": ("운동 용품", "fitness gear"),
            "it-tech": ("테크 가젯", "tech gadget"),
            "gaming": ("게이밍 기어", "gaming gear"),
            "book": ("도서", "book"),
            "movie": ("굿즈", "merchandise"),
            "music": ("음악 앨범", "album"),
            "travel": ("여행 용품", "travel gear"),
            "food": ("요리 도구", "cooking tool"),
            "interior": ("인테리어 소품", "home decor"),
        }

        ko_suffix = "관련 상품"
        en_suffix = "product"
        for key, (ko, en) in suffix_map.items():
            if key in topic_lower:
                ko_suffix = ko
                en_suffix = en
                break

        result: List[Tuple[str, str]] = []
        for noun in unique_nouns:
            ko_kw = f"{noun} {ko_suffix}"
            en_kw = f"{noun} {en_suffix}"
            result.append((ko_kw, en_kw))

        # 고유명사가 없으면 제목의 핵심 단어 사용 (구두점 처리 포함)
        if not result and title:
            words = re.findall(r'\b([A-Z][A-Za-z]{3,})\b', title)
            words = [w for w in words if w not in stopwords]
            for w in words[:3]:
                result.append((f"{w} {ko_suffix}", f"{w} {en_suffix}"))

        return result

    def _get_smart_product_link(self, article_index: int, use_amazon: bool = False) -> Tuple[str, str, str, str]:
        """기사별 고유 키워드 기반 제품 링크 (GPT + 스마트 추출 병행, 중복 방지)"""
        if article_index < len(self.articles):
            article = self.articles[article_index]
            title = article.get("title", "")
            # 기사 본문 snippet 추출 (GPT에 추가 컨텍스트 제공)
            snippet = (article.get("text", "") or article.get(
                "description", "") or "")[:400]

            # 1. GPT 키워드 추출 (기사 제목 + 본문 snippet 활용)
            gpt_keywords = self._extract_keywords_with_gpt(
                title, snippet=snippet)

            # 2. 스마트 키워드 추출 (기사 본문 기반)
            smart_keywords = self._extract_smart_keywords(
                article, article_index)

            # 3. GPT + 스마트 키워드 병합 (GPT 우선)
            all_keywords = gpt_keywords + smart_keywords

            chosen_ko: str = ""
            chosen_en: str = ""
            for ko_kw, en_kw in all_keywords:
                key = en_kw.lower()
                if key not in self._used_keywords:
                    chosen_ko = ko_kw
                    chosen_en = en_kw
                    self._used_keywords.add(key)
                    break

            if not chosen_ko:
                # 4. 폴백: 기존 방식
                return self._get_article_product_link(article_index, use_amazon)

            # 링크 생성
            if use_amazon:
                keyword_en_clean = re.sub(r'[가-힣]', '', chosen_en).strip()
                if not keyword_en_clean or len(keyword_en_clean) < 3:
                    keyword_en_clean = self.topic.replace("-", " ").title()
                url = f"https://www.amazon.com/s?k={quote_plus(keyword_en_clean)}"
                store = "Amazon"
                return url, store, chosen_ko, keyword_en_clean
            else:
                url = f"https://www.coupang.com/np/search?q={quote_plus(chosen_ko)}"
                store = "쿠팡"
                return url, store, chosen_ko, chosen_en

        # 폴백
        return self._get_article_product_link(article_index, use_amazon)

    def _extract_keywords_with_gpt(self, title: str, snippet: str = "") -> List[Tuple[str, str]]:
        """GPT로 기사별 고유 제품 키워드 추출

        개선사항:
        - snippet(기사 본문 일부)을 함께 전달해 더 기사 특화된 키워드 생성
        """
        try:
            import openai
            api_key = os.getenv("OPENAI_API_KEY")
            if not api_key:
                return []

            client = openai.OpenAI(api_key=api_key)

            snippet_section = ""
            if snippet:
                snippet_section = f"\nArticle Snippet: {snippet[:300]}"

            prompt = f"""From this article, extract 2-3 specific product keywords that people might want to buy.
Focus on concrete items (brand names, album titles, book names, product types) rather than generic terms.

Article Title: {title}{snippet_section}
Topic: {self.topic}

Return Korean and English keywords in JSON format:
{{"keywords": [{{"ko": "...", "en": "..."}}, ...]}}

Examples:
- "Young Designers Shine at Paris Fashion Week" → {{"ko": "파리 패션위크 디자이너 의류", "en": "Paris Fashion Week designer clothing"}}
- "Ezra Collective Drops New Jazz Album" → {{"ko": "Ezra Collective 재즈 앨범", "en": "Ezra Collective jazz album"}}
- "iPhone 16 Review" → {{"ko": "iPhone 16 케이스", "en": "iPhone 16 case"}}
"""

            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": "You are a product keyword specialist. Extract specific, article-unique keywords."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.5,
                max_tokens=200
            )

            result = response.choices[0].message.content.strip()

            if "{" in result and "}" in result:
                json_str = result[result.find("{"):result.rfind("}")+1]
                data = json.loads(json_str)
                keywords = []
                for kw in data.get("keywords", []):
                    ko = kw.get("ko", "")
                    en = kw.get("en", "")
                    if ko and en:
                        keywords.append((ko, en))
                return keywords
        except Exception as e:
            logger.debug(f"GPT keyword extraction failed: {e}")

        return []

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

        # 주제별 이모지로 더 의미 있는 fallback 표시
        topic_emoji = _get_topic_emoji(self.topic)
        onerror_handler = _make_onerror_small(topic_emoji)

        image_html = f'''
        <div class="article-image" style="margin: 20px 0; text-align: center;">
            <a href="{link_url}" target="_blank" rel="noopener noreferrer" style="display: inline-block;">
                <img src="{image_url}" 
                     alt="{title}" 
                     style="max-width: 100%; height: auto; border-radius: 10px; cursor: pointer;"
                     onerror="{onerror_handler}"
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

        logger.info(
            f"Hero section: placeholder='{placeholder}', img_url={og_image[:50] if og_image else 'None'}...")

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

    def _build_article_sections(self) -> str:
        """기사 섹션들 빌드 - 개선된 버전"""
        if not self.articles:
            logger.warning("_build_article_sections: No articles!")
            return self._build_no_content_message()

        logger.info(
            f"_build_article_sections: Building {len(self.articles[:MAX_ARTICLES])} articles")
        sections = []

        for i, art in enumerate(self.articles[:MAX_ARTICLES]):
            try:
                title = str(art.get("title", f"Section {i+1}"))
                text_en = self._clean_text(
                    art.get("text", "") or art.get("description", ""))
                source_url = art.get("url", "") or "#"
                domain = art.get("domain", "Source")
                art.get("category", "trending")

                logger.info(
                    f"Article {i+1}: '{title[:40]}...', text_len={len(text_en)}")

                # 본문이 없거나 짧으면 description/summary 조합으로 보강
                if not text_en or len(text_en) < 200:
                    parts = [title]
                    for field in ("description", "summary"):
                        val = self._clean_text(art.get(field, "") or "")
                        if val and val != title and val not in parts:
                            parts.append(val)
                    combined = " ".join(parts)
                    if len(combined) > len(text_en):
                        text_en = combined

                # 여전히 50자 미만이면 GPT로 기사 제목 기반 본문 생성
                if not text_en or len(text_en) < 50:
                    logger.info(
                        f"Article {i+1}: text_en too short ({len(text_en)} chars), generating with GPT...")
                    text_en = self._expand_content(title, text_en, domain)

                # 그래도 100자 미만이면 기본 filler 생성
                if not text_en or len(text_en) < 100:
                    text_en = f"This article covers {title}. Explore the latest trends and insights in {self.topic.replace('-', ' ')}. For more details, visit the original source."

                if len(text_en) < 3500:
                    text_en = self._expand_content(title, text_en, domain)

                # ===== 영문 본문 처리 =====
                # 1. 한글+자모 완전 제거
                text_en = re.sub(r'[가-힣ㄱ-ㅎㅏ-ㅣ]+', '', text_en)

                # 2. 이모지 마크다운 헤더 제거 (예: "## 🎵", "### 💡")
                text_en = re.sub(r'#{1,6}\s*[^\w\s]+\s*', '', text_en)
                text_en = re.sub(r'[^\w\s.,!?;:\'"()\-]+', '', text_en)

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

                # 3. 영문 중복 문장 제거
                unique_paragraphs = []
                seen_en = set()
                for p in paragraphs:
                    p_key = p.strip()[:50].lower()
                    if p_key not in seen_en and len(p) > 15:
                        seen_en.add(p_key)
                        unique_paragraphs.append(p)
                paragraphs = unique_paragraphs

                # 크롤 이미지 가져오기
                article_images = self._get_all_article_images(i)

                # 영문 HTML 생성 (이미지 삽입 - 2문단마다)
                para_html_en_parts = []
                for p_idx, p in enumerate(paragraphs):
                    para_html_en_parts.append(
                        f'<p style="font-size:15px;line-height:1.9;color:#333;margin-bottom:16px;">{p}</p>')

                    # 2문단마다 이미지 삽입 (크롤 이미지 우선, AI 이미지는 목록 마지막에 위치)
                    if (p_idx + 1) % 2 == 0 and article_images:
                        img_idx = (p_idx // 2) % len(article_images)
                        if img_idx < len(article_images):
                            img_url = article_images[img_idx]
                            para_html_en_parts.append(
                                self._build_article_image(img_url, title, source_url))

                para_html_en = "".join(para_html_en_parts)
                if not para_html_en:
                    para_html_en = f'<p style="font-size:15px;line-height:1.9;color:#333;">{text_en[:500]}</p>'

                # ===== 한글 번역 =====
                full_text = " ".join(paragraphs)
                text_ko = ""

                logger.info(
                    f"Article {i+1}: full_text length = {len(full_text)}")

                # 번역 시도 (개선된 _translate_full 사용)
                if full_text and len(full_text) > 50:
                    try:
                        logger.info(
                            f"Translating article {i+1} with _translate_full")
                        text_ko = self._translate_full(full_text)

                        if text_ko and re.search(r'[가-힣]', text_ko):
                            logger.info(
                                f"Translation success: {len(text_ko)} Korean chars")
                        else:
                            logger.warning(
                                f"Translation returned no Korean text, using GPT summary")
                            text_ko = ""
                    except Exception as e:
                        logger.error(f"Translation failed: {e}")
                        text_ko = ""

                # 번역 실패 시 GPT 한글 요약 생성
                if not text_ko or not re.search(r'[가-힣]', text_ko):
                    logger.info(
                        f"Generating Korean summary with GPT for article {i+1}")
                    text_ko = self._generate_korean_summary(title, full_text)

                # 최종 안전장치 - 어떤 경우에도 한글 빈칸 방지
                if not text_ko or not re.search(r'[가-힣]', text_ko):
                    topic_ko = self._get_topic_korean()
                    text_ko = f"이 기사는 {topic_ko} 관련 최신 정보를 다루고 있습니다. '{title[:50]}'에 대한 상세한 내용은 원문을 참조해주세요. {topic_ko} 분야의 최신 트렌드와 인사이트를 확인해보세요."
                    logger.warning(
                        f"Article {i+1}: All translation methods failed, using default Korean text")

                # 한글 문단 생성
                ko_paragraphs = []
                ko_current = []
                for sent in self._split_sentences(text_ko):
                    ko_current.append(sent)
                    if len("".join(ko_current)) > 200:
                        ko_paragraphs.append(" ".join(ko_current))
                        ko_current = []
                if ko_current:
                    ko_paragraphs.append(" ".join(ko_current))

                # 4. 한글 중복 문장 제거
                unique_ko_paragraphs = []
                seen_ko = set()
                for p in ko_paragraphs:
                    p_key = p.strip()[:30]
                    if p_key not in seen_ko and len(p) > 10:
                        seen_ko.add(p_key)
                        unique_ko_paragraphs.append(p)
                ko_paragraphs = unique_ko_paragraphs

                para_html_ko = "".join(
                    [f'<p style="font-size:15px;line-height:1.9;color:#333;margin-bottom:16px;">{p}</p>' for p in ko_paragraphs])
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

                # 제품 링크 (_get_smart_product_link 사용 또는 기존 방식)
                use_amazon = (i % 2 == 1)
                try:
                    # 기사별 고유 키워드 사용
                    product_url, store, keyword_ko, keyword_en = self._get_smart_product_link(
                        i, use_amazon)
                except:
                    try:
                        product_url, store, keyword_ko, keyword_en = self._get_article_product_link(
                            i, use_amazon)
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

                # Insight 섹션 추가
                try:
                    insight_html = self._build_insight(art, i)
                except Exception as e:
                    logger.warning(f"Insight generation failed: {e}")
                    insight_html = ""

                # 주제별 이모지로 큰 이미지 fallback 생성
                topic_emoji = _get_topic_emoji(self.topic)
                onerror_large = _make_onerror_large(topic_emoji)

                section_html = f'''
<section id="section-{i+1}" style="margin-bottom:50px;padding-bottom:40px;border-bottom:2px solid #eee;">
  <h2 style="font-size:22px;color:#222;border-left:5px solid #1976D2;padding-left:16px;margin-bottom:20px;">{title}</h2>
  
  <figure style="margin:24px 0;text-align:center;">
    <a href="{source_url}" target="_blank" rel="noopener noreferrer">
      <img src="{img_url}" alt="{title[:50]}" style="width:100%;max-height:400px;object-fit:cover;border-radius:12px;box-shadow:0 4px 12px rgba(0,0,0,0.1);" onerror="{onerror_large}">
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
        logger.info(
            f"_build_article_sections: Total {len(sections)} sections, {len(result)} chars")

        return result if result else self._build_no_content_message()

    def _expand_content(self, title: str, original: str, domain: str) -> str:
        """본문 확장 - GPT로 3000-4000자 전문가 분석/해설 생성"""
        # 먼저 GPT로 풍부한 내용 생성 시도
        try:
            import openai
            api_key = os.getenv("OPENAI_API_KEY")
            if api_key:
                client = openai.OpenAI(api_key=api_key)
                topic_name = self.topic.replace("-", " ").title()

                prompt = f"""Write a comprehensive expert analysis article in English based on this title and snippet.

Title: {title}
Original content: {original[:500] if original else "(no content)"}
Topic: {topic_name}

Requirements:
- Write 3000-4000 characters of expert commentary, context, and analysis
- Analyze the topic and explain why it matters to readers
- Include relevant statistics, facts, or data points where appropriate
- Provide historical context or industry background
- Add expert perspectives and actionable insights
- Include specific examples, case studies, or real-world applications
- Add comparison with alternatives or competitors
- Provide step-by-step guides or how-to sections where relevant
- Include expert quotes or industry data points
- Use natural paragraph transitions
- DO NOT use bullet points or markdown headers
- Write as flowing, engaging prose paragraphs
- Be specific and informative, avoid generic filler phrases

Write the expert analysis:"""

                response = client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=[
                        {"role": "system", "content": "You are an expert analyst and journalist writing in-depth, SEO-friendly articles. Provide specific facts, statistics, and insights."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.7,
                    max_tokens=5000
                )

                expanded = response.choices[0].message.content.strip()
                if len(expanded) > 500:
                    logger.info(
                        f"GPT expand succeeded: {len(expanded)} chars for '{title[:40]}'")
                    return expanded
        except Exception as e:
            logger.debug(f"GPT expand failed: {e}")

        # 폴백: 더 풍부한 내용으로 기존 로직 개선
        topic_name = self.topic.replace("-", " ").title()
        if original and len(original) > 50:
            sentences = self._split_sentences(original)
            expanded_parts = []
            for i, sent in enumerate(sentences):
                expanded_parts.append(sent)
                if i > 0 and i % 2 == 0 and i < len(sentences) - 1:
                    connectors = [
                        f"This development reflects the evolving landscape of the {topic_name} industry.",
                        f"Analysts and enthusiasts in the {topic_name} space are closely monitoring these trends.",
                        "The broader implications of this news extend well beyond the immediate context.",
                        f"For those following the {topic_name} sector, this represents a significant milestone.",
                        "Market observers note that such developments often signal deeper structural shifts.",
                    ]
                    expanded_parts.append(connectors[i % len(connectors)])
            expanded = " ".join(expanded_parts)
            expanded += (
                f" This topic continues to attract significant attention from {topic_name} professionals and enthusiasts alike."
                f" For comprehensive coverage and the latest updates, visit the original source at {domain}."
            )
            return expanded
        return (
            f"This article from {domain} provides an in-depth look at: {title}. "
            f"The {topic_name} sector continues to evolve rapidly, driven by innovation, consumer demand, and global trends. "
            f"Understanding these developments is crucial for anyone engaged with or interested in {topic_name}. "
            f"Staying informed about the latest news and analysis helps readers make better decisions "
            f"and appreciate the full context of ongoing changes. "
            f"For comprehensive details and expert perspectives, visit the original source at {domain}."
        )

    def _build_no_content_message(self) -> str:
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = self._get_topic_korean()
        ai_gallery = ""
        if self.ai_images:
            imgs = "".join(
                [f'<div style="flex:1;min-width:280px;max-width:400px;margin:10px;"><img src="{img}" alt="{topic_name} {i+1}" style="width:100%;height:220px;object-fit:cover;border-radius:14px;box-shadow:0 3px 12px rgba(0,0,0,0.15);"></div>' for i, img in enumerate(self.ai_images[:6])])
            ai_gallery = f'<div style="margin:35px 0;"><h3 style="text-align:center;color:#444;font-size:22px;margin-bottom:25px;">🎨 AI Generated Images</h3><div style="display:flex;flex-wrap:wrap;justify-content:center;gap:20px;">{imgs}</div></div>'
        return f'''
<section style="padding:50px 30px;background:linear-gradient(135deg,#f5f5f5 0%,#e8e8e8 100%);border-radius:20px;margin:40px 0;">
  <h2 style="text-align:center;color:#444;font-size:28px;margin-bottom:15px;">🔥 {topic_name}</h2>
  <h3 style="text-align:center;color:#666;font-size:20px;margin-bottom:30px;">{topic_ko}</h3>
  <p style="text-align:center;color:#666;font-size:16px;margin:20px auto;max-width:600px;">We're curating the best {topic_name.lower()} content for you!</p>
  {ai_gallery}
</section>'''

    def _build_product_section(self) -> str:
        """추천 제품 섹션 - 크롤 이미지 우선, GPT 키워드 사용

        개선사항:
        - 6개 카드가 모두 다른 검색어를 사용하도록 보장
        - 각 카드마다 다른 기사에서 추출한 키워드 사용
        """
        topic_ko = self._get_topic_korean()
        topic_name = self.topic.replace("-", " ").title()

        logger.info(
            f"Product section: {len(self.ai_images) if self.ai_images else 0} AI images available")

        # 기사에서 키워드 추출 (GPT 활용)
        keywords = self._extract_product_keywords()

        # 최소 6개 확보: 부족 시 토픽별 다양한 fallback 키워드 추가
        fallback_pairs = [
            (topic_ko, topic_name),
            (f"{topic_ko} 추천", f"best {topic_name.lower()}"),
            (f"인기 {topic_ko}", f"popular {topic_name.lower()}"),
            (f"최신 {topic_ko}", f"new {topic_name.lower()}"),
            (f"{topic_ko} 선물", f"{topic_name.lower()} gift"),
            (f"프리미엄 {topic_ko}", f"premium {topic_name.lower()}"),
        ]
        fb_idx = 0
        seen_fallback: set = {kw[1].lower() for kw in keywords}
        while len(keywords) < 6:
            fb_ko, fb_en = fallback_pairs[fb_idx % len(fallback_pairs)]
            if fb_en.lower() not in seen_fallback:
                seen_fallback.add(fb_en.lower())
                keywords.append((fb_ko, fb_en))
            fb_idx += 1
            if fb_idx > 20:  # 무한 루프 방지
                keywords.append((topic_ko, topic_name))
                break

        # 크롤 이미지 수집 (모든 기사에서)
        crawled_images = []
        for idx in range(len(self.articles)):
            article_imgs = self._get_all_article_images(idx)
            crawled_images.extend(article_imgs)

        logger.info(
            f"Product section: {len(crawled_images)} crawled images collected")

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

            # 이미지 우선순위: 1. 크롤 이미지 (관련성 높음), 2. AI 이미지 (보조)
            img_url = ""
            if crawled_images:
                img_idx = i % len(crawled_images)
                img_url = crawled_images[img_idx] if img_idx < len(
                    crawled_images) else ""
            if not img_url and self.ai_images:
                img_idx = i % len(self.ai_images)
                img_url = self.ai_images[img_idx] if img_idx < len(
                    self.ai_images) else ""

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
        """기사들에서 제품 키워드 추출 - 기사별 고유 키워드 보장, 스마트 키워드 우선, GPT 활용

        개선사항:
        - 각 기사별로 고유한 키워드 쌍 추출 (topic 기본값에 의존하지 않음)
        - 기사 제목+본문 내용에서 직접 검색어 추출
        - 중복 키워드 방지를 위한 전역 seen 집합 사용
        """
        keywords = []
        seen_en: set = set()  # 기사 간 중복 방지

        for idx, article in enumerate(self.articles[:MAX_ARTICLES]):
            # 1. 크롤러에서 이미 생성한 goods_keywords 먼저 사용
            if "goods_keywords" in article and article["goods_keywords"]:
                art_keywords = article["goods_keywords"]

                if isinstance(art_keywords, list):
                    for kw in art_keywords:
                        if isinstance(kw, tuple) and len(kw) >= 2:
                            en_key = kw[1].lower()
                            if en_key not in seen_en:
                                seen_en.add(en_key)
                                keywords.append(kw)
                        elif isinstance(kw, str):
                            kl = kw.lower()
                            if kl not in seen_en:
                                seen_en.add(kl)
                                keywords.append((kw, kw))
                elif isinstance(art_keywords, tuple) and len(art_keywords) >= 2:
                    en_key = art_keywords[1].lower()
                    if en_key not in seen_en:
                        seen_en.add(en_key)
                        keywords.append(art_keywords)
                continue

            # 2. 스마트 키워드 추출 (기사 본문 기반 고유명사/브랜드 추출) - PRIMARY
            smart_kws = self._extract_smart_keywords(article, idx)
            added = 0
            for kw in smart_kws:
                en_key = kw[1].lower()
                if en_key not in seen_en and added < 2:
                    seen_en.add(en_key)
                    keywords.append(kw)
                    added += 1
            if added > 0:
                continue

            # 3. GPT로 제품 키워드 추출 (기사 제목 + 본문 snippet 활용)
            title = article.get("title", "")
            snippet = (article.get("text", "") or article.get(
                "description", "") or "")[:300]
            gpt_keywords = self._extract_keywords_with_gpt(
                title, snippet=snippet)
            added = 0
            for kw in gpt_keywords:
                en_key = kw[1].lower()
                if en_key not in seen_en and added < 2:
                    seen_en.add(en_key)
                    keywords.append(kw)
                    added += 1
            if added > 0:
                continue

            # 4. 폴백: 제목에서 고유명사 추출
            extracted = self._extract_proper_nouns_from_title(title)

            for name in extracted[:2]:
                name_lower = name.lower()
                if name_lower not in seen_en:
                    seen_en.add(name_lower)
                    keywords.append((name, name))

                    # 외부 API로 관련 제품 가져오기
                    related = self._fetch_related_products_from_api(name)
                    if related:
                        for rk in random.sample(related, min(4, len(related))):
                            rk_en = rk[1].lower() if isinstance(
                                rk, tuple) and len(rk) >= 2 else rk.lower()
                            if rk_en not in seen_en:
                                seen_en.add(rk_en)
                                keywords.append(rk)

        # 최종 중복 제거 (영문 키 기준)
        final_seen = set()
        unique = []
        for kr, en in keywords:
            key = en.lower()
            if key not in final_seen and len(en) >= 2:
                final_seen.add(key)
                unique.append((kr, en))

        # 부족하면 토픽 기반 추가
        if len(unique) < 2:
            topic_name = self.topic.replace("-", " ")
            related = self._fetch_related_products_from_api(topic_name)
            if related:
                for rk in related[:3]:
                    rk_en = rk[1].lower() if isinstance(
                        rk, tuple) and len(rk) >= 2 else rk.lower()
                    if rk_en not in final_seen:
                        final_seen.add(rk_en)
                        unique.append(rk)
            else:
                if topic_name.lower() not in final_seen:
                    unique.append((topic_name, topic_name))

        random.shuffle(unique)
        return unique[:6]

    def _fetch_related_products_from_api(self, keyword: str) -> List[Tuple[str, str]]:
        """외부 API로 관련 제품/검색어 가져오기"""
        related = []

        # 🔥 방법 1: Google Autocomplete API (무료)
        try:
            url = f"http://suggestqueries.google.com/complete/search"
            params = {
                "client": "firefox",
                "q": keyword,
            }
            resp = requests.get(url, params=params, timeout=5)
            if resp.status_code == 200:
                data = resp.json()
                suggestions = data[1] if len(data) > 1 else []

                for suggestion in suggestions[:8]:
                    if suggestion.lower() != keyword.lower():
                        related.append((suggestion, suggestion))
        except:
            pass

        # 🔥 방법 2: DuckDuckGo Autocomplete (폴백)
        if not related:
            try:
                url = f"https://duckduckgo.com/ac/"
                params = {"q": keyword}
                resp = requests.get(url, params=params, timeout=5)
                if resp.status_code == 200:
                    data = resp.json()
                    for item in data[:8]:
                        phrase = item.get("phrase", "")
                        if phrase and phrase.lower() != keyword.lower():
                            related.append((phrase, phrase))
            except:
                pass

        # 🔥 방법 3: 쿠팡 자동완성 (한국어 제품)
        if len(related) < 4:
            try:
                url = f"https://www.coupang.com/ac/v1"
                params = {"q": keyword}
                headers = {"User-Agent": "Mozilla/5.0"}
                resp = requests.get(url, params=params,
                                    headers=headers, timeout=5)
                if resp.status_code == 200:
                    data = resp.json()
                    for item in data.get("suggestions", [])[:5]:
                        text = item.get("text", "") or item.get("keyword", "")
                        if text and text.lower() != keyword.lower():
                            related.append((text, keyword))  # 한글, 영문
            except:
                pass

        return related

    def _extract_proper_nouns_from_title(self, title: str) -> List[str]:
        """제목에서 고유명사 추출"""
        if not title:
            return []

        skip_words = {"The", "A", "An", "Is", "Are", "Was", "Were", "Has", "Have",
                      "How", "What", "Why", "When", "Where", "Who", "And", "Or",
                      "But", "For", "With", "From", "Into", "About", "This", "That",
                      "New", "Could", "Would", "Should", "Will", "Can", "May", "Just",
                      "After", "Before", "During", "While", "Says", "Said", "Its"}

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
                items.append(
                    f'<li style="margin-bottom:10px;"><a href="{url}" target="_blank" rel="noopener" style="color:#1976D2;text-decoration:underline;font-size:15px;">{title}</a> <span style="color:#888;font-size:12px;">({domain})</span></li>')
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
