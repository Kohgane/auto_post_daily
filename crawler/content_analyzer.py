# ========================================
# 파일: crawler/content_analyzer.py
# 📍 작업: 새 파일 생성 - 콘텐츠 전문성 분석
# ========================================

# -*- coding: utf-8 -*-
"""
콘텐츠 전문성 분석 - 전문적 콘텐츠 감지 및 심층 분석 생성
"""
import re
import logging
from typing import Dict, Tuple

logger = logging.getLogger(__name__)


# 전문 분야 키워드
ACADEMIC_KEYWORDS = [
    "handbook", "oxford", "cambridge", "introduction to", "theory of",
    "analysis of", "study of", "research", "academic", "scholarly",
    "philosophy", "economics", "psychology", "sociology", "anthropology",
    "physics", "chemistry", "biology", "mathematics", "statistics",
    "political science", "international relations", "law", "medicine",
    "dissertation", "thesis", "journal", "peer-reviewed", "methodology"
]

PROFESSIONAL_KEYWORDS = [
    "professional", "advanced", "complete guide", "definitive",
    "comprehensive", "in-depth", "masterclass", "expert",
    "technical", "specialized", "industry", "practice"
]

# 전문 출판사
ACADEMIC_PUBLISHERS = [
    "oxford university press", "cambridge university press", 
    "harvard university press", "princeton university press",
    "yale university press", "mit press", "stanford university press",
    "springer", "wiley", "elsevier", "routledge", "sage",
    "penguin classics", "norton critical editions"
]


def analyze_content_depth(item: Dict, topic: str) -> Dict:
    """콘텐츠 전문성 분석"""
    title = item.get("title", "").lower()
    author = item.get("author", "").lower()
    publisher = item.get("publisher", "").lower()
    description = item.get("description", "").lower()
    
    combined = f"{title} {author} {publisher} {description}"
    
    result = {
        "is_academic": False,
        "is_professional": False,
        "depth_level": "standard",  # standard, professional, academic
        "requires_deep_review": False,
        "suggested_length_multiplier": 1.0,
        "analysis_focus": [],
        "citation_required": False,
    }
    
    # 학술 콘텐츠 감지
    academic_score = sum(1 for kw in ACADEMIC_KEYWORDS if kw in combined)
    publisher_academic = any(pub in publisher for pub in ACADEMIC_PUBLISHERS)
    
    if academic_score >= 2 or publisher_academic:
        result["is_academic"] = True
        result["depth_level"] = "academic"
        result["requires_deep_review"] = True
        result["suggested_length_multiplier"] = 3.0
        result["citation_required"] = True
        result["analysis_focus"] = get_academic_focus(topic, item)
    
    # 전문 콘텐츠 감지
    elif any(kw in combined for kw in PROFESSIONAL_KEYWORDS):
        result["is_professional"] = True
        result["depth_level"] = "professional"
        result["requires_deep_review"] = True
        result["suggested_length_multiplier"] = 2.0
        result["analysis_focus"] = get_professional_focus(topic, item)
    
    return result


def get_academic_focus(topic: str, item: Dict) -> list:
    """학술 콘텐츠 분석 포인트"""
    topic_lower = topic.lower()
    
    base_focus = [
        "theoretical_framework",      # 이론적 프레임워크
        "methodology",                # 연구 방법론
        "literature_review",          # 선행 연구 검토
        "key_arguments",              # 핵심 논증
        "contribution_to_field",      # 학문적 기여
        "critical_analysis",          # 비판적 분석
        "scholarly_context",          # 학술적 맥락
    ]
    
    if "book" in topic_lower:
        return base_focus + [
            "author_credentials",     # 저자 학력/경력
            "chapter_structure",      # 장 구성 분석
            "key_concepts",           # 핵심 개념
            "bibliography_quality",   # 참고문헌 품질
        ]
    elif "movie" in topic_lower or "film" in topic_lower:
        return [
            "film_theory",            # 영화 이론
            "auteur_analysis",        # 작가주의 분석
            "cinematography_theory",  # 촬영 이론
            "narrative_structure",    # 서사 구조 분석
            "cultural_context",       # 문화적 맥락
            "critical_reception",     # 비평적 수용
        ]
    elif "music" in topic_lower:
        return [
            "music_theory",           # 음악 이론
            "harmonic_analysis",      # 화성 분석
            "production_technique",   # 프로덕션 기법
            "genre_context",          # 장르적 맥락
            "artist_discography",     # 아티스트 디스코그래피
            "cultural_impact",        # 문화적 영향
        ]
    
    return base_focus


def get_professional_focus(topic: str, item: Dict) -> list:
    """전문 콘텐츠 분석 포인트"""
    return [
        "practical_application",      # 실무 적용
        "industry_relevance",         # 업계 관련성
        "expert_insights",            # 전문가 인사이트
        "case_studies",               # 사례 연구
        "best_practices",             # 모범 사례
        "future_trends",              # 미래 트렌드
    ]


def generate_deep_analysis_prompt(item: Dict, analysis_info: Dict, topic: str) -> str:
    """심층 분석용 프롬프트 생성"""
    title = item.get("title", "")
    author = item.get("author", "")
    description = item.get("description", "")
    
    focus_points = analysis_info.get("analysis_focus", [])
    depth_level = analysis_info.get("depth_level", "standard")
    
    if depth_level == "academic":
        return f"""다음 학술 서적/콘텐츠에 대한 **전문적이고 심층적인 분석**을 작성해주세요.

**분석 대상:**
- 제목: {title}
- 저자: {author}
- 개요: {description[:500]}

**반드시 포함할 분석 요소:**

1. **저자 분석 (Author Analysis)**
   - 저자의 학문적 배경과 전문 분야
   - 이전 저작물과의 연결성
   - 해당 분야에서의 위치와 영향력

2. **이론적 프레임워크 (Theoretical Framework)**
   - 이 책이 기반하는 주요 이론
   - 기존 이론과의 차별점
   - 새로운 개념이나 용어 소개

3. **방법론 (Methodology)**
   - 연구 방법론의 특징
   - 자료 수집 및 분석 방식
   - 방법론적 강점과 한계

4. **핵심 논증 (Key Arguments)**
   - 책의 중심 테제
   - 각 장의 핵심 주장
   - 논증의 논리적 구조

5. **학술적 맥락 (Scholarly Context)**
   - 선행 연구와의 관계
   - 학계 내 논쟁에서의 위치
   - 인용되는 주요 학자들

6. **비판적 분석 (Critical Analysis)**
   - 논증의 강점과 약점
   - 보완이 필요한 부분
   - 반론 가능성

7. **학문적 기여 (Contribution)**
   - 해당 분야에 미치는 영향
   - 후속 연구에 대한 시사점
   - 실무적 적용 가능성

**분량:** 원문의 3배 이상
**톤:** 학술적이면서도 일반 독자가 이해할 수 있게
**출처:** 주요 주장에 대해 [저자, 연도] 형식으로 인용 표기"""

    elif depth_level == "professional":
        return f"""다음 전문 서적/콘텐츠에 대한 **심층적인 전문가 리뷰**를 작성해주세요.

**분석 대상:**
- 제목: {title}
- 저자: {author}
- 개요: {description[:500]}

**반드시 포함할 분석 요소:**

1. **실무 적용성 (Practical Application)**
   - 현업에서 바로 적용 가능한 내용
   - 구체적인 적용 사례

2. **전문가 인사이트 (Expert Insights)**
   - 업계 전문가 관점에서의 가치
   - 경쟁 서적과의 차별점

3. **사례 연구 (Case Studies)**
   - 포함된 사례들의 품질
   - 실제 상황과의 연관성

4. **업계 트렌드 (Industry Trends)**
   - 현재 업계 동향과의 연결
   - 미래 방향성 예측

**분량:** 원문의 2배 이상
**톤:** 전문적이면서도 실용적"""

    return ""
