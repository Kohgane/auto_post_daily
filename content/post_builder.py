# -*- coding: utf-8 -*-
"""
포스트 빌더 - 완성본 (들여쓰기 수정)
"""
import os
import random
import logging
import hashlib
from datetime import datetime
from typing import List, Dict, Tuple
from urllib.parse import quote_plus

logger = logging.getLogger("post_builder")


def safe_translate(text: str) -> str:
    if not text or len(text.strip()) < 10:
        return text
    try:
        from services.translator import translate_text
        result = translate_text(text, "ko")
        return result if result and result != text else text
    except: 
        return text


TOPIC_COUPANG_KEYWORDS = {
    "self-improvement": "자기계발",
    "k-beauty": "K뷰티 화장품",
    "k-cafe": "카페 용품",
    "fashion": "패션",
    "book": "베스트셀러 도서",
    "music": "음악 앨범",
    "movie":  "영화 굿즈",
    "blockchain": "비트코인 투자",
    "economy": "재테크 경제",
    "it-tech": "IT 가젯",
    "coffee": "원두 커피",
    "photo": "카메라 장비",
    "travel": "여행 용품",
    "living": "인테리어 홈데코",
    "health": "건강 영양제",
}

MAP_TOPICS = ["k-cafe", "coffee", "travel"]


class PostBuilder:
    def __init__(self, topic: str, articles: List[Dict], products: List[Dict]):
        self.topic = topic
        self.articles = articles or []
        self.products = products or []
        self.ai_images = []
        self.featured_image = ""
        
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
    
    def _analyze_articles(self):
        try:
            from config.topics import (
                extract_brands_from_text,
                extract_detailed_product,
                detect_gender_from_text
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
    
    def _get_article_search_keywords(self, article_index: int) -> Tuple[str, str]:
        brand_info = self._article_brands.get(article_index)
        product = self._article_products.get(article_index, "")
        gender = self._article_genders.get(article_index, "")
        
        parts_ko = []
        parts_en = []
        
        if brand_info:
            brand_en, brand_ko, _ = brand_info
            parts_ko.append(brand_ko)
            parts_en.append(brand_en.title())
        
        if product: 
            parts_ko.append(product)
            parts_en.append(product)
        elif gender and gender != "unisex":
            gender_ko = "남성" if gender == "men" else "여성"
            parts_ko.append(f"{gender_ko} 패션")
            parts_en.append(f"{gender}'s fashion")
        
        if parts_ko:
            return " ".join(parts_ko), " ".join(parts_en)
        
        return self._get_topic_korean(), self.topic.replace("-", " ").title()
    
        def _get_article_product_link(self, article_index: int, use_amazon: bool = False) -> Tuple[str, str, str, str]:
        """기사 기반 상품 링크 - 다양한 검색어"""
        
        # 주제별 다양한 검색어 (한글, 영문)
        TOPIC_SEARCH_KEYWORDS = {
            "blockchain": [
                ("비트코인 지갑", "Bitcoin Wallet"),
                ("이더리움 투자", "Ethereum Investment"),
                ("암호화폐 거래소", "Crypto Exchange"),
                ("하드웨어 월렛", "Hardware Wallet"),
                ("블록체인 서적", "Blockchain Books"),
                ("NFT 아트", "NFT Art"),
                ("디파이 가이드", "DeFi Guide"),
                ("코인 분석 도구", "Crypto Analysis Tools"),
                ("채굴기 장비", "Mining Equipment"),
                ("비트코인 도서", "Bitcoin Book"),
                ("암호화폐 뉴스레터", "Crypto Newsletter"),
                ("웹3 입문서", "Web3 Guide"),
            ],
            "economy": [
                ("주식 투자 입문", "Stock Investing Book"),
                ("부동산 재테크", "Real Estate Guide"),
                ("펀드 가이드북", "Fund Investment Guide"),
                ("경제 도서", "Economics Book"),
                ("금융 계획 수첩", "Financial Planner"),
                ("ETF 투자 가이드", "ETF Investment Guide"),
                ("재테크 다이어리", "Finance Diary"),
                ("투자 분석 도구", "Investment Tools"),
                ("경제 신문 구독", "Economic News"),
                ("주식 차트북", "Stock Chart Book"),
                ("부의 추월차선", "Wealth Building"),
                ("돈의 심리학", "Money Psychology"),
            ],
            "it-tech": [
                ("최신 스마트폰", "Latest Smartphone"),
                ("노트북 추천", "Best Laptop"),
                ("무선 이어폰", "Wireless Earbuds"),
                ("스마트워치", "Smart Watch"),
                ("태블릿 PC", "Tablet PC"),
                ("게이밍 기어", "Gaming Gear"),
                ("USB 허브", "USB Hub"),
                ("모니터 암", "Monitor Arm"),
                ("기계식 키보드", "Mechanical Keyboard"),
                ("웹캠", "Webcam"),
                ("외장 SSD", "External SSD"),
                ("충전기", "Fast Charger"),
            ],
            "movie": [
                ("영화 포스터", "Movie Poster"),
                ("블루레이 컬렉션", "Blu-ray Collection"),
                ("홈시어터", "Home Theater"),
                ("프로젝터", "Projector"),
                ("팝콘 메이커", "Popcorn Maker"),
                ("영화 굿즈", "Movie Merchandise"),
                ("사운드바", "Soundbar"),
                ("넷플릭스 굿즈", "Netflix Merch"),
                ("영화 대본집", "Movie Script Book"),
                ("시네마 조명", "Cinema Lighting"),
                ("영화 OST", "Movie OST"),
                ("감독판 DVD", "Director Cut DVD"),
            ],
            "music": [
                ("프리미엄 헤드폰", "Premium Headphones"),
                ("블루투스 스피커", "Bluetooth Speaker"),
                ("LP 턴테이블", "Vinyl Turntable"),
                ("음악 앨범 CD", "Music Album CD"),
                ("USB 마이크", "USB Microphone"),
                ("오디오 믹서", "Audio Mixer"),
                ("이어폰 케이스", "Earphone Case"),
                ("뮤직 스탠드", "Music Stand"),
                ("기타 튜너", "Guitar Tuner"),
                ("미디 키보드", "MIDI Keyboard"),
                ("보컬 녹음기", "Vocal Recorder"),
                ("음향 장비", "Audio Equipment"),
            ],
            "fashion": [
                ("명품 가방", "Designer Bag"),
                ("스니커즈", "Sneakers"),
                ("향수", "Perfume"),
                ("선글라스", "Sunglasses"),
                ("시계", "Watch"),
                ("지갑", "Wallet"),
                ("벨트", "Belt"),
                ("스카프", "Scarf"),
                ("모자", "Hat"),
                ("주얼리", "Jewelry"),
                ("넥타이", "Necktie"),
                ("가죽 재킷", "Leather Jacket"),
            ],
        }
        
        topic_key = self.topic.lower().replace(" ", "-")
        keywords_list = TOPIC_SEARCH_KEYWORDS.get(topic_key, [])
        
        # 기사 인덱스에 따라 다른 검색어 선택
        if keywords_list:
            keyword_ko, keyword_en = keywords_list[article_index % len(keywords_list)]
        else:
            # 기본 폴백
            keyword_ko, keyword_en = self._get_article_search_keywords(article_index)
        
        if use_amazon:
            url = f"https://www.amazon.com/s?k={quote_plus(keyword_en)}"
            return url, "Amazon", keyword_ko, keyword_en
        else:
            url = f"https://www.coupang.com/np/search?q={quote_plus(keyword_ko)}"
            return url, "쿠팡", keyword_ko, keyword_en
    
    def _get_topic_korean(self) -> str:
        if self._topic_ko:
            return self._topic_ko
        topic_key = self.topic.lower().replace(" ", "-")
        if topic_key in TOPIC_COUPANG_KEYWORDS: 
            self._topic_ko = TOPIC_COUPANG_KEYWORDS[topic_key]
        else:
            self._topic_ko = safe_translate(self.topic.replace("-", " ").title())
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
                    if not self.featured_image:
                        self.featured_image = img
            self._article_images[i] = {
                "images": images,
                "source_url": art.get("url", ""),
                "domain": art.get("domain", ""),
            }
    
    def set_ai_images(self, images: List[str]):
        self.ai_images = [img for img in (images or []) if img and str(img).startswith("http")]
        if not self.featured_image and self.ai_images:
            self.featured_image = self.ai_images[0]
    
    def get_featured_image(self) -> str:
        if self.featured_image:
            return self.featured_image
        if self.ai_images:
            return self.ai_images[0]
        color = hashlib.md5(self.topic.encode()).hexdigest()[:6]
        return f"https://via.placeholder.com/1200x630/{color}/FFFFFF?text={quote_plus(self.topic)}"
    
    def _get_article_image(self, idx: int, img_idx: int = 0) -> Dict:
        if idx in self._article_images:
            images = self._article_images[idx]["images"]
            if img_idx < len(images):
                return {"url": images[img_idx], "source_url": self._article_images[idx]["source_url"]}
        if self.ai_images:
            return {"url": self.ai_images[idx % len(self.ai_images)], "source_url": ""}
        color = hashlib.md5(f"{self.topic}{idx}".encode()).hexdigest()[:6]
        return {"url": f"https://via.placeholder.com/800x450/{color}/FFFFFF? text=Image", "source_url": ""}
    
    def _get_ai_image(self, idx: int) -> str:
        if idx < len(self.ai_images):
            return self.ai_images[idx]
        color = hashlib.md5(f"ai{idx}".encode()).hexdigest()[:6]
        return f"https://via.placeholder.com/800x450/{color}/FFFFFF?text=AI"
    
    def _get_product_link(self, keyword: str, use_amazon: bool = False) -> Tuple[str, str]: 
        if use_amazon:
            return f"https://www.amazon.com/s?k={quote_plus(keyword or self.topic)}", "Amazon"
        kw_ko = TOPIC_COUPANG_KEYWORDS.get(self.topic.lower().replace(" ", "-"), self._get_topic_korean())
        return f"https://www.coupang.com/np/search?q={quote_plus(kw_ko)}", "쿠팡"
    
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
        self._generate_conclusion()
        
        if self.articles and self.articles[0].get("title"):
            title_en = str(self.articles[0]["title"])[:70]
        else:
            sents = self._split_sentences(self._conclusion_en)
            if sents and len(sents[0]) > 15:
                words = sents[0].split()
                title_en = " ".join(words[:10]).rstrip(".,;:-")
            else:
                title_en = self.topic.replace("-", " ").title()
        
        title_ko = safe_translate(title_en)
        return title_en, title_ko if title_ko != title_en else self._get_topic_korean()
    
    def _get_brand_badge(self, article_index: int) -> str:
        brand_info = self._article_brands.get(article_index)
        product = self._article_products.get(article_index, "")
        gender = self._article_genders.get(article_index, "")
        
        badges = []
        
        if brand_info:
            _, brand_ko, _ = brand_info
            badges.append(f'<span style="background:#1a1a2e;color:#fff;padding:4px 10px;border-radius:6px;font-size:12px;margin-right:6px;">🏷️ {brand_ko}</span>')
        
        if product:
            badges.append(f'<span style="background:#fff3e0;color:#e65100;padding:4px 10px;border-radius:6px;font-size:12px;margin-right:6px;">📦 {product}</span>')
        elif gender and gender != "unisex":
            gender_label = "👨 남성" if gender == "men" else "👩 여성"
            badges.append(f'<span style="background:#e3f2fd;color:#1565c0;padding:4px 10px;border-radius:6px;font-size:12px;">{gender_label}</span>')
        
        return "".join(badges)
    
    def _build_movie_section(self) -> str:
        """내 영화 리스트 섹션"""
        topic_key = self.topic.lower().replace(" ", "-")
        if "movie" not in topic_key and "film" not in topic_key: 
            return ""
        
        try:
            from config.my_movies import get_random_movies, get_movie_count
            movies = get_random_movies(6)
            total = get_movie_count()
        except Exception as e:
            logger.warning(f"Failed to load movies: {e}")
            return ""
        
        if not movies:
            return ""
        
        cards = []
        for movie in movies:
            title = movie.get("title", "")
            year = movie.get("year", "")
            rating = movie.get("rating", 0)
            poster = movie.get("poster") or self._get_ai_image(0)
            overview = movie.get("overview", "")[:150]
            tmdb_url = movie.get("tmdb_url", "#")
            
            stars = "⭐" * int(rating / 2) if rating else ""
            
            cards.append(f'''
<div style="border: 1px solid #e0e0e0;border-radius:16px;overflow:hidden;flex:1;min-width:280px;max-width:350px;background:white;box-shadow:0 2px 8px rgba(0,0,0,0.08);">
  <a href="{tmdb_url}" target="_blank" rel="noopener noreferrer" style="display:block;">
    <img src="{poster}" alt="{title}" style="width: 100%;height:400px;object-fit:cover;">
  </a>
  <div style="padding:16px;">
    <h3 style="margin:0 0 6px 0;font-size:17px;color:#333;">{title}</h3>
    <p style="margin:0 0 8px 0;font-size:13px;color:#888;">📅 {year} {stars} {rating:.1f}/10</p>
    <p style="margin:0 0 12px 0;font-size:14px;color:#555;line-height:1.5;">{overview}...</p>
    <a href="{tmdb_url}" target="_blank" rel="noopener noreferrer" style="display: block;text-align:center;background:#E50914;color:white;padding: 10px;border-radius:8px;text-decoration:none;font-size:14px;font-weight:bold;">🎬 자세히 보기</a>
  </div>
</div>''')
        
        return f'''
<section style="margin:50px 0;padding:32px;background: linear-gradient(135deg,#1a1a2e 0%,#16213e 100%);border-radius:20px;">
  <h2 style="font-size:24px;text-align:center;margin-bottom:8px;color:#fff;">🎬 My Movie List</h2>
  <p style="text-align:center;color:#ccc;margin-bottom:8px;font-size:18px;">내가 본 영화</p>
  <p style="text-align:center;color:#888;margin-bottom:28px;font-size:14px;">총 {total}개 영화 중 랜덤 추천</p>
  <div style="display:flex;flex-wrap:wrap;gap:20px;justify-content:center;">{"".join(cards)}</div>
</section>'''
    
    def _build_music_section(self) -> str:
        """내 음악 리스트 섹션"""
        topic_key = self.topic.lower().replace(" ", "-")
        if "music" not in topic_key and "song" not in topic_key:
            return ""
        
        try:
            from config.my_music import get_random_tracks, get_track_count
            tracks = get_random_tracks(6)
            total = get_track_count()
        except Exception as e:
            logger.warning(f"Failed to load music: {e}")
            return ""
        
        if not tracks:
            return ""
        
        cards = []
        for track in tracks: 
            title = track.get("title", "")[:50]
            artist = track.get("artist", "") or track.get("channel", "")
            thumbnail = track.get("thumbnail") or self._get_ai_image(0)
            url = track.get("url", "#")
            embed_url = track.get("embed_url", "")
            
            cards.append(f'''
<div style="border:1px solid #e0e0e0;border-radius:16px;overflow:hidden;flex:1;min-width:300px;max-width:400px;background:white;box-shadow:0 2px 8px rgba(0,0,0,0.08);">
  <div style="position:relative;padding-bottom:56.25%;height:0;overflow:hidden;">
    <iframe src="{embed_url}" style="position:absolute;top:0;left:0;width:100%;height:100%;border:0;" allow="accelerometer;autoplay;clipboard-write;encrypted-media;gyroscope;picture-in-picture" allowfullscreen loading="lazy"></iframe>
  </div>
  <div style="padding:16px;">
    <h3 style="margin:0 0 6px 0;font-size:16px;color:#333;line-height:1.4;">{title}</h3>
    <p style="margin:0 0 12px 0;font-size: 13px;color:#888;">🎤 {artist}</p>
    <a href="{url}" target="_blank" rel="noopener noreferrer" style="display:block;text-align:center;background:#FF0000;color:white;padding: 10px;border-radius:8px;text-decoration:none;font-size:14px;font-weight:bold;">▶️ YouTube에서 보기</a>
  </div>
</div>''')
        
        return f'''
<section style="margin:50px 0;padding:32px;background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);border-radius:20px;">
  <h2 style="font-size:24px;text-align: center;margin-bottom:8px;color:#fff;">🎵 My Playlist</h2>
  <p style="text-align:center;color:#ddd;margin-bottom:8px;font-size:18px;">내 플레이리스트</p>
  <p style="text-align:center;color:#bbb;margin-bottom:28px;font-size:14px;">총 {total}곡 중 랜덤 추천</p>
  <div style="display:flex;flex-wrap:wrap;gap: 20px;justify-content:center;">{"".join(cards)}</div>
</section>'''
    
    def _build_hero_section(self) -> str:
        img = self._get_article_image(0, 0)
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = self._get_topic_korean()
        source_url = img.get("source_url", "") or "#"
        brand_badge = self._get_brand_badge(0)
        
        return f'''
<div style="position:relative;margin-bottom:35px;">
  <a href="{source_url}" target="_blank" rel="noopener noreferrer" style="display: block;">
    <img src="{img['url']}" alt="{topic_name}" style="width:100%;height:500px;object-fit:cover;border-radius:20px;box-shadow:0 6px 25px rgba(0,0,0,0.15);">
  </a>
  <div style="position:absolute;bottom:30px;left:30px;background:rgba(0,0,0,0.85);color:white;padding:22px 32px;border-radius:14px;max-width:85%;">
    {f'<div style="margin-bottom:12px;">{brand_badge}</div>' if brand_badge else ''}
    <h1 style="margin:0;font-size:30px;line-height:1.3;">{topic_name}</h1>
    <p style="margin: 10px 0 0 0;font-size:17px;opacity:0.9;">{topic_ko}</p>
  </div>
</div>'''
    
    def _build_intro(self) -> str:
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = self._get_topic_korean()
        count = len(self.articles)
        
        all_brands = [self._article_brands.get(i) for i in range(len(self.articles)) if self._article_brands.get(i)]
        brand_summary = ""
        if all_brands: 
            unique_brands = list(set([b[1] for b in all_brands]))[:5]
            brand_summary = f"<br>🏷️ 브랜드: {', '.join(unique_brands)}"
        
        intro_en = f"Welcome! Today's {topic_name} digest brings you {count} curated articles."
        intro_ko = safe_translate(intro_en)
        
        highlights = "<br>".join([f"✦ {str(a.get('title', ''))[:70]}" for a in self.articles[:6] if a.get('title')]) or f"✦ {topic_name} 최신 업데이트"
        
        return f'''
<div style="background:linear-gradient(135deg,#f8f9fa 0%,#e9ecef 100%);padding:32px;border-radius:20px;margin-bottom:40px;">
  <h2 style="margin-top:0;color:#222;font-size:26px;margin-bottom:24px;">📌 {topic_name} Daily Digest</h2>
  <div style="background:white;padding:22px;border-radius:14px;margin-bottom:20px;">
    <p style="font-size:16px;line-height:2.0;color:#333;margin: 0;">{intro_en}</p>
  </div>
  <div style="background:linear-gradient(135deg,#e3f2fd 0%,#bbdefb 100%);padding:20px 24px;border-radius:12px;border-left:5px solid #1976D2;margin-bottom:20px;">
    <p style="font-size:15px;line-height:1.9;color:#333;margin:0;">💬 {intro_ko}</p>
  </div>
  <div style="background:white;padding:22px;border-radius:14px;">
    <p style="font-size:14px;color:#555;margin:0 0 14px 0;font-weight:bold;">📰 Today ({count} articles){brand_summary}</p>
    <div style="font-size:15px;line-height:2.1;color:#444;">{highlights}</div>
  </div>
</div>'''
    
    def _build_toc(self) -> str:
        if len(self.articles) < 3:
            return ""
        items = []
        for i, a in enumerate(self.articles[:12]):
            if a.get("title"):
                badge = self._get_brand_badge(i)
                items.append(f'<li style="margin-bottom:12px;"><a href="#section-{i+1}" style="color:#1976D2;text-decoration:underline;font-size:15px;">{str(a.get("title", ""))[:60]}</a> {badge}</li>')
        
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
    
    def _build_article_sections(self) -> str:
        if not self.articles:
            return self._build_no_content_message()
        
        sections = []
        for i, art in enumerate(self.articles[:12]):
            title = str(art.get("title", f"Section {i+1}"))
            text_en = self._clean_text(art.get("text", "") or art.get("description", ""))
            source_url = art.get("url", "") or "#"
            domain = art.get("domain", "Source")
            
            # ===== 본문이 짧으면 확장 =====
            if len(text_en) < 500:
                text_en = self._expand_content(title, text_en, domain)
            
            brand_badge = self._get_brand_badge(i)
            
            # 영문 본문 문단 생성
            paragraphs = []
            current = []
            for sent in self._split_sentences(text_en):
                current.append(sent)
                if len(" ".join(current)) > 200:
                    paragraphs.append(" ".join(current))
                    current = []
            if current:
                paragraphs.append(" ".join(current))
            
            if not paragraphs:
                paragraphs = [text_en]
            
            para_html = "".join([
                f'<p style="font-size:16px;line-height:2.1;color:#333;margin-bottom:20px;text-align:justify;">{p}</p>'
                for p in paragraphs if len(p) > 15
            ])
            
            if not para_html:
                para_html = f'<p style="font-size:16px;line-height:2.1;color:#333;margin-bottom:20px;">Discover more about {title} by clicking the source link below.</p>'
            
            # 한글 번역
            full_text_for_translate = " ".join(paragraphs)
            text_chunks = [full_text_for_translate[j:j+2000] for j in range(0, len(full_text_for_translate), 2000)]
            
            translated_chunks = []
            for chunk in text_chunks[:4]: 
                translated = safe_translate(chunk)
                if translated and translated != chunk:
                    translated_chunks.append(translated)
            
            text_ko = " ".join(translated_chunks) if translated_chunks else self._expand_content_ko(title)
            
            ko_sentences = self._split_sentences(text_ko)
            ko_paragraphs = []
            ko_current = []
            for sent in ko_sentences:
                ko_current.append(sent)
                if len("".join(ko_current)) > 150:
                    ko_paragraphs.append(" ".join(ko_current))
                    ko_current = []
            if ko_current:
                ko_paragraphs.append(" ".join(ko_current))
            
            ko_para_html = "".join([
                f'<p style="font-size:15px;line-height:2.0;color:#333;margin-bottom:18px;">{p}</p>'
                for p in ko_paragraphs if len(p) > 10
            ])
            
            if not ko_para_html:
                ko_para_html = f'<p style="font-size:15px;line-height:2.0;color:#333;margin-bottom:18px;">{text_ko}</p>'
            
            img = self._get_article_image(i, 0)
            use_amazon = (i % 2 == 1)
            product_url, store, keyword_ko, keyword_en = self._get_article_product_link(i, use_amazon)
            btn_color = "#FF9900" if use_amazon else "#E4002B"
            
            sections.append(f'''
<section id="section-{i+1}" style="margin-bottom:60px;padding-bottom:40px;border-bottom:3px solid #e8e8e8;">
  <h2 style="font-size:24px;color:#222;border-left:6px solid #1976D2;padding-left:20px;margin-bottom:20px;line-height:1.4;">{title}</h2>
  {f'<div style="margin-bottom:20px;">{brand_badge}</div>' if brand_badge else ''}
  
  <figure style="margin: 28px 0;text-align:center;">
    <a href="{source_url}" target="_blank" rel="noopener noreferrer">
      <img src="{img['url']}" alt="{title[:50]}" style="width:100%;height:400px;object-fit:cover;border-radius:16px;box-shadow:0 4px 18px rgba(0,0,0,0.12);">
    </a>
    <figcaption style="font-size:13px;color:#666;margin-top:12px;">📎 Click to read full article at {domain}</figcaption>
  </figure>
  
  <div style="margin: 28px 0;">
    <p style="font-size:12px;color:#1976D2;margin: 0 0 16px 0;font-weight:bold;">📖 Original Article (English)</p>
    {para_html}
  </div>
  
  <div style="background: linear-gradient(135deg,#e8f5e9 0%,#c8e6c9 100%);border-left:6px solid #4CAF50;padding:24px 28px;margin:28px 0;border-radius: 0 16px 16px 0;">
    <p style="font-size:13px;color:#2E7D32;margin:0 0 16px 0;font-weight: bold;">💬 한글 번역 (Korean Translation)</p>
    {ko_para_html}
  </div>
  
  <div style="background:linear-gradient(135deg,#fff8e1 0%,#ffecb3 100%);border-radius:12px;padding:20px;margin:24px 0;">
    <p style="margin:0 0 6px 0;font-size:12px;color:#666;">🛍️ Related Products: {keyword_ko}</p>
    <p style="margin:0 0 12px 0;font-size:14px;color:#333;font-weight:bold;">{keyword_en}</p>
    <a href="{product_url}" target="_blank" rel="noopener noreferrer nofollow" style="display:inline-block;background:{btn_color};color:white;padding:12px 24px;border-radius:8px;text-decoration:none;font-size:14px;font-weight: bold;">🛒 Shop on {store}</a>
  </div>
  
  <p style="font-size:13px;color:#777;margin-top:24px;padding-top:18px;border-top:2px solid #e0e0e0;">📎 Source: <a href="{source_url}" target="_blank" rel="noopener" style="color:#1976D2;text-decoration:underline;">{domain}</a></p>
</section>''')
        
        return "\n".join(sections) if sections else self._build_no_content_message()
    
    def _expand_content(self, title: str, original: str, domain: str) -> str:
        """짧은 본문을 확장 - 원본 기반"""
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = self._get_topic_korean()
        
        # 원본이 있으면 그것을 기반으로 확장
        if original and len(original) > 50:
            # 원본 문장들을 추출
            sentences = self._split_sentences(original)
            
            # 각 문장에 맥락 추가
            expanded_parts = []
            for i, sent in enumerate(sentences):
                expanded_parts.append(sent)
                # 2-3문장마다 연결 문구 추가
                if i > 0 and i % 2 == 0 and i < len(sentences) - 1:
                    connectors = [
                        f"This development is significant for the {topic_name} industry.",
                        "Industry observers note the importance of these changes.",
                        "The implications extend across the broader market.",
                        "Experts continue to monitor these developments closely.",
                    ]
                    expanded_parts.append(connectors[i % len(connectors)])
            
            expanded = " ".join(expanded_parts)
            
            # 결론 추가
            expanded += f" For the complete analysis and additional context, visit the original article at {domain}."
            expanded += f" Understanding these {topic_name} developments helps inform strategic decisions in this evolving space."
            
            return expanded
        
        # 원본이 없거나 너무 짧으면 제목 기반으로 생성
        return f"""This article from {domain} covers: {title}.  

The {topic_name} sector continues to evolve with new developments emerging regularly. This story highlights important trends and changes shaping the industry.

For comprehensive coverage and expert analysis, we recommend visiting the original source at {domain}. The full article provides detailed insights and additional context on this topic.

Key aspects of {topic_name} include market dynamics, technological innovations, and strategic developments by major participants. Stay informed with the latest updates in this rapidly changing landscape."""
    
    def _expand_content_ko(self, title: str) -> str:
        """한글 확장 콘텐츠 - 주제 기반"""
        topic_ko = self._get_topic_korean()
        
        return f"""이 기사는 {topic_ko} 분야의 주요 발전 사항을 다루고 있습니다: {title}

{topic_ko} 산업은 지속적으로 발전하며 새로운 동향이 등장하고 있습니다. 이 기사는 업계를 형성하는 중요한 트렌드와 변화를 조명합니다.

포괄적인 분석과 전문가 의견을 위해 원본 기사를 방문하시기 바랍니다. 전체 기사에서는 이 주제에 대한 상세한 인사이트와 추가적인 맥락을 제공합니다. 

{topic_ko}의 주요 측면에는 시장 역학, 기술 혁신, 주요 참여자들의 전략적 발전이 포함됩니다."""
    
    def _build_no_content_message(self) -> str:
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = self._get_topic_korean()
        
        ai_gallery = ""
        if self.ai_images:
            imgs = "".join([
                f'<div style="flex:1;min-width:280px;max-width:400px;margin:10px;"><img src="{img}" alt="{topic_name} {i+1}" style="width: 100%;height:220px;object-fit:cover;border-radius:14px;box-shadow:0 3px 12px rgba(0,0,0,0.15);" onerror="this.style.display=\'none\'"><p style="text-align:center;font-size:13px;color:#666;margin-top:10px;">🎨 {topic_name} #{i+1}</p></div>'
                for i, img in enumerate(self.ai_images[:6])
            ])
            ai_gallery = f'<div style="margin:35px 0;"><h3 style="text-align:center;color:#444;font-size:22px;margin-bottom:25px;">🎨 AI Generated Images</h3><div style="display:flex;flex-wrap:wrap;justify-content:center;gap:20px;">{imgs}</div></div>'
        
        link_coupang, _ = self._get_product_link("", False)
        link_amazon, _ = self._get_product_link(topic_name, True)
        
        return f'''
<section style="padding:50px 30px;background:linear-gradient(135deg,#f5f5f5 0%,#e8e8e8 100%);border-radius:20px;margin: 40px 0;">
  <h2 style="text-align:center;color:#444;font-size:28px;margin-bottom:15px;">🔥 {topic_name}</h2>
  <h3 style="text-align:center;color:#666;font-size:20px;margin-bottom:30px;">{topic_ko}</h3>
  <p style="text-align:center;color:#666;font-size:16px;margin:20px auto;max-width:600px;">
    We're curating the best {topic_name.lower()} content for you. Check out AI visuals and products below! 
  </p>
  <p style="text-align:center;color:#888;font-size:14px;margin-bottom:30px;">
    최고의 {topic_ko} 콘텐츠를 준비 중입니다. AI 이미지와 관련 제품을 확인해보세요!
  </p>
  {ai_gallery}
  <div style="text-align:center;margin-top:35px;">
    <a href="{link_coupang}" target="_blank" rel="noopener noreferrer nofollow" style="display:inline-block;background:#E4002B;color:white;padding:16px 32px;border-radius:10px;text-decoration:none;margin:10px;font-size:16px;font-weight:bold;">🛒 쿠팡에서 보기</a>
    <a href="{link_amazon}" target="_blank" rel="noopener noreferrer nofollow" style="display:inline-block;background:#FF9900;color:white;padding:16px 32px;border-radius:10px;text-decoration:none;margin: 10px;font-size:16px;font-weight:bold;">🛒 Amazon</a>
  </div>
</section>'''
    
        def _build_product_section(self) -> str:
        topic_name = self.topic.replace("-", " ").title()
        topic_ko = self._get_topic_korean()
        
        # 주제별 다양한 검색어 목록
        TOPIC_KEYWORDS = {
            "blockchain": [
                ("비트코인", "Bitcoin"),
                ("이더리움", "Ethereum"),
                ("암호화폐 지갑", "Crypto Wallet"),
                ("하드웨어 월렛", "Hardware Wallet"),
                ("블록체인 책", "Blockchain Book"),
                ("코인 투자", "Crypto Trading"),
            ],
            "economy": [
                ("재테크 도서", "Finance Book"),
                ("주식 투자", "Stock Trading"),
                ("경제 신문", "Economy Magazine"),
                ("금융 계산기", "Financial Calculator"),
                ("투자 일지", "Investment Journal"),
                ("ETF 가이드", "ETF Guide"),
            ],
            "it-tech": [
                ("스마트워치", "Smart Watch"),
                ("무선 이어폰", "Wireless Earbuds"),
                ("노트북 거치대", "Laptop Stand"),
                ("USB 허브", "USB Hub"),
                ("기계식 키보드", "Mechanical Keyboard"),
                ("모니터 암", "Monitor Arm"),
            ],
            "movie": [
                ("영화 포스터", "Movie Poster"),
                ("블루레이", "Blu-ray"),
                ("홈시어터", "Home Theater"),
                ("프로젝터", "Projector"),
                ("팝콘 메이커", "Popcorn Maker"),
                ("영화 굿즈", "Movie Merchandise"),
            ],
            "music": [
                ("헤드폰", "Headphones"),
                ("블루투스 스피커", "Bluetooth Speaker"),
                ("LP 플레이어", "Vinyl Player"),
                ("음악 앨범", "Music Album"),
                ("마이크", "Microphone"),
                ("믹서", "Audio Mixer"),
            ],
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
        
        cards = []
        
        for i in range(min(6, len(keywords))):
            use_amazon = (i % 2 == 1)
            keyword_ko, keyword_en = keywords[i]
            
            if use_amazon:
                link = f"https://www.amazon.com/s?k={quote_plus(keyword_en)}"
                store = "Amazon"
                btn_color = "#FF9900"
            else:
                link = f"https://www.coupang.com/np/search?q={quote_plus(keyword_ko)}"
                store = "쿠팡"
                btn_color = "#E4002B"
            
            # 이미지 - AI 이미지 또는 플레이스홀더
            if i < len(self.ai_images) and self.ai_images[i] and str(self.ai_images[i]).startswith("http"):
                img = self.ai_images[i]
            else:
                # 플레이스홀더 대신 아이콘 스타일
                color = hashlib.md5(f"{keyword_ko}{i}".encode()).hexdigest()[:6]
                img = f"https://via.placeholder.com/200x160/{color}/FFFFFF?text={quote_plus(keyword_ko[:10])}"
            
            cards.append(f'''
<div style="border:1px solid #e0e0e0;border-radius:16px;padding:20px;flex:1;min-width:200px;max-width:260px;background:white;text-align:center;box-shadow:0 2px 8px rgba(0,0,0,0.08);">
  <a href="{link}" target="_blank" rel="noopener noreferrer nofollow" style="display:block;text-decoration:none;">
    <img src="{img}" alt="{keyword_ko}" style="width:100%;height:160px;object-fit:cover;border-radius:12px;margin-bottom:14px;border:1px solid #eee;" onerror="this.src='https://via.placeholder.com/200x160/f5f5f5/333333?text=Product'">
    <p style="margin:0 0 6px 0;font-size:14px;font-weight:bold;color:#333;">{keyword_en}</p>
    <p style="margin:0 0 12px 0;font-size:13px;color:#666;">{keyword_ko}</p>
  </a>
  <a href="{link}" target="_blank" rel="noopener noreferrer nofollow" style="display:inline-block;background:{btn_color};color:white;padding:10px 20px;border-radius:8px;text-decoration:none;font-size:13px;font-weight:bold;">🛒 Shop on {store}</a>
</div>''')
        
        return f'''
<section style="margin:55px 0;padding:32px;background:linear-gradient(135deg,#e3f2fd 0%,#bbdefb 100%);border-radius:20px;">
  <h2 style="font-size:24px;text-align:center;margin-bottom:14px;color:#333;">🛍️ Recommended Products / 추천 제품</h2>
  <p style="text-align:center;color:#555;margin-bottom:26px;font-size:14px;">Shop on 쿠팡 & Amazon</p>
  <div style="display:flex;flex-wrap:wrap;gap:20px;justify-content:center;">{"".join(cards)}</div>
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
        for art in self.articles[: 12]:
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
  <ul style="margin: 0;padding-left:24px;line-height:1.7;">{"".join(items)}</ul>
</section>'''
    
    def build(self) -> Tuple[str, str]:
        self._generate_conclusion()
        title_en, title_ko = self._generate_title()
        final_title = f"{title_en} / {title_ko}"
        featured_img = self.get_featured_image()
        topic_name = self.topic.replace("-", " ").title()
        
        parts = [
            self._build_hero_section(),
            self._build_intro(),
            self._build_movie_section(),
            self._build_music_section(),
            self._build_toc(),
            self._build_adsense(),
            self._build_article_sections(),
            self._build_adsense(),
            self._build_product_section(),
            self._build_adsense(),
            self._build_conclusion_section(),
            self._build_sources(),
            f'<footer style="text-align:center;padding:32px;color:#888;font-size:13px;border-top:2px solid #e0e0e0;margin-top:50px;"><p style="margin:6px 0;">AI Generated Content / AI 자동 생성</p><p style="margin:6px 0;">© {datetime.now().year} Auto Post Daily</p></footer>'
        ]
        
        html = f'''<! DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="description" content="{topic_name} - {title_en[:100]}">
  <meta property="og:title" content="{final_title[: 60]}">
  <meta property="og:description" content="{self._conclusion_en[:150]}">
  <meta property="og:image" content="{featured_img}">
  <meta property="og:type" content="article">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:image" content="{featured_img}">
  <title>{final_title}</title>
  <style>
    *{{box-sizing: border-box}}body{{margin:0;padding:0}}img{{max-width:100%;height:auto}}a{{text-decoration:none}}
    article{{max-width:1350px;width:100%;margin:0 auto;padding: 30px 40px}}
    @media(max-width:767px){{article{{padding:18px}}div[style*="display:flex"]{{flex-direction:column! important}}}}
  </style>
</head>
<body style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Arial,sans-serif;color:#333;background:#fff;">
  <article>{"".join(parts)}</article>
</body>
</html>'''
        
        return final_title, html


def build_rich_post(topic: str, articles: List[Dict], products: List[Dict], ai_images: List[str] = None) -> Tuple[str, str]:
    builder = PostBuilder(topic, articles, products)
    if ai_images:
        builder.set_ai_images(ai_images)
    return builder.build()
