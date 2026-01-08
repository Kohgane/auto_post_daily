import os
import subprocess
from pathlib import Path

def build_subtitles(intro, duration: float, path: Path):
    template = f"""
    [Script Info]
    ScriptType: v4.00+
    Comment: Aegisub video
    
    [Events]
    Dialogue: 0,0:00:00.00,0:00:{duration},Default,,0,0,0,,{intro}
    """
    path.write_text(template)

def main():
    intro = os.getenv("INTRO_TEXT", "No Intro Available yet.")
    duration = float(os.getenv("DURATION", 15))
    path = Path("artifacts") / "auto_intro.ass"
    build_subtitles(intro, duration, path)

if __name__ == "__main__":
    main()

def get_env_list(name: str, default: List[str]) -> List[str]:
    v = os.getenv(name, "")
    if not v.strip():
        return default
    return [x.strip() for x in v.split("|") if x.strip()]

def ass_header(font: str, title_size=64, sub_size=40, margin_v=130) -> str:
    return "\n".join([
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
        f"Style: Title,{font},{title_size},&H00FFFFFF,&H000000FF,&H00000000,&H64000000,0,0,0,0,100,100,0,0,1,4,1,8,10,10,{margin_v},1",
        f"Style: Sub,{font},{sub_size},&H00FFFFFF,&H000000FF,&H00000000,&H64000000,0,0,0,0,100,100,0,0,1,4,1,2,10,10,80,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ])

def t(ts: float) -> str:
    h = int(ts // 3600); m = int((ts % 3600) // 60); s = int(ts % 60); cs = int(round((ts - int(ts))*100))
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

def build_ass_intro(name: str, tagline: str, dur: float, path: Path):
    hdr = ass_header(FONT, margin_v=170)
    s = t(0.2); e = t(dur-0.2)
    name = name.replace("{","(").replace("}",")")
    tagline = tagline.replace("{","(").replace("}",")")
    lines = [
        f"Dialogue: 0,{s},{e},Title,,0,0,0,,{{\\fad(500,500)}}{name}",
        f"Dialogue: 0,{t(0.8)},{e},Sub,,0,0,0,,{{\\fad(500,500)}}{tagline}",
    ]
    path.write_text(hdr+"\n"+"\n".join(lines)+"\n", encoding="utf-8")

def build_ass_features(features: List[str], dur: float, path: Path):
    hdr = ass_header(FONT, margin_v=110)
    per = max(2.3, min(4.0, dur/max(1,len(features))))
    fade = 350
    s0 = 0.3
    lines = []
    for i, f in enumerate(features, 1):
        s = t(s0 + (i-1)*per)
        e = t(s0 + i*per - 0.2)
        safe = f.replace("\n", r"\N").replace("{","(").replace("}",")")
        lines.append(f"Dialogue: 0,{s},{e},Title,,0,0,0,,{{\\fad({fade},{fade})}}• {safe}")
    path.write_text(hdr+"\n"+"\n".join(lines)+"\n", encoding="utf-8")

def build_ass_price(price: str, cta_text: str, cta_url: str, dur: float, path: Path):
    hdr = ass_header(FONT, margin_v=170)
    s = t(0.2); e = t(dur-0.2)
    price = (price or "지금 혜택가").replace("{","(").replace("}",")")
    cta_text = (cta_text or "지금 확인하기").replace("{","(").replace("}",")")
    cta_url = (cta_url or "").replace("{","(").replace("}",")")
    lines = [
        f"Dialogue: 0,{s},{e},Title,,0,0,0,,{{\\fad(350,350)}}{price}",
        f"Dialogue: 0,{t(0.8)},{e},Sub,,0,0,0,,{{\\fad(350,350)}}{cta_text}",
    ]
    if cta_url:
        lines.append(f"Dialogue: 0,{t(1.3)},{e},Sub,,0,0,0,,{{\\fad(350,350)}}{cta_url}")
    path.write_text(hdr+"\n"+"\n".join(lines)+"\n", encoding="utf-8")

def scene_bg(ass_file: Path, dur: float, out_mp4: Path, variant: int = 0):
    """
    배경: testsrc2 또는 smptebars를 사용해 단조로움을 피함.
    """
    src = f"testsrc2=size={W}x{H}:rate={FPS}"
    if variant % 2 == 1:
        src = f"smptebars=size={W}x{H}:rate={FPS}"
    try:
        subprocess.run([
            "ffmpeg","-y","-f","lavfi","-i",src,"-t",str(dur),
            "-vf",f"boxblur=5:5,ass={ass_file}:fontsdir={FONTS_DIR},format=yuv420p",
            "-r",str(FPS),"-c:v","libx264","-pix_fmt","yuv420p","-an",str(out_mp4)
        ], check=True)
    except subprocess.CalledProcessError as e:
        print(f"[ERROR] ffmpeg scene_bg failed: {e}")
        raise

def try_tts(text: str, dur: float, out_m4a: Path) -> str:
    try:
        from gtts import gTTS
        tmp = out_m4a.with_suffix(".tmp.mp3")
        gTTS(text=text, lang="ko").save(str(tmp))
        subprocess.run(["ffmpeg","-y","-i",str(tmp),"-t",str(dur),"-af","apad=pad_dur=10","-c:a","aac","-b:a","128k","-vn",str(out_m4a)], check=True)
        tmp.unlink(missing_ok=True)
        print("[TTS] narration:", out_m4a)
        return "tts"
    except subprocess.CalledProcessError as e:
        print(f"[TTS] ERROR: ffmpeg failed during TTS processing: {e}")
        print("[TTS] fallback to silent audio")
        subprocess.run(["ffmpeg","-y","-f","lavfi","-i","anullsrc=r=44100:cl=stereo","-t",str(dur),"-c:a","aac","-b:a","128k","-vn",str(out_m4a)], check=True)
        return "silent"
    except Exception as e:
        print(f"[TTS] ERROR: {type(e).__name__}: {e}")
        print("[TTS] fallback to silent audio")
        subprocess.run(["ffmpeg","-y","-f","lavfi","-i","anullsrc=r=44100:cl=stereo","-t",str(dur),"-c:a","aac","-b:a","128k","-vn",str(out_m4a)], check=True)
        return "silent"

def concat_with_audio(clips: List[Path], audio: Path, out_mp4: Path):
    # Fixed: use artifacts/concat.txt with absolute paths
    lst = Path("artifacts/concat.txt")
    # Resolve all paths to absolute
    abs_clips = [c.resolve() for c in clips]
    abs_audio = audio.resolve()
    abs_out = out_mp4.resolve()
    
    # Verify all clips exist
    for i, clip in enumerate(abs_clips):
        if not clip.exists():
            print(f"[CONCAT] ERROR: clip {i} does not exist: {clip}")
            raise FileNotFoundError(f"Clip file missing: {clip}")
    
    if not abs_audio.exists():
        print(f"[CONCAT] ERROR: audio file does not exist: {abs_audio}")
        raise FileNotFoundError(f"Audio file missing: {abs_audio}")
    
    # Write concat list with absolute paths
    lst.write_text("\n".join([f"file '{c.as_posix()}'" for c in abs_clips])+"\n", encoding="utf-8")
    print(f"[CONCAT] list file: {lst.resolve()}")
    print(f"[CONCAT] clips: {len(abs_clips)}")
    print(f"[CONCAT] audio: {abs_audio}")
    print(f"[CONCAT] output: {abs_out}")
    
    try:
        subprocess.run([
            "ffmpeg","-y","-f","concat","-safe","0","-i",str(lst.resolve()),
            "-i",str(abs_audio),"-shortest",
            "-c:v","libx264","-pix_fmt","yuv420p","-r",str(FPS),
            "-c:a","aac","-b:a","128k",
            str(abs_out)
        ], check=True)
        print(f"[CONCAT] success: {abs_out}")
    except subprocess.CalledProcessError as e:
        print(f"[CONCAT] ERROR: ffmpeg concat failed with return code {e.returncode}")
        print(f"[CONCAT] Command: {' '.join(e.cmd)}")
        raise

def main():
    print("[AUTO] Starting product video generation")
    os.makedirs("out", exist_ok=True)
    os.makedirs("artifacts", exist_ok=True)

    name = os.getenv("PRODUCT_NAME", "추천 제품")
    tagline = os.getenv("TAGLINE", "AI 쇼츠 자동 생성")
    features = get_env_list("FEATURES", ["초경량", "긴 배터리", "자동 파워", "원터치 비움", "다양한 브러시"])
    price = os.getenv("PRICE", "지금 혜택가")
    cta_text = os.getenv("CTA_TEXT", "지금 확인하기")
    cta_url = os.getenv("CTA_URL", "")

    print(f"[AUTO] Product: {name}")
    print(f"[AUTO] Tagline: {tagline}")
    print(f"[AUTO] Features: {len(features)} items")

    # durations
    intro_dur = 3.2
    hero_dur = 4.5
    feat_dur = max(6.0, min(10.0, 2.0 * max(3, len(features))))
    price_dur = 4.2
    total = intro_dur + hero_dur + feat_dur + price_dur

    print(f"[AUTO] Total duration: {total:.1f}s")

    # ASS
    print("[AUTO] Building subtitle files...")
    ass_intro = Path("artifacts/intro.ass"); build_ass_intro(name, tagline, intro_dur, ass_intro)
    ass_feat  = Path("artifacts/features.ass"); build_ass_features(features, feat_dur, ass_feat)
    ass_price = Path("artifacts/price.ass"); build_ass_price(price, cta_text, cta_url, price_dur, ass_price)

    # Audio
    print("[AUTO] Generating audio narration...")
    text_parts = [name, tagline] + features + ([f"가격 {price}"] if price else []) + ([cta_text] if cta_text else [])
    full_text = ". ".join([p for p in text_parts if p]) or "추천 제품 안내입니다."
    audio = Path("artifacts/narration.m4a"); try_tts(full_text, total, audio)

    # Scenes
    print("[AUTO] Rendering video clips...")
    clips: List[Path] = []
    clip_intro = Path("artifacts/clip_intro.mp4"); scene_bg(ass_intro, intro_dur, clip_intro, 0); clips.append(clip_intro)
    clip_hero  = Path("artifacts/clip_hero.mp4"); scene_bg(ass_intro, hero_dur, clip_hero, 1); clips.append(clip_hero)
    clip_feat  = Path("artifacts/clip_feat.mp4"); scene_bg(ass_feat,  feat_dur, clip_feat, 0); clips.append(clip_feat)
    clip_price = Path("artifacts/clip_price.mp4"); scene_bg(ass_price, price_dur, clip_price, 1); clips.append(clip_price)

    # Final
    print("[AUTO] Concatenating final video...")
    out = Path("out/video.mp4")
    concat_with_audio(clips, audio, out)
    print(f"[AUTO] Product video built successfully: {out}")

if __name__ == "__main__":
    import sys
    import traceback
    try:
        main()
    except Exception as e:
        print(f"[AUTO] FATAL ERROR: {type(e).__name__}: {e}")
        traceback.print_exc()
        sys.exit(1)
