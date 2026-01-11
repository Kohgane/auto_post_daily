#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Daily Shorts Pipeline v2
Uses unified video generator with Kling AI 2.6 + Pollo AI
"""

import os
import sys
from pathlib import Path
from datetime import datetime

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent. parent))

from services.video_generator import VideoGeneratorManager, generate_product_video
from shorts.ai_storyline_generator import AIStorylineGenerator
from shorts.youtube_uploader import upload_to_youtube
from shorts.video_quality_validator import validate_video


def send_telegram_notification(message:  str, success: bool = True):
    """Send status notification via Telegram"""
    import requests
    
    bot_token = os. getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    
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


def main():
    print("=" * 60)
    print(f"[SHORTS] Daily Pipeline v2 - {datetime.now().isoformat()}")
    print("=" * 60)
    
    # Setup paths
    out_dir = Path("out")
    out_dir.mkdir(exist_ok=True)
    artifacts_dir = Path("artifacts")
    artifacts_dir.mkdir(exist_ok=True)
    
    output_file = out_dir / "video. mp4"
    
    try:
        # Step 1: Generate product concept with AI
        print("\n[STEP 1] Generating product concept...")
        story_gen = AIStorylineGenerator()
        product = story_gen.generate_daily_product_topic()
        script = story_gen. generate_narrative_script(product)
        
        print(f"[SHORTS] Product:  {product. get('product_name')}")
        print(f"[SHORTS] Tagline:  {product.get('tagline')}")
        
        # Step 2: Generate video with AI
        print("\n[STEP 2] Generating video with AI...")
        result = generate_product_video(
            product_name=product.get("product_name", "Featured Product"),
            tagline=product.get("tagline", ""),
            features=product.get("features", [])[: 5],
            price=product. get("price_range", ""),
            output_path=str(output_file),
            language="ko"
        )
        
        if not result.get("success"):
            raise Exception(f"Video generation failed: {result.get('error')}")
        
        print(f"[SHORTS] Video generated with:  {result. get('service')}")
        print(f"[SHORTS] Model used: {result.get('model')}")
        
        # Step 3: Validate video quality
        print("\n[STEP 3] Validating video quality...")
        validation = validate_video(str(output_file))
        
        if not validation.get("valid"):
            print(f"[SHORTS] Validation warnings: {validation.get('warnings')}")
        
        # Step 4: Upload to YouTube
        print("\n[STEP 4] Uploading to YouTube...")
        
        # Build video metadata
        title = f"{product.get('product_name')} - {product.get('tagline', 'Must Have!')}"[: 100]
        description = f"""
{product.get('emotional_hook', '')}

✨ {product.get('product_name')}
{product.get('solution_benefit', '')}

🔥 주요 특징:
{chr(10).join(f'• {f}' for f in product.get('features', [])[: 5])}

💰 가격:  {product.get('price_range', '')}

#shorts #제품추천 #꿀템 #추천템 #쇼핑 #AI추천
        """.strip()
        
        tags = ["shorts", "추천", "제품리뷰", "꿀템", "쇼핑", 
                product.get("product_name", "").replace(" ", "")]
        
        upload_result = upload_to_youtube(
            video_path=str(output_file),
            title=title,
            description=description,
            tags=tags,
            privacy_status=os.getenv("YOUTUBE_PRIVACY", "unlisted")
        )
        
        if upload_result.get("success"):
            video_id = upload_result. get("video_id")
            video_url = f"https://youtube.com/shorts/{video_id}"
            
            print(f"\n[SHORTS] ✅ SUCCESS!")
            print(f"[SHORTS] Video URL: {video_url}")
            
            send_telegram_notification(
                f"🎬 새 숏폼 업로드 완료!\n\n"
                f"📦 제품:  {product.get('product_name')}\n"
                f"🎥 서비스: {result.get('service')}\n"
                f"🔗 URL: {video_url}",
                success=True
            )
            
            return True
        else: 
            raise Exception(f"Upload failed: {upload_result.get('error')}")
        
    except Exception as e:
        print(f"\n[SHORTS] ❌ FAILED:  {e}")
        
        send_telegram_notification(
            f"영상 생성/업로드 실패\n\n"
            f"❌ 오류:  {str(e)[:200]}",
            success=False
        )
        
        # Try fallback if main generation failed
        if not output_file.exists():
            print("[SHORTS] Attempting fallback generation...")
            try:
                from shorts.auto_product_video import main as fallback_main
                fallback_main()
            except Exception as fallback_error: 
                print(f"[SHORTS] Fallback also failed: {fallback_error}")
        
        return False


if __name__ == "__main__": 
    success = main()
    sys.exit(0 if success else 1)
