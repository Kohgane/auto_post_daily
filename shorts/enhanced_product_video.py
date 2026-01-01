#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Enhanced Product Video Generator
Integrates AI storyline, cinematic rendering, and quality validation
High-quality video production with movie/music video style
"""

import os
import sys
import traceback
from pathlib import Path
from typing import List

# Import our new modules - try relative imports first
try:
    from .ai_storyline_generator import AIStorylineGenerator
    from .cinematic_renderer import (
        generate_gradient_background,
        create_cinematic_title_overlay,
        create_feature_cards_overlay,
        create_cta_overlay,
        render_scene_with_overlay,
        concat_scenes
    )
    from .video_quality_validator import VideoQualityValidator
except ImportError:
    # Fallback to absolute imports
    from shorts.ai_storyline_generator import AIStorylineGenerator
    from shorts.cinematic_renderer import (
        generate_gradient_background,
        create_cinematic_title_overlay,
        create_feature_cards_overlay,
        create_cta_overlay,
        render_scene_with_overlay,
        concat_scenes
    )
    from shorts.video_quality_validator import VideoQualityValidator


def generate_enhanced_audio(text: str, duration: float, output_path: Path) -> str:
    """
    Generate high-quality TTS audio narration
    Returns audio type: 'tts' or 'silent'
    """
    print(f"[ENHANCED] Generating audio narration ({duration:.1f}s)...")
    
    try:
        from gtts import gTTS
        import subprocess
        
        # Generate TTS
        tmp_mp3 = output_path.with_suffix(".tmp.mp3")
        tts = gTTS(text=text, lang="ko", slow=False)
        tts.save(str(tmp_mp3))
        
        # Convert to high-quality AAC with normalization
        subprocess.run([
            "ffmpeg", "-y",
            "-i", str(tmp_mp3),
            "-af", f"apad=pad_dur={duration},loudnorm=I=-16:TP=-1.5:LRA=11",  # Audio normalization
            "-t", str(duration),
            "-c:a", "aac",
            "-b:a", "192k",  # Higher bitrate for better quality
            "-ar", "48000",  # Higher sample rate
            "-vn",
            str(output_path)
        ], check=True, capture_output=True, text=True)
        
        tmp_mp3.unlink(missing_ok=True)
        print(f"[ENHANCED] TTS audio generated: {output_path}")
        return "tts"
        
    except Exception as e:
        print(f"[ENHANCED] TTS failed ({e}), generating silent audio")
        
        # Fallback to silent audio
        import subprocess
        subprocess.run([
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
            "-t", str(duration),
            "-c:a", "aac",
            "-b:a", "192k",
            "-vn",
            str(output_path)
        ], check=True, capture_output=True, text=True)
        
        return "silent"


def main():
    print("="*60)
    print("🎬 ENHANCED PRODUCT VIDEO GENERATOR")
    print("   AI-Powered Cinematic Production")
    print("="*60)
    
    # Create directories
    os.makedirs("out", exist_ok=True)
    os.makedirs("artifacts", exist_ok=True)
    
    # Step 1: Generate AI-powered storyline and product concept
    print("\n[STEP 1/5] Generating AI-powered product concept...")
    storyline_gen = AIStorylineGenerator()
    
    # Check if environment variables override AI generation
    if os.getenv("PRODUCT_NAME"):
        print("[ENHANCED] Using environment variables for product data")
        product_data = {
            "product_name": os.getenv("PRODUCT_NAME", "프리미엄 제품"),
            "tagline": os.getenv("TAGLINE", "당신의 일상을 바꿀 혁신"),
            "features": [x.strip() for x in os.getenv("FEATURES", "").split("|") if x.strip()] or 
                       ["특징 1", "특징 2", "특징 3", "특징 4", "특징 5"],
            "price_range": os.getenv("PRICE", "₩129,000"),
            "emotional_hook": "새로운 경험의 시작",
            "problem_statement": "일상의 불편함 해결",
            "solution_benefit": "더 나은 삶을 위한 선택"
        }
    else:
        print("[ENHANCED] Generating fresh daily product concept with AI")
        product_data = storyline_gen.generate_daily_product_topic()
    
    print(f"\n📦 Product: {product_data['product_name']}")
    print(f"💫 Tagline: {product_data['tagline']}")
    print(f"✨ Features: {len(product_data['features'])} items")
    
    # Generate narrative script
    print("\n[STEP 2/5] Generating narrative script...")
    script = storyline_gen.generate_narrative_script(product_data)
    
    # Calculate scene durations
    intro_dur = 3.5
    hero_dur = 5.0
    feat_dur = max(8.0, min(12.0, 2.2 * len(product_data['features'])))
    cta_dur = 4.5
    total_dur = intro_dur + hero_dur + feat_dur + cta_dur
    
    print(f"\n⏱️  Total duration: {total_dur:.1f}s")
    print(f"   Intro: {intro_dur:.1f}s | Hero: {hero_dur:.1f}s | Features: {feat_dur:.1f}s | CTA: {cta_dur:.1f}s")
    
    # Step 3: Generate audio narration
    print("\n[STEP 3/5] Generating audio narration...")
    
    # Create comprehensive narration text
    narration_parts = [
        script.get('intro_narration', product_data['emotional_hook']),
        script.get('hero_narration', product_data['tagline']),
    ] + script.get('features_narrations', product_data['features'])[:5] + [
        script.get('closing_narration', '지금 바로 경험하세요'),
        f"가격은 {product_data['price_range']}"
    ]
    
    full_narration = ". ".join([p for p in narration_parts if p])
    audio_path = Path("artifacts/narration.m4a")
    audio_type = generate_enhanced_audio(full_narration, total_dur, audio_path)
    
    print(f"[ENHANCED] Audio type: {audio_type}")
    
    # Step 4: Render cinematic scenes
    print("\n[STEP 4/5] Rendering cinematic scenes...")
    
    scenes: List[Path] = []
    
    # Scene 1: Intro with animated gradient
    print("\n  🎬 Scene 1: Intro")
    bg_intro = Path("artifacts/bg_intro.mp4")
    generate_gradient_background(bg_intro, intro_dur, 
                                colors=("#0f0c29", "#302b63"), 
                                animation_type="rotating")
    
    overlay_intro = Path("artifacts/overlay_intro.ass")
    create_cinematic_title_overlay(
        product_data['product_name'],
        script.get('intro_narration', product_data['emotional_hook']),
        intro_dur,
        overlay_intro,
        style="fade_zoom"
    )
    
    scene_intro = Path("artifacts/scene_intro.mp4")
    render_scene_with_overlay(bg_intro, overlay_intro, audio_path, intro_dur, scene_intro)
    scenes.append(scene_intro)
    
    # Scene 2: Hero section
    print("\n  🎬 Scene 2: Hero")
    bg_hero = Path("artifacts/bg_hero.mp4")
    generate_gradient_background(bg_hero, hero_dur,
                                colors=("#200122", "#6f0000"),
                                animation_type="pulsing")
    
    overlay_hero = Path("artifacts/overlay_hero.ass")
    create_cinematic_title_overlay(
        product_data['product_name'],
        product_data['tagline'],
        hero_dur,
        overlay_hero,
        style="slide_in"
    )
    
    scene_hero = Path("artifacts/scene_hero.mp4")
    render_scene_with_overlay(bg_hero, overlay_hero, audio_path, hero_dur, scene_hero)
    scenes.append(scene_hero)
    
    # Scene 3: Features with dynamic cards
    print("\n  🎬 Scene 3: Features")
    bg_features = Path("artifacts/bg_features.mp4")
    generate_gradient_background(bg_features, feat_dur,
                                colors=("#141E30", "#243B55"),
                                animation_type="flowing")
    
    overlay_features = Path("artifacts/overlay_features.ass")
    create_feature_cards_overlay(product_data['features'][:5], feat_dur, overlay_features)
    
    scene_features = Path("artifacts/scene_features.mp4")
    render_scene_with_overlay(bg_features, overlay_features, audio_path, feat_dur, scene_features)
    scenes.append(scene_features)
    
    # Scene 4: CTA with price
    print("\n  🎬 Scene 4: Call-to-Action")
    bg_cta = Path("artifacts/bg_cta.mp4")
    generate_gradient_background(bg_cta, cta_dur,
                                colors=("#5f0a87", "#a4508b"),
                                animation_type="pulsing")
    
    overlay_cta = Path("artifacts/overlay_cta.ass")
    create_cta_overlay(
        product_data['price_range'],
        script.get('cta_text', os.getenv('CTA_TEXT', '지금 확인하기')),
        cta_dur,
        overlay_cta
    )
    
    scene_cta = Path("artifacts/scene_cta.mp4")
    render_scene_with_overlay(bg_cta, overlay_cta, audio_path, cta_dur, scene_cta)
    scenes.append(scene_cta)
    
    # Step 5: Concatenate and validate
    print("\n[STEP 5/5] Finalizing video...")
    final_output = Path("out/video.mp4")
    concat_scenes(scenes, final_output)
    
    print(f"\n✅ Video generated: {final_output}")
    print(f"📊 File size: {final_output.stat().st_size / (1024*1024):.2f} MB")
    
    # Quality validation
    print("\n🔍 Running quality validation...")
    validator = VideoQualityValidator(
        min_resolution=(720, 1280),
        min_bitrate_kbps=1000,
        min_audio_bitrate_kbps=128,
        min_duration=10.0
    )
    
    validation_results = validator.validate_video(final_output)
    validator.save_validation_report(
        validation_results,
        Path("artifacts/quality_report.json")
    )
    
    if not validation_results["valid"]:
        print("\n⚠️  WARNING: Video quality validation found issues")
        print("   Check artifacts/quality_report.json for details")
    else:
        print("\n✅ Quality validation passed!")
    
    print("\n" + "="*60)
    print("🎉 ENHANCED VIDEO GENERATION COMPLETE")
    print("="*60)
    
    # Save product data for reference
    import json
    Path("artifacts/product_data.json").write_text(
        json.dumps(product_data, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )
    
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        print(f"\n❌ FATAL ERROR: {type(e).__name__}: {e}")
        traceback.print_exc()
        sys.exit(1)
