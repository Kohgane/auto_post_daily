#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Daily Shorts Pipeline
Integrated video generation with multiple AI services
"""

import os
import sys
import time
import subprocess
import requests
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List, Tuple

sys.path.insert(0, str(Path(__file__).parent. parent))


# ============================================================
# Configuration - 환경변수 기반, 하드코딩 없음
# ============================================================

class Config:
    """환경변수 기반 설정"""
    
    # Pollo AI
    POLLO_API_KEY = os.getenv("POLLO_API_KEY")
    POLLO_BASE_URL = os. getenv("POLLO_BASE_URL", "https://pollo.ai/api/platform")
    POLLO_MODEL = os. getenv("POLLO_MODEL", "kling/kling-v2-6")  # 기본 모델
    
    # Kling AI (직접 연동)
    KLINGAI_ACCESS_KEY = os.getenv("KLINGAI_ACCESS_KEY")
    KLINGAI_SECRET_KEY = os. getenv("KLINGAI_SECRET_KEY")
    KLINGAI_BASE_URL = os. getenv("KLINGAI_BASE_URL", "https://api.klingai.com/v1")
    
    # Runway ML
    RUNWAY_API_KEY = os.getenv("RUNWAY_API_KEY")
    RUNWAY_BASE_URL = os. getenv("RUNWAY_BASE_URL", "https://api.runwayml.com/v1")
    
    # YouTube
    YOUTUBE_PRIVACY = os.getenv("YOUTUBE_PRIVACY", "unlisted")
    
    # Telegram
    TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
    TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
    
    # Video settings
    VIDEO_DURATION = int(os. getenv("VIDEO_DURATION", "10"))
    VIDEO_ASPECT_RATIO = os.getenv("VIDEO_ASPECT_RATIO", "9:16")
    VIDEO_RESOLUTION = os.getenv("VIDEO_RESOLUTION", "1080p")
    
    # Output
    OUTPUT_DIR = Path(os.getenv("OUTPUT_DIR", "out"))
    ARTIFACTS_DIR = Path(os.getenv("ARTIFACTS_DIR", "artifacts"))


# ============================================================
# Telegram Notification
# ============================================================

def send_telegram(message: str, success: bool = True) -> None:
    """텔레그램 알림 전송"""
    if not Config. TELEGRAM_BOT_TOKEN or not Config.TELEGRAM_CHAT_ID:
        print("[NOTIFY] Telegram not configured")
        return
    
    emoji = "✅" if success else "❌"
    try:
        requests.post(
            f"https://api.telegram.org/bot{Config.TELEGRAM_BOT_TOKEN}/sendMessage",
            json={
                "chat_id": Config.TELEGRAM_CHAT_ID,
                "text": f"{emoji} [AutoPostDaily]\n\n{message}",
                "parse_mode":  "HTML"
            },
            timeout=10
        )
    except Exception as e: 
        print(f"[NOTIFY] Error:  {e}")


# ============================================================
# Video Download Helper
# ============================================================

def download_video(url: str, output_path: str, service: str) -> bool:
    """비디오 다운로드"""
    try:
        print(f"[{service}] Downloading video...")
        response = requests.get(url, timeout=300, stream=True)
        response.raise_for_status()
        
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_path, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
        
        size = Path(output_path).stat().st_size
        print(f"[{service}] Downloaded:  {size / 1024 / 1024:. 2f} MB")
        return size > 10000
        
    except Exception as e:
        print(f"[{service}] Download error: {e}")
        return False


# ============================================================
# Pollo AI Client (Failover 지원)
# ============================================================

class PolloAIClient:
    """Pollo AI API Client with model failover"""
    
    # 기본 모델 리스트 (환경변수로 오버라이드 가능)
    DEFAULT_MODELS = [
        "kling/kling-v2-6",
        "luma/luma-ray-2-0",
        "minimax/minimax-hailuo-2.3",
        "pixverse/pixverse-v5-5",
        "pollo/pollo-v1-5",
    ]
    
    def __init__(self):
        self.api_key = Config.POLLO_API_KEY
        self.base_url = Config.POLLO_BASE_URL
        
        # 환경변수에서 모델 리스트 가져오기 (쉼표로 구분)
        # 예:  POLLO_MODELS="kling/kling-v2-6,luma/luma-ray-2-0,pollo/pollo-v1-5"
        models_env = os. getenv("POLLO_MODELS", "")
        if models_env: 
            self.models = [m.strip() for m in models_env. split(",") if m.strip()]
            print(f"[POLLO] Using custom models: {self. models}")
        else:
            self. models = self.DEFAULT_MODELS
            print(f"[POLLO] Using default models: {len(self.models)} available")
    
    @property
    def headers(self) -> Dict[str, str]: 
        return {
            "Authorization": f"Bearer {self. api_key}",
            "Content-Type": "application/json"
        }
    
    def generate(self, prompt: str, output_path: str) -> bool:
        """Generate video with Pollo AI - tries all models until one succeeds"""
        if not self.api_key:
            print("[POLLO] API key not configured")
            return False
        
        print(f"[POLLO] Prompt: {prompt[:100]}...")
        print(f"[POLLO] Will try {len(self.models)} models in order")
        
        for i, model in enumerate(self.models, 1):
            print(f"\n[POLLO] [{i}/{len(self.models)}] Trying model: {model}")
            
            try:
                endpoint = f"{self.base_url}/generation/{model}"
                
                response = requests.post(
                    endpoint,
                    headers=self.headers,
                    json={
                        "prompt":  prompt,
                        "duration": Config.VIDEO_DURATION,
                        "aspect_ratio": Config. VIDEO_ASPECT_RATIO,
                        "resolution": Config.VIDEO_RESOLUTION
                    },
                    timeout=60
                )
                
                if response. status_code == 200:
                    result = response.json()
                    print(f"[POLLO] ✓ {model} accepted request")
                    
                    # Handle async task
                    task_id = (
                        result.get("task_id") or 
                        result.get("id") or 
                        result.get("data", {}).get("task_id")
                    )
                    if task_id: 
                        success = self._wait_for_task(task_id, model, output_path)
                        if success: 
                            print(f"[POLLO] ✓ Success with model:  {model}")
                            return True
                        else:
                            print(f"[POLLO] ✗ Task failed for {model}, trying next...")
                            continue
                    
                    # Direct video URL
                    video_url = (
                        result. get("video_url") or 
                        result. get("url") or 
                        result.get("output")
                    )
                    if video_url:
                        if download_video(video_url, output_path, "POLLO"):
                            print(f"[POLLO] ✓ Success with model: {model}")
                            return True
                
                elif response.status_code == 404:
                    print(f"[POLLO] ✗ Model not found: {model}")
                elif response.status_code == 402:
                    print(f"[POLLO] ✗ Insufficient credits for:  {model}")
                elif response.status_code == 429:
                    print(f"[POLLO] ✗ Rate limited on: {model}")
                    time.sleep(5)  # 잠시 대기 후 다음 모델
                else:
                    print(f"[POLLO] ✗ {model} returned {response.status_code}")
                    
            except requests.exceptions.ConnectionError:
                print(f"[POLLO] ✗ Connection error for {model}")
            except requests.exceptions. Timeout:
                print(f"[POLLO] ✗ Timeout for {model}")
            except Exception as e:
                print(f"[POLLO] ✗ Error with {model}: {type(e).__name__}: {e}")
        
        print(f"\n[POLLO] All {len(self.models)} models failed")
        return False
    
    def _wait_for_task(self, task_id: str, model:  str, output_path: str) -> bool:
        """Wait for async task to complete"""
        print(f"[POLLO] Waiting for task:  {task_id}")
        
        # 상태 체크 URL 패턴들 시도
        status_urls = [
            f"{self. base_url}/generation/{model}/status/{task_id}",
            f"{self.base_url}/generation/status/{task_id}",
            f"{self.base_url}/status/{task_id}",
            f"{self.base_url}/task/{task_id}",
        ]
        
        max_wait = 600  # 10분
        start = time.time()
        poll_interval = 10
        
        while time.time() - start < max_wait:
            for status_url in status_urls:
                try:
                    response = requests.get(
                        status_url, 
                        headers=self.headers, 
                        timeout=30
                    )
                    
                    if response.status_code == 200:
                        data = response.json()
                        status = str(data.get("status", "")).lower()
                        progress = data.get("progress", "")
                        
                        elapsed = int(time.time() - start)
                        print(f"[POLLO] Status: {status} {progress} ({elapsed}s)")
                        
                        if status in ["completed", "success", "done", "finished", "ready"]:
                            video_url = (
                                data. get("video_url") or 
                                data.get("url") or 
                                data.get("output") or
                                data.get("result", {}).get("url")
                            )
                            if video_url:
                                return download_video(video_url, output_path, "POLLO")
                            print("[POLLO] Completed but no video URL found")
                            return False
                        
                        if status in ["failed", "error", "cancelled"]:
                            error = data.get("error") or data.get("message") or "Unknown error"
                            print(f"[POLLO] Task failed: {error}")
                            return False
                        
                        # 유효한 응답 받았으면 이 URL 사용
                        break
                        
                    elif response.status_code == 404:
                        continue  # 다른 URL 시도
                        
                except Exception as e: 
                    continue  # 다른 URL 시도
            
            time.sleep(poll_interval)
        
        print("[POLLO] Timeout waiting for task")
        return False


# ============================================================
# Kling AI Client
# ============================================================

class KlingAIClient:
    """Kling AI Direct API Client"""
    
    def __init__(self):
        self.access_key = Config. KLINGAI_ACCESS_KEY
        self.secret_key = Config.KLINGAI_SECRET_KEY
        self. base_url = Config.KLINGAI_BASE_URL
    
    def _get_token(self) -> Optional[str]:
        """Generate JWT token"""
        try:
            import jwt
        except ImportError: 
            print("[KLING] PyJWT not installed")
            return None
        
        now = datetime.utcnow()
        payload = {
            "iss": self. access_key,
            "exp": int((now + timedelta(hours=1)).timestamp()),
            "nbf": int((now - timedelta(seconds=5)).timestamp())
        }
        return jwt.encode(payload, self.secret_key, algorithm="HS256")
    
    @property
    def headers(self) -> Dict[str, str]: 
        token = self._get_token()
        return {
            "Authorization": f"Bearer {token}",
            "Content-Type":  "application/json"
        }
    
    def generate(self, prompt: str, output_path:  str) -> bool:
        """Generate video with Kling AI"""
        if not self.access_key or not self.secret_key:
            print("[KLING] API keys not configured")
            return False
        
        print(f"[KLING] Prompt: {prompt[:100]}...")
        
        try:
            # Create task
            response = requests.post(
                f"{self.base_url}/videos/text2video",
                headers=self.headers,
                json={
                    "model_name": "kling-v2-6",
                    "prompt": prompt,
                    "duration": str(Config.VIDEO_DURATION),
                    "aspect_ratio": Config.VIDEO_ASPECT_RATIO,
                    "mode": "standard",  # standard가 rate limit 덜 걸림
                    "cfg_scale": 0.5
                },
                timeout=60
            )
            
            if response. status_code == 429:
                print("[KLING] Rate limited - waiting 60s and retrying...")
                time.sleep(60)
                response = requests.post(
                    f"{self.base_url}/videos/text2video",
                    headers=self. headers,
                    json={
                        "model_name":  "kling-v1-6",  # 구버전 시도
                        "prompt": prompt,
                        "duration":  str(Config.VIDEO_DURATION),
                        "aspect_ratio": Config.VIDEO_ASPECT_RATIO,
                        "mode": "standard"
                    },
                    timeout=60
                )
            
            response.raise_for_status()
            result = response.json()
            
            task_id = result. get("data", {}).get("task_id")
            if not task_id:
                print(f"[KLING] No task_id:  {result}")
                return False
            
            print(f"[KLING] Task created: {task_id}")
            return self._wait_for_task(task_id, output_path)
            
        except requests. exceptions.HTTPError as e: 
            print(f"[KLING] HTTP Error: {e}")
            return False
        except Exception as e:
            print(f"[KLING] Error: {e}")
            return False
    
    def _wait_for_task(self, task_id: str, output_path: str) -> bool:
        """Wait for task completion"""
        max_wait = 900
        start = time. time()
        
        while time.time() - start < max_wait:
            try:
                response = requests.get(
                    f"{self.base_url}/videos/text2video/{task_id}",
                    headers=self.headers,
                    timeout=30
                )
                response.raise_for_status()
                
                data = response. json().get("data", {})
                status = data.get("task_status", "unknown")
                
                print(f"[KLING] Status: {status} ({int(time. time() - start)}s)")
                
                if status == "succeed":
                    videos = data.get("task_result", {}).get("videos", [])
                    if videos and videos[0].get("url"):
                        return download_video(videos[0]["url"], output_path, "KLING")
                    print("[KLING] No video URL in result")
                    return False
                
                if status == "failed":
                    print(f"[KLING] Failed: {data.get('task_status_msg')}")
                    return False
                    
            except Exception as e:
                print(f"[KLING] Poll error: {e}")
            
            time. sleep(15)
        
        print("[KLING] Timeout")
        return False


# ============================================================
# Runway ML Client
# ============================================================

class RunwayMLClient:
    """Runway ML API Client"""
    
    def __init__(self):
        self.api_key = Config.RUNWAY_API_KEY
        self.base_url = Config.RUNWAY_BASE_URL
    
    @property
    def headers(self) -> Dict[str, str]: 
        return {
            "Authorization": f"Bearer {self. api_key}",
            "Content-Type": "application/json"
        }
    
    def generate(self, prompt: str, output_path: str) -> bool:
        """Generate video with Runway ML"""
        if not self.api_key:
            print("[RUNWAY] API key not configured")
            return False
        
        print(f"[RUNWAY] Prompt: {prompt[:100]}...")
        
        # Runway Gen-3 API endpoints to try
        endpoints = [
            f"{self.base_url}/text-to-video",
            f"{self. base_url}/generate",
            f"{self.base_url}/v1/text-to-video",
        ]
        
        for endpoint in endpoints: 
            try:
                print(f"[RUNWAY] Trying:  {endpoint}")
                response = requests.post(
                    endpoint,
                    headers=self.headers,
                    json={
                        "prompt": prompt,
                        "duration": Config.VIDEO_DURATION,
                        "ratio": Config.VIDEO_ASPECT_RATIO. replace(":", "x"),
                        "model": "gen3"
                    },
                    timeout=60
                )
                
                if response.status_code == 200:
                    result = response. json()
                    
                    # Handle async
                    task_id = result.get("id") or result.get("task_id")
                    if task_id:
                        return self._wait_for_task(task_id, endpoint, output_path)
                    
                    # Direct URL
                    video_url = result.get("output", {}).get("url") or result.get("video_url")
                    if video_url:
                        return download_video(video_url, output_path, "RUNWAY")
                
                elif response.status_code == 401:
                    print(f"[RUNWAY] Unauthorized - check API key")
                    break  # Don't try other endpoints with bad key
                    
                else:
                    print(f"[RUNWAY] {response.status_code}: {response.text[:200]}")
                    
            except Exception as e:
                print(f"[RUNWAY] Error:  {e}")
                continue
        
        return False
    
    def _wait_for_task(self, task_id: str, base_endpoint: str, output_path: str) -> bool:
        """Wait for async task"""
        max_wait = 600
        start = time.time()
        
        while time.time() - start < max_wait:
            try:
                response = requests.get(
                    f"{base_endpoint}/{task_id}",
                    headers=self. headers,
                    timeout=30
                )
                
                if response.status_code == 200:
                    data = response.json()
                    status = data.get("status", "").lower()
                    
                    print(f"[RUNWAY] Status: {status}")
                    
                    if status in ["completed", "success"]:
                        video_url = data. get("output", {}).get("url") or data.get("video_url")
                        if video_url:
                            return download_video(video_url, output_path, "RUNWAY")
                    
                    if status in ["failed", "error"]:
                        return False
                        
            except Exception as e:
                print(f"[RUNWAY] Poll error: {e}")
            
            time.sleep(10)
        
        return False


# FFmpeg Fallback 수정 - 공백 제거, 경로 안전하게
class FFmpegFallback:
    """FFmpeg based video generation fallback"""
    
    @staticmethod
    def generate(product_info:  Dict[str, Any], output_path: str) -> bool:
        """Generate simple animated video with FFmpeg"""
        try:
            print("[FFMPEG] Generating fallback video...")
            
            title = product_info. get("product_name", "Featured Product")
            tagline = product_info.get("tagline", "")
            
            duration = Config.VIDEO_DURATION
            width, height = 720, 1280
            
            # 출력 경로 안전하게 처리 (공백 제거)
            output_path = output_path.replace(" ", "")
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            
            # 텍스트 이스케이프 (FFmpeg drawtext용)
            def escape_ffmpeg(text:  str) -> str:
                # FFmpeg drawtext에서 문제되는 문자 제거/치환
                text = text.replace("'", "")
                text = text.replace(":", " ")
                text = text.replace("\\", "")
                text = text.replace("%", "")
                # 한글은 그대로 두되, 너무 길면 자르기
                return text[:30] if len(text) > 30 else text
            
            title_safe = escape_ffmpeg(title)
            tagline_safe = escape_ffmpeg(tagline)
            
            # 방법 1: 텍스트 포함 시도
            cmd = [
                "ffmpeg", "-y",
                "-f", "lavfi",
                "-i", f"color=c=0x1e1e3f:s={width}x{height}:d={duration}: r=30",
                "-f", "lavfi",
                "-i", "anullsrc=r=44100:cl=stereo",
                "-vf", f"drawtext=text='{title_safe}': fontcolor=white:fontsize=48:x=(w-text_w)/2:y=(h/2)-50:font=NotoSansCJK,drawtext=text='{tagline_safe}':fontcolor=0xaaaaaa:fontsize=28:x=(w-text_w)/2:y=(h/2)+30:font=NotoSansCJK",
                "-t", str(duration),
                "-c:v", "libx264",
                "-preset", "fast",
                "-crf", "23",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac",
                "-b:a", "128k",
                "-shortest",
                output_path
            ]
            
            print(f"[FFMPEG] Running with text overlay...")
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            
            if result.returncode != 0:
                print(f"[FFMPEG] Text overlay failed, trying simple solid color...")
                
                # 방법 2: 텍스트 없이 단색 배경만
                cmd_simple = [
                    "ffmpeg", "-y",
                    "-f", "lavfi",
                    "-i", f"color=c=0x2a2a5a:s={width}x{height}: d={duration}: r=30",
                    "-f", "lavfi",
                    "-i", "anullsrc=r=44100:cl=stereo",
                    "-t", str(duration),
                    "-c:v", "libx264",
                    "-preset", "fast",
                    "-crf", "23",
                    "-pix_fmt", "yuv420p",
                    "-c:a", "aac",
                    "-b: a", "128k",
                    "-shortest",
                    output_path
                ]
                
                result = subprocess.run(cmd_simple, capture_output=True, text=True, timeout=120)
                
                if result.returncode != 0:
                    print(f"[FFMPEG] Simple also failed, trying minimal...")
                    
                    # 방법 3: 최소한의 명령
                    cmd_minimal = [
                        "ffmpeg", "-y",
                        "-f", "lavfi", "-i", f"color=size={width}x{height}:rate=30:color=0x1a1a3e:duration={duration}",
                        "-f", "lavfi", "-i", f"anullsrc=channel_layout=stereo:sample_rate=44100",
                        "-t", str(duration),
                        "-c:v", "libx264", "-pix_fmt", "yuv420p",
                        "-c:a", "aac",
                        "-shortest",
                        output_path
                    ]
                    
                    result = subprocess.run(cmd_minimal, capture_output=True, text=True, timeout=120)
            
            # 결과 확인
            if Path(output_path).exists():
                size = Path(output_path).stat().st_size
                if size > 50000:   # 50KB 이상
                    print(f"[FFMPEG] Success! Size: {size / 1024 / 1024:. 2f} MB")
                    return True
                else:
                    print(f"[FFMPEG] File too small: {size} bytes")
            
            print(f"[FFMPEG] All attempts failed")
            print(f"[FFMPEG] stderr: {result.stderr[: 500] if result.stderr else 'empty'}")
            return False
            
        except subprocess.TimeoutExpired:
            print("[FFMPEG] Timeout")
            return False
        except Exception as e:
            print(f"[FFMPEG] Error: {type(e).__name__}: {e}")
            return False


# ============================================================
# Video Generator Manager
# ============================================================

class VideoGenerator:
    """Manages multiple video generation services"""
    
    def __init__(self):
        self.services:  List[Tuple[str, Any]] = []
        self._init_services()
    
    def _init_services(self):
        """Initialize available services based on config"""
        if Config.POLLO_API_KEY:
            self.services.append(("Pollo AI", PolloAIClient()))
            print("[INIT] Pollo AI:  ✓")
        
        if Config. KLINGAI_ACCESS_KEY and Config.KLINGAI_SECRET_KEY:
            self. services.append(("Kling AI", KlingAIClient()))
            print("[INIT] Kling AI: ✓")
        
        if Config.RUNWAY_API_KEY: 
            self.services. append(("Runway ML", RunwayMLClient()))
            print("[INIT] Runway ML: ✓")
        
        # FFmpeg is always available as fallback
        print(f"[INIT] {len(self.services)} AI services configured")
    
    def generate(self, prompt:  str, output_path: str, product_info: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Try all services in order until one succeeds
        
        Returns:
            Tuple of (success, service_name)
        """
        for service_name, client in self.services:
            print(f"\n{'='*40}")
            print(f"[GEN] Trying {service_name}...")
            print(f"{'='*40}")
            
            try:
                if client.generate(prompt, output_path):
                    return True, service_name
            except Exception as e: 
                print(f"[GEN] {service_name} error: {e}")
        
        # Final fallback:  FFmpeg
        print(f"\n{'='*40}")
        print("[GEN] Trying FFmpeg fallback...")
        print(f"{'='*40}")
        
        if FFmpegFallback.generate(product_info, output_path):
            return True, "FFmpeg Fallback"
        
        return False, "None"


# ============================================================
# Main Pipeline
# ============================================================

def main():
    print("=" * 60)
    print(f"[SHORTS] Daily Pipeline - {datetime.now().isoformat()}")
    print("=" * 60)
    
    # Setup directories
    Config.OUTPUT_DIR. mkdir(exist_ok=True)
    Config. ARTIFACTS_DIR.mkdir(exist_ok=True)
    
    output_file = str(Config.OUTPUT_DIR / "video. mp4")
    
    try:
        # Step 1: Generate product concept
        print("\n[STEP 1] Generating product concept...")
        
        try:
            from shorts.ai_storyline_generator import AIStorylineGenerator
            generator = AIStorylineGenerator()
            product = generator.generate_daily_product_topic()
            script = generator.generate_narrative_script(product)
        except Exception as e: 
            print(f"[STORY] AI generation failed: {e}, using defaults")
            product = {
                "product_name": "스마트 라이프 디바이스",
                "tagline": "일상을 더 스마트하게",
                "emotional_hook": "더 나은 내일을 위한 선택",
                "solution_benefit": "당신의 삶을 변화시킬 혁신",
                "features": ["스마트 연동", "편리한 사용", "프리미엄 디자인", "에너지 효율", "안전 인증"],
                "price_range": "합리적인 가격"
            }
            script = {}
        
        print(f"[STORY] Product:  {product. get('product_name')}")
        print(f"[STORY] Tagline:  {product.get('tagline')}")
        
        # Step 2: Build prompt (from AI script, not hardcoded)
        print("\n[STEP 2] Building video prompt...")
        
        # Use AI-generated narrative if available
        if script: 
            prompt = f"""
{script.get('intro_narration', product.get('emotional_hook', ''))}

{product.get('product_name')} - {product.get('tagline')}

{script.get('hero_narration', product.get('solution_benefit', ''))}

Visual style: Premium product showcase, cinematic lighting, 
elegant dark background, product floating and rotating slowly,
professional commercial quality, 4K resolution, smooth camera movement. 
""".strip()
        else:
            prompt = f"""
{product.get('emotional_hook', '')}

{product.get('product_name')} - {product.get('tagline')}

{product.get('solution_benefit', '')}

Visual style: Premium product showcase, cinematic lighting,
elegant dark background, product floating and rotating slowly,
professional commercial quality, 4K resolution. 
""".strip()
        
        print(f"[PROMPT] Length: {len(prompt)} chars")
        print(f"[PROMPT] Preview: {prompt[:150]}...")
        
        # Step 3: Generate video
        print("\n[STEP 3] Generating video...")
        
        video_gen = VideoGenerator()
        success, used_service = video_gen.generate(prompt, output_file, product)
        
        if not success:
            raise Exception("All video generation methods failed")
        
        print(f"\n[SUCCESS] Video generated with:  {used_service}")
        
        # Step 4: Validate
        print("\n[STEP 4] Validating video...")
        
        if not Path(output_file).exists():
            raise Exception("Video file not found")
        
        file_size = Path(output_file).stat().st_size
        print(f"[VALIDATE] Size: {file_size / 1024 / 1024:. 2f} MB")
        
        if file_size < 50000:  # 50KB minimum
            raise Exception(f"Video too small: {file_size} bytes")
        
        # Step 5: Upload to YouTube
        print("\n[STEP 5] Uploading to YouTube...")
        
        title = f"{product.get('product_name')} - {product.get('tagline', '')}"[:100]
        
        features_text = "\n".join(f"• {f}" for f in product.get("features", [])[:5])
        description = f"""
{product.get('emotional_hook', '')}

✨ {product.get('product_name')}
{product.get('solution_benefit', '')}

🔥 주요 특징: 
{features_text}

💰 {product.get('price_range', '')}

#shorts #제품추천 #꿀템 #추천템 #AI추천
""".strip()
        
        try:
            from shorts.youtube_uploader import upload_to_youtube
            
            result = upload_to_youtube(
                video_path=output_file,
                title=title,
                description=description,
                tags=["shorts", "추천", "제품리뷰", "꿀템", "쇼핑", "AI"],
                privacy_status=Config.YOUTUBE_PRIVACY
            )
            
            if result. get("success"):
                video_id = result.get("video_id")
                video_url = f"https://youtube.com/shorts/{video_id}"
                
                print(f"\n[DONE] ✅ SUCCESS!")
                print(f"[DONE] URL: {video_url}")
                
                send_telegram(
                    f"🎬 새 숏폼 업로드!\n\n"
                    f"📦 제품:  {product.get('product_name')}\n"
                    f"🎥 서비스: {used_service}\n"
                    f"🔗 URL: {video_url}",
                    success=True
                )
            else:
                raise Exception(f"Upload failed: {result. get('error')}")
                
        except Exception as e: 
            print(f"[UPLOAD] Error: {e}")
            send_telegram(
                f"🎬 영상 생성 완료, 업로드 실패\n\n"
                f"📦 제품: {product.get('product_name')}\n"
                f"🎥 서비스: {used_service}\n"
                f"❌ 오류:  {str(e)[: 100]}",
                success=False
            )
        
        return True
        
    except Exception as e:
        print(f"\n[FAILED] ❌ {e}")
        send_telegram(f"영상 생성 실패\n\n❌ 오류: {str(e)[:200]}", success=False)
        return False


if __name__ == "__main__": 
    success = main()
    sys.exit(0 if success else 1)
