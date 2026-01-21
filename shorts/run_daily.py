#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Daily Shorts Pipeline - High Quality Only
Runway Direct > Pollo (모든 모델 통합) > Replicate > Stability > Luma Direct
NO FFmpeg fallback - quality first!
"""

import os
import sys
import time
import hmac
import hashlib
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
    # Runway AI (구독 중)
    RUNWAY_API_KEY = os.getenv("RUNWAY_API_KEY")
    RUNWAY_BASE_URL = "https://api.dev.runwayml.com/v1"
    
    # Pollo AI (통합 - Kling/Luma/Pika/Minimax/Runway 모두 포함)
    POLLO_API_KEY = os.getenv("POLLO_API_KEY")
    POLLO_BASE_URL = "https://pollo.ai/api/platform/generation"
    
    # Replicate (무료 티어)
    REPLICATE_API_TOKEN = os.getenv("REPLICATE_API_TOKEN")
    
    # Stability AI (무료 티어)
    STABILITY_API_KEY = os.getenv("STABILITY_API_KEY")
    
    # Luma AI 직접 (무료 티어)
    LUMA_API_KEY = os.getenv("LUMA_API_KEY")
    
    # YouTube
    YOUTUBE_PRIVACY = os.getenv("YOUTUBE_PRIVACY", "unlisted")
    
    # Telegram
    TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
    TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
    
    # Coupang Partners
    COUPANG_ACCESS_KEY = os.getenv("COUPANG_ACCESS_KEY")
    COUPANG_SECRET_KEY = os.getenv("COUPANG_SECRET_KEY")
    COUPANG_PARTNER_ID = os.getenv("COUPANG_PARTNERS_PARTNER_ID")
    
    # Amazon
    AMAZON_PA_PARTNER_TAG = os.getenv("AMAZON_PA_PARTNER_TAG")
    
    # Output
    OUTPUT_DIR = Path("out")
    ARTIFACTS_DIR = Path("artifacts")


# ============================================================
# Logging & Telegram
# ============================================================

_telegram_sent = False
_log_buffer = []

def log(message: str) -> None:
    print(message)
    _log_buffer.append(message)

def send_telegram(message: str, success: bool = True, force: bool = False, include_logs: bool = False) -> None:
    global _telegram_sent
    if _telegram_sent and not force:
        return
    
    if not Config.TELEGRAM_BOT_TOKEN or not Config.TELEGRAM_CHAT_ID:
        return
    
    try:
        if include_logs and _log_buffer: 
            key_logs = [l for l in _log_buffer if any(k in l for k in [
                "[SUCCESS]", "[FAILED]", "[RUNWAY]", "[POLLO]", "[KLING]", "[LUMA]",
                "[PIKA]", "[MINIMAX]", "[REPLICATE]", "[STABILITY]", "[CREDIT]",
                "[UPLOAD]", "[YOUTUBE]", "error", "Error", "[DONE]", "[COUPANG]", "[AMAZON]"
            ])]
            if key_logs: 
                log_text = "\n".join(key_logs[-25:])
                message += f"\n\n📋 로그:\n<code>{log_text[: 2500]}</code>"
        
        requests.post(
            f"https://api.telegram.org/bot{Config.TELEGRAM_BOT_TOKEN}/sendMessage",
            json={"chat_id": Config.TELEGRAM_CHAT_ID, "text": f"{'✅' if success else '❌'} [Shorts]\n\n{message}", "parse_mode": "HTML"},
            timeout=10
        )
        if not force:
            _telegram_sent = True
    except Exception as e:
        print(f"[TELEGRAM] Error: {e}")


# ============================================================
# Affiliate Link Generator
# ============================================================

class AffiliateLinkGenerator:
    @staticmethod
    def generate_coupang_link(keyword: str) -> str:
        encoded = urllib.parse.quote(keyword)
        
        if not all([Config.COUPANG_ACCESS_KEY, Config. COUPANG_SECRET_KEY, Config.COUPANG_PARTNER_ID]):
            log("[COUPANG] API keys not configured")
            return f"https://www.coupang.com/np/search?q={encoded}"
        
        try:
            method = "POST"
            path = "/v2/providers/affiliate_open_api/apis/openapi/v1/deeplink"
            datetime_now = datetime.now(timezone.utc).strftime("%y%m%dT%H%M%SZ")
            original_url = f"https://www.coupang.com/np/search?q={encoded}"
            
            message = datetime_now + method + path
            signature = hmac.new(
                Config.COUPANG_SECRET_KEY.encode('utf-8'),
                message.encode('utf-8'),
                hashlib.sha256
            ).hexdigest()
            
            auth = f"CEA algorithm=HmacSHA256, access-key={Config.COUPANG_ACCESS_KEY}, signed-date={datetime_now}, signature={signature}"
            
            response = requests.post(
                f"https://api-gateway.coupang.com{path}",
                json={"coupangUrls": [original_url]},
                headers={"Authorization": auth, "Content-Type": "application/json"},
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                if data.get("data") and len(data["data"]) > 0:
                    log("[COUPANG] Affiliate link generated")
                    return data["data"][0].get("shortenUrl", original_url)
            
            return original_url
        except Exception as e: 
            log(f"[COUPANG] Link error: {e}")
            return f"https://www.coupang.com/np/search? q={encoded}"
    
    @staticmethod
    def generate_amazon_link(keyword: str) -> str:
        encoded = urllib.parse.quote(keyword)
        if Config.AMAZON_PA_PARTNER_TAG:
            log(f"[AMAZON] Using partner tag: {Config.AMAZON_PA_PARTNER_TAG}")
            return f"https://www.amazon.com/s?k={encoded}&tag={Config.AMAZON_PA_PARTNER_TAG}"
        else:
            return f"https://www.amazon.com/s?k={encoded}"
    
    @staticmethod
    def generate_naver_link(keyword: str) -> str:
        encoded = urllib.parse.quote(keyword)
        return f"https://search.shopping.naver.com/search/all?query={encoded}"
    
    @classmethod
    def generate_all_links(cls, product_name: str) -> Dict[str, str]: 
        log(f"[LINKS] Generating affiliate links for: {product_name}")
        return {
            "coupang": cls.generate_coupang_link(product_name),
            "amazon": cls.generate_amazon_link(product_name),
            "naver":  cls.generate_naver_link(product_name)
        }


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
                log(f"[CREDIT] Runway AI: {balance} credits")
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
                    alerts.append(f"⚠️ Runway AI:  {runway['balance']} 크레딧")
            except: 
                pass
        
        if alerts: 
            send_telegram("💳 크레딧 부족 알림\n\n" + "\n".join(alerts), success=False, force=True)


# ============================================================
# Video Download Helper
# ============================================================

def download_video(url: str, output_path: str, service: str) -> bool:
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

IMPORTANT: NO TEXT, NO WORDS, NO LETTERS, NO SUBTITLES.
Pure visual storytelling only. Clean product shots without any text overlays.
""".strip()[:2000]


# ============================================================
# Runway AI Client (직접 API - 구독 중)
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
                        model=model,
                        prompt_text=prompt[:1000],
                        ratio="720:1280",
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
                        
                        if video_url and download_video(video_url, output_path, "RUNWAY"):
                            return True
                except Exception as e:
                    log(f"[RUNWAY] SDK model {model} error:  {e}")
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
                    json={"model": model, "promptText": prompt[:1000], "ratio": "720:1280", "duration": 8, "audio": True},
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
        log(f"[RUNWAY] Waiting for task: {task_id}")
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
# Pollo AI Client (통합 - 모든 모델 Failover)
# ============================================================

class PolloAIClient: 
    """
    Pollo를 통해 여러 AI 모델 통합 사용
    Failover 순서:  Kling > Luma > Pika > Runway Gen3 > Minimax > Pollo
    """
    
    MODEL_CONFIGS = {
        # Kling 모델들 (고퀄리티)
        "kling/kling-v2-master": {"length": 5, "resolution": "1080p"},
        "kling/kling-v2-0": {"length": 5, "resolution": "1080p"},
        "kling/kling-v1-6": {"length": 5, "resolution": "1080p"},
        # Luma 모델들
        "luma/luma-ray-2-0": {"length": 5, "resolution": "1080p"},
        "luma/luma-ray-1-6": {"length": 5, "resolution": "1080p"},
        # Pika 모델들
        "pika/pika-v2-0": {"length": 5, "resolution":  "1080p"},
        "pika/pika-v1-5": {"length": 5, "resolution":  "1080p"},
        # Runway Gen3 (Pollo 경유)
        "runway/gen3a-turbo": {"length": 5, "resolution": "1080p"},
        # Minimax
        "minimax/minimax-video-01": {"length":  5, "resolution": "1080p"},
        # Haiper
        "haiper/haiper-video-2": {"length": 4, "resolution": "1080p"},
        # Pollo 자체 모델
        "pollo/pollo-v2-0": {"length": 5, "resolution": "1080p"},
        "pollo/pollo-v1-5": {"length": 6, "resolution": "1080p"},
    }
    
    def __init__(self):
        self.api_key = Config.POLLO_API_KEY
        self.base_url = Config.POLLO_BASE_URL
        self.models = list(self.MODEL_CONFIGS.keys())
    
    def generate(self, prompt: str, output_path:  str) -> bool:
        if not self.api_key:
            log("[POLLO] API key not configured")
            return False
        
        log(f"[POLLO] Trying {len(self.models)} models (Kling/Luma/Pika/Runway/Minimax/Haiper/Pollo)...")
        
        for i, model in enumerate(self.models, 1):
            model_provider = model.split("/")[0].upper()
            log(f"\n[POLLO] [{i}/{len(self.models)}] {model_provider}:  {model}")
            
            config = self.MODEL_CONFIGS.get(model, {"length": 5, "resolution": "720p"})
            
            try: 
                response = requests.post(
                    f"{self.base_url}/{model}",
                    json={
                        "input": {
                            "prompt": prompt[:500],
                            "length": config["length"],
                            "resolution": config["resolution"],
                            "aspectRatio": "9:16",
                            "generateAudio": True
                        }
                    },
                    headers={"x-api-key": self.api_key, "Content-Type": "application/json"},
                    timeout=60
                )
                
                log(f"[{model_provider}] Response: {response.status_code}")
                
                if response.status_code == 200:
                    result = response.json()
                    task_id = result.get("taskId") or result.get("id")
                    if task_id: 
                        log(f"[{model_provider}] Task ID: {task_id}")
                        if self._wait_for_task(task_id, output_path, model_provider):
                            return True
                
                elif response.status_code in [402, 403]:
                    error_msg = "Credits issue"
                    try:
                        error_msg = response.json().get('message', error_msg)
                    except:
                        pass
                    log(f"[{model_provider}] Credits issue: {error_msg}")
                    continue
                
                elif response.status_code == 404:
                    log(f"[{model_provider}] Model not available")
                    continue
                
                else:
                    log(f"[{model_provider}] Error: {response.text[:200]}")
                    continue
                    
            except Exception as e:
                log(f"[{model_provider}] Error: {e}")
                continue
        
        log("[POLLO] All models failed")
        return False
    
    def _wait_for_task(self, task_id: str, output_path: str, model_name: str = "POLLO") -> bool:
        log(f"[{model_name}] Waiting for task:  {task_id}")
        max_wait, start = 600, time.time()
        
        while time.time() - start < max_wait:
            try: 
                response = requests.get(
                    f"https://pollo.ai/api/platform/task/{task_id}",
                    headers={"x-api-key":  self.api_key},
                    timeout=30
                )
                
                if response.status_code == 200:
                    data = response.json()
                    status = str(data.get("status", "")).lower()
                    log(f"[{model_name}] Status: {status} ({int(time.time()-start)}s)")
                    
                    if status in ["completed", "success", "done", "succeeded"]:
                        video_url = (
                            data.get("output", {}).get("video") or
                            data.get("videoUrl") or
                            data.get("video_url") or
                            data.get("url")
                        )
                        if video_url:
                            return download_video(video_url, output_path, model_name)
                    
                    if status in ["failed", "error"]:
                        log(f"[{model_name}] Task failed: {data.get('error', 'Unknown')}")
                        return False
                        
            except Exception as e:
                log(f"[{model_name}] Poll error: {e}")
            
            time.sleep(10)
        
        log(f"[{model_name}] Timeout")
        return False


# ============================================================
# Replicate Client (무료 티어)
# ============================================================

class ReplicateClient:
    def __init__(self):
        self.api_token = Config.REPLICATE_API_TOKEN
    
    def generate(self, prompt: str, output_path:  str) -> bool:
        if not self.api_token:
            log("[REPLICATE] API token not configured")
            return False
        
        log("[REPLICATE] Starting generation...")
        
        try:
            import replicate
            os.environ["REPLICATE_API_TOKEN"] = self.api_token
            
            models = [
                "anotherjesse/zeroscope-v2-xl: 9f747673945c62801b13b84701c783929c0ee784e4748ec062204894dda1a351",
                "cjwbw/damo-text-to-video: 1e205ea73084bd17a0a3b43396e49ba0d6bc2e754e9283b2df49fad2dcf95755",
            ]
            
            for model in models: 
                model_name = model.split("/")[0]
                log(f"[REPLICATE] Trying model:  {model_name}")
                
                try:
                    output = replicate.run(
                        model,
                        input={"prompt": prompt[:500], "num_frames": 24, "fps": 8}
                    )
                    
                    if output: 
                        video_url = output if isinstance(output, str) else (output[0] if isinstance(output, list) else None)
                        if video_url: 
                            log(f"[REPLICATE] Video URL obtained")
                            if download_video(video_url, output_path, "REPLICATE"):
                                return True
                except Exception as e: 
                    log(f"[REPLICATE] Model {model_name} error: {e}")
                    continue
        except ImportError: 
            log("[REPLICATE] replicate package not installed")
        except Exception as e: 
            log(f"[REPLICATE] Error: {e}")
        
        log("[REPLICATE] All models failed")
        return False


# ============================================================
# Stability AI Client (무료 티어)
# ============================================================

class StabilityClient:
    def __init__(self):
        self.api_key = Config.STABILITY_API_KEY
        self.base_url = "https://api.stability.ai/v2beta"
    
    def generate(self, prompt: str, output_path: str) -> bool:
        if not self.api_key:
            log("[STABILITY] API key not configured")
            return False
        
        log("[STABILITY] Starting generation...")
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type":  "application/json"
        }
        
        try: 
            response = requests.post(
                f"{self.base_url}/image-to-video",
                headers=headers,
                json={
                    "text_prompts": [{"text": prompt[:500]}],
                    "cfg_scale": 7,
                    "motion_bucket_id": 127,
                    "seed": 0
                },
                timeout=120
            )
            
            log(f"[STABILITY] Response: {response.status_code}")
            
            if response.status_code == 200:
                result = response.json()
                generation_id = result.get("id")
                
                if generation_id:
                    log(f"[STABILITY] Generation ID: {generation_id}")
                    if self._wait_for_result(generation_id, output_path):
                        return True
            else:
                log(f"[STABILITY] Error: {response.text[:200]}")
                
        except Exception as e:
            log(f"[STABILITY] Error: {e}")
        
        log("[STABILITY] Failed")
        return False
    
    def _wait_for_result(self, generation_id: str, output_path: str) -> bool:
        max_wait, start = 300, time.time()
        headers = {"Authorization": f"Bearer {self.api_key}"}
        
        while time.time() - start < max_wait: 
            try:
                response = requests.get(
                    f"{self.base_url}/image-to-video/result/{generation_id}",
                    headers=headers,
                    timeout=30
                )
                
                if response.status_code == 200:
                    if response.headers.get('content-type', '').startswith('video'):
                        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
                        with open(output_path, 'wb') as f:
                            f.write(response.content)
                        size = Path(output_path).stat().st_size
                        if size > 50000: 
                            log(f"[STABILITY] Success! Size: {size // 1024} KB")
                            return True
                elif response.status_code == 202:
                    log(f"[STABILITY] Processing... ({int(time.time()-start)}s)")
                else:
                    log(f"[STABILITY] Error: {response.status_code}")
                    return False
            except Exception as e:
                log(f"[STABILITY] Poll error: {e}")
            time.sleep(10)
        log("[STABILITY] Timeout")
        return False


# ============================================================
# Luma AI Direct Client (무료 티어 - 백업)
# ============================================================

class LumaDirectClient:
    def __init__(self):
        self.api_key = Config.LUMA_API_KEY
        self.base_url = "https://api.lumalabs.ai/dream-machine/v1"
    
    def generate(self, prompt: str, output_path: str) -> bool:
        if not self.api_key:
            log("[LUMA-DIRECT] API key not configured")
            return False
        
        log("[LUMA-DIRECT] Starting generation...")
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type":  "application/json"
        }
        
        try: 
            response = requests.post(
                f"{self.base_url}/generations",
                headers=headers,
                json={
                    "prompt": prompt[:500],
                    "aspect_ratio": "9:16",
                    "loop":  False
                },
                timeout=60
            )
            
            log(f"[LUMA-DIRECT] Response: {response.status_code}")
            
            if response.status_code in [200, 201]:
                result = response.json()
                generation_id = result.get("id")
                
                if generation_id:
                    log(f"[LUMA-DIRECT] Generation ID: {generation_id}")
                    if self._wait_for_result(generation_id, output_path):
                        return True
            else:
                log(f"[LUMA-DIRECT] Error: {response.text[:200]}")
                
        except Exception as e: 
            log(f"[LUMA-DIRECT] Error:  {e}")
        
        log("[LUMA-DIRECT] Failed")
        return False
    
    def _wait_for_result(self, generation_id:  str, output_path: str) -> bool:
        max_wait, start = 600, time.time()
        headers = {"Authorization": f"Bearer {self.api_key}"}
        
        while time.time() - start < max_wait: 
            try:
                response = requests.get(
                    f"{self.base_url}/generations/{generation_id}",
                    headers=headers,
                    timeout=30
                )
                
                if response.status_code == 200:
                    data = response.json()
                    state = data.get("state", "")
                    log(f"[LUMA-DIRECT] State: {state} ({int(time.time()-start)}s)")
                    
                    if state == "completed":
                        video_url = data.get("assets", {}).get("video")
                        if video_url:
                            return download_video(video_url, output_path, "LUMA-DIRECT")
                    elif state == "failed": 
                        log(f"[LUMA-DIRECT] Generation failed: {data.get('failure_reason')}")
                        return False
            except Exception as e: 
                log(f"[LUMA-DIRECT] Poll error: {e}")
            time.sleep(10)
        log("[LUMA-DIRECT] Timeout")
        return False


# ============================================================
# Video Generator Manager (NO FFmpeg!)
# ============================================================

class VideoGenerator:
    def __init__(self):
        self.services:  List[Tuple[str, Any]] = []
        
        # Failover 순서: 
        # 1. Runway 직접 (구독 중)
        # 2. Pollo 통합 (Kling/Luma/Pika/Runway/Minimax/Haiper/Pollo)
        # 3. Replicate (무료)
        # 4. Stability AI (무료)
        # 5. Luma 직접 (무료)
        
        if Config.RUNWAY_API_KEY: 
            self.services.append(("Runway AI (Direct)", RunwayAIClient()))
            log("[INIT] Runway AI (Direct): ✓")
        
        if Config.POLLO_API_KEY:
            self.services.append(("Pollo AI (Kling/Luma/Pika/Haiper)", PolloAIClient()))
            log("[INIT] Pollo AI (통합): ✓")
        
        if Config.REPLICATE_API_TOKEN:
            self.services.append(("Replicate", ReplicateClient()))
            log("[INIT] Replicate: ✓")
        
        if Config.STABILITY_API_KEY: 
            self.services.append(("Stability AI", StabilityClient()))
            log("[INIT] Stability AI: ✓")
        
        if Config.LUMA_API_KEY:
            self.services.append(("Luma AI (Direct)", LumaDirectClient()))
            log("[INIT] Luma AI (Direct): ✓")
        
        log(f"[INIT] {len(self.services)} AI services ready")
        
        if len(self.services) == 0:
            log("[WARNING] No AI services configured!")
    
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
        
        # NO FFmpeg fallback - 고퀄만! 
        log("\n[GEN] ❌ All AI services failed. No video generated.")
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
        log(f"[STORY] Product:  {product_name}")
        
        log("\n[STEP 2] Building cinematic prompt...")
        prompt = build_cinematic_prompt(product)
        log(f"[PROMPT] {len(prompt)} chars (English, no text)")
        
        log("\n[STEP 3] Generating video...")
        video_gen = VideoGenerator()
        success, used_service = video_gen.generate(prompt, output_file, product)
        
        if not success:
            log("\n[FAILED] ❌ No high-quality video generated. Skipping upload.")
            send_telegram(
                f"❌ 영상 생성 실패\n\n"
                f"📦 {product_name}\n"
                f"💡 모든 AI 서비스가 실패했습니다.\n"
                f"🔧 크레딧을 확인하거나 API 키를 추가해주세요.",
                False, include_logs=True
            )
            return False
        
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
        title = f"{product_name} - {product.get('tagline', '')}"[:100]
        
        description = f"""{product.get('emotional_hook', '')}

✨ {product_name}

━━━━━━━━━━━━━━━━━━━━
🛒 구매 링크 (클릭하세요!)
━━━━━━━━━━━━━━━━━━━━

📦 쿠팡에서 보기: 
{links['coupang']}

🌐 아마존에서 보기:
{links['amazon']}

🔍 네이버에서 보기:
{links['naver']}

━━━━━━━━━━━━━━━━━━━━

🔔 구독과 좋아요 부탁드려요! 

#shorts #추천 #꿀템 #쇼핑 #리뷰 #광고"""
        
        try:
            from shorts.youtube_uploader import upload_video
            video_id = upload_video(file_path=output_file, title=title, description=description, privacy=Config.YOUTUBE_PRIVACY)
            video_url = f"https://youtube.com/shorts/{video_id}"
            log(f"\n[DONE] ✅ URL: {video_url}")
            
            send_telegram(
                f"🎬 업로드 완료!\n\n📦 {product_name}\n🎥 {used_service}\n🔗 {video_url}\n\n"
                f"🛒 쿠팡:  {links['coupang'][: 60]}...\n🌐 아마존: {links['amazon'][:60]}...",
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
