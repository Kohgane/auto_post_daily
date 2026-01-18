#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Daily Shorts Pipeline
Integrated video generation with multiple AI services
+ Credit monitoring with Telegram alerts
+ Coupang/Amazon affiliate links
"""

import os
import sys
import time
import hmac
import hashlib
import subprocess
import requests
import urllib.parse
from pathlib import Path
from datetime import datetime, timedelta, timezone
from typing import Dict, Any, Optional, List, Tuple

sys.path.insert(0, str(Path(__file__).parent.parent))


# ============================================================
# Configuration
# ============================================================

class Config:
    """환경변수 기반 설정"""
    
    # Pollo AI
    POLLO_API_KEY = os.getenv("POLLO_API_KEY")
    POLLO_BASE_URL = "https://pollo.ai/api/platform/generation"
    
    # Kling AI
    KLINGAI_ACCESS_KEY = os.getenv("KLINGAI_ACCESS_KEY")
    KLINGAI_SECRET_KEY = os.getenv("KLINGAI_SECRET_KEY")
    KLINGAI_BASE_URL = "https://api.klingai.com/v1"
    
    # Runway AI
    RUNWAY_API_KEY = os.getenv("RUNWAY_API_KEY")
    RUNWAY_BASE_URL = "https://api.dev.runwayml.com/v1"
    
    # YouTube
    YOUTUBE_PRIVACY = os.getenv("YOUTUBE_PRIVACY", "unlisted")
    
    # Telegram
    TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
    TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
    
    # Coupang Partners
    COUPANG_ACCESS_KEY = os.getenv("COUPANG_ACCESS_KEY")
    COUPANG_SECRET_KEY = os.getenv("COUPANG_SECRET_KEY")
    COUPANG_PARTNER_ID = os.getenv("COUPANG_PARTNERS_PARTNER_ID")
    
    # Amazon PA-API
    AMAZON_ACCESS_KEY = os.getenv("AMAZON_PA_ACCESS_KEY")
    AMAZON_SECRET_KEY = os.getenv("AMAZON_PA_SECRET_KEY")
    AMAZON_PARTNER_TAG = os.getenv("AMAZON_PA_PARTNER_TAG")
    
    # Video settings
    VIDEO_DURATION = int(os.getenv("VIDEO_DURATION", "5"))
    VIDEO_RESOLUTION = os.getenv("VIDEO_RESOLUTION", "1080p")
    
    # Output
    OUTPUT_DIR = Path("out")
    ARTIFACTS_DIR = Path("artifacts")


# ============================================================
# Affiliate Link Generator
# ============================================================

class AffiliateLinkGenerator: 
    """쿠팡/아마존 어필리에이트 링크 생성"""
    
    @staticmethod
    def generate_coupang_link(keyword: str) -> str:
        """쿠팡 파트너스 딥링크 생성"""
        encoded = urllib.parse.quote(keyword)
        fallback_url = f"https://www.coupang.com/np/search?q={encoded}"
        
        if not all([Config.COUPANG_ACCESS_KEY, Config.COUPANG_SECRET_KEY, Config.COUPANG_PARTNER_ID]):
            log("[COUPANG] API keys not configured, using search link")
            return fallback_url
        
        try:
            # 쿠팡 파트너스 API - 딥링크 생성
            method = "POST"
            path = "/v2/providers/affiliate_open_api/apis/openapi/v1/deeplink"
            
            # 요청 시간 (GMT)
            datetime_gmt = datetime.utcnow().strftime("%y%m%dT%H%M%SZ")
            
            # 원본 URL
            original_url = fallback_url
            
            # 요청 본문
            request_body = {
                "coupangUrls": [original_url]
            }
            
            # 서명 생성을 위한 문자열
            message = datetime_gmt + method + path
            
            # HMAC-SHA256 서명
            signature = hmac.new(
                Config.COUPANG_SECRET_KEY.encode('utf-8'),
                message.encode('utf-8'),
                hashlib.sha256
            ).hexdigest()
            
            # Authorization 헤더
            authorization = f"CEA algorithm=HmacSHA256, access-key={Config.COUPANG_ACCESS_KEY}, signed-date={datetime_gmt}, signature={signature}"
            
            headers = {
                "Authorization": authorization,
                "Content-Type": "application/json"
            }
            
            response = requests.post(
                f"https://api-gateway.coupang.com{path}",
                json=request_body,
                headers=headers,
                timeout=10
            )
            
            log(f"[COUPANG] API Response: {response.status_code}")
            
            if response.status_code == 200:
                data = response.json()
                if data.get("rCode") == "0" and data.get("data"):
                    short_url = data["data"][0].get("shortenUrl")
                    if short_url:
                        log(f"[COUPANG] Affiliate link generated: {short_url[: 50]}...")
                        return short_url
                else:
                    log(f"[COUPANG] API error: {data.get('rMessage', 'Unknown')}")
            
        except Exception as e:
            log(f"[COUPANG] Link generation error: {e}")
        
        return fallback_url
    
    @staticmethod
    def generate_amazon_link(keyword: str) -> str:
        """아마존 어필리에이트 링크 생성"""
        encoded = urllib.parse.quote(keyword)
        
        if Config.AMAZON_PARTNER_TAG:
            # 어필리에이트 태그 포함
            affiliate_url = f"https://www.amazon.com/s?k={encoded}&tag={Config.AMAZON_PARTNER_TAG}"
            log(f"[AMAZON] Affiliate link with tag: {Config.AMAZON_PARTNER_TAG}")
            return affiliate_url
        else: 
            log("[AMAZON] Partner tag not configured, using search link")
            return f"https://www.amazon.com/s?k={encoded}"
    
    @staticmethod
    def generate_naver_link(keyword: str) -> str:
        """네이버 쇼핑 검색 링크"""
        encoded = urllib.parse.quote(keyword)
        return f"https://search.shopping.naver.com/search/all? query={encoded}"
    
    @classmethod
    def generate_all_links(cls, product_name: str) -> Dict[str, str]:
        """모든 플랫폼 링크 생성"""
        log(f"[LINKS] Generating affiliate links for: {product_name}")
        
        links = {
            "coupang": cls.generate_coupang_link(product_name),
            "amazon": cls.generate_amazon_link(product_name),
            "naver": cls.generate_naver_link(product_name)
        }
        
        return links


# ============================================================
# Telegram Notification
# ============================================================

_telegram_sent = False
_log_buffer = []

def log(message: str) -> None:
    """로그 출력 및 버퍼에 저장"""
    print(message)
    _log_buffer.append(message)

def send_telegram(message: str, success: bool = True, force:  bool = False, include_logs:  bool = False) -> None:
    """텔레그램 알림 전송"""
    global _telegram_sent
    if _telegram_sent and not force: 
        return
    
    if not Config.TELEGRAM_BOT_TOKEN or not Config.TELEGRAM_CHAT_ID:
        return
    
    try:
        # 핵심 로그 추가
        if include_logs and _log_buffer:
            key_logs = [l for l in _log_buffer if any(k in l for k in [
                "[SUCCESS]", "[FAILED]", "[RUNWAY]", "[POLLO]", "[KLING]",
                "[CREDIT]", "[UPLOAD]", "[YOUTUBE]", "[COUPANG]", "[AMAZON]",
                "[LINKS]", "[DONE]", "error", "Error"
            ])]
            if key_logs:
                log_text = "\n".join(key_logs[-20:])
                message += f"\n\n📋 로그:\n<code>{log_text[: 2000]}</code>"
        
        requests.post(
            f"https://api.telegram.org/bot{Config.TELEGRAM_BOT_TOKEN}/sendMessage",
            json={
                "chat_id":  Config.TELEGRAM_CHAT_ID,
                "text": f"{'✅' if success else '⚠️'} [Shorts]\n\n{message}",
                "parse_mode":  "HTML"
            },
            timeout=10
        )
        if not force:
            _telegram_sent = True
    except Exception as e:
        print(f"[TELEGRAM] Error:  {e}")


# ============================================================
# Credit Monitor
# ============================================================

class CreditMonitor:
    """API 크레딧 모니터링"""
    
    @staticmethod
    def check_runway_balance() -> Optional[Dict]: 
        """Runway AI 크레딧 조회"""
        if not Config.RUNWAY_API_KEY:
            return None
        
        try:
            headers = {
                "Authorization": f"Bearer {Config.RUNWAY_API_KEY}",
                "X-Runway-Version": "2024-11-06"
            }
            
            response = requests.get(
                f"{Config.RUNWAY_BASE_URL}/organization",
                headers=headers,
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                balance = 0
                if "credits" in data:
                    credits_data = data["credits"]
                    if isinstance(credits_data, dict):
                        balance = credits_data.get("balance", credits_data.get("remaining", 0))
                    else:
                        balance = credits_data
                elif "balance" in data:
                    balance = data["balance"]
                
                log(f"[CREDIT] Runway AI:  {balance} credits")
                return {"service": "Runway AI", "balance": balance}
        except Exception as e:
            log(f"[CREDIT] Runway error: {e}")
        return None
    
    @staticmethod
    def check_kling_balance() -> Optional[Dict]:
        """Kling AI 잔액 조회"""
        if not Config.KLINGAI_ACCESS_KEY or not Config.KLINGAI_SECRET_KEY:
            return None
        
        try:
            import jwt
            now = datetime.now(timezone.utc)
            payload = {
                "iss": Config.KLINGAI_ACCESS_KEY,
                "exp": int((now + timedelta(hours=1)).timestamp()),
                "nbf": int((now - timedelta(seconds=5)).timestamp())
            }
            token = jwt.encode(payload, Config.KLINGAI_SECRET_KEY, algorithm="HS256")
            
            headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
            
            for endpoint in ["/account/costs", "/account/info"]:
                try:
                    response = requests.get(f"{Config.KLINGAI_BASE_URL}{endpoint}", headers=headers, timeout=10)
                    if response.status_code == 200:
                        data = response.json()
                        if data.get("code") == 0:
                            balance = data.get("data", {}).get("balance", "N/A")
                            log(f"[CREDIT] Kling AI: {balance} credits")
                            return {"service": "Kling AI", "balance":  balance}
                except: 
                    continue
        except Exception as e:
            log(f"[CREDIT] Kling error: {e}")
        return None
    
    @classmethod
    def check_all_and_notify(cls, threshold: int = 100) -> Dict[str, Any]:
        """모든 서비스 크레딧 조회"""
        log("\n[CREDIT] Checking service balances...")
        results = {}
        alerts = []
        
        runway = cls.check_runway_balance()
        if runway:
            results["runway"] = runway
            try:
                if float(runway.get('balance', 0)) < threshold:
                    alerts.append(f"⚠️ Runway AI:  {runway['balance']} 크레딧")
            except:
                pass
        
        kling = cls.check_kling_balance()
        if kling:
            results["kling"] = kling
        
        if alerts:
            send_telegram("💳 크레딧 부족 알림\n\n" + "\n". join(alerts), success=False, force=True)
        
        return results


# ============================================================
# Video Download Helper
# ============================================================

def download_video(url: str, output_path: str, service: str) -> bool:
    """비디오 다운로드"""
    try:
        log(f"[{service}] Downloading video...")
        response = requests.get(url, timeout=300, stream=True)
        response.raise_for_status()
        
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_path, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
        
        size = Path(output_path).stat().st_size
        log(f"[{service}] Downloaded: {size / 1024 / 1024:.2f} MB")
        return size > 50000
        
    except Exception as e:
        log(f"[{service}] Download error: {e}")
        return False


# ============================================================
# Cinematic Prompt Builder
# ============================================================

def build_cinematic_prompt(product:  Dict[str, Any]) -> str:
    """제품 맞춤 영화급 프롬프트 (영어)"""
    
    product_name = product.get('product_name', 'Premium Product')
    
    # 한글 제품명을 영어 설명으로 변환
    product_descriptions = {
        "플레이트": "elegant ceramic dining plate with healthy food presentation",
        "건강":  "wellness and healthy lifestyle product",
        "백팩": "premium travel backpack with modern design",
        "가방": "luxury leather bag with sophisticated craftsmanship",
        "시계": "elegant wristwatch with premium metallic finish",
        "이어폰": "wireless earbuds with sleek minimalist design",
        "텀블러": "insulated tumbler with premium stainless steel",
        "조명": "modern ambient lighting with warm glow",
        "의자": "ergonomic chair with premium materials",
        "키보드": "mechanical keyboard with RGB lighting",
        "마우스": "wireless mouse with ergonomic design",
        "스피커": "bluetooth speaker with premium sound",
        "충전기": "fast charging device with modern design",
        "거울": "smart mirror with LED lighting",
        "화장품": "luxury skincare products with elegant packaging",
        "향수": "premium perfume bottle with artistic design",
        "커피": "artisan coffee brewing with steam rising",
        "차": "premium tea set with ceramic teapot",
        "쿠션": "comfortable cushion with soft fabric",
        "베개": "memory foam pillow with luxurious cover",
        "매트": "yoga mat with premium texture",
        "운동":  "fitness equipment with modern design",
        "신발": "premium sneakers with detailed craftsmanship",
        "안경": "designer eyewear with elegant frames",
        "지갑": "leather wallet with refined stitching",
        "노트북": "sleek laptop with aluminum body",
        "태블릿": "modern tablet with slim bezels",
        "카메라": "professional camera with premium lens",
        "드론": "aerial drone hovering with propellers spinning",
        "로봇": "smart robot with futuristic design",
        "식물": "indoor plant with minimalist pot",
        "화분": "decorative planter with green foliage",
        "램프": "designer lamp with soft illumination",
        "소파": "luxury sofa with premium upholstery",
        "테이블": "modern coffee table with glass top",
        "침대": "comfortable bed with premium linens",
        "냉장고": "smart refrigerator with digital display",
        "세탁기": "modern washing machine with sleek design",
        "에어컨": "air conditioner with minimalist design",
        "청소기": "robot vacuum cleaner navigating floor",
        "믹서기": "kitchen blender with fruits blending",
        "오븐": "smart oven with digital controls",
        "그릴": "electric grill with sizzling food",
        "프라이팬": "premium cookware with non-stick surface",
        "칼": "chef knife with Damascus steel blade",
        "도마": "wooden cutting board with natural grain",
        "수저": "premium cutlery set with elegant design",
        "컵": "ceramic mug with steam rising from coffee",
        "접시": "fine dining plate with gourmet presentation",
        "보틀": "reusable water bottle with modern design",
        "가습기": "humidifier with mist floating elegantly",
        "공기청정기": "air purifier with clean air visualization",
        "선풍기": "modern fan with bladeless design",
        "히터": "space heater with warm glow effect",
        "여행":  "luxury travel accessories and luggage",
        "꿈": "dreamy lifestyle with serene atmosphere",
        "스마트": "smart home device with futuristic interface",
        "라이프": "modern lifestyle product showcase",
    }
    
    # 제품명에서 키워드 매칭
    product_desc = "premium lifestyle product with elegant design"
    for keyword, description in product_descriptions.items():
        if keyword in product_name:
            product_desc = description
            break
    
    prompt = f"""
Cinematic commercial advertisement, Hollywood quality production. 

Product showcase: {product_desc}

The scene opens in a sophisticated studio environment. 
Camera slowly reveals the product with dramatic lighting.
Close-up shots highlight the premium quality and craftsmanship. 
Smooth camera movements showcase the product from multiple angles.

Visual style:
- ARRI Alexa camera with anamorphic lens flare
- Professional three-point cinematic lighting
- Shallow depth of field, f/1.4 bokeh
- Dramatic rim lighting with volumetric atmosphere
- Smooth dolly and crane movements
- Slow motion details at 120fps
- Teal and orange color grading
- 4K resolution with subtle film grain

IMPORTANT: NO TEXT, NO WORDS, NO LETTERS, NO SUBTITLES.
Focus entirely on the product with pure visual storytelling.
""". strip()
    
    return prompt[: 2000]


# ============================================================
# Runway AI Client
# ============================================================

class RunwayAIClient:
    """Runway AI API Client - veo3. 1 Text-to-Video"""
    
    TEXT_TO_VIDEO_MODELS = ["veo3.1", "veo3.1_fast", "veo3"]
    
    def __init__(self):
        self.api_key = Config.RUNWAY_API_KEY
        self.base_url = Config.RUNWAY_BASE_URL
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "X-Runway-Version": "2024-11-06"
        }
    
    def generate(self, prompt: str, output_path: str) -> bool:
        """Generate video with Runway AI"""
        if not self.api_key:
            log("[RUNWAY] API key not configured")
            return False
        
        log(f"[RUNWAY] Starting generation...")
        
        # SDK 먼저 시도
        if self._generate_with_sdk(prompt, output_path):
            return True
        
        # REST API fallback
        log("[RUNWAY] SDK failed, trying REST API...")
        return self._generate_with_rest(prompt, output_path)
    
    def _generate_with_sdk(self, prompt: str, output_path: str) -> bool:
        """runwayml SDK로 생성"""
        try:
            from runwayml import RunwayML
            
            os.environ["RUNWAYML_API_SECRET"] = self.api_key
            client = RunwayML()
            
            for model in self.TEXT_TO_VIDEO_MODELS:
                log(f"[RUNWAY] SDK - Model: {model}")
                
                try:
                    task = client.text_to_video.create(
                        model=model,
                        prompt_text=prompt[: 1000],
                        ratio="720: 1280",
                        duration=8
                    )
                    
                    log("[RUNWAY] Task created, waiting...")
                    result = task.wait_for_task_output()
                    
                    if result: 
                        video_url = None
                        if isinstance(result, dict):
                            video_url = result.get("output", result.get("url"))
                            if isinstance(video_url, list) and video_url:
                                video_url = video_url[0]
                        elif isinstance(result, str):
                            video_url = result
                        
                        if video_url:
                            if download_video(video_url, output_path, "RUNWAY"):
                                return True
                    
                except Exception as e: 
                    log(f"[RUNWAY] SDK model {model} error: {e}")
                    continue
            
        except ImportError:
            log("[RUNWAY] runwayml SDK not installed")
        except Exception as e:
            log(f"[RUNWAY] SDK error: {e}")
        
        return False
    
    def _generate_with_rest(self, prompt: str, output_path: str) -> bool:
        """REST API로 생성"""
        for model in self.TEXT_TO_VIDEO_MODELS:
            log(f"[RUNWAY] REST API - Model: {model}")
            
            try:
                payload = {
                    "model": model,
                    "promptText": prompt[: 1000],
                    "ratio": "720:1280",
                    "duration": 8,
                    "audio": True
                }
                
                response = requests.post(
                    f"{self.base_url}/text_to_video",
                    headers=self.headers,
                    json=payload,
                    timeout=60
                )
                
                log(f"[RUNWAY] Response: {response.status_code}")
                
                if response.status_code in [200, 201]:
                    result = response.json()
                    task_id = result.get("id")
                    
                    if task_id: 
                        log(f"[RUNWAY] Task ID: {task_id}")
                        if self._wait_for_task(task_id, output_path):
                            return True
                
                elif response.status_code in [401, 402]: 
                    log(f"[RUNWAY] Auth/Credits error")
                    break
                    
            except Exception as e: 
                log(f"[RUNWAY] REST error: {e}")
        
        return False
    
    def _wait_for_task(self, task_id: str, output_path: str) -> bool:
        """Poll for task completion"""
        log(f"[RUNWAY] Waiting for task:  {task_id}")
        
        max_wait = 600
        start = time.time()
        
        while time.time() - start < max_wait:
            try: 
                response = requests.get(
                    f"{self.base_url}/tasks/{task_id}",
                    headers=self.headers,
                    timeout=30
                )
                
                if response.status_code == 200:
                    data = response.json()
                    status = data.get("status", "").upper()
                    
                    log(f"[RUNWAY] Status: {status} ({int(time.time()-start)}s)")
                    
                    if status == "SUCCEEDED":
                        output = data.get("output", [])
                        if output: 
                            video_url = output[0] if isinstance(output, list) else output
                            return download_video(video_url, output_path, "RUNWAY")
                    
                    if status in ["FAILED", "CANCELLED"]:
                        log(f"[RUNWAY] Task {status}")
                        return False
                        
            except Exception as e: 
                log(f"[RUNWAY] Poll error: {e}")
            
            time.sleep(10)
        
        log("[RUNWAY] Timeout")
        return False


# ============================================================
# Pollo AI Client
# ============================================================

class PolloAIClient:
    """Pollo AI API Client"""
    
    MODEL_CONFIGS = {
        "pollo/pollo-v2-0": {"length": 5, "resolution": "1080p"},
        "pollo/pollo-v1-6": {"length": 5, "resolution": "1080p"},
        "pollo/pollo-v1-5": {"length": 6, "resolution": "1080p"},
    }
    
    def __init__(self):
        self.api_key = Config.POLLO_API_KEY
        self.base_url = Config.POLLO_BASE_URL
        self.models = list(self.MODEL_CONFIGS.keys())
    
    def generate(self, prompt: str, output_path: str) -> bool:
        """Generate video with Pollo AI"""
        if not self.api_key:
            log("[POLLO] API key not configured")
            return False
        
        log(f"[POLLO] Trying {len(self.models)} models...")
        
        for i, model in enumerate(self.models, 1):
            log(f"[POLLO] [{i}/{len(self.models)}] Model: {model}")
            
            config = self.MODEL_CONFIGS.get(model, {"length": 5, "resolution":  "720p"})
            
            try:
                response = requests.post(
                    f"{self.base_url}/{model}",
                    json={
                        "input": {
                            "prompt": prompt,
                            "length": config["length"],
                            "resolution":  config["resolution"],
                            "aspectRatio": "9:16",
                            "generateAudio": True
                        }
                    },
                    headers={"x-api-key": self.api_key, "Content-Type": "application/json"},
                    timeout=60
                )
                
                log(f"[POLLO] Response: {response.status_code}")
                
                if response. status_code == 200:
                    task_id = response.json().get("taskId") or response.json().get("id")
                    if task_id and self._wait_for_task(task_id, output_path):
                        return True
                
                elif response.status_code in [402, 403]:
                    log(f"[POLLO] Credits issue")
                    continue
                    
            except Exception as e:
                log(f"[POLLO] Error: {e}")
        
        log("[POLLO] All models failed")
        return False
    
    def _wait_for_task(self, task_id: str, output_path: str) -> bool:
        """Poll for task completion"""
        max_wait = 600
        start = time.time()
        
        while time.time() - start < max_wait:
            try:
                response = requests.get(
                    f"https://pollo.ai/api/platform/task/{task_id}",
                    headers={"x-api-key": self.api_key},
                    timeout=30
                )
                
                if response.status_code == 200:
                    data = response.json()
                    status = str(data.get("status", "")).lower()
                    
                    if status in ["completed", "success", "done", "succeeded"]:
                        video_url = data.get("output", {}).get("video") or data.get("videoUrl")
                        if video_url:
                            return download_video(video_url, output_path, "POLLO")
                    
                    if status in ["failed", "error"]:
                        return False
                        
            except Exception as e:
                log(f"[POLLO] Poll error: {e}")
            
            time.sleep(10)
        
        return False


# ============================================================
# Kling AI Client
# ============================================================

class KlingAIClient: 
    """Kling AI API Client"""
    
    MODELS = ["kling-v1-6", "kling-v1", "kling-v2-master"]
    
    def __init__(self):
        self.access_key = Config.KLINGAI_ACCESS_KEY
        self.secret_key = Config.KLINGAI_SECRET_KEY
        self.base_url = Config.KLINGAI_BASE_URL
    
    def _get_token(self) -> Optional[str]:
        try:
            import jwt
            now = datetime.now(timezone.utc)
            payload = {
                "iss": self.access_key,
                "exp":  int((now + timedelta(hours=1)).timestamp()),
                "nbf": int((now - timedelta(seconds=5)).timestamp())
            }
            return jwt.encode(payload, self.secret_key, algorithm="HS256")
        except: 
            return None
    
    def generate(self, prompt: str, output_path: str) -> bool:
        """Generate video with Kling AI"""
        if not self.access_key or not self.secret_key:
            log("[KLING] API keys not configured")
            return False
        
        token = self._get_token()
        if not token:
            return False
        
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        
        for model in self.MODELS: 
            log(f"[KLING] Trying model: {model}")
            
            try:
                response = requests.post(
                    f"{self.base_url}/videos/text2video",
                    headers=headers,
                    json={"model_name": model, "prompt": prompt, "duration": "5", "aspect_ratio": "9:16"},
                    timeout=60
                )
                
                log(f"[KLING] Response: {response.status_code}")
                
                if response.status_code == 200:
                    result = response.json()
                    if result.get("code") == 0:
                        task_id = result.get("data", {}).get("task_id")
                        if task_id and self._wait_for_task(task_id, output_path):
                            return True
                
                elif response.status_code == 429:
                    if response.json().get("code") == 1102:
                        log("[KLING] Balance not enough")
                        break
                        
            except Exception as e: 
                log(f"[KLING] Error: {e}")
        
        log("[KLING] All models failed")
        return False
    
    def _wait_for_task(self, task_id: str, output_path: str) -> bool:
        max_wait = 900
        start = time.time()
        
        while time.time() - start < max_wait: 
            try:
                token = self._get_token()
                response = requests.get(
                    f"{self.base_url}/videos/text2video/{task_id}",
                    headers={"Authorization": f"Bearer {token}"},
                    timeout=30
                )
                
                if response.status_code == 200:
                    data = response.json().get("data", {})
                    if isinstance(data, list) and data:
                        data = data[0]
                    
                    status = data.get("task_status", "")
                    
                    if status == "succeed":
                        videos = data.get("task_result", {}).get("videos", [])
                        if videos and videos[0].get("url"):
                            return download_video(videos[0]["url"], output_path, "KLING")
                    
                    if status == "failed":
                        return False
                        
            except Exception as e:
                log(f"[KLING] Poll error:  {e}")
            
            time.sleep(15)
        
        return False


# ============================================================
# FFmpeg Fallback
# ============================================================

class FFmpegFallback:
    """FFmpeg based video generation fallback"""
    
    @staticmethod
    def generate(product_info: Dict[str, Any], output_path: str) -> bool:
        try:
            log("[FFMPEG] Generating fallback video...")
            
            output_path = output_path.replace(" ", "")
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            
            cmd = [
                "ffmpeg", "-y",
                "-f", "lavfi", "-i", "testsrc2=size=720x1280:rate=30:duration=10",
                "-f", "lavfi", "-i", "sine=frequency=440:duration=10",
                "-c:v", "libx264", "-preset", "ultrafast", "-crf", "28",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "128k",
                "-shortest",
                output_path
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            
            if result.returncode == 0 and Path(output_path).exists():
                size = Path(output_path).stat().st_size
                if size > 50000: 
                    log(f"[FFMPEG] Success! Size: {size // 1024} KB")
                    return True
            
            log(f"[FFMPEG] Failed")
            return False
            
        except Exception as e:
            log(f"[FFMPEG] Error:  {e}")
            return False


# ============================================================
# Video Generator Manager
# ============================================================

class VideoGenerator:
    """Manages multiple video generation services"""
    
    def __init__(self):
        self.services: List[Tuple[str, Any]] = []
        
        if Config.RUNWAY_API_KEY:
            self.services.append(("Runway AI", RunwayAIClient()))
            log("[INIT] Runway AI:  ✓")
        
        if Config.POLLO_API_KEY:
            self.services.append(("Pollo AI", PolloAIClient()))
            log("[INIT] Pollo AI: ✓")
        
        if Config.KLINGAI_ACCESS_KEY and Config.KLINGAI_SECRET_KEY:
            self.services.append(("Kling AI", KlingAIClient()))
            log("[INIT] Kling AI: ✓")
        
        log(f"[INIT] {len(self.services)} AI services ready")
    
    def generate(self, prompt: str, output_path: str, product_info: Dict) -> Tuple[bool, str]:
        """Try all services until one succeeds"""
        
        output_path = output_path.replace(" ", "")
        
        for service_name, client in self.services:
            log(f"\n{'='*50}")
            log(f"[GEN] Trying {service_name}...")
            log(f"{'='*50}")
            
            try:
                if client.generate(prompt, output_path):
                    return True, service_name
            except Exception as e:
                log(f"[GEN] {service_name} error: {e}")
        
        log(f"\n{'='*50}")
        log("[GEN] Trying FFmpeg fallback...")
        log(f"{'='*50}")
        
        if FFmpegFallback.generate(product_info, output_path):
            return True, "FFmpeg"
        
        return False, "None"


# ============================================================
# Main Pipeline
# ============================================================

def main():
    log("=" * 60)
    log(f"[SHORTS] Daily Pipeline - {datetime.now().isoformat()}")
    log("=" * 60)
    
    Config.OUTPUT_DIR.mkdir(exist_ok=True)
    Config.ARTIFACTS_DIR.mkdir(exist_ok=True)
    
    output_file = str(Config.OUTPUT_DIR / "video. mp4")
    
    # 크레딧 체크
    CreditMonitor.check_all_and_notify(threshold=100)
    
    try:
        # Step 1: Generate product concept
        log("\n[STEP 1] Generating product concept...")
        
        try:
            from shorts.ai_storyline_generator import AIStorylineGenerator
            generator = AIStorylineGenerator()
            product = generator.generate_daily_product_topic()
        except Exception as e:
            log(f"[STORY] AI failed: {e}, using defaults")
            product = {
                "product_name": "스마트 라이프",
                "tagline": "더 나은 내일",
                "emotional_hook": "당신의 삶을 바꿀 혁신",
            }
        
        product_name = product.get('product_name', '스마트 제품')
        log(f"[STORY] Product: {product_name}")
        
        # Step 2: Build cinematic prompt (English)
        log("\n[STEP 2] Building cinematic prompt...")
        prompt = build_cinematic_prompt(product)
        log(f"[PROMPT] {len(prompt)} chars")
        
        # Step 3: Generate video
        log("\n[STEP 3] Generating video...")
        video_gen = VideoGenerator()
        success, used_service = video_gen.generate(prompt, output_file, product)
        
        if not success:
            raise Exception("All methods failed")
        
        log(f"\n[SUCCESS] Generated with:  {used_service}")
        
        # Step 4: Validate
        log("\n[STEP 4] Validating...")
        
        if not Path(output_file).exists():
            raise Exception("Video file not found")
        
        size = Path(output_file).stat().st_size
        log(f"[VALIDATE] Size: {size // 1024} KB")
        
        if size < 50000:
            raise Exception(f"Video too small: {size} bytes")
        
        # Step 5: Generate affiliate links
        log("\n[STEP 5] Generating affiliate links...")
        links = AffiliateLinkGenerator.generate_all_links(product_name)
        
        # Step 6: Upload to YouTube
        log("\n[STEP 6] Uploading to YouTube...")
        
        title = f"{product_name} - {product.get('tagline', '')}"[: 100]
        
        # 한글 설명 + 어필리에이트 링크
        description = f"""
{product.get('emotional_hook', '')}

✨ {product_name}

🛒 구매 링크: 
📦 쿠팡:  {links['coupang']}
🌐 아마존: {links['amazon']}
🔍 네이버: {links['naver']}

#shorts #추천 #꿀템 #쇼핑 #리뷰
""".strip()
        
        try:
            from shorts.youtube_uploader import upload_video
            
            video_id = upload_video(
                file_path=output_file,
                title=title,
                description=description,
                privacy=Config.YOUTUBE_PRIVACY
            )
            
            video_url = f"https://youtube.com/shorts/{video_id}"
            log(f"\n[DONE] ✅ URL: {video_url}")
            
            # 텔레그램 알림 (링크 포함)
            send_telegram(
                f"🎬 업로드 완료!\n\n"
                f"📦 {product_name}\n"
                f"🎥 {used_service}\n"
                f"🔗 {video_url}\n\n"
                f"🛒 쿠팡: {links['coupang'][: 60]}...\n"
                f"🌐 아마존: {links['amazon'][:60]}...",
                True,
                include_logs=True
            )
                
        except Exception as e: 
            log(f"[UPLOAD] Error: {e}")
            send_telegram(
                f"영상 생성 완료, 업로드 실패\n\n🎥 {used_service}\n❌ {str(e)[:100]}",
                False,
                include_logs=True
            )
        
        return True
        
    except Exception as e:
        log(f"\n[FAILED] ❌ {e}")
        send_telegram(f"실패: {str(e)[:200]}", False, include_logs=True)
        return False


if __name__ == "__main__": 
    success = main()
    sys.exit(0 if success else 1)
