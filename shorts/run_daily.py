#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Daily Shorts Pipeline
Integrated video generation with Kling AI 2.6 + Pollo AI
"""

import os
import sys
import time
import subprocess
import requests
from pathlib import Path
from datetime import datetime, timedelta


# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))


def send_telegram_notification(message: str, success: bool = True):
    """Send status notification via Telegram"""
    bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    
    if not bot_token or not chat_id:
        print("[NOTIFY] Telegram not configured")
        return
    
    emoji = "✅" if success else "❌"
    full_message = f"{emoji} [AutoPostDaily Shorts]\n\n{message}"
    
    try: 
        requests.post(
            f"https://api.telegram.org/bot{bot_token}/sendMessage",
            json={"chat_id": chat_id, "text": full_message, "parse_mode": "HTML"},
            timeout=10
        )
    except Exception as e:
        print(f"[NOTIFY] Telegram error: {e}")


def generate_video_with_pollo(prompt: str, output_file: str) -> bool:
    """Generate video using Pollo AI"""
    api_key = os.getenv("POLLO_API_KEY")
    if not api_key: 
        print("[POLLO] API key not found")
        return False
    
    try: 
        print("[POLLO] Starting video generation...")
        
        # Try different possible endpoints
        endpoints = [
            "https://api.pollo.ai/v1/video/generate",
            "https://pollo.ai/api/v1/video/generate",
            "https://app.pollo.ai/api/v1/generate",
        ]
        
        for endpoint in endpoints: 
            try: 
                print(f"[POLLO] Trying endpoint: {endpoint}")
                response = requests.post(
                    endpoint,
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "prompt": prompt,
                        "model": "kling-2.6",
                        "duration": 10,
                        "aspect_ratio": "9:16",
                        "resolution": "1080p"
                    },
                    timeout=60
                )
                
                if response. status_code == 200:
                    result = response.json()
                    task_id = result.get("task_id") or result.get("data", {}).get("task_id") or result.get("id")
                    
                    if task_id:
                        print(f"[POLLO] Task created: {task_id}")
                        # Continue with polling... 
                        return poll_pollo_task(api_key, task_id, endpoint, output_file)
                    
                    # Maybe direct video URL? 
                    video_url = result.get("video_url") or result.get("url") or result.get("output", {}).get("url")
                    if video_url:
                        return download_video(video_url, output_file, "POLLO")
                        
                print(f"[POLLO] Endpoint {endpoint} returned {response.status_code}")
                
            except requests.exceptions.ConnectionError:
                print(f"[POLLO] Could not connect to {endpoint}")
                continue
        
        print("[POLLO] All endpoints failed")
        return False
        
    except Exception as e:
        print(f"[POLLO] Error: {type(e).__name__}: {e}")
        return False


def poll_pollo_task(api_key: str, task_id: str, base_endpoint: str, output_file: str) -> bool:
    """Poll Pollo AI for task completion"""
    base_url = base_endpoint.rsplit('/generate', 1)[0]
    status_url = f"{base_url}/status/{task_id}"
    
    max_wait = 600
    start_time = time. time()
    
    while time.time() - start_time < max_wait:
        try:
            response = requests.get(
                status_url,
                headers={"Authorization": f"Bearer {api_key}"},
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                status = data.get("status", "unknown")
                print(f"[POLLO] Status: {status}")
                
                if status in ["completed", "success", "done"]:
                    video_url = data. get("video_url") or data.get("url") or data.get("output", {}).get("url")
                    if video_url: 
                        return download_video(video_url, output_file, "POLLO")
                
                if status in ["failed", "error"]:
                    print(f"[POLLO] Task failed: {data. get('error', 'Unknown')}")
                    return False
                    
        except Exception as e:
            print(f"[POLLO] Poll error: {e}")
        
        time.sleep(15)
    
    print("[POLLO] Timeout")
    return False


def download_video(video_url: str, output_file: str, service: str) -> bool:
    """Download video from URL"""
    try:
        print(f"[{service}] Downloading video...")
        response = requests.get(video_url, timeout=180)
        response.raise_for_status()
        
        Path(output_file).parent.mkdir(parents=True, exist_ok=True)
        with open(output_file, 'wb') as f:
            f.write(response.content)
        
        print(f"[{service}] Video saved: {output_file}")
        return True
    except Exception as e: 
        print(f"[{service}] Download error: {e}")
        return False


def generate_video_with_kling(prompt: str, output_file: str) -> bool:
    """Generate video using Kling AI 2.6"""
    try:
        import jwt
    except ImportError: 
        print("[KLING] PyJWT not installed, skipping")
        return False
    
    access_key = os.getenv("KLINGAI_ACCESS_KEY")
    secret_key = os.getenv("KLINGAI_SECRET_KEY")
    
    if not access_key or not secret_key:
        print("[KLING] API keys not found")
        return False
    
    try: 
        print("[KLING] Starting video generation...")
        
        # Generate JWT token
        now = datetime.utcnow()
        payload = {
            "iss": access_key,
            "exp": int((now + timedelta(hours=1)).timestamp()),
            "nbf": int((now - timedelta(seconds=5)).timestamp())
        }
        token = jwt.encode(payload, secret_key, algorithm="HS256")
        
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        
        response = requests.post(
            "https://api.klingai.com/v1/videos/text2video",
            headers=headers,
            json={
                "model_name": "kling-v2-6",
                "prompt": prompt,
                "duration": "10",
                "aspect_ratio": "9:16",
                "mode": "pro",
                "with_audio": True,
                "cfg_scale": 0.5
            },
            timeout=60
        )
        response.raise_for_status()
        result = response.json()
        
        task_id = result.get("data", {}).get("task_id")
        if not task_id: 
            print(f"[KLING] No task_id:  {result}")
            return False
        
        print(f"[KLING] Task created: {task_id}")
        
        # Poll for completion
        max_wait = 900
        start_time = time.time()
        
        while time.time() - start_time < max_wait:
            now = datetime.utcnow()
            payload = {
                "iss": access_key,
                "exp": int((now + timedelta(hours=1)).timestamp()),
                "nbf": int((now - timedelta(seconds=5)).timestamp())
            }
            token = jwt.encode(payload, secret_key, algorithm="HS256")
            
            status_response = requests.get(
                f"https://api.klingai.com/v1/videos/text2video/{task_id}",
                headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                timeout=30
            )
            status_response.raise_for_status()
            data = status_response. json().get("data", {})
            status = data.get("task_status", "unknown")
            
            print(f"[KLING] Status:  {status} ({int(time.time() - start_time)}s)")
            
            if status == "succeed":
                videos = data.get("task_result", {}).get("videos", [])
                if videos and videos[0].get("url"):
                    return download_video(videos[0]["url"], output_file, "KLING")
                return False
                
            elif status == "failed": 
                print(f"[KLING] Failed: {data.get('task_status_msg')}")
                return False
            
            time.sleep(15)
        
        print("[KLING] Timeout")
        return False
        
    except Exception as e: 
        print(f"[KLING] Error: {type(e).__name__}: {e}")
        return False


def generate_video_with_runway(prompt: str, output_file: str) -> bool:
    """Generate video using Runway ML"""
    api_key = os. getenv("RUNWAY_API_KEY")
    if not api_key:
        print("[RUNWAY] API key not found")
        return False
    
    try: 
        print("[RUNWAY] Starting video generation...")
        response = requests.post(
            "https://api.runwayml.com/v1/generate",
            headers={"Authorization": f"Bearer {api_key}"},
            json={"prompt": prompt, "duration": 10, "ratio": "9:16"},
            timeout=60
        )
        response.raise_for_status()
        result = response. json()
        
        video_url = result. get("output", {}).get("url")
        if video_url:
            return download_video(video_url, output_file, "RUNWAY")
        
        print("[RUNWAY] No video URL in response")
        return False
        
    except Exception as e: 
        print(f"[RUNWAY] Error: {type(e).__name__}: {e}")
        return False


def generate_video_fallback(product_info: dict, output_file: str) -> bool:
    """Fallback:  Generate simple video with FFmpeg"""
    try:
        print("[FALLBACK] Using simple FFmpeg generator...")
        
        import tempfile
        
        duration = 15
        width = 720
        height = 1280
        
        title = product_info.get("product_name", "Featured Product")
        tagline = product_info.get("tagline", "Must Have Item")
        
        # Escape text for FFmpeg
        title_escaped = title.replace("'", "'\\''").replace(":", "\\:")
        tagline_escaped = tagline.replace("'", "'\\''").replace(":", "\\:")
        
        Path(output_file).parent.mkdir(parents=True, exist_ok=True)
        
        # Simple approach: solid color background with text overlay
        cmd = [
            "ffmpeg", "-y",
            "-f", "lavfi",
            "-i", f"color=c=0x1a1a2e:s={width}x{height}:d={duration}:r=30",
            "-f", "lavfi",
            "-i", f"anullsrc=r=44100:cl=stereo",
            "-t", str(duration),
            "-vf", f"drawtext=text='{title_escaped}': fontcolor=white:fontsize=48:x=(w-text_w)/2:y=(h-text_h)/2-50,drawtext=text='{tagline_escaped}':fontcolor=0xcccccc:fontsize=32:x=(w-text_w)/2:y=(h-text_h)/2+50",
            "-c:v", "libx264",
            "-preset", "medium",
            "-crf", "23",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "128k",
            "-shortest",
            output_file
        ]
        
        print(f"[FALLBACK] Running FFmpeg...")
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        if result.returncode != 0:
            print(f"[FALLBACK] FFmpeg error: {result.stderr[: 500]}")
            
            # Even simpler fallback without text
            print("[FALLBACK] Trying minimal video...")
            cmd_simple = [
                "ffmpeg", "-y",
                "-f", "lavfi",
                "-i", f"color=c=0x2a2a4e:s={width}x{height}:d={duration}:r=30",
                "-f", "lavfi",
                "-i", "anullsrc=r=44100:cl=stereo",
                "-t", str(duration),
                "-c:v", "libx264",
                "-preset", "fast",
                "-crf", "28",
                "-pix_fmt", "yuv420p",
                "-c: a", "aac",
                "-b:a", "128k",
                "-shortest",
                output_file
            ]
            
            result = subprocess.run(cmd_simple, capture_output=True, text=True)
            
            if result.returncode != 0:
                print(f"[FALLBACK] Minimal FFmpeg also failed: {result.stderr[:300]}")
                return False
        
        if Path(output_file).exists() and Path(output_file).stat().st_size > 10000:
            print(f"[FALLBACK] Video saved: {output_file}")
            return True
        
        return False
        
    except Exception as e: 
        print(f"[FALLBACK] Error: {type(e).__name__}: {e}")
        return False


def generate_product_prompt(product:  dict, language: str = "ko") -> str:
    """Generate video prompt from product info"""
    if language == "ko": 
        return f"""
제품 소개 영상:  {product.get('product_name', 'Premium Product')}
슬로건: {product. get('tagline', '')}
핵심 가치: {product. get('solution_benefit', '')}
스타일: 프리미엄 제품 광고, 시네마틱 조명, 세련된 배경, 4K 고화질
""".strip()
    else:
        return f"""
Product showcase: {product.get('product_name', 'Premium Product')}
Tagline: {product.get('tagline', '')}
Style: Premium product commercial, cinematic lighting, 4K ultra HD
""".strip()


def main():
    print("=" * 60)
    print(f"[SHORTS] Daily Pipeline - {datetime.now().isoformat()}")
    print("=" * 60)
    
    out_dir = Path("out")
    out_dir.mkdir(exist_ok=True)
    Path("artifacts").mkdir(exist_ok=True)
    
    output_file = str(out_dir / "video. mp4")
    
    try:
        # Step 1: Generate product concept
        print("\n[STEP 1] Generating product concept...")
        
        try:
            from shorts.ai_storyline_generator import AIStorylineGenerator
            story_gen = AIStorylineGenerator()
            product = story_gen.generate_daily_product_topic()
        except Exception as e: 
            print(f"[SHORTS] AI storyline error: {e}, using default")
            product = {
                "product_name": "스마트 워치 프로",
                "tagline": "당신의 건강을 24시간 케어",
                "emotional_hook": "건강한 내일은 오늘부터",
                "solution_benefit": "손목 위의 건강 파트너",
                "features": ["심박수 측정", "수면 분석", "운동 추적", "스트레스 관리", "건강 알림"],
                "price_range": "₩89,000"
            }
        
        print(f"[SHORTS] Product: {product. get('product_name')}")
        print(f"[SHORTS] Tagline: {product.get('tagline')}")
        
        prompt = generate_product_prompt(product)
        print(f"[SHORTS] Prompt generated ({len(prompt)} chars)")
        
        # Step 2: Try video generation services
        print("\n[STEP 2] Generating video...")
        
        services = [
            ("Pollo AI", generate_video_with_pollo),
            ("Kling AI 2.6", generate_video_with_kling),
            ("Runway ML", generate_video_with_runway),
        ]
        
        success = False
        used_service = None
        
        for service_name, generate_func in services: 
            print(f"\n[SHORTS] Trying {service_name}...")
            try:
                if generate_func(prompt, output_file):
                    success = True
                    used_service = service_name
                    print(f"[SHORTS] ✓ {service_name} succeeded!")
                    break
            except Exception as e:
                print(f"[SHORTS] ✗ {service_name} failed: {e}")
        
        # FFmpeg fallback
        if not success: 
            print("\n[SHORTS] All AI services failed, trying FFmpeg fallback...")
            if generate_video_fallback(product, output_file):
                success = True
                used_service = "FFmpeg Fallback"
        
        if not success:
            raise Exception("All video generation methods failed")
        
        print(f"\n[SHORTS] Video generated with: {used_service}")
        
        # Step 3: Validate
        print("\n[STEP 3] Validating video...")
        if not Path(output_file).exists():
            raise Exception("Video file not found")
        
        file_size = Path(output_file).stat().st_size
        print(f"[SHORTS] Video size: {file_size / 1024 / 1024:. 2f} MB")
        
        if file_size < 10000:
            raise Exception(f"Video too small: {file_size} bytes")
        
        # Step 4: Upload to YouTube
        print("\n[STEP 4] Uploading to YouTube...")
        
        title = f"{product.get('product_name')} - {product.get('tagline', 'Must Have!')}"[: 100]
        description = f"""
{product.get('emotional_hook', '')}

✨ {product.get('product_name')}
{product.get('solution_benefit', '')}

🔥 주요 특징: 
{chr(10).join(f'• {f}' for f in product.get('features', [])[:5])}

💰 가격:  {product.get('price_range', '')}

#shorts #제품추천 #꿀템 #추천템 #쇼핑 #AI추천
""".strip()
        
        try:
            from shorts.youtube_uploader import upload_to_youtube
            upload_result = upload_to_youtube(
                video_path=output_file,
                title=title,
                description=description,
                tags=["shorts", "추천", "제품리뷰", "꿀템", "쇼핑"],
                privacy_status=os.getenv("YOUTUBE_PRIVACY", "unlisted")
            )
            
            if upload_result.get("success"):
                video_id = upload_result.get("video_id")
                video_url = f"https://youtube.com/shorts/{video_id}"
                
                print(f"\n[SHORTS] ✅ SUCCESS!")
                print(f"[SHORTS] Video URL: {video_url}")
                
                send_telegram_notification(
                    f"🎬 새 숏폼 업로드 완료!\n\n"
                    f"📦 제품: {product. get('product_name')}\n"
                    f"🎥 서비스: {used_service}\n"
                    f"🔗 URL: {video_url}",
                    success=True
                )
            else: 
                raise Exception(f"Upload failed: {upload_result.get('error')}")
                
        except Exception as upload_error:
            print(f"[SHORTS] Upload error: {upload_error}")
            send_telegram_notification(
                f"🎬 영상 생성 완료, 업로드 실패\n\n"
                f"📦 제품: {product.get('product_name')}\n"
                f"🎥 서비스: {used_service}\n"
                f"❌ 오류: {str(upload_error)[:100]}",
                success=False
            )
        
        return True
        
    except Exception as e: 
        print(f"\n[SHORTS] ❌ FAILED: {e}")
        send_telegram_notification(f"영상 생성 실패\n\n❌ 오류: {str(e)[:200]}", success=False)
        return False


if __name__ == "__main__": 
    success = main()
    sys.exit(0 if success else 1)
