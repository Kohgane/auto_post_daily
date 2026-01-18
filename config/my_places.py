# -*- coding: utf-8 -*-
"""
내 저장 카페 목록 - 네이버 지도 URL에서 자동 추출 + 캐싱
"""
import os
import re
import json
import random
import logging
import requests
import hashlib
from typing import List, Dict, Optional
from pathlib import Path
from datetime import datetime, timedelta

logger = logging.getLogger("my_places")

CACHE_FILE = Path(__file__).parent / "my_places_cache.json"
CACHE_EXPIRY_DAYS = 7

NAVER_MAP_URLS = [
    "https://naver.me/xdjqIHCU", "https://naver.me/5ixzvHpH", "https://naver.me/51767ebY",
    "https://naver.me/FVSTQdo4", "https://naver.me/xExkbHLR", "https://naver.me/FPn5jiq2",
    "https://naver.me/5vcHFxAI", "https://naver.me/FQVGKBbb", "https://naver.me/F74kqY0N",
    "https://naver.me/xnh1SGYH", "https://naver.me/Fr7p3s6P", "https://naver.me/GoDXAWPT",
    "https://naver.me/GV2twnDc", "https://naver.me/GALRmKuP", "https://naver.me/5pwKE267",
    "https://naver.me/GUwSe5fu", "https://naver.me/xbA5IJDI", "https://naver.me/58Ndqpyg",
    "https://naver.me/xs3VV35H", "https://naver.me/502MzC1P", "https://naver.me/x2jAZGx1",
    "https://naver.me/57VZ8Dfs", "https://naver.me/GEXhztGc", "https://naver.me/Gj6XS86P",
    "https://naver.me/54LbHoGC", "https://naver.me/Gq8SGtor", "https://naver.me/F2ZuIto9",
    "https://naver.me/5ne4VBQy", "https://naver.me/FUhs3JMY", "https://naver.me/FY3y0zfQ",
    "https://naver.me/Gj6XHCJV", "https://naver.me/xcnBbcfr", "https://naver.me/5l7kwJq8",
    "https://naver.me/G7V4Wu61", "https://naver.me/xRhDPocG", "https://naver.me/FUhsS8iW",
    "https://naver.me/GmbMKDex", "https://naver.me/59vqq9bM", "https://naver.me/5XJI9dz3",
    "https://naver.me/5XJIhKYc", "https://naver.me/GG7tbwmc", "https://naver.me/5xjp6EUv",
    "https://naver.me/xpr3NpG8", "https://naver.me/IgJnorl6", "https://naver.me/F3TjeaCL",
    "https://naver.me/5oE5iKgA", "https://naver.me/xjgcFMgC", "https://naver.me/GQ150MMc",
    "https://naver.me/GctrgrJa", "https://naver.me/xKERev9M", "https://naver.me/G65t68Fc",
    "https://naver.me/Fmf6KN0B", "https://naver.me/GzE9RAyT", "https://naver.me/x8t7t7ju",
    "https://naver.me/FO9oxrys", "https://naver.me/52R5XmHd", "https://naver.me/IFgdaLsD",
    "https://naver.me/F6lTQZmS", "https://naver.me/FsRs9Khn", "https://naver.me/5D8IbZH2",
    "https://naver.me/Gj6XSpeu", "https://naver.me/GSDAJuE6", "https://naver.me/xDJuBUuN",
    "https://naver.me/GTnATF7X", "https://naver.me/I55abpwN", "https://naver.me/xdpFyokt",
    "https://naver.me/GHvq8OHP", "https://naver.me/5LHs03Df", "https://naver.me/59voztyl",
    "https://naver.me/FgHDzRhp", "https://naver.me/G58g0Tnb", "https://naver.me/xQeE5PUe",
    "https://naver.me/GI3JfRho", "https://naver.me/53lKPriu", "https://naver.me/FeXRvqvb",
    "https://naver.me/502MrOs9", "https://naver.me/xrSQQwCp", "https://naver.me/FsRsS1sz",
    "https://naver.me/GvcTY8Bk", "https://naver.me/FO9o7nnP", "https://naver.me/FzSZsIuk",
    "https://naver.me/GDaRQiZv", "https://naver.me/x5GoHl6k", "https://naver.me/5S9Qr6CB",
    "https://naver.me/5xjpqywt", "https://naver.me/GWeyTi1z", "https://naver.me/IgJdycNY",
    "https://naver.me/FZ2xhifC", "https://naver.me/GwpMIu9S", "https://naver.me/IItcr8QF",
    "https://naver.me/xhzCDTMJ", "https://naver.me/FPn5aNgN", "https://naver.me/FcmA3eDy",
    "https://naver.me/FEUpfyVr", "https://naver.me/FZ27nC2E", "https://naver.me/xs3Gwebs",
    "https://naver.me/FXwGOveB", "https://naver.me/5XJItD4U", "https://naver.me/xprAuEuD",
    "https://naver.me/5JpUK3Rp", "https://naver.me/xMjK7s27", "https://naver.me/xl0DJbKa",
    "https://naver.me/5xju3l0l", "https://naver.me/xk1nSZvN", "https://naver.me/5jJTzugA",
    "https://naver.me/FW6hF8IF", "https://naver.me/xs3GJ0q7", "https://naver.me/FA2x1qfQ",
    "https://naver.me/GXApENPV", "https://naver.me/5mI0JnOK", "https://naver.me/xExWG8gV",
    "https://naver.me/xAFC5A4U", "https://naver.me/I55ax17l", "https://naver.me/53lK8cXl",
    "https://naver.me/5VmQUyn3", "https://naver.me/xmxI1Zcw", "https://naver.me/FK5v7Yo0",
    "https://naver.me/GALRON6Z", "https://naver.me/G4WoMqO2", "https://naver.me/xOxHri9P",
    "https://naver.me/xl0DhtgD", "https://naver.me/xprAwkOY", "https://naver.me/GPdotunQ",
    "https://naver.me/5dud49hJ", "https://naver.me/GipByGLk", "https://naver.me/GtURWHyS",
    "https://naver.me/GSDAGCWv", "https://naver.me/Fnm09plp", "https://naver.me/GhbuNTSA",
    "https://naver.me/GvcTOl4w", "https://naver.me/xk1nojx9", "https://naver.me/GCvqI9M8",
    "https://naver.me/FQVGsqsH", "https://naver.me/Fuz5AWk2", "https://naver.me/GyYb1ppJ",
    "https://naver.me/5Rh0UqCW", "https://naver.me/GPdop8d8", "https://naver.me/GoDXIrkV",
    "https://naver.me/FG7xNEHo", "https://naver.me/xq3axA5h", "https://naver.me/G8s9EAGl",
    "https://naver.me/G58gspP8", "https://naver.me/FHlg90ky", "https://naver.me/xMjK1z42",
    "https://naver.me/GI3Jy5PS", "https://naver.me/IGJy2TLQ", "https://naver.me/x67y16q2",
    "https://naver.me/GeURwcvt", "https://naver.me/F42MadnZ", "https://naver.me/GeUR8D71",
    "https://naver.me/5iTdV93c", "https://naver.me/FXwGvoyi", "https://naver.me/FXwGVJ3Q",
    "https://naver.me/GaldvdkT", "https://naver.me/GEXhLlT8", "https://naver.me/FoENt4zo",
    "https://naver.me/Fy2mdj2f", "https://naver.me/xX75CuUw", "https://naver.me/GDa2FRe8",
    "https://naver.me/FeX22Qnd", "https://naver.me/FgHDLO1y", "https://naver.me/502MzGBZ",
    "https://naver.me/x3jFDjBB", "https://naver.me/52R5XJKO", "https://naver.me/58NdWiqj",
    "https://naver.me/FfeOzJid", "https://naver.me/x0UPwa63", "https://naver.me/FTXwUBaX",
    "https://naver.me/G58gQePh", "https://naver.me/xtgphBhS", "https://naver.me/xSFaO6sC",
    "https://naver.me/GG7tTrCu", "https://naver.me/5CW7wcJN", "https://naver.me/xeAf14cC",
    "https://naver.me/xmxIQbnq", "https://naver.me/5jJTFZ7l", "https://naver.me/IgJGoMK8",
    "https://naver.me/G65tnJRo", "https://naver.me/5wWevUhe", "https://naver.me/Gsj2JciH",
    "https://naver.me/Fy2FHdxe", "https://naver.me/xucaTCEZ", "https://naver.me/GbDFJ5AE",
    "https://naver.me/56R6OkJX", "https://naver.me/xJiBUnpH", "https://naver.me/5yPnkiTI",
    "https://naver.me/xY4siqLv", "https://naver.me/FJbWqj3H", "https://naver.me/Gxk1b1dM",
    "https://naver.me/xJiBNmm7", "https://naver.me/IgJnhsHw", "https://naver.me/5nejr0sZ",
    "https://naver.me/FcmAetB2", "https://naver.me/GWe27odO", "https://naver.me/G9r5ciRJ",
    "https://naver.me/513N4rmf", "https://naver.me/xOxHMEqI", "https://naver.me/GtURVoiv",
    "https://naver.me/GlJIDpOC",
]

AREA_KEYWORDS = {
    "강남/서초": ["강남", "서초", "신논현", "논현", "역삼", "삼성", "선릉", "청담", "압구정", "신사", "가로수길", "도곡", "대치"],
    "홍대/연남/합정": ["홍대", "연남", "합정", "망원", "상수", "연희", "서교"],
    "성수/건대": ["성수", "건대", "뚝섬", "서울숲", "성동", "자양"],
    "이태원/한남": ["이태원", "한남", "경리단길", "녹사평", "해방촌", "용산"],
    "종로/북촌/삼청": ["종로", "북촌", "삼청", "익선", "인사", "광화문", "안국", "경복궁", "서촌", "통인"],
    "을지로/명동": ["을지로", "명동", "충무로", "동대문", "신당", "중구"],
    "여의도/영등포": ["여의도", "영등포", "당산", "문래"],
    "잠실/송파": ["잠실", "송파", "석촌", "방이", "올림픽공원"],
    "마포/공덕": ["마포", "공덕", "아현", "신촌", "이대"],
    "부산":  ["부산", "해운대", "광안리", "서면", "전포", "남포", "송정", "기장"],
    "제주":  ["제주", "애월", "함덕", "중문", "서귀포", "협재", "성산"],
    "경기":  ["판교", "분당", "일산", "수원", "성남", "파주", "가평", "양평"],
    "기타": [],
}


class NaverPlaceCrawler:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept-Language": "ko-KR,ko;q=0.9",
        })
    
    def extract_place_info(self, short_url: str) -> Optional[Dict]:
        try:
            resp = self.session.get(short_url, allow_redirects=True, timeout=10)
            final_url = resp.url
            html = resp.text
            
            place_info = {
                "short_url": short_url,
                "full_url": final_url,
                "name": None,
                "address": None,
                "area": "기타",
                "image":  None,
                "tags": [],
            }
            
            title_match = re.search(r'<meta property="og:title" content="([^"]+)"', html)
            if title_match: 
                title = title_match.group(1)
                if " :  " in title: 
                    place_info["name"] = title.split(" : ")[0].strip()
                elif " - " in title: 
                    place_info["name"] = title.split(" - ")[0].strip()
                else: 
                    place_info["name"] = title.strip()
            
            desc_match = re.search(r'<meta property="og: description" content="([^"]+)"', html)
            if desc_match: 
                desc = desc_match.group(1)
                place_info["description"] = desc
                for pattern in [r'(서울[^\s,]+)', r'(부산[^\s,]+)', r'(제주[^\s,]+)', r'(경기[^\s,]+)']:
                    addr_match = re.search(pattern, desc)
                    if addr_match: 
                        place_info["address"] = addr_match.group(1)
                        break
            
            img_match = re.search(r'<meta property="og:image" content="([^"]+)"', html)
            if img_match:
                place_info["image"] = img_match.group(1)
            
            place_info["area"] = self._classify_area(
                place_info.get("name", ""),
                place_info.get("address", ""),
                place_info.get("description", "")
            )
            place_info["tags"] = self._generate_tags(place_info)
            
            return place_info if place_info.get("name") else None
        except Exception as e: 
            logger.warning(f"Failed:  {short_url}:  {e}")
            return None
    
    def _classify_area(self, name: str, address:  str, description: str) -> str:
        combined = f"{name} {address} {description}".lower()
        for area, keywords in AREA_KEYWORDS.items():
            for kw in keywords: 
                if kw.lower() in combined:
                    return area
        return "기타"
    
    def _generate_tags(self, place_info: Dict) -> List[str]:
        tags = []
        combined = f"{place_info.get('name', '')} {place_info.get('description', '')}".lower()
        
        if any(kw in combined for kw in ["스페셜티", "specialty"]):
            tags.append("스페셜티")
        if any(kw in combined for kw in ["로스터리", "roastery"]):
            tags.append("로스터리")
        if any(kw in combined for kw in ["브런치", "brunch", "베이커리"]):
            tags.append("브런치")
        if any(kw in combined for kw in ["디저트", "dessert", "케이크"]):
            tags.append("디저트")
        if any(kw in combined for kw in ["뷰", "view", "루프탑"]):
            tags.append("뷰맛집")
        
        area = place_info.get("area", "")
        if area and area != "기타": 
            tags.append(area.split("/")[0])
        
        if not tags:
            tags.append("카페")
        
        return tags[: 4]


class CafeManager:
    def __init__(self):
        self.cafes = []
        self.cafes_by_area = {}
        self._load_cache()
    
    def _load_cache(self):
        if CACHE_FILE. exists():
            try:
                with open(CACHE_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                cache_time = datetime.fromisoformat(data.get("cached_at", "2000-01-01"))
                if datetime. now() - cache_time < timedelta(days=CACHE_EXPIRY_DAYS):
                    self.cafes = data.get("cafes", [])
                    self._organize_by_area()
                    logger.info(f"Loaded {len(self.cafes)} cafes from cache")
                    return
            except: 
                pass
        self._crawl_all_places()
    
    def _crawl_all_places(self):
        logger.info(f"Crawling {len(NAVER_MAP_URLS)} URLs...")
        crawler = NaverPlaceCrawler()
        self.cafes = []
        
        for i, url in enumerate(NAVER_MAP_URLS):
            try:
                place = crawler.extract_place_info(url)
                if place: 
                    self. cafes.append(place)
                if (i + 1) % 30 == 0:
                    logger.info(f"Progress: {i + 1}/{len(NAVER_MAP_URLS)}")
            except: 
                pass
        
        self._organize_by_area()
        self._save_cache()
        logger.info(f"Crawled {len(self.cafes)} cafes")
    
    def _organize_by_area(self):
        self.cafes_by_area = {}
        for cafe in self.cafes:
            area = cafe.get("area", "기타")
            if area not in self.cafes_by_area:
                self.cafes_by_area[area] = []
            self.cafes_by_area[area].append(cafe)
    
    def _save_cache(self):
        try:
            data = {"cached_at": datetime. now().isoformat(), "cafes": self.cafes}
            with open(CACHE_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except:
            pass
    
    def get_all_cafes(self) -> List[Dict]:
        return self.cafes.copy()
    
    def get_cafes_by_area(self, area: str) -> List[Dict]:
        return self.cafes_by_area.get(area, []).copy()
    
    def get_random_cafes(self, count: int = 6) -> List[Dict]:
        if not self.cafes:
            return []
        cafes = self.cafes.copy()
        random.shuffle(cafes)
        return cafes[:min(count, len(cafes))]
    
    def get_areas(self) -> List[str]:
        return list(self.cafes_by_area.keys())
    
    def get_cafe_count(self) -> int:
        return len(self.cafes)


_manager:  Optional[CafeManager] = None

def _get_manager() -> CafeManager:
    global _manager
    if _manager is None: 
        _manager = CafeManager()
    return _manager

def get_all_cafes() -> List[Dict]: 
    return _get_manager().get_all_cafes()

def get_cafes_by_area(area: str) -> List[Dict]: 
    return _get_manager().get_cafes_by_area(area)

def get_random_cafes(count: int = 6) -> List[Dict]: 
    return _get_manager().get_random_cafes(count)

def get_areas() -> List[str]:
    return _get_manager().get_areas()

def get_cafe_count() -> int:
    return _get_manager().get_cafe_count()

def get_cafe_urls() -> List[str]: 
    return NAVER_MAP_URLS.copy()
