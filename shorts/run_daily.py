#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Daily Shorts Pipeline
Integrated video generation with Kling AI 2.6 + Pollo AI
"""

import os
import sys
import time
import requests
from pathlib import Path
from datetime import datetime, timedelta

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent. parent))


def send_telegram_notification(message:  str, success: bool = True):
    """Send status notification via Telegram"""
    bot_token = os. getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os. getenv("TELEGRAM_CHAT_ID")
    
    if not bot_token or not chat_id:
        print("[NOTIFY] Telegram not configured")
        return
    
    emoji = "✅" if success else "❌"
    full_message = f"{emoji} [AutoPostDaily Shorts]\n\n{message}"
    
    try: 
        requests.post(
            f"https://api.telegram.org/bot{bot_token}/sendMessage",
            json={"chat_id":  chat_id, "text": full_message, "parse_mode":  "HTML"},
            timeout=10
        )
    except Exception as e:
        print(f"[NOTIFY] Telegram error: {e}")


def generate_video_with_pollo(prompt: str, output_file: str) -> bool:
    """Generate video using Pollo AI"""
    api_key = os. getenv("POLLO_API_KEY")
    if not api_key:
        print("[POLLO] API key not found")
        return False
    
    try: 
        print("[POLLO] Starting video generation...")
        
        # Step 1: Create generation task
        response = requests.post(
            "https://api.pollo.ai/v1/video/generate",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            },
            json={
                "prompt": prompt,
                "model": "kling-2.6",
                "duration": 10,
                "aspect_ratio": "9:16",
                "resolution": "1080p",
                "audio":  True
            },
            timeout=60
        )
        response.raise_for_status()
        result = response.json()
        
        task_id = result. get("task_id") or result.get("data", {}).get("task_id")
        if not task_id:
            print(f"[POLLO] No task_id in response: {result}")
            return False
        
        print(f"[POLLO] Task created: {task_id}")
        
        # Step 2: Poll for completion
        max_wait = 600  # 10 minutes
        start_time = time. time()
        
        while time.time() - start_time < max_wait:
            status_response = requests.get(
                f"https://api.pollo.ai/v1/video/status/{task_id}",
                headers={"Authorization": f"Bearer {api_key}"},
                timeout=30
            )
            status_response.raise_for_status()
            status_data = status_response.json()
            
            status = status_data. get("status", "unknown")
            print(f"[POLLO] Status:  {status} ({int(time.time() - start_time)}s)")
            
            if status == "completed": 
                video_url = status_data.get("video_url")
                if video_url: 
                    # Download video
                    video_response = requests.get(video_url, timeout=120)
                    video_response.raise_for_status()
                    
                    Path(output_file).parent.mkdir(parents=True, exist_ok=True)
                    with open(output_file,'wb') as f:
                        f.write(video_response.content)
                    
                    print(f"[POLLO] Video saved:  {output_file}")
                    return True
                else: 
                    print("[POLLO] No video_url in completed task")
                    return False
                    
            elif status in ["failed", "error"]:
                print(f"[POLLO] Generation failed: {status_data.get('error', 'Unknown')}")
                return False
            
            time.sleep(15)
        
        print("[POLLO] Timeout waiting for video")
        return False
        
    except Exception as e:
        print(f"[POLLO] Error:  {type(e).__name__}: {e}")
        return False


def generate_video_with_kling(prompt: str, output_file: str) -> bool:
    """Generate video using Kling AI 2.6"""
    try:
        import jwt
    except ImportError: 
        print("[KLING] PyJWT not installed, skipping")
        return False
    
    access_key = os.getenv("KLINGAI_ACCESS_KEY")
    secret_key = os. getenv("KLINGAI_SECRET_KEY")
    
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
        
        # Step 1: Create generation task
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
            print(f"[KLING] No task_id in response:  {result}")
            return False
        
        print(f"[KLING] Task created: {task_id}")
        
        # Step 2: Poll for completion
        max_wait = 900  # 15 minutes (Kling can be slower)
        start_time = time.time()
        
        while time.time() - start_time < max_wait: 
            # Refresh token for long waits
            now = datetime.utcnow()
            payload = {
                "iss": access_key,
                "exp": int((now + timedelta(hours=1)).timestamp()),
                "nbf": int((now - timedelta(seconds=5)).timestamp())
            }
            token = jwt.encode(payload, secret_key, algorithm="HS256")
            headers["Authorization"] = f"Bearer {token}"
            
            status_response = requests. get(
                f"https://api.klingai.com/v1/videos/text2video/{task_id}",
                headers=headers,
                timeout=30
            )
            status_response. raise_for_status()
            status_data = status_response.json()
            
            data = status_data. get("data", {})
            status = data.get("task_status", "unknown")
            print(f"[KLING] Status: {status} ({int(time.time() - start_time)}s)")
            
            if status == "succeed":
                videos = data.get("task_result", {}).get("videos", [])
                if videos: 
                    video_url = videos[0]. get("url")
                    if video_url: 
                        # Download video
                        video_response = requests.get(video_url, timeout=180)
                        video_response.raise_for_status()
                        
                        Path(output_file).parent.mkdir(parents=True, exist_ok=True)
                        with open(output_file, 'wb') as f:
                            f.write(video_response.content)
                        
                        print(f"[KLING] Video saved: {output_file}")
                        return True
                
                print("[KLING] No video URL in result")
                return False
                
            elif status == "failed":
                print(f"[KLING] Generation failed: {data. get('task_status_msg', 'Unknown')}")
                return False
            
            time.sleep(15)
        
        print("[KLING] Timeout waiting for video")
        return False
        
    except Exception as e: 
        print(f"[KLING] Error: {type(e).__name__}: {e}")
        return False


def generate_video_with_runway(prompt: str, output_file: str) -> bool:
    """Generate video using Runway ML (fallback)"""
    api_key = os. getenv("RUNWAY_API_KEY")
    if not api_key:
        print("[RUNWAY] API key not found")
        return False
    
    try: 
        print("[RUNWAY] Starting video generation...")
        response = requests.post(
            "https://api.runwayml.com/v1/generate",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "prompt": prompt,
                "duration": 10,
                "ratio": "9:16"
            },
            timeout=60
        )
        response.raise_for_status()
        result = response.json()
        
        video_url = result. get("output", {}).get("url")
        if not video_url: 
            print("[RUNWAY] No video URL in response")
            return False
        
        video_response = requests. get(video_url, timeout=120)
        video_response.raise_for_status()
        
        Path(output_file).parent.mkdir(parents=True, exist_ok=True)
        with open(output_file, 'wb') as f:
            f.write(video_response.content)
        
        print(f"[RUNWAY] Video saved: {output_file}")
        return True
        
    except Exception as e:
        print(f"[RUNWAY] Error: {type(e).__name__}: {e}")
        return False


def generate_video_fallback(product_info: dict, output_file: str) -> bool:
    """Fallback:  Generate with FFmpeg using cinematic renderer"""
    try: 
        print("[FALLBACK] Using FFmpeg cinematic generator...")
        
        from shorts.cinematic_renderer import (
            generate_gradient_background,
            create_cinematic_title_overlay,
            render_scene_with_overlay,
            concat_scenes
        )
        import tempfile
        import subprocess
        
        duration = 15
        
        with tempfile.TemporaryDirectory() as tmp: 
            tmp_path = Path(tmp)
            
            # Generate gradient background
            bg_path = tmp_path / "bg. mp4"
            generate_gradient_background(bg_path, duration, animation_type="rotating")
            
            # Create title overlay
            title = product_info.get("product_name", "Featured Product")
            subtitle = product_info. get("tagline", "Must Have Item")
            
            ass_path = tmp_path / "title.ass"
            create_cinematic_title_overlay(title, subtitle, duration, ass_path)
            
            # Create silent audio track
            audio_path = tmp_path / "silence.aac"
            subprocess.run([
                "ffmpeg", "-y", "-f", "lavfi",
                "-i", "anullsrc=r=44100:cl=stereo",
                "-t", str(duration),
                "-c:a", "aac", "-b:a", "128k",
                str(audio_path)
            ], check=True, capture_output=True)
            
            # Render final video
            Path(output_file).parent.mkdir(parents=True, exist_ok=True)
            render_scene_with_overlay(bg_path, ass_path, audio_path, duration, Path(output_file))
        
        if Path(output_file).exists():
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

슬로건: {product.get('tagline', '')}

이 제품의 핵심 가치: {product. get('solution_benefit', '')}

스타일: 프리미엄 제품 광고, 시네마틱 조명, 세련된 배경,
제품이 중앙에 우아하게 등장하며 천천히 회전,
고급스러운 분위기, 4K 고화질, 전문가급 품질
""".strip()
    else:
        return f"""
Product showcase: {product.get('product_name', 'Premium Product')}

Tagline: {product.get('tagline', '')}

Core value: {product.get('solution_benefit', '')}

Style: Premium product commercial, cinematic lighting, elegant background,
product appearing center frame with graceful rotation,
luxurious atmosphere, 4K ultra HD, professional quality
""".strip()


def main():
    print("=" * 60)
    print(f"[SHORTS] Daily Pipeline - {datetime.now().isoformat()}")
    print("=" * 60)
    
    # Setup paths
    out_dir = Path("out")
    out_dir.mkdir(exist_ok=True)
    artifacts_dir = Path("artifacts")
    artifacts_dir.mkdir(exist_ok=True)
    
    output_file = str(out_dir / "video. mp4")
    
    try:
        # Step 1: Generate product concept with AI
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
                "emotional_hook": "건강한 내일은 오늘부터 시작됩니다",
                "solution_benefit": "손목 위의 건강 파트너",
                "features": ["심박수 측정", "수면 분석", "운동 추적", "스트레스 관리", "건강 알림"],
                "price_range": "₩89,000"
            }
        
        print(f"[SHORTS] Product:  {product. get('product_name')}")
        print(f"[SHORTS] Tagline:  {product.get('tagline')}")
        
        # Generate prompt
        prompt = generate_product_prompt(product)
        print(f"[SHORTS] Prompt generated ({len(prompt)} chars)")
        
        # Step 2: Try video generation services in priority order
        print("\n[STEP 2] Generating video with AI...")
        
        # Reorder:  Pollo first (Kling hit rate limit)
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
                continue
        
        # Try FFmpeg fallback if all AI services failed
        if not success:
            print("\n[SHORTS] All AI services failed, trying FFmpeg fallback...")
            if generate_video_fallback(product, output_file):
                success = True
                used_service = "FFmpeg Fallback"
        
        if not success:
            raise Exception("All video generation methods failed")
        
        print(f"\n[SHORTS] Video generated with:  {used_service}")
        
        # Step 3: Validate video
        print("\n[STEP 3] Validating video...")
        if not Path(output_file).exists():
            raise Exception("Video file not found after generation")
        
        file_size = Path(output_file).stat().st_size
        print(f"[SHORTS] Video size: {file_size / 1024 / 1024:. 2f} MB")
        
        if file_size < 10000:  # Less than 10KB is probably invalid
            raise Exception(f"Video file too small: {file_size} bytes")
        
        # Step 4: Upload to YouTube
        print("\n[STEP 4] Uploading to YouTube...")
        
        title = f"{product.get('product_name')} - {product.get('tagline', 'Must Have!')}"[: 100]
        description = f"""
{product.get('emotional_hook', '')}

✨ {product.get('product_name')}
{product.get('solution_benefit', '')}

🔥 주요 특징: 
{chr(10).join(f'• {f}' for f in product.get('features', [])[:5])}

💰 가격: {product.get('price_range', '')}

#shorts #제품추천 #꿀템 #추천템 #쇼핑 #AI추천
""".strip()
        
        tags = ["shorts", "추천", "제품리뷰", "꿀템", "쇼핑"]
        
        try:
            from shorts.youtube_uploader import upload_to_youtube
            upload_result = upload_to_youtube(
                video_path=output_file,
                title=title,
                description=description,
                tags=tags,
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
                f"❌ 오류: {str(upload_error)[: 100]}",
                success=False
            )
        
        return True
        
    except Exception as e: 
        print(f"\n[SHORTS] ❌ FAILED: {e}")
        
        send_telegram_notification(
            f"영상 생성 실패\n\n❌ 오류: {str(e)[:200]}",
            success=False
        )
        
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
