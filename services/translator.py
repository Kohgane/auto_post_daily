# -*- coding: utf-8 -*-
"""
번역 서비스 - 네이버 블로그에서 말투 자동 학습
"""
import os
import re
import json
import random
import logging
import requests
from pathlib import Path
from typing import Optional, List
from datetime import datetime, timedelta

logger = logging.getLogger("translator")

# 캐시 파일
STYLE_CACHE_FILE = Path(__file__).parent.parent / "config" / "blog_style_cache.json"
CACHE_EXPIRY_DAYS = 30

# 네이버 블로그 설정
NAVER_BLOG_ID = os.getenv("NAVER_BLOG_ID", "diwlslzpdltus_88")


class BlogStyleAnalyzer:
    """네이버 블로그에서 말투 분석"""
    
    def __init__(self, blog_id: str):
        self.blog_id = blog_id
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Accept-Language": "ko-KR,ko;q=0.9",
        })
        self.style_examples: List[str] = []
        self.common_phrases: List[str] = []
        self.sentence_endings: List[str] = []
    
    def fetch_blog_posts(self, count: int = 20) -> List[str]:
        """블로그 포스트 텍스트 가져오기"""
        texts = []
        
        try: 
            # 네이버 블로그 RSS 또는 모바일 페이지에서 포스트 목록 가져오기
            list_url = f"https://m.blog.naver.com/api/blogs/{self.blog_id}/post-list? categoryNo=0&itemCount={count}"
            
            resp = self.session.get(list_url, timeout=15)
            if resp.status_code == 200:
                data = resp.json()
                post_list = data.get("result", {}).get("postList", [])
                
                for post in post_list[: count]:
                    log_no = post.get("logNo")
                    if log_no:
                        post_text = self._fetch_post_content(log_no)
                        if post_text:
                            texts.append(post_text)
                
                logger.info(f"Fetched {len(texts)} posts from blog {self.blog_id}")
            else:
                # 대체 방법:  블로그 메인 페이지 크롤링
                texts = self._fetch_from_main_page(count)
                
        except Exception as e:
            logger.warning(f"Failed to fetch blog posts: {e}")
            texts = self._fetch_from_main_page(count)
        
        return texts
    
    def _fetch_post_content(self, log_no: str) -> Optional[str]:
        """개별 포스트 내용 가져오기"""
        try:
            # 모바일 API
            url = f"https://m.blog.naver.com/PostView.naver?blogId={self.blog_id}&logNo={log_no}"
            resp = self.session.get(url, timeout=10)
            
            if resp. status_code == 200:
                from bs4 import BeautifulSoup
                soup = BeautifulSoup(resp.text, "html.parser")
                
                # 본문 추출
                content_div = soup.select_one(".se-main-container") or soup.select_one("#postViewArea") or soup.select_one(".post_ct")
                
                if content_div:
                    # 불필요한 태그 제거
                    for tag in content_div.find_all(["script", "style", "a", "img"]):
                        tag.decompose()
                    
                    text = content_div.get_text(separator=" ", strip=True)
                    text = re.sub(r'\s+', ' ', text)
                    
                    if len(text) > 100:
                        return text
            
            return None
        except Exception as e:
            logger.debug(f"Failed to fetch post {log_no}: {e}")
            return None
    
    def _fetch_from_main_page(self, count: int) -> List[str]:
        """블로그 메인 페이지에서 포스트 링크 추출 후 크롤링"""
        texts = []
        
        try: 
            main_url = f"https://m.blog.naver.com/{self.blog_id}"
            resp = self.session.get(main_url, timeout=15)
            
            if resp.status_code == 200:
                from bs4 import BeautifulSoup
                soup = BeautifulSoup(resp.text, "html.parser")
                
                # 포스트 링크 찾기
                post_links = soup.select("a[href*='logNo=']")
                log_nos = set()
                
                for link in post_links:
                    href = link.get("href", "")
                    match = re.search(r'logNo=(\d+)', href)
                    if match:
                        log_nos.add(match.group(1))
                
                for log_no in list(log_nos)[:count]:
                    text = self._fetch_post_content(log_no)
                    if text:
                        texts.append(text)
                
        except Exception as e:
            logger.warning(f"Failed to fetch from main page: {e}")
        
        return texts
    
    def analyze_style(self, texts: List[str]) -> dict:
        """텍스트에서 말투 패턴 분석"""
        all_text = " ".join(texts)
        
        # 문장 끝 패턴 추출
        ending_patterns = re.findall(r'([가-힣]+(? : 요|네요|거든요|더라고요|잖아요|죠|데요|래요|던데요|었어요|았어요|해요|는데요|어요|예요|이에요|할게요|볼게요|드릴게요|싶어요|같아요|네|당|음|듯)[. !?~]*)', all_text)
        
        # 빈도 계산
        ending_freq = {}
        for ending in ending_patterns:
            # 마지막 2-4글자만 추출
            for length in [4, 3, 2]: 
                if len(ending) >= length:
                    suffix = ending[-length:]
                    if re.match(r'^[가-힣]+$', suffix):
                        ending_freq[suffix] = ending_freq.get(suffix, 0) + 1
                        break
        
        # 상위 패턴 추출
        top_endings = sorted(ending_freq.items(), key=lambda x: x[1], reverse=True)[:30]
        self.sentence_endings = [e[0] for e in top_endings]
        
        # 자주 쓰는 표현 추출
        common_patterns = [
            r'진짜[가-힣]*',
            r'완전[가-힣]*',
            r'엄청[가-힣]*',
            r'너무[가-힣]*',
            r'솔직히[가-힣]*',
            r'개인적으로[가-힣]*',
            r'사실[가-힣]*',
            r'근데[가-힣]*',
            r'그래서[가-힣]*',
            r'아무튼[가-힣]*',
            r'일단[가-힣]*',
            r'확실히[가-힣]*',
            r'[가-힣]+인 것 같아요',
            r'[가-힣]+하더라고요',
            r'[가-힣]+거든요',
        ]
        
        phrases = []
        for pattern in common_patterns:
            matches = re.findall(pattern, all_text)
            phrases.extend(matches[:5])
        
        self.common_phrases = list(set(phrases))[:30]
        
        # 예시 문장 추출 (잘 쓴 문장들)
        sentences = re.split(r'[.! ?]\s*', all_text)
        good_sentences = [
            s.strip() + "." for s in sentences 
            if 20 < len(s.strip()) < 100 
            and re.search(r'[요네죠]$', s.strip())
        ]
        self.style_examples = random.sample(good_sentences, min(20, len(good_sentences)))
        
        return {
            "sentence_endings": self.sentence_endings,
            "common_phrases":  self.common_phrases,
            "style_examples": self.style_examples,
            "analyzed_at": datetime.now().isoformat(),
            "blog_id": self.blog_id,
        }
    
    def get_style_prompt(self) -> str:
        """번역용 스타일 프롬프트 생성"""
        if not self.style_examples:
            return ""
        
        examples = "\n".join([f"- {ex}" for ex in self.style_examples[:10]])
        endings = ", ".join(self.sentence_endings[:15])
        phrases = ", ".join(self.common_phrases[:15])
        
        return f"""
이 블로거의 말투를 참고해서 번역해주세요: 

[자주 쓰는 문장 끝 표현]
{endings}

[자주 쓰는 표현]
{phrases}

[실제 글 예시]
{examples}

위 스타일을 참고해서 자연스럽게 번역하되, 너무 과하게 흉내내지 말고 자연스럽게 적용해주세요. 
"""


class StyleCache:
    """스타일 캐시 관리"""
    
    @staticmethod
    def load() -> Optional[dict]:
        """캐시 로드"""
        if STYLE_CACHE_FILE.exists():
            try:
                with open(STYLE_CACHE_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                
                analyzed_at = datetime.fromisoformat(data.get("analyzed_at", "2000-01-01"))
                if datetime.now() - analyzed_at < timedelta(days=CACHE_EXPIRY_DAYS):
                    return data
            except Exception as e:
                logger.warning(f"Cache load failed: {e}")
        return None
    
    @staticmethod
    def save(data: dict):
        """캐시 저장"""
        try: 
            STYLE_CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
            with open(STYLE_CACHE_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            logger.info("Style cache saved")
        except Exception as e:
            logger.warning(f"Cache save failed: {e}")


# 전역 스타일 데이터
_style_data: Optional[dict] = None
_style_prompt: str = ""


def _load_style():
    """스타일 데이터 로드 (캐시 또는 크롤링)"""
    global _style_data, _style_prompt
    
    if _style_data: 
        return
    
    # 캐시 확인
    cached = StyleCache.load()
    if cached:
        _style_data = cached
        analyzer = BlogStyleAnalyzer(NAVER_BLOG_ID)
        analyzer.sentence_endings = cached.get("sentence_endings", [])
        analyzer.common_phrases = cached.get("common_phrases", [])
        analyzer.style_examples = cached.get("style_examples", [])
        _style_prompt = analyzer.get_style_prompt()
        logger.info(f"Loaded style from cache ({len(analyzer.style_examples)} examples)")
        return
    
    # 크롤링
    try:
        analyzer = BlogStyleAnalyzer(NAVER_BLOG_ID)
        texts = analyzer.fetch_blog_posts(20)
        
        if texts:
            _style_data = analyzer.analyze_style(texts)
            _style_prompt = analyzer.get_style_prompt()
            StyleCache.save(_style_data)
            logger.info(f"Analyzed blog style ({len(texts)} posts)")
        else:
            logger.warning("No blog posts found, using default style")
            _style_data = {}
            _style_prompt = ""
    except Exception as e: 
        logger.warning(f"Style analysis failed: {e}")
        _style_data = {}
        _style_prompt = ""


def translate_text(text: str, target_lang: str = "ko") -> str:
    """자연스러운 한국어 번역 - 블로그 스타일 적용"""
    if not text or len(text.strip()) < 10:
        return text
    
    # 이미 한글이 많으면 번역 불필요
    korean_chars = len(re.findall(r'[가-힣]', text))
    if korean_chars > len(text) * 0.3:
        return text
    
    # 스타일 로드
    _load_style()
    
    # OpenAI 번역 시도
    result = _translate_with_openai(text)
    if result and result != text:
        return result
    
    # Google 번역 시도
    result = _translate_with_google(text)
    if result and result != text:
        return result
    
    return text


def _translate_with_openai(text: str) -> Optional[str]:
    """OpenAI GPT로 블로그 스타일 번역"""
    api_key = os.getenv("OPENAI_API_KEY", "")
    if not api_key: 
        return None
    
    try: 
        import openai
        client = openai.OpenAI(api_key=api_key)
        
        # 스타일 프롬프트 포함
        style_instruction = _style_prompt if _style_prompt else """
친근하고 자연스러운 한국어로 번역해주세요. 
- "~해요", "~거든요", "~더라고요" 같은 표현 사용
- 직역보다 의역 선호
- 번역체 피하기
"""
        
        prompt = f"""{style_instruction}

다음 영문을 위 스타일로 번역해주세요: 

{text}

번역: """

        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "당신은 한국 블로거입니다. 친근하고 자연스러운 말투로 번역합니다."},
                {"role": "user", "content": prompt}
            ],
            max_tokens=2500,
            temperature=0.4
        )
        
        result = response.choices[0].message. content.strip()
        result = re.sub(r'^(번역|Translation|한국어)[:\s]*', '', result, flags=re.IGNORECASE)
        
        return result.strip()
        
    except Exception as e: 
        logger.warning(f"OpenAI translation failed: {e}")
        return None


def _translate_with_google(text: str) -> Optional[str]:
    """Google Cloud Translation 폴백"""
    try:
        from google.cloud import translate_v2 as translate
        
        client = translate.Client()
        result = client.translate(text, target_language="ko")
        
        translated = result.get("translatedText", "")
        
        import html
        translated = html.unescape(translated)
        
        return translated
        
    except Exception as e: 
        logger.debug(f"Google translation failed: {e}")
        return None


def translate_title(text: str) -> str:
    """제목 번역"""
    if not text or len(text.strip()) < 5:
        return text
    
    korean_chars = len(re.findall(r'[가-힣]', text))
    if korean_chars > len(text) * 0.3:
        return text
    
    api_key = os.getenv("OPENAI_API_KEY", "")
    if not api_key: 
        return translate_text(text)
    
    try:
        import openai
        client = openai.OpenAI(api_key=api_key)
        
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "제목을 짧고 임팩트 있는 한국어로 번역하세요."},
                {"role": "user", "content": f"제목: {text}"}
            ],
            max_tokens=100,
            temperature=0.3
        )
        
        result = response.choices[0].message.content.strip()
        result = re.sub(r'^(제목|번역)[:\s]*', '', result, flags=re.IGNORECASE)
        
        return result.strip()
        
    except: 
        return translate_text(text)


def refresh_style():
    """스타일 캐시 새로고침"""
    global _style_data, _style_prompt
    _style_data = None
    _style_prompt = ""
    
    if STYLE_CACHE_FILE.exists():
        STYLE_CACHE_FILE.unlink()
    
    _load_style()
