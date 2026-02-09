# -*- coding: utf-8 -*-
"""
Base - 공통 상수, 유틸리티, 통계 관리 (콘텐츠 4배 확장 버전)
원본 리스트 전체 복원
"""
import os
import re
import random
import logging
import requests
from typing import List, Dict, Tuple, Optional
from datetime import datetime
from urllib.parse import quote_plus, urlparse
import feedparser
import re
from collections import Counter
import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

# ===== 크롤링 설정 - 4배로 강화 =====
MIN_TEXT_LENGTH = 30
MIN_TITLE_LENGTH = 3
MAX_ARTICLES_PER_FEED = 100
RETRY_COUNT = 5
REQUEST_TIMEOUT = 25
CONTENT_MULTIPLIER = 4.0
CRAWL_MULTIPLIER = 4.0

# ===== 크롤 통계 =====
_crawl_stats = {}

# 전역 캐시 - 같은 기사 중복 방지
_USED_ARTICLE_TITLES = set()
_USED_ARTICLE_URLS = set()


def clear_article_cache():
    """기사 캐시 초기화 (새 세션 시작 시)"""
    global _USED_ARTICLE_TITLES, _USED_ARTICLE_URLS
    _USED_ARTICLE_TITLES = set()
    _USED_ARTICLE_URLS = set()


def is_article_used(article: dict) -> bool:
    """이미 사용한 기사인지 확인"""
    title = article.get("title", "").lower().strip()
    url = article.get("url", "").lower().strip()
    
    # 제목 유사도 체크 (앞 50자)
    title_key = title[:50] if title else ""
    
    if title_key and title_key in _USED_ARTICLE_TITLES:
        return True
    if url and url in _USED_ARTICLE_URLS:
        return True
    
    return False


def mark_article_used(article: dict):
    """기사를 사용함으로 표시"""
    title = article.get("title", "").lower().strip()
    url = article.get("url", "").lower().strip()
    
    if title:
        _USED_ARTICLE_TITLES.add(title[:50])
    if url:
        _USED_ARTICLE_URLS.add(url)


def fetch_full_article_content(url: str, max_chars: int = 5000) -> str:
    """URL에서 실제 기사 본문 크롤링"""
    if not url:
        return ""
    
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # 불필요한 요소 제거
        for tag in soup.find_all(['script', 'style', 'nav', 'header', 'footer', 'aside', 'iframe', 'form']):
            tag.decompose()
        
        # 본문 추출 시도 (사이트별 선택자)
        content = ""
        
        # 일반적인 본문 컨테이너
        selectors = [
            'article', 
            '[class*="article-body"]',
            '[class*="story-body"]',
            '[class*="post-content"]',
            '[class*="entry-content"]',
            '[class*="content-body"]',
            'main',
        ]
        
        for selector in selectors:
            container = soup.select_one(selector)
            if container:
                # p 태그에서 텍스트 추출
                paragraphs = container.find_all('p')
                text_parts = [p.get_text().strip() for p in paragraphs if len(p.get_text().strip()) > 30]
                if text_parts:
                    content = "\n\n".join(text_parts)
                    break
        
        # 선택자 못 찾으면 모든 p 태그
        if not content:
            paragraphs = soup.find_all('p')
            text_parts = [p.get_text().strip() for p in paragraphs if len(p.get_text().strip()) > 50]
            content = "\n\n".join(text_parts[:20])  # 상위 20개 단락
        
        # 최대 길이 제한
        if len(content) > max_chars:
            content = content[:max_chars] + "..."
        
        logger.info(f"Fetched {len(content)} chars from {url[:50]}")
        return content
        
    except Exception as e:
        logger.warning(f"Failed to fetch article content: {url[:50]} - {e}")
        return ""


def expand_article_content(article: dict, topic: str) -> dict:
    """기사 내용 확장 - 첫 번째 소제 집중, 3배 분량"""
    text = article.get("text", "") or article.get("description", "")
    title = article.get("title", "")
    url = article.get("url", "")
    domain = article.get("domain", "")
    
    if article.get("_expanded"):
        return article
    
    # 🔥 원문 크롤링 더 많이 (20000자)
    if len(text) < 5000 and url:
        full_content = fetch_full_article_content(url, max_chars=20000)
        if len(full_content) > len(text):
            text = full_content
            logger.info(f"Fetched full content: {len(text)} chars")
    
    sources = []
    if domain and url:
        sources.append({"name": domain, "url": url, "type": "Primary", "image": article.get("og_image", "")})
    
    # 메인 주제 추출
    main_subject = _extract_main_subject(title)
    main_keywords = _extract_main_keywords(title, text)
    
    expanded_parts = []
    
    # ========================================
    # 🔥 제목 - 완전히 유지
    # ========================================
    expanded_parts.append(f"# {title}\n\n")
    
    # ========================================
    # 서론 - 더 길게 (기존 3문장 → 8문장)
    # ========================================
    sentences = [s.strip() for s in text.replace("\n", " ").split(". ") if len(s.strip()) > 20]
    
    expanded_parts.append("## 📌 서론 (Introduction)\n\n")
    
    if sentences:
        # 🔥 첫 8문장으로 서론 확장
        intro_sentences = sentences[:8]
        
        # 첫 단락: 핵심 요약
        expanded_parts.append(f"**핵심:** {intro_sentences[0]}.\n\n")
        
        # 나머지 서론 문장
        for sent in intro_sentences[1:]:
            if len(sent) > 25:
                expanded_parts.append(f"{sent}.\n\n")
        
        expanded_parts.append(f"\n**이 기사의 핵심 주제: '{main_subject}'**\n\n")
    
    # ========================================
    # 🔥 본론 1: 현재 상황 - 대폭 확장
    # ========================================
    expanded_parts.append("---\n\n## 📰 본론 1: 현재 상황\n\n")
    
    # 메인 키워드 관련 문장 필터링
    relevant_sentences = []
    for sent in sentences[8:]:
        sent_lower = sent.lower()
        if any(kw.lower() in sent_lower for kw in main_keywords[:5]):
            relevant_sentences.append(sent)
    
    # 🔥 최소 15문장 확보
    if len(relevant_sentences) < 15:
        relevant_sentences = sentences[8:40]
    
    # 본론 1에 충분한 문장 배치
    for i, sent in enumerate(relevant_sentences[:15]):
        if len(sent) > 25:
            # 중요 키워드 강조
            if any(kw.lower() in sent.lower() for kw in main_keywords[:3]):
                expanded_parts.append(f"**{sent}.**\n\n")
            elif any(c.isdigit() for c in sent):  # 숫자 포함
                expanded_parts.append(f"**{sent}.**\n\n")
            else:
                expanded_parts.append(f"{sent}.\n\n")
    
    # ========================================
    # 본론 2: 배경 및 맥락
    # ========================================
    expanded_parts.append("---\n\n## 📚 본론 2: 배경 및 맥락\n\n")
    
    # Wikipedia 배경
    try:
        for subject in [main_subject] + main_keywords[:2]:
            wiki = fetch_wikipedia_summary(subject)
            if wiki and len(wiki) > 200:
                expanded_parts.append(f"### {subject} 배경\n\n")
                expanded_parts.append(f"{wiki}\n\n")
                sources.append({
                    "name": f"Wikipedia - {subject}",
                    "url": f"https://en.wikipedia.org/wiki/{subject.replace(' ', '_')}",
                    "type": "Background",
                    "image": ""
                })
                break
    except:
        pass
    
    # 추가 배경 문장
    for sent in relevant_sentences[15:25]:
        if len(sent) > 25:
            expanded_parts.append(f"{sent}.\n\n")
    
    # ========================================
    # 본론 3: 반응과 여론
    # ========================================
    expanded_parts.append("---\n\n## 💬 본론 3: 반응과 여론\n\n")
    
    try:
        reddit_contents = fetch_reddit_content(f"{main_subject}", limit=5)
        if reddit_contents:
            expanded_parts.append(f"**'{main_subject}'에 대한 사람들의 반응:**\n\n")
            for i, content in enumerate(reddit_contents):
                clean = _blur_personal_info(content[:600])
                expanded_parts.append(f"**의견 {i+1}:**\n> _{clean}_\n\n")
            sources.append({"name": "Reddit", "url": "https://reddit.com", "type": "Reactions", "image": ""})
    except:
        pass
    
    # ========================================
    # 본론 4: 관련 동향 (같은 주제만)
    # ========================================
    expanded_parts.append("---\n\n## 🔍 본론 4: 관련 동향\n\n")
    
    try:
        existing_titles = {title.lower()}
        additional = fetch_additional_articles(topic, existing_titles, limit=10)
        
        related = []
        for art in additional:
            if is_article_used(art):
                continue
            
            art_content = (art.get("title", "") + " " + art.get("text", "")).lower()
            
            # 🔥 메인 키워드 3개 이상 매치해야 관련 기사
            match_count = sum(1 for kw in main_keywords[:5] if kw.lower() in art_content)
            
            if match_count >= 3:
                related.append(art)
                mark_article_used(art)
                if len(related) >= 3:
                    break
        
        if related:
            for art in related:
                art_title = art.get("title", "")
                art_text = art.get("text", "") or art.get("description", "")
                art_url = art.get("url", "")
                art_domain = art.get("domain", "")
                
                if len(art_text) < 800 and art_url:
                    full = fetch_full_article_content(art_url, max_chars=3000)
                    if len(full) > len(art_text):
                        art_text = full
                
                expanded_parts.append(f"### {art_title}\n\n")
                expanded_parts.append(f"{art_text[:1500]}\n\n")
                
                if art_domain and art_url:
                    sources.append({
                        "name": art_domain,
                        "url": art_url,
                        "type": "Related",
                        "image": art.get("og_image", "")
                    })
        else:
            # 관련 기사 없���면 원본에서 더 추출
            for sent in relevant_sentences[25:35]:
                if len(sent) > 25:
                    expanded_parts.append(f"{sent}.\n\n")
    except:
        pass
    
    # ========================================
    # 결론: 시사점과 전망
    # ========================================
    expanded_parts.append("---\n\n## 💡 결론: 시사점과 전망\n\n")
    
    # 시사점 문장 추출
    implications = _generate_focused_implications(main_subject, text, topic)
    expanded_parts.append(f"{implications}\n\n")
    
    # 핵심 수치
    key_data = _extract_key_data(text)
    if key_data:
        expanded_parts.append("### 📊 핵심 수치\n\n")
        for data in key_data[:5]:
            expanded_parts.append(f"- **{data}**\n")
        expanded_parts.append("\n")
    
    # 마무리
    expanded_parts.append(f"### 📝 요약\n\n")
    expanded_parts.append(f"**'{main_subject}'** 관련 이번 소식은 {topic.replace('-', ' ')} 분야에서 주목할 만한 변화입니다. 향후 추가 발전 상황을 지켜볼 필요가 있습니다.\n\n")
    
    # 최종 정리
    final_text = "".join(expanded_parts)
    final_text = _remove_duplicate_sentences(final_text)
    
    article["text"] = final_text
    article["sources"] = sources
    article["_expanded"] = True

    # 🔥 실제 콘텐츠 기반 goods_keywords 생성
    article["goods_keywords"] = _extract_product_keywords(title, text, topic)
    
    logger.info(f"Expanded ('{main_subject}'): {len(article['text'])} chars, {len(sources)} sources")
    return article

def _extract_product_keywords(title: str, text: str, topic: str) -> List[Tuple[str, str]]:
    """실제 콘텐츠에서 제품/검색 키워드 추출"""
    keywords = []
    content = (title + " " + text).lower()
    
    # 🔥 1. 제목에서 제품명/브랜드 추출
    title_words = title.split()
    product_names = []
    
    # 대문자로 시작하는 단어 = 브랜드/제품명 가능성
    for i, word in enumerate(title_words):
        clean = ''.join(c for c in word if c.isalnum())
        if len(clean) >= 2 and clean[0].isupper():
            # 연속된 고유명사 합치기
            if product_names and i > 0 and title_words[i-1][0].isupper():
                product_names[-1] = product_names[-1] + " " + clean
            else:
                product_names.append(clean)
    
    # 제품명을 키워드로 추가
    for name in product_names[:3]:
        if len(name) >= 3:
            keywords.append((name, name))
    
    # 🔥 2. 콘텐츠에서 제품 카테고리 추출
    product_patterns = {
        # IT/Tech
        "controller": ("게임 컨트롤러", "gaming controller"),
        "gamepad": ("게임패드", "gamepad"),
        "keyboard": ("키보드", "mechanical keyboard"),
        "mouse": ("게이밍 마우스", "gaming mouse"),
        "monitor": ("모니터", "gaming monitor"),
        "headset": ("헤드셋", "gaming headset"),
        "laptop": ("노트북", "laptop"),
        "tablet": ("태블릿", "tablet"),
        "smartphone": ("스마트폰", "smartphone"),
        "smartwatch": ("스마트워치", "smartwatch"),
        "earbuds": ("이어버드", "wireless earbuds"),
        "speaker": ("스피커", "bluetooth speaker"),
        "camera": ("카메라", "camera"),
        "drone": ("드론", "drone"),
        "vr": ("VR 헤드셋", "VR headset"),
        "gpu": ("그래픽카드", "graphics card"),
        "cpu": ("CPU", "processor"),
        "ssd": ("SSD", "SSD storage"),
        "router": ("라우터", "wifi router"),
        
        # Gaming
        "nintendo": ("닌텐도", "Nintendo"),
        "switch": ("닌텐도 스위치", "Nintendo Switch"),
        "playstation": ("플레이스테이션", "PlayStation"),
        "xbox": ("엑스박스", "Xbox"),
        "steam deck": ("스팀덱", "Steam Deck"),
        "ps5": ("PS5", "PlayStation 5"),
        
        # Software/Apps
        "app": ("앱", "app"),
        "software": ("소프트웨어", "software"),
        
        # Books
        "book": ("책", "book"),
        "novel": ("소설", "novel"),
        "ebook": ("전자책", "ebook"),
        
        # Economy/Business
        "stock": ("주식", "stock investment"),
        "crypto": ("암호화폐", "cryptocurrency"),
        "bitcoin": ("비트코인", "bitcoin"),
        "etf": ("ETF", "ETF investment"),
    }
    
    for pattern, (kr, en) in product_patterns.items():
        if pattern in content:
            keywords.append((kr, en))
            if len(keywords) >= 5:
                break
    
    # 🔥 3. 토픽별 기본 키워드 (폴백)
    if len(keywords) < 2:
        topic_defaults = {
            "it-tech": [("테크 가젯", "tech gadget"), ("전자기기", "electronics")],
            "economy": [("투자 도서", "investment book"), ("경제 뉴스", "economy news")],
            "blockchain": [("암호화폐", "cryptocurrency"), ("블록체인", "blockchain")],
            "book": [("베스트셀러", "bestseller book"), ("신간", "new release book")],
            "game": [("게임", "video game"), ("게이밍 기어", "gaming gear")],
            "movie": [("영화", "movie"), ("스트리밍", "streaming")],
            "music": [("음악", "music"), ("헤드폰", "headphones")],
            "interior": [("인테리어", "interior design"), ("가구", "furniture")],
            "automotive": [("자동차", "automobile"), ("전기차", "electric vehicle")],
            "science": [("과학", "science"), ("교육", "education")],
            "photo": [("카메라", "camera"), ("사진", "photography")],
        }
        keywords.extend(topic_defaults.get(topic, [("관련 제품", "related product")]))
    
    # 중복 제거
    seen = set()
    unique = []
    for kr, en in keywords:
        if en.lower() not in seen:
            seen.add(en.lower())
            unique.append((kr, en))
    
    return unique[:5]


def _extract_main_subject(title: str) -> str:
    """제목에서 메인 주제 추출"""
    # 고유명사 추출 (대문자로 시작하는 단어)
    words = title.split()
    proper_nouns = []
    
    for i, word in enumerate(words):
        clean = ''.join(c for c in word if c.isalnum())
        if len(clean) >= 2 and clean[0].isupper():
            # 연속된 고유명사 합치기 (예: "Jeff D'Onofrio")
            if proper_nouns and i > 0 and words[i-1][0].isupper():
                proper_nouns[-1] = proper_nouns[-1] + " " + clean
            else:
                proper_nouns.append(clean)
    
    # 첫 번째 고유명사가 메인 주제
    if proper_nouns:
        return proper_nouns[0]
    
    # 고유명사가 없으면 제목에서 핵심 단어
    key_words = [w for w in words if len(w) > 4 and w.isalpha()]
    return key_words[0] if key_words else title[:30]


def _extract_main_keywords(title: str, text: str) -> List[str]:
    """메인 키워드 추출 (관련성 필터링용)"""
    keywords = []
    
    # 제목에서 추출
    for word in title.split():
        clean = ''.join(c for c in word if c.isalnum())
        if len(clean) >= 3:
            keywords.append(clean)
    
    # 자주 등장하는 단어 추출
    from collections import Counter
    text_words = text.lower().split()
    word_freq = Counter(w for w in text_words if len(w) >= 4 and w.isalpha())
    
    # 상위 5개 추가
    for word, _ in word_freq.most_common(5):
        if word not in [kw.lower() for kw in keywords]:
            keywords.append(word)
    
    return keywords[:10]


def _generate_focused_implications(main_subject: str, text: str, topic: str) -> str:
    """메인 주제 기반 시사점 - 실제 내용에서 추출"""
    sentences = [s.strip() for s in text.split(". ") if len(s.strip()) > 30]
    
    implications = []
    
    # 🔥 텍스트에서 시사점이 될 만한 문장 추출
    implication_keywords = [
        "impact", "affect", "influence", "change", "future", "expect",
        "suggest", "indicate", "mean", "result", "lead", "cause",
        "important", "significant", "concern", "opportunity", "challenge"
    ]
    
    for sent in sentences[-10:]:  # 뒷부분 문장에서 시사점 찾기
        sent_lower = sent.lower()
        if any(kw in sent_lower for kw in implication_keywords):
            implications.append(sent)
            if len(implications) >= 3:
                break
    
    # 부족하면 마지막 문장들 사용
    if len(implications) < 2:
        implications.extend(sentences[-3:])
    
    return ". ".join(implications[:3]) + "."


def _generate_expert_analysis(title: str, text: str, topic: str) -> str:
    """전문가 분석 - 실제 내용 기반"""
    sentences = [s.strip() for s in text.split(". ") if len(s.strip()) > 30]
    
    analysis = []
    
    # 🔥 분석/전망 관련 문장 추출
    analysis_keywords = [
        "analyst", "expert", "according", "report", "study", "research",
        "forecast", "predict", "outlook", "trend", "growth", "decline",
        "believe", "think", "view", "opinion", "perspective"
    ]
    
    for sent in sentences:
        sent_lower = sent.lower()
        if any(kw in sent_lower for kw in analysis_keywords):
            analysis.append(sent)
            if len(analysis) >= 3:
                break
    
    # 부족하면 중간 부분 문장 사용
    if len(analysis) < 2:
        mid_start = len(sentences) // 3
        analysis.extend(sentences[mid_start:mid_start+3])
    
    return ". ".join(analysis[:3]) + "."


def _extract_book_themes(book: Dict) -> List[str]:
    """책의 주제 - 실제 설명에서 추출"""
    description = book.get("description", "")
    categories = book.get("categories", [])
    
    themes = []
    
    # 카테고리 사용
    themes.extend(categories[:3])
    
    # 🔥 설명에서 주제 키워드 추출
    sentences = description.split(". ")
    for sent in sentences[:5]:
        # 주요 명사구 추출 (간단한 방식)
        words = sent.split()
        for i, word in enumerate(words):
            if len(word) > 4 and word[0].isupper() and word.isalpha():
                themes.append(word)
                break
    
    # 중복 제거
    seen = set()
    unique_themes = []
    for t in themes:
        if t.lower() not in seen:
            seen.add(t.lower())
            unique_themes.append(t)
    
    return unique_themes[:5] if unique_themes else ["다양한 주제를 다룸"]


def _get_target_readers(book: Dict) -> List[str]:
    """대상 독자 - 실제 내용 기반"""
    description = book.get("description", "").lower()
    categories = book.get("categories", [])
    
    readers = []
    
    # 🔥 설명에서 대상 독자 힌트 추출
    if "beginner" in description or "introduction" in description:
        readers.append("이 분야를 처음 접하는 분")
    if "advanced" in description or "professional" in description:
        readers.append("전문적인 지식을 원하는 분")
    if "practical" in description or "guide" in description:
        readers.append("실용적인 정보를 원하는 분")
    if "story" in description or "narrative" in description:
        readers.append("이야기를 즐기는 분")
    
    # 카테고리 기반
    for cat in categories:
        readers.append(f"{cat}에 관심 있는 분")
    
    return readers[:4] if readers else ["이 주제에 관심 있는 모든 분"]


def _generate_reading_reasons(book: Dict) -> List[str]:
    """읽어야 하는 이유 - 실제 데이터 기반"""
    reasons = []
    
    rating = book.get("averageRating", 0)
    ratings_count = book.get("ratingsCount", 0)
    page_count = book.get("pageCount", 0)
    description = book.get("description", "")
    
    # 🔥 실제 데이터 기반
    if rating >= 4.0 and ratings_count > 0:
        reasons.append(f"독자 평점 {rating}/5 ({ratings_count}개 리뷰)")
    
    if page_count:
        if page_count < 200:
            reasons.append(f"간결한 분량 ({page_count}페이지)")
        elif page_count > 400:
            reasons.append(f"깊이 있는 내용 ({page_count}페이지)")
    
    # 설명에서 특징 추출
    if "bestseller" in description.lower():
        reasons.append("베스트셀러")
    if "award" in description.lower():
        reasons.append("수상작")
    if "new" in description.lower() or "latest" in description.lower():
        reasons.append("최신 정보 반영")
    
    return reasons[:4] if reasons else ["새로운 관점과 통찰 제공"]


def _extract_key_data(text: str) -> List[str]:
    """텍스트에서 핵심 수치/데이터 추출"""
    import re
    key_data = []
    
    # 퍼센트
    percents = re.findall(r'(\d+(?:\.\d+)?%[^.]*)', text)
    key_data.extend(percents[:3])
    
    # 금액
    amounts = re.findall(r'(\$[\d,]+(?:\.\d+)?(?:\s*(?:million|billion|trillion))?[^.]*)', text, re.IGNORECASE)
    key_data.extend(amounts[:3])
    
    # 숫자 + 단위
    numbers = re.findall(r'(\d+(?:,\d+)*\s+(?:employees|workers|users|customers|units|people)[^.]*)', text, re.IGNORECASE)
    key_data.extend(numbers[:2])
    
    return key_data[:6]


def _highlight_important_terms(text: str, title: str) -> str:
    """중요 용어 강조 (굵게/밑줄)"""
    # 제목에서 고유명사 추출
    important_terms = []
    for word in title.split():
        clean = ''.join(c for c in word if c.isalnum())
        if len(clean) >= 3 and clean[0].isupper():
            important_terms.append(clean)
    
    # 숫자/퍼센��/금액도 강조
    import re
    
    # 퍼센트 강조
    text = re.sub(r'(\d+(?:\.\d+)?%)', r'**\1**', text)
    
    # 금액 강조
    text = re.sub(r'(\$[\d,]+(?:\.\d+)?(?:\s*(?:million|billion|trillion))?)', r'**\1**', text, flags=re.IGNORECASE)
    
    # 고유명사 강조 (첫 등장만)
    for term in important_terms[:5]:
        # 첫 등장만 강조
        pattern = rf'\b({re.escape(term)})\b'
        text = re.sub(pattern, r'**\1**', text, count=1)
    
    return text


def _generate_implications_from_content(title: str, text: str, topic: str) -> str:
    """실제 내용 기반 시사점 생성 (템플릿 아님)"""
    content = (title + " " + text).lower()
    
    implications = []
    
    # 키워드 기반 시사점
    if "tariff" in content or "trade" in content:
        implications.append("This trade policy shift could affect international commerce and diplomatic relations.")
    
    if "sanction" in content or "iran" in content:
        implications.append("Sanctions-related developments often trigger responses from affected nations and their trading partners.")
    
    if "election" in content or "vote" in content:
        implications.append("Electoral outcomes in this region may influence policy directions for years to come.")
    
    if "military" in content or "defense" in content:
        implications.append("Military and security developments warrant close monitoring by regional stakeholders.")
    
    if "economy" in content or "market" in content:
        implications.append("Economic indicators suggest potential ripple effects across connected markets.")
    
    # 기본값 (내용 기반)
    if not implications:
        # 텍스트에서 마지막 문장 활용
        sentences = [s.strip() for s in text.split(". ") if len(s) > 30]
        if sentences:
            implications.append(f"Analysts are watching how this development unfolds in the coming weeks.")
    
    return " ".join(implications[:2])


def fetch_community_reactions(title: str, topic: str, limit: int = 5) -> List[str]:
    """커뮤니티 반응 크롤링 (Reddit 등)"""
    reactions = []
    
    try:
        # 기존 fetch_reddit_content 활용
        reddit_contents = fetch_reddit_content(title, limit=limit)
        if reddit_contents:
            reactions.extend(reddit_contents)
    except:
        pass
    
    return reactions[:limit]
    

def _clean_existing_headers(text: str) -> str:
    """기존 마크다운 헤더 제거 (중복 방지)"""
    if not text:
        return ""
    
    lines = text.split("\n")
    clean_lines = []
    
    skip_patterns = [
        "# 🚀", "## 📌", "## 📰", "## 📋", "## 🔍", 
        "**Community Interest:**", "*Source: Product Hunt",
        "# Key Facts", "# Full Details", "# Full Report",
    ]
    
    for line in lines:
        stripped = line.strip()
        
        # 스킵할 패턴이면 제외
        if any(stripped.startswith(p) for p in skip_patterns):
            continue
        
        # 빈 헤더 제거 (# 만 있는 경우)
        if stripped == "#" or stripped == "##" or stripped == "###":
            continue
        
        clean_lines.append(line)
    
    return "\n".join(clean_lines).strip()


def _extract_proper_nouns(text: str) -> List[str]:
    """텍스트에서 고유명사 추출 (대문자 시작)"""
    words = text.split()
    proper_nouns = []
    
    for word in words:
        clean = ''.join(c for c in word if c.isalnum())
        # 대문자로 시작하고 3글자 이상
        if len(clean) >= 3 and clean[0].isupper() and clean[1:].islower():
            proper_nouns.append(clean)
    
    # 중복 제거
    seen = set()
    unique = []
    for noun in proper_nouns:
        if noun.lower() not in seen:
            seen.add(noun.lower())
            unique.append(noun)
    
    return unique


def _explain_relevance(main_title: str, related_title: str, keywords: List[str]) -> str:
    """관련 기사가 왜 포함됐는지 설명 생성"""
    main_lower = main_title.lower()
    related_lower = related_title.lower()
    
    # 공통 키워드 찾기
    common = []
    for kw in keywords:
        if kw in main_lower and kw in related_lower:
            common.append(kw)
    
    if common:
        return f"Both articles discuss: {', '.join(common[:3])}"
    
    # 기본 설명
    return "Related to the main topic"


def _remove_duplicate_sentences(text: str) -> str:
    """중복 문장/단락 제거"""
    if not text:
        return text
    
    lines = text.split("\n")
    seen_content = set()
    unique_lines = []
    
    for line in lines:
        stripped = line.strip()
        
        # 빈 줄, 마크다운 헤더, 구분선은 유지
        if not stripped or stripped.startswith("#") or stripped.startswith("---") or stripped.startswith("*"):
            unique_lines.append(line)
            continue
        
        # 정규화 (공백, 특수문자 제거)
        normalized = ''.join(c.lower() for c in stripped if c.isalnum() or c.isspace())
        normalized = ' '.join(normalized.split())
        
        # 짧은 줄은 중복 체크 안함
        if len(normalized) < 40:
            unique_lines.append(line)
            continue
        
        # 앞 80자로 중복 체크
        key = normalized[:80]
        
        if key in seen_content:
            logger.debug(f"Removed duplicate: {stripped[:50]}...")
            continue
        
        seen_content.add(key)
        unique_lines.append(line)
    
    return "\n".join(unique_lines)

def get_crawl_stats() -> dict:
    return _crawl_stats.copy()

def update_crawl_stats(source: str, requested: int, received: int, used: int, articles: list = None):
    """크롤 통계 업데이트"""
    global _crawl_stats
    _crawl_stats["source"] = source
    _crawl_stats["requested"] = requested
    _crawl_stats["received"] = received
    _crawl_stats["count"] = used
    
    if articles:
        images = sum(len(a.get("images", [])) + (1 if a.get("og_image") else 0) for a in articles)
        _crawl_stats["images"] = images
    
    logger.info(f"📊 Crawl Stats: source={source}, requested={requested}, received={received}, used={used}")


# ===== 레전드 감독 리스트 (전체) =====
LEGEND_DIRECTORS = [
    "christopher nolan", "quentin tarantino", "martin scorsese", 
    "steven spielberg", "david fincher", "denis villeneuve",
    "ridley scott", "james cameron", "peter jackson", "tim burton",
    "coen brothers", "wes anderson", "guillermo del toro",
    "stanley kubrick", "alfred hitchcock", "akira kurosawa",
    "hayao miyazaki", "bong joon-ho", "park chan-wook",
    "wong kar-wai", "ang lee", "zhang yimou", "clint eastwood",
    "francis ford coppola", "woody allen", "paul thomas anderson",
    "darren aronofsky", "terrence malick", "david lynch",
    "spike lee", "michael mann", "tony scott", "sam mendes",
    "alfonso cuaron", "alejandro inarritu", "george miller",
    # 추가 감독들
    "roman polanski", "sergio leone", "john ford", "orson welles",
    "billy wilder", "john huston", "william wyler", "howard hawks",
    "fritz lang", "f.w. murnau", "ingmar bergman", "andrei tarkovsky",
    "federico fellini", "michelangelo antonioni", "luchino visconti",
    "jean-luc godard", "francois truffaut", "louis malle", "jean renoir",
    "werner herzog", "rainer werner fassbinder", "wim wenders",
    "pedro almodovar", "luis bunuel", "carlos saura",
    "satyajit ray", "mira nair", "deepa mehta",
    "zhang yimou", "chen kaige", "jia zhangke", "edward yang", "hou hsiao-hsien",
    "kim ki-duk", "lee chang-dong", "hong sang-soo",
    "takeshi kitano", "hirokazu kore-eda", "takashi miike", "satoshi kon",
    "john cassavetes", "robert altman", "hal ashby", "sydney pollack",
    "william friedkin", "brian de palma", "john carpenter", "george romero",
    "david cronenberg", "oliver stone", "ron howard", "barry levinson",
    "cameron crowe", "kevin smith", "richard linklater", "gus van sant",
    "todd haynes", "sofia coppola", "spike jonze", "charlie kaufman",
    "ava duvernay", "barry jenkins", "jordan peele", "ryan coogler",
    "taika waititi", "edgar wright", "matthew vaughn", "guy ritchie",
]

# ===== 클래식 영화 리스트 (전체) =====
CLASSIC_MOVIES = [
    "godfather", "shawshank", "pulp fiction", "fight club",
    "inception", "interstellar", "dark knight", "matrix",
    "forrest gump", "schindler", "goodfellas", "psycho",
    "citizen kane", "casablanca", "gone with the wind",
    "2001 space odyssey", "clockwork orange", "shining",
    "blade runner", "alien", "terminator", "back to the future",
    "star wars", "lord of the rings", "jurassic park",
    "titanic", "avatar", "gladiator", "braveheart",
    "parasite", "oldboy", "spirited away", "princess mononoke",
    # 추가 클래식 영화들
    "vertigo", "rear window", "north by northwest", "the birds",
    "taxi driver", "raging bull", "mean streets", "the departed",
    "apocalypse now", "the conversation", "patton",
    "chinatown", "rosemary's baby", "the pianist",
    "the good the bad and the ugly", "once upon a time in the west",
    "singin in the rain", "sunset boulevard", "some like it hot",
    "the apartment", "double indemnity",
    "the wizard of oz", "e.t.", "close encounters", "jaws",
    "raiders of the lost ark", "saving private ryan",
    "kill bill", "django unchained", "inglourious basterds", "reservoir dogs",
    "the silence of the lambs", "se7en", "zodiac", "gone girl",
    "no country for old men", "fargo", "the big lebowski", "true grit",
    "grand budapest hotel", "moonrise kingdom", "rushmore",
    "pan's labyrinth", "shape of water", "hellboy",
    "leon the professional", "la femme nikita", "the fifth element",
    "amelie", "city of lost children", "delicatessen",
    "metropolis", "m", "nosferatu",
    "the seventh seal", "wild strawberries", "persona",
    "8 1/2", "la dolce vita", "amarcord",
    "seven samurai", "rashomon", "ikiru", "yojimbo", "ran",
    "stalker", "solaris", "mirror",
    "breathless", "contempt", "pierrot le fou",
    "400 blows", "jules and jim", "day for night",
    "my neighbor totoro", "howl's moving castle", "nausicaa",
    "akira", "ghost in the shell", "perfect blue",
    "the lives of others", "run lola run", "wings of desire",
    "cinema paradiso", "life is beautiful", "the bicycle thief",
    "city of god", "central station",
    "crouching tiger", "hero", "house of flying daggers", "in the mood for love",
    "memories of murder", "mother", "the host",
    "battle royale", "ring", "audition",
    "train to busan", "the wailing", "i saw the devil",
    "a separation", "the salesman",
    "pather panchali", "the apu trilogy",
    "amelie", "the intouchables", "portrait of a lady on fire",
    "la la land", "whiplash", "moonlight", "get out",
    "everything everywhere all at once", "the shape of water",
]

# ===== 클래식/레전드 아티스트 리스트 (전체) =====
LEGEND_ARTISTS = [
    "beatles", "queen", "pink floyd", "led zeppelin", "miles davis",
    "john coltrane", "bob dylan", "david bowie", "michael jackson",
    "prince", "stevie wonder", "aretha franklin", "marvin gaye",
    "elvis", "rolling stones", "nirvana", "radiohead", "u2",
    "coldplay", "oasis", "eric clapton", "jimi hendrix", "the doors",
    "frank sinatra", "louis armstrong", "ella fitzgerald", "billie holiday",
    "nina simone", "ray charles", "james brown", "whitney houston",
    "mariah carey", "celine dion", "elton john", "billy joel",
    "fleetwood mac", "eagles", "beach boys", "simon & garfunkel",
    # 추가 레전드 아티스트들
    "the who", "deep purple", "black sabbath", "ac/dc", "aerosmith",
    "van halen", "guns n roses", "metallica", "iron maiden", "judas priest",
    "rush", "yes", "genesis", "king crimson", "emerson lake palmer",
    "the police", "sting", "dire straits", "phil collins",
    "bon jovi", "def leppard", "journey", "foreigner", "boston",
    "rem", "pearl jam", "soundgarden", "alice in chains", "smashing pumpkins",
    "red hot chili peppers", "foo fighters", "green day", "blink-182",
    "the cure", "depeche mode", "new order", "joy division", "the smiths",
    "talking heads", "blondie", "ramones", "the clash", "sex pistols",
    "madonna", "janet jackson", "tina turner", "diana ross", "cher",
    "barbra streisand", "bette midler", "carole king", "joni mitchell",
    "dolly parton", "emmylou harris", "linda ronstadt",
    "johnny cash", "willie nelson", "waylon jennings", "merle haggard",
    "garth brooks", "george strait", "alan jackson",
    "duke ellington", "count basie", "charlie parker", "dizzy gillespie",
    "thelonious monk", "charles mingus", "ornette coleman", "sonny rollins",
    "herbie hancock", "wayne shorter", "chick corea", "pat metheny",
    "bob marley", "peter tosh", "jimmy cliff",
    "fela kuti", "miriam makeba", "youssou n'dour",
    "buena vista social club", "carlos santana", "caetano veloso", "gilberto gil",
    "abba", "bee gees", "donna summer", "earth wind fire", "kool and the gang",
    "james taylor", "cat stevens", "neil young", "van morrison", "tom petty",
    "bruce springsteen", "john mellencamp", "bob seger", "jackson browne",
    "paul mccartney", "john lennon", "george harrison", "ringo starr",
    "mick jagger", "keith richards", "roger waters", "david gilmour",
    "robert plant", "jimmy page", "john bonham", "john paul jones",
    "freddie mercury", "brian may", "roger taylor", "john deacon",
    "kurt cobain", "eddie vedder", "chris cornell", "layne staley",
    "thom yorke", "bono", "chris martin", "liam gallagher", "noel gallagher",
    "amy winehouse", "adele", "beyonce", "rihanna", "lady gaga",
    "taylor swift", "ed sheeran", "bruno mars", "the weeknd", "drake",
    "kanye west", "jay-z", "eminem", "kendrick lamar", "j. cole",
    "nas", "tupac", "biggie", "notorious b.i.g.", "dr. dre", "snoop dogg",
    "outkast", "lauryn hill", "missy elliott", "queen latifah",
    "daft punk", "kraftwerk", "aphex twin", "boards of canada", "massive attack",
    "portishead", "tricky", "bjork", "sigur ros", "arcade fire",
    "bts", "blackpink", "twice", "exo", "bigbang", "2ne1", "girls generation",
    "babymetal", "x japan", "one ok rock", "l'arc-en-ciel",
]

# ===== 감독 상세 정보 =====
DIRECTOR_INFO = {
    "christopher nolan": "시간과 현실의 마술사. 'Inception', 'Interstellar', 'Tenet' 등 지적 블록버스터의 대명사. IMAX와 실제 촬영에 대한 집착으로 유명.",
    "quentin tarantino": "대사와 폭력의 미학. 비선형 서사, 팝 컬처 레퍼런스, 그리고 잊을 수 없는 사운드트랙. 영화광을 위한 영화를 만든다.",
    "martin scorsese": "미국 영화의 거장. 'Taxi Driver', 'Goodfellas', 'The Departed' 등 범죄 드라마의 교과서를 썼다.",
    "steven spielberg": "블록버스터의 아버지. 'Jaws', 'E.T.', 'Jurassic Park', 'Schindler's List' - 장르를 가리지 않는 천재.",
    "david fincher": "어둠 속의 완벽주의자. 'Se7en', 'Fight Club', 'Zodiac' - 불안한 분위기와 치밀한 연출의 대가.",
    "denis villeneuve": "현대 SF의 새 지평. 'Arrival', 'Blade Runner 2049', 'Dune' - 거대한 스케일과 깊은 사유.",
    "stanley kubrick": "완벽주의의 대명사. '2001: A Space Odyssey', 'A Clockwork Orange', 'The Shining' - 모든 장르에서 걸작을 남긴 전설.",
    "alfred hitchcock": "서스펜스의 거장. 'Psycho', 'Vertigo', 'Rear Window' - 스릴러 장르를 정의한 감독.",
    "akira kurosawa": "일본 영화의 황제. '7인의 사무라이', '라쇼몽' - 서양 영화에도 지대한 영향을 끼친 거장.",
    "hayao miyazaki": "애니메이션의 신. '센과 치히로', '이웃집 토토로' - 상상력과 따뜻함이 공존하는 세계.",
    "bong joon-ho": "'기생충'으로 오스카 역사를 쓴 감독. 장르를 넘나드는 사회 비판과 블랙 코미디의 대가.",
    "park chan-wook": "'올드보이'의 감독. 복수 3부작으로 한국 영화의 위상을 높였다. 미학적 폭력의 거장.",
    "wong kar-wai": "'화양연화', '중경삼림'. 홍콩 느와르와 로맨스의 시적 표현. 독특한 색감과 슬로모션.",
    "ridley scott": "'Blade Runner', 'Gladiator', 'Alien'. SF와 역사극 모두에서 비주얼의 극한을 보여준다.",
    "james cameron": "'Titanic', 'Avatar', 'Terminator'. 기술 혁신과 흥행의 왕. 박스오피스 역사를 다시 쓴 감독.",
    "francis ford coppola": "'대부' 3부작. 미국 영화 역사상 가장 위대한 시리즈를 만든 거장.",
    "wes anderson": "'Grand Budapest Hotel', 'Moonrise Kingdom'. 대칭 구도와 파스텔 색감. 독보적인 비주얼 스타일.",
    "guillermo del toro": "'Pan's Labyrinth', 'The Shape of Water'. 다크 판타지와 괴물에 대한 사랑. 오스카 감독상 수상.",
    "coen brothers": "'Fargo', 'No Country for Old Men', 'The Big Lebowski'. 형제 감독의 완벽한 콤비. 블랙코미디와 범죄물의 정수.",
    "tim burton": "'Edward Scissorhands', 'Beetlejuice', 'Batman'. 고딕 판타지와 기괴함의 미학.",
    "ang lee": "'Crouching Tiger', 'Brokeback Mountain', 'Life of Pi'. 동서양을 넘나드는 서사의 마술사.",
    "david lynch": "'Mulholland Drive', 'Blue Velvet', 'Twin Peaks'. 초현실주의와 악몽의 세계.",
    "spike lee": "'Do the Right Thing', 'Malcolm X', 'BlacKkKlansman'. 인종 문제와 사회 비판의 목소리.",
    "alfonso cuaron": "'Gravity', 'Roma', 'Children of Men'. 롱테이크의 마술사. 기술과 감성의 완벽한 조화.",
    "alejandro inarritu": "'Birdman', 'The Revenant', 'Babel'. 고통과 구원의 서사. 연속 오스카 수상.",
}

# ===== 아티스트 상세 정보 =====
ARTIST_INFO = {
    "miles davis": "재즈의 전설. 'Kind of Blue'는 역사상 가장 많이 팔린 재즈 앨범. 모달 재즈를 개척하고, 쿨 재즈, 퓨전까지 장르를 넘나든 혁신가.",
    "the beatles": "록 역사를 바꾼 밴드. 스튜디오 기법의 혁신, 팝음악의 예술화. 'Sgt. Pepper's'는 컨셉 앨범의 시작.",
    "queen": "프레디 머큐리의 압도적 보컬과 브라이언 메이의 기타. 'Bohemian Rhapsody'는 록 오페라의 정점.",
    "pink floyd": "프로그레시브 록의 대명사. 'The Dark Side of the Moon'은 차트에 937주 머문 전설. 앨범아트도 아이콘.",
    "led zeppelin": "하드록의 선구자. 지미 페이지의 리프는 교과서. 'Stairway to Heaven'은 록 역사 최고의 곡 중 하나.",
    "david bowie": "끊임없는 변신의 아이콘. 글램록부터 일렉트로닉까지. 음악과 비주얼 모두 혁명적.",
    "michael jackson": "팝의 황제. 'Thriller'는 역사상 가장 많이 팔린 앨범. 뮤직비디오를 예술의 경지로.",
    "nirvana": "그런지의 탄생. 'Smells Like Teen Spirit'은 90년대 록의 상징. 커트 코베인의 영향력은 여전히.",
    "radiohead": "'OK Computer'로 록의 미래를 제시. 끊임없는 실험과 진화. 'Kid A'는 일렉트로니카와 록의 융합.",
    "bob dylan": "노래하는 시인. 노벨문학상 수상. 포크와 록의 경계를 허물다.",
    "prince": "미니애폴리스의 천재. 모든 악기를 연주하고 모든 장르를 넘나든 괴물.",
    "stevie wonder": "맹인 천재 뮤지션. 70년대 소울과 펑크의 정점. 'Songs in the Key of Life'는 걸작.",
    "aretha franklin": "소울의 여왕. 'Respect'는 여성 권리의 anthem. 가스펠에서 팝까지.",
    "elvis": "로큰롤의 왕. 흑인 음악을 백인 대중에게. 문화 혁명의 상징.",
    "rolling stones": "50년 넘게 현역. 블루스 기반의 록. 믹 재거의 카리스마.",
    "jimi hendrix": "일렉트릭 기타의 신. 3년의 짧은 커리어로 영원한 레전드.",
    "frank sinatra": "크루너의 대명사. 재즈와 팝의 가교. '마이 웨이'는 불멸의 명곡.",
    "bob marley": "레게의 전설. 음악으로 세상을 바꾸려 한 혁명가. 'One Love'의 메시지.",
    "amy winehouse": "요절한 천재. 'Back to Black'은 21세기 소울의 걸작. 27세에 세상을 떠나다.",
    "adele": "목소리만으로 세계를 정복. '21', '25', '30' 모두 천만장 이상 판매.",
    "beyonce": "현대 팝의 여왕. 완벽한 퍼포먼스와 사회적 메시지의 결합.",
    "kanye west": "논란과 천재성. 힙합의 경계를 확장. 패션과 음악의 크로스오버.",
    "kendrick lamar": "퓰리처상 수상 래퍼. 'DAMN.', 'To Pimp a Butterfly'로 힙합의 예술성을 증명.",
    "daft punk": "프렌치 하우스의 전설. 'Random Access Memories'로 그래미 석권. 로봇 헬멧의 신비.",
    "bts": "K-Pop의 세계화. 빌보드 정복. 팬덤 문화의 새로운 패러다임.",
}


# ===== RSS 피드 설정 - 피드 수 확대 =====
RSS_FEEDS = {
    "k-beauty": [
        "https://www.allure.com/feed/rss",
        "https://www.byrdie.com/rss",
        "https://www.refinery29.com/en-us/beauty/rss.xml",
        "https://www.glamour.com/feed/rss",
        "https://www.cosmopolitan.com/beauty/rss",
        "https://www.instyle.com/feeds/all/ins.rss",
        "https://www.marieclaire.com/rss/all.xml/",
    ],
    "fashion": [
        "https://www.vogue.com/feed/rss",
        "https://www.harpersbazaar.com/rss/all.xml/",
        "https://www.elle.com/rss/all.xml/",
        "https://www.gq.com/feed/rss",
        "https://fashionista.com/.rss/full/",
        "https://www.whowhatwear.com/rss",
        "https://www.instyle.com/feeds/all/ins.rss",
    ],
    "photo": [
    "https://petapixel.com/feed/",
    "https://www.dpreview.com/feeds/news.xml",
    "https://fstoppers.com/rss.xml",
    "https://www.diyphotography.net/feed/",
    "https://www.imaging-resource.com/feed",
    ],
    "book": [
        "https://www.theguardian.com/books/rss",
        "https://lithub.com/feed/",
        "https://bookriot.com/feed/",
        "https://www.publishersweekly.com/rss/",
        "https://electricliterature.com/feed/",
    ],
    "blockchain": [
        "https://cointelegraph.com/rss",
        "https://www.coindesk.com/arc/outboundfeeds/rss/",
        "https://decrypt.co/feed",
        "https://bitcoinmagazine.com/.rss/full/",
        "https://www.theblock.co/rss.xml",
    ],
    "economy": [
        "https://feeds.bloomberg.com/markets/news.rss",
        "https://www.economist.com/finance-and-economics/rss.xml",
        "https://feeds.reuters.com/reuters/businessNews",
        "https://www.ft.com/rss/home",
        "https://www.marketwatch.com/rss/topstories",
        "https://feeds.reuters.com/reuters/topNews",
    ],
    "it-tech": [
        "https://www.theverge.com/rss/index.xml",
        "https://techcrunch.com/feed/",
        "https://www.wired.com/feed/rss",
        "https://feeds.arstechnica.com/arstechnica/technology-lab",
        "https://www.engadget.com/rss.xml",
        "https://thenextweb.com/feed/",
    ],
    "coffee": [
        "https://www.perfectdailygrind.com/feed/",
        "https://sprudge.com/feed",
        "https://dailycoffeenews.com/feed/",
        "https://www.barista-mag.com/feed/",
    ],
    "travel": [
        "https://www.cntraveler.com/feed/rss",
        "https://www.travelandleisure.com/feeds/all",
        "https://www.lonelyplanet.com/news/feed/",
        "https://www.afar.com/rss",
    ],
    "health": [
        "https://www.healthline.com/rss/health-news",
        "https://www.webmd.com/rss/all-headlines.xml",
        "https://www.medicalnewstoday.com/newsfeeds/rss/all",
        "https://www.health.harvard.edu/feed",
    ],
    "fitness": [
        "https://www.menshealth.com/rss/all.xml/",
        "https://www.womenshealthmag.com/rss/all.xml/",
        "https://breakingmuscle.com/feed/",
        "https://www.shape.com/feed",
    ],
    "parenting": [
        "https://www.parents.com/feed/",
        "https://www.fatherly.com/rss",
        "https://www.todaysparent.com/feed/",
        "https://www.mother.ly/rss",
    ],
    "pets": [
        "https://www.akc.org/feed/",
        "https://www.petmd.com/rss/all",
        "https://cattime.com/feed",
        "https://www.rover.com/blog/feed/",
    ],
    "food": [
        "https://www.bonappetit.com/feed/rss",
        "https://www.seriouseats.com/rss",
        "https://www.epicurious.com/feed/rss",
        "https://www.foodnetwork.com/fn-dish/rss",
        "https://smittenkitchen.com/feed/",
    ],
    "interior": [
        "https://www.dezeen.com/interiors/feed/",
        "https://www.architecturaldigest.com/feed/rss",
        "https://www.dwell.com/feed",
        "https://www.houzz.com/rss/articles",
        "https://www.apartmenttherapy.com/main.rss",
    ],
    
    "automotive": [
        "https://www.autoblog.com/rss.xml",
        "https://www.caranddriver.com/rss/all.xml",
        "https://www.motortrend.com/feed/",
        "https://www.topgear.com/rss.xml",
        "https://electrek.co/feed/",  # 전기차
        "https://insideevs.com/rss/articles/",
    ],
    "gaming": [
        "https://www.ign.com/rss/articles",
        "https://www.gamespot.com/feeds/mashup/",
        "https://kotaku.com/rss",
        "https://www.polygon.com/rss/index.xml",
        "https://www.pcgamer.com/rss/",
    ],
    "world-news": [
        "https://feeds.reuters.com/Reuters/worldNews",
        "https://feeds.bbci.co.uk/news/world/rss.xml",
        "https://rss.nytimes.com/services/xml/rss/nyt/World.xml",
        "https://www.aljazeera.com/xml/rss/all.xml",
        "https://www.theguardian.com/world/rss",
        "https://www.france24.com/en/rss",
    ],
    "international-affairs": [
        "https://feeds.reuters.com/Reuters/worldNews",
        "https://feeds.bbci.co.uk/news/world/rss.xml",
        "https://foreignpolicy.com/feed/",
        "https://www.cfr.org/rss.xml",
    ],
    "music": [
        "https://pitchfork.com/rss/news/",
        "https://www.rollingstone.com/music/feed/",
        "https://www.nme.com/music/feed",
        "https://consequence.net/feed/",
    ],
    "movie": [
        "https://www.hollywoodreporter.com/feed/",
        "https://variety.com/feed/",
        "https://deadline.com/feed/",
        "https://www.indiewire.com/feed/",
    ],
}

# ===== 주제 관련 키워드 =====
TOPIC_KEYWORDS = {
    "it-tech": [
        "apple", "iphone", "ipad", "mac", "google", "android", "microsoft", "windows",
        "ai", "artificial intelligence", "machine learning", "chatgpt", "gpt", "openai",
        "tech", "software", "app", "startup", "gadget", "device", "smartphone",
        "cloud", "saas", "api", "developer", "programming", "code", "silicon valley",
        "meta", "facebook", "instagram", "whatsapp", "zuckerberg",  # 메타 관련 추가
        "amazon", "aws", "tesla", "elon musk", "spacex",
    ],
    "movie": [
        "movie", "film", "cinema", "director", "actor", "actress", "hollywood",
        "netflix", "disney", "warner", "paramount", "box office", "premiere",
        "oscar", "academy", "cannes", "sundance", "streaming",
    ],
    "music": [
        "music", "song", "album", "artist", "singer", "band", "concert",
        "spotify", "grammy", "billboard", "tour", "release", "single",
    ],
    "economy": [
        "stock", "market", "economy", "finance", "investment", "bank",
        "inflation", "fed", "interest rate", "gdp", "recession", "trading",
        "cryptocurrency", "bitcoin", "earnings", "ipo", "central bank",
    ],
    "book": [
        "book", "author", "novel", "bestseller", "publishing", "literary",
        "fiction", "nonfiction", "reading", "library",
    ],
    "blockchain": ["bitcoin", "ethereum", "crypto", "blockchain", "nft", "defi", "web3", "token", 
                   "mining", "wallet", "exchange", "binance", "coinbase"],
    "k-beauty": ["skincare", "beauty", "cosmetic", "makeup", "serum", "moisturizer", "korean", 
                 "k-beauty", "mask", "cream", "lotion"],
    "fashion": ["fashion", "clothing", "style", "outfit", "designer", "brand", "wear", "trend"],
    "health": ["health", "medical", "wellness", "fitness", "diet", "nutrition", "exercise", "mental"],
    "travel": ["travel", "trip", "destination", "hotel", "flight", "vacation", "tourism", "adventure"],
    "food": ["food", "recipe", "cooking", "restaurant", "chef", "cuisine", "meal", "dish"],
    "gaming": ["game", "gaming", "playstation", "xbox", "nintendo", "esports", "steam", "pc game"],
}


# ===== 공통 제외 키워드만 유지 (이건 필수) =====
GLOBAL_EXCLUDE_KEYWORDS = [
    # 범죄/스캔들
    "epstein", "scandal", "arrest", "murder", "assault", "rape", "abuse",
    "lawsuit", "accused", "convicted", "prison", "crime", "criminal",
    # 정치 논쟁
    "trump impeach", "biden scandal", "election fraud",
    # 클릭베이트/저품질
    "you won't believe", "shocking", "click here", "subscribe now",
    # 스팸성
    "casino", "gambling", "lottery", "forex trading", "crypto scam",
]

def get_rss_feeds_for_topic(topic: str) -> List[str]:
    """주제에 맞는 RSS 피드를 동적으로 가져오기 - 하드코딩 없음"""
    feeds = []
    topic_lower = topic.lower().replace("-", " ").replace("_", " ")
    
    # 🔥 방법 1: Google News RSS (가장 확실)
    try:
        from urllib.parse import quote_plus
        google_news_url = f"https://news.google.com/rss/search?q={quote_plus(topic_lower)}&hl=en-US&gl=US&ceid=US:en"
        feeds.append(google_news_url)
    except:
        pass
    
    # 🔥 방법 2: Feedly 검색 API로 관련 피드 찾기
    try:
        url = f"https://cloud.feedly.com/v3/search/feeds?query={quote_plus(topic_lower)}&count=10"
        resp = requests.get(url, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            for result in data.get("results", [])[:10]:
                feed_url = result.get("feedId", "").replace("feed/", "")
                if feed_url and feed_url.startswith("http"):
                    feeds.append(feed_url)
    except Exception as e:
        logger.debug(f"Feedly search failed: {e}")
    
    # 🔥 방법 3: RSS.app 검색
    try:
        url = f"https://rss.app/feeds/search?q={quote_plus(topic_lower)}"
        # 이건 API가 아니라서 실패할 수 있음
    except:
        pass
    
    # 🔥 방법 4: Bing News RSS
    try:
        bing_news_url = f"https://www.bing.com/news/search?q={quote_plus(topic_lower)}&format=rss"
        feeds.append(bing_news_url)
    except:
        pass
    
    # 중복 제거
    unique_feeds = list(dict.fromkeys(feeds))
    
    logger.info(f"[{topic}] Found {len(unique_feeds)} RSS feeds dynamically")
    return unique_feeds[:10]


def extract_keywords_from_text(text: str, top_n: int = 20) -> List[str]:
    """텍스트에서 키워드 자동 추출 (TF 기반)"""
    if not text:
        return []
    
    # 소문자 변환 + 특수문자 제거
    text_clean = re.sub(r'[^a-zA-Z\s]', ' ', text.lower())
    words = text_clean.split()
    
    # 불용어 제거
    STOPWORDS = {
        'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for',
        'of', 'with', 'by', 'from', 'as', 'is', 'was', 'are', 'were', 'been',
        'be', 'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could',
        'should', 'may', 'might', 'can', 'this', 'that', 'these', 'those',
        'it', 'its', 'they', 'them', 'their', 'we', 'our', 'you', 'your',
        'he', 'she', 'his', 'her', 'i', 'me', 'my', 'what', 'which', 'who',
        'how', 'when', 'where', 'why', 'all', 'each', 'every', 'both', 'few',
        'more', 'most', 'other', 'some', 'such', 'no', 'not', 'only', 'same',
        'so', 'than', 'too', 'very', 'just', 'also', 'now', 'new', 'first',
        'last', 'long', 'great', 'little', 'own', 'still', 'back', 'even',
        'well', 'way', 'after', 'before', 'over', 'under', 'again', 'further',
        'then', 'once', 'here', 'there', 'about', 'into', 'through', 'during',
        'out', 'up', 'down', 'off', 'between', 'under', 'above', 'below',
        'any', 'being', 'get', 'got', 'one', 'two', 'three', 'like', 'many',
        'said', 'says', 'say', 'year', 'years', 'day', 'days', 'time', 'week',
    }
    
    # 3글자 이상, 불용어 아닌 것만
    meaningful = [w for w in words if len(w) >= 3 and w not in STOPWORDS]
    
    # 빈도 계산
    freq = Counter(meaningful)
    
    # 상위 N개 반환
    return [word for word, _ in freq.most_common(top_n)]


def build_topic_keywords_from_crawl(articles: List[Dict], topic: str) -> List[str]:
    """크롤링된 기사들에서 토픽 키워드 자동 생성"""
    all_text = ""
    
    for art in articles:
        title = art.get("title", "")
        text = art.get("text", "") or art.get("description", "")
        all_text += f" {title} {text}"
    
    # 텍스트에서 키워드 추출
    keywords = extract_keywords_from_text(all_text, top_n=30)
    
    # 토픽명도 키워드에 추가
    topic_words = topic.lower().replace("-", " ").split()
    keywords = topic_words + keywords
    
    # 중복 제거
    seen = set()
    unique = []
    for kw in keywords:
        if kw not in seen:
            seen.add(kw)
            unique.append(kw)
    
    logger.info(f"Built {len(unique)} keywords from crawl for '{topic}': {unique[:10]}...")
    return unique


def is_relevant_to_topic(article: dict, topic: str) -> bool:
    """기사가 주제와 관련 있는지 확인 - 강화 버전"""
    title = article.get("title", "").lower()
    text = (article.get("text", "") or article.get("description", "")).lower()
    content = title + " " + text
    
    topic_lower = topic.lower()
    
    # 🔥 주제별 필수 키워드 (하나 이상 포함해야 함)
    topic_keywords = {
        "it-tech": [
            "tech", "technology", "software", "hardware", "computer", "laptop", 
            "smartphone", "iphone", "android", "app", "device", "gadget",
            "ai", "artificial intelligence", "machine learning", "robot",
            "startup", "silicon valley", "microsoft", "google", "apple", "meta",
            "amazon", "nvidia", "intel", "amd", "chip", "processor", "gpu",
            "cloud", "server", "data", "cyber", "security", "hack",
            "internet", "web", "browser", "programming", "code", "developer"
        ],
        "economy": [
            "economy", "economic", "stock", "market", "invest", "finance",
            "bank", "fed", "interest rate", "inflation", "gdp", "trade",
            "dollar", "currency", "bond", "treasury", "earnings", "profit",
            "revenue", "business", "company", "ceo", "corporate", "merger"
        ],
        "blockchain": [
            "bitcoin", "ethereum", "crypto", "blockchain", "nft", "defi",
            "token", "coin", "mining", "wallet", "exchange", "web3",
            "decentralized", "smart contract", "binance", "coinbase"
        ],
        "music": [
            "music", "song", "album", "artist", "singer", "band", "concert",
            "tour", "grammy", "spotify", "vinyl", "record", "lyrics"
        ],
        "movie": [
            "movie", "film", "cinema", "actor", "actress", "director",
            "oscar", "box office", "premiere", "trailer", "sequel"
        ],
        "book": [
            "book", "author", "novel", "publish", "bestseller", "reading",
            "writer", "literary", "fiction", "nonfiction"
        ],
        "fashion": [
            "fashion", "style", "clothing", "wear", "designer", "brand",
            "runway", "collection", "outfit", "dress", "trend"
        ],
        "gaming": [
            "game", "gaming", "playstation", "xbox", "nintendo", "steam",
            "esports", "console", "pc gaming", "gamer"
        ],
    }
    
    # 🔥 주제별 제외 키워드 (포함하면 제외)
    topic_exclude = {
        "it-tech": [
            "music streaming", "lyrics", "song", "album release", "concert",
            "movie premiere", "film review", "fashion week", "runway"
        ],
        "economy": [
            "music", "movie", "game", "fashion", "sports"
        ],
    }
    
    # 주제 키워드 확인
    keywords = topic_keywords.get(topic_lower, [])
    if keywords:
        has_keyword = any(kw in content for kw in keywords)
        if not has_keyword:
            return False
    
    # 제외 키워드 확인
    excludes = topic_exclude.get(topic_lower, [])
    if excludes:
        has_exclude = any(ex in content for ex in excludes)
        if has_exclude:
            # 🔥 예외: 제목에 주제 키워드가 강하게 있으면 허용
            title_has_topic = any(kw in title for kw in keywords[:10])
            if not title_has_topic:
                return False
    
    return True


def filter_articles_by_topic(articles: List[Dict], topic: str) -> List[Dict]:
    """주제와 관련 있는 기사만 필터링"""
    filtered = []
    
    for art in articles:
        if is_relevant_to_topic(art, topic):
            filtered.append(art)
        else:
            logger.debug(f"Filtered out: {art.get('title', '')[:50]}...")
    
    logger.info(f"Topic filter: {len(articles)} → {len(filtered)} articles for '{topic}'")
    return filtered
    

def is_relevant_to_main_article(main_title: str, related_article: dict) -> bool:
    """관련 기사가 메인 기사와 실제로 관련 있는지 확인"""
    
    # 메인 기사에서 고유명사 추출
    main_nouns = []
    for word in main_title.split():
        clean = ''.join(c for c in word if c.isalnum())
        if len(clean) >= 3:
            main_nouns.append(clean.lower())
    
    # 관련 기사 내용
    related_title = related_article.get("title", "").lower()
    related_text = (related_article.get("text", "") or related_article.get("description", "")).lower()
    related_content = f"{related_title} {related_text}"
    
    # 🔥 메인 기사의 핵심 단어가 최소 2개 포함되어야 함
    match_count = sum(1 for noun in main_nouns if noun in related_content)
    
    if match_count >= 2:
        return True
    
    # 🔥 완전히 다른 주제면 제외
    unrelated_topics = [
        ("japan", ["super bowl", "olympics", "winter games", "nfl", "football"]),
        ("iran", ["olympics", "sports", "super bowl", "entertainment"]),
        ("trump", ["olympics", "winter games", "sports score"]),
        ("election", ["sports", "entertainment", "recipe", "cooking"]),
    ]
    
    main_lower = main_title.lower()
    for main_topic, excludes in unrelated_topics:
        if main_topic in main_lower:
            for exclude in excludes:
                if exclude in related_content:
                    return False
    
    return match_count >= 1


def filter_relevant_articles(articles: List[Dict], topic: str, reference_articles: List[Dict] = None) -> List[Dict]:
    """주제와 관련된 기사만 필터링 - 크롤링 기반"""
    
    # 참조 기사에서 키워드 추출 (있으면)
    reference_keywords = []
    if reference_articles:
        reference_keywords = build_topic_keywords_from_crawl(reference_articles, topic)
    else:
        # 필터링 대상 자체에서 키워드 추출 (첫 5개 기사 기준)
        reference_keywords = build_topic_keywords_from_crawl(articles[:5], topic)
    
    relevant = []
    excluded_count = 0
    
    for article in articles:
        if is_relevant_to_topic(article, topic, reference_keywords):
            relevant.append(article)
        else:
            excluded_count += 1
    
    logger.info(f"Topic filter '{topic}': {len(articles)} -> {len(relevant)} (excluded {excluded_count})")
    return relevant
    

def extract_keywords_from_article(article: dict, topic: str) -> List[Tuple[str, str]]:
    """기사 제목/내용에서 키워드 추출하여 검색어 생성"""
    title = article.get("title", "")
    text = article.get("text", "") or article.get("description", "")
    
    # 제목에서 핵심 단어 추출 (2-3 단어)
    title_words = [w for w in title.split() if len(w) > 3 and w.isalpha()][:3]
    main_keyword = " ".join(title_words) if title_words else title[:30]
    
    # 브랜드/제품명 추출
    brands = ["Apple", "Google", "Microsoft", "Samsung", "Sony", "Nintendo", "Amazon", 
              "Tesla", "Meta", "OpenAI", "iPhone", "iPad", "MacBook", "Galaxy", "Pixel"]
    found_brand = None
    for brand in brands:
        if brand.lower() in title.lower() or brand.lower() in text.lower():
            found_brand = brand
            break
    
    keywords = []
    
    # 브랜드가 있으면 브랜드 기반 키워드
    if found_brand:
        keywords.append((f"{found_brand} 관련 제품", f"{found_brand} products"))
        keywords.append((f"{found_brand} 액세서리", f"{found_brand} accessories"))
    
    # 제목 기반 키워드
    if main_keyword:
        keywords.append((f"{main_keyword} 관련", main_keyword))
    
    # 토픽 기반 기본 키워드도 추가
    topic_keywords = generate_search_keywords(article, topic)
    keywords.extend(topic_keywords[:2])
    
    return keywords[:5]  # 최대 5개


# ===== 공통 함수들 =====

def fetch_rss_articles(feed_url: str, max_articles: int = 30) -> List[Dict]:
    """RSS 피드에서 기사 가져오기 - 강화된 버전"""
    articles = []
    
    user_agents = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        # 🔥 RSS 리더로 위장
        "Feedfetcher-Google; (+http://www.google.com/feedfetcher.html)",
        "Mozilla/5.0 (compatible; Feedspot/1.0; +https://www.feedspot.com/)",
    ]
    
    for attempt in range(RETRY_COUNT):
        try:
            ua = user_agents[attempt % len(user_agents)]
            
            # 🔥 feedparser 대신 requests로 먼저 시도
            import requests
            headers = {
                "User-Agent": ua,
                "Accept": "application/rss+xml, application/xml, text/xml, application/atom+xml, */*",
                "Accept-Language": "en-US,en;q=0.9",
                "Cache-Control": "no-cache",
            }
            
            try:
                resp = requests.get(feed_url, headers=headers, timeout=15)
                resp.raise_for_status()
                feed_content = resp.text
                feed = feedparser.parse(feed_content)
            except:
                # requests 실패하면 feedparser 직접 사용
                feed = feedparser.parse(feed_url, request_headers={
                    "User-Agent": ua,
                    "Accept": "application/rss+xml, application/xml, text/xml, */*",
                })
            
            if not feed.entries:
                logger.debug(f"No entries in feed: {feed_url[:50]}, attempt {attempt+1}")
                if attempt < RETRY_COUNT - 1:
                    import time
                    time.sleep(1 * (attempt + 1))
                continue
            
            for entry in feed.entries[:max_articles]:
                try:
                    title = entry.get("title", "")
                    
                    # 🔥 title이 리스트인 경우 처리
                    if isinstance(title, list):
                        title = title[0] if title else ""
                    
                    title = str(title).strip()
                    
                    if len(title) < MIN_TITLE_LENGTH:
                        continue
                    
                    # 제목 정리
                    title = _clean_title(title)
                    
                    # 본문 추출
                    text = ""
                    for field in ["content", "summary", "description", "subtitle", "body"]:
                        if field in entry:
                            field_val = entry.get(field, "")
                            
                            # 🔥 리스트인 경우 처리
                            if isinstance(field_val, list):
                                if field_val and isinstance(field_val[0], dict):
                                    text = field_val[0].get("value", "")
                                elif field_val:
                                    text = str(field_val[0])
                            else:
                                text = str(field_val)
                            
                            if text:
                                break
                    
                    text = re.sub(r'<[^>]+>', '', str(text)).strip()
                    text = re.sub(r'\s+', ' ', text)
                    
                    if len(text) < MIN_TEXT_LENGTH:
                        text = f"{title}. {text}" if text else title
                    
                    # 이미지 추출
                    images = []
                    og_image = ""
                    
                    # media_content
                    if hasattr(entry, 'media_content') and entry.media_content:
                        for media in entry.media_content:
                            if isinstance(media, dict) and "url" in media:
                                images.append(media["url"])
                                if not og_image:
                                    og_image = media["url"]
                    
                    # media_thumbnail
                    if hasattr(entry, 'media_thumbnail') and entry.media_thumbnail:
                        for thumb in entry.media_thumbnail:
                            if isinstance(thumb, dict) and "url" in thumb:
                                images.append(thumb["url"])
                    
                    # enclosures
                    if hasattr(entry, 'enclosures') and entry.enclosures:
                        for enc in entry.enclosures:
                            if isinstance(enc, dict) and enc.get("type", "").startswith("image"):
                                images.append(enc.get("href", "") or enc.get("url", ""))
                    
                    # 본문에서 이미지 추출
                    img_matches = re.findall(r'<img[^>]+src=["\']([^"\']+)["\']', str(entry))
                    images.extend(img_matches)
                    
                    images = list(dict.fromkeys([img for img in images if img and img.startswith("http")]))
                    
                    if not og_image and images:
                        og_image = images[0]
                    
                    url = entry.get("link", "") or entry.get("id", "")
                    if isinstance(url, list):
                        url = url[0] if url else ""
                    
                    domain = ""
                    if url:
                        try:
                            domain = urlparse(url).netloc.replace("www.", "")
                        except:
                            domain = "unknown"
                    
                    article = {
                        "url": url,
                        "title": title,
                        "text": text,
                        "description": text[:500] if text else title,
                        "images": images[:5],
                        "og_image": og_image,
                        "domain": domain,
                        "published": entry.get("published", ""),
                        "author": entry.get("author", ""),
                    }
                    
                    articles.append(article)
                    
                except Exception as e:
                    logger.debug(f"Entry parse error: {e}")
                    continue
            
            if articles:
                break
                
        except Exception as e:
            logger.debug(f"Feed fetch failed: {feed_url[:50]} - {e}")
            if attempt < RETRY_COUNT - 1:
                import time
                time.sleep(2 * (attempt + 1))
            continue

    # 🔥 주제 필터링 적용
    if topic and articles:
        articles = filter_articles_by_topic(articles, topic)
    
    logger.info(f"Fetched {len(articles)} articles from {feed_url[:50]}...")
    return articles


def _clean_title(title) -> str:
    """제목 정리"""
    # 🔥 리스트인 경우 처리
    if isinstance(title, list):
        title = title[0] if title else ""
    
    if not title:
        return ""
    
    title = str(title)
    
    # HTML 엔티티 디코딩
    import html
    title = html.unescape(title)
    
    # 불필요한 접미사 제거
    suffixes = [" - The Guardian", " | The Verge", " - BBC", " - TechCrunch", " | Reuters"]
    for suffix in suffixes:
        if title.endswith(suffix):
            title = title[:-len(suffix)]
    
    return title.strip()


def fetch_additional_articles(topic: str, existing_titles: set, limit: int = 10) -> List[Dict]:
    """관련 기사 가져오기 - 토픽 RSS만 사용"""
    topic_key = topic.lower().replace(" ", "-")
    
    # 토픽별 전용 피드 (전체!)
    TOPIC_FEEDS = {
        "it-tech": [
            "https://9to5mac.com/feed/",
            "https://9to5google.com/feed/",
            "https://techcrunch.com/feed/",
            "https://www.theverge.com/tech/rss/index.xml",
            "https://www.wired.com/feed/rss",
        ],
        "movie": [
            "https://www.hollywoodreporter.com/feed/",
            "https://deadline.com/feed/",
            "https://variety.com/feed/",
            "https://collider.com/feed/",
        ],
        "music": [
            "https://pitchfork.com/feed/feed-news/rss",
            "https://www.rollingstone.com/music/feed/",
            "https://consequence.net/feed/",
        ],
        "k-beauty": [
            "https://www.allure.com/feed/rss",
            "https://www.byrdie.com/rss",
            "https://www.refinery29.com/beauty/rss.xml",
        ],
        "fashion": [
            "https://www.vogue.com/feed/rss",
            "https://www.harpersbazaar.com/rss/all.xml/",
            "https://fashionista.com/.rss/full/",
            "https://hypebeast.com/feed",
        ],
        "book": [
            "https://www.theguardian.com/books/rss",
            "https://lithub.com/feed/",
            "https://bookriot.com/feed/",
        ],
        "travel": [
            "https://www.lonelyplanet.com/feed.xml",
            "https://www.cntraveler.com/feed/rss",
            "https://www.travelandleisure.com/feeds/all",
        ],
        "health": [
            "https://www.healthline.com/rss/nutrition",
            "https://www.medicalnewstoday.com/rss",
            "https://www.webmd.com/rss/default.xml",
        ],
        "economy": [
            "https://feeds.bloomberg.com/markets/news.rss",
            "https://feeds.reuters.com/reuters/businessNews",
            "https://www.cnbc.com/id/100003114/device/rss/rss.html",
        ],
        "international-affairs": [
            "https://www.bbc.com/news/world/rss.xml",
            "https://rss.nytimes.com/services/xml/rss/nyt/World.xml",
            "https://www.theguardian.com/world/rss",
            "https://foreignpolicy.com/feed/",
        ],
        "world-news": [
            "https://www.bbc.com/news/world/rss.xml",
            "https://rss.nytimes.com/services/xml/rss/nyt/World.xml",
            "https://www.aljazeera.com/xml/rss/all.xml",
        ],
        "blockchain": [
            "https://cointelegraph.com/rss",
            "https://www.coindesk.com/arc/outboundfeeds/rss/",
            "https://decrypt.co/feed",
        ],
        "gaming": [
            "https://www.ign.com/rss/articles",
            "https://kotaku.com/rss",
            "https://www.gamespot.com/feeds/news/",
        ],
        "coffee": [
            "https://dailycoffeenews.com/feed/",
            "https://sprudge.com/feed",
        ],
        "food": [
            "https://www.seriouseats.com/rss",
            "https://www.bonappetit.com/feed/rss",
            "https://www.eater.com/rss/index.xml",
        ],
        "fitness": [
            "https://www.menshealth.com/rss/all.xml/",
            "https://www.self.com/feed/rss",
            "https://www.shape.com/rss/all.xml/",
        ],
        "pets": [
            "https://www.petmd.com/rss/all",
            "https://www.akc.org/feed/",
        ],
        "parenting": [
            "https://www.parents.com/feed/",
            "https://www.todaysparent.com/feed/",
        ],
        "sports": [
            "https://www.espn.com/espn/rss/news",
            "https://www.cbssports.com/rss/headlines/",
        ],
        "science": [
            "https://www.sciencedaily.com/rss/all.xml",
            "https://www.nature.com/nature.rss",
        ],
        "art": [
            "https://www.artforum.com/rss.xml",
            "https://news.artnet.com/feed",
        ],
        "interior": [
            "https://www.dezeen.com/interiors/feed/",
            "https://www.architecturaldigest.com/feed/rss",
            "https://www.apartmenttherapy.com/main.rss",
        ],
        "automotive": [
            "https://www.autoblog.com/rss.xml",
            "https://www.caranddriver.com/rss/all.xml",
            "https://electrek.co/feed/",
            "https://insideevs.com/rss/articles/",
        ],
    }
    
    feeds = TOPIC_FEEDS.get(topic_key, [])
    if not feeds:
        feeds = RSS_FEEDS.get(topic_key, [])
    
    if not feeds:
        logger.warning(f"No feeds for topic: {topic_key}")
        return []
    
    all_articles = []
    
    for feed_url in feeds[:4]:
        try:
            articles = fetch_rss_articles(feed_url, max_articles=8)
            
            for art in articles:
                title_lower = art.get("title", "").lower()
                
                # 이미 있는 제목 스킵
                if title_lower in existing_titles:
                    continue
                
                # 글로벌 제외 키워드 체크
                content = title_lower + " " + (art.get("text", "") or "").lower()
                if any(ex.lower() in content for ex in GLOBAL_EXCLUDE_KEYWORDS):
                    continue
                
                existing_titles.add(title_lower)
                all_articles.append(art)
                
                if len(all_articles) >= limit:
                    break
        except Exception as e:
            logger.debug(f"Feed failed: {feed_url} - {e}")
            continue
        
        if len(all_articles) >= limit:
            break
    
    logger.info(f"fetch_additional_articles: {len(all_articles)} for '{topic_key}'")
    return all_articles[:limit]

def fetch_wikipedia_summary(query: str) -> str:
    """위키피디아에서 관련 정보 크롤링"""
    try:
        url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{quote_plus(query)}"
        headers = {"User-Agent": "Mozilla/5.0"}
        resp = requests.get(url, headers=headers, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            return data.get("extract", "")[:1500]
    except:
        pass
    return ""


def fetch_reddit_content(query: str, limit: int = 3) -> List[str]:
    """Reddit에서 관련 토론 크롤링"""
    contents = []
    try:
        url = f"https://www.reddit.com/search.json?q={quote_plus(query)}&sort=relevance&limit={limit * 2}"
        headers = {"User-Agent": "Mozilla/5.0 (compatible; ContentBot/1.0)"}
        resp = requests.get(url, headers=headers, timeout=10)
        
        if resp.status_code == 200:
            data = resp.json()
            for post in data.get("data", {}).get("children", []):
                post_data = post.get("data", {})
                selftext = post_data.get("selftext", "")
                if selftext and "[removed]" not in selftext and len(selftext) > 100:
                    contents.append(selftext[:800])
                    if len(contents) >= limit:
                        break
    except:
        pass
    return contents


def _blur_personal_info(text: str) -> str:
    """개인정보 블러 처리"""
    import re
    # 이메일 블러
    text = re.sub(r'[\w\.-]+@[\w\.-]+\.\w+', '[email protected]', text)
    # 전화번호 블러
    text = re.sub(r'\b\d{3}[-.]?\d{3,4}[-.]?\d{4}\b', '***-****-****', text)
    # @username 블러
    text = re.sub(r'@[\w]+', '@user', text)
    return text


def generate_search_keywords(article: dict, topic: str = "") -> List[Tuple[str, str]]:
    """검색 키워드 생성 - 쿠팡용 한글 키워드 우선"""
    keywords = []
    topic_key = topic.lower().replace(" ", "-")
    topic_name = topic.replace("-", " ").title()
    
    # 쿠팡용 키워드 (한글, 영문) 쌍
    TOPIC_KW = {
        "music": [("블루투스 헤드폰", "bluetooth headphones"), ("고급 스피커", "premium speaker"), ("LP 플레이어", "vinyl record player")],
        "movie": [("영화 포스터", "movie poster"), ("블루레이 DVD", "bluray collection"), ("프로젝터", "home projector")],
        "k-beauty": [("스킨케어 세트", "Korean skincare set"), ("마스크팩 세트", "sheet mask bundle"), ("선크림", "sunscreen SPF50")],
        "fashion": [("패션 의류", "fashion clothing"), ("명품 가방", "designer bag"), ("액세서리", "fashion accessories")],
        "fitness": [("홈트레이닝 세트", "home gym set"), ("요가 매트", "yoga mat premium"), ("덤벨 세트", "dumbbell set")],
        "it-tech": [("무선 이어버드", "wireless earbuds"), ("기계식 키보드", "mechanical keyboard"), ("보조배터리", "power bank")],
        "blockchain": [("하드웨어 지갑", "hardware wallet"), ("암호화폐 책", "crypto investing book"), ("비트코인 굿즈", "bitcoin merchandise")],
        "coffee": [("원두 커피", "specialty coffee beans"), ("핸드드립 세트", "pour over coffee set"), ("커피 그라인더", "coffee grinder")],
        "economy": [("재테크 책", "personal finance book"), ("투자 입문서", "investing for beginners"), ("주식 차트 책", "stock trading book")],
        "travel": [("여행용 캐리어", "travel luggage"), ("여권 케이스", "passport holder"), ("여행 가방", "travel backpack")],
        "health": [("영양제 세트", "vitamin supplement"), ("건강 서적", "health book"), ("체중계", "digital scale")],
        "gaming": [("게이밍 마우스", "gaming mouse"), ("게이밍 헤드셋", "gaming headset"), ("게임패드", "game controller")],
        "food": [("요리 도구 세트", "cooking tools set"), ("요리책", "cookbook bestseller"), ("에어프라이어", "air fryer")],
        "pets": [("반려동물 용품", "pet supplies"), ("강아지 장난감", "dog toys"), ("고양이 타워", "cat tower")],
        "parenting": [("육아 서적", "parenting book"), ("아기 용품", "baby essentials"), ("유아 장난감", "educational toys")],
        "world-news": [("세계사 책", "world history book"), ("국제정세 책", "international affairs book"), ("지도 포스터", "world map poster")],
        "international-affairs": [("지정학 책", "geopolitics book"), ("외교사 책", "diplomacy history"), ("세계지도", "world map")],
    }
    
    for key, kws in TOPIC_KW.items():
        if key in topic_key:
            keywords.extend(kws)
            break
    
    # 기본값
    if not keywords:
        keywords = [(f"{topic_name} 관련 상품", topic.replace("-", " ")), (f"{topic_name} 베스트셀러", f"{topic} bestseller")]
    
    return keywords


def enrich_with_behind_stories(articles: List[Dict], topic: str) -> List[Dict]:
    """기사에 Behind Stories 추가 - 크롤링 기반 확장"""
    for article in articles:
        # 콘텐츠 확장
        article = expand_article_content(article, topic)
        
        # 키워드가 없으면 생성
        if "goods_keywords" not in article:
            article["goods_keywords"] = generate_search_keywords(article, topic)
    
    return articles


def is_classic_movie(title: str, director: str, year: str) -> bool:
    """클래식/레전드 영화인지 확인"""
    if not title:
        return False
    
    title_lower = title.lower()
    director_lower = director.lower() if director else ""
    
    if any(classic in title_lower for classic in CLASSIC_MOVIES):
        return True
    
    if any(legend in director_lower for legend in LEGEND_DIRECTORS):
        return True
    
    if year:
        try:
            if int(year[:4]) < 2000:
                return True
        except:
            pass
    
    return False


def is_classic_artist(artist: str) -> bool:
    """클래식/레전드 아티스트인지 확인"""
    if not artist:
        return False
    artist_lower = artist.lower()
    return any(legend in artist_lower for legend in LEGEND_ARTISTS)


def get_director_context(director: str) -> str:
    """감독별 추가 컨텍스트"""
    if not director:
        return ""
    
    director_lower = director.lower()
    
    for known_director, info in DIRECTOR_INFO.items():
        if known_director in director_lower:
            return info
    
    return ""


def get_artist_context(artist: str, song_title: str = "") -> str:
    """아티스트별 추가 컨텍스트"""
    if not artist:
        return ""
    
    artist_lower = artist.lower()
    
    for known_artist, info in ARTIST_INFO.items():
        if known_artist in artist_lower:
            return f"\n\n🏆 **Artist Legend Note:**\n{info}\n"
    
    return ""
