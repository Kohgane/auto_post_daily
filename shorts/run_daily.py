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
    
    # YouTube
    YOUTUBE_PRIVACY = os.getenv("YOUTUBE_PRIVACY", "unlisted")
    
    # Telegram
    TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
    TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
    
    # Video settings
    VIDEO_DURATION = int(os.getenv("VIDEO_DURATION", "5"))
    VIDEO_RESOLUTION = os.getenv("VIDEO_RESOLUTION", "720p")
    
    # Output
    OUTPUT_DIR = Path("out")
    ARTIFACTS_DIR = Path("artifacts")


# ============================================================
# Telegram Notification
# ============================================================

_telegram_sent = False

def send_telegram(message: str, success: bool = True) -> None:
    """텔레그램 알림 전송 (중복 방지)"""
    global _telegram_sent
    if _telegram_sent: 
        return
    
    if not Config.TELEGRAM_BOT_TOKEN or not Config.TELEGRAM_CHAT_ID:
        return
    
    try: 
        requests.post(
            f"https://api.telegram.org/bot{Config.TELEGRAM_BOT_TOKEN}/sendMessage",
            json={
                "chat_id": Config.TELEGRAM_CHAT_ID,
                "text": f"{'✅' if success else '❌'} [Shorts]\n\n{message}",
                "parse_mode":  "HTML"
            },
            timeout=10
        )
        _telegram_sent = True
    except: 
        pass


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
        print(f"[{service}] Downloaded: {size / 1024 / 1024:.2f} MB")
        return size > 50000
        
    except Exception as e:
        print(f"[{service}] Download error: {e}")
        return False


# ============================================================
# Pollo AI Client
# ============================================================

class PolloAIClient:
    """Pollo AI API Client - 공식 문서 기준"""
    
    # Text-to-Video 지원 모델들
    MODELS = [
        "pollo/pollo-v2-0",
        "pollo/pollo-v1-6",
        "pollo/pollo-v1-5",
    ]
    
    def __init__(self):
        self.api_key = Config.POLLO_API_KEY
        self.base_url = Config.POLLO_BASE_URL
        
        models_env = os.getenv("POLLO_MODELS", "")
        if models_env:
            self.models = [m.strip() for m in models_env.split(",") if m.strip()]
        else: 
            self.models = self.MODELS
    
    def generate(self, prompt: str, output_path: str) -> bool:
        """Generate video with Pollo AI"""
        if not self.api_key: 
            print("[POLLO] API key not configured")
            return False
        
        print(f"[POLLO] Prompt: {prompt[: 80]}...")
        print(f"[POLLO] Trying {len(self.models)} models")
        
        for i, model in enumerate(self.models, 1):
            print(f"\n[POLLO] [{i}/{len(self.models)}] Model: {model}")
            
            try:
                endpoint = f"{self.base_url}/{model}"
                
                # 공식 문서 기준 Text-to-Video 형식
                # image 필드 없음!  prompt만 required
                payload = {
                    "input": {
                        "prompt": prompt,
                        "length": Config.VIDEO_DURATION,
                        "resolution": Config.VIDEO_RESOLUTION,
                        "aspectRatio": "9:16",
                        "generateAudio": True
                    }
                }
                
                headers = {
                    "x-api-key":  self.api_key,
                    "Content-Type": "application/json"
                }
                
                print(f"[POLLO] Endpoint: {endpoint}")
                print(f"[POLLO] Payload: {payload}")
                
                response = requests.post(
                    endpoint,
                    json=payload,
                    headers=headers,
                    timeout=60
                )
                
                print(f"[POLLO] Response:  {response.status_code}")
                print(f"[POLLO] Body: {response.text[: 500]}")
                
                if response.status_code == 200:
                    result = response.json()
                    
                    task_id = result.get("taskId") or result.get("id") or result.get("task_id")
                    
                    if task_id:
                        print(f"[POLLO] Task ID: {task_id}")
                        if self._wait_for_task(task_id, output_path):
                            return True
                        continue
                    
                    video_url = (
                        result.get("output", {}).get("video") or
                        result.get("video_url") or
                        result.get("url")
                    )
                    if video_url: 
                        if download_video(video_url, output_path, "POLLO"):
                            return True
                
                elif response.status_code == 401:
                    print("[POLLO] Unauthorized - check API key")
                    break
                elif response.status_code == 402 or response.status_code == 403:
                    error_msg = response.json().get("message", "Unknown")
                    print(f"[POLLO] Payment/Credits issue: {error_msg}")
                    if "credits" in error_msg.lower():
                        break
                elif response.status_code == 429:
                    print("[POLLO] Rate limited, waiting...")
                    time.sleep(10)
                else:
                    print(f"[POLLO] Error {response.status_code}:{response.text[: 200]}")
                    
            except requests.exceptions.ConnectionError as e:
                print(f"[POLLO] Connection error: {e}")
            except Exception as e:
                print(f"[POLLO] Error: {type(e).__name__}:{e}")
        
        print("[POLLO] All models failed")
        return False
    
    def _wait_for_task(self, task_id:  str, output_path: str) -> bool:
        """Poll for task completion"""
        print(f"[POLLO] Waiting for task:  {task_id}")
        
        headers = {
            "x-api-key": self.api_key,
            "Content-Type": "application/json"
        }
        
        # Task API endpoint
        status_url = f"https://pollo.ai/api/platform/task/{task_id}"
        
        max_wait = 600
        start = time.time()
        
        while time.time() - start < max_wait: 
            try:
                response = requests.get(status_url, headers=headers, timeout=30)
                print(f"[POLLO] Status check: {response.status_code}")
                
                if response.status_code == 200:
                    data = response.json()
                    status = str(data.get("status", "")).lower()
                    
                    print(f"[POLLO] Status: {status} ({int(time.time()-start)}s)")
                    
                    if status in ["completed", "success", "done", "finished", "succeeded"]:
                        video_url = (
                            data.get("output", {}).get("video") or
                            data.get("videoUrl") or
                            data.get("video_url") or
                            data.get("url")
                        )
                        if video_url: 
                            return download_video(video_url, output_path, "POLLO")
                        print(f"[POLLO] Completed but no video URL:  {data}")
                    
                    if status in ["failed", "error"]:
                        print(f"[POLLO] Task failed: {data.get('error', data)}")
                        return False
                        
            except Exception as e:
                print(f"[POLLO] Poll error: {e}")
            
            time.sleep(10)
        
        print("[POLLO] Timeout")
        return False


# ============================================================
# Kling AI Client
# ============================================================

class KlingAIClient: 
    """Kling AI API Client"""
    
    MODELS = [
        "kling-v1",
        "kling-v1-6",
        "kling-v2-master",
        "kling-v2-1-master",
    ]
    
    def __init__(self):
        self.access_key = Config.KLINGAI_ACCESS_KEY
        self.secret_key = Config.KLINGAI_SECRET_KEY
        self.base_url = Config.KLINGAI_BASE_URL
    
    def _get_token(self) -> Optional[str]:
        """Generate JWT token"""
        try:
            import jwt
        except ImportError:
            print("[KLING] PyJWT not installed")
            return None
        
        now = datetime.utcnow()
        payload = {
            "iss": self.access_key,
            "exp": int((now + timedelta(hours=1)).timestamp()),
            "nbf": int((now - timedelta(seconds=5)).timestamp())
        }
        return jwt.encode(payload, self.secret_key, algorithm="HS256")
    
    def generate(self, prompt: str, output_path:  str) -> bool:
        """Generate video with Kling AI"""
        if not self.access_key or not self.secret_key:
            print("[KLING] API keys not configured")
            return False
        
        token = self._get_token()
        if not token:
            return False
        
        print(f"[KLING] Prompt: {prompt[:80]}...")
        
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        
        for model in self.MODELS:
            print(f"[KLING] Trying model: {model}")
            
            try:
                payload = {
                    "model_name": model,
                    "prompt": prompt,
                    "duration": "5",
                    "aspect_ratio": "9:16",
                }
                
                print(f"[KLING] Request URL: {self.base_url}/videos/text2video")
                print(f"[KLING] Payload: {payload}")
                
                response = requests.post(
                    f"{self.base_url}/videos/text2video",
                    headers=headers,
                    json=payload,
                    timeout=60
                )
                
                print(f"[KLING] Response: {response.status_code}")
                print(f"[KLING] Body: {response.text[:500]}")
                
                if response.status_code == 200:
                    result = response.json()
                    
                    if result.get("code") != 0:
                        print(f"[KLING] API Error: {result.get('message')}")
                        continue
                    
                    data = result.get("data", {})
                    task_id = data.get("task_id")
                    
                    if task_id:
                        print(f"[KLING] Task created: {task_id}")
                        if self._wait_for_task(task_id, output_path):
                            return True
                
                elif response.status_code == 429:
                    print(f"[KLING] Rate limited on {model}")
                    time.sleep(10)
                    continue
                    
                elif response.status_code == 400:
                    print(f"[KLING] Bad request: {response.text}")
                    continue
                    
                else:
                    print(f"[KLING] Error {response.status_code}:{response.text}")
                    
            except Exception as e:
                print(f"[KLING] Error with {model}:{type(e).__name__}:{e}")
                continue
        
        print("[KLING] All models failed")
        return False
    
    def _wait_for_task(self, task_id: str, output_path: str) -> bool:
        """Poll for task completion"""
        print(f"[KLING] Waiting for task: {task_id}")
        
        max_wait = 900
        start = time.time()
        
        while time.time() - start < max_wait:
            try:
                token = self._get_token()
                headers = {
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json"
                }
                
                response = requests.get(
                    f"{self.base_url}/videos/text2video/{task_id}",
                    headers=headers,
                    timeout=30
                )
                
                print(f"[KLING] Poll response: {response.status_code}")
                
                if response.status_code == 200:
                    result = response.json()
                    data = result.get("data", {})
                    
                    if isinstance(data, list) and len(data) > 0:
                        data = data[0]
                    
                    status = data.get("task_status", "unknown")
                    print(f"[KLING] Status: {status} ({int(time.time()-start)}s)")
                    
                    if status == "succeed":
                        videos = data.get("task_result", {}).get("videos", [])
                        if videos and videos[0].get("url"):
                            return download_video(videos[0]["url"], output_path, "KLING")
                        print(f"[KLING] No video URL:  {data}")
                        return False
                    
                    if status == "failed": 
                        print(f"[KLING] Failed: {data.get('task_status_msg')}")
                        return False
                        
            except Exception as e:
                print(f"[KLING] Poll error:  {e}")
            
            time.sleep(15)
        
        print("[KLING] Timeout")
        return False


# ============================================================
# FFmpeg Fallback
# ============================================================

class FFmpegFallback: 
    """FFmpeg based video generation fallback"""
    
    @staticmethod
    def generate(product_info:  Dict[str, Any], output_path: str) -> bool:
        """Generate simple video with FFmpeg"""
        try:
            print("[FFMPEG] Generating fallback video...")
            
            output_path = output_path.replace(" ", "")
            
            duration = 10
            width, height = 720, 1280
            
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            
            # 사용 가능한 인코더 확인
            enc_check = subprocess.run(
                ["ffmpeg", "-encoders"], 
                capture_output=True, text=True, timeout=10
            )
            has_x264 = "libx264" in enc_check.stdout
            has_openh264 = "libopenh264" in enc_check. stdout
            print(f"[FFMPEG] libx264: {has_x264}, libopenh264: {has_openh264}")
            
            # 인코더 선택
            if has_x264:
                vcodec = "libx264"
            elif has_openh264:
                vcodec = "libopenh264"
            else: 
                vcodec = "mpeg4"  # 기본 인코더
            
            print(f"[FFMPEG] Using encoder: {vcodec}")
            
            # 방법 1: testsrc2
            cmd1 = [
                "ffmpeg", "-y",
                "-f", "lavfi", "-i", f"testsrc2=size={width}x{height}:rate=30: duration={duration}",
                "-f", "lavfi", "-i", f"sine=frequency=440:duration={duration}",
                "-c:v", vcodec,
                "-pix_fmt", "yuv420p",
                "-c:a", "aac",
                "-shortest",
                output_path
            ]
            
            print(f"[FFMPEG] Method 1: testsrc2 + {vcodec}")
            result = subprocess. run(cmd1, capture_output=True, text=True, timeout=120)
            
            if result.returncode == 0 and Path(output_path).exists():
                size = Path(output_path).stat().st_size
                if size > 50000:
                    print(f"[FFMPEG] Success! Size: {size // 1024} KB")
                    return True
            
            print(f"[FFMPEG] Method 1 failed: {result.stderr[-300:] if result. stderr else 'No stderr'}")
            
            # 방법 2: color 사용
            cmd2 = [
                "ffmpeg", "-y",
                "-f", "lavfi", "-i", f"color=c=0x1a1a3e: size={width}x{height}:rate=30:duration={duration}",
                "-f", "lavfi", "-i", f"anullsrc=r=44100:cl=stereo",
                "-c: v", vcodec,
                "-pix_fmt", "yuv420p",
                "-c: a", "aac",
                "-t", str(duration),
                output_path
            ]
            
            print(f"[FFMPEG] Method 2: color + {vcodec}")
            result = subprocess.run(cmd2, capture_output=True, text=True, timeout=120)
            
            if result.returncode == 0 and Path(output_path).exists():
                size = Path(output_path).stat().st_size
                if size > 50000:
                    print(f"[FFMPEG] Success!  Size: {size // 1024} KB")
                    return True
            
            print(f"[FFMPEG] Method 2 failed:  {result.stderr[-300:] if result.stderr else 'No stderr'}")
            
            # 방법 3: rawvideo로 생성 후 변환
            raw_path = output_path. replace(".mp4", "_raw.mp4")
            cmd3 = [
                "ffmpeg", "-y",
                "-f", "lavfi", "-i", f"color=blue:size={width}x{height}: duration={duration}",
                "-f", "lavfi", "-i", "anullsrc",
                "-t", str(duration),
                "-c:v", "mpeg4", "-q:v", "5",
                "-c:a", "aac",
                raw_path
            ]
            
            print(f"[FFMPEG] Method 3: mpeg4")
            result = subprocess.run(cmd3, capture_output=True, text=True, timeout=120)
            
            if result.returncode == 0 and Path(raw_path).exists():
                import shutil
                shutil.move(raw_path, output_path)
                size = Path(output_path).stat().st_size
                if size > 50000:
                    print(f"[FFMPEG] Success!  Size: {size // 1024} KB")
                    return True
            
            print(f"[FFMPEG] Method 3 failed:  {result.stderr[-300:] if result.stderr else 'No stderr'}")
            print(f"[FFMPEG] All methods failed")
            return False
            
        except subprocess.TimeoutExpired: 
            print("[FFMPEG] Timeout")
            return False
        except Exception as e:
            print(f"[FFMPEG] Error:  {type(e).__name__}: {e}")
            return False


# ============================================================
# Video Generator Manager
# ============================================================

class VideoGenerator:
    """Manages multiple video generation services"""
    
    def __init__(self):
        self.services:  List[Tuple[str, Any]] = []
        
        if Config.POLLO_API_KEY:
            self.services.append(("Pollo AI", PolloAIClient()))
            print("[INIT] Pollo AI:  ✓")
        
        if Config.KLINGAI_ACCESS_KEY and Config.KLINGAI_SECRET_KEY:
            self.services.append(("Kling AI", KlingAIClient()))
            print("[INIT] Kling AI: ✓")
        
        print(f"[INIT] {len(self.services)} AI services ready")
    
    def generate(self, prompt: str, output_path: str, product_info: Dict) -> Tuple[bool, str]:
        """Try all services until one succeeds"""
        
        output_path = output_path.replace(" ", "")
        
        for service_name, client in self.services:
            print(f"\n{'='*50}")
            print(f"[GEN] Trying {service_name}...")
            print(f"{'='*50}")
            
            try:
                if client.generate(prompt, output_path):
                    return True, service_name
            except Exception as e: 
                print(f"[GEN] {service_name} error: {e}")
        
        # FFmpeg fallback
        print(f"\n{'='*50}")
        print("[GEN] Trying FFmpeg fallback...")
        print(f"{'='*50}")
        
        if FFmpegFallback.generate(product_info, output_path):
            return True, "FFmpeg"
        
        return False, "None"


# ============================================================
# Main Pipeline
# ============================================================

def main():
    print("=" * 60)
    print(f"[SHORTS] Daily Pipeline - {datetime.now().isoformat()}")
    print("=" * 60)
    
    Config.OUTPUT_DIR.mkdir(exist_ok=True)
    Config.ARTIFACTS_DIR.mkdir(exist_ok=True)
    
    output_file = str(Config.OUTPUT_DIR / "video.mp4")
    
    try:
        # Step 1: Generate product concept
        print("\n[STEP 1] Generating product concept...")
        
        try:
            from shorts.ai_storyline_generator import AIStorylineGenerator
            generator = AIStorylineGenerator()
            product = generator.generate_daily_product_topic()
        except Exception as e: 
            print(f"[STORY] AI failed: {e}, using defaults")
            product = {
                "product_name": "스마트 라이프",
                "tagline": "더 나은 내일",
                "emotional_hook": "당신의 삶을 바꿀 혁신",
                "solution_benefit": "편리함의 새로운 기준",
                "features": ["스마트 연동", "편리한 사용", "프리미엄 디자인"],
                "price_range": "합리적인 가격"
            }
        
        print(f"[STORY] Product: {product.get('product_name')}")
        
        # Step 2: Build prompt
        print("\n[STEP 2] Building prompt...")
        
        prompt = f"""
{product.get('emotional_hook', '')}

{product.get('product_name')} - {product.get('tagline', '')}

{product.get('solution_benefit', '')}

Style: Premium product showcase, cinematic lighting, elegant dark background, 
smooth camera movement, professional commercial quality, 4K. 
""".strip()
        
        print(f"[PROMPT] {len(prompt)} chars")
        
        # Step 3: Generate video
        print("\n[STEP 3] Generating video...")
        
        video_gen = VideoGenerator()
        success, used_service = video_gen.generate(prompt, output_file, product)
        
        if not success:
            raise Exception("All methods failed")
        
        print(f"\n[SUCCESS] Generated with:  {used_service}")
        
        # Step 4: Validate
        print("\n[STEP 4] Validating...")
        
        if not Path(output_file).exists():
            raise Exception("Video file not found")
        
        size = Path(output_file).stat().st_size
        print(f"[VALIDATE] Size: {size / 1024:.0f} KB")
        
        if size < 50000:
            raise Exception(f"Video too small: {size} bytes")
        
        # Step 5: Upload
        print("\n[STEP 5] Uploading to YouTube...")
        
        title = f"{product.get('product_name')} - {product.get('tagline', '')}"[:100]
        description = f"""
{product.get('emotional_hook', '')}

✨ {product.get('product_name')}

#shorts #추천 #꿀템
""".strip()
        
        try: 
            from shorts.youtube_uploader import upload_to_youtube
            
            result = upload_to_youtube(
                video_path=output_file,
                title=title,
                description=description,
                tags=["shorts", "추천", "꿀템"],
                privacy_status=Config.YOUTUBE_PRIVACY
            )
            
            if result.get("success"):
                video_url = f"https://youtube.com/shorts/{result.get('video_id')}"
                print(f"\n[DONE] ✅ URL: {video_url}")
                send_telegram(f"🎬 업로드 완료!\n\n📦 {product.get('product_name')}\n🎥 {used_service}\n🔗 {video_url}", True)
            else:
                raise Exception(result.get('error'))
                
        except Exception as e: 
            print(f"[UPLOAD] Error: {e}")
            send_telegram(f"영상 생성 완료, 업로드 실패\n\n🎥 {used_service}\n❌ {str(e)[:100]}", False)
        
        return True
        
    except Exception as e: 
        print(f"\n[FAILED] ❌ {e}")
        send_telegram(f"실패:  {str(e)[:200]}", False)
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
