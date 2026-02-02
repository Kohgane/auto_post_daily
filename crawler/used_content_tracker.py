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

# 추적 파일 경로 - 여러 경로 시도
def _get_tracker_path() -> str:
    """추적 파일 경로 찾기"""
    possible_paths = [
        os.path.join(os.path.dirname(__file__), "..", "data", "used_content.json"),
        os.path.join(os.getcwd(), "data", "used_content.json"),
        "/tmp/used_content.json",  # GitHub Actions 용
    ]
    
    for path in possible_paths:
        dir_path = os.path.dirname(path)
        if os.path.exists(dir_path) or dir_path == "/tmp":
            return path
    
    # 기본 경로
    return possible_paths[0]


def _load_tracker() -> Dict:
    """추적 데이터 로드"""
    tracker_path = _get_tracker_path()
    
    try:
        if os.path.exists(tracker_path):
            with open(tracker_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                logger.info(f"Loaded tracker from {tracker_path}: {len(data.get('used', {}))} topics")
                return data
    except Exception as e:
        logger.warning(f"Failed to load tracker: {e}")
    
    return {"used": {}, "last_cleanup": ""}


def _save_tracker(data: Dict):
    """추적 데이터 저장"""
    tracker_path = _get_tracker_path()
    
    try:
        # 디렉토리 생성
        dir_path = os.path.dirname(tracker_path)
        if dir_path and dir_path != "/tmp":
            os.makedirs(dir_path, exist_ok=True)
        
        with open(tracker_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        logger.info(f"Saved tracker to {tracker_path}")
        
    except Exception as e:
        logger.error(f"Failed to save tracker: {e}")


def _get_content_hash(title: str, author: str = "", year: str = "") -> str:
    """콘텐츠 해시 생성"""
    # 정규화
    title_clean = title.lower().strip()
    author_clean = author.lower().strip() if author else ""
    year_clean = str(year)[:4] if year else ""
    
    content = f"{title_clean}|{author_clean}|{year_clean}"
    return hashlib.md5(content.encode()).hexdigest()[:16]


def is_content_used(title: str, author: str = "", year: str = "", topic: str = "") -> bool:
    """콘텐츠가 이미 사용되었는지 확인"""
    if not title:
        return False
    
    data = _load_tracker()
    content_hash = _get_content_hash(title, author, year)
    
    topic_key = topic.lower().replace(" ", "-")
    used_in_topic = data.get("used", {}).get(topic_key, {})
    
    if content_hash in used_in_topic:
        used_date = used_in_topic[content_hash].get("date", "")
        logger.info(f"🔴 Already used: '{title[:30]}...' on {used_date}")
        return True
    
    logger.debug(f"🟢 Not used: '{title[:30]}...'")
    return False


def mark_content_used(title: str, author: str = "", year: str = "", topic: str = "", url: str = ""):
    """콘텐츠를 사용됨으로 표시"""
    if not title:
        return
    
    data = _load_tracker()
    content_hash = _get_content_hash(title, author, year)
    
    topic_key = topic.lower().replace(" ", "-")
    if topic_key not in data["used"]:
        data["used"][topic_key] = {}
    
    data["used"][topic_key][content_hash] = {
        "title": title[:100],
        "author": author[:50] if author else "",
        "year": year,
        "url": url[:200] if url else "",
        "date": datetime.now().strftime("%Y-%m-%d"),
    }
    
    _save_tracker(data)
    logger.info(f"✅ Marked as used: '{title[:30]}...'")


def filter_unused_content(items: List[Dict], topic: str, title_key: str = "title", author_key: str = "author", year_key: str = "year") -> List[Dict]:
    """사용되지 않은 콘텐츠만 필터링"""
    if not items:
        return []
    
    unused = []
    used_count = 0
    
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
        
        if not title:
            continue
        
        if is_content_used(title, author, year, topic):
            used_count += 1
            logger.info(f"  Filtered out (used): {title[:40]}...")
        else:
            unused.append(item)
    
    logger.info(f"📊 Filter result: {len(items)} total → {used_count} used → {len(unused)} available")
    return unused


def cleanup_old_entries(days: int = 30):
    """오래된 항목 정리 (기본 30일)"""
    data = _load_tracker()
    cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    
    cleaned = 0
    for topic_key in list(data.get("used", {}).keys()):
        for content_hash in list(data["used"][topic_key].keys()):
            entry_date = data["used"][topic_key][content_hash].get("date", "")
            if entry_date and entry_date < cutoff:
                del data["used"][topic_key][content_hash]
                cleaned += 1
    
    if cleaned > 0:
        data["last_cleanup"] = datetime.now().strftime("%Y-%m-%d")
        _save_tracker(data)
        logger.info(f"🧹 Cleaned up {cleaned} old entries (older than {days} days)")
