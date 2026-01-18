#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Daily Shorts Pipeline - Multi-service Failover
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
    
    # AI Video Services
    RUNWAY_API_KEY = os.getenv("RUNWAY_API_KEY")
    RUNWAY_BASE_URL = "https://api.dev.runwayml.com/v1"
    
    POLLO_API_KEY = os.getenv("POLLO_API_KEY")
    POLLO_BASE_URL = "https://pollo.ai/api/platform/generation"
    
    KLINGAI_ACCESS_KEY = os.getenv("KLINGAI_ACCESS_KEY")
    KLINGAI_SECRET_KEY = os.getenv("KLINGAI_SECRET_KEY")
    KLINGAI_BASE_URL = "https://api.klingai.com/v1"
    
    # Hugging Face (무료)
    HUGGINGFACE_API_TOKEN = os.getenv("HUGGINGFACE_API_TOKEN")
    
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
        """쿠팡 파트너스 링크 생성"""
        encoded = urllib.parse.quote(keyword)
        
        if not all([Config.COUPANG_ACCESS_KEY, Config.COUPANG_SECRET_KEY, Config.COUPANG_PARTNER_ID]):
            log("[COUPANG] API keys not configured, using search link")
            return f"https://www.coupang.com/np/search?q={encoded}"
        
        try:
            method = "POST"
            path = "/v2/providers/affiliate_open_api/apis/openapi/v1/deeplink"
            datetime_now = datetime.now(timezone.utc).strftime("%y%m%dT%H%M%SZ")
            original_url = f"https://www.coupang.com/np/search?q={encoded}"
            
            request_body = {"coupangUrls": [original_url]}
            
            message = datetime_now + method + path
            signature = hmac.new(
                Config.COUPANG_SECRET_KEY.encode('utf-8'),
                message.encode('utf-8'),
                hashlib.sha256
            ).hexdigest()
            
            auth = f"CEA algorithm=HmacSHA256, access-key={Config.COUPANG_ACCESS_KEY}, signed-date={datetime_now}, signature={signature}"
            
            response = requests.post(
                f"https://api-gateway.coupang.com{path}",
                json=request_body,
                headers={"Authorization": auth, "Content-Type": "application/json"},
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                if data.get("data") and len(data["data"]) > 0:
                    link = data["data"][0].get("shortenUrl", original_url)
                    log(f"[COUPANG] Affiliate link generated")
                    return link
            
            return original_url
            
        except Exception as e:
            log(f"[COUPANG] Link error: {e}")
            return f"https://www.coupang.com/np/search?q={encoded}"
    
    @staticmethod
    def generate_amazon_link(keyword: str) -> str:
        """아마존 어필리에이트 링크 생성"""
        encoded = urllib.parse.quote(keyword)
        
        if Config.AMAZON_PARTNER_TAG:
            log(f"[AMAZON] Using partner tag: {Config.AMAZON_PARTNER_TAG}")
            return f"https://www.amazon.com/s?k={encoded}&tag={Config.AMAZON_PARTNER_TAG}"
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
        return {
            "coupang": cls.generate_coupang_link(product_name),
            "amazon": cls.generate_amazon_link(product_name),
            "naver":  cls.generate_naver_link(product_name)
        }


# ============================================================
# Telegram & Logging
# ============================================================

_telegram_sent = False
_log_buffer = []

def log(message: str) -> None:
    print(message)
    _log_buffer.append(message)

def send_telegram(message: str, success: bool = True, force:  bool = False, include_logs: bool = False) -> None:
    global _telegram_sent
    if _telegram_sent and not force: 
        return
    
    if not Config.TELEGRAM_BOT_TOKEN or not Config.TELEGRAM_CHAT_ID:
        return
    
    try:
        if include_logs and _log_buffer:
            key_logs = [l for l in _log_buffer if any(k in l for k in [
                "[SUCCESS]", "[FAILED]", "[RUNWAY]", "[POLLO]", "[KLING]", "[HUGGINGFACE]",
                "[CREDIT]", "[UPLOAD]", "[YOUTUBE]", "error", "Error", "[DONE]", "[COUPANG]", "[AMAZON]"
            ])]
            if key_logs:
                log_text = "\n".join(key_logs[-20:])
                message += f"\n\n📋 로그:\n<code>{log_text[: 2000]}</code>"
        
        requests.post(
            f"https://api.telegram.org/bot{Config.TELEGRAM_BOT_TOKEN}/sendMessage",
            json={"chat_id": Config.TELEGRAM_CHAT_ID, "text": f"{'✅' if success else '⚠️'} [Shorts]\n\n{message}", "parse_mode": "HTML"},
            timeout=10
        )
        if not force:
            _telegram_sent = True
    except Exception as e:
        print(f"[TELEGRAM] Error: {e}")


# ============================================================
# Credit Monitor
# ============================================================

class CreditMonitor:
    @staticmethod
    def check_runway_balance() -> Optional[Dict]: 
        if not Config.RUNWAY_API_KEY:
            return None
        try:
            response = requests.get(
                f"{Config.RUNWAY_BASE_URL}/organization",
                headers={"Authorization": f"Bearer {Config.RUNWAY_API_KEY}", "X-Runway-Version": "2024-11-06"},
                timeout=30
            )
            if response.status_code == 200:
                data = response.json()
                balance = 0
                if "credits" in data:
                    credits_data = data["credits"]
                    balance = credits_data.get("balance", 0) if isinstance(credits_data, dict) else credits_data
                log(f"[CREDIT] Runway AI:  {balance} credits")
                return {"service": "Runway AI", "balance": balance}
        except Exception as e:
            log(f"[CREDIT] Runway error: {e}")
        return None
    
    @classmethod
    def check_all_and_notify(cls, threshold: int = 100):
        log("\n[CREDIT] Checking service balances...")
        alerts = []
        
        runway = cls.check_runway_balance()
        if runway:
            try:
                if float(runway.get('balance', 0)) < threshold:
                    alerts.append(f"⚠️ Runway AI: {runway['balance']} 크레딧")
            except: 
                pass
        
        if alerts:
            send_telegram("💳 크레딧 부족 알림\n\n" + "\n".join(alerts), success=False, force=True)


# ============================================================
# Video Download Helper
# ============================================================

def download_video(url: str, output_path:  str, service: str) -> bool:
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
    return """
Cinematic commercial advertisement, Hollywood quality production.  
A stunning premium product showcase video with elegant presentation.
Luxury lifestyle product reveal in a sophisticated dark studio setting. 

Visual style: 
- ARRI Alexa camera look with anamorphic lens flare
- Professional three-point cinematic lighting
- Shallow depth of field, f/1.4 bokeh effect
- Dramatic rim lighting with volumetric fog
- Smooth dolly and crane camera movements
- Slow motion product reveal at 120fps
- Color graded with teal and orange cinematic LUT

Scene:  Elegant dark studio with subtle golden particle effects. 
A premium lifestyle product slowly emerges from darkness with dramatic spotlight.
Luxurious aesthetic, high-end fashion commercial atmosphere. 

IMPORTANT:  NO TEXT, NO WORDS, NO LETTERS, NO SUBTITLES. 
Pure visual storytelling only. Clean product shots without any text overlays.
""".strip()[:2000]


# ============================================================
# Runway AI Client
# ============================================================

class RunwayAIClient:
    TEXT_TO_VIDEO_MODELS = ["veo3.1", "veo3.1_fast", "veo3"]
    
    def __init__(self):
        self.api_key = Config.RUNWAY_API_KEY
        self.base_url = Config.RUNWAY_BASE_URL
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "X-Runway-Version":  "2024-11-06"
        }
    
    def generate(self, prompt: str, output_path: str) -> bool:
        if not self.api_key:
            log("[RUNWAY] API key not configured")
            return False
        
        log("[RUNWAY] Starting generation...")
        
        if self._generate_with_sdk(prompt, output_path):
            return True
        
        log("[RUNWAY] SDK failed, trying REST API...")
        return self._generate_with_rest(prompt, output_path)
    
    def _generate_with_sdk(self, prompt: str, output_path: str) -> bool:
        try:
            from runwayml import RunwayML
            os.environ["RUNWAYML_API_SECRET"] = self.api_key
            client = RunwayML()
            
            for model in self.TEXT_TO_VIDEO_MODELS:
                log(f"[RUNWAY] SDK - Model: {model}")
                try:
                    task = client.text_to_video.create(
                        model=model, prompt_text=prompt[: 1000], ratio="720:1280", duration=8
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
                        
                        if video_url and download_video(video_url, output_path, "RUNWAY"):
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
        for model in self.TEXT_TO_VIDEO_MODELS:
            log(f"[RUNWAY] REST API - Model: {model}")
            try:
                response = requests.post(
                    f"{self.base_url}/text_to_video",
                    headers=self.headers,
                    json={"model": model, "promptText": prompt[: 1000], "ratio": "720:1280", "duration": 8, "audio": True},
                    timeout=60
                )
                log(f"[RUNWAY] Response: {response.status_code}")
                
                if response.status_code in [200, 201]:
                    task_id = response.json().get("id")
                    if task_id:
                        log(f"[RUNWAY] Task ID: {task_id}")
                        if self._wait_for_task(task_id, output_path):
                            return True
                elif response.status_code in [401, 402]:
                    log(f"[RUNWAY] Auth/Credits error: {response.text[: 200]}")
                    break
            except Exception as e:
                log(f"[RUNWAY] REST error: {e}")
        return False
    
    def _wait_for_task(self, task_id: str, output_path: str) -> bool:
        log(f"[RUNWAY] Waiting for task:  {task_id}")
        max_wait, start = 600, time.time()
        
        while time.time() - start < max_wait:
            try: 
                response = requests.get(f"{self.base_url}/tasks/{task_id}", headers=self.headers, timeout=30)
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
# Kling AI Client (수정됨)
# ============================================================

class KlingAIClient: 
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
                "exp": int((now + timedelta(hours=1)).timestamp()),
                "nbf": int((now - timedelta(seconds=5)).timestamp())
            }
            return jwt.encode(payload, self.secret_key, algorithm="HS256")
        except Exception as e:
            log(f"[KLING] JWT error: {e}")
            return None
    
    def generate(self, prompt: str, output_path: str) -> bool:
        if not self.access_key or not self.secret_key:
            log("[KLING] API keys not configured")
            return False
        
        token = self._get_token()
        if not token:
            return False
        
        log(f"[KLING] Starting generation...")
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        
        for model in self.MODELS: 
            log(f"[KLING] Trying model: {model}")
            try:
                # 모델 이름 형식 수정
                payload = {
                    "model_name": model,
                    "prompt":  prompt[:500],
                    "duration": "5",
                    "aspect_ratio": "9:16",
                    "mode": "std"  # standard mode
                }
                
                response = requests.post(
                    f"{self.base_url}/videos/text2video",
                    headers=headers,
                    json=payload,
                    timeout=60
                )
                
                log(f"[KLING] Response: {response.status_code}")
                log(f"[KLING] Body: {response.text[: 300]}")
                
                if response.status_code == 200:
                    result = response.json()
                    if result.get("code") == 0:
                        task_id = result.get("data", {}).get("task_id")
                        if task_id:
                            log(f"[KLING] Task created: {task_id}")
                            if self._wait_for_task(task_id, output_path):
                                return True
                    else:
                        log(f"[KLING] API Error: {result.get('message')}")
                elif response.status_code == 429:
                    error_data = response.json()
                    log(f"[KLING] Rate limit/Balance error: {error_data.get('message')}")
                    # 다음 모델 시도하지 않고 중단
                    if error_data.get("code") == 1102:
                        break
            except Exception as e:
                log(f"[KLING] Error: {e}")
        
        log("[KLING] All models failed")
        return False
    
    def _wait_for_task(self, task_id: str, output_path: str) -> bool:
        log(f"[KLING] Waiting for task: {task_id}")
        max_wait, start = 900, time.time()
        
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
                    log(f"[KLING] Status: {status} ({int(time.time()-start)}s)")
                    
                    if status == "succeed":
                        videos = data.get("task_result", {}).get("videos", [])
                        if videos and videos[0].get("url"):
                            return download_video(videos[0]["url"], output_path, "KLING")
                    if status == "failed":
                        log(f"[KLING] Task failed: {data.get('task_status_msg')}")
                        return False
            except Exception as e:
                log(f"[KLING] Poll error: {e}")
            time.sleep(15)
        log("[KLING] Timeout")
        return False


# ============================================================
# Pollo AI Client
# ============================================================

class PolloAIClient:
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
        if not self.api_key:
            log("[POLLO] API key not configured")
            return False
        
        log(f"[POLLO] Trying {len(self.models)} models...")
        
        for i, model in enumerate(self.models, 1):
            log(f"[POLLO] [{i}/{len(self.models)}] Model: {model}")
            config = self.MODEL_CONFIGS.get(model, {"length": 5, "resolution": "720p"})
            
            try:
                response = requests.post(
                    f"{self.base_url}/{model}",
                    json={"input": {"prompt": prompt, "length": config["length"], "resolution": config["resolution"], "aspectRatio": "9:16", "generateAudio": True}},
                    headers={"x-api-key": self.api_key, "Content-Type": "application/json"},
                    timeout=60
                )
                
                log(f"[POLLO] Response: {response.status_code}")
                
                if response.status_code == 200:
                    task_id = response.json().get("taskId") or response.json().get("id")
                    if task_id and self._wait_for_task(task_id, output_path):
                        return True
                elif response.status_code in [402, 403]:
                    log("[POLLO] Credits issue")
                    continue
            except Exception as e:
                log(f"[POLLO] Error: {e}")
        
        log("[POLLO] All models failed")
        return False
    
    def _wait_for_task(self, task_id: str, output_path:  str) -> bool:
        max_wait, start = 600, time.time()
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
# Hugging Face Client (무료) - URL 수정됨
# ============================================================

class HuggingFaceClient:
    """Hugging Face Inference API - 무료 Text-to-Video"""
    
    MODELS = [
        "ali-vilab/text-to-video-ms-1.7b",
        "damo-vilab/text-to-video-ms-1.7b",
    ]
    
    def __init__(self):
        self.api_token = Config.HUGGINGFACE_API_TOKEN
        # 새 URL로 변경
        self.base_url = "https://router.huggingface.co/hf-inference/models"
    
    def generate(self, prompt: str, output_path: str) -> bool:
        if not self.api_token:
            log("[HUGGINGFACE] API token not configured")
            return False
        
        log("[HUGGINGFACE] Starting generation...")
        headers = {"Authorization": f"Bearer {self.api_token}"}
        
        for model in self.MODELS: 
            log(f"[HUGGINGFACE] Trying model: {model}")
            
            try:
                response = requests.post(
                    f"{self.base_url}/{model}",
                    headers=headers,
                    json={"inputs": prompt[:500]},
                    timeout=300
                )
                
                log(f"[HUGGINGFACE] Response: {response.status_code}")
                
                if response.status_code == 200:
                    content_type = response.headers.get('content-type', '')
                    
                    if 'video' in content_type or 'octet-stream' in content_type:
                        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
                        with open(output_path, 'wb') as f:
                            f.write(response.content)
                        
                        size = Path(output_path).stat().st_size
                        if size > 50000: 
                            log(f"[HUGGINGFACE] Success! Size: {size // 1024} KB")
                            return True
                    else:
                        log(f"[HUGGINGFACE] Unexpected content type: {content_type}")
                
                elif response.status_code == 503:
                    log("[HUGGINGFACE] Model loading, waiting 30s...")
                    time.sleep(30)
                    continue
                else:
                    log(f"[HUGGINGFACE] Error: {response.text[: 200]}")
                    
            except Exception as e:
                log(f"[HUGGINGFACE] Error: {e}")
        
        log("[HUGGINGFACE] All models failed")
        return False


# ============================================================
# FFmpeg Fallback
# ============================================================

class FFmpegFallback:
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
                "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
                "-shortest", output_path
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            
            if result.returncode == 0 and Path(output_path).exists():
                size = Path(output_path).stat().st_size
                if size > 50000:
                    log(f"[FFMPEG] Success! Size: {size // 1024} KB")
                    return True
            log("[FFMPEG] Failed")
            return False
        except Exception as e:
            log(f"[FFMPEG] Error:  {e}")
            return False


# ============================================================
# Video Generator Manager (Failover)
# ============================================================

class VideoGenerator:
    def __init__(self):
        self.services:  List[Tuple[str, Any]] = []
        
        # 우선순위: Runway > Kling > Pollo > HuggingFace > FFmpeg
        if Config.RUNWAY_API_KEY:
            self.services.append(("Runway AI", RunwayAIClient()))
            log("[INIT] Runway AI:  ✓")
        
        if Config.KLINGAI_ACCESS_KEY and Config.KLINGAI_SECRET_KEY:
            self.services.append(("Kling AI", KlingAIClient()))
            log("[INIT] Kling AI: ✓")
        
        if Config.POLLO_API_KEY: 
            self.services.append(("Pollo AI", PolloAIClient()))
            log("[INIT] Pollo AI: ✓")
        
        if Config.HUGGINGFACE_API_TOKEN:
            self.services.append(("HuggingFace", HuggingFaceClient()))
            log("[INIT] HuggingFace: ✓")
        
        log(f"[INIT] {len(self.services)} AI services ready")
    
    def generate(self, prompt: str, output_path: str, product_info: Dict) -> Tuple[bool, str]:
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
    output_file = str(Config.OUTPUT_DIR / "video.mp4")
    
    CreditMonitor.check_all_and_notify(threshold=100)
    
    try:
        log("\n[STEP 1] Generating product concept...")
        try:
            from shorts.ai_storyline_generator import AIStorylineGenerator
            product = AIStorylineGenerator().generate_daily_product_topic()
        except Exception as e:
            log(f"[STORY] AI failed: {e}, using defaults")
            product = {"product_name": "스마트 라이프", "tagline": "더 나은 내일", "emotional_hook": "당신의 삶을 바꿀 혁신"}
        
        product_name = product.get('product_name', '스마트 제품')
        log(f"[STORY] Product: {product_name}")
        
        log("\n[STEP 2] Building cinematic prompt...")
        prompt = build_cinematic_prompt(product)
        log(f"[PROMPT] {len(prompt)} chars (English, no text)")
        
        log("\n[STEP 3] Generating video...")
        video_gen = VideoGenerator()
        success, used_service = video_gen.generate(prompt, output_file, product)
        
        if not success:
            raise Exception("All methods failed")
        
        log(f"\n[SUCCESS] Generated with: {used_service}")
        
        log("\n[STEP 4] Validating...")
        if not Path(output_file).exists():
            raise Exception("Video file not found")
        
        size = Path(output_file).stat().st_size
        log(f"[VALIDATE] Size: {size // 1024} KB")
        
        if size < 50000:
            raise Exception(f"Video too small: {size} bytes")
        
        log("\n[STEP 5] Generating affiliate links...")
        links = AffiliateLinkGenerator.generate_all_links(product_name)
        
        log("\n[STEP 6] Uploading to YouTube...")
        title = f"{product_name} - {product.get('tagline', '')}"[: 100]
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
            video_id = upload_video(file_path=output_file, title=title, description=description, privacy=Config.YOUTUBE_PRIVACY)
            video_url = f"https://youtube.com/shorts/{video_id}"
            log(f"\n[DONE] ✅ URL: {video_url}")
            
            send_telegram(
                f"🎬 업로드 완료!\n\n📦 {product_name}\n🎥 {used_service}\n🔗 {video_url}\n\n"
                f"🛒 쿠팡: {links['coupang'][: 60]}...\n🌐 아마존: {links['amazon'][:60]}...",
                True, include_logs=True
            )
        except Exception as e:
            log(f"[UPLOAD] Error: {e}")
            send_telegram(f"영상 생성 완료, 업로드 실패\n\n🎥 {used_service}\n❌ {str(e)[:100]}", False, include_logs=True)
        
        return True
    except Exception as e:
        log(f"\n[FAILED] ❌ {e}")
        send_telegram(f"실패: {str(e)[:200]}", False, include_logs=True)
        return False


if __name__ == "__main__": 
    success = main()
    sys.exit(0 if success else 1)
