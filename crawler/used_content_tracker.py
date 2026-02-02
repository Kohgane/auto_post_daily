# -*- coding: utf-8 -*-
"""
사용된 콘텐츠 추적 - 중복 방지
레포지토리의 data/used_content.json에 저장
"""
import os
import json
import hashlib
import logging
from datetime import datetime, timedelta
from typing import List, Dict

logger = logging.getLogger(__name__)

# 추적 파일 경로 - 레포지토리 루트 기준
def _get_tracker_path() -> str:
    """추적 파일 경로"""
    # 현재 파일 위치에서 상위로 이동
    current_dir = os.path.dirname(os.path.abspath(__file__))
    repo_root = os.path.dirname(current_dir)  # crawler의 상위 = 레포 루트
    
    tracker_path = os.path.join(repo_root, "data", "used_content.json")
    
    # data 디렉토리 생성
    data_dir = os.path.dirname(tracker_path)
    if not os.path.exists(data_dir):
        os.makedirs(data_dir, exist_ok=True)
        logger.info(f"Created data directory: {data_dir}")
    
    logger.info(f"Tracker path: {tracker_path}")
    return tracker_path


def _load_tracker() -> Dict:
    """추적 데이터 로드"""
    tracker_path = _get_tracker_path()
    
    try:
        if os.path.exists(tracker_path):
            with open(tracker_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                total_items = sum(len(v) for v in data.get('used', {}).values())
                logger.info(f"✅ Loaded tracker: {total_items} items from {tracker_path}")
                return data
        else:
            logger.warning(f"⚠️ Tracker file not found: {tracker_path}")
    except Exception as e:
        logger.error(f"❌ Failed to load tracker: {e}")
    
    return {"used": {}, "last_cleanup": ""}


def _save_tracker(data: Dict):
    """추적 데이터 저장"""
    tracker_path = _get_tracker_path()
    
    try:
        with open(tracker_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        total_items = sum(len(v) for v in data.get('used', {}).values())
        logger.info(f"✅ Saved tracker: {total_items} items to {tracker_path}")
        
    except Exception as e:
        logger.error(f"❌ Failed to save tracker: {e}")


def _get_content_hash(title: str, author: str = "", year: str = "") -> str:
    """콘텐츠 해시 생성"""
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
        logger.info(f"🔴 DUPLICATE: '{title[:40]}...' (used on {used_date})")
        return True
    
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
    logger.info(f"✅ MARKED USED: '{title[:40]}...'")


def filter_unused_content(items: List[Dict], topic: str, title_key: str = "title", author_key: str = "author", year_key: str = "year") -> List[Dict]:
    """사용되지 않은 콘텐츠만 필터링"""
    if not items:
        logger.warning("filter_unused_content: No items to filter")
        return []
    
    logger.info(f"🔍 Filtering {len(items)} items for topic '{topic}'")
    
    # 먼저 데이터 로드
    data = _load_tracker()
    topic_key = topic.lower().replace(" ", "-")
    used_in_topic = data.get("used", {}).get(topic_key, {})
    
    logger.info(f"📊 Already used in '{topic_key}': {len(used_in_topic)} items")
    
    unused = []
    used_count = 0
    
    for item in items:
        title = item.get(title_key, "")
        author = item.get(author_key, "")
        year = str(item.get(year_key, ""))
        
        # author가 리스트인 경우
        if isinstance(author, list):
            author = ", ".join(author) if author else ""
        
        # year에서 연도만
        if year and len(year) >= 4:
            year = year[:4]
        
        if not title:
            continue
        
        content_hash = _get_content_hash(title, author, year)
        
        if content_hash in used_in_topic:
            used_count += 1
            logger.info(f"  🔴 Skip (used): {title[:50]}...")
        else:
            unused.append(item)
            logger.info(f"  🟢 Available: {title[:50]}...")
    
    logger.info(f"📊 Filter result: {len(items)} total → {used_count} already used → {len(unused)} available")
    
    if len(unused) == 0:
        logger.warning("⚠️ No unused content available! Consider clearing old entries.")
    
    return unused


def cleanup_old_entries(days: int = 14):
    """오래된 항목 정리 (기본 14일)"""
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
        logger.info(f"🧹 Cleaned {cleaned} entries older than {days} days")


def clear_topic(topic: str):
    """특정 주제의 모든 사용 기록 삭제"""
    data = _load_tracker()
    topic_key = topic.lower().replace(" ", "-")
    
    if topic_key in data.get("used", {}):
        count = len(data["used"][topic_key])
        del data["used"][topic_key]
        _save_tracker(data)
        logger.info(f"🗑️ Cleared {count} entries for topic '{topic_key}'")
