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
# Configuration
# ============================================================

class Config: 
    """환경변수 기반 설정"""
    
    # Pollo AI
    POLLO_API_KEY = os.getenv("POLLO_API_KEY")
    POLLO_BASE_URL = "https://pollo.ai/api/platform/generation"
    
    # Kling AI
    KLINGAI_ACCESS_KEY = os.getenv("KLINGAI_ACCESS_KEY")
    KLINGAI_SECRET_KEY = os. getenv("KLINGAI_SECRET_KEY")
    KLINGAI_BASE_URL = "https://api.klingai. com/v1"
    
    # Runway ML
    RUNWAY_API_KEY = os.getenv("RUNWAY_API_KEY")
    
    # YouTube
    YOUTUBE_PRIVACY = os.getenv("YOUTUBE_PRIVACY", "unlisted")
    
    # Telegram
    TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
    TELEGRAM_CHAT_ID = os. getenv("TELEGRAM_CHAT_ID")
    
    # Video settings
    VIDEO_DURATION = int(os. getenv("VIDEO_DURATION", "5"))  # Pollo는 5초 기본
    VIDEO_RESOLUTION = os.getenv("VIDEO_RESOLUTION", "720p")
    
    # Output
    OUTPUT_DIR = Path("out")
    ARTIFACTS_DIR = Path("artifacts")


# ============================================================
# Telegram Notification
# ============================================================

def send_telegram(message: str, success: bool = True) -> None:
    """텔레그램 알림 전송"""
    if not Config.TELEGRAM_BOT_TOKEN or not Config.TELEGRAM_CHAT_ID:
        return
    
    try: 
        requests.post(
            f"https://api.telegram.org/bot{Config. TELEGRAM_BOT_TOKEN}/sendMessage",
            json={
                "chat_id": Config.TELEGRAM_CHAT_ID,
                "text": f"{'✅' if success else '❌'} [Shorts]\n\n{message}",
                "parse_mode":  "HTML"
            },
            timeout=10
        )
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
        print(f"[{service}] Downloaded: {size / 1024 / 1024:. 2f} MB")
        return size > 50000
        
    except Exception as e:
        print(f"[{service}] Download error: {e}")
        return False


# ============================================================
# Pollo AI Client (수정됨!)
# ============================================================

class PolloAIClient:
    """Pollo AI API Client - 공식 문서 기반"""
    
    # 사용 가능한 모델들
    MODELS = [
        "pollo/pollo-v2-0",
        "pollo/pollo-v1-5",
        "kling/kling-v2-0",
        "luma/luma-ray-2-0",
        "minimax/minimax-hailuo-2.3",
        "pixverse/pixverse-v5-5",
    ]
    
    def __init__(self):
        self.api_key = Config. POLLO_API_KEY
        self.base_url = Config.POLLO_BASE_URL
        
        # 환경변수로 모델 커스텀 가능
        models_env = os.getenv("POLLO_MODELS", "")
        if models_env:
            self.models = [m.strip() for m in models_env. split(",") if m.strip()]
        else:
            self.models = self. MODELS
    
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
                endpoint = f"{self. base_url}/{model}"
                
                # 공식 API 형식에 맞춤! 
                payload = {
                    "input": {
                        "prompt":  prompt,
                        "length": Config.VIDEO_DURATION,
                        "resolution": Config.VIDEO_RESOLUTION,
                        "generateAudio": True
                    }
                }
                
                headers = {
                    "x-api-key":  self.api_key,  # 이게 핵심!
                    "Content-Type": "application/json"
                }
                
                response = requests.post(
                    endpoint,
                    json=payload,
                    headers=headers,
                    timeout=60
                )
                
                print(f"[POLLO] Response:  {response.status_code}")
                
                if response.status_code == 200:
                    result = response.json()
                    print(f"[POLLO] Result: {result}")
                    
                    # task_id 또는 request_id 찾기
                    task_id = (
                        result.get("id") or
                        result.get("task_id") or
                        result.get("request_id") or
                        result.get("data", {}).get("id")
                    )
                    
                    if task_id:
                        print(f"[POLLO] Task ID: {task_id}")
                        if self._wait_for_task(task_id, model, output_path):
                            return True
                        continue
                    
                    # 직접 URL 반환하는 경우
                    video_url = (
                        result.get("output", {}).get("video") or
                        result.get("video_url") or
                        result.get("url")
                    )
                    if video_url: 
                        if download_video(video_url, output_path, "POLLO"):
                            return True
                
                elif response.status_code == 401:
                    print(f"[POLLO] Unauthorized - check API key")
                    break  # 키가 잘못되면 다른 모델도 안됨
                elif response.status_code == 402:
                    print(f"[POLLO] Insufficient credits")
                    break
                elif response.status_code == 429:
                    print(f"[POLLO] Rate limited, waiting...")
                    time. sleep(10)
                else:
                    print(f"[POLLO] Error {response.status_code}:  {response.text[: 200]}")
                    
            except requests.exceptions.ConnectionError as e:
                print(f"[POLLO] Connection error: {e}")
            except Exception as e: 
                print(f"[POLLO] Error: {type(e).__name__}: {e}")
        
        print("[POLLO] All models failed")
        return False
    
    def _wait_for_task(self, task_id:  str, model: str, output_path:  str) -> bool:
        """Poll for task completion"""
        print(f"[POLLO] Waiting for task:  {task_id}")
        
        headers = {
            "x-api-key": self.api_key,
            "Content-Type": "application/json"
        }
        
        # 가능한 status 엔드포인트들
        status_endpoints = [
            f"{self.base_url}/{model}/{task_id}",
            f"{self.base_url}/status/{task_id}",
            f"https://pollo.ai/api/platform/requests/{task_id}",
        ]
        
        max_wait = 600
        start = time.time()
        
        while time.time() - start < max_wait:
            for endpoint in status_endpoints:
                try: 
                    response = requests.get(endpoint, headers=headers, timeout=30)
                    
                    if response. status_code == 200:
                        data = response.json()
                        status = str(data.get("status", "")).lower()
                        
                        print(f"[POLLO] Status: {status} ({int(time.time()-start)}s)")
                        
                        if status in ["completed", "success", "done", "finished", "succeeded"]:
                            video_url = (
                                data. get("output", {}).get("video") or
                                data.get("video_url") or
                                data.get("url") or
                                data.get("result", {}).get("url")
                            )
                            if video_url: 
                                return download_video(video_url, output_path, "POLLO")
                        
                        if status in ["failed", "error"]:
                            print(f"[POLLO] Task failed: {data.get('error', 'Unknown')}")
                            return False
                        
                        break  # 유효한 응답, 다른 endpoint 시도 안함
                        
                except: 
                    continue
            
            time.sleep(10)
        
        print("[POLLO] Timeout")
        return False


# ============================================================
# Kling AI Client (수정됨!)
# ============================================================

class KlingAIClient:
    """Kling AI API Client - 공식 문서 기반"""
    
    # 문서에서 확인된 모델명들
    MODELS = [
        "kling-v1",
        "kling-v1-6", 
        "kling-v2-master",
        "kling-v2-1-master",
        "kling-v2-5-turbo",
        "kling-v2-6",
    ]
    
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
        
        # 여러 모델 시도 (rate limit 우회)
        for model in self.MODELS:
            print(f"[KLING] Trying model: {model}")
            
            try: 
                # 공식 API 형식
                payload = {
                    "model_name": model,
                    "prompt":  prompt,  # Required! 
                    # 선택적 파라미터
                    "duration": "5",  # "5" 또는 "10"
                    "aspect_ratio": "9:16",
                }
                
                response = requests.post(
                    f"{self.base_url}/videos/text2video",
                    headers=headers,
                    json=payload,
                    timeout=60
                )
                
                print(f"[KLING] Response: {response.status_code}")
                
                if response.status_code == 200:
                    result = response.json()
                    
                    if result.get("code") != 0:
                        print(f"[KLING] API Error: {result.get('message')}")
                        continue
                    
                    data = result.get("data", {})
                    task_id = data. get("task_id")
                    
                    if task_id: 
                        print(f"[KLING] Task created: {task_id}")
                        if self._wait_for_task(task_id, output_path):
                            return True
                
                elif response.status_code == 429:
                    print(f"[KLING] Rate limited on {model}, trying next...")
                    time. sleep(5)
                    continue
                    
                elif response.status_code == 400:
                    print(f"[KLING] Bad request for {model}:  {response.text[: 200]}")
                    continue
                    
                else: 
                    print(f"[KLING] Error {response. status_code}: {response.text[:200]}")
                    
            except Exception as e:
                print(f"[KLING] Error with {model}: {e}")
                continue
        
        print("[KLING] All models failed")
        return False
    
    def _wait_for_task(self, task_id: str, output_path: str) -> bool:
        """Poll for task completion"""
        print(f"[KLING] Waiting for task: {task_id}")
        
        max_wait = 900
        start = time. time()
        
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
                
                if response.status_code == 200:
                    result = response.json()
                    data = result.get("data", {})
                    
                    # 응답이 리스트인 경우 처리
                    if isinstance(data, list) and len(data) > 0:
                        data = data[0]
                    
                    status = data. get("task_status", "unknown")
                    print(f"[KLING] Status: {status} ({int(time. time()-start)}s)")
                    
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
            
            time.sleep(15)
        
        print("[KLING] Timeout")
        return False


# ============================================================
# FFmpeg Fallback (수정됨!)
# ============================================================

class FFmpegFallback: 
    """FFmpeg based video generation fallback"""
    
    @staticmethod
    def generate(product_info: Dict[str, Any], output_path: str) -> bool:
        """Generate simple video with FFmpeg"""
        try:
            print("[FFMPEG] Generating fallback video...")
            
            # 공백 제거! 
            output_path = output_path.replace(" ", "")
            
            duration = 10
            width, height = 720, 1280
            
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            
            # 방법 1: 단순 색상 배경 + 오디오
            cmd = [
                "ffmpeg", "-y",
                "-f", "lavfi", "-i", f"color=size={width}x{height}:rate=30:color=0x1a1a3e:duration={duration}",
                "-f", "lavfi", "-i", f"anullsrc=channel_layout=stereo:sample_rate=44100",
                "-t", str(duration),
                "-c: v", "libx264",
                "-preset", "fast",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac",
                "-shortest",
                output_path
            ]
            
            print("[FFMPEG] Running...")
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            
            if result.returncode != 0:
                print(f"[FFMPEG] First attempt failed: {result.stderr[: 300]}")
                
                # 방법 2: 더 단순하게
                cmd2 = [
                    "ffmpeg", "-y",
                    "-f", "lavfi", "-i", f"color=c=blue:s={width}x{height}: d={duration}",
                    "-f", "lavfi", "-i", "anullsrc",
                    "-t", str(duration),
                    "-c:v", "libx264",
                    "-c:a", "aac",
                    "-shortest",
                    output_path
                ]
                
                result = subprocess.run(cmd2, capture_output=True, text=True, timeout=120)
            
            if Path(output_path).exists():
                size = Path(output_path).stat().st_size
                if size > 50000:
                    print(f"[FFMPEG] Success! Size: {size / 1024:. 0f} KB")
                    return True
            
            print(f"[FFMPEG] Failed:  {result.stderr[: 500]}")
            return False
            
        except Exception as e: 
            print(f"[FFMPEG] Error: {e}")
            return False


# ============================================================
# Video Generator Manager
# ============================================================

class VideoGenerator:
    """Manages multiple video generation services"""
    
    def __init__(self):
        self.services:  List[Tuple[str, Any]] = []
        
        if Config.POLLO_API_KEY:
            self. services.append(("Pollo AI", PolloAIClient()))
            print("[INIT] Pollo AI:  ✓")
        
        if Config.KLINGAI_ACCESS_KEY and Config.KLINGAI_SECRET_KEY:
            self. services.append(("Kling AI", KlingAIClient()))
            print("[INIT] Kling AI: ✓")
        
        print(f"[INIT] {len(self.services)} AI services ready")
    
    def generate(self, prompt: str, output_path: str, product_info: Dict) -> Tuple[bool, str]:
        """Try all services until one succeeds"""
        
        # 출력 경로 공백 제거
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
    
    Config.OUTPUT_DIR. mkdir(exist_ok=True)
    Config.ARTIFACTS_DIR.mkdir(exist_ok=True)
    
    # 공백 없는 경로! 
    output_file = str(Config.OUTPUT_DIR / "video. mp4")
    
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
        
        print(f"[STORY] Product:  {product. get('product_name')}")
        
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
        
        title = f"{product. get('product_name')} - {product.get('tagline', '')}"[:100]
        description = f"""
{product.get('emotional_hook', '')}

✨ {product. get('product_name')}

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
            
            if result. get("success"):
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
        send_telegram(f"실패: {str(e)[:200]}", False)
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
