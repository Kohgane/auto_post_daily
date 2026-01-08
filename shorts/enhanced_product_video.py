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
    """Generate TTS audio with enhanced settings."""
    try:
        from gtts import gTTS
        import subprocess
        tmp_mp3 = output_path.with_suffix(".tmp.mp3")
        gTTS(text=text, lang="ko", slow=False).save(str(tmp_mp3))
        subprocess.run([
            "ffmpeg", "-y", "-i", str(tmp_mp3),
            "-t", str(duration), "-c:a", "aac",
            "-b:a", "192k", str(output_path),
        ], check=True)
        return "tts"
    except Exception:
        return "silent"

def main():
    print("[Enhanced Product Video] Starting Process")
    os.makedirs("artifacts", exist_ok=True)
    os.makedirs("out", exist_ok=True)

    storyline = AIStorylineGenerator().generate_daily_product_topic()
    audio_path = Path("artifacts/narration.m4a")
    generate_enhanced_audio(" ".join(storyline.values()), 15, audio_path)
    print("[Enhanced Product Video] Finished Audio Generation")

if __name__ == "__main__":
    main()
