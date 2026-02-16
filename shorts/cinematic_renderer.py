#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Cinematic Video Renderer
High-quality video generation with movie/music video style production
"""

import logging
import subprocess
from pathlib import Path
from typing import List, Tuple

logger = logging.getLogger("cinematic_renderer")

# Video configuration
W, H, FPS = 720, 1280, 30
FONTS_DIR = "/usr/share/fonts"
FONT = "Noto Sans CJK KR"


def t(ts: float) -> str:
    """Convert timestamp to ASS format"""
    h = int(ts // 3600)
    m = int((ts % 3600) // 60)
    s = int(ts % 60)
    cs = int(round((ts - int(ts)) * 100))
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def generate_gradient_background(output: Path, duration: float,
                                 colors: Tuple[str, str] = (
                                     "#1a1a2e", "#16213e"),
                                 animation_type: str = "rotating"):
    """
    Generate high-quality gradient background with animation

    Args:
        output: Output video path
        duration: Video duration in seconds
        colors: Tuple of two hex colors for gradient
        animation_type: 'rotating', 'pulsing', or 'flowing'
    """
    logger.info(
        f"[CINEMATIC] Generating {animation_type} gradient background...")

    # Create animated gradient using FFmpeg filters
    if animation_type == "rotating":
        # Rotating gradient with subtle color shifts
        filter_complex = (
            f"color=c={colors[0]}:s={W}x{H}:d={duration}[base];"
            f"[base]geq=r='128+127*sin((X+Y)*0.01+T*2)':g='128+127*sin((X+Y)*0.01+T*2+2)':b='128+127*sin((X+Y)*0.01+T*2+4)'[gradient];"
            f"[gradient]scale={W}:{H},format=yuv420p[out]"
        )
    elif animation_type == "pulsing":
        # Pulsing gradient with breathing effect
        filter_complex = (
            f"color=c={colors[0]}:s={W}x{H}:d={duration}[base];"
            f"[base]geq=r='128+100*sin(T*1.5)':g='128+100*sin(T*1.5+2)':b='128+100*sin(T*1.5+4)'[gradient];"
            f"[gradient]scale={W}:{H},format=yuv420p[out]"
        )
    else:  # flowing
        # Flowing gradient with wave motion
        filter_complex = (
            f"color=c={colors[0]}:s={W}x{H}:d={duration}[base];"
            f"[base]geq=r='128+127*sin((X*0.01+T))':g='128+127*sin((Y*0.01+T+2))':b='128+127*sin((X*0.01+Y*0.01+T+4))'[gradient];"
            f"[gradient]scale={W}:{H},format=yuv420p[out]"
        )

    try:
        subprocess.run([
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", f"color=c={colors[0]}:s={W}x{H}:d={duration}",
            "-filter_complex", filter_complex,
            "-map", "[out]",
            "-r", str(FPS),
            "-c:v", "libx264",
            "-preset", "medium",
            "-crf", "18",  # High quality
            "-pix_fmt", "yuv420p",
            "-an",
            str(output)
        ], check=True, capture_output=True, text=True)
        logger.info(f"[CINEMATIC] Gradient background created: {output}")
    except subprocess.CalledProcessError as e:
        logger.error(f"[CINEMATIC] Error creating gradient: {e}")
        logger.error(f"[CINEMATIC] stdout: {e.stdout}")
        logger.error(f"[CINEMATIC] stderr: {e.stderr}")
        raise


def create_cinematic_title_overlay(text: str, subtitle: str, duration: float,
                                   output: Path, style: str = "fade_zoom"):
    """
    Create cinematic title overlay with advanced effects

    Args:
        text: Main title text
        subtitle: Subtitle text
        duration: Duration in seconds
        output: Output ASS subtitle file
        style: 'fade_zoom', 'slide_in', or 'typewriter'
    """
    logger.info(f"[CINEMATIC] Creating {style} title overlay...")

    # Escape special characters
    text = text.replace("{", "(").replace("}", ")").replace("\\", "\\\\")
    subtitle = subtitle.replace(
        "{", "(").replace("}", ")").replace("\\", "\\\\")

    # Advanced ASS header with multiple styles
    header = "\n".join([
        "[Script Info]",
        "ScriptType: v4.00+",
        "PlayResX: 720",
        "PlayResY: 1280",
        "WrapStyle: 0",
        "ScaledBorderAndShadow: yes",
        "YCbCr Matrix: TV.709",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding",
        # Main title style - larger, bold
        f"Style: Title,{FONT},72,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,5,2,8,20,20,200,1",
        # Subtitle style - elegant, smaller
        f"Style: Subtitle,{FONT},42,&H00E0E0E0,&H000000FF,&H00000000,&H80000000,0,0,0,0,100,100,1,0,1,3,1,2,20,20,100,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ])

    lines = []

    if style == "fade_zoom":
        # Fade in with zoom effect
        s_start = t(0.3)
        s_end = t(duration - 0.3)
        lines.append(
            f"Dialogue: 0,{s_start},{s_end},Title,,0,0,0,,{{\\fad(600,600)\\t(0,600,\\fscx110\\fscy110)\\t({int((duration-0.6)*1000-600)},{int((duration-0.6)*1000)},\\fscx90\\fscy90)}}{text}")

        s_start_sub = t(0.8)
        lines.append(
            f"Dialogue: 0,{s_start_sub},{s_end},Subtitle,,0,0,0,,{{\\fad(500,500)}}{subtitle}")

    elif style == "slide_in":
        # Slide in from sides with fade
        s_start = t(0.2)
        s_end = t(duration - 0.2)
        lines.append(
            f"Dialogue: 0,{s_start},{s_end},Title,,0,0,0,,{{\\move(-200,640,360,640,0,500)\\fad(300,600)}}{text}")

        s_start_sub = t(0.7)
        lines.append(
            f"Dialogue: 0,{s_start_sub},{s_end},Subtitle,,0,0,0,,{{\\move(920,1180,360,1180,0,500)\\fad(300,500)}}{subtitle}")

    else:  # typewriter
        # Typewriter effect (approximated with reveals)
        s_start = t(0.3)
        s_end = t(duration - 0.3)
        # Note: True typewriter would need character-by-character reveal
        lines.append(
            f"Dialogue: 0,{s_start},{s_end},Title,,0,0,0,,{{\\fad(100,600)}}{text}")

        s_start_sub = t(1.0)
        lines.append(
            f"Dialogue: 0,{s_start_sub},{s_end},Subtitle,,0,0,0,,{{\\fad(100,500)}}{subtitle}")

    # Write ASS file
    output.write_text(header + "\n" + "\n".join(lines) +
                      "\n", encoding="utf-8")
    logger.info(f"[CINEMATIC] Title overlay created: {output}")


def create_feature_cards_overlay(features: List[str], duration: float, output: Path):
    """
    Create dynamic feature cards with animations
    Each feature appears as a card with entrance animation
    """
    logger.info(
        f"[CINEMATIC] Creating feature cards for {len(features)} items...")

    per_feature = max(1.8, min(3.5, duration / max(1, len(features))))
    fade_in = 400
    fade_out = 400

    header = "\n".join([
        "[Script Info]",
        "ScriptType: v4.00+",
        "PlayResX: 720",
        "PlayResY: 1280",
        "WrapStyle: 0",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding",
        # Feature card style with rounded background
        f"Style: Feature,{FONT},52,&H00FFFFFF,&H000000FF,&H00000000,&HA0000000,-1,0,0,0,100,100,2,0,1,4,3,8,30,30,150,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ])

    lines = []
    current_time = 0.4

    for i, feature in enumerate(features, 1):
        s = t(current_time)
        e = t(current_time + per_feature - 0.3)

        # Escape text
        safe_feature = feature.replace(
            "\n", r"\N").replace("{", "(").replace("}", ")")

        # Add card with slide-up animation and scale
        dialogue = (
            f"Dialogue: 0,{s},{e},Feature,,0,0,0,,"
            f"{{\\fad({fade_in},{fade_out})"
            f"\\t(0,{fade_in},\\fscx105\\fscy105)"
            f"\\t({int((per_feature-0.3)*1000-fade_out)},{int((per_feature-0.3)*1000)},\\fscx95\\fscy95)}}"
            f"✦ {safe_feature}"
        )
        lines.append(dialogue)

        current_time += per_feature

    output.write_text(header + "\n" + "\n".join(lines) +
                      "\n", encoding="utf-8")
    logger.info(f"[CINEMATIC] Feature cards created: {output}")


def create_cta_overlay(price: str, cta_text: str, duration: float, output: Path):
    """
    Create call-to-action overlay with pulsing animation
    """
    logger.info(f"[CINEMATIC] Creating CTA overlay...")

    price = price.replace("{", "(").replace("}", ")")
    cta_text = cta_text.replace("{", "(").replace("}", ")")

    header = "\n".join([
        "[Script Info]",
        "ScriptType: v4.00+",
        "PlayResX: 720",
        "PlayResY: 1280",
        "WrapStyle: 0",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Price,{FONT},68,&H0000FFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,3,0,1,5,2,8,20,20,220,1",
        f"Style: CTA,{FONT},48,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,2,0,1,4,2,2,20,20,120,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ])

    s = t(0.3)
    e = t(duration - 0.3)

    # Price with pulsing effect
    lines = [
        f"Dialogue: 0,{s},{e},Price,,0,0,0,,{{\\fad(500,500)\\t(0,1000,1,\\fscx110\\fscy110)\\t(1000,2000,1,\\fscx100\\fscy100)}}{price}",
        f"Dialogue: 0,{t(0.8)},{e},CTA,,0,0,0,,{{\\fad(400,400)}}{cta_text}"
    ]

    output.write_text(header + "\n" + "\n".join(lines) +
                      "\n", encoding="utf-8")
    logger.info(f"[CINEMATIC] CTA overlay created: {output}")


def render_scene_with_overlay(background: Path, overlay_ass: Path, audio: Path,
                              duration: float, output: Path):
    """
    Render final scene combining background, overlay, and audio
    """
    logger.info(f"[CINEMATIC] Rendering scene: {output.name}")

    try:
        cmd = [
            "ffmpeg", "-y",
            "-i", str(background),
            "-i", str(audio),
            "-filter_complex",
            f"[0:v]ass={overlay_ass}:fontsdir={FONTS_DIR}[v]",
            "-map", "[v]",
            "-map", "1:a",
            "-t", str(duration),
            "-shortest",
            "-c:v", "libx264",
            "-preset", "medium",
            "-crf", "18",  # High quality
            "-pix_fmt", "yuv420p",
            "-r", str(FPS),
            "-c:a", "aac",
            "-b:a", "192k",
            str(output)
        ]

        subprocess.run(cmd, check=True, capture_output=True, text=True)
        logger.info(f"[CINEMATIC] Scene rendered: {output}")

    except subprocess.CalledProcessError as e:
        logger.error(f"[CINEMATIC] Error rendering scene: {e}")
        logger.error(f"[CINEMATIC] stdout: {e.stdout}")
        logger.error(f"[CINEMATIC] stderr: {e.stderr}")
        raise


def concat_scenes(clips: List[Path], output: Path):
    """
    Concatenate multiple video clips with smooth transitions
    """
    logger.info(f"[CINEMATIC] Concatenating {len(clips)} scenes...")

    # Verify all clips exist
    for i, clip in enumerate(clips):
        if not clip.exists():
            raise FileNotFoundError(f"Clip {i} not found: {clip}")

    # Create concat file
    concat_file = Path("artifacts/concat.txt")
    concat_file.write_text(
        "\n".join([f"file '{c.resolve().as_posix()}'" for c in clips]) + "\n",
        encoding="utf-8"
    )

    try:
        subprocess.run([
            "ffmpeg", "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", str(concat_file),
            "-c", "copy",
            str(output)
        ], check=True, capture_output=True, text=True)

        logger.info(f"[CINEMATIC] Final video created: {output}")

    except subprocess.CalledProcessError as e:
        logger.error(f"[CINEMATIC] Error concatenating: {e}")
        logger.error(f"[CINEMATIC] stderr: {e.stderr}")
        raise
