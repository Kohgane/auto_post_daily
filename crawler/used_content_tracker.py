# ========================================
# 파일: crawler/used_content_tracker.py
# 📍 작업: 새 파일 생성 - 사용된 콘텐츠 추적
# ========================================

# -*- coding: utf-8 -*-
"""
사용된 콘텐츠 추적 - 중복 방지
"""
import os
import json
import hashlib
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Set

logger = logging.getLogger(__name__)

# 추적 파일 경로
TRACKER_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "used_content.json")


def _load_tracker() -> Dict:
    """추적 데이터 로드"""
    try:
        if os.path.exists(TRACKER_FILE):
            with open(TRACKER_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception as e:
        logger.warning(f"Failed to load tracker: {e}")
    
    return {"used": {}, "last_cleanup": ""}


def _save_tracker(data: Dict):
    """추적 데이터 저장"""
    try:
        os.makedirs(os.path.dirname(TRACKER_FILE), exist_ok=True)
        with open(TRACKER_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.warning(f"Failed to save tracker: {e}")


def _get_content_hash(title: str, author: str = "", year: str = "") -> str:
    """콘텐츠 해시 생성"""
    content = f"{title.lower().strip()}|{author.lower().strip()}|{year}"
    return hashlib.md5(content.encode()).hexdigest()[:16]


def is_content_used(title: str, author: str = "", year: str = "", topic: str = "") -> bool:
    """콘텐츠가 이미 사용되었는지 확인"""
    data = _load_tracker()
    content_hash = _get_content_hash(title, author, year)
    
    topic_key = topic.lower().replace(" ", "-")
    used_in_topic = data.get("used", {}).get(topic_key, {})
    
    if content_hash in used_in_topic:
        used_date = used_in_topic[content_hash].get("date", "")
        logger.info(f"Content already used: '{title[:30]}...' on {used_date}")
        return True
    
    return False


def mark_content_used(title: str, author: str = "", year: str = "", topic: str = "", url: str = ""):
    """콘텐츠를 사용됨으로 표시"""
    data = _load_tracker()
    content_hash = _get_content_hash(title, author, year)
    
    topic_key = topic.lower().replace(" ", "-")
    if topic_key not in data["used"]:
        data["used"][topic_key] = {}
    
    data["used"][topic_key][content_hash] = {
        "title": title[:100],
        "author": author,
        "year": year,
        "url": url,
        "date": datetime.now().strftime("%Y-%m-%d"),
    }
    
    _save_tracker(data)
    logger.info(f"Marked as used: '{title[:30]}...'")


def filter_unused_content(items: List[Dict], topic: str, title_key: str = "title", author_key: str = "author", year_key: str = "year") -> List[Dict]:
    """사용되지 않은 콘텐츠만 필터링"""
    unused = []
    
    for item in items:
        title = item.get(title_key, "")
        author = item.get(author_key, "")
        year = str(item.get(year_key, ""))
        
        # author가 리스트인 경우 처리
        if isinstance(author, list):
            author = ", ".join(author) if author else ""
        
        # year에서 연도만 추출
        if year and len(year) >= 4:
            year = year[:4]
        
        if not is_content_used(title, author, year, topic):
            unused.append(item)
        else:
            logger.debug(f"Filtered out (already used): {title[:30]}...")
    
    logger.info(f"Filtered: {len(items)} → {len(unused)} unused items")
    return unused


def cleanup_old_entries(days: int = 90):
    """오래된 항목 정리 (기본 90일)"""
    data = _load_tracker()
    cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    
    cleaned = 0
    for topic_key in list(data.get("used", {}).keys()):
        for content_hash in list(data["used"][topic_key].keys()):
            entry_date = data["used"][topic_key][content_hash].get("date", "")
            if entry_date < cutoff:
                del data["used"][topic_key][content_hash]
                cleaned += 1
    
    if cleaned > 0:
        data["last_cleanup"] = datetime.now().strftime("%Y-%m-%d")
        _save_tracker(data)
        logger.info(f"Cleaned up {cleaned} old entries")
