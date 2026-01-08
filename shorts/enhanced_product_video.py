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

# Import custom modules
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
# **The remaining sections remain the same as original to preserve integrity.**
